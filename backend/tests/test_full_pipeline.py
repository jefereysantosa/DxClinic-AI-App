import pytest
from test_case_extraction import StubGateway, make_response
from test_case_reports import StubProvider, write_corpus
from test_intake import INTAKE, client
from test_questions import answer, ask

from app.core.config import Settings
from app.main import app
from app.schemas.case import AnalysisResult, Differential, Finding, Provenance
from app.schemas.report import SECOND_OPINION_DISCLAIMER
from app.services import cases
from app.services.case_extraction import QwenCaseExtractor, get_case_extractor
from app.services.case_reports import CaseReportService, get_case_report_service
from app.services.llm_gateway import LLMStructuredOutputError, LLMTransportError, QwenGateway
from app.services.report_generator import GroundedReportGenerator


class DeterministicLearningCore:
    def analyse(self, *, findings, answers, initial_diagnosis, **_):
        return AnalysisResult(
            differentials=[
                Differential(
                    disease="Kondisi sintetis",
                    score=1.0,
                    evidence_for=["Batuk"],
                    evidence_against=[],
                )
            ],
            reflection=None,
            uncertainty=None,
            provenance=Provenance(model_version="test-learning-core"),
        )


@pytest.fixture(autouse=True)
def use_deterministic_learning_core(monkeypatch):
    monkeypatch.setattr(cases, "get_learning_core", lambda: DeterministicLearningCore())


def findings():
    return [
        Finding(
            feature_code="E_201",
            label="Batuk",
            value="yes",
            duration="2 hari",
        ),
        Finding(
            feature_code="E_162",
            label="Berat badan turun",
            value="yes",
        ),
    ]


def complete_questions(case_id):
    while question := ask(case_id).json()["question"]:
        answer(case_id, question["question_id"], "no")


def make_case_report_service(manifest, provider):
    settings = Settings(_env_file=None, corpus_manifest_path=str(manifest))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen-test")
    return CaseReportService(settings, generator)


def install_extraction_gateway(gateway):
    extractor = QwenCaseExtractor(
        gateway,
        model="qwen-test",
        codebook_provider=lambda: {
            "E_201": "Do you have a cough?",
            "E_162": "Have you lost weight?",
        },
    )
    app.dependency_overrides[get_case_extractor] = lambda: extractor


def test_full_http_pipeline_preserves_analysis_and_validates_grounded_report(tmp_path):
    extraction_gateway = StubGateway(make_response([item.model_dump() for item in findings()]))
    install_extraction_gateway(extraction_gateway)
    manifest, excerpt = write_corpus(tmp_path)
    report_provider = StubProvider(
        {
            "schema_version": "1.0",
            "sections": [
                {
                    "kind": "evidence_explanation",
                    "content": "Penjelasan berdasarkan evidence sintetis.",
                    "citations": [
                        {
                            "source_id": "documentation-source",
                            "chunk_id": "documentation-source:chunk-0001",
                            "excerpt": excerpt,
                        }
                    ],
                }
            ],
        }
    )
    app.dependency_overrides[get_case_report_service] = lambda: make_case_report_service(
        manifest, report_provider
    )
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    intake = {
        **INTAKE,
        "story": (
            "Nama saya Budi Santoso, budi@example.com. "
            "Keluhan batuk dan berat badan turun sejak dua hari."
        ),
        "red_flags": [],
    }

    intake_response = client.patch(f"/api/v1/cases/{case_id}/intake", json=intake)
    assert intake_response.status_code == 200
    confirmed = client.put(
        f"/api/v1/cases/{case_id}/extraction",
        json={"findings": intake_response.json()["findings"]},
    )
    assert confirmed.status_code == 200
    complete_questions(case_id)
    analysis = client.post(f"/api/v1/cases/{case_id}/analysis-runs")
    assert analysis.status_code == 201
    assert analysis.json()["provenance"] == {"model_version": "test-learning-core"}

    brief = client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")

    assert brief.status_code == 200
    body = brief.json()
    assert body["analysis"]["provenance"] == {"model_version": "test-learning-core"}
    assert body["grounded_report_status"] == "ready"
    report = body["grounded_report"]
    assert report["provenance"]["model_version"] == "qwen-test"
    assert report["provenance"]["prompt_version"] == "grounded-report-v1"
    assert report["provenance"]["corpus_version"] == "case-report-corpus-v1"
    assert report["provenance"]["provider_request_id"] == "case-report-request-1"
    assert report["sections"][0]["citations"][0]["excerpt"] == excerpt
    assert report["disclaimer"] == SECOND_OPINION_DISCLAIMER
    prompts = [
        message.content
        for request in [extraction_gateway.request, *report_provider.requests]
        for message in request.messages
    ]
    assert "Budi Santoso" not in "\n".join(prompts)
    assert "budi@example.com" not in "\n".join(prompts)


def test_openapi_exposes_grounded_report_without_credential_fields():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    document = response.json()
    components = document["components"]["schemas"]
    brief = components["GroundedSecondOpinionBrief"]
    assert set(brief["properties"]) >= {
        "case_id",
        "analysis",
        "grounded_report_status",
        "grounded_report",
    }
    assert "GroundedSecondOpinionReport" in components
    assert "api_key" not in brief["properties"]
    assert "api_key" not in components["GroundedSecondOpinionReport"]["properties"]


def test_intake_structured_output_error_is_sanitized_at_http_boundary():
    gateway = StubGateway(error=LLMStructuredOutputError("raw output containing private detail"))
    install_extraction_gateway(gateway)
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    intake = {**INTAKE, "story": "Nama saya Budi Santoso. Batuk.", "red_flags": []}

    response = client.patch(f"/api/v1/cases/{case_id}/intake", json=intake)

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "LLM_INVALID_OUTPUT"
    assert "private detail" not in response.text
    assert "Budi Santoso" not in response.text


def test_brief_provider_error_is_sanitized_after_analysis(tmp_path):
    extraction_gateway = StubGateway(make_response([item.model_dump() for item in findings()]))
    install_extraction_gateway(extraction_gateway)
    manifest, _ = write_corpus(tmp_path)
    provider = StubProvider(
        {},
        error=LLMTransportError("sensitive provider detail"),
    )
    app.dependency_overrides[get_case_report_service] = lambda: make_case_report_service(
        manifest, provider
    )
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    intake = {**INTAKE, "story": "Keluhan batuk dua hari.", "red_flags": []}
    client.patch(f"/api/v1/cases/{case_id}/intake", json=intake)
    client.put(
        f"/api/v1/cases/{case_id}/extraction",
        json={"findings": [item.model_dump() for item in findings()]},
    )
    complete_questions(case_id)
    assert client.post(f"/api/v1/cases/{case_id}/analysis-runs").status_code == 201

    response = client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert "sensitive provider detail" not in response.text
    assert INTAKE["story"] not in response.text


def test_red_flag_exit_does_not_call_extraction_or_report_providers(tmp_path):
    extraction_gateway = StubGateway(make_response([]))
    install_extraction_gateway(extraction_gateway)
    manifest, excerpt = write_corpus(tmp_path)
    report_provider = StubProvider({"schema_version": "1.0", "sections": []})
    app.dependency_overrides[get_case_report_service] = lambda: make_case_report_service(
        manifest, report_provider
    )
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]

    response = client.patch(
        f"/api/v1/cases/{case_id}/intake",
        json={**INTAKE, "red_flags": ["severe_chest_pain"]},
    )
    brief = client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")

    assert response.json()["status"] == "safety_exit"
    assert response.json()["findings"] == []
    assert brief.status_code == 409
    assert extraction_gateway.request is None
    assert report_provider.requests == []
