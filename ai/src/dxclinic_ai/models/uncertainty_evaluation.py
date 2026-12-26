import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from dxclinic_ai.data.config import DataConfig, load_yaml, write_json
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import file_digest
from dxclinic_ai.evaluation.abstention import (
    AbstentionVariant,
    evaluate_abstention_variant,
    point_abstention_metrics,
)
from dxclinic_ai.models.naive_bayes import load_model_bundle
from dxclinic_ai.uncertainty.config import load_uncertainty_settings
from dxclinic_ai.uncertainty.gate import load_gate


def _resolve(root: Path, relative_path: str | Path) -> Path:
    path = Path(relative_path)
    resolved = path.resolve() if path.is_absolute() else (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Path escapes project root: {relative_path}")
    return resolved


def _relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _config_sha256(config: dict[str, Any]) -> str:
    serialized = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _artifact_record(root: Path, path: Path, sha256: str | None = None) -> dict[str, Any]:
    return {
        "path": _relative(root, path),
        "sha256": sha256 or file_digest(path),
        "size_bytes": path.stat().st_size,
    }


def _artifacts_valid(root: Path, manifest: dict[str, Any]) -> bool:
    for record in manifest["artifacts"].values():
        path = _resolve(root, record["path"])
        if not path.is_file() or file_digest(path) != record["sha256"]:
            return False
    return True


def _risk_difference(left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    return left - right


def run_uncertainty_evaluation(
    model_config_path: Path,
    root: Path,
    force: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    model_config_path = _resolve(root, model_config_path)
    raw_config = load_yaml(model_config_path)
    dataset_config = DataConfig(_resolve(root, raw_config["dataset_config"]), root)
    dataset_config.validate()
    settings = load_uncertainty_settings(model_config_path, dataset_config.protocol_path)
    baseline_manifest_path = _resolve(root, raw_config["baseline_model_manifest"])
    baseline_manifest = json.loads(baseline_manifest_path.read_text(encoding="utf-8"))
    conformal_manifest_path = _resolve(root, raw_config["training"]["manifest_path"])
    conformal_manifest = json.loads(conformal_manifest_path.read_text(encoding="utf-8"))
    ood_manifest_path = _resolve(root, raw_config["training"]["ood_manifest_path"])
    ood_manifest = json.loads(ood_manifest_path.read_text(encoding="utf-8"))
    gate_manifest_path = _resolve(root, raw_config["training"]["gate_manifest_path"])
    gate_manifest = json.loads(gate_manifest_path.read_text(encoding="utf-8"))
    if gate_manifest["status"] != "development_uncertainty_gate_complete":
        raise ValueError("AI-4d gate must be complete before consolidated evaluation")

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(raw_config)
    cache_seed = ":".join(
        (
            config_sha256,
            preprocessing["cache_key"],
            baseline_manifest["training_cache_key"],
            conformal_manifest["training_cache_key"],
            ood_manifest["training_cache_key"],
            gate_manifest["training_cache_key"],
            file_digest(dataset_config.protocol_path),
        )
    )
    training_cache_key = hashlib.sha256(cache_seed.encode()).hexdigest()
    manifest_path = _resolve(root, raw_config["training"]["evaluation_manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached evaluation: {raw_config['evaluation_model_name']}")
            return cached

    development_gate = load_gate(
        _resolve(root, gate_manifest["artifacts"]["development_uncertainty_gate"]["path"])
    )
    final_gate = load_gate(_resolve(root, gate_manifest["artifacts"]["uncertainty_gate"]["path"]))
    validation_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["validation_model"]["path"])
    )
    final_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["model"]["path"])
    )
    with _resolve(root, conformal_manifest["artifacts"]["development_split"]["path"]).open(
        "rb"
    ) as handle:
        split = np.load(handle, allow_pickle=False)
        audit_indices = split["audit_indices"]
    with _resolve(root, ood_manifest["artifacts"]["development_indices"]["path"]).open(
        "rb"
    ) as handle:
        ood_indices = np.load(handle, allow_pickle=False)
        ood_audit_indices = ood_indices["audit_indices"]
    if not np.array_equal(audit_indices, ood_audit_indices):
        raise ValueError("Conformal and OOD development audit splits are inconsistent")

    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    train_features = sparse.load_npz(_resolve(root, train_outputs["features"]["path"])).tocsr()
    with _resolve(root, train_outputs["arrays"]["path"]).open("rb") as handle:
        train_arrays = np.load(handle, allow_pickle=False)
        train_label_indices = train_arrays["label_indices"]
    audit_probabilities = validation_bundle["model"].predict_proba(train_features[audit_indices])
    development_variants = {}
    for variant in AbstentionVariant:
        print(f"Evaluating development variant: {variant.value}", flush=True)
        development_variants[variant.value] = evaluate_abstention_variant(
            train_label_indices[audit_indices],
            train_features[audit_indices],
            audit_probabilities,
            development_gate,
            variant,
            settings.bootstrap_repetitions,
            settings.bootstrap_seed,
        )

    official_outputs = preprocessing["partitions"]["calibration"]["outputs"]
    official_features = sparse.load_npz(
        _resolve(root, official_outputs["features"]["path"])
    ).tocsr()
    with _resolve(root, official_outputs["arrays"]["path"]).open("rb") as handle:
        official_arrays = np.load(handle, allow_pickle=False)
        official_label_indices = official_arrays["label_indices"]
    official_probabilities = final_bundle["model"].predict_proba(official_features)
    official_variants = {}
    for variant in (AbstentionVariant.FULL, AbstentionVariant.NO_GATE):
        official_variants[variant.value] = point_abstention_metrics(
            official_label_indices,
            official_features,
            official_probabilities,
            final_gate,
            variant,
        )

    full = development_variants[AbstentionVariant.FULL.value]["point"]
    conformal = development_variants[AbstentionVariant.CONFORMAL_ONLY.value]["point"]
    no_gate = development_variants[AbstentionVariant.NO_GATE.value]["point"]
    comparisons = {
        "full_minus_conformal_only": {
            "coverage": full["coverage"] - conformal["coverage"],
            "mean_prediction_set_size": full["mean_prediction_set_size"]
            - conformal["mean_prediction_set_size"],
            "abstention_rate": full["abstention_rate"] - conformal["abstention_rate"],
            "selective_risk": _risk_difference(
                full["selective_risk"]["top_1_error"],
                conformal["selective_risk"]["top_1_error"],
            ),
        },
        "full_minus_no_gate": {
            "coverage": full["coverage"] - no_gate["coverage"],
            "mean_prediction_set_size": full["mean_prediction_set_size"]
            - no_gate["mean_prediction_set_size"],
            "abstention_rate": full["abstention_rate"] - no_gate["abstention_rate"],
            "selective_risk_reduction": _risk_difference(
                no_gate["selective_risk"]["top_1_error"],
                full["selective_risk"]["top_1_error"],
            ),
        },
    }
    evaluation_document = {
        "development_variants": development_variants,
        "official_calibration_diagnostics": official_variants,
        "comparisons": comparisons,
    }
    artifact_dir = _resolve(root, settings.evaluation_artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, evaluation_document)
    artifacts = {
        "evaluation_metrics": _artifact_record(root, metrics_path),
        "uncertainty_gate": gate_manifest["artifacts"]["uncertainty_gate"],
        "development_uncertainty_gate": gate_manifest["artifacts"]["development_uncertainty_gate"],
    }
    manifest = {
        "model_name": raw_config["evaluation_model_name"],
        "model_type": "uncertainty_ablation_evaluation",
        "status": "development_uncertainty_evaluation_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "bootstrap_repetitions": settings.bootstrap_repetitions,
            "bootstrap_seed": settings.bootstrap_seed,
            "variants": [variant.value for variant in AbstentionVariant],
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "baseline_training_cache_key": baseline_manifest["training_cache_key"],
            "conformal_training_cache_key": conformal_manifest["training_cache_key"],
            "ood_training_cache_key": ood_manifest["training_cache_key"],
            "gate_training_cache_key": gate_manifest["training_cache_key"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "evaluation": evaluation_document,
        "artifacts": artifacts,
        "limitations": [
            "Development confidence intervals use case-level bootstrap on the train-only "
            "audit split.",
            "Official calibration diagnostics are point estimates on cases that formed "
            "thresholds and are not independent.",
            "No held-out test evaluation was performed.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
