# Lacta-Predict

Aplikasi web (PWA) prediksi produksi susu sapi perah berbasis Machine Learning. Peternak mencatat **log harian per sapi** (produksi susu, konsumsi pakan DMI, suhu, dan kelembaban kandang); backend AI memprediksi produksi **H+1 s.d. H+3**, memberikan **peringatan dini** saat produksi diperkirakan turun tajam, serta mengelompokkan sapi ke **3 segmen performa** (K-Means).

> Tidak ada rumus prediksi lokal di aplikasi: seluruh hasil prediksi berasal langsung dari model AI di backend. Jika backend atau database tidak terjangkau, aplikasi menampilkan status galat yang jelas, bukan angka palsu.

---

## Arsitektur Sistem

```text
Browser / HP (PWA)  ──►  Vercel (web statis dari folder www/)
        │
        ├──►  Firebase Auth        : login email + kata sandi (wajib verifikasi email)
        ├──►  Supabase (PostgREST) : tabel profiles, cattle, daily_logs, predictions
        └──►  Backend Flask (Render) ──► POST /predict ──► model .joblib (GBR + K-Means)
```

* **Backend AI aktif (Render):** `https://lacta-predict.onrender.com`
* **Cek status / *warm-up* sebelum demo:** `https://lacta-predict.onrender.com/health` → `{"models_loaded": true, "status": "ok"}`
  *(Paket gratis Render tidur setelah ±15 menit tidak dipakai; buka `/health` 5–10 menit sebelum presentasi agar respons pertama langsung cepat.)*

---

## Fitur Utama

* **Autentikasi Akun (Firebase Auth):** registrasi, login, reset kata sandi, dan verifikasi email wajib; data ternak dipisah per akun.
* **Tambah Sapi:** mencatat kelompok genetik (`Local`, `HF50`, `HF62.5`, `HF75`, `HF87.5`), umur (bulan), tahap laktasi (`Awal`/`Tengah`/`Akhir`), serta kondisi awal.
* **Catat Log Harian (`daily_logs`):** pencatatan harian untuk sapi yang sudah terdaftar (`1 log = 1 baris` di Supabase). Prediksi otomatis berubah mengikuti log terbaru **tanpa perlu melatih ulang model setiap malam**. Dilengkapi pratinjau THI & efisiensi pakan, peringatan nilai di luar rentang data latih, serta penyimpanan sementara saat offline.
* **Dashboard & Hasil Prediksi:** perkiraan produksi besok (H+1), proyeksi tren 3 hari (H+1 s.d. H+3), peringatan dini, alasan prediksi berbasis faktor input, dan segmen performa K-Means.

---

## Ringkasan Model & Verifikasi (Revisi Progrep)

Model dilatih menggunakan dataset `lacta_predict_dataset_clean_v2.csv` (**2.250 baris**). Seluruh laporan verifikasi detail dan grafik untuk presentasi tersedia di folder `lacta-predict-backend/laporan/` (dihasilkan lewat `python analisis_model.py`).

### 1. Prediksi Produksi — Gradient Boosting Regressor (300 Pohon)

* **Evaluasi Data Uji (H+1):** **MAPE `9,98%`** (mengalahkan baseline naif `12,93%`), **MAE `0,45 L`**, **RMSE `0,57 L`**, **R² `0,952`**.
* **Proyeksi H+2 & H+3:** dihitung secara **rekursif** (prediksi H+1 menjadi input `prev_milk_yield_l` untuk H+2, dst.) sebagai indikasi tren.
* **Verifikasi Struktur Pohon:** ekspor pohon ke-1 dalam satuan asli (`export_text` & `plot_tree`), verifikasi penjumlahan 300 pohon sama dengan output model, *feature/permutation importance* (fitur terkuat: `dmi_kg`, `prev_milk_yield_l`, `genetic_group`), uji *what-if*, serta **pohon tunggal penjelas (*surrogate* kedalaman 3, R² `0,957` terhadap GBR)**.
* 📄 Laporan lengkap: [`lacta-predict-backend/laporan/2_gbr_pohon_keputusan.md`](lacta-predict-backend/laporan/2_gbr_pohon_keputusan.md)

### 2. Segmentasi Performa — K-Means (3 Klaster)

Fitur klaster: `feed_efficiency_prev`, `dmi_kg`, dan `prev_milk_yield_l` (distandarkan dengan `StandardScaler`). **Silhouette = `0,525`**, kecocokan **`100%`** dengan `segmen_nama` dataset, dan **9/9 uji kewajaran lolos**:

