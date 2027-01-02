# DxClinic learning core

Package Python untuk model diferensial dan evaluasi. LLM memahami bahasa dan menyusun penjelasan; model pada package ini mempelajari probabilitas dari data serta menyediakan keputusan yang dapat diuji secara terpisah.

## Struktur

```text
ai/
├── src/dxclinic_ai/
│   ├── data/              # DDXPlus/MIMIC loaders, preprocessing, split manifests
│   ├── models/            # Naive Bayes, Bayesian Network, XGBoost, challenger
│   ├── reflection/        # Blinded/anchored passes dan normalized score delta
│   ├── active_learning/   # Information gain, disagreement, red flag, question cost
│   ├── uncertainty/       # Conformal prediction, OOD, abstention
│   ├── retrieval/         # Versioned RAG corpus dan provenance
│   └── evaluation/        # Metrics, bootstrap, ablation, failure taxonomy
└── configs/
    ├── data/              # Batas dataset dan aturan split
    ├── environment/       # PEAS dan enam properti task environment
    ├── models/            # Kandidat serta aturan seleksi model
    └── experiments/       # Full system dan ablation plan
```

## Instalasi

Dari root repository dengan Python environment aktif:

```bash
python -m pip install -e "./ai[data,dev]"
# Tambahkan gradient boosting saat diperlukan:
python -m pip install -e "./ai[data,boosting,dev]"
```

## AI-0 dan AI-1: DDXPlus

Rilis yang digunakan adalah **DDXPlus English v2** dari Figshare dengan lisensi **CC BY 4.0**. Sumber resmi dan checksum setiap file dipin pada `configs/data/ddxplus.yaml`.

Jalankan dari root repository:

```bash
dxclinic-data check-config  # Validasi konfigurasi tanpa dataset
dxclinic-data download      # Unduh file yang belum ada dan verifikasi MD5
dxclinic-data verify        # Hitung ulang MD5/SHA-256 file lokal
dxclinic-data inventory     # Tulis inventory dan split manifest
dxclinic-data prepare       # Bangun sparse features dan labels
```

Partisi resmi dipetakan sebagai `train → train`, `validate → calibration`, dan `test → test`. Rilis ini berisi **1.292.579 kasus**: 1.025.602 train, 132.448 calibration, dan 134.529 test. Case ID dibentuk dari nama partisi dan nomor baris sumber. Calibration tidak boleh dipakai untuk model selection; test dikunci oleh `configs/evaluation/protocol.yaml` sampai seluruh release readiness terpenuhi. Nilai awal conformal, active learning, dan ambang keselamatan sudah ditetapkan pada protokol.

Preprocessing membaca ZIP secara streaming dalam batch, memvalidasi evidence/pathology/differential, membangun vocabulary dari metadata resmi, serta menghasilkan:

- `features_{partition}.npz`: sparse CSR matrix berisi multi-hot evidence, `AGE/100`, dan one-hot sex.
- `arrays_{partition}.npz`: case ID, label, label index, initial evidence, dan differential.
- `feature_vocabulary.json`: urutan fitur dan label yang deterministik.
- `metadata_{partition}.json`: jumlah kasus, distribusi label, statistik umur, dan checksum output.
- `preprocessing-manifest.json`: cache key berdasarkan konfigurasi dan SHA-256 seluruh sumber.

Dataset mentah dan output preprocessing diabaikan Git. Inventory di `data/manifests` serta split manifest di `data/splits` merupakan artefak reproduksibilitas yang dapat dilacak. Jalankan `dxclinic-data prepare --force` hanya jika ingin memproses ulang cache yang masih valid.

## AI-2: baseline Naive Bayes

Baseline pertama menggunakan **MultinomialNB** dengan `alpha=1.0` dan `fit_prior=true`, sesuai `configs/models/naive_bayes.yaml`. Model internal-validation dilatih pada 923.041 kasus dan dievaluasi pada 102.561 kasus stratified dari train. Model final kemudian dilatih ulang pada seluruh 1.025.602 kasus train.

