import ast
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class AnchorModel:
    labels: tuple[str, ...]
    reliability: float
    likelihood_ratio: float
    case_count: int
    correct_count: int
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "reliability": self.reliability,
            "likelihood_ratio": self.likelihood_ratio,
            "case_count": self.case_count,
            "correct_count": self.correct_count,
            "source": self.source,
        }


def anchor_from_differential(raw_differential: str) -> str | None:
    parsed = ast.literal_eval(raw_differential)
    if not parsed:
        return None
    return parsed[0][0]


def fit_anchor_model(
    labels: np.ndarray,
    differentials: np.ndarray,
    indices: np.ndarray,
    schema_labels: list[str],
    smoothing: float,
    reliability_clip: list[float],
) -> AnchorModel:
    if smoothing <= 0 or len(reliability_clip) != 2:
        raise ValueError("Anchor smoothing and reliability clip are invalid")
    correct = 0
    for index in indices:
        anchor = anchor_from_differential(str(differentials[index]))
        if anchor is not None and anchor not in schema_labels:
            raise ValueError(f"Unknown anchor label: {anchor}")
        correct += int(anchor == labels[index])
    reliability = (correct + smoothing) / (len(indices) + 2 * smoothing)
    reliability = float(np.clip(reliability, *reliability_clip))
    likelihood_ratio = reliability * (len(schema_labels) - 1) / (1 - reliability)
    return AnchorModel(
        labels=tuple(schema_labels),
        reliability=reliability,
        likelihood_ratio=float(likelihood_ratio),
        case_count=int(len(indices)),
        correct_count=int(correct),
        source="ddxplus_differential_top1",
    )


def apply_anchor(
    probabilities: np.ndarray,
    anchor_label: str | None,
    model: AnchorModel,
) -> np.ndarray:
    if anchor_label is None:
        return probabilities.copy()
    if anchor_label not in model.labels:
        raise ValueError(f"Unknown anchor label: {anchor_label}")
    values = np.asarray(probabilities, dtype=np.float64)
    if values.ndim not in (1, 2) or values.shape[-1] != len(model.labels):
        raise ValueError("Probability shape does not match anchor labels")
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Probabilities must be finite and nonnegative")
    weights = np.ones(len(model.labels), dtype=np.float64)
    weights[model.labels.index(anchor_label)] = model.likelihood_ratio
    adjusted = values * weights
    normalizer = adjusted.sum(axis=-1, keepdims=True)
    if (normalizer <= 0).any():
        raise ValueError("Anchor adjustment produced an invalid distribution")
    return adjusted / normalizer


def reflection_rows(
    blinded: np.ndarray,
    anchored: np.ndarray,
    labels: list[str],
    limit: int | None = None,
) -> list[dict[str, Any]]:
    if blinded.shape != anchored.shape or blinded.shape != (len(labels),):
        raise ValueError("Blinded and anchored probabilities must have the same shape")
    deltas = []
    for index, label in enumerate(labels):
        deltas.append(
            {
                "label": label,
                "blinded_probability": float(blinded[index]),
                "anchored_probability": float(anchored[index]),
                "delta_probability": float(anchored[index] - blinded[index]),
            }
        )
    deltas.sort(key=lambda row: (-row["anchored_probability"], row["label"]))
    return deltas[:limit] if limit is not None else deltas


def assess_anchor_evidence(
    known_tokens: set[str],
    anchor_label: str | None,
    conditions: dict[str, Any],
) -> dict[str, Any]:
    if anchor_label is None:
        return {
            "anchor_label": None,
            "supporting_evidence": [],
            "opposing_evidence": [],
            "evidence_gaps": [],
            "unmatched_evidence_for_review": sorted(known_tokens),
            "opposing_evidence_status": "requires_curated_contradiction_rules",
        }
    if anchor_label not in conditions:
        raise ValueError(f"Unknown anchor condition: {anchor_label}")
    condition = conditions[anchor_label]
    expected_bases = set(condition["symptoms"]) | set(condition["antecedents"])
    supporting = sorted(token for token in known_tokens if token.split("_@_")[0] in expected_bases)
    unmatched = sorted(
        token for token in known_tokens if token.split("_@_")[0] not in expected_bases
    )
    known_bases = {token.split("_@_")[0] for token in known_tokens}
    return {
        "anchor_label": anchor_label,
        "supporting_evidence": supporting,
        "opposing_evidence": [],
        "evidence_gaps": sorted(expected_bases - known_bases),
        "unmatched_evidence_for_review": unmatched,
        "opposing_evidence_status": "requires_curated_contradiction_rules",
    }
