import numpy as np
import pytest

from dxclinic_ai.uncertainty.conformal import (
    SplitConformalCalibrator,
    load_conformal,
    save_conformal,
    split_conformal_quantile,
)
from dxclinic_ai.uncertainty.types import AbstentionReason


def calibration_inputs():
    labels = np.array([0, 0, 0, 0])
    probabilities = np.array([[0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.6, 0.4]])
    return labels, probabilities


def fitted_calibrator(allow_empty=True):
    labels, probabilities = calibration_inputs()
    return SplitConformalCalibrator.fit(
        labels,
        probabilities,
        ["A", "B"],
        "model-v1",
        "calibration-v1",
        0.5,
        allow_empty,
        True,
    )


def test_higher_quantile_uses_the_finite_sample_rank():
    scores = np.array([0.4, 0.1, 0.3, 0.2])

    assert split_conformal_quantile(scores, 0.5) == 0.3
    assert split_conformal_quantile(scores, 0.25) == 0.4


def test_quantile_rejects_insufficient_calibration_cases():
    with pytest.raises(ValueError, match="Insufficient calibration"):
        split_conformal_quantile(np.array([0.2]), 0.1)


def test_fit_and_predict_sets_follow_the_conformal_definition():
    _, probabilities = calibration_inputs()
    calibrator = fitted_calibrator()

    assert calibrator.threshold == pytest.approx(0.3)
    prediction_sets = calibrator.predict_sets(probabilities)
    assert [item.labels for item in prediction_sets] == [
        ("A",),
        ("A",),
        ("A",),
        (),
    ]


def test_empty_prediction_set_causes_abstention_with_version_lineage():
    _, probabilities = calibration_inputs()
    assessments = fitted_calibrator().assess(probabilities)

    assert assessments[-1].abstained is True
    assert assessments[-1].reason == AbstentionReason.EMPTY_PREDICTION_SET
    assert assessments[-1].ood is None
    assert assessments[-1].model_version == "model-v1"
    assert assessments[-1].calibration_version == "calibration-v1"


def test_empty_set_can_be_conservatively_replaced_with_top_one():
    _, probabilities = calibration_inputs()
    prediction_sets = fitted_calibrator(allow_empty=False).predict_sets(probabilities)

    assert all(item.size == 1 for item in prediction_sets)
    assert all(item.labels == ("A",) for item in prediction_sets)


def test_evaluation_reports_coverage_size_risk_and_abstention():
    labels, probabilities = calibration_inputs()
    metrics = fitted_calibrator().evaluate(labels, probabilities)

    assert metrics["case_count"] == 4
    assert metrics["target_coverage"] == 0.5
    assert metrics["coverage"] == 0.75
    assert metrics["mean_prediction_set_size"] == 0.75
    assert metrics["max_prediction_set_size"] == 1
    assert metrics["empty_prediction_set_rate"] == 0.25
    assert metrics["abstention_rate"] == 0.25
    assert metrics["selective_risk"]["top_1_error"] == 0.0
    assert metrics["selective_risk"]["coverage"] == 0.75


def test_serialization_roundtrip_preserves_predictions(tmp_path):
    _, probabilities = calibration_inputs()
    calibrator = fitted_calibrator()
    path = tmp_path / "conformal.joblib"

    save_conformal(path, calibrator)
    loaded = load_conformal(path)

    assert loaded.labels == calibrator.labels
    assert loaded.threshold == calibrator.threshold
    assert loaded.calibration_version == calibrator.calibration_version
    assert [item.labels for item in loaded.predict_sets(probabilities)] == [
        item.labels for item in calibrator.predict_sets(probabilities)
    ]


def test_invalid_probability_rows_are_rejected_by_predict_sets():
    with pytest.raises(ValueError, match="sum to one"):
        fitted_calibrator().predict_sets(np.array([[0.5, 0.2]]))
