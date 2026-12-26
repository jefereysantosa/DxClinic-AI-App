from app.schemas.case import Finding


def sample_findings() -> list[Finding]:
    # shortcut: data contoh yang tidak membaca cerita, ganti dengan ekstraksi LLM saat gateway siap.
    return [
        Finding(feature_code="E_201", label="Batuk", value="yes", duration="3 minggu"),
        Finding(feature_code="E_162", label="Berat badan turun", value="yes"),
        Finding(feature_code="E_89", label="Mudah lelah", value="yes"),
        Finding(feature_code="E_91", label="Demam", value="no"),
    ]
