# Kontrak REST API v1

Semua request dan response menggunakan JSON kecuali unggahan pemeriksaan yang kontraknya ditetapkan kemudian. Field waktu memakai ISO 8601 UTC, ID memakai UUID, dan error machine-readable menggunakan kode stabil.

## Format error

```json
{ "error": { "code": "CASE_NOT_FOUND", "message": "Kasus tidak ditemukan." } }
```

| Status | `code` | Arti |
| --- | --- | --- |
| `404` | `CASE_NOT_FOUND` | `case_id` tidak ada di server |
| `422` | `VALIDATION_ERROR` | Isian kurang atau tidak sesuai. `message` hanya menyebut nama field, bukan isinya |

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

### `POST /api/v1/cases`

Membuat kasus setelah pengguna menyetujui penggunaan DxClinic. `consent` harus `true`.

Request:

```json
{ "consent": true }
```

Response `201`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "intake"
}
```

Tanpa persetujuan, response `422`. Kasus sementara disimpan di memori server dan hilang saat server berhenti.

## Kontrak yang direncanakan

Endpoint berikut adalah arah integrasi untuk pembagian kerja; implementasinya belum tersedia.

| Method dan path | Tujuan |
| --- | --- |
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
