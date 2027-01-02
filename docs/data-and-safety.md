# Tata kelola data dan keselamatan

## Sumber dan pembagian data

- DDXPlus adalah data pengembangan utama untuk proof-of-concept pada 49 patologi terkait batuk, nyeri tenggorokan, atau gangguan pernapasan. Hasilnya tidak dapat digeneralisasi sebagai keamanan klinis atau performa pada pasien Indonesia. Asumsi pembentukan data dan batas diferensialnya dirinci pada `data/manifests/ddxplus.dataset-card.yaml`.
- Pemisahan train, calibration, dan test dilakukan pada tingkat kasus. Calibration tidak digunakan untuk memilih model akhir; test tidak digunakan untuk pelatihan maupun penyetelan.
- MIMIC-CDM hanya digunakan setelah credentialing PhysioNet dan pemeriksaan lisensi selesai. Evaluasi 2.400 kasus pada appendicitis, cholecystitis, diverticulitis, dan pancreatitis dilaporkan sebagai domain tambahan, tidak digabung dengan klaim performa DDXPlus.
- Vignette lokal berbahasa Indonesia harus sintetis/deidentified. Jumlah akhir dan prosedur review didokumentasikan sesuai ketersediaan reviewer yang kompeten.
- Data Singapura/Malaysia tetap berstatus pendukung untuk konteks atau validasi tambahan. Kenaikan menjadi data utama mensyaratkan akses sah, unit analisis per pasien, variabel, label, lisensi, dan transferability yang sesuai; keberadaan data sintetis tidak otomatis mengubah status tersebut.
- Data agregat tidak diperlakukan sebagai data pelatihan per pasien. Studi Korean Triage and Acuity Scale (KTAS) hanya menjadi pembanding urgensi/triase, bukan ground truth differential diagnosis.

Manifest split dan metadata dataset disimpan di `data/splits` serta `data/manifests`. Isi dataset besar disimpan lokal pada direktori yang diabaikan Git.

## Privasi

- Gunakan data sintetis selama pengembangan dan demo.
- Hapus identitas sebelum pengiriman ke penyedia eksternal dan gunakan koneksi terenkripsi.
- Simpan API key hanya di konfigurasi backend lokal/secret manager; jangan memasukkannya ke Flutter, log, atau Git.
- Audit log harus mencatat kejadian penting tanpa menyalin prompt berisi identitas atau rahasia.
- Tidak ada online learning otomatis dari data pengguna. Feedback profesional hanya untuk evaluasi atau retraining offline setelah persetujuan yang sesuai.
- `QwenCaseExtractor` memanggil `deidentify_intake` sebelum request eksternal. Aturan saat ini menangani email, telepon, NIK, nomor rekam medis, nama/dokter berbasis label, tanggal lahir, dan alamat. Data asli tidak disalin ke prompt, error API, atau log. Pemeriksaan berbasis aturan ini perlu diperluas dan diuji terhadap vignette baru.
- Red-flag exit diproses sebelum extractor sehingga kegagalan LLM tidak menghalangi arahan keselamatan. Codebook dimuat lazy dari learning core dan tidak dikirim bersama identitas asli.

## Hierarki keselamatan

1. Red-flag rules dan emergency override.
2. Validasi input, koreksi ekstraksi, OOD warning, dan abstention.
3. Kalibrasi serta conformal prediction dengan batas distribution shift.
4. Diferensial dan penjelasan berbasis sumber.

### Tanda bahaya

Pengguna wajib menjawab daftar ini sebelum analisis. Satu tanda saja menghentikan telaah dan memunculkan arahan ke IGD.

| Kode | Label di aplikasi | Dasar |
| --- | --- | --- |
| `severe_breathlessness` | Sesak berat | Permenkes 47/2018 Pasal 3 (gangguan pernapasan), NHS *Shortness of breath* |
| `severe_chest_pain` | Nyeri dada hebat atau dada terasa berat | NHS *Shortness of breath* (dada terasa berat, nyeri menjalar ke lengan, punggung, leher, atau rahang) |
| `heavy_blood_cough` | Batuk darah banyak | NHS *Coughing up blood* (lebih dari beberapa bercak atau garis darah) |
| `confusion_or_fainting` | Bingung mendadak atau pingsan | NHS *Shortness of breath* (bingung mendadak), Permenkes 47/2018 Pasal 3 (penurunan kesadaran) |