```bash
dxclinic-train --model naive-bayes         # Gunakan cache jika valid
dxclinic-train --model naive-bayes --force # Latih ulang untuk reproduksi
```

Hasil train-only internal validation:

| Metrik | Nilai |
| --- | ---: |
| Top-1 recall | 0.996997 |
| Top-3 recall | 1.000000 |
| Macro-F1 | 0.996354 |
| Multiclass Brier score | 0.005090 |
| Top-label ECE (10 bin) | 0.001817 |

Model final disimpan di `artifacts/models/naive-bayes-v1/model.joblib`; model internal-validation, split, dan metrik berada pada direktori yang sama. Manifest terlacak tersedia di `data/manifests/model-versions/naive-bayes-v1.json`. Training ulang menghasilkan file model dan metrik pengembangan yang identik secara byte-for-byte, dan metrik juga berhasil direproduksi dari model serta split tersimpan.

Hasil ini bukan hasil held-out test atau klaim performa klinis. Calibration/test tidak digunakan untuk fitting maupun model selection. Evaluasi red flag dan selective risk dilakukan pada tahap berikutnya.

## AI-3: dual-pass dan active questions

Konfigurasi AI-3 berada di `configs/models/dual_pass_active.yaml`.

```bash
dxclinic-train --model dual-pass-active         # Gunakan cache jika valid
dxclinic-train --model dual-pass-active --force # Evaluasi dan latih ulang komponen
```

Dual-pass menggunakan blinded distribution dari baseline dan anchored distribution yang dihitung dengan likelihood ratio reliabilitas anchor. Anchor pengembangan berasal dari `differential_top1` DDXPlus dan reliabilitasnya hanya dipelajari dari train. Untuk setiap kandidat disimpan blinded probability, anchored probability, dan `Δd = anchored − blinded`.

Active questions menghitung expected information gain, JS-divergence disagreement resolution, red-flag relevance berbasis metadata severity, dan question cost. Strategi full dibandingkan dengan information-gain-only, uncertainty sampling, dan random selection melalui recall per jumlah pertanyaan serta beban pengguna. Simulator hanya membuka jawaban setelah pertanyaan dipilih.

Severity relevance merupakan research proxy, bukan aturan red flag klinis tervalidasi. Expected answer multi-choice memakai normalized marginal approximation. Opposing evidence tidak disimpulkan dari evidence yang hilang; bagian tersebut memerlukan aturan kontradiksi terkurasi.

Hasil evaluasi pada 100 kasus stratified internal-validation dan maksimum lima pertanyaan:

| Strategi | Top-1 awal | Top-1 akhir | Top-3 akhir | Mean cost |
| --- | ---: | ---: | ---: | ---: |
| Full | 0.360 | 0.520 | 0.730 | 5.000 |
| Information-gain-only | 0.360 | 0.520 | 0.690 | 5.000 |
| Uncertainty | 0.360 | 0.910 | 0.950 | 7.000 |
| Random | 0.360 | 0.475 | 0.670 | 5.114 |

Full meningkatkan top-1 sebesar 0.045 dan top-3 sebesar 0.060 dibanding random. Dibanding information-gain-only, top-1 sama dan top-3 meningkat 0.040. Namun full berada di bawah uncertainty sebesar 0.390 untuk top-1 dan 0.220 untuk top-3 dengan biaya lebih rendah 2.0. Dengan demikian, fungsi akuisisi saat ini belum menunjukkan keunggulan terhadap uncertainty sampling pada sampel pengembangan.

Uncertainty memilih lima pertanyaan multi-choice/kategorikal `E_54`–`E_58`, sedangkan full lebih memilih pertanyaan binary berbiaya rendah. Hasil ini memerlukan peninjauan bobot dan normalisasi cost pada iterasi berikutnya. Anchored recall merupakan hasil simulasi anchor, bukan akurasi diagnosis dokter.

