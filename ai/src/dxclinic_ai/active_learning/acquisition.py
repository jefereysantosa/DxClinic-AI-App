from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import sparse
from scipy.special import softmax

from dxclinic_ai.reflection.dual_pass import AnchorModel, apply_anchor


@dataclass(frozen=True)
class Outcome:
    token: str | None
    probability: float


@dataclass(frozen=True)
class QuestionScore:
    question: str
    score: float
    information_gain: float
    disagreement_resolution: float
    red_flag_relevance: float
    cost: float
    normalized_information_gain: float
    normalized_disagreement_resolution: float
    normalized_red_flag_relevance: float
    normalized_cost: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "score": self.score,
            "information_gain": self.information_gain,
            "disagreement_resolution": self.disagreement_resolution,
            "red_flag_relevance": self.red_flag_relevance,
            "cost": self.cost,
            "normalized_information_gain": self.normalized_information_gain,
            "normalized_disagreement_resolution": self.normalized_disagreement_resolution,
            "normalized_red_flag_relevance": self.normalized_red_flag_relevance,
            "normalized_cost": self.normalized_cost,
        }


@dataclass(frozen=True)
class AnswerModel:
    evidences: dict[str, Any]
    case_count: int
    smoothing: float
    token_counts: dict[str, int]
    base_counts: dict[str, int]

    def outcomes(self, question: str) -> list[Outcome]:
        definition = self.evidences[question]
        if definition["data_type"] == "B":
            positive = self.base_counts[question]
            counts = [positive, self.case_count - positive]
            probabilities = _smoothed_probabilities(counts, self.smoothing)
            return [
                Outcome(question, float(probabilities[0])),
                Outcome(None, float(probabilities[1])),
            ]

        default_token = f"{question}_@_{definition['default_value']}"
        none_count = self.case_count - self.base_counts[question]
        none_count += self.token_counts.get(default_token, 0)
        outcomes = []
        counts = []
        for value in definition["possible-values"]:
            if value == definition["default_value"]:
                continue
            token = f"{question}_@_{value}"
            outcomes.append(token)
            counts.append(self.token_counts.get(token, 0))
        outcomes.append(None)
        counts.append(none_count)
        probabilities = _smoothed_probabilities(counts, self.smoothing)
        return [
            Outcome(token, float(probability))
            for token, probability in zip(outcomes, probabilities, strict=True)
        ]

    def answer_entropy(self, question: str) -> float:
        probabilities = np.array([outcome.probability for outcome in self.outcomes(question)])
        return _entropy(probabilities)


@dataclass(frozen=True)
class EvidenceSpace:
    evidences: dict[str, Any]
    conditions: dict[str, Any]
    question_costs: dict[str, float]
    red_flag_by_question: dict[str, float]

    @classmethod
    def from_metadata(
        cls,
        evidences: dict[str, Any],
        conditions: dict[str, Any],
        question_costs: dict[str, float],
    ) -> "EvidenceSpace":
        max_severity = max(condition["severity"] for condition in conditions.values())
        relevance = {}
        for question, definition in evidences.items():
            weights = []
            for condition in conditions.values():
                related = question in condition["symptoms"] or question in condition["antecedents"]
                if related:
                    weight = (max_severity + 1 - condition["severity"]) / max_severity
                    weights.append(weight)
            relevance[question] = max(weights, default=0.0)
            if definition["data_type"] not in question_costs:
                raise ValueError(f"Missing question cost for {definition['data_type']}")
        return cls(evidences, conditions, question_costs, relevance)

    def candidates(self, known_tokens: set[str], asked_questions: set[str]) -> list[str]:
        known_bases = {token.split("_@_")[0] for token in known_tokens}
        return sorted(set(self.evidences) - known_bases - asked_questions)

    def cost(self, question: str) -> float:
        return self.question_costs[self.evidences[question]["data_type"]]

    def red_flag_relevance(self, question: str) -> float:
        return self.red_flag_by_question[question]


def _smoothed_probabilities(counts: list[int], smoothing: float) -> np.ndarray:
    if smoothing <= 0 or any(count < 0 for count in counts):
        raise ValueError("Invalid answer counts or smoothing")
    values = np.asarray(counts, dtype=np.float64) + smoothing
    return values / values.sum()


def _entropy(probabilities: np.ndarray) -> float:
    values = np.clip(probabilities, 1e-15, 1.0)
    return float(-np.sum(values * np.log(values)))


def _js_divergence(left: np.ndarray, right: np.ndarray) -> float:
    midpoint = np.clip((left + right) / 2, 1e-15, 1.0)
    left_kl = np.sum(left * (np.log(np.clip(left, 1e-15, 1.0)) - np.log(midpoint)))
    right_kl = np.sum(right * (np.log(np.clip(right, 1e-15, 1.0)) - np.log(midpoint)))
    return float((left_kl + right_kl) / 2)


def _min_max(values: list[float]) -> list[float]:
    if not values:
        return []
    minimum = min(values)
    maximum = max(values)
    if maximum == minimum:
        return [0.0] * len(values)
    return [(value - minimum) / (maximum - minimum) for value in values]


def fit_answer_model(
    features: sparse.csr_matrix,
    schema: dict[str, Any],
    evidences: dict[str, Any],
    smoothing: float,
) -> AnswerModel:
    if smoothing <= 0:
        raise ValueError("Answer smoothing must be positive")
    evidence_tokens = schema["evidence_tokens"]
    token_features = features[:, : len(evidence_tokens)] > 0
    token_counts = np.asarray(token_features.sum(axis=0)).ravel().astype(int)
    base_names = sorted(evidences)
    base_indices = {name: index for index, name in enumerate(base_names)}
    mapping = sparse.lil_matrix((len(evidence_tokens), len(base_names)), dtype=np.int8)
    for index, token in enumerate(evidence_tokens):
        mapping[index, base_indices[token.split("_@_")[0]]] = 1
    presence = token_features.astype(np.int8) @ mapping.tocsr()
    base_counts = np.asarray((presence > 0).sum(axis=0)).ravel().astype(int)
    return AnswerModel(
        evidences=evidences,
        case_count=int(features.shape[0]),
        smoothing=smoothing,
        token_counts=dict(zip(evidence_tokens, token_counts.tolist(), strict=True)),
        base_counts=dict(zip(base_names, base_counts.tolist(), strict=True)),
    )


