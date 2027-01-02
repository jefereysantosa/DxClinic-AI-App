import hashlib
import re
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import yaml

from dxclinic_ai.data.config import write_yaml
from dxclinic_ai.retrieval.types import SourceReference


class GuidelinePermissionError(PermissionError):
    pass


class GuidelineFormatError(ValueError):
    pass


def _validate_url(value: str, name: str) -> None:
    if not value.startswith(("https://", "http://")):
        raise ValueError(f"{name} harus memakai HTTP atau HTTPS.")


@dataclass(frozen=True)
class GuidelineCandidate:
    source_id: str
    title: str
    publisher: str
    url: str
    version: str
    permission_url: str
    license_or_permission: str
    download_allowed: bool
    published_at: str | None = None
    accessed_at: str | None = None
    language: str = "en"
    review_status: str = "pending"
    reviewer: str | None = None

    def __post_init__(self) -> None:
        if re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.source_id) is None:
            raise ValueError("source_id harus berupa slug lowercase dengan hyphen.")
        for name in (
            "title",
            "publisher",
            "version",
            "license_or_permission",
            "language",
        ):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} wajib diisi.")
        _validate_url(self.url, "url")
        _validate_url(self.permission_url, "permission_url")
        if not isinstance(self.download_allowed, bool):
            raise ValueError("download_allowed harus berupa boolean.")
        if self.review_status != "pending" or self.reviewer is not None:
            raise ValueError("Kandidat ingestion harus pending dengan reviewer=null.")

    def to_source(self, path: str, checksum_sha256: str) -> dict[str, Any]:
        source = SourceReference(
            source_id=self.source_id,
            title=self.title,
            publisher=self.publisher,
            url=self.url,
            version=self.version,
            checksum_sha256=checksum_sha256,
            license_or_permission=self.license_or_permission,
            published_at=self.published_at,
            accessed_at=self.accessed_at,
            language=self.language,
            reviewer=self.reviewer,
            review_status=self.review_status,
        )
        return {**source.to_dict(), "path": path}


