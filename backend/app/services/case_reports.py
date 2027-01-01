from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.llm_config import LLMProviderConfig
from app.schemas.report import GroundedReportContext, GroundedSecondOpinionReport
from app.services.deidentification import deidentify_intake
from app.services.llm_gateway import (
    LLMError,
    LLMResponseError,
    LLMStructuredOutputError,
    OpenAICompatibleQwenProvider,
    QwenGateway,
)
from app.services.report_generator import GroundedReportGenerator
from app.services.report_grounding import GroundingValidationError
from dxclinic_ai.retrieval.corpus import LoadedCorpus, load_corpus
from dxclinic_ai.retrieval.retriever import TfidfCorpusRetriever


class CaseReportService:
    def __init__(self, settings: Settings, generator: GroundedReportGenerator) -> None:
        self.settings = settings
        self.generator = generator
        self._corpus: LoadedCorpus | None = None
        self._retriever: TfidfCorpusRetriever | None = None

    def _manifest_path(self) -> Path | None:
        value = self.settings.corpus_manifest_path
        if value is None or not value.strip():
            return None
        path = Path(value)
        if path.is_absolute():
            return path
        return Path(__file__).resolve().parents[3] / path

    def _get_corpus(self, manifest_path: Path) -> LoadedCorpus:
        if self._corpus is None:
            self._corpus = load_corpus(manifest_path)
            self._retriever = TfidfCorpusRetriever(self._corpus)
        return self._corpus

    @staticmethod
    def _query(context: GroundedReportContext) -> str:
        intake = context.intake
        parts = [
            intake.story,
            intake.medical_history,
            intake.medications,
            intake.exam_results,
            intake.initial_diagnosis,
            *(item.label for item in context.findings),
            *(item.text for item in context.answers),
        ]
        return " ".join(part for part in parts if part)

    def generate(
        self,
        context: GroundedReportContext,
    ) -> GroundedSecondOpinionReport | None:
        manifest_path = self._manifest_path()
        if manifest_path is None:
            return None
        safe_context = context.model_copy(update={"intake": deidentify_intake(context.intake)})
        try:
            corpus = self._get_corpus(manifest_path)
            if self._retriever is None:
                raise ValueError("Retriever korpus belum tersedia.")
            evidence = self._retriever.retrieve(self._query(safe_context), top_k=5)
        except (OSError, ValueError) as error:
            raise ApiError(
                503,
                "CORPUS_UNAVAILABLE",
                "Korpus grounded report belum tersedia atau tidak valid.",
            ) from error
        try:
            return self.generator.generate(
                safe_context,
                corpus=corpus,
                retrieved_evidence=evidence,
            )
        except GroundingValidationError as error:
            raise ApiError(
                502,
                "GROUNDING_VALIDATION_FAILED",
                "Sitasi report tidak cocok dengan evidence yang diambil.",
            ) from error
        except (LLMStructuredOutputError, LLMResponseError, ValidationError) as error:
            raise ApiError(
                502,
                "LLM_INVALID_OUTPUT",
                "Grounded report tidak valid. Periksa konfigurasi model.",
            ) from error
        except LLMError as error:
            raise ApiError(
                503,
                "LLM_UNAVAILABLE",
                "Grounded report belum tersedia. Coba lagi setelah layanan tersedia.",
            ) from error


@lru_cache
def get_case_report_service() -> CaseReportService:
    settings = get_settings()
    config = LLMProviderConfig.from_settings(settings)
    generator = GroundedReportGenerator(
        QwenGateway(OpenAICompatibleQwenProvider(config)),
        model=config.model,
    )
    return CaseReportService(settings, generator)
