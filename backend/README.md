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
├── alembic/versions/      # Migrasi setelah model database diimplementasikan
└── pyproject.toml
```

## Menjalankan lokal

Dari root repository:

```bash
python -m pip install -e "./backend[dev]"
uvicorn app.main:app --app-dir backend --reload
```

Pengujian: `python -m pytest backend/tests`.

Health check: `GET http://localhost:8000/api/v1/health`. OpenAPI: `http://localhost:8000/docs`.

Konfigurasi dibaca dari environment dengan prefix `DXCLINIC_`. Lihat `infra/.env.example` untuk konfigurasi PostgreSQL lokal. Nilai default hanya untuk development.

## Batas implementasi berikutnya

- Simpan consent dan intake pada entitas `Case`.
- Tambahkan konfirmasi ekstraksi sebelum blinded pass.
- Catat model, prompt, kalibrasi, korpus, dan alasan abstention pada setiap `AnalysisRun`.
- Tempatkan red-flag override sebelum orkestrasi generatif.
- Tambahkan migrasi Alembic bersama model database pertama, bukan sebagai skema kosong.

Kontrak endpoint yang direncanakan tersedia di `../docs/api-contract.md`.
