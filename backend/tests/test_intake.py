from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import cases

client = TestClient(app)

INTAKE = {
    "age": 45,
    "sex": "male",
    "story": "Batuk sudah tiga minggu.",
    "medical_history": None,
    "medications": "Obat batuk",
    "exam_results": None,
    "initial_diagnosis": "Bronkitis",
    "initial_diagnosis_when": "2 minggu lalu",
}


@pytest.fixture
def case_id():
    return client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]


def test_intake_is_saved_and_can_be_corrected(case_id):
    url = f"/api/v1/cases/{case_id}/intake"
    assert client.patch(url, json=INTAKE).status_code == 200

    corrected = {**INTAKE, "initial_diagnosis": None, "initial_diagnosis_when": None}
    response = client.patch(url, json=corrected)

    assert response.status_code == 200
    assert response.json() == {"case_id": case_id, "status": "intake"}
    assert cases._intakes[UUID(case_id)].model_dump() == corrected


def test_unknown_case_returns_404():
    response = client.patch(f"/api/v1/cases/{uuid4()}/intake", json=INTAKE)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CASE_NOT_FOUND"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("age", 121),
        ("sex", "x"),
        ("story", "   "),
        ("initial_diagnosis", "a" * 151),
        ("red_flags", ["sesak"]),
    ],
)
def test_invalid_intake_names_the_field_without_its_content(case_id, field, value):
    response = client.patch(f"/api/v1/cases/{case_id}/intake", json={**INTAKE, field: value})

    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "VALIDATION_ERROR",
        "message": f"Periksa kembali isian: {field}",
    }
