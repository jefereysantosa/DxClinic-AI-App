# DxClinic learning core

Package Python untuk model diferensial dan evaluasi. LLM memahami bahasa dan menyusun penjelasan; model pada package ini mempelajari probabilitas dari data serta menyediakan keputusan yang dapat diuji secara terpisah.

## Struktur

```text
ai/
├── src/dxclinic_ai/
│   ├── data/              # DDXPlus/MIMIC loaders, preprocessing, split manifests
│   ├── models/            # Naive Bayes, Bayesian Network, XGBoost, challenger
│   ├── reflection/        # Blinded/anchored passes dan normalized score delta
│   ├── active_learning/   # Information gain, disagreement, red flag, question cost
│   ├── uncertainty/       # Conformal prediction, OOD, abstention
│   ├── retrieval/         # Versioned RAG corpus dan provenance
│   └── evaluation/        # Metrics, bootstrap, ablation, failure taxonomy
└── configs/
    ├── data/              # Batas dataset dan aturan split
    ├── environment/       # PEAS dan enam properti task environment
    ├── models/            # Kandidat serta aturan seleksi model
    └── experiments/       # Full system dan ablation plan
```

## Instalasi

Dari root repository dengan Python environment aktif:

```bash
python -m pip install -e "./ai[dev]"
# Tambahkan sesuai kebutuhan:
python -m pip install -e "./ai[data,boosting]"
```

## Aturan eksperimen

- Split dilakukan pada tingkat kasus dan manifest disimpan sebelum pelatihan.
- Calibration tidak digunakan untuk memilih model akhir; test tidak digunakan untuk penyetelan.
- Parameter active learning dan ambang keselamatan ditetapkan sebelum evaluasi test.
- Versi model, prompt, kalibrasi, dan korpus dicatat pada setiap eksperimen.
- Model kompleks hanya dipilih jika memberi peningkatan tanpa menurunkan metrik keselamatan.
- Probabilitas dipelajari dari data atau elisitasi ahli yang terdokumentasi, bukan dari teks pedoman.
- Untuk data besar, gunakan sparse feature representation, caching hasil ekstraksi, batch processing, dan learning curve untuk menilai manfaat penambahan data.

File konfigurasi saat ini adalah template awal. Isi versi dataset/artefak dan parameter final sebelum eksperimen dijalankan; jangan menganggap konfigurasi tersebut sebagai hasil pelatihan.
