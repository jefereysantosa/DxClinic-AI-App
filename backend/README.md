# DxClinic backend

Backend FastAPI untuk orkestrasi alur, REST API, persistensi PostgreSQL, versi model, dan audit. LLM serta learning core diakses dari lapisan service; rahasia penyedia model tidak dikirim ke aplikasi mobile.

## Struktur

```text
backend/
├── app/
│   ├── api/v1/            # Router dan endpoint REST
│   ├── core/              # Konfigurasi dan keamanan aplikasi
│   ├── db/                # Engine, session, dan unit kerja database
│   ├── models/            # Case, extraction, analysis, model version, audit
│   ├── schemas/           # Kontrak request/response Pydantic
│   ├── services/          # Orkestrasi, LLM gateway, safety, dan laporan
│   └── main.py            # Application factory
├── alembic/               # Migrasi database
├── alembic.ini
└── pyproject.toml
```

## Menjalankan lokal

Dari root repository:

```bash
python -m pip install -e "./ai" -e "./backend[dev]"
uvicorn app.main:app --app-dir backend --reload
```

Pengujian: `python -m pytest backend/tests`.

Health check: `GET http://localhost:8000/api/v1/health`. OpenAPI: `http://localhost:8000/docs`.

Konfigurasi dibaca dari environment dengan prefix `DXCLINIC_`. Lihat `infra/.env.example` untuk konfigurasi PostgreSQL lokal. Nilai default hanya untuk development.

## Integrasi learning core

`backend/app/services/learning_core.py` memuat baseline Naive Bayes, uncertainty gate, dan anchor model dari `dxclinic_ai`. Response berisi diferensial dari probabilitas model, prediction set, OOD, abstention, dan reflection dengan delta.

Konfigurasi environment:

- `DXCLINIC_BASELINE_MODEL_PATH` — default `artifacts/models/naive-bayes-v1/model.joblib`.
- `DXCLINIC_UNCERTAINTY_GATE_PATH` — default `artifacts/models/uncertainty-gate-v1/uncertainty_gate.joblib`.
- `DXCLINIC_DUAL_PASS_ACTIVE_MODEL_PATH` — default `artifacts/models/dual-pass-active-v1/active_learning.joblib`.

Path relatif diselesaikan terhadap root repository. Pada Docker Compose, ketiga path menggunakan `/app/artifacts` dan direktori tersebut dipasang read-only. Jika model tidak tersedia atau tidak valid, endpoint mengembalikan `503 MODEL_UNAVAILABLE`; tidak ada fallback ke skor contoh. Kode evidence yang belum didukung menghasilkan `422 UNSUPPORTED_EVIDENCE_CODE`.

## Database

Tabel `cases`, `findings`, dan `questions` sudah tersedia lewat migrasi Alembic. API masih menyimpan data di memori sampai `services/cases.py` disambungkan.

Dari root repository, setelah container `db` berjalan:

```bash
alembic -c backend/alembic.ini upgrade head
```

Setelah mengubah model, buat migrasi baru lalu periksa hasilnya sebelum dipakai:

```bash
alembic -c backend/alembic.ini revision --autogenerate -m "pesan singkat"
```

Perbedaan dari ERD awal, menunggu persetujuan tim:

- `cases` mendapat `medical_history`, `initial_diagnosis_when`, dan `red_flags`; `duration_days` tidak dipakai.
- `findings` mendapat `duration`.
- Kolom keluhan di `cases` boleh kosong karena kasus dibuat sebelum keluhan diisi.
- `questions.acquisition_score` boleh kosong sampai active learning tersambung.

## Batas implementasi berikutnya

- Simpan consent dan intake pada entitas `Case`.
- Tambahkan konfirmasi ekstraksi sebelum blinded pass.
- Catat model, prompt, kalibrasi, korpus, dan alasan abstention pada setiap `AnalysisRun`.
- Tempatkan red-flag override sebelum orkestrasi generatif.
- Pindahkan penyimpanan di `services/cases.py` dari memori ke tabel database.

Kontrak endpoint yang direncanakan tersedia di `../docs/api-contract.md`.
