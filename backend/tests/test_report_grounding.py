import hashlib

import pytest
import yaml

from app.schemas.report import EvidenceCitation, GroundedSecondOpinionReport
from app.services.report_grounding import (
    GroundingValidationError,
    validate_report_grounding,
)
from dxclinic_ai.retrieval.corpus import load_corpus
from dxclinic_ai.retrieval.retriever import TfidfCorpusRetriever
from dxclinic_ai.retrieval.types import RetrievedEvidence


def build_retriever(tmp_path):
    root = tmp_path / "knowledge_base"
    corpus_dir = root / "corpus"
    corpus_dir.mkdir(parents=True)
    documents = (
        ("alpha", "alpha.txt", "Kalibrasi sensor menggunakan alat ukur standar."),
        ("beta", "beta.txt", "Simpan perangkat pada ruangan kering."),
    )
    sources = []
    for source_id, filename, text in documents:
        raw = text.encode("utf-8")
        (corpus_dir / filename).write_bytes(raw)
        sources.append(
            {
                "source_id": source_id,
                "title": f"Panduan {source_id}",
                "publisher": "Penerbit resmi",
                "url": f"https://example.org/{source_id}",
                "version": "2026-01",
                "path": filename,
                "published_at": "2026-01-15",
                "accessed_at": "2027-01-01",
                "language": "id",
                "license_or_permission": "CC BY 4.0",
                "checksum_sha256": hashlib.sha256(raw).hexdigest(),
                "reviewer": "Reviewer Tim",
                "review_status": "approved",
            }
        )
    manifest_path = root / "manifests" / "corpus.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        yaml.safe_dump(
            {
                "corpus_version": "corpus-grounding-v1",
                "status": "frozen",
                "frozen_for_evaluation": True,
                "chunking": {"max_characters": 240, "overlap_characters": 20},
                "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
                "sources": sources,
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    corpus = load_corpus(manifest_path, require_frozen=True)
    return corpus, TfidfCorpusRetriever(corpus)


def make_citation(evidence, excerpt=None):
    return EvidenceCitation(
        source_id=evidence.source.source_id,
        chunk_id=evidence.chunk_id,
        excerpt=excerpt if excerpt is not None else evidence.excerpt,
    )


def make_report(corpus, citations, section_kind="evidence_explanation"):
    return GroundedSecondOpinionReport(
        sections=[
            {
                "kind": section_kind,
                "content": "Penjelasan berdasarkan evidence sintetis yang diambil.",
                "citations": [item.model_dump() for item in citations],
            }
        ],
        provenance={
            "model_version": "qwen4-35b-a3b",
            "prompt_version": "grounded-report-v1",
            "corpus_version": corpus.manifest.corpus_version,
            "corpus_sha256": corpus.manifest_sha256,
        },
    )


def test_valid_citation_matches_actual_retrieval_and_frozen_corpus(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    evidence = retriever.retrieve("kalibrasi sensor")
    report = make_report(corpus, [make_citation(evidence[0])])

    result = validate_report_grounding(
        report,
        corpus=corpus,
        retrieved_evidence=evidence,
    )

    assert result is report


def test_unused_retrieved_evidence_is_allowed(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    alpha = retriever.retrieve("kalibrasi sensor")
    beta = retriever.retrieve("perangkat")
    report = make_report(corpus, [make_citation(alpha[0])])

    result = validate_report_grounding(
        report,
        corpus=corpus,
        retrieved_evidence=(*alpha, *beta),
    )

    assert result is report


def test_citation_from_corpus_but_not_retrieved_is_rejected(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    alpha = retriever.retrieve("kalibrasi sensor")
    beta = retriever.retrieve("perangkat")
    report = make_report(corpus, [make_citation(beta[0])])

    with pytest.raises(GroundingValidationError, match="tidak berasal dari retrieval aktual"):
        validate_report_grounding(report, corpus=corpus, retrieved_evidence=alpha)


def test_changed_citation_excerpt_is_rejected(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    evidence = retriever.retrieve("kalibrasi sensor")
    citation = make_citation(evidence[0], excerpt="Excerpt sengaja diubah.")
    report = make_report(corpus, [citation])

    with pytest.raises(GroundingValidationError, match="tidak identik"):
        validate_report_grounding(report, corpus=corpus, retrieved_evidence=evidence)


def test_wrong_corpus_version_and_checksum_are_rejected(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    evidence = retriever.retrieve("kalibrasi sensor")
    report = make_report(corpus, [make_citation(evidence[0])])
    wrong_version = report.model_copy(deep=True)
    wrong_version.provenance.corpus_version = "corpus-lain"

    with pytest.raises(GroundingValidationError, match="Versi korpus"):
        validate_report_grounding(wrong_version, corpus=corpus, retrieved_evidence=evidence)

    wrong_checksum = report.model_copy(deep=True)
    wrong_checksum.provenance.corpus_sha256 = "0" * 64
    with pytest.raises(GroundingValidationError, match="Checksum korpus"):
        validate_report_grounding(wrong_checksum, corpus=corpus, retrieved_evidence=evidence)


def test_evidence_that_does_not_match_corpus_is_rejected(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    actual = retriever.retrieve("kalibrasi sensor")[0]
    altered = RetrievedEvidence(
        source=actual.source,
        chunk_id=actual.chunk_id,
        excerpt="Evidence yang diubah.",
        retrieval_score=actual.retrieval_score,
    )
    report = make_report(corpus, [make_citation(altered)])

    with pytest.raises(GroundingValidationError, match="tidak cocok dengan korpus aktif"):
        validate_report_grounding(report, corpus=corpus, retrieved_evidence=(altered,))


def test_duplicate_retrieved_evidence_is_rejected(tmp_path):
    corpus, retriever = build_retriever(tmp_path)
    evidence = retriever.retrieve("kalibrasi sensor")
    report = make_report(corpus, [make_citation(evidence[0])])

    with pytest.raises(GroundingValidationError, match="lebih dari sekali"):
        validate_report_grounding(
            report,
            corpus=corpus,
            retrieved_evidence=(evidence[0], evidence[0]),
        )


def test_non_evidence_section_does_not_require_retrieval(tmp_path):
    corpus, _ = build_retriever(tmp_path)
    report = make_report(corpus, [], section_kind="case_summary")

    result = validate_report_grounding(report, corpus=corpus, retrieved_evidence=())

    assert result is report
