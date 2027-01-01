from collections.abc import Iterable

from app.schemas.report import GroundedSecondOpinionReport
from dxclinic_ai.retrieval.corpus import LoadedCorpus
from dxclinic_ai.retrieval.types import RetrievedEvidence


class GroundingValidationError(ValueError):
    pass


def _reference(source_id: str, chunk_id: str) -> tuple[str, str]:
    return source_id, chunk_id


def validate_report_grounding(
    report: GroundedSecondOpinionReport,
    *,
    corpus: LoadedCorpus,
    retrieved_evidence: Iterable[RetrievedEvidence],
) -> GroundedSecondOpinionReport:
    artifact = corpus.artifact_version
    if report.provenance.corpus_version != artifact.version:
        raise GroundingValidationError("Versi korpus laporan tidak cocok dengan korpus aktif.")
    if report.provenance.corpus_sha256 != artifact.sha256:
        raise GroundingValidationError("Checksum korpus laporan tidak cocok dengan korpus aktif.")

    corpus_chunks = {}
    for chunk in corpus.chunks:
        reference = _reference(chunk.source.source_id, chunk.chunk_id)
        if reference in corpus_chunks:
            raise GroundingValidationError(
                f"Chunk korpus {reference[0]}/{reference[1]} muncul lebih dari sekali."
            )
        corpus_chunks[reference] = chunk

    retrieved = {}
    for evidence in retrieved_evidence:
        reference = _reference(evidence.source.source_id, evidence.chunk_id)
        if reference in retrieved:
            raise GroundingValidationError(
                f"Evidence {reference[0]}/{reference[1]} muncul lebih dari sekali."
            )
        chunk = corpus_chunks.get(reference)
        if chunk is None or chunk.text != evidence.excerpt or chunk.source != evidence.source:
            raise GroundingValidationError(
                f"Evidence {reference[0]}/{reference[1]} tidak cocok dengan korpus aktif."
            )
        retrieved[reference] = evidence

    for section in report.sections:
        for citation in section.citations:
            reference = _reference(citation.source_id, citation.chunk_id)
            evidence = retrieved.get(reference)
            if evidence is None:
                raise GroundingValidationError(
                    f"Sitasi {reference[0]}/{reference[1]} tidak berasal dari retrieval aktual."
                )
            if citation.excerpt != evidence.excerpt:
                raise GroundingValidationError(
                    f"Excerpt sitasi {reference[0]}/{reference[1]} tidak identik dengan retrieval."
                )
    return report
