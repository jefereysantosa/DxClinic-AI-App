# DxClinic mobile

Aplikasi Flutter multiplatform dengan runner Android dan iOS. Struktur menggunakan feature-first agar alur pengguna dapat dikerjakan dan diperiksa secara terpisah.

## Struktur `lib/`

```text
lib/
├── app/                 # Root widget dan design theme
├── core/
│   ├── api/             # HTTP client, interceptor, dan error mapping
│   ├── config/          # Runtime configuration tanpa rahasia
│   ├── models/          # Model lintas fitur
│   └── widgets/         # Widget bersama dan state loading/error/empty
├── features/
│   ├── onboarding/      # App shell awal
│   ├── consent/         # Tujuan penggunaan dan persetujuan
│   ├── intake/          # Keluhan longitudinal dan diagnosis awal opsional
│   ├── red_flag/        # Safety gate dan emergency override
│   ├── extraction_review/ # Konfirmasi/koreksi hasil ekstraksi
│   ├── active_questions/  # Pertanyaan berikutnya dan jawaban
│   ├── dual_pass/       # Blinded/anchored comparison dan bukti
│   ├── uncertainty/     # Prediction set, OOD, dan abstention
│   └── second_opinion_brief/ # Laporan untuk tenaga kesehatan
└── main.dart
```

## Menjalankan

```bash
flutter pub get
flutter run --dart-define=DXCLINIC_API_BASE_URL=http://localhost:8000/api/v1
```

Untuk emulator Android gunakan `http://10.0.2.2:8000/api/v1`. Base URL dapat diganti tanpa mengubah source melalui `--dart-define`; API key tidak boleh disimpan di aplikasi.

Pemeriksaan dasar:

```bash
flutter analyze
flutter build apk --debug
```

Build iOS memerlukan macOS dan Xcode. Perubahan UI harus diperiksa pada perangkat/emulator yang tersedia, termasuk teks panjang, ukuran layar kecil, kontras, serta target sentuh. Navigasi, state management, dan HTTP client konkret ditambahkan ketika use case pertama diimplementasikan agar pilihannya mengikuti kebutuhan tim.
