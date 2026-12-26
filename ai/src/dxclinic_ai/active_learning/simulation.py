from collections import Counter
from typing import Any

import numpy as np
from scipy import sparse
from scipy.special import softmax

from dxclinic_ai.active_learning.acquisition import (
    AnswerModel,
    EvidenceSpace,
    baseline_joint_log_likelihood,
    rank_questions,
    select_random_question,
    select_uncertainty_question,
)
from dxclinic_ai.reflection.dual_pass import (
    AnchorModel,
    anchor_from_differential,
    apply_anchor,
    assess_anchor_evidence,
    reflection_rows,
)


def _mean_rank_shift(blinded: np.ndarray, anchored: np.ndarray) -> float:
    blinded_rank = np.empty(len(blinded), dtype=np.int64)
    anchored_rank = np.empty(len(anchored), dtype=np.int64)
    blinded_rank[np.argsort(-blinded, kind="stable")] = np.arange(len(blinded))
    anchored_rank[np.argsort(-anchored, kind="stable")] = np.arange(len(anchored))
    return float(np.mean(np.abs(blinded_rank - anchored_rank)))


def _recall_at_k(probabilities: np.ndarray, true_label: int, k: int) -> float:
    order = np.argsort(-probabilities, kind="stable")[:k]
    return float(true_label in order)


def _episode(
    model: Any,
    schema: dict[str, Any],
    answer_model: AnswerModel,
    evidence_space: EvidenceSpace,
    anchor_model: AnchorModel,
    anchor_label: str | None,
    full_tokens: set[str],
    initial_evidence: str,
    true_label: int,
    age: float,
    sex: str,
    strategy: str,
    protocol: dict[str, Any],
    max_questions: int,
    rng: np.random.Generator,
) -> dict[str, Any]:
    if initial_evidence not in full_tokens:
        raise ValueError("Initial evidence is missing from the case features")
    known_tokens = {initial_evidence}
    asked_questions: set[str] = set()
    states = []
    questions = []
    cumulative_cost = 0.0
    for step in range(max_questions + 1):
        joint = baseline_joint_log_likelihood(model, schema, known_tokens, age, sex)
        blinded = softmax(joint)
        anchored = apply_anchor(blinded, anchor_label, anchor_model)
        states.append(
            {
                "question_count": step,
                "top_1": _recall_at_k(blinded, true_label, 1),
                "top_3": _recall_at_k(blinded, true_label, 3),
                "anchored_top_1": _recall_at_k(anchored, true_label, 1),
                "anchored_top_3": _recall_at_k(anchored, true_label, 3),
                "mean_absolute_delta": float(np.mean(np.abs(anchored - blinded))),
                "rank_shift": _mean_rank_shift(blinded, anchored),
                "evidence_count": len(known_tokens),
                "cost": cumulative_cost,
            }
        )
        if step == max_questions:
            break

        if strategy in {"full", "information_gain_only"}:
            red_flag_weight = 0.0 if strategy == "information_gain_only" else None
            ranked = rank_questions(
                model,
                schema,
                answer_model,
                evidence_space,
                anchor_model,
                anchor_label,
                known_tokens,
                asked_questions,
                age,
                sex,
                protocol,
                red_flag_weight,
            )
            selected = ranked[0].question if ranked else None
            score = ranked[0].to_dict() if ranked else None
        elif strategy == "uncertainty":
            selected = select_uncertainty_question(
                answer_model, evidence_space, known_tokens, asked_questions
            )
            score = None
        elif strategy == "random":
            selected = select_random_question(evidence_space, known_tokens, asked_questions, rng)
            score = None
        else:
            raise ValueError(f"Unknown active-learning strategy: {strategy}")
        if selected is None:
            break

        answer_tokens = {token for token in full_tokens if token.split("_@_")[0] == selected}
        cost = evidence_space.cost(selected)
        cumulative_cost += cost
        questions.append(
            {
                "step": step + 1,
                "question": selected,
                "answer_tokens": sorted(answer_tokens),
                "cost": cost,
                "acquisition": score,
            }
        )
        known_tokens.update(answer_tokens)
        asked_questions.add(selected)

    joint = baseline_joint_log_likelihood(model, schema, known_tokens, age, sex)
    blinded = softmax(joint)
    anchored = apply_anchor(blinded, anchor_label, anchor_model)
    return {
        "states": states,
        "questions": questions,
        "reflection": reflection_rows(blinded, anchored, schema["labels"], limit=3),
        "evidence_assessment": assess_anchor_evidence(
            known_tokens, anchor_label, evidence_space.conditions
        ),
    }


