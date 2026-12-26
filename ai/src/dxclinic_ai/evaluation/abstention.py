from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np

from dxclinic_ai.evaluation.probability import validate_probability_inputs
from dxclinic_ai.uncertainty.gate import UncertaintyGate
from dxclinic_ai.uncertainty.metrics import selective_risk


class AbstentionVariant(StrEnum):
    NO_GATE = "no_gate"
    CONFORMAL_ONLY = "conformal_only"
    OOD_ONLY = "ood_only"
    FULL = "full"


@dataclass(frozen=True)
class CaseOutcomes:
    sizes: np.ndarray
    covered: np.ndarray
    abstain: np.ndarray
    ood_warning: np.ndarray
    top_1_error: np.ndarray


def _case_outcomes(
    y_true: np.ndarray,
    features: Any,
    probabilities: np.ndarray,
    gate: UncertaintyGate,
    variant: AbstentionVariant,
) -> CaseOutcomes:
    if features.shape[0] != probabilities.shape[0]:
        raise ValueError("Features and probabilities must have the same case count")
    validate_probability_inputs(y_true, probabilities)
    predictions = probabilities.argmax(axis=1)
    top_1_error = predictions != y_true
    case_count = len(y_true)
    label_count = probabilities.shape[1]

    if variant == AbstentionVariant.FULL:
        assessments = gate.assess(features, probabilities)
        sizes = np.array([item.prediction_set.size for item in assessments])
        covered = np.array(
            [
                gate.conformal.labels[label] in item.prediction_set.labels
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
    elif variant == AbstentionVariant.CONFORMAL_ONLY:
        prediction_sets = gate.conformal.predict_sets(probabilities)
        sizes = np.array([item.size for item in prediction_sets])
        covered = np.array(
            [
                gate.conformal.labels[label] in item.labels
                for label, item in zip(y_true, prediction_sets, strict=True)
            ]
        )
        abstain = (sizes == 0) & gate.abstain_on_empty_prediction_set
        ood_warning = np.zeros(case_count, dtype=bool)
    elif variant == AbstentionVariant.OOD_ONLY:
        if not gate.ood_enabled or gate.ood_detector is None:
            raise ValueError("OOD-only evaluation requires a fitted detector")
        ood_results = gate.ood_detector.assess(features)
        sizes = np.full(case_count, label_count, dtype=int)
        covered = np.ones(case_count, dtype=bool)
        ood_warning = np.array([item.is_out_of_distribution for item in ood_results])
        abstain = ood_warning & gate.abstain_on_ood
    elif variant == AbstentionVariant.NO_GATE:
        sizes = np.full(case_count, label_count, dtype=int)
        covered = np.ones(case_count, dtype=bool)
        abstain = np.zeros(case_count, dtype=bool)
        ood_warning = np.zeros(case_count, dtype=bool)
    else:
        raise ValueError(f"Unknown abstention variant: {variant}")

    return CaseOutcomes(sizes, covered, abstain, ood_warning, top_1_error)


def _summarize(outcomes: CaseOutcomes) -> dict[str, Any]:
    return {
        "case_count": len(outcomes.sizes),
        "coverage": float(np.mean(outcomes.covered)),
        "mean_prediction_set_size": float(np.mean(outcomes.sizes)),
        "max_prediction_set_size": int(outcomes.sizes.max()),
        "empty_prediction_set_rate": float(np.mean(outcomes.sizes == 0)),
        "ood_warning_rate": float(np.mean(outcomes.ood_warning)),
        "abstention_rate": float(np.mean(outcomes.abstain)),
    }


def _summarize_with_labels(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    outcomes: CaseOutcomes,
) -> dict[str, Any]:
    summary = _summarize(outcomes)
    summary["selective_risk"] = selective_risk(y_true, probabilities, outcomes.abstain)
    return summary


def _subset(outcomes: CaseOutcomes, indices: np.ndarray) -> CaseOutcomes:
    return CaseOutcomes(
        sizes=outcomes.sizes[indices],
        covered=outcomes.covered[indices],
        abstain=outcomes.abstain[indices],
        ood_warning=outcomes.ood_warning[indices],
        top_1_error=outcomes.top_1_error[indices],
    )


def point_abstention_metrics(
    y_true: np.ndarray,
    features: Any,
    probabilities: np.ndarray,
    gate: UncertaintyGate,
    variant: AbstentionVariant,
) -> dict[str, Any]:
    outcomes = _case_outcomes(y_true, features, probabilities, gate, variant)
    return _summarize_with_labels(y_true, probabilities, outcomes)


def evaluate_abstention_variant(
    y_true: np.ndarray,
    features: Any,
    probabilities: np.ndarray,
    gate: UncertaintyGate,
    variant: AbstentionVariant,
    bootstrap_repetitions: int,
    seed: int,
) -> dict[str, Any]:
    if isinstance(bootstrap_repetitions, bool) or not isinstance(bootstrap_repetitions, int):
        raise ValueError("bootstrap_repetitions must be an integer")
    if bootstrap_repetitions < 1:
        raise ValueError("bootstrap_repetitions must be positive")
    outcomes = _case_outcomes(y_true, features, probabilities, gate, variant)
    point = _summarize_with_labels(y_true, probabilities, outcomes)
    rng = np.random.default_rng(seed)
    sampled: dict[str, list[float | None]] = {
        "coverage": [],
        "mean_prediction_set_size": [],
        "empty_prediction_set_rate": [],
        "ood_warning_rate": [],
        "abstention_rate": [],
        "selective_risk": [],
    }
    for _ in range(bootstrap_repetitions):
        indices = rng.integers(0, len(y_true), len(y_true))
        replicate = _subset(outcomes, indices)
        summary = _summarize_with_labels(y_true[indices], probabilities[indices], replicate)
        for name in sampled:
            if name == "selective_risk":
                sampled[name].append(summary["selective_risk"]["top_1_error"])
            else:
                sampled[name].append(summary[name])

    intervals = {}
    for name, values in sampled.items():
        point_value = (
            point[name] if name != "selective_risk" else point["selective_risk"]["top_1_error"]
        )
        numeric = [value for value in values if value is not None]
        if not numeric:
            intervals[name] = {
                "point": point_value,
                "lower": None,
                "upper": None,
                "confidence_level": 0.95,
            }
        else:
            lower, upper = np.quantile(numeric, [0.025, 0.975])
            intervals[name] = {
                "point": point_value,
                "lower": float(lower),
                "upper": float(upper),
                "confidence_level": 0.95,
            }
    return {"point": point, "confidence_interval_95": intervals}
