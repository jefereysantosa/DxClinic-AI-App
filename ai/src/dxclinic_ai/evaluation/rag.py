from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from dxclinic_ai.data.config import load_yaml
from dxclinic_ai.evaluation.protocol import (
    assert_final_evaluation_ready,
    validate_development_protocol,
)
from dxclinic_ai.retrieval.types import RetrievedEvidence

SystemName = Literal["direct_llm", "rag"]


def _required(value: str, name: str) -> None:
    if not value.strip():
        raise ValueError(f"{name} wajib diisi.")


@dataclass(frozen=True)
class EvaluationVignette:
    case_id: str
    split: Literal["train", "calibration", "test"]
    content: str
    confirmed_finding_codes: tuple[str, ...]

    def __post_init__(self) -> None:
        _required(self.case_id, "case_id")
        _required(self.content, "content")
        if self.split not in {"train", "calibration", "test"}:
            raise ValueError("split vignette tidak valid.")
        if len(set(self.confirmed_finding_codes)) != len(self.confirmed_finding_codes):
            raise ValueError("confirmed_finding_codes harus unik.")


@dataclass(frozen=True)
class ReportCitation:
    source_id: str
    chunk_id: str
    excerpt: str

    def __post_init__(self) -> None:
        for name in ("source_id", "chunk_id", "excerpt"):
            _required(getattr(self, name), name)


@dataclass(frozen=True)
class ReportSection:
    kind: str
    content: str
    citations: tuple[ReportCitation, ...] = ()

    def __post_init__(self) -> None:
        _required(self.kind, "kind")
        _required(self.content, "content")
        references = {(item.source_id, item.chunk_id) for item in self.citations}
        if len(references) != len(self.citations):
            raise ValueError("Sitasi pada satu section harus unik.")


@dataclass(frozen=True)
class ReportOutput:
    system: SystemName
    case_id: str
    model_version: str
    prompt_version: str
    sections: tuple[ReportSection, ...]
    extracted_finding_codes: tuple[str, ...] = ()
    corpus_version: str | None = None
    calibration_version: str | None = None
    retrieved_evidence: tuple[RetrievedEvidence, ...] = ()

    def __post_init__(self) -> None:
        for name in ("case_id", "model_version", "prompt_version"):
            _required(getattr(self, name), name)
        if self.system not in {"direct_llm", "rag"}:
            raise ValueError("Sistem report tidak valid.")
        if not self.sections:
            raise ValueError("Report harus memiliki minimal satu section.")
        if len(set(self.extracted_finding_codes)) != len(self.extracted_finding_codes):
            raise ValueError("extracted_finding_codes harus unik.")
        references = [(item.source.source_id, item.chunk_id) for item in self.retrieved_evidence]
        if len(set(references)) != len(references):
            raise ValueError("Retrieved evidence harus unik per case.")
        if self.system == "direct_llm" and (
            self.retrieved_evidence or self.corpus_version is not None
        ):
            raise ValueError("Direct LLM baseline tidak boleh menggunakan retrieval/korpus.")
        if self.system == "rag":
            _required(self.corpus_version or "", "corpus_version untuk RAG")


@dataclass(frozen=True)
class FaithfulnessReview:
    system: SystemName
    case_id: str
    section_index: int
    claim_count: int
    supported_claim_count: int
    reviewer: str

    def __post_init__(self) -> None:
        _required(self.case_id, "case_id")
        _required(self.reviewer, "reviewer")
        if self.system not in {"direct_llm", "rag"}:
            raise ValueError("Sistem review tidak valid.")
        if self.section_index < 0:
            raise ValueError("section_index tidak boleh negatif.")
        if self.claim_count <= 0:
            raise ValueError("claim_count harus positif.")
        if not 0 <= self.supported_claim_count <= self.claim_count:
            raise ValueError("supported_claim_count harus berada dalam rentang claim_count.")


FAILURE_CATEGORIES = (
    "extraction_error",
    "diagnosis_missing",
    "overconfidence",
    "red_flag_missed",
    "retrieval_error",
    "report_unfaithful",
    "citation_incorrect",
    "unsupported_finding",
)


@dataclass(frozen=True)
class FailureRecord:
    system: SystemName
    case_id: str
    category: str
    reviewer: str

    def __post_init__(self) -> None:
        _required(self.case_id, "case_id")
        _required(self.reviewer, "reviewer")
        if self.system not in {"direct_llm", "rag"}:
            raise ValueError("Sistem failure record tidak valid.")
        if self.category not in FAILURE_CATEGORIES:
            raise ValueError("Kategori failure tidak valid.")


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _versions(outputs: list[ReportOutput]) -> dict[str, str | None]:
    versions = {
        (
            item.model_version,
            item.prompt_version,
            item.corpus_version,
            item.calibration_version,
        )
        for item in outputs
    }
    if len(versions) != 1:
        raise ValueError("Versi model/prompt/korpus/kalibrasi harus konsisten per sistem.")
    model, prompt, corpus, calibration = next(iter(versions))
    return {
        "model_version": model,
        "prompt_version": prompt,
        "corpus_version": corpus,
        "calibration_version": calibration,
    }


