import json

from app.core.config import get_settings
from app.core.llm_config import LLMProviderConfig
from app.schemas.llm import CaseExtraction, LLMRequest
from app.services.llm_gateway import (
    LLMError,
    LLMStructuredOutputError,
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
                            "Extract the case and return exactly one JSON object matching this "
                            "JSON Schema. Do not add prose. Use only feature codes explicitly "
                            "provided by the user; never invent codes. Do not infer a diagnosis "
                            f"or red flags. JSON Schema: {schema}"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Kasus sintetis: pasien mengeluh batuk selama dua hari. "
                            "Tidak ada identitas atau data pasien nyata. Pemetaan khusus untuk "
                            "smoke test: Batuk=E_201. Ekstrak hanya temuan yang dinyatakan. "
                            "Tidak ada diagnosis awal; isi initial_diagnosis dengan null. "
                            "Tidak ada red flag yang dinyatakan; isi red_flags dengan []."
                        ),
                    },
                ],
                prompt_version="qwen-smoke-v2",
                max_tokens=1024,
                reasoning_effort="none",
            )
        )
        if not any(
            finding.feature_code == "E_201" and finding.value == "yes"
            for finding in response.extraction.findings
        ):
            raise LLMStructuredOutputError(
                "Smoke test tidak menemukan temuan E_201=yes yang telah ditentukan."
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
