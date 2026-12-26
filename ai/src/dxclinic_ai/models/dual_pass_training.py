import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from sklearn.model_selection import train_test_split

from dxclinic_ai.active_learning.acquisition import EvidenceSpace, fit_answer_model
from dxclinic_ai.active_learning.simulation import evaluate_active_learning
from dxclinic_ai.data.config import DataConfig, load_yaml, write_json
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import file_digest
from dxclinic_ai.evaluation.protocol import validate_development_protocol
from dxclinic_ai.models.naive_bayes import load_model_bundle, save_model_bundle
from dxclinic_ai.reflection.dual_pass import fit_anchor_model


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


def _save_evaluation_indices(
    path: Path,
    fit_indices: np.ndarray,
    evaluation_indices: np.ndarray,
    evaluation_case_ids: np.ndarray,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        np.savez_compressed(
            handle,
            fit_indices=fit_indices,
            evaluation_indices=evaluation_indices,
            evaluation_case_ids=evaluation_case_ids,
        )
    os.replace(temporary, path)


def run_dual_pass_active_training(
    model_config_path: Path,
    root: Path,
    force: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    model_config_path = _resolve(root, model_config_path)
    config = load_yaml(model_config_path)
    dataset_config = DataConfig(_resolve(root, config["dataset_config"]), root)
    dataset_config.validate()
    protocol = load_yaml(dataset_config.protocol_path)
    validate_development_protocol(protocol)
    baseline_manifest_path = _resolve(root, config["baseline_model_manifest"])
    baseline_manifest = json.loads(baseline_manifest_path.read_text(encoding="utf-8"))
    if baseline_manifest["status"] != "development_baseline_complete":
        raise ValueError("AI-2 baseline must be complete before AI-3")

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(config)
    cache_seed = ":".join(
        (
            config_sha256,
            preprocessing["cache_key"],
            baseline_manifest["training_cache_key"],
            file_digest(dataset_config.protocol_path),
        )
    )
    training_cache_key = hashlib.sha256(cache_seed.encode()).hexdigest()
    manifest_path = _resolve(root, config["training"]["manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached model: {config['model_name']}")
            return cached

    validation_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["validation_model"]["path"])
    )
    final_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["model"]["path"])
    )
    schema = json.loads(
        _resolve(root, preprocessing["vocabulary"]["path"]).read_text(encoding="utf-8")
    )
    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    features = sparse.load_npz(_resolve(root, train_outputs["features"]["path"])).tocsr()
    with _resolve(root, train_outputs["arrays"]["path"]).open("rb") as handle:
        arrays = np.load(handle, allow_pickle=False)
        case_ids = arrays["case_ids"]
        labels = arrays["labels"]
        label_indices = arrays["label_indices"]
        initial_evidences = arrays["initial_evidences"]
        differentials = arrays["differentials"]
    with _resolve(root, baseline_manifest["artifacts"]["internal_validation_split"]["path"]).open(
        "rb"
    ) as handle:
        split = np.load(handle, allow_pickle=False)
        fit_indices = split["fit_indices"]
        validation_indices = split["validation_indices"]

    evaluation_limit = min(
        config["active_learning"]["evaluation_case_limit"], len(validation_indices)
    )
    if evaluation_limit < len(validation_indices):
        evaluation_indices, _ = train_test_split(
            validation_indices,
            train_size=evaluation_limit,
            random_state=config["seed"],
            stratify=label_indices[validation_indices],
        )
    else:
        evaluation_indices = validation_indices
    evaluation_indices = np.sort(evaluation_indices)

    evidences = json.loads(
        (dataset_config.raw_dir / "release_evidences.json").read_text(encoding="utf-8")
    )
    conditions = json.loads(
        (dataset_config.raw_dir / "release_conditions.json").read_text(encoding="utf-8")
    )
    evidence_space = EvidenceSpace.from_metadata(
        evidences,
        conditions,
        config["active_learning"]["question_costs"],
    )
    evaluation_answer_model = fit_answer_model(
        features[fit_indices],
        schema,
        evidences,
        config["active_learning"]["answer_smoothing"],
    )
    evaluation_anchor_model = fit_anchor_model(
        labels,
        differentials,
        fit_indices,
        schema["labels"],
        config["anchor"]["smoothing"],
        config["anchor"]["reliability_clip"],
    )
    development_evaluation = evaluate_active_learning(
        validation_bundle["model"],
        schema,
        evaluation_answer_model,
        evidence_space,
        evaluation_anchor_model,
        features,
        label_indices,
        initial_evidences,
        differentials,
        evaluation_indices,
        protocol,
        config["active_learning"]["max_questions"],
        config["active_learning"]["random_repetitions"],
        config["seed"],
    )

    print("Fitting final AI-3 components on all train cases", flush=True)
    final_answer_model = fit_answer_model(
        features,
        schema,
        evidences,
        config["active_learning"]["answer_smoothing"],
    )
    final_anchor_model = fit_anchor_model(
        labels,
        differentials,
        np.arange(len(labels)),
        schema["labels"],
        config["anchor"]["smoothing"],
        config["anchor"]["reliability_clip"],
    )
    active_bundle = {
        "artifact_type": "dxclinic.dual_pass_active_learning",
        "artifact_version": 1,
        "answer_model": final_answer_model,
        "anchor_model": final_anchor_model,
        "evidence_space": evidence_space,
        "schema": schema,
        "baseline_model_sha256": baseline_manifest["artifacts"]["model"]["sha256"],
        "baseline_training_cache_key": baseline_manifest["training_cache_key"],
        "training_config_sha256": config_sha256,
        "evaluation_protocol_sha256": file_digest(dataset_config.protocol_path),
        "active_learning_parameters": protocol["active_learning"],
        "question_costs": config["active_learning"]["question_costs"],
        "final_baseline_model": final_bundle["model"],
    }
    artifact_dir = _resolve(root, config["training"]["artifact_dir"])
    artifact_dir.mkdir(parents=True, exist_ok=True)
    active_model_path = artifact_dir / "active_learning.joblib"
    active_model_sha256 = save_model_bundle(active_model_path, active_bundle)
    evaluation_indices_path = artifact_dir / "evaluation-indices.npz"
    _save_evaluation_indices(
        evaluation_indices_path,
        fit_indices,
        evaluation_indices,
        case_ids[evaluation_indices],
    )
    metrics_document = {
        "model_name": config["model_name"],
        "evaluation_anchor": evaluation_anchor_model.to_dict(),
        "final_anchor": final_anchor_model.to_dict(),
        "development_evaluation": development_evaluation,
    }
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, metrics_document)
    artifacts = {
        "active_learning_model": _artifact_record(root, active_model_path, active_model_sha256),
        "evaluation_indices": _artifact_record(root, evaluation_indices_path),
        "metrics": _artifact_record(root, metrics_path),
    }
    manifest = {
        "model_name": config["model_name"],
        "model_type": config["model_type"],
        "status": "development_dual_pass_active_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "anchor": config["anchor"],
            "active_learning": config["active_learning"],
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "baseline_manifest": {
                "path": _relative(root, baseline_manifest_path),
                "sha256": file_digest(baseline_manifest_path),
            },
            "baseline_training_cache_key": baseline_manifest["training_cache_key"],
            "feature_schema_sha256": schema["sha256"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "evaluation_anchor": evaluation_anchor_model.to_dict(),
        "final_anchor": final_anchor_model.to_dict(),
        "development_evaluation": development_evaluation,
        "artifacts": artifacts,
        "limitations": [
            "Evaluation uses a stratified train-only internal-validation sample, "
            "not held-out test.",
            "Anchors are simulated from DDXPlus differentials, not real physician diagnoses.",
            "Severity relevance is a metadata proxy and not a validated clinical red-flag rule.",
            "Multi-choice answer expectation uses a normalized marginal approximation.",
            "Opposing evidence requires curated contradiction rules and is not inferred "
            "from missing evidence.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