Model aktif dan metrik evaluasi identik byte-for-byte setelah perbaikan determinisme urutan evidence. Artefak berada di `artifacts/models/dual-pass-active-v1/`, dan manifest terlacak di `data/manifests/model-versions/dual-pass-active-v1.json`.

## AI-4a: fondasi uncertainty

Konfigurasi awal berada di `configs/models/uncertainty.yaml`. Fondasi ini menyediakan:

- `PredictionSet`, `OODAssessment`, `UncertaintyAssessment`, dan alasan abstention yang dapat diserialisasi untuk integrasi API berikutnya.
- Nonconformity score `1 − probability[kelas benar]`.
- Prediction-set size, coverage, empty-set rate, dan selective risk berbasis top-1 error pada kasus yang tidak abstain.
- Validasi konfigurasi yang mengambil `alpha=0.10` dan target coverage `0.90` dari protokol evaluasi serta membatasi partisi kalibrasi ke official calibration.
- Unit test di `ai/tests/` yang dapat dijalankan dengan `python -m pytest ai/tests`.

AI-4a hanya berisi kontrak dan metric primitives. Kalibrasi quantile split-conformal dikerjakan pada AI-4b, sedangkan metode OOD dikerjakan pada AI-4c. Belum ada klaim coverage atau keamanan klinis dari fondasi ini.

## AI-4b: split-conformal prediction

Implementasi split-conformal tersedia di `src/dxclinic_ai/uncertainty/conformal.py` dengan konfigurasi `configs/models/uncertainty.yaml`.

```bash
dxclinic-train --model conformal         # Gunakan cache jika valid
dxclinic-train --model conformal --force # Kalibrasi ulang untuk reproduksi
```

Quantile `higher` dihitung dengan peringkat `ceil((n+1)(1−alpha))` pada nonconformity scores yang diurutkan. Jika jumlah kasus tidak cukup untuk membentuk peringkat tersebut, pipeline menolak dengan error eksplisit. Calibrator menyimpan prediction set, alpha, threshold, model version, dan calibration version; empty prediction set menghasilkan abstention.

Audit development menggunakan 51.280 kasus train-only untuk membentuk quantile dan 51.281 kasus audit untuk evaluasi. Calibrator final kemudian dibentuk pada 132.448 kasus official calibration.

| Hasil | Development audit | Official calibration fit diagnostics |
| --- | ---: | ---: |
| Coverage | 0.899690 | 0.900014 |
| Mean prediction-set size | 0.899690 | 0.900014 |
| Abstention rate | 0.100310 | 0.099986 |
| Selective risk pada covered cases | 0.0 | 0.0 |

Target coverage adalah 0.90. Development coverage diukur pada kasus audit yang tidak membentuk quantile, sedangkan angka official calibration adalah diagnostik pada kasus yang sama dengan pembentukan quantile sehingga bukan estimasi independen. Selective risk nol pada subset covered tidak boleh ditafsirkan sebagai bukti keamanan klinis.

Artefak berada di `artifacts/models/uncertainty-v1/`, dan manifest terlacak di `data/manifests/model-versions/uncertainty-v1.json`. Model final serta development calibrator dan metrik identik byte-for-byte pada training ulang. OOD detector tetap menjadi pekerjaan AI-4c dan held-out test tetap terkunci.

## AI-4c: out-of-distribution detection

OOD detector tersedia di `src/dxclinic_ai/uncertainty/ood.py` dengan orchestrator di `src/dxclinic_ai/models/ood_training.py`.

```bash
dxclinic-train --model ood         # Gunakan cache jika valid
dxclinic-train --model ood --force # Latih ulang untuk reproduksi
```

Metode `hybrid_diagonal_mahalanobis` menggabungkan:

- 32 komponen TruncatedSVD untuk pola latent global.
- Raw-feature diagonal distance untuk penyimpangan evidence lokal.
- Range guard untuk umur di luar rentang train.
- Scale floor `0.001` untuk stabilitas fitur dengan variance kecil.
- Threshold dari quantile `0.95` skor calibration.

