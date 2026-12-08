# 3. Format Input yang Masuk ke Model

## 3a. Arti satu baris `daily_logs`

Satu baris log harian = kondisi sapi **pada tanggal itu**. Model memakai baris TERBARU per sapi (urut `tanggal` lalu `created_at`) untuk memprediksi produksi **besok (H+1)**, lalu H+2 dan H+3 secara rekursif. Karena itu prediksi berubah setiap kali log harian baru dicatat — **model tidak perlu dilatih ulang tiap malam**.

| Kolom dataset | Diisi peternak di app | Catatan |
|---|---|---|
| `prev_milk_yield_l` | Produksi susu hari ini (L) | Di dataset ini = produksi hari sebelum target. Produksi hari ini menjadi "prev" untuk prediksi besok. |
| `dmi_kg` | Pakan bahan kering hari ini (kg) | |
| `suhu_c`, `kelembapan_pct` | Suhu & kelembaban kandang hari ini | Dipakai sebagai perkiraan kondisi besok. |
| `milk_yield_l` | — (tidak diisi) | Ini yang DIPREDIKSI model. |

## 3b. Data yang dikirim aplikasi ke Supabase (contoh)

```json
// tabel cattle (sekali, saat sapi didaftarkan)
{"tag_nomor_sapi": "Sapi A-017", "genetic_group": "HF75", "usia": 52, "tahap_laktasi": "Tengah"}

// tabel daily_logs (setiap catat harian)
{"cattle_id": "<uuid sapi>", "tanggal": "2026-12-01", "prev_milk_yield_l": 8.2, "dmi_kg": 12.4, "suhu_c": 26.5, "kelembapan_pct": 70}
```

Lalu aplikasi memanggil backend: `POST /predict {"cattle_id": "<uuid sapi>"}` (header `Authorization: Bearer <token Firebase>`).

## 3c. Baris fitur yang dibentuk backend (9 kolom, urutan WAJIB sama dengan training)

| # | Kolom fitur | Satuan | Sumber | Keterangan | Nilai contoh |
|---|---|---|---|---|---|
| 1 | prev_milk_yield_l | L | daily_logs.prev_milk_yield_l | produksi susu yang DIUKUR hari ini | 8,200 |
| 2 | dmi_kg | kg | daily_logs.dmi_kg | pakan bahan kering hari ini | 12,400 |
| 3 | usia_bulan | bulan | cattle.usia | umur sapi | 52,000 |
| 4 | suhu_c | °C | daily_logs.suhu_c | suhu kandang hari ini | 26,500 |
| 5 | kelembapan_pct | % | daily_logs.kelembapan_pct | kelembaban kandang hari ini | 70,000 |
| 6 | thi_score | - | DIHITUNG backend | (1,8T+32) − (0,55 − 0,0055·RH)(1,8T − 26) | 76,120 |
| 7 | feed_efficiency_prev | L/kg | DIHITUNG backend | prev_milk_yield_l / dmi_kg | 0,661 |
| 8 | genetic_group | kategori | cattle.genetic_group | Local / HF50 / HF62.5 / HF75 / HF87.5 | HF75 |
| 9 | tahap_laktasi | kategori | cattle.tahap_laktasi | Awal / Tengah / Akhir | Tengah |

## 3d. Setelah praproses pipeline (15 angka yang benar-benar masuk ke pohon)

7 fitur numerik → z-score `(x − rata-rata training) / simpangan baku`; 2 fitur kategori → one-hot (0/1).

| Kolom setelah transformasi | Nilai |
|---|---|
| prev_milk_yield_l | 1,1066 |
| dmi_kg | 1,0276 |
| usia_bulan | -0,1382 |
| suhu_c | -0,0929 |
| kelembapan_pct | -0,2721 |
| thi_score | -0,1364 |
| feed_efficiency_prev | 0,9020 |
| genetic_group=Local | 0,0000 |
| genetic_group=HF50 | 0,0000 |
| genetic_group=HF62.5 | 0,0000 |
| genetic_group=HF75 | 1,0000 |
| genetic_group=HF87.5 | 0,0000 |
| tahap_laktasi=Awal | 0,0000 |
| tahap_laktasi=Tengah | 1,0000 |
| tahap_laktasi=Akhir | 0,0000 |

## 3e. Hasil untuk contoh ini

| Horizon | Tanggal | Prediksi (L) | Turun vs hari ini | Peringatan (≥ 10%) |
|---|---|---|---|---|
| H+1 | 2026-12-02 | 7,66 | 6,5% | tidak |
| H+2 | 2026-12-03 | 7,10 | 13,5% | YA |
| H+3 | 2026-12-04 | 7,15 | 12,8% | YA |

* H+2 memakai prediksi H+1 sebagai `prev_milk_yield_l` (dan efisiensi pakan dihitung ulang); H+3 memakai H+2.
* Segmen K-Means dari `[efisiensi, DMI, produksi hari ini]` = `[0.661, 12.4, 8.2]` → **Performa Tinggi**.

## 3f. Validasi input di aplikasi (form Catat Harian)

Di luar rentang dataset, model tetap menghitung tetapi kurang bisa dipercaya (ekstrapolasi); form menampilkan peringatan kuning.

| Kolom | Ditolak bila | Rentang dataset (min – maks) |
|---|---|---|
| Produksi susu (L) | < 0 atau > 50 | 0,25 – 12,35 |
| Pakan DMI (kg) | ≤ 0 atau > 50 | 3,99 – 15,97 |
| Suhu (°C) | < 10 atau > 50 | 20,00 – 33,60 |
| Kelembaban (%) | < 0 atau > 100 | 60,00 – 84,90 |
| Tanggal | di masa depan | - |

## 3g. Catatan jujur soal H+2 / H+3

Dataset hanya punya satu lag (`prev_milk_yield_l`), jadi H+2 dan H+3 adalah **proyeksi rekursif**: prediksi dipakai lagi sebagai input. Proyeksi ini cenderung turun mendekati rata-rata kelompoknya (*regression to the mean*), sehingga sapi berproduksi tinggi bisa memicu peringatan di H+2/H+3 walaupun H+1 aman (seperti contoh di atas). Yang tervalidasi terhadap data hanya **H+1** (MAPE ≈ 10%). Saat dipresentasikan, jelaskan peringatan H+2/H+3 sebagai indikasi tren, bukan kepastian.

## Lampiran: rentang dataset

| Kolom | min | median | maks |
|---|---|---|---|
| prev_milk_yield_l | 0,25 | 5,53 | 12,35 |
| milk_yield_l | 0,25 | 5,44 | 12,27 |
| dmi_kg | 3,99 | 9,98 | 15,97 |
| suhu_c | 20,00 | 26,80 | 33,60 |
| kelembapan_pct | 60,00 | 71,50 | 84,90 |
| usia_bulan | 24,00 | 53,00 | 97,00 |
