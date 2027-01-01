# Alur kerja dan koordinasi tim

## Pembagian tugas

Pembagian ini menggantikan pembagian awal di proposal dan dapat disesuaikan oleh koordinator tanpa menganggap timeline empat minggu sebagai jadwal kaku.

| Anggota | Fokus |
| --- | --- |
| Jeferey | Koordinasi, AI, evaluasi, dan konsolidasi |
| Hans | Frontend dan backend: aplikasi Flutter, API, dan integrasi |
| Flabianos (Jason) | Database: penyimpanan data dan migrasi |
| Vallerian (Davyne) | Docker: database dan backend berjalan bersama |
| Semua | Literatur, korpus, dan validasi sumber |

Setiap anggota harus bisa menjelaskan seluruh sistem, bukan hanya bagiannya.

## Checklist

Keadaan diperbarui 2 Januari 2027. Centang tugas pada commit yang menyelesaikannya.

### Hans

- [x] Semua layar utama, dari persetujuan sampai ringkasan PDF
- [x] API untuk semua layar tersebut
- [x] Arahan IGD dari daftar tanda bahaya dan dari pertanyaan lanjutan
- [ ] Layar Hasil memakai model asli (menunggu file model)
- [ ] Periksa temuan dan Pertanyaan memakai AI asli (LLM ekstraksi tersedia; pemilih pertanyaan belum terhubung)
- [ ] Tombol "Lanjutkan yang lalu" (menunggu database)

### Jeferey

- [x] Pengolahan dataset dan model baseline
- [x] Dual-pass dengan dan tanpa diagnosis awal
- [x] Abstention saat data meragukan
- [x] Integrasi model ke endpoint analisis
- [ ] Bagikan tiga file model di luar Git
- [x] LLM yang mengubah cerita menjadi gejala (`case-extraction-v1`, de-identifikasi, dan integration tests)
- [ ] Sambungkan pemilih pertanyaan ke backend (algoritma sudah ada)
- [x] Retrieval lokal, validasi sitasi, dan grounded report generator internal
- [x] Integrasi grounded report ke endpoint brief case (AI-5e2)
- [x] Full HTTP pipeline, OpenAPI, privacy, dan error regression tests (AI-5e3)
- [x] Harness dan runner evaluasi RAG dengan failure taxonomy (AI-5f1–AI-5f2)
- [ ] RAG dan sitasi pedoman pada alur case (menunggu korpus medis resmi yang direview)
- [ ] Evaluasi akhir pada test set

### Flabianos (Jason)

- [x] Tabel `cases`, `findings`, `questions`, dan migrasinya
- [ ] `services/cases.py` menyimpan ke PostgreSQL
- [ ] Endpoint `GET /api/v1/cases/{case_id}` untuk membuka kasus lama
- [ ] Tes bahwa data tetap ada setelah backend dimatikan

### Vallerian (Davyne)

- [ ] Clone repository dan jalankan aplikasi
- [ ] Jalankan database dan backend bersama lewat Docker Compose
- [ ] Migrasi berjalan otomatis saat Docker menyala
- [ ] Tulis langkahnya di README dan uji di laptop anggota lain

Agar tidak bentrok di `main`, `services/cases.py` dikerjakan Jason dan `infra/` dikerjakan Vallerian.

### Belum ada penanggung jawab

- [ ] Kumpulkan pedoman medis resmi untuk RAG
- [ ] Buat contoh kasus pasien untuk demo di `data/vignettes`
- [ ] Latihan demo

## Urutan kerja lintas komponen

1. Sepakati dataset card, wireframe, kontrak API, dan protokol evaluasi.
2. Bangun preprocessing, baseline, layar utama, serta koneksi API/database pada kontrak yang sama.
3. Integrasikan dual-pass, active questions, conformal/OOD gate, RAG, dan laporan.
4. Jalankan evaluasi, ablation, red-flag testing, usability check, perbaikan, dan persiapan demo.

Milestone dapat digeser berdasarkan hasil dan kendala. Perubahan scope platform, penyakit, atau model menunggu kebutuhan inti serta evaluasi awal.

## Titik sinkronisasi

- **Kontrak:** mobile dan backend menyepakati schema serta error sebelum integrasi.
- **Model:** AI menyerahkan versi artefak, parameter, prompt, kalibrasi, dan korpus kepada backend.
- **Data:** setiap perubahan split atau vignette dicatat pada manifest dan diinformasikan kepada evaluator.
- **Keselamatan:** perubahan red-flag, OOD, atau abstention wajib disampaikan ke seluruh tim.
- **Demo:** hanya gunakan kasus sintetis/deidentified dan versi model yang dapat direproduksi.

Koordinator melakukan commit dan push manual setelah meninjau perubahan serta hasil verifikasi.
