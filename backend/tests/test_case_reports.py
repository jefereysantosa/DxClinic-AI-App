import hashlib
import json

import pytest
import yaml
from test_analysis import answered_case
from test_extraction import COUGH
from test_intake import client

from app.core.config import Settings
from app.core.errors import ApiError
from app.main import app
from app.schemas.case import AnalysisResult, CaseIntake, Finding, Provenance
from app.schemas.report import (
    GroundedReportContext,
    GroundedReportProvenance,
    GroundedSecondOpinionReport,
)
from app.services.case_reports import CaseReportService, get_case_report_service
from app.services.llm_gateway import LLMTransportError, QwenGateway
from app.services.report_generator import GroundedReportGenerator


class StubProvider:
    def __init__(self, draft=None, error=None):
        self.draft = draft
        self.error = error
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        return {
            "id": "case-report-request-1",
            "model": "qwen-test",
            "choices": [{"message": {"content": json.dumps(self.draft)}}],
        }


class StubCaseReportService:
    def __init__(self, report=None):
        self.report = report
        self.calls = []

    def generate(self, context):
        self.calls.append(context)
        return self.report


def write_corpus(tmp_path):
    root = tmp_path / "knowledge_base"
    corpus_dir = root / "corpus"
    corpus_dir.mkdir(parents=True)
    text = "Untuk laporan sintetis, catat keluhan dan durasi hanya jika diberikan."
    raw = text.encode("utf-8")
    (corpus_dir / "guide.txt").write_bytes(raw)
    manifest = root / "manifests" / "corpus.yaml"
    manifest.parent.mkdir()
    manifest.write_text(
        yaml.safe_dump(
            {
                "corpus_version": "case-report-corpus-v1",
                "status": "frozen",
                "frozen_for_evaluation": True,
                "chunking": {"max_characters": 240, "overlap_characters": 20},
                "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
                "sources": [
                    {
                        "source_id": "documentation-source",
                        "title": "Panduan dokumentasi sintetis",
                        "publisher": "DxClinic synthetic fixture",
                        "url": "https://example.org/documentation",
                        "version": "synthetic-v1",
                        "path": "guide.txt",
                        "published_at": None,
                        "accessed_at": None,
                        "language": "id",
                        "license_or_permission": "Synthetic test fixture",
                        "checksum_sha256": hashlib.sha256(raw).hexdigest(),
                        "reviewer": "Automated nonclinical fixture",
                        "review_status": "approved",
                    }
                ],
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return manifest, text


def make_context():
    return GroundedReportContext(
        intake=CaseIntake(
            age=45,
            sex="male",
            story="Nama saya Budi Santoso, budi@example.com. Keluhan batuk dua hari.",
            red_flags=[],
        ),
        findings=[
            Finding(
                feature_code="E_201",
                label="Batuk",
                value="yes",
                duration="2 hari",
            )
        ],
        answers=[],
        analysis=AnalysisResult(
            differentials=[],
            reflection=None,
            uncertainty=None,
            provenance=Provenance(model_version="sample"),
        ),
    )


def make_draft(excerpt, changed_excerpt=None):
    return {
        "schema_version": "1.0",
        "sections": [
            {
                "kind": "evidence_explanation",
                "content": "Penjelasan berdasarkan evidence sintetis.",
                "citations": [
                    {
                        "source_id": "documentation-source",
                        "chunk_id": "documentation-source:chunk-0001",
                        "excerpt": changed_excerpt or excerpt,
                    }
                ],
            }
        ],
    }


def make_service(manifest, provider):
    settings = Settings(_env_file=None, corpus_manifest_path=str(manifest))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen-test")
    return CaseReportService(settings, generator)


def test_case_report_service_generates_grounded_report_without_exposing_identity(tmp_path):
    manifest, excerpt = write_corpus(tmp_path)
    provider = StubProvider(make_draft(excerpt))
    service = make_service(manifest, provider)

    report = service.generate(make_context())

    assert report is not None
    assert report.provenance.model_version == "qwen-test"
    assert report.provenance.corpus_version == "case-report-corpus-v1"
    assert report.provenance.provider_request_id == "case-report-request-1"
    assert report.sections[0].citations[0].excerpt == excerpt
    assert len(provider.requests) == 1
    prompt = " ".join(message.content for message in provider.requests[0].messages)
    assert "Budi Santoso" not in prompt
    assert "budi@example.com" not in prompt
    assert "[NAME]" in prompt
    assert "[EMAIL]" in prompt


def test_case_report_service_returns_none_when_corpus_is_not_configured():
    provider = StubProvider({})
    service = CaseReportService(
        Settings(_env_file=None, corpus_manifest_path=None),
        GroundedReportGenerator(QwenGateway(provider), model="qwen-test"),
    )

    assert service.generate(make_context()) is None
    assert provider.requests == []


def test_case_report_service_maps_missing_corpus_to_safe_error(tmp_path):
    provider = StubProvider({})
    service = make_service(tmp_path / "missing.yaml", provider)

    with pytest.raises(ApiError) as error:
        service.generate(make_context())

    assert error.value.status_code == 503
    assert error.value.code == "CORPUS_UNAVAILABLE"
    assert provider.requests == []


def test_case_report_service_maps_provider_error_without_raw_detail(tmp_path):
    manifest, excerpt = write_corpus(tmp_path)
    provider = StubProvider(
        make_draft(excerpt),
        error=LLMTransportError("sensitive provider detail"),
    )
    service = make_service(manifest, provider)

    with pytest.raises(ApiError) as error:
        service.generate(make_context())

    assert error.value.status_code == 503
    assert error.value.code == "LLM_UNAVAILABLE"
    assert "sensitive provider detail" not in error.value.message


def test_case_report_service_maps_grounding_failure(tmp_path):
    manifest, excerpt = write_corpus(tmp_path)
    provider = StubProvider(make_draft(excerpt, changed_excerpt="Excerpt berubah."))
    service = make_service(manifest, provider)

    with pytest.raises(ApiError) as error:
        service.generate(make_context())

    assert error.value.status_code == 502
    assert error.value.code == "GROUNDING_VALIDATION_FAILED"


def test_case_report_service_allows_uncertainty_draft_without_evidence(tmp_path):
    manifest, _ = write_corpus(tmp_path)
    draft = {
        "schema_version": "1.0",
        "sections": [
            {
                "kind": "uncertainty",
                "content": "Evidence tidak mencukupi untuk kesimpulan.",
                "citations": [],
            }
        ],
    }
    provider = StubProvider(draft)
    service = make_service(manifest, provider)

    report = service.generate(make_context())

    assert report is not None
    assert report.sections[0].kind == "uncertainty"


def valid_report():
    return GroundedSecondOpinionReport(
        sections=[
            {
                "kind": "case_summary",
                "content": "Ringkasan kasus sintetis.",
                "citations": [],
            }
        ],
        provenance=GroundedReportProvenance(
            model_version="qwen-test",
            prompt_version="grounded-report-v1",
            corpus_version="case-report-corpus-v1",
            corpus_sha256="a" * 64,
        ),
    )


def test_brief_endpoint_extends_existing_analysis_with_grounded_report():
    case_id = answered_case([COUGH])
    report_service = StubCaseReportService(valid_report())
    app.dependency_overrides[get_case_report_service] = lambda: report_service

    response = client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")

    assert response.status_code == 200
    body = response.json()
    assert len(report_service.calls) == 1
    expected_version = report_service.calls[0].analysis.provenance.model_version
    assert body["analysis"]["provenance"] == {"model_version": expected_version}
    assert body["grounded_report_status"] == "ready"
    assert body["grounded_report"]["provenance"]["model_version"] == "qwen-test"
    assert len(report_service.calls) == 1


def test_report_service_is_not_called_when_analysis_is_rejected():
    case_id = client.post("/api/v1/cases", json={"consent": True}).json()["case_id"]
    report_service = StubCaseReportService(valid_report())
    app.dependency_overrides[get_case_report_service] = lambda: report_service

    response = client.get(f"/api/v1/cases/{case_id}/second-opinion-brief")

    assert response.status_code == 409
    assert report_service.calls == []
