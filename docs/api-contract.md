# Kontrak REST API v1

Semua request dan response menggunakan JSON kecuali unggahan pemeriksaan yang kontraknya ditetapkan kemudian. Field waktu memakai ISO 8601 UTC, ID memakai UUID, dan error machine-readable menggunakan kode stabil.

## Endpoint yang sudah tersedia

### `GET /api/v1/health`

Response `200`:

```json
{
  "status": "ok",
  "service": "DxClinic API",
  "version": "0.1.0"
}
```

## Kontrak yang direncanakan

Endpoint berikut adalah arah integrasi untuk pembagian kerja; implementasinya belum tersedia.

| Method dan path | Tujuan |
| --- | --- |
| `POST /api/v1/cases` | Membuat kasus setelah tujuan dan consent dicatat |
| `GET /api/v1/cases/{case_id}` | Membaca status alur dan data kasus yang diizinkan |
| `PATCH /api/v1/cases/{case_id}/intake` | Memperbarui gejala, onset, durasi, riwayat, obat, pemeriksaan, dan diagnosis awal opsional |
| `PUT /api/v1/cases/{case_id}/extraction` | Mengonfirmasi atau mengoreksi hasil ekstraksi sebelum analisis |
| `POST /api/v1/cases/{case_id}/analysis-runs` | Menjalankan mode `blinded`, `anchored`, atau `full` dengan versi yang tercatat |
| `GET /api/v1/cases/{case_id}/analysis-runs/{run_id}` | Membaca diferensial, bukti pendukung/penentang, delta skor, dan status gate |
| `POST /api/v1/cases/{case_id}/questions/next` | Memilih pertanyaan berikutnya berdasarkan information gain, disagreement, red-flag relevance, dan cost |
| `POST /api/v1/cases/{case_id}/questions/{question_id}/answer` | Menyimpan jawaban dan memperbarui state kasus secara sekuensial |
| `GET /api/v1/cases/{case_id}/second-opinion-brief` | Mengambil laporan berbasis hasil dan sumber yang dapat ditelusuri |

## Prinsip response analisis

Response analisis perlu menyediakan struktur berikut ketika fitur diimplementasikan:

- `differentials`: kandidat, probabilitas ternormalisasi, peringkat, bukti pendukung, dan bukti penentang.
- `reflection`: hasil blinded/anchored, delta skor, dan indikasi disagreement.
- `uncertainty`: prediction set, alpha, OOD warning, alasan abstention, dan versi kalibrasi.
- `safety`: red-flag status serta tindakan sistem; safety override tidak boleh ditimpa narasi LLM.
- `provenance`: versi model, prompt, kalibrasi, korpus, dan sitasi sumber yang benar-benar diambil.
- `disclaimer`: batas decision support dan anjuran penilaian profesional.

Jangan mengembalikan API key, prompt rahasia, identitas yang tidak diperlukan, atau data kasus lain. Kontrak request/response detail dan aturan error harus disetujui bersama sebelum endpoint masing-masing diimplementasikan.
