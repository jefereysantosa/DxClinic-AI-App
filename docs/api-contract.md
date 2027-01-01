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
| `502` | `LLM_INVALID_OUTPUT` | Respons atau structured output model tidak valid |
| `502` | `GROUNDING_VALIDATION_FAILED` | Sitasi tidak cocok dengan retrieval aktual |
| `503` | `LLM_UNAVAILABLE` | Ekstraksi AI/provider belum tersedia |
| `503` | `CORPUS_UNAVAILABLE` | Manifest/dokumen korpus belum tersedia atau tidak valid |
| `503` | `MODEL_UNAVAILABLE` | Artefak model atau codebook belum tersedia |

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
- `findings` dihasilkan `QwenCaseExtractor` setelah field teks dideidentifikasi. Prompt `case-extraction-v1` hanya boleh memakai codebook evidence dari learning core. Nilai `unknown` tidak diubah menjadi `yes/no`; pengguna tetap memeriksa dan mengoreksi hasil sebelum analisis.
- Red-flag exit tidak memanggil extractor. Kegagalan provider menghasilkan `503 LLM_UNAVAILABLE`, sedangkan output yang tidak dapat divalidasi menghasilkan `502 LLM_INVALID_OUTPUT`. Tidak ada fallback ke data contoh.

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
    "text": "Apakah Anda berkeringat jauh lebih banyak dari biasanya?",
    "red_flag": false
  }
}
```

- Bila pertanyaan sudah cukup, `question` berisi `null` dan status menjadi `analysis`.
- `red_flag` `true` berarti jawaban `yes` adalah tanda bahaya. Aplikasi langsung mengarahkan ke IGD tanpa menunggu server. Daftarnya ada di `docs/data-and-safety.md`.
- Response `409` bila gejala belum dikonfirmasi atau status `safety_exit`.
- Mengirim ulang keluhan atau gejala menghapus pertanyaan dan jawaban sebelumnya.
- **Sementara pertanyaannya adalah tiga contoh berurutan.** Active learning menggantikannya, dengan batas lima pertanyaan sesuai `ai/configs/models/dual_pass_active.yaml`.

### `POST /api/v1/cases/{case_id}/questions/{question_id}/answer`

Menyimpan jawaban `yes`, `no`, atau `unknown`. Jawaban yang dikirim ulang menggantikan jawaban sebelumnya.

Bila pertanyaannya `red_flag` dan jawabannya `yes`, status menjadi `safety_exit` dan telaah berhenti. Mengirim ulang jawaban yang benar mengembalikan status menjadi `question`.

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
      "disease": "URTI",
      "score": 0.9999999999997868,
      "evidence_for": ["Do you have a cough?"],
      "evidence_against": []
    }
  ],
  "reflection": [
    {
      "disease": "URTI",
      "blinded": 0.9999999999997868,
      "anchored": 0.9999999999999986,
      "delta": 2.1171953079601735e-13
    }
  ],
  "uncertainty": {
    "prediction_set": {
      "labels": ["URTI"],
      "size": 1,
      "alpha": 0.1,
      "threshold": 9.551079926950479e-10
    },
    "ood": {
      "score": 0.6420635536856906,
      "threshold": 1.3264349938163897,
      "status": "in_distribution",
      "model_version": "naive-bayes-v1",
      "calibration_version": "ood-v1"
    },
    "abstained": false,
    "reason": null,
    "model_version": "naive-bayes-v1",
    "calibration_version": "uncertainty-v1"
  },
  "provenance": { "model_version": "naive-bayes-v1" }
}
```

- `differentials` urut dari probabilitas model tertinggi. Skor adalah probabilitas dari baseline learning core, bukan probabilitas klinis pengguna sakit.
- `reflection` membandingkan probabilitas tanpa diagnosis awal (`blinded`) dan dengan diagnosis awal (`anchored`), serta `delta = anchored − blinded`. Isinya `null` bila diagnosis awal tidak tersedia atau tidak dapat dipetakan ke label DDXPlus.
- `uncertainty` berisi prediction set, OOD score/status, abstention, alasan, dan model/calibration version. `evidence_against` tetap kosong sampai aturan kontradiksi terkurasi tersedia.
- Status `abstained` berarti gate menahan analisis. `differentials` kosong dan `reflection` `null`, tetapi `uncertainty` tetap memuat alasan abstention.
- Response `409` bila pertanyaan lanjutan belum selesai dan `503 MODEL_UNAVAILABLE` bila artefak model tidak tersedia atau tidak valid.
- Implementasi menggunakan learning core dari `dxclinic_ai`; skor dan abstention contoh hanya digunakan sebagai stub pada test lama, bukan jalur produksi.

### `GET /api/v1/cases/{case_id}/second-opinion-brief`

Mengambil isi ringkasan untuk dokter setelah pertanyaan selesai, juga saat sistem ragu (`abstained`).

Response `200`:

```json
{
  "case_id": "7f9c2f0e-6a0b-4c53-9d0a-2f1f5f0c7a11",
  "status": "done",
  "intake": { "age": 45, "sex": "male", "story": "Batuk tiga minggu", "initial_diagnosis": "Bronkitis" },
  "findings": [{ "feature_code": "E_201", "label": "Batuk", "value": "yes", "duration": "3 minggu" }],
  "answers": [{ "text": "Apakah Anda merokok?", "answer": "no" }],
  "analysis": { "differentials": [], "reflection": null, "uncertainty": null, "provenance": { "model_version": "naive-bayes-v1" } },
  "grounded_report_status": "not_configured",
  "grounded_report": null
}
```

