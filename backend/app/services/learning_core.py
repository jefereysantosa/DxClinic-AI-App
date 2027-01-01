from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse

from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.schemas.case import (
    AnalysisResult,
    Answer,
    Differential,
    Finding,
    Provenance,
    Reflection,
)
from dxclinic_ai.models.naive_bayes import load_model_bundle
from dxclinic_ai.reflection.dual_pass import apply_anchor, reflection_rows
from dxclinic_ai.uncertainty.gate import load_gate


class LearningCoreService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._baseline_bundle = None
        self._gate = None
        self._active_bundle = None

    @staticmethod
    def _unavailable() -> ApiError:
        return ApiError(503, "MODEL_UNAVAILABLE", "Model AI belum tersedia pada environment ini.")

    @staticmethod
    def _artifact_path(path: str) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            return candidate
        return Path(__file__).resolve().parents[3] / candidate

    def _load_baseline(self):
        if self._baseline_bundle is None:
            try:
                self._baseline_bundle = load_model_bundle(
                    self._artifact_path(self.settings.baseline_model_path)
                )
            except Exception as error:
                raise self._unavailable() from error
        return self._baseline_bundle

    def _load_gate(self):
        if self._gate is None:
            try:
                self._gate = load_gate(self._artifact_path(self.settings.uncertainty_gate_path))
            except Exception as error:
                raise self._unavailable() from error
        return self._gate

    def _load_active(self):
        if self._active_bundle is None:
            try:
                self._active_bundle = joblib.load(
                    self._artifact_path(self.settings.dual_pass_active_model_path)
                )
            except Exception as error:
                raise self._unavailable() from error
        return self._active_bundle

    @staticmethod
    def _known_tokens(findings: list[Finding], answers: dict[str, Answer]) -> set[str]:
        known = {item.feature_code for item in findings if item.value == "yes"}
        known.update(code for code, value in answers.items() if value == "yes")
        return known

    def _schema(self) -> dict[str, Any]:
        active = self._load_active()
        baseline = self._load_baseline()
        schema = active["schema"]
        if baseline["feature_names"] != schema["feature_names"]:
            raise self._unavailable()
        if baseline["labels"] != schema["labels"]:
            raise self._unavailable()
        return schema

    def _features(self, age: int, sex: str, known_tokens: set[str]):
        schema = self._schema()
        token_indices = {token: index for index, token in enumerate(schema["evidence_tokens"])}
        unknown = known_tokens - set(token_indices)
        if unknown:
            raise ApiError(
                422,
                "UNSUPPORTED_EVIDENCE_CODE",
                f"Kode evidence tidak didukung: {', '.join(sorted(unknown))}",
            )
        feature_indices = {name: index for index, name in enumerate(schema["feature_names"])}
        values = {token_indices[token]: 1.0 for token in known_tokens}
        sex_code = {"male": "M", "female": "F"}.get(sex)
        if sex_code is None:
            raise ApiError(422, "UNSUPPORTED_SEX", "Jenis kelamin tidak didukung oleh model.")
        values[feature_indices["AGE"]] = age / schema["age_scale"]
        values[feature_indices[f"SEX={sex_code}"]] = 1.0
        columns = sorted(values)
        return sparse.csr_matrix(
            ([values[index] for index in columns], ([0] * len(columns), columns)),
            shape=(1, len(schema["feature_names"])),
        )

    @staticmethod
    def _anchor_label(initial_diagnosis: str, labels: list[str]) -> str | None:
        normalized = " ".join(initial_diagnosis.strip().lower().split())
        aliases = {
            "bronkitis": "Bronchitis",
            "tuberkulosis": "Tuberculosis",
            "pneumonia": "Pneumonia",
            "influenza": "Influenza",
            "bronkiektasis": "Bronchiectasis",
        }
        if normalized in labels:
            return normalized
        for label in labels:
            if label.lower() == normalized:
                return label
        return aliases.get(normalized)

    def _supporting_text(self, code: str, duration: str | None) -> str:
        definition = self._load_active()["answer_model"].evidences[code]
        text = definition.get("question_en") or code
        return f"{text} ({duration})" if duration else text

    def extraction_codebook(self) -> dict[str, str]:
        evidences = self._load_active()["answer_model"].evidences
        codebook = {}
        for code, definition in evidences.items():
            if code.startswith("E_") and code[2:].isdigit():
                codebook[code] = str(definition.get("question_en") or code).strip()
        if not codebook or any(not label for label in codebook.values()):
            raise self._unavailable()
        return dict(sorted(codebook.items()))

    def _differentials(
        self,
        probabilities: np.ndarray,
        known_tokens: set[str],
        findings: list[Finding],
    ) -> list[Differential]:
        active = self._load_active()
        schema = self._schema()
        conditions = active["evidence_space"].conditions
        durations = {item.feature_code: item.duration for item in findings if item.duration}
        results = []
        for index in np.argsort(-probabilities, kind="stable")[:3]:
            disease = schema["labels"][index]
            condition = conditions.get(disease, {"symptoms": {}, "antecedents": {}})
            related = set(condition["symptoms"]) | set(condition["antecedents"])
            supporting = sorted(token for token in known_tokens if token.split("_@_")[0] in related)
            results.append(
                Differential(
                    disease=disease,
                    score=float(probabilities[index]),
                    evidence_for=[
                        self._supporting_text(token, durations.get(token)) for token in supporting
                    ],
                    evidence_against=[],
                )
            )
        return results

    def analyse(
        self,
        age: int,
        sex: str,
        findings: list[Finding],
        answers: dict[str, Answer],
        initial_diagnosis: str | None,
    ) -> AnalysisResult:
        all_codes = {item.feature_code for item in findings} | set(answers)
        schema = self._schema()
        unsupported = all_codes - set(schema["evidence_tokens"])
        if unsupported:
            raise ApiError(
                422,
                "UNSUPPORTED_EVIDENCE_CODE",
                f"Kode evidence tidak didukung: {', '.join(sorted(unsupported))}",
            )
        known_tokens = self._known_tokens(findings, answers)
        features = self._features(age, sex, known_tokens)
        baseline = self._load_baseline()
        probabilities = baseline["model"].predict_proba(features)[0]
        gate = self._load_gate()
        assessment = gate.assess(features, probabilities.reshape(1, -1))[0]
        if assessment.abstained:
            return AnalysisResult(
                differentials=[],
                reflection=None,
                uncertainty=assessment.to_dict(),
                provenance=Provenance(model_version=gate.conformal.model_version),
            )

        reflection = None
        if initial_diagnosis:
            active = self._load_active()
            anchor_label = self._anchor_label(initial_diagnosis, active["schema"]["labels"])
            if anchor_label is not None:
                anchored = apply_anchor(probabilities, anchor_label, active["anchor_model"])
                reflection = [
                    Reflection(
                        disease=row["label"],
                        blinded=row["blinded_probability"],
                        anchored=row["anchored_probability"],
                        delta=row["delta_probability"],
                    )
                    for row in reflection_rows(
                        probabilities,
                        anchored,
                        active["schema"]["labels"],
                        limit=3,
                    )
                ]
        return AnalysisResult(
            differentials=self._differentials(probabilities, known_tokens, findings),
            reflection=reflection,
            uncertainty=assessment.to_dict(),
            provenance=Provenance(model_version=gate.conformal.model_version),
        )


@lru_cache
def get_learning_core() -> LearningCoreService:
    return LearningCoreService(get_settings())
