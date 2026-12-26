import numpy as np
import pytest

from dxclinic_ai.uncertainty.metrics import (
    nonconformity_scores,
    prediction_set_sizes,
    selective_risk,
    summarize_prediction_sets,
)


def test_nonconformity_uses_the_true_class_probability():
    labels = np.array([0, 1])
    probabilities = np.array([[0.8, 0.2], [0.4, 0.6]])

    assert np.allclose(nonconformity_scores(labels, probabilities), [0.2, 0.4])


def test_prediction_set_sizes_and_summary_follow_the_threshold():
    labels = np.array([0, 1])
    probabilities = np.array([[0.8, 0.2], [0.4, 0.6]])

    assert np.array_equal(prediction_set_sizes(probabilities, 0.35), [1, 0])
    summary = summarize_prediction_sets(labels, probabilities, 0.35)
    assert summary == {
        "coverage": 0.5,
        "mean_size": 0.5,
        "max_size": 1,
        "empty_set_rate": 0.5,
    }


def test_threshold_one_returns_every_class():
    probabilities = np.array([[0.8, 0.2], [0.4, 0.6]])

    assert np.array_equal(prediction_set_sizes(probabilities, 1.0), [2, 2])


def test_selective_risk_is_computed_only_on_covered_cases():
    labels = np.array([0, 1, 0, 1])
    probabilities = np.array([[0.8, 0.2], [0.3, 0.7], [0.4, 0.6], [0.2, 0.8]])
    abstain = np.array([False, True, False, True])

    result = selective_risk(labels, probabilities, abstain)

    assert result["top_1_error"] == 0.5
    assert result["coverage"] == 0.5
    assert result["covered_case_count"] == 2
    assert result["abstention_rate"] == 0.5


def test_selective_risk_is_unknown_when_every_case_is_abstained():
    labels = np.array([0, 1])
    probabilities = np.array([[0.8, 0.2], [0.4, 0.6]])

    result = selective_risk(labels, probabilities, np.array([True, True]))

    assert result["top_1_error"] is None
    assert result["coverage"] == 0.0
    assert result["abstention_rate"] == 1.0


def test_invalid_probability_rows_are_rejected():
    with pytest.raises(ValueError, match="sum to one"):
        nonconformity_scores(np.array([0]), np.array([[0.5, 0.2]]))


def test_invalid_threshold_and_abstention_mask_are_rejected():
    probabilities = np.array([[0.8, 0.2]])
    with pytest.raises(ValueError, match="between 0 and 1"):
        prediction_set_sizes(probabilities, 1.1)
    with pytest.raises(ValueError, match="boolean"):
        selective_risk(np.array([0]), probabilities, np.array([1]))
