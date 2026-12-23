# Alur kerja dan koordinasi tim

## Pembagian awal

Pembagian ini mengikuti proposal dan dapat disesuaikan oleh koordinator tanpa menganggap timeline empat minggu sebagai jadwal kaku.

| Anggota | Fokus awal |
| --- | --- |
| Jeferey | Koordinasi, desain AI, baseline, learning, evaluasi, dan konsolidasi |
| Flabianos | Wireframe, Flutter, alur intake–verifikasi, dan tampilan hasil |
| Vallerian | Data inventory, API/database, dan integrasi backend |
| Hans | Literatur, korpus, vignette, dan validasi sumber |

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
