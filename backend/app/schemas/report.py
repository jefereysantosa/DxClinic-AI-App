from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.case import (
    AnalysisResult,
    AnsweredQuestion,
    CaseIntake,
    Finding,
)
from app.schemas.case import SecondOpinionBrief as CaseSecondOpinionBrief

SECOND_OPINION_DISCLAIMER = (
    "Ringkasan ini merupakan pendamping telaah untuk konsultasi atau second opinion, "
    "bukan diagnosis final atau pengganti penilaian tenaga medis. Jangan memulai, "
    "menghentikan, atau mengubah pengobatan tanpa berkonsultasi dengan tenaga medis."
)


class _StrictReportModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EvidenceCitation(_StrictReportModel):
    source_id: str = Field(min_length=1, max_length=100)
    chunk_id: str = Field(min_length=1, max_length=150)
    excerpt: str = Field(min_length=1, max_length=5000)


class GroundedReportSection(_StrictReportModel):
    kind: Literal[
        "case_summary",
        "evidence_explanation",
        "initial_diagnosis_review",
        "discussion_points",
        "uncertainty",
        "safety",
    ]
    content: str = Field(min_length=1, max_length=5000)
    citations: list[EvidenceCitation] = Field(default_factory=list, max_length=20)

    @field_validator("citations")
    @classmethod
    def reject_duplicate_citations(
        cls, citations: list[EvidenceCitation]
    ) -> list[EvidenceCitation]:
        references = {(item.source_id, item.chunk_id) for item in citations}
        if len(references) != len(citations):
            raise ValueError("Satu chunk sumber hanya boleh dikutip sekali per bagian.")
        return citations

    @model_validator(mode="after")
    def require_evidence_citations(self) -> "GroundedReportSection":
        if self.kind == "evidence_explanation" and not self.citations:
            raise ValueError("Bagian evidence_explanation wajib memiliki sitasi.")
        return self


class GroundedReportContext(_StrictReportModel):
    intake: CaseIntake
    findings: list[Finding] = Field(default_factory=list, max_length=100)
    answers: list[AnsweredQuestion] = Field(default_factory=list, max_length=100)
    analysis: AnalysisResult


class GroundedReportDraft(_StrictReportModel):
    schema_version: Literal["1.0"] = "1.0"
    sections: list[GroundedReportSection] = Field(min_length=1, max_length=20)


class GroundedReportDraftResponse(_StrictReportModel):
    model_version: str = Field(min_length=1, max_length=100)
    prompt_version: str = Field(min_length=1, max_length=100)
    draft: GroundedReportDraft
    provider_request_id: str | None = Field(default=None, max_length=200)


class GroundedReportProvenance(_StrictReportModel):
    model_version: str = Field(min_length=1, max_length=100)
    prompt_version: str = Field(min_length=1, max_length=100)
    corpus_version: str = Field(min_length=1, max_length=100)
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    calibration_version: str | None = Field(default=None, min_length=1, max_length=100)
    provider_request_id: str | None = Field(default=None, max_length=200)


class GroundedSecondOpinionReport(GroundedReportDraft):
    provenance: GroundedReportProvenance
    disclaimer: str = Field(
        default=SECOND_OPINION_DISCLAIMER,
        min_length=1,
        max_length=500,
    )

    @field_validator("disclaimer")
    @classmethod
    def preserve_fixed_disclaimer(cls, disclaimer: str) -> str:
        if disclaimer != SECOND_OPINION_DISCLAIMER:
            raise ValueError("Disclaimer second opinion tidak boleh diubah.")
        return disclaimer


class GroundedSecondOpinionBrief(CaseSecondOpinionBrief):
    grounded_report_status: Literal["not_configured", "ready"] = "not_configured"
    grounded_report: GroundedSecondOpinionReport | None = None
