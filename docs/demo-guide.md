# Panduan demo DxClinic

Dokumen ini adalah template persiapan demo. Demo dijalankan setelah full pipeline dapat digunakan end-to-end dan seluruh versi eksperimen telah dibekukan.

## Status verifikasi internal

Kontrak grounded report, prompt builder, generator, dan validator sitasi telah tersedia. Dua smoke berikut dapat dijalankan dari root setelah `.env` lokal dan akses model dikonfigurasi:

```bash
python backend/scripts/qwen_smoke.py
python backend/scripts/grounded_report_smoke.py
```

Keduanya memakai kasus sintetis. Smoke kedua membuat korpus dokumentasi nonklinis sementara, menjalankan retrieval aktual, lalu memvalidasi report dan sitasi. Versi yang telah diverifikasi adalah `qwen4-35b-a3b`, `qwen-smoke-v2`, dan `grounded-report-v1`. Smoke ini bukan demo klinis dan tidak menggantikan evaluasi AI-5f.

AI-5e2 telah menambahkan grounded report opsional pada endpoint brief. Untuk backend lokal, aktifkan dengan:

```env
DXCLINIC_CORPUS_MANIFEST_PATH=knowledge_base/manifests/corpus.yaml
```

Pada Docker Compose, gunakan `/app/knowledge_base/manifests/corpus.yaml`. Tanpa konfigurasi tersebut, response berstatus `not_configured`; setelah report lolos validasi, status menjadi `ready`. OpenAPI sudah memuat field baru, sedangkan tampilan khususnya di Flutter menunggu pembaruan UI berikutnya. Output smoke tetap tersedia untuk verifikasi internal.

## Prasyarat

- Gunakan kasus uji sintetis/deidentified yang telah direview; jangan gunakan data pasien nyata.
- Jalankan backend, PostgreSQL, learning core, dan aplikasi Flutter dengan versi yang tercatat.
- Siapkan split manifest, dataset card, model/prompt/calibration version, serta korpus yang sama dengan evaluasi.
- Siapkan skenario normal, disagreement, OOD/abstention, dan red-flag override.

## Alur demonstrasi

1. Tunjukkan tujuan penggunaan, batas decision support, dan consent.
2. Isi gejala, onset, durasi, perubahan keluhan, riwayat, obat, hasil pemeriksaan, dan diagnosis awal opsional.
3. Tunjukkan red-flag gate dan prioritas safety override.
4. Koreksi hasil ekstraksi sebelum analisis dilanjutkan.
5. Jalankan blinded pass tanpa diagnosis awal.
6. Tunjukkan active questions dan alasan pemilihan pertanyaan.
7. Jalankan anchored pass serta bandingkan bukti, peringkat, dan `Δd` tanpa menyimpulkan bahwa dokter salah.
8. Tunjukkan prediction set, OOD warning, dan kondisi abstention.
9. Setelah integrasi mobile tersedia, buka second-opinion brief dan telusuri sitasi ke dokumen yang benar-benar diambil.
10. Tutup dengan hasil baseline/ablation, failure taxonomy, hasil negatif, dan batas generalisasi.

## Log reproduksibilitas

| Field | Nilai yang harus diisi saat demo |
| --- | --- |
| Case dan vignette version | `pending` |
| Dataset dan split manifest | `pending` |
| Model dan artefak checksum | `pending` |
| Prompt version | `pending` |
| Calibration version dan alpha | Version: `pending`; alpha: `0.10` |
| Corpus manifest/checksum | `pending` |
| Backend/mobile commit | Diisi manual oleh koordinator |
| Hasil pemeriksaan keselamatan | `pending` |

Demo dianggap siap jika aplikasi berjalan end-to-end, learning pipeline dapat direproduksi, dan full system menunjukkan manfaat terukur terhadap sedikitnya satu baseline tanpa menurunkan metrik keselamatan. Demo bersifat proof-of-concept dan evaluasi pengguna bersifat formatif, bukan clinical trial.
