# Pedoman kerja DxClinic

Proposal final “Proposal Project ALP AI App DxClinic - Group 8” adalah acuan utama produk dan evaluasi. Timeline pada sub-bab 2.3 adalah rencana awal yang dapat berubah mengikuti kondisi tim.

## Aturan repository

- Jangan pernah menjalankan `git commit` atau `git push` secara otomatis. Koordinator melakukan keduanya secara manual.
- Jangan membuat atau menyalin kredensial nyata. Gunakan file `.env.example` untuk nama variabel dan nilai lokal yang aman.
- Jangan memasukkan data pasien, dataset berlisensi, model besar, atau korpus yang tidak memiliki izin ke Git.
- Pertahankan pemisahan train, calibration, dan test pada tingkat kasus. Test set tidak boleh dipakai untuk pelatihan atau penyetelan.
- Perubahan arsitektur atau kontrak lintas komponen harus disertai pembaruan dokumen terkait di `docs/`.

## Batas produk

- DxClinic adalah pendamping telaah diagnosis dan penyiapan second opinion, bukan pengganti dokter atau penetap diagnosis final.
- Red-flag safety gate dan abstention memiliki prioritas di atas analisis generatif.
- Sistem tidak memberi resep, dosis, instruksi menghentikan obat, atau keputusan klinis mandiri.
- Identitas harus dihapus sebelum data dikirim ke penyedia eksternal. Tidak ada online learning otomatis dari data pengguna.

## Verifikasi dasar

```bash
python -m ruff check backend ai
python -m ruff format --check backend ai
python -m compileall -q backend/app ai/src
python -m pytest ai/tests backend/tests
dxclinic-data check-config
dxclinic-train --help
cd apps/mobile && flutter test && flutter analyze
```

Perintah commit/push tidak boleh ditambahkan ke script, hook, atau otomasi agen.
