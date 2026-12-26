from typing import Any

import numpy as np
from sklearn.metrics import classification_report, f1_score, log_loss

from dxclinic_ai.evaluation.probability import (
    validate_probability_inputs as _validate_inputs,
)


def top_k_recall(y_true: np.ndarray, probabilities: np.ndarray, k: int) -> float:
    _validate_inputs(y_true, probabilities)
    if k < 1:
        raise ValueError("k must be positive")
    k = min(k, probabilities.shape[1])
    order = np.argsort(-probabilities, axis=1, kind="stable")
    top_k = order[:, :k]
    hits = (top_k == y_true[:, None]).any(axis=1)
    return float(np.mean(hits))


def multiclass_brier_score(y_true: np.ndarray, probabilities: np.ndarray) -> float:
    _validate_inputs(y_true, probabilities)
    true_probabilities = probabilities[np.arange(len(y_true)), y_true]
    squared_probabilities = np.square(probabilities).sum(axis=1)
    return float(np.mean(1 - 2 * true_probabilities + squared_probabilities))


def expected_calibration_error(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    bin_count: int,
) -> dict[str, Any]:
    _validate_inputs(y_true, probabilities)
    if bin_count < 2:
        raise ValueError("Calibration bin count must be at least two")
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == y_true
    bin_indices = np.minimum((confidence * bin_count).astype(int), bin_count - 1)
    ece = 0.0
    bins = []
    for index in range(bin_count):
        mask = bin_indices == index
        count = int(mask.sum())
        if count == 0:
            continue
        bin_accuracy = float(correct[mask].mean())
        bin_confidence = float(confidence[mask].mean())
        ece += count / len(y_true) * abs(bin_accuracy - bin_confidence)
        bins.append(
            {
                "lower": index / bin_count,
                "upper": (index + 1) / bin_count,
                "case_count": count,
                "accuracy": bin_accuracy,
                "mean_confidence": bin_confidence,
            }
        )
    return {
        "method": "top_label_equal_width",
        "bin_count": bin_count,
        "expected_calibration_error": float(ece),
        "bins": bins,
    }


def classification_metrics(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    labels: list[str],
    top_ks: list[int],
    calibration_bin_count: int,
) -> dict[str, Any]:
    _validate_inputs(y_true, probabilities)
    if probabilities.shape[1] != len(labels):
        raise ValueError("Probability columns and labels must match")
    predictions = probabilities.argmax(axis=1)
    return {
        "case_count": int(len(y_true)),
        "label_count": len(labels),
        "top_k_recall": {str(k): top_k_recall(y_true, probabilities, k) for k in top_ks},
        "macro_f1": float(f1_score(y_true, predictions, average="macro", zero_division=0)),
        "multiclass_brier_score": multiclass_brier_score(y_true, probabilities),
        "log_loss": float(log_loss(y_true, probabilities, labels=np.arange(len(labels)))),
        "calibration": expected_calibration_error(y_true, probabilities, calibration_bin_count),
        "classification_report": classification_report(
            y_true,
            predictions,
            labels=np.arange(len(labels)),
            target_names=labels,
            output_dict=True,
            zero_division=0,
        ),
    }
