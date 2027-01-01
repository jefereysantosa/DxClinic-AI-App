# Arsitektur DxClinic

## Komponen

| Komponen | Tanggung jawab |
| --- | --- |
| Flutter (`apps/mobile`) | Consent, intake longitudinal, koreksi ekstraksi, pertanyaan aktif, hasil dual-pass, uncertainty display, dan second-opinion brief |
| FastAPI (`backend`) | Autentikasi berikutnya, validasi kontrak, orkestrasi alur, persistensi kasus/model/audit, serta batas akses ke penyedia model |
| Learning core (`ai`) | Baseline dan challenger model, dual-pass scoring, active question selection, conformal prediction, OOD, evaluasi, dan ablation |
| LLM gateway | Ekstraksi bahasa alami, structured output, function calling, dan penyusunan teks berbasis bukti; bukan sumber probabilitas klinis |
| PostgreSQL | Data kasus, versi model, hasil analisis, dan audit log |
| RAG corpus | Pedoman resmi yang dikurasi dan dibekukan per versi evaluasi; bukan sumber probabilitas otomatis |

Qwen4-35B-A3B adalah kandidat LLM orkestrasi sesuai proposal. MedGemma 2 hanya menjadi pembanding domain medis pada evaluasi. Model akhir diferensial dipilih setelah evaluasi pada split yang sama, dengan prioritas keselamatan dan kalibrasi.

## Kontrak AI inti

- **Dual-pass reflection:** blinded pass dibentuk tanpa diagnosis awal, sedangkan anchored pass memasukkan diagnosis awal dan menilai bukti pendukung/penentang. Untuk kandidat `d`, sensitivitas dihitung sebagai `Δd = z_anchored,d − z_blinded,d`. Nilai ini bukan bukti kesalahan dokter; disagreement besar memicu klarifikasi atau abstention.
- **Active questions:** pilih pertanyaan yang memaksimalkan `(IG(q) + λ·DR(q) + μ·RF(q)) / (Cost(q) + ε)`, dengan information gain, penyelesaian disagreement, relevansi red flag, dan beban pengguna. Parameter ditetapkan sebelum test set dievaluasi.
- **Conformal prediction:** prediction set `Cα(x) = {d | s(x,d) ≤ q}` dibentuk dari nonconformity scores pada calibration set. Coverage dan ukuran himpunan dievaluasi; jaminan tidak dianggap otomatis berlaku pada distribution shift. OOD menggunakan hybrid latent/raw-feature diagonal distance dan range guard umur dengan threshold quantile calibration; hasilnya adalah warning, bukan jaminan distribusi klinis. Abstention gate mengevaluasi OOD sebelum prediction set dan memprioritaskan alasan `out_of_distribution` sebelum `empty_prediction_set`. Evaluasi AI-4e membandingkan no-gate, conformal-only, OOD-only, dan full dengan bootstrap pada tingkat kasus.
- **Sumber probabilitas:** parameter dipelajari dari data atau elisitasi ahli yang terdokumentasi, bukan diambil langsung dari teks pedoman. Pedoman berversi digunakan untuk grounding RAG.

Implementasi AI-3 menggunakan anchor simulasi dari `differential_top1` DDXPlus dan likelihood ratio berdasarkan reliabilitas anchor pada train. Active questions memakai expected posterior berbasis expected answer distribution dari train, JS-divergence untuk disagreement, metadata severity sebagai research proxy, dan biaya pertanyaan berdasarkan tipe evidence. Expected answer untuk multi-choice memakai normalized marginal approximation. Bukti yang tidak cocok dengan anchor ditandai untuk review; opposing evidence memerlukan aturan kontradiksi terkurasi dan tidak disimpulkan dari data yang hilang.

Perumusan PEAS dan enam properti task environment—partially observable, single-agent, stochastic, sequential, dynamic, dan discrete—ditetapkan tetap untuk pengembangan serta evaluasi DDXPlus dalam [`ai/configs/environment/ddxplus.yaml`](../ai/configs/environment/ddxplus.yaml).

## Urutan alur utama

```text
Tujuan dan consent
  → intake longitudinal dan diagnosis awal opsional
  → red-flag gate
  → ekstraksi terstruktur dan koreksi pengguna
  → blinded pass tanpa diagnosis awal
  → active questions berdasarkan manfaat informasi dan keselamatan
  → anchored pass dengan diagnosis awal
  → uncertainty/OOD/abstention gate
  → second-opinion brief dan audit
```

