import pytest
from test_extraction import COUGH, confirm
from test_intake import INTAKE, client
from test_questions import answer, ask

from app.services import cases
from app.services.analysis import sample_analysis


class _SampleService:
    def analyse(self, *, findings, answers, initial_diagnosis, **_):
        return sample_analysis(findings, answers, initial_diagnosis)


@pytest.fixture(autouse=True)
def use_sample_service(monkeypatch):
    monkeypatch.setattr(cases, "get_learning_core", lambda: _SampleService())


WEIGHT_LOSS = {"feature_code": "E_162", "label": "Berat badan turun", "value": "yes"}
NO_FEVER = {"feature_code": "E_91", "label": "Demam", "value": "no"}


def analyse(case_id):
    return client.post(f"/api/v1/cases/{case_id}/analysis-runs")


def answered_case(findings, initial_diagnosis="Bronkitis", value="no"):
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    body = {**INTAKE, "initial_diagnosis": initial_diagnosis}
    client.patch(f"/api/v1/cases/{case_id}/intake", json=body)
    confirm(case_id, findings)
    while question := ask(case_id).json()["question"]:
        answer(case_id, question["question_id"], value)
    return case_id


def order(reflection, key):
    return [item["disease"] for item in sorted(reflection, key=lambda item: -item[key])]


def test_result_uses_confirmed_findings_and_answers():
    response = analyse(answered_case([COUGH, WEIGHT_LOSS, NO_FEVER]))

    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "done"
    assert result["provenance"] == {"model_version": "sample"}
    first = result["differentials"][0]
    assert first["disease"] == "Tuberkulosis"
    assert first["evidence_for"] == ["Batuk 3 minggu", "Berat badan turun"]
    assert first["evidence_against"] == ["Tidak demam", "Tidak berkeringat berlebih"]


def test_initial_diagnosis_can_change_the_order():
    reflection = analyse(answered_case([COUGH, WEIGHT_LOSS])).json()["reflection"]

    assert order(reflection, "blinded")[0] == "Tuberkulosis"
    assert order(reflection, "anchored")[0] == "Bronkitis"


def test_unrelated_or_missing_diagnosis_does_not_change_the_order():
    unrelated = analyse(answered_case([COUGH, WEIGHT_LOSS], "Maag")).json()["reflection"]
    assert order(unrelated, "blinded") == order(unrelated, "anchored")

    assert analyse(answered_case([COUGH, WEIGHT_LOSS], None)).json()["reflection"] is None


def test_system_abstains_when_there_is_too_little_data():
    case_id = answered_case([COUGH], value="unknown")
    result = analyse(case_id).json()

    assert result["status"] == "abstained"
    assert result["differentials"] == []
    assert result["reflection"] is None

    # Gejala masih bisa dilengkapi setelah sistem ragu.
    assert confirm(case_id, [COUGH, WEIGHT_LOSS]).status_code == 200


def test_analysis_waits_for_all_questions_and_can_be_retried():
    case_id = answered_case([COUGH, WEIGHT_LOSS])
    assert analyse(case_id).json() == analyse(case_id).json()

    confirm(case_id, [COUGH])
    ask(case_id)
    assert analyse(case_id).status_code == 409


def brief(case_id):
    return client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")


def test_brief_contains_what_the_user_confirmed_and_the_same_result():
    case_id = answered_case([COUGH, WEIGHT_LOSS])
    result = analyse(case_id).json()
    body = brief(case_id).json()

    assert body["status"] == "done"
    assert body["intake"]["initial_diagnosis"] == "Bronkitis"
    assert [item["label"] for item in body["findings"]] == ["Batuk", "Berat badan turun"]
    assert [item["answer"] for item in body["answers"]] == ["no", "no", "no"]
    assert body["analysis"]["differentials"] == result["differentials"]
    assert body["analysis"]["reflection"] == result["reflection"]
    assert body["grounded_report_status"] == "not_configured"
    assert body["grounded_report"] is None


def test_brief_is_available_when_abstained_but_not_before_the_questions():
    case_id = answered_case([COUGH], value="unknown")
    assert brief(case_id).json()["status"] == "abstained"

    confirm(case_id, [COUGH])
    ask(case_id)
    assert brief(case_id).status_code == 409