class _VisibleTextParser(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer"}
    _BLOCK = {
        "article",
        "br",
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "li",
        "main",
        "p",
        "section",
        "table",
        "td",
        "th",
        "tr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_stack = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self.skip_stack.append(tag)
        elif not self.skip_stack and tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.skip_stack and tag == self.skip_stack[-1]:
            self.skip_stack.pop()
        elif not self.skip_stack and tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip_stack:
            self.parts.append(data)


def _normalize_text(value: str) -> str:
    lines = []
    for raw_line in value.splitlines():
        line = " ".join(raw_line.split())
        if line:
            lines.append(line)
    return "\n".join(lines).strip()


def extract_html_text(value: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(value)
    parser.close()
    text = _normalize_text("".join(parser.parts))
    if not text:
        raise GuidelineFormatError("Dokumen HTML tidak menghasilkan teks yang dapat digunakan.")
    return text


def fetch_candidate_text(
    candidate: GuidelineCandidate,
    *,
    timeout_seconds: float = 30.0,
    max_bytes: int = 5_000_000,
    opener: Any = None,
) -> str:
    if not candidate.download_allowed:
        raise GuidelinePermissionError(
            f"Pengunduhan {candidate.source_id} belum diizinkan oleh registry."
        )
    if timeout_seconds <= 0 or max_bytes <= 0:
        raise ValueError("timeout_seconds dan max_bytes harus positif.")
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(
        candidate.url,
        headers={
            "User-Agent": "DxClinic/0.1 guideline-ingestion",
            "Accept": "text/html, text/plain, application/xhtml+xml",
        },
    )
    with opener(request, timeout=timeout_seconds) as response:
        status = getattr(response, "status", 200)
        if status >= 400:
            raise GuidelineFormatError(f"Sumber {candidate.source_id} mengembalikan HTTP {status}.")
        raw = response.read(max_bytes + 1)
        content_type = response.headers.get("Content-Type", "")
    if len(raw) > max_bytes:
        raise GuidelineFormatError(f"Dokumen {candidate.source_id} melebihi batas ukuran.")
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
        raise GuidelineFormatError(
            f"Format {media_type or 'unknown'} belum didukung; sediakan HTML atau teks UTF-8."
        )
    charset = "utf-8"
    for part in content_type.split(";")[1:]:
        name, separator, value = part.strip().partition("=")
        if separator and name.lower() == "charset":
            charset = value.strip(" \"'")
    try:
        decoded = raw.decode(charset)
    except (LookupError, UnicodeDecodeError) as error:
        raise GuidelineFormatError(
            f"Dokumen {candidate.source_id} bukan teks UTF-8 yang valid."
        ) from error
    if media_type == "text/plain":
        text = _normalize_text(decoded)
        if not text:
            raise GuidelineFormatError("Dokumen teks kosong.")
        return text
    return extract_html_text(decoded)


def _document_text(candidate: GuidelineCandidate, content: str) -> str:
    return (
        f"Source: {candidate.publisher}\n"
        f"Original material: {candidate.url}\n"
        f"Source version: {candidate.version}\n"
        "Material is available from the source website at no charge.\n"
        "Local text extraction does not imply endorsement by the source publisher.\n\n"
        f"{content}\n"
    )


def load_candidate_registry(path: Path) -> tuple[str, tuple[GuidelineCandidate, ...]]:
    with path.open(encoding="utf-8") as handle:
        document = yaml.safe_load(handle)
    if not isinstance(document, dict) or not isinstance(document.get("candidates"), list):
        raise ValueError("Registry harus memuat corpus_version dan daftar candidates.")
    corpus_version = document.get("corpus_version")
    if not isinstance(corpus_version, str) or not corpus_version.strip():
        raise ValueError("corpus_version registry wajib diisi.")
    candidates = tuple(GuidelineCandidate(**item) for item in document["candidates"])
    if not candidates:
        raise ValueError("Registry kandidat tidak boleh kosong.")
    if len({item.source_id for item in candidates}) != len(candidates):
        raise ValueError("source_id kandidat harus unik.")
    return corpus_version, candidates


def ingest_guidelines(
    *,
    registry_path: Path,
    corpus_dir: Path,
    output_path: Path,
    timeout_seconds: float = 30.0,
    opener: Any = None,
) -> dict[str, Any]:
    corpus_version, candidates = load_candidate_registry(registry_path)
    denied = [item.source_id for item in candidates if not item.download_allowed]
    if denied:
        raise GuidelinePermissionError(f"Pengunduhan belum diizinkan untuk: {', '.join(denied)}")
    corpus_dir.mkdir(parents=True, exist_ok=True)
    sources = []
    documents = []
    for candidate in candidates:
        content = fetch_candidate_text(
            candidate,
            timeout_seconds=timeout_seconds,
            opener=opener,
        )
        document_text = _document_text(candidate, content)
        raw = document_text.encode("utf-8")
        checksum = hashlib.sha256(raw).hexdigest()
        filename = f"{candidate.source_id}.txt"
        destination = corpus_dir / filename
        temporary = destination.with_suffix(".txt.tmp")
        temporary.write_bytes(raw)
        temporary.replace(destination)
        sources.append(candidate.to_source(filename, checksum))
        documents.append(
            {
                "source_id": candidate.source_id,
                "path": str(destination),
                "size_bytes": len(raw),
                "checksum_sha256": checksum,
            }
        )
    manifest = {
        "corpus_version": corpus_version,
        "status": "draft",
        "frozen_for_evaluation": False,
        "chunking": {"max_characters": 1200, "overlap_characters": 150},
        "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
        "sources": sources,
    }
    write_yaml(output_path, manifest)
    return {
        "corpus_version": corpus_version,
        "review_status": "pending",
        "documents": documents,
        "manifest_path": str(output_path),
    }
