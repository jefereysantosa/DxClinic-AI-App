# Rencana evaluasi

## Pertanyaan utama

Evaluasi menguji manfaat dual-pass diagnostic reflection, kualitas active questions, kalibrasi dan abstention, keselamatan, serta traceability RAG. Hipotesis tidak dianggap terbukti sebelum hasil pada test set tersedia.

## Hipotesis yang diuji

1. Dual-pass analysis mengurangi sensitivitas terhadap diagnosis awal dibandingkan single-pass direct prompting.
2. Active question selection meningkatkan kualitas diferensial per jumlah pertanyaan dibandingkan random selection.
3. Conformal gate memberikan selective risk yang lebih dapat diperiksa dibandingkan threshold heuristik selama kalibrasi dilakukan dengan benar.
4. RAG berbasis korpus terkurasi meningkatkan traceability dan mengurangi klaim yang tidak didukung sumber.

## Baseline dan ablation

| Fokus | Pembanding |
| --- | --- |
| Diferensial | Direct LLM, Naive Bayes/Bayesian Network, XGBoost, neural classifier bila layak, dan single-pass |
| Dual-pass | Blinded-only dan anchored-only |
| Active questions | Random, uncertainty-only, dan information gain tanpa komponen keselamatan |
| Uncertainty | Threshold heuristik versus conformal gate |
| Keselamatan | Dengan dan tanpa safety override |
| RAG dan laporan | Tanpa RAG versus korpus terkurasi |
| Interaksi | Alur tanpa dan dengan konfirmasi ekstraksi |

Gunakan split yang sama, catat versi model/prompt, dan bekukan korpus retrieval selama evaluasi. Neural classifier hanya dipertahankan jika peningkatan validation membenarkan kompleksitasnya.

Implementasi AI-0 menggunakan DDXPlus English v2: partisi resmi `train` menjadi training, `validate` menjadi calibration, dan `test` menjadi held-out test. Model selection hanya menggunakan train/internal validation. Protokol mesin-baca di `ai/configs/evaluation/protocol.yaml` mengunci test sampai parameter conformal, active learning, ambang keselamatan, split manifest, dan versi eksperimen ditetapkan serta disetujui. Nilai numerik tidak boleh diisi secara arbitrer untuk sekadar membuka test.

## Hasil baseline AI-2

Baseline MultinomialNB dievaluasi menggunakan stratified case split dari train: 923.041 fit cases dan 102.561 internal-validation cases. Model final dilatih pada seluruh 1.025.602 train cases setelah evaluasi pengembangan.

| Metrik | Train-only internal validation |
| --- | ---: |
| Top-1 recall | 0.996997 |
| Top-3 recall | 1.000000 |
| Macro-F1 | 0.996354 |
| Multiclass Brier score | 0.005090 |
| Top-label ECE (10 bin) | 0.001817 |

Model, split, dan metrik berhasil direproduksi pada training ulang. Detail lineage dan artefak tercatat di `data/manifests/model-versions/naive-bayes-v1.json`. Hasil ini merupakan hasil pengembangan pada distribusi sintetis DDXPlus, bukan hasil held-out test atau bukti generalisasi klinis. Calibration/test tidak digunakan untuk fitting atau model selection.

## Hasil dual-pass dan active questions AI-3

AI-3 dievaluasi pada 100 kasus stratified dari train-only internal validation dengan maksimum lima pertanyaan. Ini adalah evaluasi pengembangan, bukan held-out test.

| Strategi | Top-1 awal | Top-1 akhir | Top-3 akhir | Mean question cost |
| --- | ---: | ---: | ---: | ---: |
| Full acquisition | 0.360 | 0.520 | 0.730 | 5.000 |
| Information-gain-only | 0.360 | 0.520 | 0.690 | 5.000 |
| Uncertainty sampling | 0.360 | 0.910 | 0.950 | 7.000 |
| Random | 0.360 | 0.475 | 0.670 | 5.114 |

Full acquisition meningkatkan top-1/top-3 sebesar 0.045/0.060 dibanding random dan meningkatkan top-3 sebesar 0.040 dibanding information-gain-only. Namun full berada di bawah uncertainty sampling sebesar 0.390 untuk top-1 dan 0.220 untuk top-3, dengan mean cost lebih rendah 2.0. Hipotesis keunggulan fungsi akuisisi full terhadap uncertainty sampling tidak terbukti pada sampel ini.

