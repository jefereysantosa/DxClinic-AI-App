import json
from uuid import UUID

import pytest
from test_intake import INTAKE, client

from app.core.errors import ApiError
from app.main import app
from app.schemas.case import CaseIntake, Finding
from app.schemas.llm import CaseExtraction, LLMResponse
from app.services import cases
from app.services.case_extraction import (
    CASE_EXTRACTION_PROMPT_VERSION,
    QwenCaseExtractor,
    get_case_extractor,
)
from app.services.llm_gateway import LLMStructuredOutputError, LLMTransportError


class StubGateway:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None

    def complete(self, request):
        self.request = request
        if self.error:
            raise self.error
        return self.response


class RecordingExtractor:
    def __init__(self, findings=None, error=None):
        self.findings = findings or []
        self.error = error
        self.calls = []

    def extract(self, intake):
        self.calls.append(intake)
        if self.error:
            raise self.error
        return self.findings


def make_response(findings):
    return LLMResponse(
        model_version="qwen-test",
        prompt_version=CASE_EXTRACTION_PROMPT_VERSION,
        extraction=CaseExtraction(findings=findings),
        provider_request_id="request-1",
    )


def make_extractor(gateway):
    return QwenCaseExtractor(
        gateway,
        model="qwen-test",
        codebook_provider=lambda: {
            "E_201": "Do you have a cough?",
            "E_91": "Do you have a fever?",
            "E_50": "Do you sweat more than usual?",
        },
    )


def test_qwen_extractor_deidentifies_prompt_and_filters_unknown_findings():
    gateway = StubGateway(
        make_response(
            [
                {
                    "feature_code": "E_201",
                    "label": "Batuk",
                    "value": "yes",
                    "duration": "2 hari",
                },
                {"feature_code": "E_91", "label": "Demam", "value": "unknown"},
                {"feature_code": "E_50", "label": "Berkeringat", "value": "no"},
            ]
        )
    )
    extractor = make_extractor(gateway)
    intake = CaseIntake(
        age=45,
        sex="male",
        story="Nama saya Budi Santoso, budi@example.com, 081234567890. Batuk dua hari.",
        red_flags=[],
    )

    findings = extractor.extract(intake)

    assert [item.feature_code for item in findings] == ["E_201", "E_50"]
    request = gateway.request
    assert request.prompt_version == CASE_EXTRACTION_PROMPT_VERSION
    assert request.response_schema == "case_extraction"
    assert request.reasoning_effort == "none"
    prompt_text = " ".join(message.content for message in request.messages)
    assert "Budi Santoso" not in prompt_text
    assert "budi@example.com" not in prompt_text
    assert "081234567890" not in prompt_text
    assert "[NAME]" in prompt_text
    assert "[EMAIL]" in prompt_text
    assert "[PHONE]" in prompt_text
    assert "E_201" in request.messages[0].content
    user_data = json.loads(request.messages[1].content)
    assert user_data["age"] == 45
    assert user_data["sex"] == "male"


def test_qwen_extractor_maps_transport_and_structured_output_errors():
    transport = StubGateway(error=LLMTransportError("HTTP 401 with sensitive detail"))
    with pytest.raises(ApiError) as transport_error:
        make_extractor(transport).extract(CaseIntake(**INTAKE))
    assert transport_error.value.status_code == 503
    assert transport_error.value.code == "LLM_UNAVAILABLE"
    assert "sensitive detail" not in transport_error.value.message

    malformed = StubGateway(error=LLMStructuredOutputError("invalid raw output"))
    with pytest.raises(ApiError) as output_error:
        make_extractor(malformed).extract(CaseIntake(**INTAKE))
    assert output_error.value.status_code == 502
    assert output_error.value.code == "LLM_INVALID_OUTPUT"
    assert "invalid raw output" not in output_error.value.message


def test_qwen_extractor_rejects_composite_codes_not_supported_by_review_schema():
    gateway = StubGateway(
        make_response(
            [
                {
                    "feature_code": "E_54_@_V_161",
                    "label": "Temuan komposit",
                    "value": "yes",
                }
            ]
        )
    )

    with pytest.raises(ApiError) as error:
        make_extractor(gateway).extract(CaseIntake(**INTAKE))

    assert error.value.status_code == 502
    assert error.value.code == "LLM_INVALID_OUTPUT"


def test_qwen_extractor_fails_closed_when_codebook_is_unavailable():
    gateway = StubGateway(make_response([]))
    extractor = QwenCaseExtractor(
        gateway,
        model="qwen-test",
        codebook_provider=dict,
    )

    with pytest.raises(ApiError) as error:
        extractor.extract(CaseIntake(**INTAKE))

    assert error.value.status_code == 503
    assert error.value.code == "MODEL_UNAVAILABLE"
    assert gateway.request is None


def test_intake_endpoint_uses_injected_extractor_and_stores_original_locally():
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    extractor = RecordingExtractor([Finding(feature_code="E_201", label="Batuk", value="yes")])
    app.dependency_overrides[get_case_extractor] = lambda: extractor

    response = client.patch(f"/api/v1/cases/{case_id}/intake", json=INTAKE)

    assert response.status_code == 200
    assert len(extractor.calls) == 1
    assert response.json()["findings"][0]["feature_code"] == "E_201"
    assert cases._intakes[UUID(case_id)].story == INTAKE["story"]


def test_red_flag_exit_does_not_call_extractor():
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    extractor = RecordingExtractor()
    app.dependency_overrides[get_case_extractor] = lambda: extractor

    response = client.patch(
        f"/api/v1/cases/{case_id}/intake",
        json={**INTAKE, "red_flags": ["severe_chest_pain"]},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "safety_exit"
    assert response.json()["findings"] == []
    assert extractor.calls == []


def test_extractor_failure_does_not_write_sample_findings_or_advance_case():
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    error = ApiError(503, "LLM_UNAVAILABLE", "Ekstraksi AI belum tersedia.")
    extractor = RecordingExtractor(error=error)
    app.dependency_overrides[get_case_extractor] = lambda: extractor

    response = client.patch(f"/api/v1/cases/{case_id}/intake", json=INTAKE)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert cases._cases[UUID(case_id)].status == "intake"
    assert UUID(case_id) not in cases._findings
