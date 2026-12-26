import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from sklearn.model_selection import train_test_split

from dxclinic_ai.data.config import DataConfig, load_yaml, write_json
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import file_digest
from dxclinic_ai.evaluation.classification import classification_metrics
from dxclinic_ai.evaluation.protocol import validate_development_protocol
from dxclinic_ai.models.naive_bayes import (
    fit_naive_bayes,
    make_model_bundle,
    save_model_bundle,
)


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


def _save_split(
    path: Path,
    fit_indices: np.ndarray,
    validation_indices: np.ndarray,
    validation_case_ids: np.ndarray,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        np.savez_compressed(
            handle,
            fit_indices=fit_indices,
            validation_indices=validation_indices,
            validation_case_ids=validation_case_ids,
        )
    os.replace(temporary, path)


def run_naive_bayes_training(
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

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(config)
    training_cache_key = hashlib.sha256(
        f"{config_sha256}:{preprocessing['cache_key']}".encode()
    ).hexdigest()
    manifest_path = _resolve(root, config["training"]["manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached model: {config['model_name']}")
            return cached

    schema_path = _resolve(root, preprocessing["vocabulary"]["path"])
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    features_path = _resolve(root, train_outputs["features"]["path"])
    arrays_path = _resolve(root, train_outputs["arrays"]["path"])
    features = sparse.load_npz(features_path).tocsr()
    with arrays_path.open("rb") as handle:
        arrays = np.load(handle, allow_pickle=False)
        case_ids = arrays["case_ids"]
        labels = arrays["labels"]
        label_indices = arrays["label_indices"]
    if len(case_ids) != features.shape[0] or len(label_indices) != features.shape[0]:
        raise ValueError("Training features and arrays have inconsistent case counts")
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("Duplicate case IDs detected in training data")
    if any(
        schema["labels"][int(class_index)] != label
        for class_index, label in zip(label_indices[:1000], labels[:1000], strict=True)
    ):
        raise ValueError("Training labels do not match the feature schema")

    validation_config = config["training"]["internal_validation"]
    indices = np.arange(features.shape[0])
    fit_indices, validation_indices = train_test_split(
        indices,
        test_size=validation_config["fraction"],
        random_state=validation_config["random_state"],
        stratify=label_indices,
    )
    print(
        f"Fitting internal-validation model on {len(fit_indices)} cases; "
        f"validating on {len(validation_indices)} cases",
        flush=True,
    )
    started = time.perf_counter()
    validation_model = fit_naive_bayes(
        features[fit_indices],
        label_indices[fit_indices],
        config["parameters"],
    )
    validation_fit_seconds = time.perf_counter() - started
    started = time.perf_counter()
    probabilities = validation_model.predict_proba(features[validation_indices])
    prediction_seconds = time.perf_counter() - started
    if not np.array_equal(validation_model.classes_, np.arange(len(schema["labels"]))):
        raise ValueError("Model class order does not match the feature schema")

    evaluation_config = config["evaluation"]
    metrics = classification_metrics(
        label_indices[validation_indices],
        probabilities,
        schema["labels"],
        evaluation_config["top_k"],
        evaluation_config["calibration_bin_count"],
    )
    metrics["fit_case_count"] = int(len(fit_indices))
    metrics["validation_case_count"] = int(len(validation_indices))
    efficiency = {
        "validation_fit_seconds": validation_fit_seconds,
        "prediction_seconds": prediction_seconds,
        "validation_cases_per_second": (
            len(validation_indices) / prediction_seconds if prediction_seconds > 0 else None
        ),
    }

    print(f"Fitting final baseline on all {features.shape[0]} train cases", flush=True)
    started = time.perf_counter()
    final_model = fit_naive_bayes(features, label_indices, config["parameters"])
    final_fit_seconds = time.perf_counter() - started
    efficiency["final_fit_seconds"] = final_fit_seconds
    if not np.array_equal(final_model.classes_, np.arange(len(schema["labels"]))):
        raise ValueError("Final model class order does not match the feature schema")

    artifact_dir = _resolve(root, config["training"]["artifact_dir"])
    artifact_dir.mkdir(parents=True, exist_ok=True)
    validation_bundle = make_model_bundle(
        validation_model,
        schema,
        config_sha256,
        "internal_validation_only",
    )
    final_bundle = make_model_bundle(
        final_model,
        schema,
        config_sha256,
        "full_train_baseline",
    )
    validation_model_path = artifact_dir / "validation_model.joblib"
    final_model_path = artifact_dir / "model.joblib"
    validation_model_sha256 = save_model_bundle(validation_model_path, validation_bundle)
    final_model_sha256 = save_model_bundle(final_model_path, final_bundle)

    split_path = artifact_dir / "internal-validation-split.npz"
    _save_split(
        split_path,
        fit_indices,
        validation_indices,
        case_ids[validation_indices],
    )
    metrics_document = {
        "model_name": config["model_name"],
        "model_type": config["model_type"],
        "development_metrics": metrics,
        "efficiency": efficiency,
        "data_usage": {
            "official_train_case_count": int(features.shape[0]),
            "fit_case_count": int(len(fit_indices)),
            "internal_validation_case_count": int(len(validation_indices)),
            "calibration_used_for_fitting_or_selection": False,
            "test_used_for_fitting_or_selection": False,
        },
    }
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, metrics_document)
    artifacts = {
        "model": _artifact_record(root, final_model_path, final_model_sha256),
        "validation_model": _artifact_record(root, validation_model_path, validation_model_sha256),
        "internal_validation_split": _artifact_record(root, split_path),
        "metrics": _artifact_record(root, metrics_path),
    }
    manifest = {
        "model_name": config["model_name"],
        "model_type": config["model_type"],
        "status": "development_baseline_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "parameters": config["parameters"],
            "internal_validation": validation_config,
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "split_manifest": {
                "path": _relative(root, dataset_config.split_manifest_path),
                "sha256": file_digest(dataset_config.split_manifest_path),
            },
            "feature_schema_sha256": schema["sha256"],
            "train_features_sha256": train_outputs["features"]["sha256"],
            "train_arrays_sha256": train_outputs["arrays"]["sha256"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "development_metrics": metrics,
        "efficiency": efficiency,
        "artifacts": artifacts,
        "limitations": [
            "Metrics are from train-only internal validation, not held-out test evaluation.",
            "Calibration and test features were not used for fitting or model selection.",
            "Red-flag sensitivity and selective-risk gates are evaluated in later AI stages.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