Uncertainty memilih `E_54`–`E_58` pada seluruh kasus, sedangkan full lebih banyak memilih pertanyaan binary berbiaya rendah. Temuan ini menjadi bahan peninjauan bobot dan normalisasi cost pada iterasi berikutnya dan harus dilaporkan bersama hasil positif. Anchored recall hanya mencerminkan simulasi anchor dari differential DDXPlus, bukan akurasi diagnosis dokter.

Model aktif dan metrik identik byte-for-byte setelah training ulang. Detail hasil dan contoh reflection tersimpan di `data/manifests/model-versions/dual-pass-active-v1.json`.

## Fondasi uncertainty AI-4a

AI-4a menetapkan nonconformity score `1 − probability[kelas benar]`, prediction-set size, coverage, empty-set rate, dan selective risk sebagai top-1 error pada kasus yang tidak abstain. Kontrak hasil tersedia di `ai/src/dxclinic_ai/uncertainty/types.py`, metrik di `metrics.py`, dan konfigurasi di `ai/configs/models/uncertainty.yaml`. Unit test memvalidasi formula dan batas input tanpa membuka held-out test. Kalibrasi split-conformal dan OOD detector dikerjakan pada tahap berikutnya sehingga belum ada klaim coverage dari fondasi ini.

## Hasil split-conformal AI-4b

Quantile `higher` dibentuk dengan peringkat `ceil((n+1)(1−alpha))`; konfigurasi menolak kasus kalibrasi yang tidak cukup untuk peringkat tersebut. Audit development membentuk quantile pada 51.280 kasus train-only dan mengevaluasinya pada 51.281 kasus audit. Calibrator final dibentuk pada 132.448 kasus official calibration.

| Metrik | Development audit | Official calibration fit diagnostics |
| --- | ---: | ---: |
| Coverage | 0.899690 | 0.900014 |
| Target coverage | 0.90 | 0.90 |
| Mean prediction-set size | 0.899690 | 0.900014 |
| Abstention rate | 0.100310 | 0.099986 |
| Selective risk pada covered cases | 0.0 | 0.0 |

Development coverage diperoleh pada audit split yang tidak membentuk quantile. Official calibration diagnostics bukan estimasi coverage independen karena dihitung pada kasus yang sama dengan fitting quantile. Threshold final sangat kecil (`9.551079926950479e-10`) karena probabilitas MultinomialNB sangat tajam; prediction set cenderung berisi satu label atau kosong. Kondisi distribution shift tetap memerlukan OOD gate pada AI-4c.

Calibrator final, development calibrator, dan metrik identik byte-for-byte setelah training ulang. Detail artefak tersedia di `data/manifests/model-versions/uncertainty-v1.json`. Held-out test belum dijalankan.

## Hasil OOD detection AI-4c

AI-4c menggunakan `hybrid_diagonal_mahalanobis`: 32 latent components, raw-feature diagonal distance, range guard untuk umur di luar rentang train, scale floor `0.001`, dan threshold quantile `0.95` pada calibration.

| Kondisi evaluasi | Warning rate |
| --- | ---: |
| Development in-distribution | 0.049375 |
| Development age shift | 1.000000 |
| Development evidence shift | 1.000000 |
| Official calibration diagnostics | 0.050005 |

Latent-only detector gagal mendeteksi perubahan pola evidence; raw-feature distance kemudian ditambahkan untuk menangani anomali lokal. Range guard mendeteksi umur di luar rentang train secara deterministik. Stress fixture adalah implementation check dan bukan ground-truth OOD, sehingga angka tersebut tidak boleh dilaporkan sebagai sensitivitas atau spesifisitas klinis. Official calibration diagnostics bukan evaluasi OOD independen.

Model dan metrik identik byte-for-byte setelah training ulang. Detail detector tersedia di `data/manifests/model-versions/ood-v1.json`. Held-out test belum dijalankan.

## Hasil abstention gate AI-4d

Gate mengevaluasi OOD sebelum membentuk prediction set. Jika OOD dan empty set terjadi bersamaan, alasan abstain yang dicatat adalah `out_of_distribution`; `empty_prediction_set` digunakan bila OOD bukan penyebab.

| Metrik | Development audit | Official calibration diagnostics |
| --- | ---: | ---: |
| Coverage | 0.899690 | 0.900014 |
| OOD warning rate | 0.049375 | 0.050005 |
| Abstention rate | 0.149081 | 0.149372 |
| Selective risk pada covered cases | 0.0 | 0.0 |

