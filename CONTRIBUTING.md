# Kontribusi

## Sebelum bekerja

- Gunakan proposal final sebagai acuan fitur dan evaluasi; timeline awal dapat disesuaikan oleh tim.
- Tentukan pemilik komponen dan kontrak integrasi sebelum mengubah API atau skema data.
- Gunakan data sintetis untuk pengembangan. Jangan menaruh data pasien atau kredensial di repository.

## Cabang dan perubahan

Gunakan cabang kecil dengan nama seperti `feat/mobile-intake`, `feat/backend-case-api`, `feat/ai-naive-bayes`, atau `docs/evaluation-plan`. Pisahkan perubahan mobile, backend, AI, dan dokumentasi bila dapat direview secara independen.

Setiap pull request harus menjelaskan tujuan, bagian proposal yang terkait, cara verifikasi, dan dampak pada komponen lain. Jangan mengubah scope platform atau menambah penyakit/model tanpa persetujuan tim setelah kebutuhan inti dan evaluasi awal tersedia.

## Pemeriksaan lokal

Dari root repository, dengan Python environment aktif:

```bash
python -m ruff check backend ai
python -m ruff format --check backend ai
python -m compileall -q backend/app ai/src
python -m pytest ai/tests backend/tests
cd apps/mobile
flutter test
flutter analyze
flutter build apk --debug
```

Tambahkan dan jalankan pemeriksaan khusus fitur ketika implementasi dan pengujian fitur tersebut mulai dibuat. Perubahan UI harus diperiksa pada ukuran layar yang relevan dan memperhatikan keterbacaan serta target sentuh.

## Penyerahan perubahan

Koordinator meninjau hasil dan melakukan commit/push secara manual. Jangan menambahkan Git hook, script, atau tindakan agen yang melakukan commit/push otomatis.
