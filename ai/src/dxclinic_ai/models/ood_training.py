import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from dxclinic_ai.data.config import DataConfig, load_yaml, write_json
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import file_digest
from dxclinic_ai.uncertainty.config import load_uncertainty_settings
from dxclinic_ai.uncertainty.ood import fit_ood_detector, save_ood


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


def _fit_subset(features: sparse.csr_matrix, limit: int, seed: int) -> sparse.csr_matrix:
    if features.shape[0] <= limit:
        return features
    rng = np.random.default_rng(seed)
    indices = np.sort(rng.choice(features.shape[0], size=limit, replace=False))
    return features[indices].tocsr()


def _stress_fixtures(
    features: sparse.csr_matrix,
    schema: dict[str, Any],
) -> dict[str, sparse.csr_matrix]:
    rows = features.toarray()
    age_index = schema["feature_names"].index("AGE")
    evidence_count = len(schema["evidence_tokens"])
    age_shift = rows.copy()
    age_shift[:, age_index] = 1.2
    evidence_shift = rows.copy()
    evidence_shift[:, :evidence_count] = 0
    evidence_shift[:, : min(20, evidence_count)] = 1
    return {
        "age_shift": sparse.csr_matrix(age_shift),
        "evidence_shift": sparse.csr_matrix(evidence_shift),
    }


def _save_indices(path: Path, calibration: np.ndarray, audit: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        np.savez_compressed(handle, calibration_indices=calibration, audit_indices=audit)
    os.replace(temporary, path)


def run_ood_training(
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
    if conformal_manifest["status"] != "development_conformal_complete":
        raise ValueError("AI-4b conformal calibration must be complete before AI-4c")

    preprocessing = prepare_dataset(dataset_config)
    config_sha256 = _config_sha256(raw_config)
    cache_seed = ":".join(
        (
            config_sha256,
            preprocessing["cache_key"],
            baseline_manifest["training_cache_key"],
            conformal_manifest["training_cache_key"],
            file_digest(dataset_config.protocol_path),
        )
    )
    training_cache_key = hashlib.sha256(cache_seed.encode()).hexdigest()
    manifest_path = _resolve(root, raw_config["training"]["ood_manifest_path"])
    if manifest_path.is_file() and not force:
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached.get("training_cache_key") == training_cache_key and _artifacts_valid(
            root, cached
        ):
            print(f"Using cached model: {raw_config['ood']['model_name']}")
            return cached

    with _resolve(root, baseline_manifest["artifacts"]["internal_validation_split"]["path"]).open(
        "rb"
    ) as handle:
        baseline_split = np.load(handle, allow_pickle=False)
        fit_indices = baseline_split["fit_indices"]
    with _resolve(root, conformal_manifest["artifacts"]["development_split"]["path"]).open(
        "rb"
    ) as handle:
        conformal_split = np.load(handle, allow_pickle=False)
        development_calibration = conformal_split["calibration_indices"]
        development_audit = conformal_split["audit_indices"]

    train_outputs = preprocessing["partitions"]["train"]["outputs"]
    features = sparse.load_npz(_resolve(root, train_outputs["features"]["path"])).tocsr()
    schema = json.loads(
        _resolve(root, preprocessing["vocabulary"]["path"]).read_text(encoding="utf-8")
    )
    age_index = schema["feature_names"].index("AGE")
    development_train = _fit_subset(features[fit_indices], settings.fit_case_limit, settings.seed)
    print("Fitting development OOD detector", flush=True)
    development_detector = fit_ood_detector(
        development_train,
        features[development_calibration],
        baseline_manifest["model_name"],
        "ood-v1-development",
        settings.latent_components,
        settings.warning_quantile,
        settings.seed,
        age_index=age_index,
        scale_floor=settings.scale_floor,
    )
    development_metrics = development_detector.evaluate(features[development_audit])
    stress_count = min(settings.stress_fixture_count, len(development_audit))
    stress_features = _stress_fixtures(
        features[development_audit[:stress_count]],
        schema,
    )
    stress_metrics = {
        name: development_detector.evaluate(fixtures) for name, fixtures in stress_features.items()
    }

    official_outputs = preprocessing["partitions"]["calibration"]["outputs"]
    official_features = sparse.load_npz(
        _resolve(root, official_outputs["features"]["path"])
    ).tocsr()
    final_train = _fit_subset(features, settings.fit_case_limit, settings.seed)
    print("Fitting final OOD detector", flush=True)
    final_detector = fit_ood_detector(
        final_train,
        official_features,
        baseline_manifest["model_name"],
        settings.ood_model_name,
        settings.latent_components,
        settings.warning_quantile,
        settings.seed,
        age_index=age_index,
        scale_floor=settings.scale_floor,
    )
    official_metrics = final_detector.evaluate(official_features)

    artifact_dir = _resolve(root, settings.ood_artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    final_path = artifact_dir / "ood.joblib"
    development_path = artifact_dir / "development_ood.joblib"
    final_sha256 = save_ood(final_path, final_detector)
    development_sha256 = save_ood(development_path, development_detector)
    indices_path = artifact_dir / "development-indices.npz"
    _save_indices(indices_path, development_calibration, development_audit)
    metrics_document = {
        "model_name": settings.ood_model_name,
        "development_in_distribution": development_metrics,
        "development_age_shift": stress_metrics["age_shift"],
        "development_evidence_shift": stress_metrics["evidence_shift"],
        "official_calibration_diagnostics": official_metrics,
    }
    metrics_path = artifact_dir / "metrics.json"
    write_json(metrics_path, metrics_document)
    artifacts = {
        "ood_model": _artifact_record(root, final_path, final_sha256),
        "development_ood_model": _artifact_record(root, development_path, development_sha256),
        "development_indices": _artifact_record(root, indices_path),
        "metrics": _artifact_record(root, metrics_path),
    }
    manifest = {
        "model_name": settings.ood_model_name,
        "model_type": settings.ood_method,
        "status": "development_ood_complete",
        "created_at": datetime.now(UTC).isoformat(),
        "training_cache_key": training_cache_key,
        "training_config": {
            "path": _relative(root, model_config_path),
            "sha256": config_sha256,
            "latent_components": settings.latent_components,
            "warning_quantile": settings.warning_quantile,
            "scale_floor": settings.scale_floor,
            "fit_case_limit": settings.fit_case_limit,
            "stress_fixture_count": settings.stress_fixture_count,
        },
        "data_lineage": {
            "dataset": preprocessing["dataset"],
            "preprocessing_cache_key": preprocessing["cache_key"],
            "baseline_training_cache_key": baseline_manifest["training_cache_key"],
            "conformal_training_cache_key": conformal_manifest["training_cache_key"],
        },
        "evaluation_protocol": {
            "path": _relative(root, dataset_config.protocol_path),
            "sha256": file_digest(dataset_config.protocol_path),
            "final_test_status": "locked",
        },
        "development_in_distribution": development_metrics,
        "development_age_shift": stress_metrics["age_shift"],
        "development_evidence_shift": stress_metrics["evidence_shift"],
        "official_calibration_diagnostics": official_metrics,
        "detector_metadata": final_detector.metadata(),
        "artifacts": artifacts,
        "limitations": [
            "Latent OOD uses diagonal covariance rather than a full covariance estimate.",
            "The 0.95 calibration quantile is a nominal warning setting, not clinical "
            "OOD sensitivity or specificity.",
            "Synthetic stress fixtures are implementation checks, not ground-truth OOD cases.",
            "No held-out test evaluation was performed.",
        ],
    }
    write_json(manifest_path, manifest)
    return manifest