def baseline_joint_log_likelihood(
    model: Any,
    schema: dict[str, Any],
    known_tokens: set[str],
    age: float,
    sex: str,
) -> np.ndarray:
    token_indices = {token: index for index, token in enumerate(schema["evidence_tokens"])}
    unknown = known_tokens - set(token_indices)
    if unknown:
        raise ValueError(f"Unknown evidence tokens: {sorted(unknown)[:5]}")
    joint = model.class_log_prior_.copy()
    for token in sorted(known_tokens):
        joint += model.feature_log_prob_[:, token_indices[token]]
    feature_indices = {name: index for index, name in enumerate(schema["feature_names"])}
    joint += (age / schema["age_scale"]) * model.feature_log_prob_[:, feature_indices["AGE"]]
    joint += model.feature_log_prob_[:, feature_indices[f"SEX={sex}"]]
    return joint


def _outcome_posterior(
    joint: np.ndarray,
    model: Any,
    token_indices: dict[str, int],
    token: str | None,
) -> np.ndarray:
    if token is None:
        return softmax(joint)
    return softmax(joint + model.feature_log_prob_[:, token_indices[token]])


def rank_questions(
    model: Any,
    schema: dict[str, Any],
    answer_model: AnswerModel,
    evidence_space: EvidenceSpace,
    anchor_model: AnchorModel,
    anchor_label: str | None,
    known_tokens: set[str],
    asked_questions: set[str],
    age: float,
    sex: str,
    protocol: dict[str, Any],
    red_flag_weight: float | None = None,
) -> list[QuestionScore]:
    candidates = evidence_space.candidates(known_tokens, asked_questions)
    if not candidates:
        return []
    joint = baseline_joint_log_likelihood(model, schema, known_tokens, age, sex)
    blinded = softmax(joint)
    token_indices = {token: index for index, token in enumerate(schema["evidence_tokens"])}
    anchored = apply_anchor(blinded, anchor_label, anchor_model)
    current_disagreement = _js_divergence(blinded, anchored)
    raw = []
    for question in candidates:
        outcomes = answer_model.outcomes(question)
        outcome_probabilities = np.array([outcome.probability for outcome in outcomes])
        posteriors = [
            _outcome_posterior(joint, model, token_indices, outcome.token) for outcome in outcomes
        ]
        expected_entropy = sum(
            probability * _entropy(posterior)
            for probability, posterior in zip(outcome_probabilities, posteriors, strict=True)
        )
        information_gain = _entropy(blinded) - expected_entropy
        disagreement_resolution = 0.0
        if anchor_label is not None:
            expected_disagreement = 0.0
            for probability, posterior in zip(outcome_probabilities, posteriors, strict=True):
                outcome_anchor = apply_anchor(posterior, anchor_label, anchor_model)
                expected_disagreement += probability * _js_divergence(posterior, outcome_anchor)
            disagreement_resolution = current_disagreement - expected_disagreement
        raw.append(
            {
                "question": question,
                "information_gain": float(information_gain),
                "disagreement_resolution": float(disagreement_resolution),
                "red_flag_relevance": evidence_space.red_flag_relevance(question),
                "cost": evidence_space.cost(question),
            }
        )

    information_gains = _min_max([row["information_gain"] for row in raw])
    disagreements = _min_max([row["disagreement_resolution"] for row in raw])
    red_flags = _min_max([row["red_flag_relevance"] for row in raw])
    costs = _min_max([row["cost"] for row in raw])
    active = protocol["active_learning"]
    red_flag_weight = active["red_flag_weight"] if red_flag_weight is None else red_flag_weight
    scores = []
    for index, row in enumerate(raw):
        numerator = (
            active["information_gain_weight"] * information_gains[index]
            + active["disagreement_weight"] * disagreements[index]
            + red_flag_weight * red_flags[index]
        )
        score = numerator / (costs[index] + active["epsilon"])
        scores.append(
            QuestionScore(
                question=row["question"],
                score=float(score),
                information_gain=row["information_gain"],
                disagreement_resolution=row["disagreement_resolution"],
                red_flag_relevance=row["red_flag_relevance"],
                cost=row["cost"],
                normalized_information_gain=information_gains[index],
                normalized_disagreement_resolution=disagreements[index],
                normalized_red_flag_relevance=red_flags[index],
                normalized_cost=costs[index],
            )
        )
    scores.sort(key=lambda row: (-row.score, row.question))
    return scores


def select_uncertainty_question(
    answer_model: AnswerModel,
    evidence_space: EvidenceSpace,
    known_tokens: set[str],
    asked_questions: set[str],
) -> str | None:
    candidates = evidence_space.candidates(known_tokens, asked_questions)
    if not candidates:
        return None
    return max(candidates, key=lambda question: (answer_model.answer_entropy(question), question))


def select_random_question(
    evidence_space: EvidenceSpace,
    known_tokens: set[str],
    asked_questions: set[str],
    rng: np.random.Generator,
) -> str | None:
    candidates = evidence_space.candidates(known_tokens, asked_questions)
    if not candidates:
        return None
    return candidates[int(rng.integers(len(candidates)))]
