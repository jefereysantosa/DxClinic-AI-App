import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from dxclinic_ai.data.source import file_digest
from dxclinic_ai.evaluation.probability import validate_probability_inputs
from dxclinic_ai.uncertainty.config import UncertaintySettings
from dxclinic_ai.uncertainty.conformal import SplitConformalCalibrator
from dxclinic_ai.uncertainty.metrics import selective_risk
from dxclinic_ai.uncertainty.ood import LatentOODDetector
from dxclinic_ai.uncertainty.types import (
    AbstentionReason,
    UncertaintyAssessment,
)


@dataclass(frozen=True)
class UncertaintyGate:
    conformal: SplitConformalCalibrator
    ood_detector: LatentOODDetector | None
    ood_enabled: bool
    abstain_on_ood: bool
    abstain_on_empty_prediction_set: bool

    def __post_init__(self) -> None:
        if self.ood_enabled and self.ood_detector is None:
            raise ValueError("OOD detection requires a fitted detector")

    @classmethod
    def from_settings(
        cls,
        settings: UncertaintySettings,
        conformal: SplitConformalCalibrator,
        ood_detector: LatentOODDetector | None,
    ) -> "UncertaintyGate":
        return cls(
            conformal=conformal,
            ood_detector=ood_detector if settings.ood_enabled else None,
            ood_enabled=settings.ood_enabled,
            abstain_on_ood=settings.abstain_on_ood,
            abstain_on_empty_prediction_set=settings.abstain_on_empty_prediction_set,
        )

    def assess(
        self,
        features: Any,
        probabilities: np.ndarray,
    ) -> list[UncertaintyAssessment]:
        if features.shape[0] != probabilities.shape[0]:
            raise ValueError("Features and probabilities must have the same case count")
        ood_results = (
            self.ood_detector.assess(features)
            if self.ood_enabled
            else [None] * probabilities.shape[0]
        )
        prediction_sets = self.conformal.predict_sets(probabilities)
        assessments = []
        for ood, prediction_set in zip(ood_results, prediction_sets, strict=True):
            reason = None
            if ood is not None and ood.is_out_of_distribution and self.abstain_on_ood:
                reason = AbstentionReason.OUT_OF_DISTRIBUTION
            elif prediction_set.size == 0 and self.abstain_on_empty_prediction_set:
                reason = AbstentionReason.EMPTY_PREDICTION_SET
            assessments.append(
                UncertaintyAssessment(
                    prediction_set=prediction_set,
                    ood=ood,
                    abstained=reason is not None,
                    reason=reason,
                    model_version=self.conformal.model_version,
                    calibration_version=self.conformal.calibration_version,
                )
            )
        return assessments

    def evaluate(
        self,
        y_true: np.ndarray,
        features: Any,
        probabilities: np.ndarray,
    ) -> dict[str, Any]:
        validate_probability_inputs(y_true, probabilities)
        assessments = self.assess(features, probabilities)
        sizes = np.array([item.prediction_set.size for item in assessments])
        covered = np.array(
            [
                self.conformal.labels[label] in item.prediction_set.labels
                for label, item in zip(y_true, assessments, strict=True)
            ]
        )
        abstain = np.array([item.abstained for item in assessments])
        ood_warning = np.array(
            [
                item.ood.is_out_of_distribution if item.ood is not None else False
                for item in assessments
            ]
        )
        reasons = Counter(item.reason.value for item in assessments if item.reason)
        return {
            "case_count": len(y_true),
            "alpha": self.conformal.alpha,
            "target_coverage": 1.0 - self.conformal.alpha,
            "coverage": float(np.mean(covered)),
            "mean_prediction_set_size": float(np.mean(sizes)),
            "max_prediction_set_size": int(sizes.max()),
            "empty_prediction_set_rate": float(np.mean(sizes == 0)),
            "ood_warning_rate": float(np.mean(ood_warning)),
            "abstention_rate": float(np.mean(abstain)),
            "abstention_reason_counts": dict(sorted(reasons.items())),
            "selective_risk": selective_risk(y_true, probabilities, abstain),
        }


def save_gate(path: Path, gate: UncertaintyGate) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(
        {
            "artifact_type": "dxclinic.uncertainty_gate",
            "artifact_version": 1,
            "gate": gate,
        },
        temporary,
    )
    os.replace(temporary, path)
    return file_digest(path)


def load_gate(path: Path) -> UncertaintyGate:
    bundle = joblib.load(path)
    if bundle.get("artifact_type") != "dxclinic.uncertainty_gate":
        raise ValueError(f"Unexpected uncertainty gate artifact: {path}")
    gate = bundle["gate"]
    if not isinstance(gate, UncertaintyGate):
        raise ValueError("Invalid uncertainty gate payload")
    return gate
