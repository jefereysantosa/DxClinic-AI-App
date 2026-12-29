import json

from app.core.config import get_settings
from app.core.llm_config import LLMProviderConfig
from app.schemas.llm import CaseExtraction, LLMRequest
from app.services.llm_gateway import (
    LLMError,
    OpenAICompatibleQwenProvider,
    QwenGateway,
)


def main() -> int:
    try:
        config = LLMProviderConfig.from_settings(get_settings())
        provider = OpenAICompatibleQwenProvider(config)
        gateway = QwenGateway(provider)
        schema = json.dumps(CaseExtraction.model_json_schema(), separators=(",", ":"))
        response = gateway.complete(
            LLMRequest(
                model=config.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Return only a JSON object matching this JSON Schema. "
                            f"Do not add prose: {schema}"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Kasus sintetis: pasien mengeluh batuk selama dua hari. "
                            "Tidak ada identitas atau data pasien nyata."
                        ),
                    },
                ],
                prompt_version="qwen-smoke-v1",
                max_tokens=512,
            )
        )
    except (LLMError, ValueError) as error:
        print(f"Qwen smoke test failed: {error}")
        return 1

    print("Qwen smoke test passed")
    print(
        json.dumps(
            {
                "model_version": response.model_version,
                "prompt_version": response.prompt_version,
                "provider_request_id": response.provider_request_id,
                "extraction": response.extraction.model_dump(),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
