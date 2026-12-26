import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from sklearn.model_selection import train_test_split

from dxclinic_ai.data.config import DataConfig, load_yaml, write_json
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import file_digest
from dxclinic_ai.models.naive_bayes import load_model_bundle
from dxclinic_ai.uncertainty.config import load_uncertainty_settings
from dxclinic_ai.uncertainty.conformal import SplitConformalCalibrator, save_conformal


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


def _save_development_split(
    path: Path,
    calibration_indices: np.ndarray,
    audit_indices: np.ndarray,
    audit_case_ids: np.ndarray,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        np.savez_compressed(
            handle,
            calibration_indices=calibration_indices,
            audit_indices=audit_indices,
            audit_case_ids=audit_case_ids,
        )
    os.replace(temporary, path)


def run_conformal_training(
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
    if baseline_manifest["status"] != "development_baseline_complete":
        raise ValueError("AI-2 baseline must be complete before conformal calibration")

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(raw_config)
    cache_seed = ":".join(
        (
            config_sha256,
            preprocessing["cache_key"],
            baseline_manifest["training_cache_key"],
            file_digest(dataset_config.protocol_path),
        )
    )
    training_cache_key = hashlib.sha256(cache_seed.encode()).hexdigest()
    manifest_path = _resolve(root, raw_config["training"]["manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached model: {raw_config['model_name']}")
            return cached

    validation_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["validation_model"]["path"])
    )
    final_bundle = load_model_bundle(
        _resolve(root, baseline_manifest["artifacts"]["model"]["path"])
    )
    with _resolve(root, baseline_manifest["artifacts"]["internal_validation_split"]["path"]).open(
        "rb"
    ) as handle:
        baseline_split = np.load(handle, allow_pickle=False)
        validation_indices = baseline_split["validation_indices"]
    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    train_features = sparse.load_npz(_resolve(root, train_outputs["features"]["path"])).tocsr()
    with _resolve(root, train_outputs["arrays"]["path"]).open("rb") as handle:
        train_arrays = np.load(handle, allow_pickle=False)
        train_case_ids = train_arrays["case_ids"]
        train_label_indices = train_arrays["label_indices"]
    calibration_indices, audit_indices = train_test_split(
        validation_indices,
        test_size=settings.development_audit_fraction,
        random_state=settings.seed,
        stratify=train_label_indices[validation_indices],
    )
    calibration_indices = np.sort(calibration_indices)
    audit_indices = np.sort(audit_indices)
    print(
        f"Fitting development conformal on {len(calibration_indices)} train-only cases",
        flush=True,
    )
    development_calibrator = SplitConformalCalibrator.fit(
        train_label_indices[calibration_indices],
        validation_bundle["model"].predict_proba(train_features[calibration_indices]),
        validation_bundle["labels"],
        baseline_manifest["model_name"],
        "uncertainty-v1-development",
        settings.alpha,
        settings.allow_empty_prediction_set,
        settings.abstain_on_empty_prediction_set,
    )
    development_metrics = development_calibrator.evaluate(
        train_label_indices[audit_indices],
        validation_bundle["model"].predict_proba(train_features[audit_indices]),
    )

    official_outputs = preprocessing["partitions"]["calibration"]["outputs"]
    official_features = sparse.load_npz(
        _resolve(root, official_outputs["features"]["path"])
    ).tocsr()
    with _resolve(root, official_outputs["arrays"]["path"]).open("rb") as handle:
        official_arrays = np.load(handle, allow_pickle=False)
        official_label_indices = official_arrays["label_indices"]
    official_probabilities = final_bundle["model"].predict_proba(official_features)
    print(
        f"Fitting final conformal on {official_features.shape[0]} official calibration cases",
        flush=True,
    )
    final_calibrator = SplitConformalCalibrator.fit(
        official_label_indices,
        official_probabilities,
        final_bundle["labels"],
        baseline_manifest["model_name"],
        settings.model_name,
        settings.alpha,
        settings.allow_empty_prediction_set,
        settings.abstain_on_empty_prediction_set,
    )
    calibration_fit_diagnostics = final_calibrator.evaluate(
        official_label_indices, official_probabilities
    )

    artifact_dir = _resolve(root, settings.artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    final_model_path = artifact_dir / "conformal.joblib"
    development_model_path = artifact_dir / "development_conformal.joblib"
    final_sha256 = save_conformal(final_model_path, final_calibrator)
    development_sha256 = save_conformal(development_model_path, development_calibrator)
    split_path = artifact_dir / "development-split.npz"
    _save_development_split(
        split_path,
        calibration_indices,
        audit_indices,
        train_case_ids[audit_indices],
    )
    metrics_document = {
        "model_name": settings.model_name,
        "development_audit": development_metrics,
        "calibration_fit_diagnostics": calibration_fit_diagnostics,
    }
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, metrics_document)
    artifacts = {
        "conformal_model": _artifact_record(root, final_model_path, final_sha256),
        "development_conformal_model": _artifact_record(
            root, development_model_path, development_sha256
        ),
        "development_split": _artifact_record(root, split_path),
        "metrics": _artifact_record(root, metrics_path),
    }
    manifest = {
        "model_name": settings.model_name,
        "model_type": "split_conformal",
        "status": "development_conformal_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "alpha": settings.alpha,
            "nonconformity": settings.nonconformity,
            "quantile_method": settings.quantile_method,
            "quantile_overflow": settings.quantile_overflow,
            "development_audit_fraction": settings.development_audit_fraction,
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "baseline_manifest": {
                "path": _relative(root, baseline_manifest_path),
                "sha256": file_digest(baseline_manifest_path),
            },
            "baseline_training_cache_key": baseline_manifest["training_cache_key"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "development_audit": development_metrics,
        "calibration_fit_diagnostics": calibration_fit_diagnostics,
        "artifacts": artifacts,
        "limitations": [
            "Development coverage is measured on an audit split from train-only "
            "internal validation.",
            "Official calibration diagnostics use the same cases that formed the quantile "
            "and are not independent coverage estimates.",
            "OOD detection is implemented separately in AI-4c.",
            "No held-out test evaluation was performed.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