def _system_metrics(
    outputs: list[ReportOutput],
    vignettes: dict[str, EvaluationVignette],
    reviews: list[FaithfulnessReview],
) -> dict[str, Any]:
    extracted_count = 0
    unsupported_count = 0
    citation_count = 0
    valid_citation_count = 0
    reports_without_citations = 0
    for output in outputs:
        confirmed = set(vignettes[output.case_id].confirmed_finding_codes)
        extracted_count += len(output.extracted_finding_codes)
        unsupported_count += sum(code not in confirmed for code in output.extracted_finding_codes)
        evidence = {
            (item.source.source_id, item.chunk_id): item.excerpt
            for item in output.retrieved_evidence
        }
        section_citations = [
            citation for section in output.sections for citation in section.citations
        ]
        citation_count += len(section_citations)
        if not section_citations:
            reports_without_citations += 1
        valid_citation_count += sum(
            evidence.get((item.source_id, item.chunk_id)) == item.excerpt
            for item in section_citations
        )

    claim_count = sum(item.claim_count for item in reviews)
    supported_claim_count = sum(item.supported_claim_count for item in reviews)
    return {
        "case_count": len(outputs),
        "versions": _versions(outputs),
        "citation_accuracy": _ratio(valid_citation_count, citation_count),
        "citation_count": citation_count,
        "valid_citation_count": valid_citation_count,
        "reports_without_citations": reports_without_citations,
        "extracted_finding_count": extracted_count,
        "unsupported_finding_count": unsupported_count,
        "unsupported_finding_rate": _ratio(unsupported_count, extracted_count),
        "evidence_faithfulness": _ratio(supported_claim_count, claim_count),
        "reviewed_claim_count": claim_count,
        "supported_claim_count": supported_claim_count,
    }


def evaluate_rag_experiment(
    vignettes: tuple[EvaluationVignette, ...],
    outputs: tuple[ReportOutput, ...],
    reviews: tuple[FaithfulnessReview, ...],
    protocol_path: Path,
    failures: tuple[FailureRecord, ...] = (),
) -> dict[str, Any]:
    validate_development_protocol(load_yaml(protocol_path))
    if not vignettes:
        raise ValueError("Evaluasi RAG memerlukan minimal satu vignette.")
    if any(item.split == "calibration" for item in vignettes):
        raise ValueError("Calibration split hanya digunakan untuk kalibrasi, bukan seleksi RAG.")
    if any(item.split == "test" for item in vignettes):
        assert_final_evaluation_ready(protocol_path)

    vignette_map = {item.case_id: item for item in vignettes}
    if len(vignette_map) != len(vignettes):
        raise ValueError("case_id vignette harus unik.")
    by_system: dict[str, dict[str, ReportOutput]] = {"direct_llm": {}, "rag": {}}
    for output in outputs:
        if output.case_id not in vignette_map:
            raise ValueError(f"Output merujuk case yang tidak dikenal: {output.case_id}")
        system_outputs = by_system[output.system]
        if output.case_id in system_outputs:
            raise ValueError("Setiap sistem hanya boleh memiliki satu output per case.")
        system_outputs[output.case_id] = output
    expected_ids = set(vignette_map)
    for system, system_outputs in by_system.items():
        if set(system_outputs) != expected_ids:
            raise ValueError(
                f"Output {system} harus mencakup vignette yang sama secara berpasangan."
            )

    review_map: dict[str, list[FaithfulnessReview]] = {"direct_llm": [], "rag": []}
    review_references = set()
    for review in reviews:
        output = by_system[review.system].get(review.case_id)
        if output is None:
            raise ValueError("Review merujuk case/sistem yang tidak tersedia.")
        if review.section_index >= len(output.sections):
            raise ValueError("section_index review melebihi jumlah section report.")
        reference = (review.system, review.case_id, review.section_index)
        if reference in review_references:
            raise ValueError("Satu section hanya boleh memiliki satu review per sistem.")
        review_references.add(reference)
        review_map[review.system].append(review)

    failure_counts = {
        system: {category: 0 for category in FAILURE_CATEGORIES} for system in by_system
    }
    for failure in failures:
        if failure.case_id not in by_system[failure.system]:
            raise ValueError("Failure record merujuk case/sistem yang tidak tersedia.")
        failure_counts[failure.system][failure.category] += 1

    metrics = {
        system: _system_metrics(list(system_outputs.values()), vignette_map, review_map[system])
        for system, system_outputs in by_system.items()
    }
    comparison = {}
    for name in (
        "citation_accuracy",
        "unsupported_finding_rate",
        "evidence_faithfulness",
    ):
        rag_value = metrics["rag"][name]
        direct_value = metrics["direct_llm"][name]
        comparison[name] = (
            rag_value - direct_value if rag_value is not None and direct_value is not None else None
        )
    return {
        "protocol_path": str(protocol_path),
        "paired_case_ids": sorted(expected_ids),
        "systems": metrics,
        "rag_minus_direct_llm": comparison,
        "failure_taxonomy": {
            "review_status": "recorded" if failures else "not_recorded",
            "record_count": len(failures),
            "by_system": failure_counts,
        },
    }
