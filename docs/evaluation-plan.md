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
