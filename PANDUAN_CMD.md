# Panduan Eksekusi Lacta-Predict lewat CMD (Windows)

Prioritas: **1) Web di Vercel**, 2) APK Android. (iOS tidak dipakai.)

```
HP / laptop (browser)  ──►  Vercel (file web statis: index.html, js/, css/)
        │
        ├──►  Supabase (tabel cattle, daily_logs, predictions)          ← kunci anon
        └──►  Backend AI rekan kelompok (Flask, POST /predict) via Cloudflare Tunnel
                 └─ baca log TERBARU di daily_logs → model .joblib → tulis ke predictions
```

Alamat backend (`apiBase`) ada di **`js/supabase-config.js` (folder root)**, dan itu file yang ikut ter-deploy.
Isinya dikelola rekan kelompok; panduan ini tidak mengubahnya.

---

## 1. Deploy ke Vercel (prioritas)

Repo sudah ada di GitHub, jadi cara termudah adalah lewat dashboard Vercel:

1. Push perubahan terbaru ke GitHub (lihat bagian 6).
2. Buka https://vercel.com → **Add New… → Project** → pilih repo `lacta-predict` → **Import**.
3. Biarkan pengaturan apa adanya. `vercel.json` sudah mengatur:
   * Build Command: `node scripts/copy-www.js` (menyalin file web ke `www/`)
   * Output Directory: `www`
   * Install Command: dilewati (tidak perlu `npm install`)
4. **Deploy** → dapat URL `https://<nama>.vercel.app`.
5. Setiap `git push` ke branch utama = deploy ulang otomatis (±30 detik).

Alternatif lewat CLI (tanpa dashboard):
```bat
cd C:\Users\Admin\work\lacta-predict
npm install -g vercel
vercel login
vercel            :: deploy pratinjau (pertama kali: jawab pertanyaan, terima default)
vercel --prod     :: deploy produksi
```
`.vercelignore` memastikan folder `lacta-predict-backend\` (termasuk `.env` berisi kunci service_role),
`android\`, `ios\`, dan `node_modules\` **tidak** ikut terunggah.

### Setelah deploy pertama (sekali saja)
* **Firebase Console → Authentication → Settings → Authorized domains → Add domain** →
  `<nama>.vercel.app`. (Login email+sandi tetap jalan tanpa ini, tetapi sebaiknya didaftarkan.)
* **Rekan pemegang backend**: pastikan `ALLOWED_ORIGINS` di `.env` backend berisi `*` atau
  `https://<nama>.vercel.app`. Kalau tidak, browser memblokir `POST /predict` (galat CORS di Console).
* Halaman Vercel = HTTPS, jadi `apiBase` juga **wajib HTTPS** (URL Cloudflare Tunnel sudah HTTPS).

### Cek cepat hasil deploy
```bat
curl -I https://<nama>.vercel.app/
curl -I https://<nama>.vercel.app/sw.js
curl -I https://<nama>.vercel.app/icons/icon-512.png
```
Semua harus `HTTP/1.1 200`. Lalu buka URL di HP → login → **Data Ternak** → **+ Catat** pada salah satu sapi.

> Service worker sekarang **network-first**: setelah deploy baru, cukup muat ulang halaman satu kali.
> Kalau tetap tampil versi lama: Chrome → ⋮ → Settings → Site settings → hapus data situs, atau
> DevTools → Application → Service Workers → *Unregister*.

### Kalau URL tunnel rekan berganti
URL `trycloudflare.com` berubah setiap kali tunnel dijalankan ulang. Rekan cukup mengganti `apiBase` di
`js\supabase-config.js` (root), lalu commit + push → Vercel deploy ulang otomatis.

> Catatan: di zip (7), `js\supabase-config.js` dan `www\js\supabase-config.js` berisi `apiBase` **berbeda**.
> Vercel dan `npm run cap:sync:android` memakai versi **root**. Samakan dengan URL rekan yang sedang aktif.

---

## 1b. Backend AI di Render (URL tetap, laptop boleh mati)

`render.yaml` di root repo sudah berisi semua pengaturan (folder `lacta-predict-backend`, gunicorn,
`/health`, variabel lingkungan). Sekali saja:

1. Push repo ke GitHub (bagian 6).
2. https://render.com → **Sign in with GitHub** → **New + → Blueprint** → pilih repo `lacta-predict` → **Connect**.
3. Render meminta nilai **`SUPABASE_KEY`**: tempel kunci **service_role** dari `lacta-predict-backend\.env`
   (baris `SUPABASE_KEY=`). `ADMIN_TOKEN` dibuat otomatis (lihat di tab **Environment**).
4. **Apply** → tunggu build ±3–5 menit sampai status **Live**. URL: `https://lacta-predict-api.onrender.com`
   (bisa sedikit berbeda; lihat di bagian atas halaman layanan).
5. Cek: buka `https://<url-render>/health` → `{"models_loaded": true, "status": "ok"}`.
6. Ganti `apiBase` di `js\supabase-config.js` (root) dengan URL Render, lalu:
   ```bat
   node scripts/copy-www.js
   git add -A
   git commit -m "apiBase ke Render"
   git push
   ```

Catatan paket gratis: layanan **tidur** setelah 15 menit tanpa permintaan; permintaan pertama sesudahnya
butuh ±30–50 detik. Sebelum demo, buka `/health` dulu. Setiap `git push` = backend ikut deploy ulang.
Bila model dilatih ulang dengan scikit-learn versi lain, samakan `scikit-learn==` di `requirements.txt`.

---

## 2. Fitur Catat Harian (log per sapi)

