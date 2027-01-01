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

### Kontrak Qwen dan konfigurasi provider

AI-5a menyediakan skema LLM di `app/schemas/llm.py` dan konfigurasi provider di `app/core/llm_config.py`. AI-5b menambahkan gateway di `app/services/llm_gateway.py`. Variabel environment yang tersedia:

- `DXCLINIC_LLM_PROVIDER` — default `qwen`.
- `DXCLINIC_LLM_MODEL` — default kandidat `Qwen/Qwen4-35B-A3B`.
- `DXCLINIC_LLM_BASE_URL` — kosong sampai provider/endpoint dipilih.
- `DXCLINIC_LLM_API_KEY` — hanya melalui backend dan tidak pernah ditulis ke public config/log.
- `DXCLINIC_LLM_TIMEOUT_SECONDS`, `DXCLINIC_LLM_MAX_RETRIES`, dan `DXCLINIC_LLM_RETRY_BACKOFF_SECONDS`.

Gateway menggunakan OpenAI-compatible `POST /chat/completions`, timeout/retry untuk timeout/429/5xx, dan validasi `CaseExtraction` pada structured output. `LLMRequest.reasoning_effort` menggunakan default `none`; nilai `None` menghilangkan parameter tersebut untuk provider yang tidak mendukungnya. Unit test menggunakan mock provider dan tidak memerlukan API key. Setelah key dan base URL diisi pada `.env` root repository, live smoke test dapat dijalankan dari root:

```bash
python backend/scripts/qwen_smoke.py
```

Smoke script hanya mencetak model/prompt version, request ID, dan extraction dari kasus sintetis; API key tidak dicetak. Gateway terhubung ke intake melalui `QwenCaseExtractor`; grounded report menuju alur case diintegrasikan pada AI-5e2.

### Ekstraksi case AI-5e1

`app/services/case_extraction.py` menghubungkan Qwen ke `PATCH /cases/{case_id}/intake` dengan prompt `case-extraction-v1`. `app/services/deidentification.py` menghapus email, nomor telepon, NIK, nomor rekam medis, nama/dokter, tanggal lahir, dan alamat berbasis label sebelum request. Codebook 223 evidence dibaca lazy dari metadata active-learning model. Hanya hasil `yes/no` yang dikonversi ke `Finding`; `unknown` tidak diubah menjadi jawaban pasti.

Red-flag exit tidak memanggil extractor. Kegagalan provider menghasilkan `503 LLM_UNAVAILABLE`, sedangkan output invalid menghasilkan `502 LLM_INVALID_OUTPUT`; tidak ada fallback ke findings contoh. Data asli tetap berada pada penyimpanan case lokal, sedangkan prompt memakai versi terdeidentifikasi. Tests menggunakan FastAPI dependency override sehingga tidak ada live call dalam regression suite.

Kontrak grounded report tersedia di `app/schemas/report.py`: `GroundedSecondOpinionReport` memuat blok penjelasan, sitasi evidence, provenance model/prompt/korpus/kalibrasi, dan disclaimer tetap. `app/services/report_grounding.py` memastikan setiap sitasi berasal dari retrieval aktual, excerpt identik, serta versi dan checksum korpus cocok. Validator bersifat fail-closed dan tidak menilai kesetiaan semantik klaim.

AI-5e2 menambahkan `app/services/case_reports.py` dan `GroundedSecondOpinionBrief`. `GET /cases/{case_id}/second-opinion-brief` kini memuat `grounded_report_status` (`not_configured` atau `ready`) serta `grounded_report` opsional. Field lama tetap tersedia untuk kompatibilitas mobile.

Report diaktifkan dengan `DXCLINIC_CORPUS_MANIFEST_PATH`, misalnya `knowledge_base/manifests/corpus.yaml` pada backend lokal atau `/app/knowledge_base/manifests/corpus.yaml` pada Docker. `infra/compose.yaml` memasang `knowledge_base` secara read-only. `CaseReportService` mendeidentifikasi intake, menjalankan retrieval lokal, lalu memanggil generator. Kegagalan korpus, Qwen, dan grounding dipetakan ke error aman tanpa mengubah hasil learning core.

AI-5e3 menambahkan `backend/tests/test_full_pipeline.py` untuk memverifikasi intake → ekstraksi → koreksi → pertanyaan → analisis → grounded report melalui HTTP dengan provider mock. Regression mencakup OpenAPI, privacy lintas prompt, sanitasi error, dan red-flag exit tanpa provider call. Jalankan fokusnya dengan `python -m pytest backend/tests/test_full_pipeline.py`. Tidak ada live endpoint call pada verifikasi tersebut.

AI-5d3 menambahkan `app/services/report_generator.py` dengan prompt `grounded-report-v1` dan `response_schema=grounded_report`. Qwen hanya menghasilkan `GroundedReportDraft` berisi sections; generator membentuk provenance dari respons provider dan korpus aktual, menambahkan disclaimer tetap, lalu memvalidasi sitasi. Pengujian tahap ini menggunakan mock provider tanpa live call atau klaim evaluasi kualitas.

AI-5d4 menyediakan live smoke berikut dari root repository:

```bash
python backend/scripts/grounded_report_smoke.py
```

Script membuat korpus dokumentasi nonklinis sementara, menjalankan retrieval aktual, memanggil Qwen, dan memvalidasi sitasi serta provenance. Live smoke berhasil dengan `qwen4-35b-a3b`; fixture dibersihkan otomatis. Hasil ini bukan evaluasi kualitas medis atau evidence faithfulness.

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