| Hasil | Development | Official calibration diagnostics |
| --- | ---: | ---: |
| In-distribution warning rate | 0.049375 | 0.050005 |
| Age-shift warning rate | 1.000000 | N/A |
| Evidence-shift warning rate | 1.000000 | N/A |

Latent-only detector sebelumnya gagal mendeteksi perubahan pola evidence. Penambahan raw-feature distance memperbaiki kelemahan tersebut, sedangkan range guard menangani umur di luar distribusi train. Stress fixture adalah pemeriksaan implementasi, bukan ground-truth OOD atau bukti sensitivitas/spesifisitas klinis.

Artefak berada di `artifacts/models/ood-v1/`, dan manifest terlacak di `data/manifests/model-versions/ood-v1.json`. Model serta metrik identik byte-for-byte setelah training ulang. Official calibration diagnostics bukan evaluasi OOD independen dan held-out test tetap terkunci.

## AI-4d: abstention gate

`UncertaintyGate` di `src/dxclinic_ai/uncertainty/gate.py` mengevaluasi OOD terlebih dahulu, lalu membentuk prediction set. Alasan abstain diprioritaskan sebagai berikut:

1. `out_of_distribution` bila OOD terdeteksi.
2. `empty_prediction_set` bila OOD tidak menjadi penyebab dan tidak ada kandidat dalam prediction set.

Gate menyimpan prediction set, skor/threshold OOD, alasan abstain, serta versi model dan calibration untuk setiap komponen. Selective risk dihitung hanya pada kasus yang tidak abstain.

```bash
dxclinic-train --model uncertainty-gate         # Gunakan cache jika valid
dxclinic-train --model uncertainty-gate --force # Evaluasi ulang untuk reproduksi
```

| Metrik | Development audit | Official calibration diagnostics |
| --- | ---: | ---: |
| Coverage | 0.899690 | 0.900014 |
| OOD warning rate | 0.049375 | 0.050005 |
| Abstention rate | 0.149081 | 0.149372 |
| Selective risk pada covered cases | 0.0 | 0.0 |

Development menggunakan 51.281 kasus audit train-only. Official calibration diagnostics bukan estimasi independen karena kasus tersebut juga digunakan untuk membentuk threshold conformal dan OOD. Selective risk nol pada covered cases tidak boleh dianggap sebagai bukti keamanan klinis.

Artefak berada di `artifacts/models/uncertainty-gate-v1/`, dan manifest terlacak di `data/manifests/model-versions/uncertainty-gate-v1.json`. Gate dan metrik identik byte-for-byte setelah training ulang. Held-out test tetap terkunci.

## AI-4e: evaluasi ablation dan finalisasi artefak

Evaluasi konsolidasi tersedia di `src/dxclinic_ai/evaluation/abstention.py` dengan orchestrator di `src/dxclinic_ai/models/uncertainty_evaluation.py`.

```bash
dxclinic-train --model uncertainty-evaluation         # Gunakan cache jika valid
dxclinic-train --model uncertainty-evaluation --force # Evaluasi ulang untuk reproduksi
```

Empat varian dievaluasi pada 51.281 kasus audit train-only yang sama: `no_gate`, `conformal_only`, `ood_only`, dan `full`.

| Varian | Coverage | Mean set size | OOD warning | Abstention | Selective risk |
| --- | ---: | ---: | ---: | ---: | ---: |
| No gate | 1.000000 | 49.000000 | 0.000000 | 0.000000 | 0.002652 |
| Conformal only | 0.899690 | 0.899690 | 0.000000 | 0.100310 | 0.000000 |
| OOD only | 1.000000 | 49.000000 | 0.049375 | 0.049375 | 0.002790 |
| Full | 0.899690 | 0.899690 | 0.049375 | 0.149081 | 0.000000 |

Bootstrap 95% CI untuk full pada tingkat kasus:

- Coverage: `[0.897046, 0.902352]`
- Mean prediction-set size: `[0.897046, 0.902352]`
- Empty prediction-set rate: `[0.097648, 0.102954]`
- OOD warning rate: `[0.047581, 0.051355]`
- Abstention rate: `[0.145910, 0.152223]`
- Selective risk: `[0.0, 0.0]`

