# Kontrak REST API v1

Semua request dan response menggunakan JSON kecuali unggahan pemeriksaan yang kontraknya ditetapkan kemudian. Field waktu memakai ISO 8601 UTC, ID memakai UUID, dan error machine-readable menggunakan kode stabil.

## Format error

```json
{ "error": { "code": "CASE_NOT_FOUND", "message": "Kasus tidak ditemukan." } }
```

| Status | `code` | Arti |
| --- | --- | --- |
| `404` | `CASE_NOT_FOUND` | `case_id` tidak ada di server |
| `404` | `QUESTION_NOT_FOUND` | `question_id` tidak ada pada kasus ini |
| `409` | `INVALID_STATE` | Langkah dipanggil di luar urutannya |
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

### `PATCH /api/v1/cases/{case_id}/intake`

Menyimpan keluhan, riwayat, diagnosis awal, dan hasil pemeriksaan tanda bahaya. Kiriman terbaru menggantikan isian sebelumnya, jadi semua field dikirim setiap kali.

Request:

```json
{
  "age": 45,
  "sex": "male",
  "story": "Batuk sudah tiga minggu dan berat badan turun.",
  "medical_history": null,
  "medications": "Obat batuk",
  "exam_results": null,
  "initial_diagnosis": "Bronkitis",
  "initial_diagnosis_when": "2 minggu lalu",
  "red_flags": []
}
```

- Wajib: `age` (0-120), `sex` (`male` atau `female`), `story` (maksimal 5.000 karakter), dan `red_flags`.
- Boleh `null`: field lainnya. `initial_diagnosis` maksimal 150 karakter, `initial_diagnosis_when` 100, sisanya 1.000. Teks kosong dikirim sebagai `null`.
- Lama keluhan tidak dikirim terpisah, karena diambil dari `story` pada tahap ekstraksi.
- `red_flags` berisi nol atau lebih dari `severe_breathlessness`, `severe_chest_pain`, `heavy_blood_cough`, dan `confusion_or_fainting`. Array kosong berarti pengguna menyatakan tidak ada tanda bahaya. Sumbernya ada di [`data-and-safety.md`](data-and-safety.md#tanda-bahaya).

Status setelah disimpan:

- `safety_exit` bila `red_flags` berisi. Telaah berhenti dan aplikasi mengarahkan pengguna ke IGD.
- `review` bila `red_flags` kosong.
- Pengguna yang salah pilih boleh mengirim ulang isian yang benar, sehingga `safety_exit` dapat kembali menjadi `review`.

Aplikasi menampilkan arahan IGD tanpa menunggu response ini, supaya arahan tetap muncul saat server tidak terjangkau.

Response `200`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "review",
  "findings": [
    { "feature_code": "E_201", "label": "Batuk", "value": "yes", "duration": "3 minggu" },
    { "feature_code": "E_91", "label": "Demam", "value": "no", "duration": null }
  ]
}
```

- `findings` kosong bila status `safety_exit`.
- `feature_code` memakai kode evidence DDXPlus. `duration` `null` berarti lamanya belum disebut.
- **Sementara `findings` adalah data contoh yang tidak membaca `story`.** Ekstraksi LLM menggantikannya saat gateway siap.

### `PUT /api/v1/cases/{case_id}/extraction`

Menyimpan gejala yang sudah diperiksa pengguna. Daftar ini menggantikan daftar sebelumnya, dan hanya daftar inilah yang boleh dianalisis.

Request:

```json
{
  "findings": [
    { "feature_code": "E_201", "label": "Batuk", "value": "yes", "duration": "3 minggu" },
    { "feature_code": "E_91", "label": "Demam", "value": "no", "duration": null }
  ]
}
```

Isi 1 sampai 100 gejala, dan setiap `feature_code` hanya boleh muncul sekali.

Response `200`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "analysis"
}
```

Response `409` bila keluhan belum dikirim atau kasus berhenti karena tanda bahaya.

### `POST /api/v1/cases/{case_id}/questions/next`

Mengambil satu pertanyaan lanjutan. Tanpa body. Pertanyaan yang belum dijawab dikirim ulang, jadi aman dipanggil lagi setelah koneksi putus.

