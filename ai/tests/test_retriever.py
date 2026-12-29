import hashlib
import json

import pytest
import yaml

from dxclinic_ai.retrieval.cli import main
from dxclinic_ai.retrieval.corpus import load_corpus
from dxclinic_ai.retrieval.retriever import TfidfCorpusRetriever


def build_retriever(tmp_path, documents=None):
    documents = documents or (
        (
            "alpha",
            "alpha.txt",
            "Panduan kalibrasi sensor perangkat. Kalibrasi dilakukan setiap enam bulan. "
            "Gunakan alat ukur standar.",
        ),
        (
            "beta",
            "beta.txt",
            "Panduan keselamatan laboratorium. Simpan bahan pada lemari berventilasi. "
            "Gunakan pelindung mata.",
        ),
    )
    root = tmp_path / "knowledge_base"
    corpus_dir = root / "corpus"
    corpus_dir.mkdir(parents=True)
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
                "accessed_at": "2026-12-30",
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
                "corpus_version": "retrieval-test-v1",
                "status": "draft",
                "frozen_for_evaluation": False,
                "chunking": {"max_characters": 240, "overlap_characters": 20},
                "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
                "sources": sources,
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return manifest_path, TfidfCorpusRetriever(load_corpus(manifest_path))


def test_retrieval_returns_relevant_source_with_exact_excerpt(tmp_path):
    _, retriever = build_retriever(tmp_path)

    evidence = retriever.retrieve("kalibrasi sensor")

    assert evidence
    assert evidence[0].source.source_id == "alpha"
    assert evidence[0].retrieval_score > 0
    assert "kalibrasi sensor" in evidence[0].excerpt.lower()
    assert evidence[0].chunk_id.startswith("alpha:chunk-")


def test_retrieval_ranks_scores_and_honors_top_k(tmp_path):
    _, retriever = build_retriever(tmp_path)

    evidence = retriever.retrieve("panduan", top_k=1)

    assert len(evidence) == 1
    all_evidence = retriever.retrieve("panduan", top_k=5)
    assert list(all_evidence) == sorted(
        all_evidence,
        key=lambda item: (-item.retrieval_score, item.chunk_id),
    )


def test_retrieval_returns_empty_for_unmatched_query(tmp_path):
    _, retriever = build_retriever(tmp_path)

    assert retriever.retrieve("ekonomi pasar") == ()
    assert retriever.retrieve("???") == ()


def test_retrieval_applies_minimum_score(tmp_path):
    _, retriever = build_retriever(tmp_path)
    initial = retriever.retrieve("kalibrasi sensor")[0]

    assert retriever.retrieve("kalibrasi sensor", min_score=initial.retrieval_score)
    assert retriever.retrieve("kalibrasi sensor", min_score=1.0) == ()


def test_retrieval_breaks_equal_score_ties_by_chunk_id(tmp_path):
    text = "Kalibrasi sensor memakai prosedur yang sama."
    _, retriever = build_retriever(
        tmp_path,
        documents=(("beta", "beta.txt", text), ("alpha", "alpha.txt", text)),
    )

    evidence = retriever.retrieve("kalibrasi sensor")

    assert len(evidence) == 2
    assert evidence[0].retrieval_score == evidence[1].retrieval_score
    assert [item.source.source_id for item in evidence] == ["alpha", "beta"]


@pytest.mark.parametrize(
    ("query", "options"),
    [
        ("", {}),
        (" ", {}),
        ("kalibrasi", {"top_k": 0}),
        ("kalibrasi", {"top_k": True}),
        ("kalibrasi", {"min_score": -0.1}),
        ("kalibrasi", {"min_score": 1.1}),
        ("kalibrasi", {"min_score": float("nan")}),
    ],
)
def test_retrieval_rejects_invalid_query_parameters(tmp_path, query, options):
    _, retriever = build_retriever(tmp_path)

    with pytest.raises(ValueError):
        retriever.retrieve(query, **options)


def test_retrieval_public_provenance_contains_versions_and_parameters(tmp_path):
    _, retriever = build_retriever(tmp_path)

    result = retriever.to_public_dict()

    assert result["corpus"]["kind"] == "corpus"
    assert result["corpus"]["version"] == "retrieval-test-v1"
    assert len(result["corpus"]["sha256"]) == 64
    assert result["retrieval"]["algorithm"] == "tfidf_cosine"
    assert result["retrieval"]["similarity"] == "cosine"


def test_cli_validates_and_queries_real_local_corpus(tmp_path, capsys):
    manifest_path, _ = build_retriever(tmp_path)

    assert main(["--manifest", str(manifest_path), "validate"]) == 0
    validation = json.loads(capsys.readouterr().out)
    assert validation["source_count"] == 2
    assert validation["chunk_count"] == 2

    assert (
        main(
            [
                "--manifest",
                str(manifest_path),
                "query",
                "--query",
                "pelindung mata",
                "--top-k",
                "1",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert len(result["evidence"]) == 1
    assert result["evidence"][0]["source"]["source_id"] == "beta"
    assert result["evidence"][0]["source"]["version"] == "2026-01"