Development audit menggunakan 51.281 kasus train-only dan menghasilkan 5.113 abstain akibat empty prediction set serta 2.532 akibat OOD. Official calibration menghasilkan 13.161 dan 6.623 abstain untuk alasan yang sama. Angka official adalah diagnostik pada kasus yang juga membentuk threshold dan bukan estimasi independen. Selective risk nol pada covered cases tidak membuktikan keamanan klinis.

Gate dan metrik identik byte-for-byte setelah training ulang. Detail hasil tersedia di `data/manifests/model-versions/uncertainty-gate-v1.json`. Held-out test belum dijalankan.

## Hasil evaluasi ablation AI-4e

AI-4e membandingkan `no_gate`, `conformal_only`, `ood_only`, dan `full` pada 51.281 kasus audit train-only yang sama, dengan 500 bootstrap replicates pada tingkat kasus.

| Varian | Coverage | Abstention rate | Selective risk |
| --- | ---: | ---: | ---: |
| No gate | 1.000000 | 0.000000 | 0.002652 |
| Conformal only | 0.899690 | 0.100310 | 0.000000 |
| OOD only | 1.000000 | 0.049375 | 0.002790 |
| Full | 0.899690 | 0.149081 | 0.000000 |

Full 95% CI: coverage `[0.897046, 0.902352]`, mean set size `[0.897046, 0.902352]`, empty-set rate `[0.097648, 0.102954]`, OOD warning rate `[0.047581, 0.051355]`, abstention rate `[0.145910, 0.152223]`, dan selective risk `[0.0, 0.0]`.

Full dibanding conformal-only meningkatkan abstention sebesar 0.048770 tanpa perubahan coverage atau selective risk. Full dibanding no gate menurunkan selective risk sebesar 0.002652 dengan tambahan abstention 0.149081. Hasil ini adalah evaluasi development pada DDXPlus, bukan bukti manfaat klinis. Official calibration diagnostics merupakan point estimates pada kasus yang juga membentuk threshold dan bukan estimasi independen.

Bundle dan metrik reproduktif setelah evaluasi ulang. Detail hasil tersedia di `data/manifests/model-versions/uncertainty-evaluation-v1.json`. Held-out test belum dijalankan.

## Verifikasi integrasi backend AI-4f

Learning-core service dan endpoint analisis telah diverifikasi dengan unit test serta HTTP end-to-end pada kasus sintetis DDXPlus train index 0. Response berisi status `done`, diferensial `URTI`, prediction set `URTI`, OOD `in_distribution`, dan reflection dengan delta. Ini adalah smoke test integrasi API dan bukan evaluasi akurasi model pada held-out test.

Backend mengembalikan `503 MODEL_UNAVAILABLE` jika artefak tidak tersedia atau tidak valid, dan `422 UNSUPPORTED_EVIDENCE_CODE` untuk kode evidence yang belum didukung. Tidak ada fallback ke skor contoh pada jalur produksi.

## Fondasi kontrak LLM/RAG AI-5a

AI-5a menambahkan kontrak structured extraction, source/corpus provenance, retrieved evidence, dan versioned artifacts untuk model/prompt/corpus/calibration. Kontrak memvalidasi duplikasi evidence, checksum, URL, lisensi, review status, serta isolasi API key dari public configuration.

Fondasi ini belum memanggil Qwen atau melakukan retrieval nyata, sehingga belum ada hasil evidence faithfulness atau citation accuracy. Direct LLM baseline dan evaluasi RAG akan menggunakan kontrak tersebut pada tahap berikutnya. Final test tetap terkunci.

## Gateway Qwen AI-5b

AI-5b menambahkan OpenAI-compatible Qwen provider dan gateway dengan timeout/retry, autentikasi backend opsional untuk self-hosted, serta validasi `CaseExtraction`. Mock tests memverifikasi request payload, Authorization, error mapping, invalid JSON, dan schema tanpa memerlukan API key atau koneksi eksternal.

Diagnostic live menemukan mode thinking menghabiskan seluruh 512 token output sebagai reasoning sehingga `message.content` kosong dengan `finish_reason=length`. Request diperbaiki menggunakan `reasoning_effort=none`, token smoke 1024, prompt `qwen-smoke-v2`, serta pemetaan evidence sintetis `Batuk=E_201` yang eksplisit. Parser tetap menolak output kosong atau malformed; tidak ada pelonggaran validasi.

