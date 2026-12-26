import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from dxclinic_ai.data.source import file_digest
from dxclinic_ai.evaluation.probability import (
    validate_probability_inputs,
    validate_probability_matrix,
)
from dxclinic_ai.uncertainty.metrics import nonconformity_scores, selective_risk
from dxclinic_ai.uncertainty.types import (
    AbstentionReason,
    PredictionSet,
    UncertaintyAssessment,
)


def split_conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    if scores.ndim != 1 or len(scores) == 0:
        raise ValueError("Calibration scores must be a nonempty 1D array")
    if not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
        raise ValueError("Nonconformity scores must be finite and between 0 and 1")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be strictly between 0 and 1")
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    if rank > len(scores):
        raise ValueError(
            f"Insufficient calibration cases for alpha={alpha}: need rank {rank}, "
            f"but only {len(scores)} cases are available"
        )
    return float(np.sort(scores)[rank - 1])


@dataclass(frozen=True)
class SplitConformalCalibrator:
    labels: tuple[str, ...]
    alpha: float
    threshold: float
    calibration_case_count: int
    model_version: str
    calibration_version: str
    allow_empty_prediction_set: bool
    abstain_on_empty_prediction_set: bool
    nonconformity: str = "one_minus_true_probability"
    quantile_method: str = "higher"

    def __post_init__(self) -> None:
        if not self.labels or len(set(self.labels)) != len(self.labels):
            raise ValueError("Calibrator labels must be nonempty and unique")
        if not 0 < self.alpha < 1:
            raise ValueError("alpha must be strictly between 0 and 1")
        if not math.isfinite(self.threshold) or not 0 <= self.threshold <= 1:
            raise ValueError("Conformal threshold must be between 0 and 1")
        if self.calibration_case_count < 1:
            raise ValueError("Calibrator requires at least one calibration case")
        if not self.model_version or not self.calibration_version:
            raise ValueError("Model and calibration versions are required")

    @classmethod
    def fit(
        cls,
        y_true: np.ndarray,
        probabilities: np.ndarray,
        labels: list[str],
        model_version: str,
        calibration_version: str,
        alpha: float,
        allow_empty_prediction_set: bool,
        abstain_on_empty_prediction_set: bool,
    ) -> "SplitConformalCalibrator":
        validate_probability_inputs(y_true, probabilities)
        if probabilities.shape[1] != len(labels):
            raise ValueError("Probability columns and labels must match")
        threshold = split_conformal_quantile(nonconformity_scores(y_true, probabilities), alpha)
        return cls(
            labels=tuple(labels),
            alpha=alpha,
            threshold=threshold,
            calibration_case_count=len(y_true),
            model_version=model_version,
            calibration_version=calibration_version,
            allow_empty_prediction_set=allow_empty_prediction_set,
            abstain_on_empty_prediction_set=abstain_on_empty_prediction_set,
        )

    def predict_sets(self, probabilities: np.ndarray) -> list[PredictionSet]:
        validate_probability_matrix(probabilities)
        if probabilities.shape[1] != len(self.labels):
            raise ValueError("Probability columns and calibrator labels must match")
        results = []
        for row in probabilities:
            indices = np.flatnonzero(row >= 1.0 - self.threshold)
            if len(indices) == 0 and not self.allow_empty_prediction_set:
                indices = np.array([int(np.argmax(row))])
            ordered = sorted(indices, key=lambda index: (-row[index], self.labels[index]))
            results.append(
                PredictionSet(
                    labels=tuple(self.labels[index] for index in ordered),
                    alpha=self.alpha,
                    threshold=self.threshold,
                )
            )
        return results

    def assess(self, probabilities: np.ndarray) -> list[UncertaintyAssessment]:
        assessments = []
        for prediction_set in self.predict_sets(probabilities):
            abstained = prediction_set.size == 0 and self.abstain_on_empty_prediction_set
            assessments.append(
                UncertaintyAssessment(
                    prediction_set=prediction_set,
                    ood=None,
                    abstained=abstained,
                    reason=(AbstentionReason.EMPTY_PREDICTION_SET if abstained else None),
                    model_version=self.model_version,
                    calibration_version=self.calibration_version,
                )
            )
        return assessments

    def evaluate(
        self,
        y_true: np.ndarray,
        probabilities: np.ndarray,
    ) -> dict[str, Any]:
        validate_probability_inputs(y_true, probabilities)
        prediction_sets = self.predict_sets(probabilities)
        sizes = np.array([prediction_set.size for prediction_set in prediction_sets])
        covered = np.array(
            [
                self.labels[label] in prediction_set.labels
                for label, prediction_set in zip(y_true, prediction_sets, strict=True)
            ]
        )
        abstain = (
            (sizes == 0)
            if self.abstain_on_empty_prediction_set
            else np.zeros(len(y_true), dtype=bool)
        )
        return {
            "case_count": len(y_true),
            "alpha": self.alpha,
            "target_coverage": 1.0 - self.alpha,
            "coverage": float(np.mean(covered)),
            "mean_prediction_set_size": float(np.mean(sizes)),
            "max_prediction_set_size": int(sizes.max()),
            "empty_prediction_set_rate": float(np.mean(sizes == 0)),
            "abstention_rate": float(np.mean(abstain)),
            "selective_risk": selective_risk(y_true, probabilities, abstain),
        }


def save_conformal(path: Path, calibrator: SplitConformalCalibrator) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(
        {
            "artifact_type": "dxclinic.split_conformal",
            "artifact_version": 1,
            "calibrator": calibrator,
        },
        temporary,
    )
    os.replace(temporary, path)
    return file_digest(path)


def load_conformal(path: Path) -> SplitConformalCalibrator:
    bundle = joblib.load(path)
    if bundle.get("artifact_type") != "dxclinic.split_conformal":
        raise ValueError(f"Unexpected conformal artifact: {path}")
    calibrator = bundle["calibrator"]
    if not isinstance(calibrator, SplitConformalCalibrator):
        raise ValueError("Invalid calibrator payload")
    return calibrator
