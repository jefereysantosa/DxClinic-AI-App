import json
import re
from collections.abc import Callable, Mapping
from functools import lru_cache
from typing import Protocol

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.llm_config import LLMProviderConfig
from app.schemas.case import CaseIntake, Finding
from app.schemas.llm import CaseExtraction, LLMRequest
from app.services.deidentification import deidentify_intake
from app.services.learning_core import get_learning_core
from app.services.llm_gateway import (
    LLMError,
    LLMResponseError,
    LLMStructuredOutputError,
    OpenAICompatibleQwenProvider,
    QwenGateway,
)

CASE_EXTRACTION_PROMPT_VERSION = "case-extraction-v1"


class CaseExtractor(Protocol):
    def extract(self, intake: CaseIntake) -> list[Finding]: ...


class QwenCaseExtractor:
    def __init__(
        self,
        gateway: QwenGateway,
        model: str,
        codebook_provider: Callable[[], Mapping[str, str]],
    ) -> None:
        self.gateway = gateway
        self.model = model
        self._codebook_provider = codebook_provider

    def _codebook(self) -> dict[str, str]:
        try:
            values = self._codebook_provider()
        except ApiError:
            raise
        except Exception as error:
            raise ApiError(
                503,
                "MODEL_UNAVAILABLE",
                "Codebook ekstraksi belum tersedia pada environment ini.",
            ) from error
        codebook = {str(code): str(label).strip() for code, label in values.items()}
        if not codebook or any(
            re.fullmatch(r"E_\d+", code) is None or not label for code, label in codebook.items()
        ):
            raise ApiError(
                503,
                "MODEL_UNAVAILABLE",
                "Codebook ekstraksi belum tersedia pada environment ini.",
            )
        return dict(sorted(codebook.items()))

    def extract(self, intake: CaseIntake) -> list[Finding]:
        safe_intake = deidentify_intake(intake)
        codebook = self._codebook()
        schema = json.dumps(CaseExtraction.model_json_schema(), separators=(",", ":"))
        codebook_json = json.dumps(codebook, ensure_ascii=False, separators=(",", ":"))
        try:
            response = self.gateway.complete(
                LLMRequest(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Extract only explicitly stated case findings. Return exactly one "
                                "JSON object matching the JSON Schema. Use only feature codes from "
                                "the supplied codebook and the closest matching labels; never "
                                "invent codes. Use unknown when a codebook finding is uncertain "
                                "or not explicitly answered yes/no. Do not infer a diagnosis or "
                                "red flags; set initial_diagnosis only when explicitly supplied "
                                "and red_flags to "
                                f"[]. JSON Schema: {schema}. Codebook: {codebook_json}"
                            ),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(
                                safe_intake.model_dump(mode="json"),
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ),
                        },
                    ],
                    prompt_version=CASE_EXTRACTION_PROMPT_VERSION,
                    response_schema="case_extraction",
                    temperature=0.0,
                    max_tokens=2048,
                    reasoning_effort="none",
                )
            )
            return [
                Finding(
                    feature_code=item.feature_code,
                    label=item.label,
                    value=item.value,
                    duration=item.duration,
                )
                for item in response.extraction.findings
                if item.value != "unknown"
            ]
        except (LLMStructuredOutputError, LLMResponseError) as error:
            raise ApiError(
                502,
                "LLM_INVALID_OUTPUT",
                "Hasil ekstraksi AI tidak valid. Periksa konfigurasi model.",
            ) from error
        except LLMError as error:
            raise ApiError(
                503,
                "LLM_UNAVAILABLE",
                "Ekstraksi AI belum tersedia. Coba lagi setelah layanan tersedia.",
            ) from error
        except ValidationError as error:
            raise ApiError(
                502,
                "LLM_INVALID_OUTPUT",
                "Hasil ekstraksi AI tidak valid. Periksa konfigurasi model.",
            ) from error


@lru_cache
def get_case_extractor() -> CaseExtractor:
    config = LLMProviderConfig.from_settings(get_settings())
    gateway = QwenGateway(OpenAICompatibleQwenProvider(config))
    return QwenCaseExtractor(
        gateway,
        model=config.model,
        codebook_provider=lambda: get_learning_core().extraction_codebook(),
    )