Sumber: [Permenkes 47/2018](https://keslan.kemkes.go.id/unduhan/fileunduhan_1661490033_323814.pdf), [NHS Shortness of breath](https://www.nhs.uk/symptoms/shortness-of-breath), [NHS Coughing up blood](https://www.nhs.uk/symptoms/coughing-up-blood), dan [layanan 119 Kemenkes](https://www.kemkes.go.id/id/layanan-119-terobosan-baru-layanan-kegawatdaruratan-medik-di-indonesia).

Jawaban **Ya** pada pertanyaan lanjutan yang artinya sama dengan tanda di atas juga menghentikan telaah:

| Kode DDXPlus | Isi pertanyaan | Tanda bahaya |
| --- | --- | --- |
| `E_66` | Sesak atau sulit bernapas secara berarti | `severe_breathlessness` |
| `E_75` | Merasa tercekik | `severe_breathlessness` |
| `E_14` | Nyeri dada walau sedang istirahat | `severe_chest_pain` |
| `E_159` | Kehilangan kesadaran | `confusion_or_fainting` |
| `E_43` | Kehilangan kesadaran disertai kejang | `confusion_or_fainting` |
| `E_39` | Bingung atau disorientasi | `confusion_or_fainting` |

- Pemetaan ini dibuat tim dan sengaja berhati-hati. `E_14` tidak menyebut nyeri yang hebat, tetapi tetap diarahkan ke IGD.
- `E_45` (batuk darah) tidak termasuk karena pertanyaannya tidak menyebut jumlah, sedangkan batuk darah banyak sudah ditanyakan sebelum analisis.

Kedua daftar ini belum lengkap dan belum ditinjau tenaga medis.

Sistem tidak memberikan resep, dosis, instruksi menghentikan pengobatan, atau keputusan klinis mandiri. Ketidaksepakatan dua lintasan adalah alasan untuk klarifikasi atau abstention, bukan klaim bahwa diagnosis awal salah.

## Korpus pengetahuan

Setiap dokumen RAG harus memiliki sumber resmi, versi/tanggal, lisensi atau izin penggunaan, checksum, dan status review. Loader hanya menerima sumber `approved` yang mencantumkan reviewer dan checksum dokumen yang cocok; path dokumen dibatasi ke direktori korpus lokal. Bekukan manifest korpus beserta konfigurasi chunking/retrieval selama evaluasi dan gunakan versi baru untuk setiap perubahan. Sitasi laporan hanya boleh merujuk excerpt yang benar-benar diambil oleh retrieval. Query tanpa kecocokan menghasilkan evidence kosong dan tidak boleh diisi sitasi arbitrer. Kandidat hasil ingestion tetap `pending`; izin unduh, atribusi, dan checksum tidak dianggap sebagai approval klinis.

## Laporan grounded

- Qwen hanya menghasilkan draft `schema_version` dan `sections`. Provenance, versi korpus, checksum, provider request ID, dan disclaimer dibentuk oleh aplikasi.
- Setiap `source_id`, `chunk_id`, dan excerpt wajib cocok dengan retrieval aktual serta korpus aktif. Kegagalan validasi menghentikan penyampaian report.
- Isi case diperlakukan sebagai data, bukan instruksi prompt. Generator tidak boleh menimpa red-flag override atau abstention.
- Jika evidence kosong, model diarahkan untuk membatasi penjelasan melalui bagian `uncertainty`; sitasi tidak boleh dibuat-buat.
- Validasi referensi sitasi tidak membuktikan bahwa setiap kalimat setia pada sumber. Pemeriksaan semantik dan failure taxonomy dilakukan pada AI-5f. Skor `evidence_faithfulness` hanya dihitung dari `FaithfulnessReview` yang mencatat reviewer, jumlah claim, dan supported claims; tanpa review, hasilnya `null`.
- Generator bukan mekanisme de-identifikasi mandiri. `CaseReportService` memanggil `deidentify_intake` sebelum retrieval dan generasi pada alur case. Analisis dan red-flag gate diselesaikan sebelum generator dipanggil.
