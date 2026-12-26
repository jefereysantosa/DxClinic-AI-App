from uuid import UUID, uuid4

import pytest
from test_intake import INTAKE, client

from app.services import cases

COUGH = {"feature_code": "E_201", "label": "Batuk", "value": "yes", "duration": "3 minggu"}


def start_case(red_flags=()):
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    body = {**INTAKE, "red_flags": list(red_flags)}
    return case_id, client.patch(f"/api/v1/cases/{case_id}/intake", json=body).json()


def confirm(case_id, findings):
    return client.put(f"/api/v1/cases/{case_id}/extraction", json={"findings": findings})


def test_corrected_findings_replace_the_extracted_ones():
    case_id, intake = start_case()
    assert COUGH in intake["findings"]

    corrected = [{**item, "value": "no", "duration": None} for item in intake["findings"]]
    response = confirm(case_id, corrected)

    assert response.status_code == 200
    assert response.json() == {"case_id": case_id, "status": "analysis"}
    assert [item.model_dump() for item in cases._findings[UUID(case_id)]] == corrected


def test_findings_are_not_offered_or_accepted_after_a_red_flag():
    case_id, intake = start_case(["severe_chest_pain"])

    assert intake["findings"] == []
    response = confirm(case_id, [COUGH])
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATE"


def test_unknown_case_returns_404():
    assert confirm(uuid4(), [COUGH]).status_code == 404


@pytest.mark.parametrize(
    "findings",
    [[], [COUGH, {**COUGH, "value": "no"}], [{**COUGH, "value": "maybe"}]],
)
def test_empty_duplicate_or_unknown_findings_are_rejected(findings):
    case_id, _ = start_case()

    assert confirm(case_id, findings).status_code == 422
