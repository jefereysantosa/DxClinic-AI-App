# Knowledge base

Korpus RAG hanya berisi pedoman resmi yang dikurasi, memiliki izin penggunaan, dan dapat ditelusuri versinya. Korpus bukan sumber probabilitas diagnosis otomatis.

- `corpus/`: dokumen lokal yang diambil dari sumber; diabaikan Git.
- `manifests/`: metadata sumber, versi, lisensi, checksum, dan status review; dapat dilacak Git.

Setiap manifest minimal mencatat `source_id`, judul, penerbit, URL, tanggal publikasi/pembaruan, tanggal akses, versi korpus, lisensi/izin, checksum, bahasa, dan reviewer. Bekukan manifest selama evaluasi. Laporan hanya boleh mengutip dokumen yang benar-benar diambil oleh retrieval.

Jangan menyalin dokumen berhak cipta atau korpus berbayar ke repository tanpa izin. Simpan referensi dan checksum pada manifest sebagai gantinya.
