import hashlib
import re
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from dxclinic_ai.evaluation.provenance import ArtifactVersion
from dxclinic_ai.retrieval.types import CorpusManifest, SourceReference

_SOURCE_FIELDS = {
    "source_id",
    "title",
    "publisher",
    "url",
    "version",
    "checksum_sha256",
    "license_or_permission",
    "published_at",
    "accessed_at",
    "language",
    "reviewer",
    "review_status",
}
_REQUIRED_SOURCE_FIELDS = (
    "source_id",
    "title",
    "publisher",
    "url",
    "version",
    "license_or_permission",
    "checksum_sha256",
    "language",
    "review_status",
)
_MANIFEST_FIELDS = {
    "corpus_version",
    "status",
    "frozen_for_evaluation",
    "sources",
    "chunking",
    "retrieval",
}


@dataclass(frozen=True)
class CorpusChunk:
    source: SourceReference
    chunk_id: str
    text: str
    start_char: int
    end_char: int

    def __post_init__(self) -> None:
        if not self.chunk_id.strip() or not self.text.strip():
            raise ValueError("chunk_id dan text chunk wajib diisi.")
        if self.start_char < 0 or self.end_char <= self.start_char:
            raise ValueError("Offset chunk tidak valid.")


@dataclass(frozen=True)
class LoadedCorpus:
    manifest: CorpusManifest
    chunks: tuple[CorpusChunk, ...]
    manifest_name: str
    manifest_sha256: str
    chunk_size: int
    chunk_overlap: int
    retrieval_algorithm: str
    ngram_range: tuple[int, int]

    @property
    def artifact_version(self) -> ArtifactVersion:
        return ArtifactVersion(
            kind="corpus",
            name=self.manifest_name,
            version=self.manifest.corpus_version,
            sha256=self.manifest_sha256,
        )

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "corpus": self.artifact_version.to_dict(),
            "status": self.manifest.status,
            "frozen_for_evaluation": self.manifest.frozen_for_evaluation,
            "source_count": len(self.manifest.sources),
            "chunk_count": len(self.chunks),
            "chunking": {
                "max_characters": self.chunk_size,
                "overlap_characters": self.chunk_overlap,
            },
            "retrieval": {
                "algorithm": self.retrieval_algorithm,
                "ngram_range": list(self.ngram_range),
            },
        }


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} harus berupa objek YAML.")
    return value


def _validate_chunking(chunk_size: int, chunk_overlap: int) -> None:
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunking.max_characters harus berupa integer positif.")
    if (
        isinstance(chunk_overlap, bool)
        or not isinstance(chunk_overlap, int)
        or chunk_overlap < 0
        or chunk_overlap >= chunk_size
    ):
        raise ValueError(
            "chunking.overlap_characters harus nonnegatif dan lebih kecil dari max_characters."
        )


def _parse_retrieval_settings(data: dict[str, Any]) -> tuple[str, tuple[int, int]]:
    retrieval = _mapping(data.get("retrieval"), "retrieval")
    if set(retrieval) != {"algorithm", "ngram_range"}:
        raise ValueError("retrieval hanya boleh memuat algorithm dan ngram_range.")
    algorithm = retrieval["algorithm"]
    if algorithm != "tfidf_cosine":
        raise ValueError("Algoritma retrieval yang didukung hanya tfidf_cosine.")
    ngram_range = retrieval["ngram_range"]
    if not isinstance(ngram_range, list | tuple) or len(ngram_range) != 2:
        raise ValueError("retrieval.ngram_range harus berisi dua integer.")
    minimum, maximum = ngram_range
    if any(isinstance(value, bool) or not isinstance(value, int) for value in ngram_range):
        raise ValueError("retrieval.ngram_range harus berisi dua integer.")
    if minimum < 1 or maximum < minimum:
        raise ValueError("retrieval.ngram_range tidak valid.")
    return algorithm, (minimum, maximum)


def _source_from_dict(item: Any, index: int) -> tuple[SourceReference, str]:
    source_data = _mapping(item, f"sources[{index}]")
    unknown = set(source_data) - (_SOURCE_FIELDS | {"path"})
    if unknown:
        raise ValueError(f"Field sumber tidak dikenal: {', '.join(sorted(unknown))}.")
    for name in (*_REQUIRED_SOURCE_FIELDS, "path"):
        value = source_data.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"sources[{index}].{name} wajib berupa string yang terisi.")
    for name in ("published_at", "accessed_at", "reviewer"):
        if name in source_data and source_data[name] is not None:
            if not isinstance(source_data[name], str):
                raise ValueError(f"sources[{index}].{name} harus berupa string atau null.")
    metadata = {name: source_data.get(name) for name in _SOURCE_FIELDS if name in source_data}
    try:
        source = SourceReference(**metadata)
    except (TypeError, ValueError) as error:
        raise ValueError(f"sources[{index}] tidak valid: {error}") from error
    if source.review_status != "approved":
        raise ValueError(f"Sumber {source.source_id} belum disetujui untuk retrieval.")
    if source.reviewer is None or not source.reviewer.strip():
        raise ValueError(f"Sumber {source.source_id} wajib mencantumkan reviewer.")
    return source, source_data["path"]


