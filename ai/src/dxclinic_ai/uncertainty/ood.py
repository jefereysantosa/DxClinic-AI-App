import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse
from sklearn.decomposition import TruncatedSVD

from dxclinic_ai.data.source import file_digest
from dxclinic_ai.uncertainty.types import OODAssessment


def _validate_features(features: Any, name: str) -> None:
    if len(features.shape) != 2 or features.shape[0] == 0 or features.shape[1] == 0:
        raise ValueError(f"{name} must be a nonempty 2D matrix")
    values = features.data if sparse.issparse(features) else np.asarray(features)
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must contain only finite values")


def _raw_scores(
    features: Any,
    feature_mean: np.ndarray,
    feature_scale: np.ndarray,
) -> np.ndarray:
    if sparse.issparse(features):
        inverse_variance = 1 / np.square(feature_scale)
        weighted_mean = feature_mean * inverse_variance
        first = np.asarray(features.multiply(features) @ inverse_variance).ravel()
        second = np.asarray(features @ (2 * weighted_mean)).ravel()
        constant = float(np.sum(np.square(feature_mean) * inverse_variance))
        variance = (first - second + constant) / features.shape[1]
    else:
        standardized = (np.asarray(features) - feature_mean) / feature_scale
        variance = np.mean(np.square(standardized), axis=1)
    return np.sqrt(np.maximum(variance, 0.0))


@dataclass(frozen=True)
class LatentOODDetector:
    svd: Any
    component_mean: np.ndarray
    component_scale: np.ndarray
    raw_mean: np.ndarray
    raw_scale: np.ndarray
    scale_floor: float
    threshold: float
    model_version: str
    calibration_version: str
    training_case_count: int
    calibration_case_count: int
    warning_quantile: float
    latent_components: int
    method: str = "hybrid_diagonal_mahalanobis"
    age_index: int | None = None
    age_min: float | None = None
    age_max: float | None = None

    def __post_init__(self) -> None:
        if self.threshold < 0 or not np.isfinite(self.threshold):
            raise ValueError("OOD threshold must be finite and nonnegative")
        if not 0 < self.warning_quantile < 1:
            raise ValueError("warning_quantile must be between 0 and 1")
        if self.latent_components < 1:
            raise ValueError("latent_components must be positive")
        if self.training_case_count < 1 or self.calibration_case_count < 1:
            raise ValueError("OOD detector requires train and calibration cases")
        if not self.model_version or not self.calibration_version:
            raise ValueError("Model and calibration versions are required")
        if self.component_mean.shape != self.component_scale.shape:
            raise ValueError("Latent mean and scale shapes must match")
        if (
            not np.isfinite(self.component_mean).all()
            or not np.isfinite(self.component_scale).all()
        ):
            raise ValueError("Latent normalization values must be finite")
        if (self.component_scale <= 0).any():
            raise ValueError("Latent scale must be positive")
        if self.raw_mean.shape != self.raw_scale.shape:
            raise ValueError("Raw feature mean and scale shapes must match")
        if not np.isfinite(self.raw_mean).all() or not np.isfinite(self.raw_scale).all():
            raise ValueError("Raw feature normalization values must be finite")
        if (self.raw_scale <= 0).any():
            raise ValueError("Raw feature scale must be positive")
        if self.age_index is not None:
            if self.age_index < 0 or self.age_min is None or self.age_max is None:
                raise ValueError("Age range guard requires an index and both limits")
            if not np.isfinite(self.age_min) or not np.isfinite(self.age_max):
                raise ValueError("Age range limits must be finite")
            if self.age_min > self.age_max:
                raise ValueError("Age range limits are inconsistent")

    def score_samples(self, features: Any) -> np.ndarray:
        _validate_features(features, "features")
        transformed = self.svd.transform(features)
        standardized = (transformed - self.component_mean) / self.component_scale
        latent_scores = np.sqrt(np.mean(np.square(standardized), axis=1))
        raw_scores = _raw_scores(features, self.raw_mean, self.raw_scale)
        scores = np.maximum(latent_scores, raw_scores)
        if self.age_index is not None:
            if sparse.issparse(features):
                ages = features[:, self.age_index].toarray().ravel()
            else:
                ages = np.asarray(features)[:, self.age_index]
            outside = (ages < self.age_min) | (ages > self.age_max)
            scores[outside] = np.maximum(scores[outside], self.threshold)
        return scores

    def assess(self, features: Any) -> list[OODAssessment]:
        scores = self.score_samples(features)
        return [
            OODAssessment(
                score=float(score),
                threshold=self.threshold,
                is_out_of_distribution=bool(score >= self.threshold),
                model_version=self.model_version,
                calibration_version=self.calibration_version,
            )
            for score in scores
        ]

    def evaluate(self, features: Any) -> dict[str, Any]:
        scores = self.score_samples(features)
        return {
            "case_count": len(scores),
            "threshold": self.threshold,
            "warning_quantile": self.warning_quantile,
            "warning_rate": float(np.mean(scores >= self.threshold)),
            "mean_score": float(np.mean(scores)),
            "max_score": float(np.max(scores)),
            "score_quantile_95": float(np.quantile(scores, 0.95)),
        }

    def metadata(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "model_version": self.model_version,
            "calibration_version": self.calibration_version,
            "training_case_count": self.training_case_count,
            "calibration_case_count": self.calibration_case_count,
            "warning_quantile": self.warning_quantile,
            "latent_components": self.latent_components,
            "raw_feature_distance": True,
            "scale_floor": self.scale_floor,
            "threshold": self.threshold,
            "age_range_guard": (
                {
                    "feature_index": self.age_index,
                    "min": self.age_min,
                    "max": self.age_max,
                }
                if self.age_index is not None
                else None
            ),
        }


