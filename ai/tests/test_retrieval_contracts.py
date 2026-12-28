import pytest

from dxclinic_ai.retrieval.types import CorpusManifest, RetrievedEvidence, SourceReference


def source(source_id="source-1"):
    return SourceReference(
        source_id=source_id,
        title="Pedoman contoh",
        publisher="Penerbit resmi",
        url="https://example.org/guideline",
        version="2026-01",
        checksum_sha256="a" * 64,
        license_or_permission="CC BY 4.0",
        review_status="approved",
    )


def test_source_reference_serializes_provenance():
    result = source().to_dict()

    assert result["source_id"] == "source-1"
    assert result["version"] == "2026-01"
    assert result["license_or_permission"] == "CC BY 4.0"
    assert result["review_status"] == "approved"


def test_source_reference_rejects_invalid_url_and_checksum():
    with pytest.raises(ValueError, match="HTTP"):
        SourceReference(
            source_id="source-1",
            title="Judul",
            publisher="Penerbit",
            url="ftp://example.org/source",
            version="v1",
            checksum_sha256="a" * 64,
            license_or_permission="CC BY 4.0",
        )
    with pytest.raises(ValueError, match="checksum_sha256"):
        SourceReference(
            source_id="source-1",
            title="Judul",
            publisher="Penerbit",
            url="https://example.org/source",
            version="v1",
            checksum_sha256="invalid",
            license_or_permission="CC BY 4.0",
        )


def test_corpus_manifest_requires_unique_source_ids():
    with pytest.raises(ValueError, match="unik"):
        CorpusManifest(
            corpus_version="corpus-v1",
            sources=(source("same"), source("same")),
        )


def test_frozen_corpus_must_be_explicitly_frozen():
    with pytest.raises(ValueError, match="frozen_for_evaluation"):
        CorpusManifest(
            corpus_version="corpus-v1",
            sources=(source(),),
            status="frozen",
            frozen_for_evaluation=False,
        )


def test_retrieved_evidence_preserves_source_and_chunk():
    evidence = RetrievedEvidence(
        source=source(),
        chunk_id="chunk-1",
        excerpt="Bagian pedoman yang benar-benar diambil.",
        retrieval_score=0.95,
    )

    result = evidence.to_dict()
    assert result["source"]["source_id"] == "source-1"
    assert result["chunk_id"] == "chunk-1"
    assert result["retrieval_score"] == 0.95


def test_retrieved_evidence_rejects_empty_excerpt_and_invalid_score():
    with pytest.raises(ValueError, match="excerpt"):
        RetrievedEvidence(source=source(), chunk_id="chunk-1", excerpt="", retrieval_score=0.9)
    with pytest.raises(ValueError, match="nonnegatif"):
        RetrievedEvidence(
            source=source(), chunk_id="chunk-1", excerpt="Bagian", retrieval_score=-1.0
        )
