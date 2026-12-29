# Alur kerja dan koordinasi tim

## Pembagian tugas

Pembagian ini menggantikan pembagian awal di proposal dan dapat disesuaikan oleh koordinator tanpa menganggap timeline empat minggu sebagai jadwal kaku.

| Anggota | Fokus |
| --- | --- |
| Jeferey | Koordinasi, AI, evaluasi, dan konsolidasi |
| Hans | Frontend dan backend: aplikasi Flutter, API, dan integrasi |
| Vallerian | Membantu frontend |
| Flabianos (Jason) | Membantu backend: database dan migrasi |
| Semua | Literatur, korpus, dan validasi sumber |

Setiap anggota harus bisa menjelaskan seluruh sistem, bukan hanya bagiannya.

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