| Segmen Performa | Jumlah (`n`) | Produksi Kemarin (L) | Pakan DMI (kg) | Efisiensi Rata-rata |
|---|---:|---|---|---:|
| **Performa Rendah (Prioritas)** | 456 | 0,25–3,07 (rata-rata 1,39) | 3,99–8,64 (rata-rata 6,07) | 0,23 L/kg |
| **Performa Rata-rata** | 1.156 | 3,12–7,13 (rata-rata 5,25) | 6,24–12,70 (rata-rata 9,78) | 0,54 L/kg |
| **Performa Tinggi** | 638 | 6,46–12,35 (rata-rata 8,35) | 9,40–15,97 (rata-rata 12,67) | 0,66 L/kg |

* 📄 Laporan lengkap: [`lacta-predict-backend/laporan/1_kmeans_cek_manual.md`](lacta-predict-backend/laporan/1_kmeans_cek_manual.md)

### 3. Alur & Format Input Model (`daily_logs`)

* Aplikasi menyimpan input harian (`prev_milk_yield_l`, `dmi_kg`, `suhu_c`, `kelembapan_pct`) ke tabel `daily_logs`, lalu memanggil `POST /predict`.
* Backend menggabungkan log terbaru dengan atribut sapi (`cattle`) menjadi **9 fitur** (termasuk `thi_score` dan `feed_efficiency_prev` yang dihitung otomatis) → diubah pipeline menjadi **15 nilai numerik** (7 *z-score* + 8 *one-hot*) sebelum masuk ke model.
* 📄 Laporan lengkap: [`lacta-predict-backend/laporan/3_format_input_model.md`](lacta-predict-backend/laporan/3_format_input_model.md)

---

## Struktur Proyek

```text
lacta-predict/
├── index.html                           # seluruh layar: login, beranda, ternak, tambah sapi, catat harian, hasil, akun
├── login.html                           # halaman login mandiri (Firebase Auth)
├── css/style.css                        # tampilan responsif + mode terang/gelap + animasi
├── js/
│   ├── app.js                           # logika UI, data ternak per akun, form Tambah Sapi & Catat Harian
│   ├── supabase-sync.js                 # simpan ke Supabase -> panggil POST /predict -> tampilkan hasil
│   ├── supabase-config.js               # URL Supabase, kunci anon, dan apiBase backend Render
│   ├── auth.js                          # alur login, daftar, verifikasi email, dan reset sandi
│   └── firebase-config.js               # konfigurasi proyek Firebase Auth
├── sw.js, manifest.webmanifest, icons/  # konfigurasi PWA (network-first + cadangan offline)
├── scripts/copy-www.js                  # menyalin aset web ke www/ (dipakai Vercel & Capacitor)
├── vercel.json, .vercelignore           # konfigurasi deploy frontend ke Vercel
├── render.yaml                          # konfigurasi Blueprint deploy backend AI ke Render
├── PANDUAN_CMD.md                       # panduan deploy Vercel, Render, analisis model, dan build APK
└── lacta-predict-backend/               # training model, API Flask, skema SQL Supabase, laporan analisis dosen
```

---

## Cara Menjalankan

* **Web Produksi (Vercel):** deploy otomatis setiap `git push` ke branch `main`. Panduan lengkap di [`PANDUAN_CMD.md`](PANDUAN_CMD.md).
* **Web Lokal:** jalankan `npx serve . -l 5173`, lalu buka `http://localhost:5173`.
* **Backend & Analisis Model:** panduan lengkap di [`lacta-predict-backend/README.md`](lacta-predict-backend/README.md).
* **APK Android (opsional):** `npm install && npm run cap:sync:android && npm run cap:open:android` (memerlukan Android Studio).

---

## Catatan Keamanan & Pemeliharaan

* `js/supabase-config.js` hanya boleh berisi kunci **`anon`** Supabase. Kunci **`service_role`** hanya disimpan di environment backend (`.env` lokal / Environment Variables Render) dan tidak pernah di-commit ke repositori.
* Policy RLS Supabase saat ini masih menggunakan **mode uji coba** (`anon` diizinkan menulis). Untuk pemakaian produksi penuh, aktifkan integrasi Firebase Third-Party Auth di Supabase dan perketat RLS per `farmer_id`.
* Setelah mengubah file web untuk build APK: jalankan `npm run cap:sync:android`. Untuk versi web, Vercel otomatis melakukan build ulang setiap ada commit baru di `main`.
