# Data DxClinic

Direktori ini menyimpan data lokal dan metadata eksperimen. Jangan memasukkan data pasien nyata, dataset berlisensi, atau file unduhan besar ke Git.

## Struktur

| Direktori | Isi | Status Git |
| --- | --- | --- |
| `raw/` | Unduhan sumber yang belum diubah | Diabaikan |
| `interim/` | Hasil pembersihan sementara dan cache | Diabaikan |
| `processed/` | Fitur atau batch siap latih | Diabaikan |
| `manifests/` | Dataset card, lisensi, checksum, dan lineage | Dapat dilacak |
| `splits/` | Manifest partisi, checksum sumber, peran split, dan aturan case ID | Dapat dilacak jika aman |
| `vignettes/` | Vignette lokal sintetis/deidentified | Dapat dilacak setelah review |

Simpan data mentah sebagai read-only dan turunkan data interim/processed melalui pipeline yang dapat direproduksi. Split manifest harus menyebut versi dataset, unit pemisahan, seed, dan waktu pembuatan. Calibration tidak dipakai untuk seleksi model akhir; test tidak dipakai untuk pelatihan atau penyetelan.

DDXPlus dibatasi pada interpretasi proof-of-concept 49 patologi. Rilis English v2 tersedia dengan lisensi CC BY 4.0; sumber, checksum, dan atribusi tercatat pada `manifests/ddxplus.dataset-card.yaml` serta `manifests/ddxplus.inventory.json`. Gunakan `dxclinic-data download`, `inventory`, dan `prepare` dari root repository untuk mengulang pipeline. MIMIC-CDM memerlukan credentialing dan pemeriksaan lisensi sebelum diunduh. Lihat `../docs/data-and-safety.md` untuk aturan lengkap.

## Draft vignette turunan

`dxclinic-data vignettes` menyusun narasi `derived_synthetic` dari field terstruktur DDXPlus train dengan seed tetap. Perintah default:

```bash
dxclinic-data vignettes --sample-count 8
```

Draft ditulis ke `artifacts/vignettes/ddxplus-derived-development-v1.yaml` dan diabaikan Git. Manifest menyimpan case/row sumber, checksum train dan metadata, confirmed findings, serta field yang tidak diinferensikan. Pathology dan diferensial tidak dimasukkan ke narasi. Status awal selalu `pending` dengan `reviewer=null`; draft belum boleh diperlakukan sebagai vignette reviewed. Setelah review manual, data yang disetujui baru dapat dicatat pada `data/vignettes` melalui tahap tersendiri.

Buat review pack per case dengan:

```bash
dxclinic-data vignette-review-pack
```

Reviewer mengisi `decision` (`approved`/`rejected`), `reviewer`, `reviewed_at`, serta opsional `reviewed_content`, `confirmed_finding_codes`, dan `notes` pada `artifacts/vignettes/ddxplus-derived-development-v1.review.yaml`. Reviewer dapat mengoreksi redaksi atau mengurangi kode, tetapi tidak dapat menambah kode di luar kasus sumber. Setelah seluruh keputusan terisi:

```bash
dxclinic-data apply-vignette-review \
  --reviews artifacts/vignettes/ddxplus-derived-development-v1.review.yaml
```

Apply-tool memvalidasi checksum draft, keputusan lengkap, reviewer, dan kode sumber. Hanya case approved yang ditulis ke `data/vignettes/ddxplus-derived-development-v1.yaml`; rejected case dan seluruh lineage tetap dicatat. Review pack aktual telah dibuat dan kedelapan keputusan masih pending, sehingga belum ada vignette reviewed.
