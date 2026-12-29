import hashlib

import pytest
import yaml

from dxclinic_ai.retrieval.corpus import chunk_document, load_corpus
from dxclinic_ai.retrieval.types import CorpusManifest, SourceReference


def approved_source(**overrides):
    values = {
        "source_id": "source-1",
        "title": "Panduan perangkat",
        "publisher": "Penerbit resmi",
        "url": "https://example.org/manual",
        "version": "2026-01",
        "path": "manual.txt",
        "published_at": "2026-01-15",
        "accessed_at": "2026-12-30",
        "language": "id",
        "license_or_permission": "CC BY 4.0",
        "checksum_sha256": "a" * 64,
        "reviewer": "Reviewer Tim",
        "review_status": "approved",
    }
    values.update(overrides)
    return values


def write_corpus(
    tmp_path,
    documents=(("source-1", "manual.txt", "Panduan kalibrasi sensor perangkat."),),
    source_overrides=None,
    status="draft",
    frozen=False,
    chunk_size=80,
    chunk_overlap=10,
):
    root = tmp_path / "knowledge_base"
    corpus_dir = root / "corpus"
    corpus_dir.mkdir(parents=True)
    sources = []
    for index, (source_id, filename, text) in enumerate(documents):
        raw = text.encode("utf-8")
        (corpus_dir / filename).write_bytes(raw)
        overrides = {}
        if source_overrides and index in source_overrides:
            overrides = source_overrides[index]
        source_values = {
            "source_id": source_id,
            "path": filename,
            "checksum_sha256": hashlib.sha256(raw).hexdigest(),
        }
        source_values.update(overrides)
        source = approved_source(**source_values)
        sources.append(source)
    manifest = root / "manifests" / "corpus.yaml"
    manifest.parent.mkdir()
    manifest.write_text(
        yaml.safe_dump(
            {
                "corpus_version": "corpus-test-v1",
                "status": status,
                "frozen_for_evaluation": frozen,
                "chunking": {
                    "max_characters": chunk_size,
                    "overlap_characters": chunk_overlap,
                },
                "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
                "sources": sources,
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return manifest


def reference_source():
    values = approved_source()
    values.pop("path")
    return SourceReference(**values)


def test_load_corpus_verifies_sources_and_binds_manifest_provenance(tmp_path):
    manifest_path = write_corpus(
        tmp_path,
        documents=(
            ("alpha", "alpha.txt", "Kalibrasi sensor menggunakan alat ukur standar."),
            ("beta", "beta.md", "Simpan perangkat pada ruangan kering dan berventilasi."),
        ),
        chunk_size=35,
        chunk_overlap=5,
    )

    corpus = load_corpus(manifest_path)

    assert corpus.manifest.corpus_version == "corpus-test-v1"
    assert len(corpus.manifest.sources) == 2
    assert len(corpus.chunks) > 2
    assert len({chunk.chunk_id for chunk in corpus.chunks}) == len(corpus.chunks)
    assert corpus.artifact_version.kind == "corpus"
    assert corpus.artifact_version.name == "corpus"
    assert corpus.artifact_version.sha256 == hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    public = corpus.to_public_dict()
    assert public["chunking"] == {"max_characters": 35, "overlap_characters": 5}
    assert public["retrieval"]["ngram_range"] == [1, 2]


def test_load_corpus_rejects_checksum_mismatch(tmp_path):
    manifest_path = write_corpus(
        tmp_path,
        source_overrides={0: {"checksum_sha256": "0" * 64}},
    )

    with pytest.raises(ValueError, match="Checksum"):
        load_corpus(manifest_path)


def test_load_corpus_rejects_unreviewed_source(tmp_path):
    manifest_path = write_corpus(
        tmp_path,
        source_overrides={0: {"review_status": "pending", "reviewer": None}},
    )

    with pytest.raises(ValueError, match="belum disetujui"):
        load_corpus(manifest_path)


def test_load_corpus_requires_reviewer_for_approved_source(tmp_path):
    manifest_path = write_corpus(tmp_path, source_overrides={0: {"reviewer": " "}})

    with pytest.raises(ValueError, match="reviewer"):
        load_corpus(manifest_path)


def test_load_corpus_rejects_path_escape_and_duplicate_paths(tmp_path):
    escape_manifest = write_corpus(
        tmp_path / "escape",
        source_overrides={0: {"path": "../outside.txt"}},
    )
    with pytest.raises(ValueError, match="keluar dari direktori korpus"):
        load_corpus(escape_manifest)

    duplicate_manifest = write_corpus(
        tmp_path / "duplicate",
        documents=(
            ("alpha", "same.txt", "Isi perangkat pertama."),
            ("beta", "same.txt", "Isi perangkat kedua."),
        ),
    )
    with pytest.raises(ValueError, match="Path dokumen yang sama"):
        load_corpus(duplicate_manifest)


def test_load_corpus_enforces_frozen_evaluation_mode(tmp_path):
    draft_path = write_corpus(tmp_path / "draft")
    with pytest.raises(ValueError, match="memerlukan manifest frozen"):
        load_corpus(draft_path, require_frozen=True)

    frozen_path = write_corpus(tmp_path / "frozen", status="frozen", frozen=True)
    corpus = load_corpus(frozen_path, require_frozen=True)
    assert corpus.manifest.status == "frozen"
    assert corpus.manifest.frozen_for_evaluation is True


def test_frozen_flag_requires_frozen_status():
    with pytest.raises(ValueError, match="memerlukan status korpus frozen"):
        CorpusManifest(
            corpus_version="corpus-v1",
            sources=(),
            status="draft",
            frozen_for_evaluation=True,
        )


def test_chunking_is_deterministic_and_preserves_offsets():
    source = reference_source()
    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa"

    first = chunk_document(source, text, chunk_size=24, chunk_overlap=5)
    second = chunk_document(source, text, chunk_size=24, chunk_overlap=5)

    assert first == second
    assert len(first) > 1
    assert len({chunk.chunk_id for chunk in first}) == len(first)
    for chunk in first:
        assert text[chunk.start_char : chunk.end_char] == chunk.text


def test_chunking_preserves_long_tokens_and_rejects_invalid_overlap():
    source = reference_source()
    chunks = chunk_document(
        source,
        "tokenyangpanjang alpha beta",
        chunk_size=8,
        chunk_overlap=4,
    )

    assert [chunk.text for chunk in chunks] == ["tokenyangpanjang", "alpha", "beta"]
    with pytest.raises(ValueError, match="overlap_characters"):
        chunk_document(source, "alpha beta", chunk_size=8, chunk_overlap=8)