Live smoke test kemudian berhasil menggunakan `qwen4-35b-a3b`: `CaseExtraction` valid memuat `E_201=yes`, `duration=dua hari`, `initial_diagnosis=null`, dan `red_flags=[]`. Sebanyak 134 tests lulus pada verifikasi tersebut. Hasil ini adalah verifikasi konektivitas dan kontrak structured output, bukan evaluasi kualitas model atau direct LLM baseline. Integrasi gateway ke intake case dilakukan pada AI-5e1 dan final test tetap terkunci.

## Korpus dan retrieval AI-5c

AI-5c menambahkan loader manifest dan dokumen lokal, validasi review/reviewer/checksum/path, chunking deterministik dengan offset, retrieval TF-IDF cosine, tie-breaking berdasarkan `chunk_id`, serta CLI `dxclinic-corpus`. Mode `require_frozen` menolak korpus draft untuk penggunaan evaluasi. Hash manifest menjadi `ArtifactVersion` korpus dan mengikat checksum sumber serta konfigurasi chunking/retrieval.

Pengujian end-to-end lokal memverifikasi bahwa query memperoleh excerpt dan provenance dari dokumen yang benar, hasil tanpa kecocokan mengembalikan evidence kosong, dan checksum/review yang tidak valid ditolak. Dokumen pengujian bersifat nonklinis dan sementara; belum ada korpus medis baru yang dikurasi. Hasil ini adalah verifikasi fungsi retrieval, bukan metrik evidence faithfulness, citation accuracy, atau manfaat klinis. Retrieval dan gateway kemudian dihubungkan secara internal melalui grounded report generator pada AI-5d, tetapi belum ke alur case aktif. Direct LLM baseline dan evaluasi RAG tetap menjadi tahap berikutnya. Final test tetap terkunci.

## Grounded report AI-5d

AI-5d1 menyediakan kontrak report dengan sections, sitasi, provenance, dan disclaimer tetap. AI-5d2 menambahkan validasi sitasi terhadap retrieval aktual serta versi/checksum korpus. AI-5d3 menambahkan prompt builder dan generator berbasis gateway Qwen dengan `response_schema=grounded_report`. Generator hanya menerima draft sections dari model, kemudian membentuk provenance/disclaimer dari data aplikasi dan menjalankan validasi grounding.

Mock tests memverifikasi prompt, structured output, penolakan provenance/disclaimer dari model, sitasi yang tidak diambil atau diubah, dan laporan uncertainty tanpa evidence. AI-5d4 menambahkan live smoke `backend/scripts/grounded_report_smoke.py` yang berhasil menghasilkan report dengan sitasi tervalidasi menggunakan `qwen4-35b-a3b` dan korpus dokumentasi sintetis nonklinis. AI-5d5 menyelaraskan dokumentasi arsitektur, kontrak, keselamatan, demo, dan pembagian kerja.

Penutupan AI-5d mencakup 157 Python tests yang lulus serta live smoke yang berhasil. Hasil ini memverifikasi kontrak dan integrasi internal, bukan kualitas medis, evidence faithfulness, atau citation accuracy semantik. Endpoint/UI case belum diubah; integrasi dilakukan pada AI-5e, evaluasi kualitas pada AI-5f, dan final test tetap terkunci.

## Integrasi ekstraksi AI-5e1

`QwenCaseExtractor` menghubungkan gateway ke `PATCH /cases/{case_id}/intake` dengan prompt `case-extraction-v1`. Field teks dideidentifikasi sebelum request, codebook 223 evidence dibaca lazy dari active-learning artifact, dan nilai `unknown` tidak diubah menjadi jawaban pasti. Red-flag exit tidak memanggil extractor. Error dipetakan ke `503 LLM_UNAVAILABLE` atau `502 LLM_INVALID_OUTPUT` tanpa fallback ke findings contoh.

Integration dan privacy tests menggunakan dependency override serta mock gateway; tidak ada live endpoint call pada tahap ini. Full regression mencapai 167 tests yang lulus. Integrasi grounded report ke alur case tetap dikerjakan pada AI-5e2 dan final test tetap terkunci.

## Integrasi grounded report AI-5e2

`CaseReportService` menghubungkan retrieval dan `GroundedReportGenerator` ke `GET /cases/{case_id}/second-opinion-brief`. `GroundedSecondOpinionBrief` mempertahankan field response lama serta menambahkan `grounded_report_status` dan `grounded_report`. Tanpa `DXCLINIC_CORPUS_MANIFEST_PATH`, response secara eksplisit berstatus `not_configured`; report yang berhasil divalidasi berstatus `ready`.

