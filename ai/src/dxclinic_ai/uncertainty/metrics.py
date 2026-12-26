from typing import Any

import numpy as np

from dxclinic_ai.evaluation.probability import (
    validate_probability_inputs,
    validate_probability_matrix,
)


def nonconformity_scores(y_true: np.ndarray, probabilities: np.ndarray) -> np.ndarray:
    validate_probability_inputs(y_true, probabilities)
    true_probabilities = probabilities[np.arange(len(y_true)), y_true]
    return 1.0 - true_probabilities


def prediction_set_sizes(probabilities: np.ndarray, threshold: float) -> np.ndarray:
    validate_probability_matrix(probabilities)
    if not 0 <= threshold <= 1:
        raise ValueError("Conformal threshold must be between 0 and 1")
    return (probabilities >= 1.0 - threshold).sum(axis=1).astype(int)


def summarize_prediction_sets(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    threshold: float,
) -> dict[str, Any]:
    scores = nonconformity_scores(y_true, probabilities)
    sizes = prediction_set_sizes(probabilities, threshold)
    return {
        "coverage": float(np.mean(scores <= threshold)),
        "mean_size": float(np.mean(sizes)),
        "max_size": int(sizes.max()),
        "empty_set_rate": float(np.mean(sizes == 0)),
    }


def selective_risk(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    abstain_mask: np.ndarray,
) -> dict[str, Any]:
    validate_probability_inputs(y_true, probabilities)
    if abstain_mask.ndim != 1 or abstain_mask.dtype != bool:
        raise ValueError("Abstention mask must be a 1D boolean array")
    if len(abstain_mask) != len(y_true):
        raise ValueError("Abstention mask must match the case count")
    covered = ~abstain_mask
    covered_count = int(covered.sum())
    risk = None
    if covered_count:
        predictions = probabilities.argmax(axis=1)
        risk = float(np.mean(predictions[covered] != y_true[covered]))
    return {
        "top_1_error": risk,
        "coverage": float(np.mean(covered)),
        "covered_case_count": covered_count,
        "abstention_rate": float(np.mean(abstain_mask)),
    }
