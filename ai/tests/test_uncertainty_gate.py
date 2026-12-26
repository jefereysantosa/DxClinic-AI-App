import numpy as np
import pytest

from dxclinic_ai.uncertainty.conformal import SplitConformalCalibrator
from dxclinic_ai.uncertainty.gate import UncertaintyGate, load_gate, save_gate
from dxclinic_ai.uncertainty.types import AbstentionReason, OODAssessment


class StaticOOD:
    def __init__(self, is_out):
        self.is_out = is_out

    def assess(self, features):
        score = 0.9 if self.is_out else 0.1
        return [
            OODAssessment(
                score=score,
                threshold=0.5,
                is_out_of_distribution=self.is_out,
                model_version="model-v1",
                calibration_version="ood-v1",
            )
            for _ in range(features.shape[0])
        ]


def calibrator():
    return SplitConformalCalibrator.fit(
        np.array([0, 0, 0, 0]),
        np.array([[0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.6, 0.4]]),
        ["A", "B"],
        "model-v1",
        "conformal-v1",
        0.5,
        True,
        True,
    )


def probabilities():
    return np.array([[0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.6, 0.4]])


def test_empty_prediction_set_abstains_when_ood_is_not_detected():
    gate = UncertaintyGate(calibrator(), StaticOOD(False), True, True, True)

    assessments = gate.assess(np.ones((4, 2)), probabilities())

    assert [item.abstained for item in assessments] == [False, False, False, True]
    assert assessments[-1].reason == AbstentionReason.EMPTY_PREDICTION_SET
    assert assessments[-1].ood.status == "in_distribution"
    assert assessments[-1].ood.model_version == "model-v1"


def test_ood_abstains_even_when_prediction_set_is_not_empty():
    gate = UncertaintyGate(calibrator(), StaticOOD(True), True, True, True)

    assessments = gate.assess(np.ones((4, 2)), probabilities())

    assert all(item.abstained for item in assessments)
    assert all(item.reason == AbstentionReason.OUT_OF_DISTRIBUTION for item in assessments)
    assert assessments[0].prediction_set.size == 1


def test_ood_reason_has_priority_over_empty_prediction_set():
    gate = UncertaintyGate(calibrator(), StaticOOD(True), True, True, True)

    last = gate.assess(np.ones((4, 2)), probabilities())[-1]

    assert last.prediction_set.size == 0
    assert last.reason == AbstentionReason.OUT_OF_DISTRIBUTION


def test_ood_can_be_disabled_without_losing_conformal_abstention():
    gate = UncertaintyGate(calibrator(), None, False, False, True)

    assessments = gate.assess(np.ones((4, 2)), probabilities())

    assert assessments[-1].reason == AbstentionReason.EMPTY_PREDICTION_SET
    assert assessments[-1].ood is None


def test_enabled_ood_requires_a_detector():
    with pytest.raises(ValueError, match="requires a fitted detector"):
        UncertaintyGate(calibrator(), None, True, True, True)


def test_gate_evaluation_reports_joint_metrics():
    gate = UncertaintyGate(calibrator(), StaticOOD(False), True, True, True)
    labels = np.array([0, 0, 0, 0])

    metrics = gate.evaluate(labels, np.ones((4, 2)), probabilities())

    assert metrics["coverage"] == 0.75
    assert metrics["mean_prediction_set_size"] == 0.75
    assert metrics["empty_prediction_set_rate"] == 0.25
    assert metrics["ood_warning_rate"] == 0.0
    assert metrics["abstention_rate"] == 0.25
    assert metrics["abstention_reason_counts"] == {"empty_prediction_set": 1}
    assert metrics["selective_risk"]["top_1_error"] == 0.0


def test_gate_evaluation_handles_full_abstention():
    gate = UncertaintyGate(calibrator(), StaticOOD(True), True, True, True)
    labels = np.array([0, 0, 0, 0])

    metrics = gate.evaluate(labels, np.ones((4, 2)), probabilities())

    assert metrics["abstention_rate"] == 1.0
    assert metrics["ood_warning_rate"] == 1.0
    assert metrics["abstention_reason_counts"] == {"out_of_distribution": 4}
    assert metrics["selective_risk"]["top_1_error"] is None


def test_gate_serialization_roundtrip(tmp_path):
    gate = UncertaintyGate(calibrator(), StaticOOD(False), True, True, True)
    path = tmp_path / "gate.joblib"

    save_gate(path, gate)
    loaded = load_gate(path)
    assessments = loaded.assess(np.ones((4, 2)), probabilities())

    assert assessments[-1].reason == AbstentionReason.EMPTY_PREDICTION_SET
    assert assessments[-1].calibration_version == "conformal-v1"