Response `200`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "question",
  "question": {
    "question_id": "c34d1f3a-52f0-4e0c-8a53-0f7a3f1f9b20",
    "order_no": 1,
    "feature_code": "E_50",
    "text": "Apakah Anda berkeringat jauh lebih banyak dari biasanya?"
  }
}
```

- Bila pertanyaan sudah cukup, `question` berisi `null` dan status menjadi `analysis`.
- Response `409` bila gejala belum dikonfirmasi.
- Mengirim ulang keluhan atau gejala menghapus pertanyaan dan jawaban sebelumnya.
- **Sementara pertanyaannya adalah tiga contoh berurutan.** Active learning menggantikannya, dengan batas lima pertanyaan sesuai `ai/configs/models/dual_pass_active.yaml`. Saat itu jawaban yang menunjukkan tanda bahaya juga harus mengubah status menjadi `safety_exit`.

### `POST /api/v1/cases/{case_id}/questions/{question_id}/answer`

Menyimpan jawaban `yes`, `no`, atau `unknown`. Jawaban yang dikirim ulang menggantikan jawaban sebelumnya.

Request:

```json
{ "answer": "yes" }
```

Response `200`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "question"
}
```

### `POST /api/v1/cases/{case_id}/analysis-runs`

Menjalankan analisis akhir setelah pertanyaan selesai. Tanpa body, dan aman dipanggil ulang.

Response `201`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "done",
  "differentials": [
    {
      "disease": "Tuberkulosis",
      "score": 0.46,
      "evidence_for": ["Batuk 3 minggu", "Berat badan turun"],
      "evidence_against": ["Tidak demam"]
    }
  ],
  "reflection": [{ "disease": "Tuberkulosis", "blinded": 0.46, "anchored": 0.35 }],
  "provenance": { "model_version": "sample" }
}
```

- `differentials` urut dari skor tertinggi. Skor adalah skor model, bukan peluang pengguna sakit.
- `reflection` membandingkan skor tanpa diagnosis awal (`blinded`) dan dengan diagnosis awal (`anchored`). Isinya `null` bila tidak ada diagnosis awal.
- Status `abstained` berarti sistem tidak cukup yakin. `differentials` kosong dan `reflection` `null`.
- Response `409` bila pertanyaan lanjutan belum selesai.
- **Sementara hasilnya contoh (`model_version` berisi `sample`).** Skornya tetap, diagnosis awal yang cocok diberi bobot dua kali, dan sistem ragu bila gejala yang ada kurang dari dua. Bukti diambil dari gejala dan jawaban yang dikonfirmasi pengguna. Ronde awal sebelum pertanyaan, `uncertainty`, dan ronde yang tersimpan ditambahkan bersama model.

## Kontrak yang direncanakan

Endpoint berikut adalah arah integrasi untuk pembagian kerja; implementasinya belum tersedia.

| Method dan path | Tujuan |
| --- | --- |
| `GET /api/v1/cases/{case_id}` | Membaca status alur dan data kasus yang diizinkan |
| `GET /api/v1/cases/{case_id}/analysis-runs/{run_id}` | Membaca diferensial, bukti pendukung/penentang, delta skor, dan status gate |
| `GET /api/v1/cases/{case_id}/second-opinion-brief` | Mengambil laporan berbasis hasil dan sumber yang dapat ditelusuri |

## Prinsip response analisis

Response analisis perlu menyediakan struktur berikut ketika fitur diimplementasikan:

- `differentials`: kandidat, probabilitas ternormalisasi, peringkat, bukti pendukung, dan bukti penentang.
- `reflection`: hasil blinded/anchored, delta skor, dan indikasi disagreement.
- `uncertainty`: objek yang berisi `prediction_set` (`labels`, `size`, `alpha`, `threshold`), `ood` (`score`, `threshold`, `status`), `abstained`, `reason`, `model_version`, dan `calibration_version`. Nilai `reason` yang didukung oleh fondasi learning core adalah `out_of_distribution`, `empty_prediction_set`, dan `prediction_set_too_large`. Status OOD menggunakan `in_distribution` atau `out_of_distribution`. Objek OOD juga dapat membawa `model_version` dan `calibration_version` dari detector. Jika OOD dan empty prediction set terjadi bersamaan, `reason` yang diprioritaskan adalah `out_of_distribution`.
- `safety`: red-flag status serta tindakan sistem; safety override tidak boleh ditimpa narasi LLM.
- `provenance`: versi model, prompt, kalibrasi, korpus, dan sitasi sumber yang benar-benar diambil.
- `disclaimer`: batas decision support dan anjuran penilaian profesional.

Jangan mengembalikan API key, prompt rahasia, identitas yang tidak diperlukan, atau data kasus lain. Kontrak request/response detail dan aturan error harus disetujui bersama sebelum endpoint masing-masing diimplementasikan.
