import hashlib

import pytest
import yaml

from dxclinic_ai.data.guidelines import (
    GuidelineCandidate,
    GuidelineFormatError,
    GuidelinePermissionError,
    extract_html_text,
    fetch_candidate_text,
    ingest_guidelines,
)
from dxclinic_ai.retrieval.corpus import load_corpus


class FakeResponse:
    def __init__(self, body, content_type="text/html; charset=utf-8", status=200):
        self.body = body
        self.headers = {"Content-Type": content_type}
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit=-1):
        return self.body if limit < 0 else self.body[:limit]


class FakeOpener:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append((request, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def candidate(**overrides):
    values = {
        "source_id": "cdc-test",
        "title": "Panduan sintetis",
        "publisher": "Centers for Disease Control and Prevention (CDC)",
        "url": "https://www.cdc.gov/example",
        "version": "v1",
        "permission_url": "https://www.cdc.gov/other/agencymaterials.html",
        "license_or_permission": "CDC public domain; attribution required",
        "download_allowed": True,
        "accessed_at": "2027-01-02",
    }
    values.update(overrides)
    return GuidelineCandidate(**values)


def write_registry(path, candidates):
    path.write_text(
        yaml.safe_dump(
            {
                "corpus_version": "candidate-v1",
                "candidates": [
                    {
                        key: value
                        for key, value in {
                            **item.__dict__,
                        }.items()
                    }
                    for item in candidates
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_html_extraction_removes_navigation_scripts_and_preserves_visible_text():
    result = extract_html_text(
        """
        <html><header>Site navigation</header><script>alert('bad')</script>
        <main><h1>Guideline title</h1><p>First &amp; second paragraph.</p>
        <ul><li>One item</li><li>Two items</li></ul></main>
        <footer>Footer links</footer></html>
        """
    )

    assert "Guideline title" in result
    assert "First & second paragraph." in result
    assert "One item" in result
    assert "Two items" in result
    assert "Site navigation" not in result
    assert "alert" not in result
    assert "Footer links" not in result


def test_download_permission_is_enforced_before_network_call():
    opener = FakeOpener([])

    with pytest.raises(GuidelinePermissionError, match="belum diizinkan"):
        fetch_candidate_text(candidate(download_allowed=False), opener=opener)

    assert opener.calls == []


def test_unsupported_pdf_content_type_is_rejected_explicitly():
    opener = FakeOpener([FakeResponse(b"%PDF-test", content_type="application/pdf")])

    with pytest.raises(GuidelineFormatError, match="Format application/pdf"):
        fetch_candidate_text(candidate(), opener=opener)


def test_ingestion_writes_attributed_text_checksum_and_pending_manifest(tmp_path):
    registry = tmp_path / "candidates.yaml"
    write_registry(registry, [candidate()])
    opener = FakeOpener([FakeResponse(b"<main><h1>Title</h1><p>Visible guidance text.</p></main>")])
    corpus_dir = tmp_path / "knowledge_base" / "corpus"
    output = tmp_path / "artifacts" / "draft.yaml"

    result = ingest_guidelines(
        registry_path=registry,
        corpus_dir=corpus_dir,
        output_path=output,
        opener=opener,
    )

    document = corpus_dir / "cdc-test.txt"
    raw = document.read_bytes()
    text = raw.decode("utf-8")
    checksum = hashlib.sha256(raw).hexdigest()
    assert result["review_status"] == "pending"
    assert result["documents"][0]["checksum_sha256"] == checksum
    assert "Source: Centers for Disease Control and Prevention (CDC)" in text
    assert "available from the source website at no charge" in text
    assert "does not imply endorsement" in text
    assert "Visible guidance text." in text
    manifest = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert manifest["status"] == "draft"
    assert manifest["frozen_for_evaluation"] is False
    assert manifest["sources"][0]["checksum_sha256"] == checksum
    assert manifest["sources"][0]["review_status"] == "pending"
    assert manifest["sources"][0]["reviewer"] is None
    with pytest.raises(ValueError, match="belum disetujui"):
        load_corpus(output)


def test_ingestion_denies_entire_batch_before_writing_when_one_candidate_is_not_allowed(tmp_path):
    registry = tmp_path / "candidates.yaml"
    write_registry(
        registry,
        [candidate(), candidate(source_id="denied-source", download_allowed=False)],
    )
    opener = FakeOpener([FakeResponse(b"<main><p>Allowed source text.</p></main>")])
    corpus_dir = tmp_path / "corpus"

    with pytest.raises(GuidelinePermissionError, match="denied-source"):
        ingest_guidelines(
            registry_path=registry,
            corpus_dir=corpus_dir,
            output_path=tmp_path / "draft.yaml",
            opener=opener,
        )

    assert opener.calls == []
    assert not corpus_dir.exists()


def test_candidate_rejects_approved_status_or_unsafe_source_id():
    with pytest.raises(ValueError, match="harus pending"):
        candidate(review_status="approved", reviewer="Reviewer")
    with pytest.raises(ValueError, match="source_id"):
        candidate(source_id="../escape")
