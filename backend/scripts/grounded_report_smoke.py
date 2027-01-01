import hashlib
import json
import tempfile
from pathlib import Path

import yaml

from app.core.config import get_settings
from app.core.llm_config import LLMProviderConfig
from app.schemas.case import AnalysisResult, CaseIntake, Finding, Provenance, UncertaintyResult
from app.schemas.report import GroundedReportContext
from app.services.llm_gateway import LLMError, OpenAICompatibleQwenProvider, QwenGateway
from app.services.report_generator import GroundedReportGenerator
from dxclinic_ai.retrieval.corpus import load_corpus
from dxclinic_ai.retrieval.retriever import TfidfCorpusRetriever


def build_synthetic_corpus(root: Path):
    corpus_dir = root / "knowledge_base" / "corpus"
    corpus_dir.mkdir(parents=True)
    text = (
        "Untuk laporan sintetis, catat keluhan, durasi, dan diagnosis awal hanya jika "
        "diberikan. Jangan menyimpulkan diagnosis baru."
    )
    raw = text.encode("utf-8")
    (corpus_dir / "documentation.txt").write_bytes(raw)
    manifest_path = root / "knowledge_base" / "manifests" / "corpus.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        yaml.safe_dump(
            {
                "corpus_version": "synthetic-report-corpus-v1",
                "status": "frozen",
                "frozen_for_evaluation": True,
                "chunking": {"max_characters": 240, "overlap_characters": 20},
                "retrieval": {"algorithm": "tfidf_cosine", "ngram_range": [1, 2]},
                "sources": [
                    {
                        "source_id": "synthetic-documentation",
                        "title": "Panduan dokumentasi sintetis",
                        "publisher": "DxClinic synthetic fixture",
                        "url": "https://example.org/dxclinic-synthetic-documentation",
                        "version": "synthetic-v1",
                        "path": "documentation.txt",
                        "published_at": None,
                        "accessed_at": None,
                        "language": "id",
                        "license_or_permission": "Synthetic local smoke fixture",
                        "checksum_sha256": hashlib.sha256(raw).hexdigest(),
                        "reviewer": "Automated nonclinical fixture",
                        "review_status": "approved",
                    }
                ],
            },
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return load_corpus(manifest_path, require_frozen=True)


def build_synthetic_context() -> GroundedReportContext:
    return GroundedReportContext(
        intake=CaseIntake(
            age=45,
            sex="male",
            story="Kasus sintetis: batuk selama dua hari. Bukan data pasien nyata.",
            red_flags=[],
        ),
        findings=[
            Finding(
                feature_code="E_201",
                label="Batuk",
                value="yes",
                duration="2 hari",
            )
        ],
        answers=[],
        analysis=AnalysisResult(
            differentials=[],
            reflection=None,
            uncertainty=UncertaintyResult(
                prediction_set=None,
                ood=None,
                abstained=True,
                reason="empty_prediction_set",
                model_version="synthetic-analysis-v1",
                calibration_version="synthetic-calibration-v1",
            ),
            provenance=Provenance(model_version="synthetic-analysis-v1"),
        ),
    )


def main() -> int:
    try:
        config = LLMProviderConfig.from_settings(get_settings())
        with tempfile.TemporaryDirectory(prefix=".dxclinic-report-smoke-", dir=Path.cwd()) as tmp:
            corpus = build_synthetic_corpus(Path(tmp))
            evidence = TfidfCorpusRetriever(corpus).retrieve("keluhan durasi diagnosis awal")
            if not evidence:
                raise ValueError("Retrieval sintetis tidak menghasilkan evidence.")
            provider = OpenAICompatibleQwenProvider(config)
            generator = GroundedReportGenerator(QwenGateway(provider), model=config.model)
            report = generator.generate(
                build_synthetic_context(),
                corpus=corpus,
                retrieved_evidence=evidence,
            )
        citations = [citation for section in report.sections for citation in section.citations]
        if not citations:
            raise ValueError("Live report tidak menghasilkan sitasi untuk diverifikasi.")
        if not report.provenance.provider_request_id:
            raise ValueError("Provider request ID tidak tersedia pada provenance.")
    except (LLMError, OSError, ValueError) as error:
        print(f"Grounded report smoke test failed: {error}")
        return 1

    print("Grounded report smoke test passed")
    print(json.dumps(report.model_dump(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
