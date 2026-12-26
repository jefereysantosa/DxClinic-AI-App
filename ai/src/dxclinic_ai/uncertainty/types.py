import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class AbstentionReason(StrEnum):
    OUT_OF_DISTRIBUTION = "out_of_distribution"
    EMPTY_PREDICTION_SET = "empty_prediction_set"
    PREDICTION_SET_TOO_LARGE = "prediction_set_too_large"


@dataclass(frozen=True)
class PredictionSet:
    labels: tuple[str, ...]
    alpha: float
    threshold: float

    def __post_init__(self) -> None:
        if not 0 < self.alpha < 1:
            raise ValueError("alpha must be strictly between 0 and 1")
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("Prediction-set labels must be unique")
        if not math.isfinite(self.threshold) or self.threshold < 0:
            raise ValueError("Conformal threshold must be finite and nonnegative")

    @property
    def size(self) -> int:
        return len(self.labels)

    def to_dict(self) -> dict[str, Any]:
        return {
            "labels": list(self.labels),
            "size": self.size,
            "alpha": self.alpha,
            "threshold": self.threshold,
        }


@dataclass(frozen=True)
class OODAssessment:
    score: float
    threshold: float
    is_out_of_distribution: bool
    model_version: str | None = None
    calibration_version: str | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.score) or not math.isfinite(self.threshold):
            raise ValueError("OOD score and threshold must be finite")
        if self.threshold < 0:
            raise ValueError("OOD threshold cannot be negative")
        if self.is_out_of_distribution != (self.score >= self.threshold):
            raise ValueError("OOD status is inconsistent with score and threshold")

    @property
    def status(self) -> str:
        return "out_of_distribution" if self.is_out_of_distribution else "in_distribution"

    def to_dict(self) -> dict[str, Any]:
        result = {
            "score": self.score,
            "threshold": self.threshold,
            "status": self.status,
        }
        if self.model_version is not None:
            result["model_version"] = self.model_version
        if self.calibration_version is not None:
            result["calibration_version"] = self.calibration_version
        return result


@dataclass(frozen=True)
class UncertaintyAssessment:
    prediction_set: PredictionSet | None
    ood: OODAssessment | None
    abstained: bool
    reason: AbstentionReason | None
    model_version: str
    calibration_version: str

    def __post_init__(self) -> None:
        if self.abstained and self.reason is None:
            raise ValueError("An abstained assessment requires a reason")
        if not self.abstained and self.reason is not None:
            raise ValueError("A reason is only valid when abstained")
        if not self.model_version or not self.calibration_version:
            raise ValueError("Model and calibration versions are required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "prediction_set": self.prediction_set.to_dict() if self.prediction_set else None,
            "ood": self.ood.to_dict() if self.ood else None,
            "abstained": self.abstained,
            "reason": self.reason.value if self.reason else None,
            "model_version": self.model_version,
            "calibration_version": self.calibration_version,
        }
