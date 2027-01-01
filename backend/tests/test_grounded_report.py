import pytest
from pydantic import ValidationError

from app.schemas.report import (
    SECOND_OPINION_DISCLAIMER,
    EvidenceCitation,
    GroundedReportProvenance,
    GroundedReportSection,
    GroundedSecondOpinionReport,
)


def citation(source_id="source-1", chunk_id="source-1:chunk-0001"):
    return EvidenceCitation(
        source_id=source_id,
        chunk_id=chunk_id,
        excerpt="Excerpt sintetis yang benar-benar diambil.",
    )


def provenance():
    return GroundedReportProvenance(
        model_version="qwen4-35b-a3b",
        prompt_version="grounded-report-v1",
        corpus_version="corpus-test-v1",
        corpus_sha256="a" * 64,
        calibration_version="uncertainty-v1",
    )


def report_payload():
    return {
        "schema_version": "1.0",
        "sections": [
            {
                "kind": "case_summary",
                "content": "Pasien melaporkan keluhan sintetis selama dua hari.",
                "citations": [],
            },
            {
                "kind": "evidence_explanation",
                "content": "Penjelasan ini merujuk pada excerpt yang diambil.",
                "citations": [citation().model_dump()],
            },
            {
                "kind": "uncertainty",
                "content": "Hasil tetap perlu ditelaah oleh tenaga medis.",
                "citations": [],
            },
        ],
        "provenance": provenance().model_dump(),
    }


def test_grounded_report_serializes_sections_citations_and_provenance():
    report = GroundedSecondOpinionReport(**report_payload())

    result = report.model_dump()

    assert result["schema_version"] == "1.0"
    assert result["provenance"]["model_version"] == "qwen4-35b-a3b"
    assert result["provenance"]["prompt_version"] == "grounded-report-v1"
    assert result["provenance"]["corpus_version"] == "corpus-test-v1"
    assert result["sections"][1]["citations"][0]["chunk_id"] == "source-1:chunk-0001"
    assert result["disclaimer"] == SECOND_OPINION_DISCLAIMER


def test_evidence_explanation_requires_citation():
    with pytest.raises(ValidationError, match="wajib memiliki sitasi"):
        GroundedReportSection(
            kind="evidence_explanation",
            content="Penjelasan tanpa sumber tidak diterima.",
        )


def test_non_evidence_sections_may_omit_citations():
    section = GroundedReportSection(
        kind="discussion_points",
        content="Diskusikan keluhan dan preferensi pasien dengan klinisi.",
    )

    assert section.citations == []


def test_duplicate_citation_in_one_section_is_rejected():
    with pytest.raises(ValidationError, match="hanya boleh dikutip sekali"):
        GroundedReportSection(
            kind="evidence_explanation",
            content="Dua referensi ke chunk yang sama.",
            citations=[citation(), citation()],
        )


def test_same_citation_can_be_reused_in_different_sections():
    payload = report_payload()
    payload["sections"].append(
        {
            "kind": "initial_diagnosis_review",
            "content": "Bagian lain dapat merujuk kembali pada chunk yang sama.",
            "citations": [citation().model_dump()],
        }
    )

    report = GroundedSecondOpinionReport(**payload)

    assert len(report.sections) == 4


def test_report_rejects_changed_disclaimer_and_unknown_fields():
    changed_disclaimer = report_payload()
    changed_disclaimer["disclaimer"] = "Diagnosis otomatis."
    with pytest.raises(ValidationError, match="tidak boleh diubah"):
        GroundedSecondOpinionReport(**changed_disclaimer)

    unknown_field = report_payload()
    unknown_field["api_key"] = "must-not-be-accepted"
    with pytest.raises(ValidationError):
        GroundedSecondOpinionReport(**unknown_field)


def test_report_rejects_invalid_version_checksum_and_empty_content():
    invalid_version = report_payload()
    invalid_version["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        GroundedSecondOpinionReport(**invalid_version)

    invalid_checksum = report_payload()
    invalid_checksum["provenance"]["corpus_sha256"] = "invalid"
    with pytest.raises(ValidationError):
        GroundedSecondOpinionReport(**invalid_checksum)

    empty_content = report_payload()
    empty_content["sections"][0]["content"] = " "
    with pytest.raises(ValidationError):
        GroundedSecondOpinionReport(**empty_content)
