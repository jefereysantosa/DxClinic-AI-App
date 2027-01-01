from pathlib import Path

import pytest

from dxclinic_ai.evaluation.protocol import ProtocolNotReadyError
from dxclinic_ai.evaluation.rag import (
    EvaluationVignette,
    FaithfulnessReview,
    ReportCitation,
    ReportOutput,
    ReportSection,
    evaluate_rag_experiment,
)
from dxclinic_ai.retrieval.types import RetrievedEvidence, SourceReference

PROTOCOL_PATH = Path(__file__).resolve().parents[2] / "ai/configs/evaluation/protocol.yaml"


def vignette(case_id="case-1", split="train"):
    return EvaluationVignette(
        case_id=case_id,
        split=split,
        content="Kasus nonklinis sintetis untuk evaluasi format.",
        confirmed_finding_codes=("E_201",),
    )


def evidence():
    source = SourceReference(
        source_id="source-1",
        title="Panduan sintetis",
        publisher="Penerbit resmi",
        url="https://example.org/guide",
        version="v1",
        checksum_sha256="a" * 64,
        license_or_permission="Synthetic test fixture",
        review_status="approved",
        reviewer="Reviewer Tim",
    )
    return RetrievedEvidence(
        source=source,
        chunk_id="chunk-1",
        excerpt="Excerpt yang benar-benar diambil.",
        retrieval_score=0.9,
    )


def output(
    system,
    case_id="case-1",
    citations=(),
    extracted=("E_201",),
    retrieved=(),
    model_version="qwen-test",
):
    return ReportOutput(
        system=system,
        case_id=case_id,
        model_version=model_version,
        prompt_version="prompt-v1",
        corpus_version="corpus-v1" if system == "rag" else None,
        calibration_version="calibration-v1",
        sections=(
            ReportSection(
                kind="evidence_explanation" if citations else "case_summary",
                content="Isi report sintetis.",
                citations=tuple(citations),
            ),
        ),
        extracted_finding_codes=tuple(extracted),
        retrieved_evidence=tuple(retrieved),
    )


def paired_outputs(case_id="case-1"):
    return (
        output("direct_llm", case_id=case_id),
        output("rag", case_id=case_id),
    )


def test_paired_rag_evaluation_computes_citations_findings_and_human_review():
    retrieved = evidence()
    direct = output(
        "direct_llm",
        extracted=("E_201", "E_999"),
    )
    rag = output(
        "rag",
        citations=(
            ReportCitation("source-1", "chunk-1", retrieved.excerpt),
            ReportCitation("source-1", "chunk-2", "Excerpt tidak diambil."),
        ),
        retrieved=(retrieved,),
    )
    reviews = (
        FaithfulnessReview("direct_llm", "case-1", 0, 2, 1, "Reviewer A"),
        FaithfulnessReview("rag", "case-1", 0, 2, 2, "Reviewer A"),
    )

    result = evaluate_rag_experiment(
        (vignette(),),
        (direct, rag),
        reviews,
        PROTOCOL_PATH,
    )

    direct_metrics = result["systems"]["direct_llm"]
    rag_metrics = result["systems"]["rag"]
    assert direct_metrics["citation_accuracy"] is None
    assert direct_metrics["unsupported_finding_rate"] == 0.5
    assert direct_metrics["evidence_faithfulness"] == 0.5
    assert rag_metrics["citation_accuracy"] == 0.5
    assert rag_metrics["valid_citation_count"] == 1
    assert rag_metrics["unsupported_finding_rate"] == 0.0
    assert rag_metrics["evidence_faithfulness"] == 1.0
    assert result["rag_minus_direct_llm"]["citation_accuracy"] is None
    assert result["rag_minus_direct_llm"]["unsupported_finding_rate"] == -0.5
    assert result["rag_minus_direct_llm"]["evidence_faithfulness"] == 0.5


def test_metrics_do_not_treat_missing_citations_or_reviews_as_perfect():
    result = evaluate_rag_experiment(
        (vignette(),),
        paired_outputs(),
        (),
        PROTOCOL_PATH,
    )

    for system in ("direct_llm", "rag"):
        metrics = result["systems"][system]
        assert metrics["citation_accuracy"] is None
        assert metrics["reports_without_citations"] == 1
        assert metrics["unsupported_finding_rate"] == 0.0
        assert metrics["evidence_faithfulness"] is None
        assert metrics["reviewed_claim_count"] == 0


def test_evaluation_requires_paired_case_ids():
    with pytest.raises(ValueError, match="berpasangan"):
        evaluate_rag_experiment(
            (vignette(),),
            (output("direct_llm"),),
            (),
            PROTOCOL_PATH,
        )


def test_direct_baseline_cannot_use_retrieval_and_rag_requires_corpus_version():
    with pytest.raises(ValueError, match="Direct LLM"):
        output("direct_llm", retrieved=(evidence(),))
    with pytest.raises(ValueError, match="corpus_version"):
        ReportOutput(
            system="rag",
            case_id="case-1",
            model_version="qwen-test",
            prompt_version="prompt-v1",
            sections=(ReportSection("case_summary", "Kasus sintetis."),),
        )


def test_calibration_is_rejected_and_test_remains_locked():
    with pytest.raises(ValueError, match="Calibration split"):
        evaluate_rag_experiment(
            (vignette(split="calibration"),),
            paired_outputs(),
            (),
            PROTOCOL_PATH,
        )
    with pytest.raises(ProtocolNotReadyError, match="locked"):
        evaluate_rag_experiment(
            (vignette(split="test"),),
            paired_outputs(),
            (),
            PROTOCOL_PATH,
        )


def test_review_must_reference_existing_section_and_valid_claim_counts():
    review = FaithfulnessReview("rag", "case-1", 3, 1, 1, "Reviewer A")
    with pytest.raises(ValueError, match="section_index"):
        evaluate_rag_experiment(
            (vignette(),),
            paired_outputs(),
            (review,),
            PROTOCOL_PATH,
        )
    with pytest.raises(ValueError, match="claim_count"):
        FaithfulnessReview("rag", "case-1", 0, 0, 0, "Reviewer A")
    with pytest.raises(ValueError, match="supported_claim_count"):
        FaithfulnessReview("rag", "case-1", 0, 2, 3, "Reviewer A")


def test_versions_must_be_consistent_across_cases_per_system():
    outputs = (
        output("direct_llm", case_id="case-1"),
        output("direct_llm", case_id="case-2"),
        output("rag", case_id="case-1", model_version="qwen-a"),
        output("rag", case_id="case-2", model_version="qwen-b"),
    )

    with pytest.raises(ValueError, match="konsisten per sistem"):
        evaluate_rag_experiment(
            (vignette("case-1"), vignette("case-2")),
            outputs,
            (),
            PROTOCOL_PATH,
        )


def test_duplicate_section_review_is_rejected():
    reviews = (
        FaithfulnessReview("rag", "case-1", 0, 1, 1, "Reviewer A"),
        FaithfulnessReview("rag", "case-1", 0, 1, 1, "Reviewer A"),
    )

    with pytest.raises(ValueError, match="satu review"):
        evaluate_rag_experiment(
            (vignette(),),
            paired_outputs(),
            reviews,
            PROTOCOL_PATH,
        )