Service mendeidentifikasi intake sebelum retrieval/generasi dan baru dipanggil setelah analisis diterima. Error korpus, provider, dan grounding dipetakan ke response aman. Integration tests memakai korpus lokal aktual dengan provider mock serta HTTP case flow; tidak ada live endpoint call pada tahap ini. Full regression mencapai 175 tests yang lulus. Evaluasi kualitas RAG tetap pada AI-5f dan final test tetap terkunci.

## Verifikasi full pipeline AI-5e3

`backend/tests/test_full_pipeline.py` memverifikasi alur HTTP intake → Qwen case extraction mock → koreksi findings → pertanyaan → analisis → grounded report. Test memastikan provenance learning core tetap dipertahankan, sitasi dan provenance report valid, serta identitas tidak muncul pada prompt ekstraksi maupun report.

Regression tambahan mencakup schema OpenAPI untuk `GroundedSecondOpinionBrief`, ketiadaan field kredensial, sanitasi `LLM_INVALID_OUTPUT`/`LLM_UNAVAILABLE`, dan red-flag exit tanpa memanggil provider ekstraksi/report. Seluruh provider menggunakan mock; tidak ada live call. Full regression mencapai 180 tests yang lulus dan final test tetap terkunci.

## Penutupan AI-5e4

AI-5e1 menghubungkan ekstraksi Qwen yang terdeidentifikasi ke intake. AI-5e2 menghubungkan retrieval dan grounded report ke brief case dengan status konfigurasi eksplisit. AI-5e3 memverifikasi full HTTP pipeline, OpenAPI, privacy, sanitasi error, dan red-flag bypass. AI-5e4 menyelaraskan kontrak, arsitektur, demo, backend guide, dan checklist tim.

Penutupan mencakup 180 Python tests yang lulus. Flutter tests/analyze juga lulus pada verifikasi perluasan response AI-5e2. Live smoke ekstraksi dan report telah berhasil pada AI-5b/AI-5d; endpoint case diuji dengan provider mock. Korpus medis resmi, koneksi active-question selector, persistensi PostgreSQL, dan tampilan khusus grounded report di Flutter tetap menjadi pekerjaan integrasi berikutnya. Evaluasi kualitas RAG dilakukan pada AI-5f dan final test tetap terkunci.

## Harness evaluasi RAG AI-5f1

`dxclinic_ai.evaluation.rag` menyediakan harness berpasangan untuk direct LLM versus RAG. Citation accuracy mencocokkan ID dan excerpt dengan retrieval aktual; unsupported findings dibandingkan dengan confirmed findings. Evidence faithfulness hanya menggunakan `FaithfulnessReview` manusia per sistem/section, bukan kecocokan leksikal otomatis.

Harness menolak case yang tidak berpasangan, output/review duplikat, review di luar section, dan versi yang tidak konsisten. Metrik tanpa sitasi atau review menghasilkan `null`, bukan skor sempurna. Calibration ditolak untuk seleksi RAG, sedangkan test memerlukan unlock protokol. Delapan tests dengan fixture nonklinis lulus. Tahap ini belum menjalankan model atau menghasilkan metrik kualitas aktual; hal tersebut dilakukan pada AI-5f2.

## Evaluasi aktual AI-5f2 — menunggu aset dan review

`rag_runner.py` dan CLI `dxclinic-rag-eval` telah ditambahkan untuk memuat vignettes, outputs, faithfulness reviews, serta failure records dan menulis manifest reprodutif dengan checksum input. Failure taxonomy mencakup extraction error, diagnosis missing, overconfidence, red flag missed, retrieval error, report unfaithful, citation incorrect, dan unsupported finding. Tanpa records, taxonomy ditandai `not_recorded`.

Evaluasi klinis aktual **belum selesai** karena vignette development approved, korpus medis approved, dan review manusia belum tersedia. Commit 1 perbaikan telah menambahkan generator `derived_synthetic` dan menghasilkan delapan draft dari DDXPlus train dengan provenance serta checksum tervalidasi. Draft berstatus `pending` di `artifacts/vignettes` dan belum menjadi data evaluasi reviewed. Commit 2 menambahkan ingestion HTML/plain-text dan registry dua kandidat CDC; keduanya berhasil diunduh dengan atribusi/checksum tetapi tetap `pending` dan ditolak loader. Commit 3 menambahkan review pack dan apply-tool; kedelapan keputusan masih pending sehingga belum ada vignette approved. Enam test generator, enam test ingestion, enam test review, dan lima test runner memverifikasi kontrak; hasil tersebut bukan metrik kualitas model. Tidak ada live provider call. Held-out test tetap terkunci.