def fit_ood_detector(
    train_features: Any,
    calibration_features: Any,
    model_version: str,
    calibration_version: str,
    latent_components: int,
    warning_quantile: float,
    seed: int,
    age_index: int | None = None,
    scale_floor: float = 0.001,
) -> LatentOODDetector:
    _validate_features(train_features, "train_features")
    _validate_features(calibration_features, "calibration_features")
    if train_features.shape[1] != calibration_features.shape[1]:
        raise ValueError("Train and calibration feature counts must match")
    if isinstance(latent_components, bool) or not isinstance(latent_components, int):
        raise ValueError("latent_components must be an integer")
    component_count = min(
        latent_components,
        train_features.shape[0] - 1,
        train_features.shape[1] - 1,
    )
    if component_count < 1:
        raise ValueError("Not enough rows or features for latent OOD detection")
    if not 0 < warning_quantile < 1:
        raise ValueError("warning_quantile must be between 0 and 1")
    if not 0 < scale_floor <= 1:
        raise ValueError("scale_floor must be between 0 and 1")
    age_min = age_max = None
    if age_index is not None:
        if sparse.issparse(train_features):
            ages = train_features[:, age_index].toarray().ravel()
        else:
            ages = np.asarray(train_features)[:, age_index]
        age_min = float(np.min(ages))
        age_max = float(np.max(ages))

    svd = TruncatedSVD(
        n_components=component_count,
        n_iter=5,
        random_state=seed,
    )
    if sparse.issparse(train_features):
        raw_mean = np.asarray(train_features.mean(axis=0)).ravel()
        mean_square = np.asarray(train_features.multiply(train_features).mean(axis=0)).ravel()
    else:
        raw_mean = np.asarray(train_features).mean(axis=0)
        mean_square = np.square(np.asarray(train_features)).mean(axis=0)
    raw_scale = np.sqrt(np.clip(mean_square - np.square(raw_mean), 0, None))
    raw_scale = np.maximum(raw_scale, scale_floor)
    transformed = svd.fit_transform(train_features)
    component_mean = transformed.mean(axis=0)
    component_scale = transformed.std(axis=0)
    component_scale = np.where(component_scale > 0, component_scale, 1.0)
    calibration_transformed = svd.transform(calibration_features)
    calibration_standardized = (calibration_transformed - component_mean) / component_scale
    latent_calibration_scores = np.sqrt(np.mean(np.square(calibration_standardized), axis=1))
    raw_calibration_scores = _raw_scores(calibration_features, raw_mean, raw_scale)
    calibration_scores = np.maximum(latent_calibration_scores, raw_calibration_scores)
    threshold = float(np.quantile(calibration_scores, warning_quantile, method="higher"))
    if threshold == 0:
        threshold = np.nextafter(0.0, 1.0)
    return LatentOODDetector(
        svd=svd,
        component_mean=component_mean,
        component_scale=component_scale,
        raw_mean=raw_mean,
        raw_scale=raw_scale,
        scale_floor=scale_floor,
        threshold=threshold,
        model_version=model_version,
        calibration_version=calibration_version,
        training_case_count=train_features.shape[0],
        calibration_case_count=calibration_features.shape[0],
        warning_quantile=warning_quantile,
        latent_components=component_count,
        age_index=age_index,
        age_min=age_min,
        age_max=age_max,
    )


def save_ood(path: Path, detector: LatentOODDetector) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(
        {
            "artifact_type": "dxclinic.hybrid_ood",
            "artifact_version": 2,
            "detector": detector,
        },
        temporary,
    )
    os.replace(temporary, path)
    return file_digest(path)


def load_ood(path: Path) -> LatentOODDetector:
    bundle = joblib.load(path)
    if bundle.get("artifact_type") != "dxclinic.hybrid_ood":
        raise ValueError(f"Unexpected OOD artifact: {path}")
    detector = bundle["detector"]
    if not isinstance(detector, LatentOODDetector):
        raise ValueError("Invalid OOD detector payload")
    return detector
