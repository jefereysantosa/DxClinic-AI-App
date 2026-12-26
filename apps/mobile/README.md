# DxClinic mobile

Aplikasi Flutter multiplatform dengan runner Android dan iOS. Struktur menggunakan MVVM agar data, logika layar, dan tampilan terpisah.

## Struktur `lib/`

```text
lib/
├── app/                 # Root widget dan design theme
├── models/              # Bentuk data dari dan ke backend
├── viewmodels/          # State dan logika layar (ChangeNotifier)
├── views/               # Tampilan setiap layar
│   └── widgets/         # Widget yang dipakai bersama
├── services/            # Koneksi REST API dan konfigurasinya
└── main.dart
```

View hanya berhubungan dengan ViewModel. ViewModel memakai Service dan Model. View tidak memanggil API secara langsung.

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

Build iOS memerlukan macOS dan Xcode. Perubahan UI harus diperiksa pada perangkat/emulator yang tersedia, termasuk teks panjang, ukuran layar kecil, kontras, serta target sentuh. State management memakai `ChangeNotifier` bawaan Flutter. Navigasi dan HTTP client konkret ditambahkan ketika use case pertama diimplementasikan agar pilihannya mengikuti kebutuhan tim.
