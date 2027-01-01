import json

import pytest

from app.schemas.case import (
    AnalysisResult,
    CaseIntake,
    Differential,
    Finding,
    Provenance,
    UncertaintyResult,
)
from app.schemas.report import (
    SECOND_OPINION_DISCLAIMER,
    EvidenceCitation,
    GroundedReportContext,
)
from app.services.llm_gateway import (
    LLMConfigurationError,
    LLMStructuredOutputError,
    QwenGateway,
)
from app.services.report_generator import (
    GROUNDED_REPORT_PROMPT_VERSION,
    GroundedReportGenerator,
    build_grounded_report_request,
)
from app.services.report_grounding import GroundingValidationError
from dxclinic_ai.retrieval.corpus import CorpusChunk, LoadedCorpus
from dxclinic_ai.retrieval.types import CorpusManifest, RetrievedEvidence, SourceReference


class CapturingProvider:
    def __init__(self, content, model="qwen4-35b-a3b"):
        self.content = content
        self.model = model
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        return {
            "id": "report-request-1",
            "model": self.model,
            "choices": [{"message": {"content": self.content}}],
        }


def make_corpus_and_evidence():
    source = SourceReference(
        source_id="source-1",
        title="Panduan perangkat sintetis",
        publisher="Penerbit resmi",
        url="https://example.org/manual",
        version="2026-01",
        checksum_sha256="a" * 64,
        license_or_permission="CC BY 4.0",
        reviewer="Reviewer Tim",
        review_status="approved",
    )
    chunk_text = "Kalibrasi sensor menggunakan alat ukur standar."
    chunk = CorpusChunk(
        source=source,
        chunk_id="source-1:chunk-0001",
        text=chunk_text,
        start_char=0,
        end_char=len(chunk_text),
    )
    corpus = LoadedCorpus(
        manifest=CorpusManifest(
            corpus_version="corpus-report-v1",
            sources=(source,),
            status="frozen",
            frozen_for_evaluation=True,
        ),
        chunks=(chunk,),
        manifest_name="corpus",
        manifest_sha256="b" * 64,
        chunk_size=240,
        chunk_overlap=20,
        retrieval_algorithm="tfidf_cosine",
        ngram_range=(1, 2),
    )
    evidence = RetrievedEvidence(
        source=source,
        chunk_id=chunk.chunk_id,
        excerpt=chunk.text,
        retrieval_score=0.9,
    )
    return corpus, evidence


def make_context():
    intake = CaseIntake(
        age=45,
        sex="male",
        story="Kasus sintetis dengan batuk selama dua hari.",
        initial_diagnosis="Diagnosis awal sintetis",
        red_flags=[],
    )
    analysis = AnalysisResult(
        differentials=[
            Differential(
                disease="Kondisi sintetis",
                score=0.8,
                evidence_for=["Batuk"],
                evidence_against=[],
            )
        ],
        reflection=None,
        uncertainty=UncertaintyResult(
            prediction_set=None,
            ood=None,
            abstained=False,
            reason=None,
            model_version="naive-bayes-v1",
            calibration_version="uncertainty-v1",
        ),
        provenance=Provenance(model_version="naive-bayes-v1"),
    )
    return GroundedReportContext(
        intake=intake,
        findings=[
            Finding(
                feature_code="E_201",
                label="Batuk",
                value="yes",
                duration="2 hari",
            )
        ],
        answers=[],
        analysis=analysis,
    )


def make_citation(evidence, excerpt=None):
    return EvidenceCitation(
        source_id=evidence.source.source_id,
        chunk_id=evidence.chunk_id,
        excerpt=excerpt if excerpt is not None else evidence.excerpt,
    )


def make_draft(citations):
    return {
        "schema_version": "1.0",
        "sections": [
            {
                "kind": "evidence_explanation",
                "content": "Penjelasan berdasarkan excerpt sintetis.",
                "citations": [item.model_dump() for item in citations],
            }
        ],
    }


def test_prompt_builder_uses_supplied_context_corpus_and_evidence():
    corpus, evidence = make_corpus_and_evidence()
    context = make_context()

    request = build_grounded_report_request(
        model="qwen4-35b-a3b",
        context=context,
        corpus=corpus,
        retrieved_evidence=(evidence,),
    )

    assert request.prompt_version == GROUNDED_REPORT_PROMPT_VERSION
    assert request.response_schema == "grounded_report"
    assert request.reasoning_effort == "none"
    prompt_data = json.loads(request.messages[1].content)
    assert prompt_data["case"]["findings"][0]["feature_code"] == "E_201"
    assert prompt_data["retrieved_evidence"] == [evidence.to_dict()]
    assert prompt_data["corpus"]["version"] == "corpus-report-v1"
    assert "never invent sources" in request.messages[0].content


