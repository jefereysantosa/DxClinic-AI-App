import math
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse


def _validate_checksum(value: str) -> None:
    if re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("checksum_sha256 harus berisi 64 karakter hex lowercase.")


@dataclass(frozen=True)
class SourceReference:
    source_id: str
    title: str
    publisher: str
    url: str
    version: str
    checksum_sha256: str
    license_or_permission: str
    published_at: str | None = None
    accessed_at: str | None = None
    language: str = "id"
    reviewer: str | None = None
    review_status: str = "pending"

    def __post_init__(self) -> None:
        for name in ("source_id", "title", "publisher", "version", "license_or_permission"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} wajib diisi.")
        parsed = urlparse(self.url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Source URL harus menggunakan HTTP atau HTTPS.")
        _validate_checksum(self.checksum_sha256)
        if self.review_status not in {"pending", "approved", "rejected"}:
            raise ValueError("review_status harus pending, approved, atau rejected.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "title": self.title,
            "publisher": self.publisher,
            "url": self.url,
            "version": self.version,
            "checksum_sha256": self.checksum_sha256,
            "license_or_permission": self.license_or_permission,
            "published_at": self.published_at,
            "accessed_at": self.accessed_at,
            "language": self.language,
            "reviewer": self.reviewer,
            "review_status": self.review_status,
        }


@dataclass(frozen=True)
class CorpusManifest:
    corpus_version: str
    sources: tuple[SourceReference, ...]
    frozen_for_evaluation: bool = False
    status: str = "draft"

    def __post_init__(self) -> None:
        if not self.corpus_version.strip():
            raise ValueError("corpus_version wajib diisi.")
        source_ids = [source.source_id for source in self.sources]
        if len(set(source_ids)) != len(source_ids):
            raise ValueError("source_id pada korpus harus unik.")
        if self.status not in {"template", "draft", "frozen"}:
            raise ValueError("status korpus tidak valid.")
        if not isinstance(self.frozen_for_evaluation, bool):
            raise ValueError("frozen_for_evaluation harus berupa boolean.")
        if self.status == "frozen" and not self.frozen_for_evaluation:
            raise ValueError("Korpus frozen harus menandai frozen_for_evaluation=true.")
        if self.frozen_for_evaluation and self.status != "frozen":
            raise ValueError("frozen_for_evaluation=true memerlukan status korpus frozen.")


@dataclass(frozen=True)
class RetrievedEvidence:
    source: SourceReference
    chunk_id: str
    excerpt: str
    retrieval_score: float

    def __post_init__(self) -> None:
        if not self.chunk_id.strip() or not self.excerpt.strip():
            raise ValueError("chunk_id dan excerpt wajib diisi.")
        if not math.isfinite(self.retrieval_score) or self.retrieval_score < 0:
            raise ValueError("retrieval_score harus finite dan nonnegatif.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source.to_dict(),
            "chunk_id": self.chunk_id,
            "excerpt": self.excerpt,
            "retrieval_score": self.retrieval_score,
        }