Full dibanding conformal-only meningkatkan abstention sebesar 0.048770 tanpa mengubah coverage atau selective risk. Full dibanding no gate menurunkan selective risk sebesar 0.002652 dengan tambahan abstention 0.149081. Hasil ini berasal dari distribusi sintetis DDXPlus dan tidak membuktikan manfaat klinis.

Bundle evaluasi berada di `artifacts/models/uncertainty-evaluation-v1/metrics.json` dan manifest terlacak di `data/manifests/model-versions/uncertainty-evaluation-v1.json`. Evaluasi ulang menghasilkan metrik dan CI yang identik, serta hash model gate yang sama. Official calibration diagnostics bukan estimasi independen dan held-out test tetap terkunci.

## AI-4f: integrasi learning core ke backend

`backend/app/services/learning_core.py` menghubungkan baseline, uncertainty gate, dan anchor model ke endpoint `POST /api/v1/cases/{case_id}/analysis-runs`. Response memuat diferensial, prediction set, OOD, abstention, dan reflection dengan delta.

Artefak dikonfigurasi melalui `DXCLINIC_BASELINE_MODEL_PATH`, `DXCLINIC_UNCERTAINTY_GATE_PATH`, dan `DXCLINIC_DUAL_PASS_ACTIVE_MODEL_PATH`. Path relatif diselesaikan terhadap root repository. Model yang tidak tersedia menghasilkan `503 MODEL_UNAVAILABLE`, bukan fallback ke skor contoh.

Verifikasi integrasi mencakup test service dan endpoint, ditambah HTTP end-to-end pada kasus sintetis DDXPlus train index 0. Hasilnya: status `done`, prediction set `URTI`, OOD `in_distribution`, dan reflection tersedia. Ini adalah smoke test integrasi, bukan evaluasi model pada held-out test.

## AI-5a: kontrak LLM dan provenance

Fondasi kontrak Qwen/RAG telah tersedia tanpa melakukan pemanggilan model eksternal:

- `backend/app/schemas/llm.py` — `LLMRequest`, `LLMResponse`, `CaseExtraction`, dan `ExtractedFinding` dengan validasi structured output serta penolakan duplikasi evidence.
- `backend/app/core/llm_config.py` — konfigurasi provider Qwen, base URL opsional, timeout, retry, dan isolasi `SecretStr` dari public configuration/log.
- `ai/src/dxclinic_ai/retrieval/types.py` — `SourceReference`, `CorpusManifest`, dan `RetrievedEvidence` dengan URL, checksum, lisensi, review status, dan chunk provenance.
- `ai/src/dxclinic_ai/evaluation/provenance.py` — `ArtifactVersion` dan `ExperimentProvenance` untuk model, prompt, corpus, serta calibration version.

Unit test mencakup request/response yang valid dan invalid, duplikasi evidence, invalid URL/checksum, konsistensi artifact kind, serta pemastian API key tidak muncul pada public config. Tidak ada korpus medis baru yang dikarang, tidak ada API key yang digunakan, dan final test tetap terkunci. Implementasi gateway Qwen nyata dikerjakan pada AI-5b dan retrieval pada AI-5c.

## AI-5b: Qwen gateway

Gateway Qwen tersedia di `backend/app/services/llm_gateway.py` dengan pemisahan berikut:

- `OpenAICompatibleQwenProvider` mengirim request ke `/chat/completions`, memakai Authorization Bearer bila API key tersedia, dan menangani timeout/retry untuk timeout, HTTP 429, serta 5xx.
- `QwenGateway` memvalidasi struktur response dan mengubah content JSON menjadi `CaseExtraction` dengan prompt/model version serta provider request ID.
- HTTP 401/403/4xx non-retry tidak dicoba ulang, sedangkan response JSON atau schema yang invalid ditolak secara eksplisit.
- Mock tests menguji request payload, isolasi API key, self-hosted tanpa Authorization, retry, invalid JSON, structured output, dan respons kosong ketika reasoning menghabiskan token output tanpa koneksi eksternal.
- `LLMRequest.reasoning_effort` menggunakan default `none` untuk structured extraction. Provider mengirimkannya sebagai parameter request; nilai `None` menghilangkan parameter untuk provider yang tidak mendukungnya.

