# Data DxClinic

Direktori ini menyimpan data lokal dan metadata eksperimen. Jangan memasukkan data pasien nyata, dataset berlisensi, atau file unduhan besar ke Git.

## Struktur

| Direktori | Isi | Status Git |
| --- | --- | --- |
| `raw/` | Unduhan sumber yang belum diubah | Diabaikan |
| `interim/` | Hasil pembersihan sementara dan cache | Diabaikan |
| `processed/` | Fitur atau batch siap latih | Diabaikan |
| `manifests/` | Dataset card, lisensi, checksum, dan lineage | Dapat dilacak |
| `splits/` | Daftar ID train/calibration/test pada tingkat kasus | Dapat dilacak jika aman |
| `vignettes/` | Vignette lokal sintetis/deidentified | Dapat dilacak setelah review |

Simpan data mentah sebagai read-only dan turunkan data interim/processed melalui pipeline yang dapat direproduksi. Split manifest harus menyebut versi dataset, unit pemisahan, seed, dan waktu pembuatan. Calibration tidak dipakai untuk seleksi model akhir; test tidak dipakai untuk pelatihan atau penyetelan.

DDXPlus dibatasi pada interpretasi proof-of-concept 49 patologi. MIMIC-CDM memerlukan credentialing dan pemeriksaan lisensi sebelum diunduh. Lihat `../docs/data-and-safety.md` untuk aturan lengkap.
