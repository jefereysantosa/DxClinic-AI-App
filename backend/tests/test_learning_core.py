from pathlib import Path

import joblib
import numpy as np
import pytest
from scipy import sparse
from test_extraction import COUGH, confirm
from test_intake import INTAKE, client

from app.core.config import Settings
from app.core.errors import ApiError
from app.services import cases
from app.services.learning_core import LearningCoreService
from dxclinic_ai.active_learning.acquisition import AnswerModel, EvidenceSpace
from dxclinic_ai.models.naive_bayes import make_model_bundle, save_model_bundle
from dxclinic_ai.reflection.dual_pass import AnchorModel
from dxclinic_ai.uncertainty.conformal import SplitConformalCalibrator
from dxclinic_ai.uncertainty.gate import UncertaintyGate, save_gate


def make_service(tmp_path):
    schema = {
        "evidence_tokens": ["E_201"],
        "feature_names": ["E_201", "AGE", "SEX=F", "SEX=M"],
        "feature_count": 4,
        "labels": ["Bronchitis", "Tuberculosis"],
        "label_count": 2,
        "age_scale": 100.0,
        "sex_categories": ["F", "M"],
        "sha256": "test-schema",
    }
    from sklearn.naive_bayes import MultinomialNB

    model = MultinomialNB()
    features = sparse.csr_matrix([[0, 0, 1, 0], [1, 0, 0, 1], [0, 0, 1, 0], [1, 0, 0, 1]])
    labels = np.array([0, 1, 0, 1])
    model.fit(features, labels)
    baseline_path = tmp_path / "model.joblib"
    save_model_bundle(
        baseline_path,
        make_model_bundle(model, schema, "test-config", "full_train_baseline"),
    )
    calibrator = SplitConformalCalibrator(
        labels=("Bronchitis", "Tuberculosis"),
        alpha=0.1,
        threshold=0.5,
        calibration_case_count=4,
        model_version="naive-bayes-v1",
        calibration_version="uncertainty-v1",
        allow_empty_prediction_set=True,
        abstain_on_empty_prediction_set=True,
    )
    gate_path = tmp_path / "gate.joblib"
    save_gate(gate_path, UncertaintyGate(calibrator, None, False, False, True))

    evidences = {
        "E_201": {
            "name": "E_201",
            "code_question": "E_201",
            "question_fr": "",
            "question_en": "Do you have a cough?",
            "is_antecedent": False,
            "default_value": 0,
            "possible-values": [],
            "data_type": "B",
        }
    }
    conditions = {
        "Bronchitis": {"symptoms": {"E_201": {}}, "antecedents": {}, "severity": 4},
        "Tuberculosis": {"symptoms": {"E_201": {}}, "antecedents": {}, "severity": 3},
    }
    active_path = tmp_path / "active.joblib"
    joblib.dump(
        {
            "schema": schema,
            "anchor_model": AnchorModel(
                labels=("Bronchitis", "Tuberculosis"),
                reliability=0.75,
                likelihood_ratio=3.0,
                case_count=100,
                correct_count=75,
                source="test",
            ),
            "answer_model": AnswerModel(
                evidences=evidences,
                case_count=4,
                smoothing=1.0,
                token_counts={"E_201": 2},
                base_counts={"E_201": 2},
            ),
            "evidence_space": EvidenceSpace.from_metadata(evidences, conditions, {"B": 1.0}),
        },
        active_path,
    )
    settings = Settings(
        baseline_model_path=str(baseline_path),
        uncertainty_gate_path=str(gate_path),
        dual_pass_active_model_path=str(active_path),
    )
    return LearningCoreService(settings)


def test_learning_core_returns_real_model_output_and_reflection(tmp_path):
    service = make_service(tmp_path)
    finding = {
        "feature_code": "E_201",
        "label": "Batuk",
        "value": "yes",
        "duration": "3 minggu",
    }
    from app.schemas.case import Finding

    result = service.analyse(
        age=30,
        sex="male",
        findings=[Finding(**finding)],
        answers={},
        initial_diagnosis="Bronkitis",
    )

    assert result.differentials
    assert result.differentials[0].score >= result.differentials[-1].score
    assert result.differentials[0].evidence_for == ["Do you have a cough? (3 minggu)"]
    assert result.differentials[0].evidence_against == []
    assert result.uncertainty is not None
    assert result.uncertainty.prediction_set.size == 1
    assert result.uncertainty.ood is None
    assert result.uncertainty.model_version == "naive-bayes-v1"
    assert result.uncertainty.calibration_version == "uncertainty-v1"
    assert result.provenance.model_version == "naive-bayes-v1"
    assert result.reflection is not None
    assert result.reflection[0].delta is not None


def test_analysis_endpoint_returns_uncertainty_from_learning_core(tmp_path, monkeypatch):
    service = make_service(tmp_path)
    monkeypatch.setattr(cases, "get_learning_core", lambda: service)
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    client.patch(f"/api/v1/cases/{case_id}/intake", json=INTAKE)
    assert confirm(case_id, [COUGH]).status_code == 200

    response = client.post(f"/api/v1/cases/{case_id}/analysis-runs")

    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "done"
    assert result["provenance"] == {"model_version": "naive-bayes-v1"}
    assert result["uncertainty"]["abstained"] is False
    assert result["uncertainty"]["prediction_set"]["size"] == 1
    assert result["uncertainty"]["ood"] is None
    assert result["reflection"]


def test_unsupported_evidence_code_is_rejected_even_when_negative(tmp_path):
    service = make_service(tmp_path)
    from app.schemas.case import Finding

    with pytest.raises(ApiError) as error:
        service.analyse(
            age=30,
            sex="male",
            findings=[Finding(feature_code="E_999", label="Tidak diketahui", value="no")],
            answers={},
            initial_diagnosis=None,
        )
    assert error.value.code == "UNSUPPORTED_EVIDENCE_CODE"


def test_missing_model_returns_explicit_error(tmp_path):
    settings = Settings(
        baseline_model_path=str(tmp_path / "missing-model.joblib"),
        uncertainty_gate_path=str(tmp_path / "missing-gate.joblib"),
        dual_pass_active_model_path=str(tmp_path / "missing-active.joblib"),
    )

    with pytest.raises(ApiError) as error:
        LearningCoreService(settings).analyse(
            age=30,
            sex="male",
            findings=[],
            answers={},
            initial_diagnosis=None,
        )
    assert error.value.code == "MODEL_UNAVAILABLE"


def test_empty_prediction_set_returns_abstention_without_differentials(tmp_path):
    service = make_service(tmp_path)
    gate_path = service.settings.uncertainty_gate_path
    calibrator = SplitConformalCalibrator(
        labels=("Bronchitis", "Tuberculosis"),
        alpha=0.1,
        threshold=0.0,
        calibration_case_count=4,
        model_version="naive-bayes-v1",
        calibration_version="uncertainty-v1",
        allow_empty_prediction_set=True,
        abstain_on_empty_prediction_set=True,
    )
    save_gate(Path(gate_path), UncertaintyGate(calibrator, None, False, False, True))
    from app.schemas.case import Finding

    result = service.analyse(
        age=30,
        sex="male",
        findings=[Finding(feature_code="E_201", label="Batuk", value="yes")],
        answers={},
        initial_diagnosis="Bronkitis",
    )

    assert result.differentials == []
    assert result.uncertainty.abstained is True
    assert result.uncertainty.reason == "empty_prediction_set"
    assert result.reflection is None


def test_extraction_codebook_uses_active_model_metadata(tmp_path):
    service = make_service(tmp_path)

    assert service.extraction_codebook() == {"E_201": "Do you have a cough?"}
