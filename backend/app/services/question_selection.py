# shortcut: pertanyaan contoh berurutan, ganti dengan active learning saat model tersambung.
_SAMPLE_QUESTIONS = {
    "E_50": "Apakah Anda berkeringat jauh lebih banyak dari biasanya?",
    "E_41": "Dalam 2 minggu terakhir, apakah Anda bertemu orang dengan gejala serupa?",
    "E_79": "Apakah Anda merokok?",
}


def next_sample_question(known_codes: set[str]) -> tuple[str, str] | None:
    """Mengembalikan kode dan teks pertanyaan yang jawabannya belum diketahui."""
    return next((item for item in _SAMPLE_QUESTIONS.items() if item[0] not in known_codes), None)
