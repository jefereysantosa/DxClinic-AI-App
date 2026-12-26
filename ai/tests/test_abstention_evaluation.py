import numpy as np
import pytest

from dxclinic_ai.evaluation.abstention import (
    AbstentionVariant,
    evaluate_abstention_variant,
    point_abstention_metrics,
)
from dxclinic_ai.uncertainty.conformal import SplitConformalCalibrator
from dxclinic_ai.uncertainty.gate import UncertaintyGate
from dxclinic_ai.uncertainty.types import OODAssessment


class StaticOOD:
    def __init__(self, is_out):
        self.is_out = is_out

    def assess(self, features):
        score = 0.9 if self.is_out else 0.1
        return [OODAssessment(score, 0.5, self.is_out) for _ in range(features.shape[0])]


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


def test_no_gate_returns_full_coverage_without_abstention():
    result = point_abstention_metrics(
        np.array([0, 0, 0, 0]),
        np.ones((4, 2)),
        probabilities(),
        UncertaintyGate(calibrator(), StaticOOD(False), True, True, True),
        AbstentionVariant.NO_GATE,
    )

    assert result["coverage"] == 1.0
    assert result["abstention_rate"] == 0.0
    assert result["selective_risk"]["top_1_error"] == 0.0


def test_conformal_only_ignores_ood_detector_results():
    result = point_abstention_metrics(
        np.array([0, 0, 0, 0]),
        np.ones((4, 2)),
        probabilities(),
        UncertaintyGate(calibrator(), StaticOOD(True), True, True, True),
        AbstentionVariant.CONFORMAL_ONLY,
    )

    assert result["coverage"] == 0.75
    assert result["abstention_rate"] == 0.25
    assert result["ood_warning_rate"] == 0.0


def test_ood_only_abstains_on_ood_without_conformal_filtering():
    result = point_abstention_metrics(
        np.array([0, 0, 0, 0]),
        np.ones((4, 2)),
        probabilities(),
        UncertaintyGate(calibrator(), StaticOOD(True), True, True, True),
        AbstentionVariant.OOD_ONLY,
    )

    assert result["coverage"] == 1.0
    assert result["ood_warning_rate"] == 1.0
    assert result["abstention_rate"] == 1.0
    assert result["selective_risk"]["top_1_error"] is None


def test_full_gate_combines_conformal_and_ood_abstention():
    result = point_abstention_metrics(
        np.array([0, 0, 0, 0]),
        np.ones((4, 2)),
        probabilities(),
        UncertaintyGate(calibrator(), StaticOOD(True), True, True, True),
        AbstentionVariant.FULL,
    )

    assert result["coverage"] == 0.75
    assert result["abstention_rate"] == 1.0
    assert result["ood_warning_rate"] == 1.0
    assert result["selective_risk"]["top_1_error"] is None


def test_bootstrap_is_deterministic_and_has_interval_structure():
    gate = UncertaintyGate(calibrator(), StaticOOD(False), True, True, True)
    labels = np.array([0, 0, 0, 0])
    features = np.ones((4, 2))
    inputs = (labels, features, probabilities(), gate, AbstentionVariant.FULL, 40, 2026)

    first = evaluate_abstention_variant(*inputs)
    second = evaluate_abstention_variant(*inputs)

    assert first == second
    interval = first["confidence_interval_95"]["coverage"]
    assert interval["confidence_level"] == 0.95
    assert interval["lower"] <= interval["upper"]
    assert interval["lower"] <= interval["point"] <= interval["upper"]


def test_full_abstention_returns_unknown_risk_interval():
    result = evaluate_abstention_variant(
        np.array([0, 0, 0, 0]),
        np.ones((4, 2)),
        probabilities(),
        UncertaintyGate(calibrator(), StaticOOD(True), True, True, True),
        AbstentionVariant.FULL,
        10,
        2026,
    )

    interval = result["confidence_interval_95"]["selective_risk"]
    assert interval["point"] is None
    assert interval["lower"] is None
    assert interval["upper"] is None


def test_ood_only_requires_detector_and_bootstrap_requires_positive_count():
    with pytest.raises(ValueError, match="requires a fitted detector"):
        point_abstention_metrics(
            np.array([0]),
            np.ones((1, 2)),
            np.array([[0.9, 0.1]]),
            UncertaintyGate(calibrator(), None, False, False, True),
            AbstentionVariant.OOD_ONLY,
        )
    with pytest.raises(ValueError, match="positive"):
        evaluate_abstention_variant(
            np.array([0]),
            np.ones((1, 2)),
            np.array([[0.9, 0.1]]),
            UncertaintyGate(calibrator(), StaticOOD(False), True, True, True),
            AbstentionVariant.FULL,
            0,
            2026,
        )
