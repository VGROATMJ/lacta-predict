# Lacta-Predict

Aplikasi web (PWA) prediksi produksi susu sapi perah. Peternak mencatat **log harian per sapi**
(produksi, pakan DMI, suhu, kelembaban); model Machine Learning di backend memprediksi produksi
**H+1 s.d. H+3**, memberi **peringatan dini** bila produksi diperkirakan turun, dan mengelompokkan sapi ke
**segmen performa** (K-Means).

```
Browser / HP  ──►  Vercel (web statis)
     ├──►  Supabase: cattle, daily_logs, predictions
     └──►  Backend Flask (POST /predict) ──► model .joblib (Gradient Boosting + K-Means)
```

Tidak ada rumus lokal di aplikasi: semua angka prediksi berasal dari model di backend. Bila backend atau
Supabase tidak terjangkau, aplikasi menampilkan status galat yang jelas, bukan angka palsu.

## Isi proyek

```
lacta-predict/
├── index.html              # semua layar: login, beranda, data ternak, tambah sapi, catat harian, hasil, akun
├── login.html              # halaman login mandiri (Firebase Auth)
├── css/style.css           # tampilan + mode terang/gelap + animasi
├── js/app.js               # UI, data ternak per akun, form Tambah Sapi & Catat Harian
├── js/supabase-sync.js     # simpan ke Supabase -> panggil POST /predict -> tampilkan hasil
├── js/supabase-config.js   # url Supabase, kunci anon, apiBase (alamat backend)
├── js/auth.js, js/firebase-config.js   # Firebase Auth (email + kata sandi)
├── sw.js, manifest.webmanifest, icons/  # PWA
├── vercel.json, .vercelignore           # deploy web ke Vercel
├── scripts/copy-www.js     # menyalin file web ke www/ (dipakai Vercel & Capacitor)
├── android/                # proyek Capacitor Android (opsional)
└── lacta-predict-backend/  # training model, API Flask, skema Supabase, analisis untuk dosen
```

## Menjalankan

* **Web (utama):** deploy ke Vercel. Langkah lengkap ada di [`PANDUAN_CMD.md`](PANDUAN_CMD.md), bagian 1.
* **Lokal:** `npx serve . -l 5173`, lalu buka `http://localhost:5173`.
* **APK Android:** `npm install && npm run cap:sync:android && npm run cap:open:android` (butuh Android Studio).
* **Backend & model:** lihat [`lacta-predict-backend/README.md`](lacta-predict-backend/README.md).

## Fitur

* Login Firebase (email + kata sandi, wajib verifikasi email); data ternak dipisah per akun.
* **Tambah Sapi**: kelompok genetik (Local/HF50/HF62.5/HF75/HF87.5), umur, tahap laktasi, dan kondisi awal.
* **Catat Harian** untuk sapi yang sudah terdaftar: 1 log = 1 baris `daily_logs`. Prediksi ikut berubah tiap
  log baru, tanpa melatih ulang model. Log tetap aman di perangkat saat offline dan dikirim belakangan.
* Hasil: prediksi besok, tren 3 hari, peringatan dini, alasan prediksi, segmen performa.

## Model (ringkas)

Dataset `lacta_predict_dataset_clean_v2.csv` (2.250 baris). Regresi Gradient Boosting (300 pohon) dengan
H+1 MAPE ≈ 10% dan R² ≈ 0,95; H+2/H+3 adalah proyeksi rekursif. K-Means 3 klaster cocok 100% dengan
`segmen_nama` dataset. Verifikasi manual klaster dan struktur pohon ada di
`lacta-predict-backend/laporan/` (dibuat dengan `python analisis_model.py`).

## Catatan

* `js/supabase-config.js` hanya boleh berisi kunci **anon** Supabase. Kunci **service_role** hanya di `.env` backend.
* RLS Supabase masih **mode uji coba** (anon boleh menulis). Perketat sebelum dipakai sungguhan.
* Setelah mengubah file web untuk APK: `npm run cap:sync:android`. Vercel deploy ulang otomatis setiap `git push`.