def _load_manifest(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    manifest_sha256 = hashlib.sha256(raw).hexdigest()
    try:
        data = yaml.safe_load(raw.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise ValueError("Manifest korpus harus menggunakan UTF-8.") from error
    except yaml.YAMLError as error:
        raise ValueError(f"Manifest korpus bukan YAML valid: {error}") from error
    data = _mapping(data, "Manifest korpus")
    missing = _MANIFEST_FIELDS - set(data)
    unknown = set(data) - _MANIFEST_FIELDS
    if missing:
        raise ValueError(f"Field manifest belum diisi: {', '.join(sorted(missing))}.")
    if unknown:
        raise ValueError(f"Field manifest tidak dikenal: {', '.join(sorted(unknown))}.")
    if not isinstance(data["corpus_version"], str) or not data["corpus_version"].strip():
        raise ValueError("corpus_version wajib berupa string yang terisi.")
    if not isinstance(data["frozen_for_evaluation"], bool):
        raise ValueError("frozen_for_evaluation harus berupa boolean.")
    if data["status"] == "template":
        raise ValueError("Manifest template harus dilengkapi sebelum digunakan.")
    return data, manifest_sha256


def chunk_document(
    source: SourceReference,
    text: str,
    chunk_size: int,
    chunk_overlap: int,
) -> tuple[CorpusChunk, ...]:
    _validate_chunking(chunk_size, chunk_overlap)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    words = tuple(re.finditer(r"\S+", normalized))
    if not words:
        raise ValueError(f"Dokumen {source.source_id} tidak memiliki isi teks.")
    word_ends = [word.end() for word in words]
    chunks = []
    start_word = 0
    while start_word < len(words):
        start_char = words[start_word].start()
        end_word = start_word
        while end_word < len(words) and words[end_word].end() - start_char <= chunk_size:
            end_word += 1
        if end_word == start_word:
            end_word += 1
        end_char = words[end_word - 1].end()
        chunks.append(
            CorpusChunk(
                source=source,
                chunk_id=f"{source.source_id}:chunk-{len(chunks) + 1:04d}",
                text=normalized[start_char:end_char],
                start_char=start_char,
                end_char=end_char,
            )
        )
        if end_word == len(words):
            break
        if chunk_overlap == 0:
            start_word = end_word
            continue
        next_start = bisect_right(
            word_ends,
            end_char - chunk_overlap,
            start_word + 1,
            end_word,
        )
        start_word = min(max(next_start, start_word + 1), end_word)
    return tuple(chunks)


def load_corpus(manifest_path: Path, require_frozen: bool = False) -> LoadedCorpus:
    manifest_path = manifest_path.resolve()
    data, manifest_sha256 = _load_manifest(manifest_path)
    raw_sources = data["sources"]
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ValueError("Manifest korpus harus memiliki minimal satu sumber.")

    sources = []
    document_paths = []
    seen_paths = set()
    documents_root = manifest_path.parent.parent / "corpus"
    for index, item in enumerate(raw_sources):
        source, relative_path = _source_from_dict(item, index)
        path = Path(relative_path)
        if path.is_absolute():
            raise ValueError(f"Path dokumen {source.source_id} harus relatif.")
        document_path = (documents_root / path).resolve()
        if not document_path.is_relative_to(documents_root.resolve()):
            raise ValueError(f"Path dokumen {source.source_id} keluar dari direktori korpus.")
        if document_path.suffix.lower() not in {".txt", ".md"}:
            raise ValueError(f"Dokumen {source.source_id} harus berupa UTF-8 .txt atau .md.")
        if document_path in seen_paths:
            raise ValueError("Path dokumen yang sama tidak boleh dipakai oleh dua sumber.")
        seen_paths.add(document_path)
        sources.append(source)
        document_paths.append(document_path)

    manifest = CorpusManifest(
        corpus_version=data["corpus_version"],
        sources=tuple(sources),
        frozen_for_evaluation=data["frozen_for_evaluation"],
        status=data["status"],
    )
    if require_frozen and (manifest.status != "frozen" or not manifest.frozen_for_evaluation):
        raise ValueError("Evaluasi memerlukan manifest frozen dengan frozen_for_evaluation=true.")

    chunking = _mapping(data["chunking"], "chunking")
    if set(chunking) != {"max_characters", "overlap_characters"}:
        raise ValueError("chunking hanya boleh memuat max_characters dan overlap_characters.")
    chunk_size = chunking["max_characters"]
    chunk_overlap = chunking["overlap_characters"]
    _validate_chunking(chunk_size, chunk_overlap)
    algorithm, ngram_range = _parse_retrieval_settings(data)

    chunks = []
    for source, document_path in zip(sources, document_paths, strict=True):
        raw = document_path.read_bytes()
        actual_checksum = hashlib.sha256(raw).hexdigest()
        if actual_checksum != source.checksum_sha256:
            raise ValueError(f"Checksum dokumen {source.source_id} tidak cocok.")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"Dokumen {source.source_id} harus menggunakan UTF-8.") from error
        chunks.extend(chunk_document(source, text, chunk_size, chunk_overlap))

    return LoadedCorpus(
        manifest=manifest,
        chunks=tuple(chunks),
        manifest_name=manifest_path.stem,
        manifest_sha256=manifest_sha256,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        retrieval_algorithm=algorithm,
        ngram_range=ngram_range,
    )