## Parameter awal yang ditetapkan

Parameter berikut disetujui koordinator pada 2026-12-26 untuk proof-of-concept pada data sintetis. Nilai ini merupakan acceptance criteria yang dapat menghasilkan kegagalan evaluasi, bukan klaim bahwa sistem telah memenuhi keselamatan klinis.

| Parameter | Nilai | Makna |
| --- | ---: | --- |
| `conformal.alpha` | 0.10 | Target coverage 0.90 pada kondisi kalibrasi yang sesuai |
| `information_gain_weight` | 1.0 | Bobot dasar expected information gain |
| `disagreement_weight` (`λ`) | 1.0 | Bobot penyelesaian disagreement dua lintasan |
| `red_flag_weight` (`μ`) | 2.0 | Bobot relevansi red flag dua kali bobot dasar |
| `epsilon` (`ε`) | 1e-6 | Stabilitas numerik penyebut fungsi akuisisi |
| Normalisasi komponen pertanyaan | Min-max per kasus | Menyamakan skala IG, disagreement, red flag, dan cost menjadi [0, 1]; zero-range menghasilkan 0 |
| `red_flag_sensitivity_min` | 0.99 | Minimal sensitivitas red flag yang diterima |
| `missed_emergency_rate_max` | 0.01 | Maksimum missed emergency rate yang diterima |
| `calibration_error_max` | 0.05 | Maksimum expected calibration error dengan 10 bin |
| `selective_risk_max` | 0.10 | Maksimum top-1 error pada subset yang tidak abstain |

Nilai parameter telah diterapkan pada `ai/configs/evaluation/protocol.yaml` dan `ai/configs/experiments/full_system.yaml`. Final test tetap terkunci sampai baseline dapat direproduksi, versi model/prompt/kalibrasi/korpus dibekukan, dan keputusan review keselamatan dicatat. Perubahan parameter mengikuti aturan versi dan post-hoc evaluation.

## Metrik

- Diferensial: top-1/top-k recall, macro-F1, Brier score, dan efisiensi komputasi.
- Dual-pass: perubahan akurasi, rank shift, dan sensitivitas framing.
- Pertanyaan: recall per jumlah pertanyaan dan beban pengguna.
- Ketidakpastian: coverage, ukuran prediction set, selective risk, dan abstention rate.
- Keselamatan: red-flag sensitivity dan missed emergency rate.
- RAG/laporan: evidence faithfulness, ketepatan sitasi, dan temuan yang tidak didukung sumber.
- Interaksi: koreksi ekstraksi, completion rate, keterbacaan, dan pemahaman batas sistem.

Gunakan bootstrap pada tingkat kasus untuk confidence interval 95%. Beberapa evaluasi dari kasus yang sama tidak diperlakukan sebagai observasi independen; gunakan perbandingan berpasangan bila model diuji pada kasus yang sama.

## Aturan seleksi model

1. Terapkan ambang keselamatan dan kalibrasi yang ditetapkan sebelum test.
2. Bandingkan top-k recall, macro-F1, Brier score, dan efisiensi pada partisi yang sama.
3. Model yang lebih kompleks harus memberi peningkatan terukur tanpa menurunkan metrik keselamatan.
4. Jika hasil setara, pilih model yang lebih sederhana dan mudah diaudit.

## Kriteria keberhasilan teknis

- Aplikasi dapat dijalankan end-to-end pada kasus uji.
- Model learning dan seluruh konfigurasi eksperimen dapat direproduksi.
- Full system menunjukkan manfaat terukur terhadap sedikitnya satu baseline tanpa menurunkan metrik keselamatan yang telah ditetapkan sebelum pengujian.

## Pelaporan

Catat failure taxonomy: ekstraksi salah, diagnosis benar tidak muncul, overconfidence, red flag terlewat, retrieval salah, dan laporan tidak setia pada sumber. Laporkan hasil negatif dan kondisi kegagalan setiap modul, termasuk jika model sederhana mengungguli model yang lebih kompleks. Evaluasi pengguna bersifat formatif, bukan clinical trial. Penilaian klinis terhadap vignette hanya dilakukan oleh reviewer yang kompeten apabila tersedia.