def test_generator_builds_report_with_trusted_provenance_and_fixed_disclaimer():
    corpus, evidence = make_corpus_and_evidence()
    provider = CapturingProvider(json.dumps(make_draft([make_citation(evidence)])))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen4-35b-a3b")

    report = generator.generate(
        make_context(),
        corpus=corpus,
        retrieved_evidence=(evidence,),
    )

    assert report.provenance.model_version == "qwen4-35b-a3b"
    assert report.provenance.prompt_version == "grounded-report-v1"
    assert report.provenance.corpus_version == "corpus-report-v1"
    assert report.provenance.corpus_sha256 == "b" * 64
    assert report.provenance.calibration_version == "uncertainty-v1"
    assert report.provenance.provider_request_id == "report-request-1"
    assert report.disclaimer == SECOND_OPINION_DISCLAIMER
    assert report.sections[0].citations[0].excerpt == evidence.excerpt


def test_generator_rejects_altered_citation_excerpt():
    corpus, evidence = make_corpus_and_evidence()
    citation = make_citation(evidence, excerpt="Excerpt yang diubah.")
    provider = CapturingProvider(json.dumps(make_draft([citation])))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen4-35b-a3b")

    with pytest.raises(GroundingValidationError, match="tidak identik"):
        generator.generate(make_context(), corpus=corpus, retrieved_evidence=(evidence,))


def test_generator_rejects_citation_that_was_not_retrieved():
    corpus, evidence = make_corpus_and_evidence()
    citation = EvidenceCitation(
        source_id=evidence.source.source_id,
        chunk_id="source-1:chunk-9999",
        excerpt=evidence.excerpt,
    )
    provider = CapturingProvider(json.dumps(make_draft([citation])))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen4-35b-a3b")

    with pytest.raises(GroundingValidationError, match="tidak berasal dari retrieval aktual"):
        generator.generate(make_context(), corpus=corpus, retrieved_evidence=(evidence,))


def test_report_gateway_rejects_model_supplied_provenance():
    _, evidence = make_corpus_and_evidence()
    draft = make_draft([make_citation(evidence)])
    draft["provenance"] = {"model_version": "model-karangan"}
    provider = CapturingProvider(json.dumps(draft))
    corpus, _ = make_corpus_and_evidence()
    request = build_grounded_report_request(
        model="qwen4-35b-a3b",
        context=make_context(),
        corpus=corpus,
        retrieved_evidence=(evidence,),
    )

    with pytest.raises(LLMStructuredOutputError, match="GroundedReportDraft"):
        QwenGateway(provider).complete_grounded_report(request)


def test_report_gateway_rejects_evidence_explanation_without_citations():
    corpus, evidence = make_corpus_and_evidence()
    provider = CapturingProvider(json.dumps(make_draft([])))
    request = build_grounded_report_request(
        model="qwen4-35b-a3b",
        context=make_context(),
        corpus=corpus,
        retrieved_evidence=(evidence,),
    )

    with pytest.raises(LLMStructuredOutputError, match="GroundedReportDraft"):
        QwenGateway(provider).complete_grounded_report(request)


def test_gateway_enforces_request_response_schema_before_provider_call():
    corpus, evidence = make_corpus_and_evidence()
    provider = CapturingProvider(json.dumps(make_draft([make_citation(evidence)])))
    gateway = QwenGateway(provider)
    request = build_grounded_report_request(
        model="qwen4-35b-a3b",
        context=make_context(),
        corpus=corpus,
        retrieved_evidence=(evidence,),
    )

    with pytest.raises(LLMConfigurationError, match="case_extraction"):
        gateway.complete(request)
    with pytest.raises(LLMConfigurationError, match="grounded_report"):
        gateway.complete_grounded_report(
            request.model_copy(update={"response_schema": "case_extraction"})
        )
    assert provider.requests == []


def test_generator_allows_uncertainty_report_without_retrieved_evidence():
    corpus, _ = make_corpus_and_evidence()
    draft = {
        "schema_version": "1.0",
        "sections": [
            {
                "kind": "uncertainty",
                "content": "Tidak ada sumber yang diambil; kesimpulan dibatasi.",
                "citations": [],
            }
        ],
    }
    provider = CapturingProvider(json.dumps(draft))
    generator = GroundedReportGenerator(QwenGateway(provider), model="qwen4-35b-a3b")

    report = generator.generate(make_context(), corpus=corpus, retrieved_evidence=())

    assert report.sections[0].kind == "uncertainty"
    assert report.sections[0].citations == []
