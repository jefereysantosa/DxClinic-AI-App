# Knowledge base

Korpus RAG hanya berisi pedoman resmi yang dikurasi, memiliki izin penggunaan, dan dapat ditelusuri versinya. Korpus bukan sumber probabilitas diagnosis otomatis.

- `corpus/`: dokumen UTF-8 `.txt` atau `.md` yang telah dikurasi; diabaikan Git.
- `manifests/`: metadata sumber, versi, lisensi, checksum, konfigurasi retrieval, dan status review; dapat dilacak Git.

Setiap manifest mencatat `source_id`, judul, penerbit, URL, versi sumber, tanggal publikasi/pembaruan, tanggal akses, versi korpus, lisensi/izin, checksum SHA-256, bahasa, dan reviewer. Loader menolak sumber yang belum `approved`, tidak memiliki reviewer, checksum tidak cocok, atau path keluar dari `corpus/`. `path` pada manifest bersifat relatif terhadap `knowledge_base/corpus/`.

## Menyiapkan korpus

1. Salin `manifests/corpus-template.yaml` ke manifest baru dan lengkapi seluruh nilai template.
2. Simpan teks sumber resmi yang telah dikurasi dan diizinkan pada `corpus/`. Simpan referensi dan checksum saja jika izin tidak memungkinkan penyimpanan dokumen.
3. Hitung checksum file mentah, misalnya dengan Git Bash:

   ```bash
   sha256sum knowledge_base/corpus/nama-file.txt
   ```

4. Cantumkan reviewer dan ubah `review_status` menjadi `approved` setelah review sumber benar-benar dilakukan.
5. Validasi seluruh sumber, checksum, konfigurasi, dan chunking:

   ```bash
   dxclinic-corpus --manifest knowledge_base/manifests/corpus.yaml validate
   ```

6. Uji retrieval lokal tanpa API key:

   ```bash
   dxclinic-corpus --manifest knowledge_base/manifests/corpus.yaml query --query "istilah pencarian" --top-k 5 --min-score 0.1
   ```

Chunk dibuat deterministik berdasarkan batas kata dengan ukuran dan overlap dari manifest. Offset chunk mengacu pada teks setelah normalisasi baris menjadi LF. Retrieval menggunakan TF-IDF dan cosine similarity; hasil dengan skor nol tidak dikembalikan sebagai sitasi. Setiap evidence memuat metadata sumber, `chunk_id`, excerpt yang benar-benar diambil, dan skor.

## Pembekuan evaluasi

Sebelum evaluasi, buat versi manifest baru, naikkan `corpus_version`, lalu tetapkan `status: frozen` dan `frozen_for_evaluation: true`. Validasi mode frozen dengan:

```bash
dxclinic-corpus --manifest knowledge_base/manifests/corpus-frozen.yaml --require-frozen validate
```

Hash manifest menjadi checksum pada `ArtifactVersion` korpus dan mengikat metadata sumber, checksum dokumen, chunking, serta parameter retrieval. Perubahan setelah pembekuan memerlukan versi korpus baru dan pencatatan post-hoc.

Jangan menyalin dokumen berhak cipta atau korpus berbayar ke repository tanpa izin. Retrieval saat ini tersedia sebagai modul lokal dan belum dihubungkan ke alur case atau generasi laporan.