Live smoke script tersedia di `backend/scripts/qwen_smoke.py` dan membaca konfigurasi dari `.env` root repository. Live smoke test telah berhasil menggunakan model `qwen4-35b-a3b`, prompt `qwen-smoke-v2`, `reasoning_effort=none`, dan `max_tokens=1024`. Respons menghasilkan `CaseExtraction` valid dengan temuan `E_201=Batuk`, `value=yes`, `duration=dua hari`, `initial_diagnosis=null`, dan `red_flags=[]`. Sebanyak 134 tests lulus pada verifikasi tersebut. Integrasi gateway ke intake case dilakukan pada AI-5e1.

## AI-5c: korpus dan retrieval RAG

Retrieval lokal tersedia tanpa memanggil LLM atau layanan eksternal:

- `ai/src/dxclinic_ai/retrieval/corpus.py` memuat manifest YAML, menerima hanya sumber `approved` dengan reviewer, memverifikasi checksum SHA-256 dokumen, membatasi path ke `knowledge_base/corpus/`, dan mendukung mode `require_frozen` untuk evaluasi.
- Dokumen UTF-8 `.txt` atau `.md` dipecah secara deterministik berdasarkan batas kata. Setiap chunk memiliki ID, sumber, excerpt, serta offset karakter setelah normalisasi baris.
- `ai/src/dxclinic_ai/retrieval/retriever.py` menggunakan TF-IDF dan cosine similarity. Hasil diurutkan berdasarkan skor lalu `chunk_id` untuk tie-breaking deterministik; bukti dengan skor nol tidak dikembalikan.
- `dxclinic-corpus` menyediakan perintah `validate` dan `query`. Output memuat `ArtifactVersion` korpus, konfigurasi chunking/retrieval, dan evidence yang benar-benar diambil.

Template `knowledge_base/manifests/corpus-template.yaml` kini memuat versi sumber, path dokumen, konfigurasi chunking, dan parameter retrieval. Hash manifest mengikat seluruh metadata tersebut. Belum ada dokumen medis atau korpus baru yang ditambahkan; pengujian memakai dokumen nonklinis sementara. Retrieval belum dihubungkan ke alur case atau laporan, dan evaluasi kualitas RAG/final test tetap terkunci.

Panduan kurasi, validasi, query, dan pembekuan korpus tersedia di `knowledge_base/README.md`.

## AI-5f1: harness evaluasi direct LLM versus RAG

`ai/src/dxclinic_ai/evaluation/rag.py` menyediakan kontrak `EvaluationVignette`, `ReportOutput`, `ReportSection`, `ReportCitation`, dan `FaithfulnessReview` serta fungsi `evaluate_rag_experiment`. Harness membandingkan output `direct_llm` dan `rag` pada case ID yang sama, dengan versi model/prompt/korpus/kalibrasi yang konsisten per sistem.

- `citation_accuracy`: jumlah sitasi dengan `source_id`, `chunk_id`, dan excerpt yang cocok dengan retrieval aktual dibagi seluruh sitasi. Tanpa sitasi, nilainya `null` dan `reports_without_citations` tetap dicatat.
- `unsupported_finding_rate`: kode hasil model yang tidak ada dalam confirmed findings dibagi seluruh kode hasil model. Count absolut juga disimpan.
- `evidence_faithfulness`: jumlah supported claims dibagi reviewed claims dari `FaithfulnessReview` per sistem/section. Tanpa review manusia, nilainya `null`; tidak ada heuristik teks yang dianggap sebagai bukti kesetiaan.
- Direct LLM tidak boleh memakai retrieval/korpus. RAG mencatat corpus version walaupun retrieval kosong.
- Train/vignette dapat digunakan untuk development. Calibration ditolak untuk seleksi RAG; test memanggil `assert_final_evaluation_ready` dan tetap terkunci oleh protokol.