def evaluate_active_learning(
    model: Any,
    schema: dict[str, Any],
    answer_model: AnswerModel,
    evidence_space: EvidenceSpace,
    anchor_model: AnchorModel,
    features: sparse.csr_matrix,
    label_indices: np.ndarray,
    initial_evidences: np.ndarray,
    differentials: np.ndarray,
    evaluation_indices: np.ndarray,
    protocol: dict[str, Any],
    max_questions: int,
    random_repetitions: int,
    seed: int,
) -> dict[str, Any]:
    strategies = ("full", "information_gain_only", "uncertainty", "random")
    aggregated = {
        strategy: {
            "states": [Counter() for _ in range(max_questions + 1)],
            "question_counts": Counter(),
            "examples": [],
        }
        for strategy in strategies
    }
    feature_names = schema["feature_names"]
    evidence_count = len(schema["evidence_tokens"])
    age_index = feature_names.index("AGE")
    sex_indices = {value: feature_names.index(f"SEX={value}") for value in schema["sex_categories"]}

    for position, case_index in enumerate(evaluation_indices):
        row = features[case_index].toarray().ravel()
        full_tokens = {
            schema["evidence_tokens"][index] for index in np.flatnonzero(row[:evidence_count])
        }
        sex = next(value for value, index in sex_indices.items() if row[index] == 1.0)
        anchor_label = anchor_from_differential(str(differentials[case_index]))
        for strategy in strategies:
            repetitions = random_repetitions if strategy == "random" else 1
            for repetition in range(repetitions):
                rng = np.random.default_rng(seed + position * 1009 + repetition * 100003)
                episode = _episode(
                    model,
                    schema,
                    answer_model,
                    evidence_space,
                    anchor_model,
                    anchor_label,
                    full_tokens,
                    str(initial_evidences[case_index]),
                    int(label_indices[case_index]),
                    float(row[age_index]),
                    sex,
                    strategy,
                    protocol,
                    max_questions,
                    rng,
                )
                target = aggregated[strategy]
                for state_index, state in enumerate(episode["states"]):
                    for key, value in state.items():
                        if key != "question_count":
                            target["states"][state_index][key] += value / repetitions
                for question in episode["questions"]:
                    target["question_counts"][question["question"]] += 1
                if position < 2 and repetition == 0:
                    target["examples"].append(
                        {
                            "case_id": f"train:{case_index:08d}",
                            "anchor_label": anchor_label,
                            "true_label": schema["labels"][label_indices[case_index]],
                            **episode,
                        }
                    )
        if (position + 1) % 10 == 0:
            print(f"Evaluated {position + 1}/{len(evaluation_indices)} cases", flush=True)

    results = {}
    for strategy, target in aggregated.items():
        curves = []
        for state_index, totals in enumerate(target["states"]):
            curves.append(
                {
                    "question_count": state_index,
                    "top_1_recall": totals["top_1"] / len(evaluation_indices),
                    "top_3_recall": totals["top_3"] / len(evaluation_indices),
                    "anchored_top_1_recall": totals["anchored_top_1"] / len(evaluation_indices),
                    "anchored_top_3_recall": totals["anchored_top_3"] / len(evaluation_indices),
                    "mean_absolute_delta": totals["mean_absolute_delta"] / len(evaluation_indices),
                    "mean_rank_shift": totals["rank_shift"] / len(evaluation_indices),
                    "mean_evidence_count": totals["evidence_count"] / len(evaluation_indices),
                    "mean_cost": totals["cost"] / len(evaluation_indices),
                }
            )
        results[strategy] = {
            "case_count": len(evaluation_indices),
            "random_repetitions": (random_repetitions if strategy == "random" else 1),
            "recall_by_question_count": curves,
            "selected_question_counts": dict(target["question_counts"].most_common(20)),
            "examples": target["examples"],
        }

    full_final = results["full"]["recall_by_question_count"][-1]
    comparisons = {}
    for baseline in ("information_gain_only", "uncertainty", "random"):
        baseline_final = results[baseline]["recall_by_question_count"][-1]
        comparisons[f"full_minus_{baseline}"] = {
            "top_1_recall": full_final["top_1_recall"] - baseline_final["top_1_recall"],
            "top_3_recall": full_final["top_3_recall"] - baseline_final["top_3_recall"],
            "mean_cost": full_final["mean_cost"] - baseline_final["mean_cost"],
        }
    return {
        "evaluation_case_count": len(evaluation_indices),
        "max_questions": max_questions,
        "strategies": results,
        "final_comparisons": comparisons,
    }
