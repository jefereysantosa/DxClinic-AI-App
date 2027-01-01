import json
import urllib.error

import pytest
from pydantic import SecretStr

from app.core.llm_config import LLMProviderConfig
from app.schemas.llm import LLMRequest
from app.services.llm_gateway import (
    LLMConfigurationError,
    LLMResponseError,
    LLMStructuredOutputError,
    LLMTransportError,
    OpenAICompatibleQwenProvider,
    QwenGateway,
)


class StaticProvider:
    def __init__(self, payload):
        self.payload = payload

    def complete(self, request):
        return self.payload


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class SequenceOpener:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append((request, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_request(**overrides):
    values = {
        "model": "qwen-test",
        "messages": [{"role": "user", "content": "Kasus sintetis batuk."}],
        "prompt_version": "prompt-v1",
    }
    values.update(overrides)
    return LLMRequest(**values)


def make_config(**overrides):
    values = {
        "provider": "qwen",
        "model": "qwen-test",
        "base_url": "https://example.test/v1",
        "api_key": None,
        "timeout_seconds": 1.0,
        "max_retries": 0,
        "retry_backoff_seconds": 0.1,
    }
    values.update(overrides)
    return LLMProviderConfig(**values)


def provider_payload(content):
    return {
        "id": "request-1",
        "model": "qwen-test",
        "choices": [{"message": {"content": content}}],
    }


def valid_extraction_text():
    return json.dumps(
        {
            "schema_version": "1.0",
            "findings": [
                {
                    "feature_code": "E_201",
                    "label": "Batuk",
                    "value": "yes",
                    "duration": "2 hari",
                }
            ],
            "initial_diagnosis": None,
            "red_flags": [],
            "notes": "Kasus sintetis",
        }
    )


def test_gateway_returns_valid_extraction_and_version_lineage():
    provider = StaticProvider(provider_payload(valid_extraction_text()))

    response = QwenGateway(provider).complete(make_request())

    assert response.model_version == "qwen-test"
    assert response.prompt_version == "prompt-v1"
    assert response.provider_request_id == "request-1"
    assert response.extraction.findings[0].feature_code == "E_201"


def test_gateway_accepts_fenced_json():
    content = f"```json\n{valid_extraction_text()}\n```"
    provider = StaticProvider(provider_payload(content))

    response = QwenGateway(provider).complete(make_request())

    assert response.extraction.findings[0].value == "yes"


def test_gateway_rejects_invalid_json_and_invalid_schema():
    invalid_json = StaticProvider(provider_payload("not-json"))
    with pytest.raises(LLMStructuredOutputError, match="bukan JSON"):
        QwenGateway(invalid_json).complete(make_request())

    duplicate = {
        "schema_version": "1.0",
        "findings": [
            {"feature_code": "E_201", "label": "Batuk", "value": "yes"},
            {"feature_code": "E_201", "label": "Batuk", "value": "yes"},
        ],
    }
    invalid_schema = StaticProvider(provider_payload(json.dumps(duplicate)))
    with pytest.raises(LLMStructuredOutputError, match="CaseExtraction"):
        QwenGateway(invalid_schema).complete(make_request())


def test_gateway_rejects_empty_content_when_reasoning_exhausts_output_budget():
    payload = provider_payload("")
    payload["choices"][0]["finish_reason"] = "length"
    payload["choices"][0]["message"]["reasoning_content"] = "Reasoning sintetis."
    provider = StaticProvider(payload)

    with pytest.raises(LLMStructuredOutputError, match="bukan JSON"):
        QwenGateway(provider).complete(make_request())


def test_gateway_rejects_incomplete_provider_response():
    provider = StaticProvider({"choices": []})

    with pytest.raises(LLMResponseError, match="tidak lengkap"):
        QwenGateway(provider).complete(make_request())


def test_provider_builds_openai_compatible_request_without_exposing_key():
    opener = SequenceOpener(
        [FakeResponse(200, json.dumps(provider_payload(valid_extraction_text())).encode())]
    )
    provider = OpenAICompatibleQwenProvider(
        make_config(api_key=SecretStr("test-secret")), opener=opener
    )

    result = provider.complete(make_request(max_tokens=1024))
    request, timeout = opener.requests[0]

    assert result["id"] == "request-1"
    assert request.full_url == "https://example.test/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer test-secret"
    assert timeout == 1.0
    payload = json.loads(request.data)
    assert payload["model"] == "qwen-test"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning_effort"] == "none"
    assert payload["max_tokens"] == 1024
    assert "test-secret" not in request.data.decode()


def test_provider_omits_reasoning_effort_when_disabled_in_contract():
    opener = SequenceOpener(
        [FakeResponse(200, json.dumps(provider_payload(valid_extraction_text())).encode())]
    )
    provider = OpenAICompatibleQwenProvider(make_config(), opener=opener)

    provider.complete(make_request(reasoning_effort=None))
    request, _ = opener.requests[0]

    assert "reasoning_effort" not in json.loads(request.data)


def test_provider_without_key_omits_authorization_header():
    opener = SequenceOpener(
        [FakeResponse(200, json.dumps(provider_payload(valid_extraction_text())).encode())]
    )
    provider = OpenAICompatibleQwenProvider(make_config(), opener=opener)

    provider.complete(make_request())
    request, _ = opener.requests[0]

    assert request.get_header("Authorization") is None


def test_provider_retries_server_error_then_succeeds():
    opener = SequenceOpener(
        [
            FakeResponse(500, b"server error"),
            FakeResponse(200, json.dumps(provider_payload(valid_extraction_text())).encode()),
        ]
    )
    sleeps = []
    provider = OpenAICompatibleQwenProvider(
        make_config(max_retries=1), opener=opener, sleep=sleeps.append
    )

    result = provider.complete(make_request())

    assert result["id"] == "request-1"
    assert len(opener.requests) == 2
    assert sleeps == [0.1]


def test_provider_does_not_retry_authentication_error():
    error = urllib.error.HTTPError("https://example.test", 401, "Unauthorized", None, None)
    opener = SequenceOpener([error])
    provider = OpenAICompatibleQwenProvider(
        make_config(max_retries=3), opener=opener, sleep=lambda _: None
    )

    with pytest.raises(LLMTransportError, match="401"):
        provider.complete(make_request())
    assert len(opener.requests) == 1


def test_provider_retries_timeout_until_exhausted():
    opener = SequenceOpener([TimeoutError("timeout"), TimeoutError("timeout")])
    sleeps = []
    provider = OpenAICompatibleQwenProvider(
        make_config(max_retries=1), opener=opener, sleep=sleeps.append
    )

    with pytest.raises(LLMTransportError, match="setelah retry"):
        provider.complete(make_request())
    assert len(opener.requests) == 2
    assert sleeps == [0.1]


def test_provider_requires_base_url():
    provider = OpenAICompatibleQwenProvider(make_config(base_url=None), opener=SequenceOpener([]))

    with pytest.raises(LLMConfigurationError, match="BASE_URL"):
        provider.complete(make_request())


def test_provider_rejects_non_json_success_response():
    opener = SequenceOpener([FakeResponse(200, b"not-json")])
    provider = OpenAICompatibleQwenProvider(make_config(), opener=opener)

    with pytest.raises(LLMResponseError, match="bukan JSON"):
        provider.complete(make_request())
