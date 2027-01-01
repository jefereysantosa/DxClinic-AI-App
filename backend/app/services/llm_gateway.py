import json
import time
import urllib.error
import urllib.request
from typing import Any, Protocol

from pydantic import ValidationError

from app.core.llm_config import LLMProviderConfig
from app.schemas.llm import CaseExtraction, LLMRequest, LLMResponse
from app.schemas.report import GroundedReportDraft, GroundedReportDraftResponse


class LLMError(RuntimeError):
    pass


class LLMConfigurationError(LLMError):
    pass


class LLMTransportError(LLMError):
    pass


class LLMResponseError(LLMError):
    pass


class LLMStructuredOutputError(LLMError):
    pass


class QwenProvider(Protocol):
    def complete(self, request: LLMRequest) -> dict[str, Any]: ...


class OpenAICompatibleQwenProvider:
    def __init__(
        self,
        config: LLMProviderConfig,
        opener: Any = None,
        sleep: Any = None,
    ) -> None:
        self.config = config
        self._opener = opener or urllib.request.urlopen
        self._sleep = sleep or time.sleep

    def complete(self, request: LLMRequest) -> dict[str, Any]:
        if self.config.base_url is None:
            raise LLMConfigurationError("DXCLINIC_LLM_BASE_URL belum diisi untuk pemanggilan Qwen.")
        payload = {
            "model": request.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": False,
            "response_format": {"type": "json_object"},
        }
        if request.reasoning_effort is not None:
            payload["reasoning_effort"] = request.reasoning_effort
        headers = {"Content-Type": "application/json"}
        if self.config.has_credentials:
            headers["Authorization"] = f"Bearer {self.config.api_key.get_secret_value()}"
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"

        for attempt in range(self.config.max_retries + 1):
            try:
                http_request = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with self._opener(http_request, timeout=self.config.timeout_seconds) as response:
                    status = getattr(response, "status", 200)
                    raw_body = response.read()
                    if status == 429 or status >= 500:
                        if attempt < self.config.max_retries:
                            self._sleep(self.config.retry_backoff_seconds * (2**attempt))
                            continue
                        raise LLMTransportError(f"Qwen provider mengembalikan HTTP {status}.")
                    if status >= 400:
                        raise LLMTransportError(f"Qwen provider mengembalikan HTTP {status}.")
                    try:
                        value = json.loads(raw_body)
                    except (UnicodeDecodeError, json.JSONDecodeError) as error:
                        raise LLMResponseError("Response Qwen bukan JSON yang valid.") from error
                    if not isinstance(value, dict):
                        raise LLMResponseError("Response Qwen harus berupa objek JSON.")
                    return value
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise LLMTransportError(
                        f"Qwen provider mengembalikan HTTP {error.code}."
                    ) from error
                if attempt >= self.config.max_retries:
                    raise LLMTransportError(
                        f"Qwen provider mengembalikan HTTP {error.code}."
                    ) from error
                self._sleep(self.config.retry_backoff_seconds * (2**attempt))
            except (
                urllib.error.URLError,
                TimeoutError,
                OSError,
            ) as error:
                if attempt >= self.config.max_retries:
                    raise LLMTransportError(
                        "Koneksi ke Qwen provider gagal setelah retry."
                    ) from error
                self._sleep(self.config.retry_backoff_seconds * (2**attempt))
        raise LLMTransportError("Pemanggilan Qwen gagal tanpa response yang valid.")


class QwenGateway:
    def __init__(self, provider: QwenProvider) -> None:
        self.provider = provider

    @staticmethod
    def _content(payload: dict[str, Any]) -> str:
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMResponseError("Struktur response Qwen tidak lengkap.") from error
        if not isinstance(content, str):
            raise LLMResponseError("Content Qwen harus berupa teks JSON.")
        return content

    @staticmethod
    def _json_object(content: str) -> dict[str, Any]:
        text = content.strip()
        if text.startswith("```") and text.endswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3:
                text = "\n".join(lines[1:-1]).strip()
        try:
            value = json.loads(text)
        except json.JSONDecodeError as error:
            raise LLMStructuredOutputError(
                "Structured output Qwen bukan JSON yang valid."
            ) from error
        if not isinstance(value, dict):
            raise LLMStructuredOutputError("Structured output Qwen harus berupa objek.")
        return value

    def _structured(self, request: LLMRequest) -> tuple[dict[str, Any], dict[str, Any]]:
        payload = self.provider.complete(request)
        content = self._content(payload)
        return payload, self._json_object(content)

    @staticmethod
    def _request_id(payload: dict[str, Any]) -> str | None:
        return str(payload["id"]) if payload.get("id") is not None else None

    def complete(self, request: LLMRequest) -> LLMResponse:
        if request.response_schema != "case_extraction":
            raise LLMConfigurationError(
                "Request ini harus memakai response_schema=case_extraction."
            )
        payload, structured = self._structured(request)
        try:
            extraction = CaseExtraction.model_validate(structured)
        except ValidationError as error:
            raise LLMStructuredOutputError(
                "Structured output Qwen tidak sesuai skema CaseExtraction."
            ) from error
        return LLMResponse(
            model_version=str(payload.get("model", request.model)),
            prompt_version=request.prompt_version,
            extraction=extraction,
            provider_request_id=self._request_id(payload),
        )

    def complete_grounded_report(self, request: LLMRequest) -> GroundedReportDraftResponse:
        if request.response_schema != "grounded_report":
            raise LLMConfigurationError(
                "Request ini harus memakai response_schema=grounded_report."
            )
        payload, structured = self._structured(request)
        try:
            draft = GroundedReportDraft.model_validate(structured)
        except ValidationError as error:
            raise LLMStructuredOutputError(
                "Structured output Qwen tidak sesuai skema GroundedReportDraft."
            ) from error
        return GroundedReportDraftResponse(
            model_version=str(payload.get("model", request.model)),
            prompt_version=request.prompt_version,
            draft=draft,
            provider_request_id=self._request_id(payload),
        )