- `intake` berisi semua field dari `PATCH /intake`, dan `analysis` sama dengan response `analysis-runs`. Contoh di atas dipersingkat.
- Analisis dihitung ulang dari data yang sama, jadi error-nya mengikuti `analysis-runs` (`409`, `422`, dan `503`).
- AI-5e2 menambahkan `GroundedSecondOpinionBrief` sebagai perluasan response lama. `grounded_report_status=not_configured` dan `grounded_report=null` digunakan bila `DXCLINIC_CORPUS_MANIFEST_PATH` kosong. Setelah korpus dikonfigurasi dan report berhasil divalidasi, status menjadi `ready` dan field memuat kontrak di bawah.
- Kegagalan korpus menghasilkan `503 CORPUS_UNAVAILABLE`; kegagalan validasi sitasi menghasilkan `502 GROUNDING_VALIDATION_FAILED`; kegagalan Qwen mengikuti `LLM_UNAVAILABLE` atau `LLM_INVALID_OUTPUT`.

#### Kontrak grounded report AI-5d–AI-5e

`backend/app/schemas/report.py` menyediakan `GroundedSecondOpinionReport` yang digunakan sebagai `grounded_report` opsional pada brief case. Field `case_id`, `status`, `intake`, `findings`, `answers`, dan `analysis` tetap tersedia.

```json
{
  "schema_version": "1.0",
  "sections": [
    {
      "kind": "evidence_explanation",
      "content": "Penjelasan yang merujuk pada evidence aktual.",
      "citations": [
        {
          "source_id": "source-1",
          "chunk_id": "source-1:chunk-0001",
          "excerpt": "Excerpt yang benar-benar diambil."
        }
      ]
    }
  ],
  "provenance": {
    "model_version": "qwen4-35b-a3b",
    "prompt_version": "grounded-report-v1",
    "corpus_version": "corpus-v1",
    "corpus_sha256": "<64 karakter hex lowercase>",
    "calibration_version": "uncertainty-v1"
  },
  "disclaimer": "Ringkasan ini merupakan pendamping telaah untuk konsultasi atau second opinion, bukan diagnosis final atau pengganti penilaian tenaga medis. Jangan memulai, menghentikan, atau mengubah pengobatan tanpa berkonsultasi dengan tenaga medis."
}
```

- `kind` mendukung `case_summary`, `evidence_explanation`, `initial_diagnosis_review`, `discussion_points`, `uncertainty`, dan `safety`.
- `evidence_explanation` wajib memiliki sitasi. Satu chunk hanya boleh muncul sekali per bagian, tetapi dapat digunakan kembali pada bagian lain.
- Disclaimer bersifat tetap dan perubahan oleh generator ditolak.
- `corpus_sha256` menghubungkan laporan dengan manifest korpus yang digunakan.
- Field asing ditolak. `validate_report_grounding` di `backend/app/services/report_grounding.py` mencocokkan `source_id`, `chunk_id`, dan excerpt dengan hasil retrieval aktual serta memverifikasi versi/checksum korpus. Evidence yang diambil tetapi tidak dikutip diperbolehkan. Validasi ini membuktikan referensi sitasi, bukan kesetiaan makna setiap klaim; evaluasi semantik dilakukan pada AI-5f.
- AI-5d3 menambahkan `GroundedReportDraft` untuk output Qwen yang hanya berisi `schema_version` dan `sections`. `GroundedReportGenerator` memakai `response_schema=grounded_report`, lalu membentuk provenance dan disclaimer dari data aplikasi. Provider request ID dicatat pada provenance. Draft yang mencoba menambahkan provenance/disclaimer sendiri ditolak. AI-5d4 kemudian memverifikasi jalur ini secara live melalui `backend/scripts/grounded_report_smoke.py` dengan fixture sintetis nonklinis; verifikasi tersebut bukan evaluasi kualitas laporan medis. AI-5e3 memverifikasi kontrak OpenAPI dan full HTTP pipeline dengan provider mock, termasuk privacy serta sanitasi error.

## Kontrak yang direncanakan

Endpoint berikut adalah arah integrasi untuk pembagian kerja; implementasinya belum tersedia.

| Method dan path | Tujuan |
| --- | --- |
| `GET /api/v1/cases/{case_id}` | Membaca status alur dan data kasus yang diizinkan |
| `GET /api/v1/cases/{case_id}/analysis-runs/{run_id}` | Membaca diferensial, bukti pendukung/penentang, delta skor, dan status gate |

## Prinsip response analisis

Response analisis perlu menyediakan struktur berikut ketika fitur diimplementasikan:

- `differentials`: kandidat, probabilitas ternormalisasi, peringkat, bukti pendukung, dan bukti penentang.
- `reflection`: hasil blinded/anchored, delta skor, dan indikasi disagreement.
- `uncertainty`: objek yang berisi `prediction_set` (`labels`, `size`, `alpha`, `threshold`), `ood` (`score`, `threshold`, `status`), `abstained`, `reason`, `model_version`, dan `calibration_version`. Nilai `reason` yang didukung oleh fondasi learning core adalah `out_of_distribution`, `empty_prediction_set`, dan `prediction_set_too_large`. Status OOD menggunakan `in_distribution` atau `out_of_distribution`. Objek OOD juga dapat membawa `model_version` dan `calibration_version` dari detector. Jika OOD dan empty prediction set terjadi bersamaan, `reason` yang diprioritaskan adalah `out_of_distribution`.
- `safety`: red-flag status serta tindakan sistem; safety override tidak boleh ditimpa narasi LLM.
- `provenance`: versi model, prompt, kalibrasi, korpus, dan sitasi sumber yang benar-benar diambil.
- `disclaimer`: batas decision support dan anjuran penilaian profesional.

Jangan mengembalikan API key, prompt rahasia, identitas yang tidak diperlukan, atau data kasus lain. Kontrak request/response detail dan aturan error harus disetujui bersama sebelum endpoint masing-masing diimplementasikan.