Alur di aplikasi:
1. **Data Ternak** → tombol **+ Catat** di samping sapi, atau layar **Hasil Prediksi** → **+ Catat Log Harian**.
2. Isi tanggal (default hari ini), **produksi susu hari ini**, **pakan DMI**, **suhu**, **kelembaban**;
   tahap laktasi & umur bisa diperbarui di form yang sama.
3. **Simpan Log & Prediksi AI** → 1 baris masuk ke `daily_logs` → `POST /predict` → hasil H+1..H+3 tampil.

Model **tidak** dilatih ulang tiap malam: prediksi berubah karena backend selalu memakai log **terbaru**.
Format kolom & contoh angka lengkap: `lacta-predict-backend\laporan\3_format_input_model.md`.

Perilaku penting:
* Log disimpan di perangkat dulu. Kalau sinyal/Supabase gagal, log ditandai **Belum terkirim** dan
  terkirim otomatis saat berikutnya (simpan log lagi atau ketuk kartu prediksi).
* Membuka sapi **tidak** lagi mengirim log duplikat (bug versi sebelumnya).
* Nilai di luar rentang dataset (mis. suhu > 33,6 °C) tetap diterima, tetapi muncul peringatan kuning.

Verifikasi di Supabase → **SQL Editor**:
```sql
select tanggal, prev_milk_yield_l, dmi_kg, suhu_c, kelembapan_pct, created_at
from daily_logs order by created_at desc limit 10;

select cattle_id, tanggal_prediksi, prediksi_volume_susu, segmen_performa, peringatan_dini
from predictions order by created_at desc limit 9;
```

### Policy Supabase tambahan (opsional, sekali)
Jalankan ulang **Bagian C** di `lacta-predict-backend\supabase_setup.sql` agar:
* perubahan **tahap laktasi/umur** dari form log tersimpan di tabel `cattle` (`demo anon update cattle`);
* bila unique index `(cattle_id, tanggal)` diaktifkan, catat ulang tanggal yang sama menjadi koreksi.
Tanpa policy ini aplikasi tetap jalan dan menampilkan pesan bahwa perubahan ditolak server.

---

## 3. Analisis model untuk dosen (K-Means & pohon Gradient Boosting)

Hanya membaca CSV + file model. Tidak menyalakan server, tidak menyentuh Supabase/`.env`.
```bat
cd C:\Users\Admin\work\lacta-predict\lacta-predict-backend
.venv\Scripts\activate
pip install matplotlib          :: sekali, untuk gambar pohon & sebaran klaster
python analisis_model.py
start laporan
```
Isi folder `laporan\`:

| File | Isi |
|---|---|
| `1_kmeans_cek_manual.md` | rentang min/P25/median/maks tiap segmen, centroid, cek kewajaran, cocok dengan `segmen_nama`, silhouette per segmen, contoh sapi di perbatasan |
| `2_gbr_pohon_keputusan.md` | rumus 300 pohon, verifikasi penjumlahan pohon, pohon ke-1 (`export_text`, satuan asli) + cek tiap daun ke data training, importance, uji what-if, pohon penjelas (surrogate) |
| `3_format_input_model.md` | format input dari app → Supabase → 9 fitur → 15 angka masuk pohon → hasil H+1..H+3 |
| `kmeans_sebaran.png`, `gbr_pohon_1.png`, `pohon_surrogate.png` | gambar untuk slide |

---

## 4. Latih ulang model (bila dataset berubah)

```bat
cd C:\Users\Admin\work\lacta-predict\lacta-predict-backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy "D:\Downloads\lacta_predict_dataset_clean_v2.csv" data\
python train_model.py
python analisis_model.py
python -m pytest -q tests
```
Kirim file `models\*.joblib` yang baru ke rekan pemegang backend (atau commit), lalu backend di-restart.

---

## 5. APK Android (sekunder)

Butuh **Android Studio** (berisi Android SDK). `local.properties` di zip lama menunjuk SDK di komputer lain;
Android Studio akan membuatnya ulang saat proyek dibuka.
```bat
cd C:\Users\Admin\work\lacta-predict
npm install
npm run cap:sync:android          :: = node scripts\copy-www.js && npx cap sync android
npm run cap:open:android          :: Android Studio: Build > Build Bundle(s)/APK(s) > Build APK(s)
```
Hasil: `android\app\build\outputs\apk\debug\app-debug.apk`.

Alternatif tanpa Android Studio: setelah deploy Vercel, buka https://www.pwabuilder.com → masukkan URL
`https://<nama>.vercel.app` → **Package for stores → Android** → unduh APK.

---

## 6. Simpan ke GitHub (dijalankan sendiri)

```bat
cd C:\Users\Admin\work\lacta-predict
git status
git add -A
git commit -m "Catat log harian per sapi, analisis model, deploy Vercel"
git push
```
`.env` sudah di-`.gitignore`; jangan pernah commit kunci **service_role**.

---

## 7. Uji kondisi error

| Kondisi | Yang tampil di aplikasi |
|---|---|
| Backend/tunnel mati | "Gagal terhubung ke server AI" (timeout 45 dtk). Log tetap tersimpan; ketuk kartu prediksi untuk coba lagi |
| Supabase tidak terjangkau | Log ditandai **Belum terkirim** di Riwayat Log, lalu terkirim otomatis berikutnya |
| CORS backend menolak domain Vercel | Galat jaringan di Console browser → minta rekan set `ALLOWED_ORIGINS` |
| Config masih placeholder | "Server AI belum dikonfigurasi" |
| Belum login | "Login diperlukan untuk AI" |
| Tanggal masa depan / DMI 0 / kolom kosong | Ditolak di form dengan pesan merah |
