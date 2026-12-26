from app.schemas.case import AnalysisResult, Answer, Differential, Finding, Provenance, Reflection

# shortcut: skor contoh, ganti dengan dual-pass dan abstention dari dxclinic_ai saat model tersedia.
_SAMPLE_SCORES = {"Tuberkulosis": 0.46, "Bronkitis": 0.31, "Pneumonia": 0.12}
_RELATED_CODES = {
    "Tuberkulosis": ("E_201", "E_162", "E_89", "E_91", "E_50"),
    "Bronkitis": ("E_201", "E_89"),
    "Pneumonia": ("E_201", "E_91", "E_89", "E_50"),
}
_EVIDENCE_TEXT = {
    "E_201": ("Batuk", "Tidak batuk"),
    "E_162": ("Berat badan turun", "Berat badan tidak turun"),
    "E_89": ("Mudah lelah", "Tidak mudah lelah"),
    "E_91": ("Demam", "Tidak demam"),
    "E_50": ("Berkeringat berlebih", "Tidak berkeringat berlebih"),
}
_MIN_SYMPTOMS = 2


def sample_analysis(
    findings: list[Finding], answers: dict[str, Answer], initial_diagnosis: str | None
) -> AnalysisResult:
    values = {item.feature_code: item.value for item in findings} | answers
    durations = {item.feature_code: item.duration for item in findings if item.duration}
    provenance = Provenance(model_version="sample")
    symptoms = [code for code in _EVIDENCE_TEXT if values.get(code) == "yes"]
    if len(symptoms) < _MIN_SYMPTOMS:
        return AnalysisResult(differentials=[], reflection=None, provenance=provenance)

    def texts(disease: str, value: Answer) -> list[str]:
        found = [code for code in _RELATED_CODES[disease] if values.get(code) == value]
        if value == "no":
            return [_EVIDENCE_TEXT[code][1] for code in found]
        return [f"{_EVIDENCE_TEXT[code][0]} {durations.get(code, '')}".strip() for code in found]

    return AnalysisResult(
        differentials=[
            Differential(
                disease=disease,
                score=score,
                evidence_for=texts(disease, "yes"),
                evidence_against=texts(disease, "no"),
            )
            for disease, score in _SAMPLE_SCORES.items()
        ],
        reflection=_sample_reflection(initial_diagnosis) if initial_diagnosis else None,
        provenance=provenance,
    )


def _sample_reflection(initial_diagnosis: str) -> list[Reflection]:
    # Penyakit yang disebut dokter diberi bobot dua kali, lalu semua skor dinormalkan.
    named = initial_diagnosis.lower()
    weighted = {
        disease: score * (2 if disease.lower() in named else 1)
        for disease, score in _SAMPLE_SCORES.items()
    }
    total = 1 + sum(weighted.values()) - sum(_SAMPLE_SCORES.values())
    return [
        Reflection(disease=disease, blinded=score, anchored=round(weighted[disease] / total, 2))
        for disease, score in _SAMPLE_SCORES.items()
    ]