## Alur internal grounded report

```text
GroundedReportContext + LoadedCorpus
  → retrieval aktual
  → prompt grounded-report-v1
  → Qwen grounded_report draft
  → validasi schema sections dan sitasi
  → provenance/disclaimer dari aplikasi
  → validasi retrieval serta versi/checksum korpus
  → GroundedSecondOpinionReport internal
```

Alur ini telah diverifikasi dengan mock dan live smoke sintetis. AI-5e menghubungkannya ke `GroundedSecondOpinionBrief` pada endpoint case. Field `grounded_report` tersedia di OpenAPI, sedangkan tampilan khusus field tersebut di Flutter menunggu pembaruan UI berikutnya.

Red-flag override dapat menghentikan alur pada setiap tahap yang relevan. Perubahan skor atau peringkat antara blinded dan anchored pass merupakan sinyal sensitivitas framing, bukan bukti kesalahan dokter.

## Batas integrasi

- Mobile hanya berkomunikasi dengan backend melalui REST JSON `/api/v1`.
- API key model berada di backend dan tidak pernah disertakan dalam aplikasi Flutter.
- Backend memanggil learning core melalui `backend/app/services/learning_core.py`, dengan baseline, uncertainty gate, dan anchor model dari `dxclinic_ai`; hasil dan versi model dicatat.
- Kontrak LLM berada di `backend/app/schemas/llm.py`, source/corpus/retrieval types di `ai/src/dxclinic_ai/retrieval/types.py`, dan experiment provenance di `ai/src/dxclinic_ai/evaluation/provenance.py`.
- Kontrak internal `GroundedSecondOpinionReport` berada di `backend/app/schemas/report.py` dengan blok penjelasan, sitasi evidence, versi model/prompt/korpus/kalibrasi, dan disclaimer tetap. `backend/app/services/report_grounding.py` memvalidasi sitasi terhadap retrieval aktual dan provenance korpus. `backend/app/services/report_generator.py` membangun prompt `grounded-report-v1`, menerima draft tervalidasi dari Qwen, dan membentuk provenance/disclaimer secara deterministik. `backend/app/services/case_reports.py` menghubungkannya ke `GroundedSecondOpinionBrief` pada endpoint brief setelah de-identifikasi. Live smoke `backend/scripts/grounded_report_smoke.py` telah berhasil dengan korpus sintetis nonklinis.
- Qwen gateway berada di `backend/app/services/llm_gateway.py` dengan OpenAI-compatible Chat Completions, retry/timeout, dan structured output validation. Structured extraction menggunakan `reasoning_effort=none` secara default. Live smoke test telah terverifikasi dengan `qwen4-35b-a3b` dan prompt `qwen-smoke-v2`. `backend/app/services/case_extraction.py` menghubungkan gateway ke intake setelah de-identifikasi, dengan codebook lazy dari learning core.
- Loader korpus lokal memverifikasi status review, reviewer, checksum dokumen, path, dan status frozen. Retrieval TF-IDF cosine menghasilkan excerpt serta provenance sumber/chunk tanpa layanan eksternal. Retrieval dan gateway telah digunakan bersama pada live smoke generator; pasangan retrieval-generator terhubung ke brief case melalui `CaseReportService` ketika korpus dikonfigurasi.
- Dokumen yang benar-benar diambil oleh retrieval harus dapat ditelusuri dari laporan melalui ID sumber dan versi korpus.
- Feedback profesional disimpan untuk evaluasi atau retraining offline setelah persetujuan, bukan online learning otomatis.

## Model data awal

Entitas yang akan diimplementasikan bertahap di `backend/app/models`:

- `Case`: intake, consent, status alur, dan diagnosis awal opsional.
- `Extraction`: temuan terstruktur serta koreksi pengguna.
- `AnalysisRun`: mode blinded/anchored/full, versi prompt/model/korpus, hasil, dan status abstention.
- `Question`: kandidat, jawaban, skor akuisisi, dan urutan pertanyaan.
- `ModelVersion`: identitas, checksum/artefak, parameter, dan metadata kalibrasi.
- `AuditLog`: peristiwa, aktor, waktu, dan referensi objek tanpa rahasia.

Skema database dan migrasi dibuat bersama implementasi use case agar kontrak tidak dikunci sebelum kebutuhan alur dikonfirmasi.
