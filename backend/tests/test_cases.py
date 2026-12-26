import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_create_case_after_consent():
    response = client.post("/api/v1/cases", json={"consent": True})

    assert response.status_code == 201
    assert response.json()["status"] == "intake"
    assert response.json()["case_id"]


@pytest.mark.parametrize("body", [{"consent": False}, {}])
def test_case_is_rejected_without_consent(body):
    response = client.post("/api/v1/cases", json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
