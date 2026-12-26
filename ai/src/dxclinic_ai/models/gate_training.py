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
from dxclinic_ai.models.naive_bayes import load_model_bundle
from dxclinic_ai.uncertainty.config import load_uncertainty_settings
from dxclinic_ai.uncertainty.conformal import load_conformal
from dxclinic_ai.uncertainty.gate import UncertaintyGate, save_gate
from dxclinic_ai.uncertainty.ood import load_ood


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


def run_uncertainty_gate_training(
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
    if conformal_manifest["status"] != "development_conformal_complete":
        raise ValueError("Conformal calibration must be complete before the gate")
    if ood_manifest["status"] != "development_ood_complete":
        raise ValueError("OOD detection must be complete before the gate")

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(raw_config)
    cache_seed = ":".join(
        (
            config_sha256,
            preprocessing["cache_key"],
            baseline_manifest["training_cache_key"],
            conformal_manifest["training_cache_key"],
            ood_manifest["training_cache_key"],
            file_digest(dataset_config.protocol_path),
        )
    )
    training_cache_key = hashlib.sha256(cache_seed.encode()).hexdigest()
    manifest_path = _resolve(root, raw_config["training"]["gate_manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached model: {raw_config['gate_model_name']}")
            return cached

    development_conformal = load_conformal(
        _resolve(root, conformal_manifest["artifacts"]["development_conformal_model"]["path"])
    )
    final_conformal = load_conformal(
        _resolve(root, conformal_manifest["artifacts"]["conformal_model"]["path"])
    )
    development_ood = load_ood(
        _resolve(root, ood_manifest["artifacts"]["development_ood_model"]["path"])
    )
    final_ood = load_ood(_resolve(root, ood_manifest["artifacts"]["ood_model"]["path"]))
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

    development_gate = UncertaintyGate.from_settings(
        settings, development_conformal, development_ood
    )
    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    train_features = sparse.load_npz(_resolve(root, train_outputs["features"]["path"])).tocsr()
    with _resolve(root, train_outputs["arrays"]["path"]).open("rb") as handle:
        train_arrays = np.load(handle, allow_pickle=False)
        train_label_indices = train_arrays["label_indices"]
    development_metrics = development_gate.evaluate(
        train_label_indices[audit_indices],
        train_features[audit_indices],
        validation_bundle["model"].predict_proba(train_features[audit_indices]),
    )

    final_gate = UncertaintyGate.from_settings(settings, final_conformal, final_ood)
    official_outputs = preprocessing["partitions"]["calibration"]["outputs"]
    official_features = sparse.load_npz(
        _resolve(root, official_outputs["features"]["path"])
    ).tocsr()
    with _resolve(root, official_outputs["arrays"]["path"]).open("rb") as handle:
        official_arrays = np.load(handle, allow_pickle=False)
        official_label_indices = official_arrays["label_indices"]
    official_metrics = final_gate.evaluate(
        official_label_indices,
        official_features,
        final_bundle["model"].predict_proba(official_features),
    )

    artifact_dir = _resolve(root, settings.gate_artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    final_path = artifact_dir / "uncertainty_gate.joblib"
    development_path = artifact_dir / "development_uncertainty_gate.joblib"
    final_sha256 = save_gate(final_path, final_gate)
    development_sha256 = save_gate(development_path, development_gate)
    metrics_document = {
        "model_name": settings.gate_model_name,
        "development_audit": development_metrics,
        "calibration_fit_diagnostics": official_metrics,
    }
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, metrics_document)
    artifacts = {
        "uncertainty_gate": _artifact_record(root, final_path, final_sha256),
        "development_uncertainty_gate": _artifact_record(
            root, development_path, development_sha256
        ),
        "metrics": _artifact_record(root, metrics_path),
    }
    manifest = {
        "model_name": settings.gate_model_name,
        "model_type": "conformal_and_ood_abstention_gate",
        "status": "development_uncertainty_gate_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "abstain_on_empty_prediction_set": settings.abstain_on_empty_prediction_set,
            "abstain_on_ood": settings.abstain_on_ood,
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "baseline_training_cache_key": baseline_manifest["training_cache_key"],
            "conformal_training_cache_key": conformal_manifest["training_cache_key"],
            "ood_training_cache_key": ood_manifest["training_cache_key"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "development_audit": development_metrics,
        "calibration_fit_diagnostics": official_metrics,
        "artifacts": artifacts,
        "limitations": [
            "Development metrics use the train-only audit split shared by conformal and OOD.",
            "Official calibration diagnostics use cases that formed conformal and OOD "
            "thresholds and are not independent estimates.",
            "No held-out test evaluation was performed.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
