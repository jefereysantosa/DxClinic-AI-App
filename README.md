# DxClinic AI App

Monorepo aplikasi pendamping telaah diagnosis berbasis AI. DxClinic membantu pasien atau pendamping menyiapkan informasi terstruktur untuk konsultasi atau second opinion melalui differential diagnosis, dual-pass diagnostic reflection, active questions, dan penyajian ketidakpastian.

DxClinic tidak menetapkan diagnosis final, tidak menggantikan dokter, dan tidak memberikan resep, dosis, atau instruksi penghentian obat.

Sasaran pengguna adalah pasien atau pendamping dengan keluhan menetap, berulang, atau belum sesuai setelah diagnosis awal. Sistem membandingkan diferensial yang dibentuk secara independen dengan audit diagnosis awal berdasarkan bukti pendukung dan penentang. Kaitan dengan SDG 3.8 bersifat tidak langsung melalui kesiapan informasi untuk mengakses layanan kesehatan esensial; hal ini bukan klaim perbaikan luaran klinis.

## Struktur repository

```text
DxClinic-AI-App/
├── apps/mobile/          # Flutter/Dart, runner Android dan iOS
├── backend/              # FastAPI, REST API, orkestrasi, PostgreSQL, audit
├── ai/                   # Learning core dan evaluasi yang terpisah dari LLM
├── data/                 # Data lokal, split manifests, dan vignette sintetis
├── knowledge_base/       # Korpus pedoman lokal dan manifest versi sumber
├── docs/                 # Arsitektur, kontrak, evaluasi, dan alur kerja tim
├── infra/                # Docker Compose serta konfigurasi runtime
└── .github/              # CI dan template pull request
```

Penjelasan setiap komponen tersedia di README masing-masing direktori. Rancangan alurnya ada di [docs/architecture.md](docs/architecture.md). Acuan teknis tambahan mencakup [spesifikasi agen AI](ai/configs/environment/ddxplus.yaml), [dataset card awal](data/manifests/ddxplus.dataset-card.yaml), dan [panduan demo](docs/demo-guide.md).

## Prasyarat

- Flutter 3.47.8 atau versi stabil yang kompatibel dengan Dart SDK pada `apps/mobile/pubspec.yaml`.
- Python 3.12 atau lebih baru.
- Docker dengan Docker Compose untuk PostgreSQL lokal.

## Menjalankan backend

Dari root repository:

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows Git Bash
python -m pip install -e "./ai" -e "./backend[dev]"
uvicorn app.main:app --app-dir backend --reload
```

Untuk PowerShell, aktivasi environment menggunakan `.venv\Scripts\Activate.ps1`. API tersedia di `http://localhost:8000`, dokumentasi OpenAPI di `/docs`, dan health check di `/api/v1/health`. Endpoint analisis memerlukan artefak baseline, uncertainty gate, dan active learning; path default tercantum di `backend/app/core/config.py`.

PostgreSQL lokal dapat dijalankan tanpa menyalin kredensial nyata:

```bash
docker compose -f infra/compose.yaml --env-file infra/.env.example up -d db
```

Seluruh stack lokal dapat dibangun dengan `docker compose -f infra/compose.yaml --env-file infra/.env.example up --build`. Hentikan dengan `docker compose -f infra/compose.yaml down`.

## Menjalankan aplikasi Flutter

```bash
cd apps/mobile
flutter pub get
flutter run --dart-define=DXCLINIC_API_BASE_URL=http://localhost:8000/api/v1
```

Pada emulator Android, gunakan `http://10.0.2.2:8000/api/v1` sebagai base URL. Pilih perangkat melalui `flutter devices`.

## Menyiapkan learning core

Gunakan Python environment yang sama setelah backend terpasang:

```bash
python -m pip install -e "./ai[data,dev]"
dxclinic-data check-config
dxclinic-data download
dxclinic-data inventory
dxclinic-data prepare
dxclinic-train --model naive-bayes
dxclinic-train --model dual-pass-active
dxclinic-train --model conformal
dxclinic-train --model ood
dxclinic-train --model uncertainty-gate
dxclinic-train --model uncertainty-evaluation
```

`download` memverifikasi file yang sudah ada sebelum mengunduh ulang. Dataset dan hasil preprocessing tetap lokal serta diabaikan Git; inventory dan split manifest dapat dilacak. Dependensi gradient boosting tersedia melalui extra `boosting`. MIMIC-CDM tidak diunduh otomatis karena memerlukan credentialing PhysioNet.

## Alur kerja tim

1. Baca [panduan kontribusi](CONTRIBUTING.md) dan [pembagian kerja](docs/team-workflow.md).
2. Sinkronkan kontrak melalui [docs/api-contract.md](docs/api-contract.md) sebelum integrasi.
3. Ikuti [tata kelola data dan keselamatan](docs/data-and-safety.md) serta [rencana evaluasi](docs/evaluation-plan.md).
4. Jalankan pemeriksaan lokal sebelum menyerahkan perubahan kepada koordinator.

Commit dan push pada workspace utama dilakukan secara manual oleh koordinator. Agen atau script tidak boleh menjalankannya secara otomatis.