Pengujian menggunakan fixture nonklinis sintetis dan belum menghasilkan klaim perbandingan kualitas model. Evaluasi aktual serta failure taxonomy dikerjakan pada AI-5f2.

## AI-5f2: runner dan status evaluasi aktual

`ai/src/dxclinic_ai/evaluation/rag_runner.py` menyediakan loader JSON/YAML untuk vignettes, outputs, reviews, dan failure records, kemudian menulis manifest hasil dengan checksum seluruh input. CLI tersedia sebagai `dxclinic-rag-eval`:

```bash
dxclinic-rag-eval \
  --vignettes data/vignettes/development.yaml \
  --outputs artifacts/evaluation-inputs/rag-outputs.yaml \
  --reviews artifacts/evaluation-inputs/faithfulness-reviews.yaml \
  --failures artifacts/evaluation-inputs/failure-records.yaml \
  --protocol ai/configs/evaluation/protocol.yaml \
  --output artifacts/evaluations/rag-development-v1.json
```

`FailureRecord` mendukung kategori `extraction_error`, `diagnosis_missing`, `overconfidence`, `red_flag_missed`, `retrieval_error`, `report_unfaithful`, `citation_incorrect`, dan `unsupported_finding`. Tanpa failure records, manifest menandai `review_status=not_recorded`, bukan mengklaim tidak ada kegagalan.

Evaluasi klinis aktual belum dijalankan karena `data/vignettes` belum memiliki vignette development yang approved, korpus medis approved belum tersedia, dan review faithfulness oleh reviewer kompeten belum dicatat. Commit 1 perbaikan AI-5f2 telah menambahkan `dxclinic_ai.data.vignettes` dan subcommand `dxclinic-data vignettes`. Delapan draft `derived_synthetic` berhasil dibentuk dari DDXPlus train dengan provenance case/row dan checksum terverifikasi; draft berada di `artifacts/vignettes` dengan status `pending`, bukan data reviewed. Commit 2 menambahkan `dxclinic_ai.data.guidelines`, registry kandidat CDC, dan subcommand `dxclinic-data guidelines`; dua dokumen HTML berhasil diingest dengan atribusi dan checksum, tetapi manifest tetap `pending` dan ditolak loader. Commit 3 menambahkan review pack per case dan apply-tool dengan checksum/reviewer guards. Review pack aktual telah dibuat, tetapi seluruh keputusan masih pending dan belum ada vignette approved. Fixture sintetis hanya memverifikasi runner dan kontrak. Tidak ada live provider call atau perubahan test lock pada tahap ini.

## Aturan eksperimen

- Split dilakukan pada tingkat kasus dan manifest disimpan sebelum pelatihan.
- Calibration tidak digunakan untuk memilih model akhir; test tidak digunakan untuk penyetelan.
- Parameter active learning dan ambang keselamatan ditetapkan sebelum evaluasi test.
- Versi model, prompt, kalibrasi, dan korpus dicatat pada setiap eksperimen.
- Model kompleks hanya dipilih jika memberi peningkatan tanpa menurunkan metrik keselamatan.
- Probabilitas dipelajari dari data atau elisitasi ahli yang terdokumentasi, bukan dari teks pedoman.
- Untuk data besar, gunakan sparse feature representation, caching hasil ekstraksi, batch processing, dan learning curve untuk menilai manfaat penambahan data.

Nilai awal parameter telah disetujui koordinator: `alpha=0.10`, `λ=1.0`, `μ=2.0`, `ε=1e-6`, red-flag sensitivity minimum `0.99`, missed emergency rate maksimum `0.01`, ECE maksimum `0.05`, dan selective risk maksimum `0.10`. Final test tetap terkunci sampai baseline direproduksi, artefak dibekukan, dan keputusan review keselamatan dicatat. Konfigurasi preprocessing bukan hasil pelatihan model.
