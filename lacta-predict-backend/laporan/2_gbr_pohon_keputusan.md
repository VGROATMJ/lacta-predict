# 2. Struktur Pohon Gradient Boosting & Verifikasinya

## 2a. Cara model menghitung

Model = **300 pohon regresi** (kedalaman maks 3, learning rate 0.05, subsample 0.9). Prediksi dihitung:

```
prediksi = F0 + learning_rate × (pohon_1(x) + pohon_2(x) + … + pohon_300(x))
```

* **F0 = 5,2837 L** = rata-rata `milk_yield_l` di data training (titik awal).
* Tiap pohon tidak menebak produksi langsung, melainkan **koreksi (residual)** atas tebakan pohon-pohon sebelumnya. Jadi satu pohon saja tidak bisa dibaca sebagai "model" — yang dibaca adalah jumlahnya.
* Fitur numerik masuk model dalam bentuk z-score (StandardScaler); di laporan ini ambangnya **sudah dikembalikan ke satuan asli** (L, kg, °C, %, bulan).

## 2b. Verifikasi: menjumlah 300 pohon secara manual = output model

Selisih maksimum di 2.250 baris training: **1.78e-14 L** → ✅ LOLOS. Artinya struktur pohon yang diekspor benar-benar yang dipakai model.

## 2c. Pohon ke-1 (export_text, satuan asli)

```
|--- dmi_kg <= 8.44
|   |--- genetic_group=Local <= 0.50
|   |   |--- tahap_laktasi=Akhir <= 0.50
|   |   |   |--- value: [-0.58]
|   |   |--- tahap_laktasi=Akhir >  0.50
|   |   |   |--- value: [-1.58]
|   |--- genetic_group=Local >  0.50
|   |   |--- thi_score <= 77.46
|   |   |   |--- value: [-3.68]
|   |   |--- thi_score >  77.46
|   |   |   |--- value: [-4.31]
|--- dmi_kg >  8.44
|   |--- dmi_kg <= 11.58
|   |   |--- prev_milk_yield_l <= 5.43
|   |   |   |--- value: [-0.42]
|   |   |--- prev_milk_yield_l >  5.43
|   |   |   |--- value: [0.69]
|   |--- dmi_kg >  11.58
|   |   |--- prev_milk_yield_l <= 7.98
|   |   |   |--- value: [1.89]
|   |   |--- prev_milk_yield_l >  7.98
|   |   |   |--- value: [3.86]
```

**Cek tiap daun ke data training.** Untuk loss kuadrat, nilai daun pohon ke-1 seharusnya = rata-rata residual (produksi aktual − F0) dari sapi yang jatuh di daun itu. Selisih kecil wajar karena subsample 0.9 (tiap pohon dilatih dengan 90% data acak).

| Aturan (daun) | n training | nilai daun | rata-rata residual data | rata-rata produksi aktual (L) | kontribusi ke prediksi (L) |
|---|---|---|---|---|---|
| dmi_kg ≤ 8,44 DAN genetic_group ≠ Local DAN tahap_laktasi ≠ Akhir | 21 | -0,576 | -0,570 | 4,713 | -0,029 |
| dmi_kg ≤ 8,44 DAN genetic_group ≠ Local DAN tahap_laktasi = Akhir | 93 | -1,582 | -1,574 | 3,709 | -0,079 |
| dmi_kg ≤ 8,44 DAN genetic_group = Local DAN thi_score ≤ 77,46 | 246 | -3,680 | -3,702 | 1,581 | -0,184 |
| dmi_kg ≤ 8,44 DAN genetic_group = Local DAN thi_score > 77,46 | 204 | -4,306 | -4,301 | 0,983 | -0,215 |
| dmi_kg > 8,44 DAN dmi_kg ≤ 11,58 DAN prev_milk_yield_l ≤ 5,43 | 519 | -0,421 | -0,420 | 4,864 | -0,021 |
| dmi_kg > 8,44 DAN dmi_kg ≤ 11,58 DAN prev_milk_yield_l > 5,43 | 579 | 0,686 | 0,688 | 5,972 | 0,034 |
| dmi_kg > 8,44 DAN dmi_kg > 11,58 DAN prev_milk_yield_l ≤ 7,98 | 258 | 1,886 | 1,897 | 7,181 | 0,094 |
| dmi_kg > 8,44 DAN dmi_kg > 11,58 DAN prev_milk_yield_l > 7,98 | 330 | 3,860 | 3,869 | 9,153 | 0,193 |

Selisih terbesar nilai daun vs residual data: **0,023 L** → ✅ LOLOS (ambang 0,25 L).

## 2d. Fitur mana yang paling menentukan

| Fitur | dipakai di cabang (×) | importance impurity | permutation: MAE naik (L) bila diacak |
|---|---|---|---|
| dmi_kg | 360 | 0,554 | 0,912 |
| prev_milk_yield_l | 338 | 0,352 | 0,439 |
| genetic_group | 179 | 0,063 | 0,527 |
| tahap_laktasi | 180 | 0,012 | 0,161 |
| feed_efficiency_prev | 246 | 0,006 | 0,029 |
| thi_score | 254 | 0,005 | 0,023 |
| suhu_c | 147 | 0,003 | 0,024 |
| usia_bulan | 133 | 0,003 | 0,020 |
| kelembapan_pct | 215 | 0,002 | 0,019 |

*Permutation importance*: kolom diacak, lalu dilihat seberapa besar kesalahan (MAE) naik. Semakin besar → model makin bergantung pada fitur itu.

## 2e. Uji logika model (what-if pada seluruh data training)

Satu fitur diubah, fitur turunan (THI, efisiensi pakan) dihitung ulang, lalu dilihat perubahan prediksi. "% searah logika" = persentase sapi yang prediksinya bergerak sesuai arah yang diharapkan (produksi kemarin naik → prediksi naik; panas/lembab naik → prediksi turun).

| Skenario | perubahan prediksi rata-rata (L) | median (L) | % baris searah logika |
|---|---|---|---|
| Produksi kemarin +1 L | 0,175 | 0,182 | 80,5% |
| Pakan DMI +1 kg | 0,373 | 0,374 | - |
| Suhu kandang +3 °C (THI naik) | 0,082 | -0,044 | 64,6% |
| Kelembaban +15 % | -0,082 | -0,084 | 70,3% |
| Semua jadi tahap Awal | 0,328 | 0,255 | - |
| Semua jadi tahap Akhir | -0,420 | -0,379 | - |
| Semua jadi Local | -0,585 | -0,351 | - |
| Semua jadi HF87.5 | 1,171 | 1,089 | - |

Catatan: menambah DMI dengan produksi kemarin tetap membuat efisiensi pakan turun, jadi arahnya tidak dipaksakan (dibiarkan '-').

**Kenapa efek suhu langsung kecil?** Di dataset ini panas menurunkan produksi terutama *lewat pakan*: korelasi THI–DMI = -0,205, THI–produksi = -0,151, tetapi THI–perubahan harian = -0,068 (sangat lemah). Skenario di atas menaikkan suhu sambil menahan DMI tetap, sehingga efeknya kecil (bahkan rata-ratanya sedikit naik). Di lapangan, DMI yang diisi peternak sudah mencerminkan nafsu makan sapi yang turun saat panas, jadi efek panas tetap masuk ke prediksi lewat DMI. Peringatan heat stress di aplikasi (THI > 72) berasal dari aturan di `common.build_reason`, bukan dari pohon.

| THI | n | DMI rata-rata (kg) | produksi rata-rata (L) | perubahan harian rata-rata (L) |
|---|---|---|---|---|
| ≤72 (nyaman) | 746 | 10,48 | 5,73 | 0,02 |
| 72–78 (ringan) | 584 | 9,78 | 5,26 | -0,09 |
| 78–84 (sedang) | 323 | 9,68 | 5,30 | -0,07 |
| >84 (berat) | 597 | 9,22 | 4,74 | -0,14 |

## 2f. Pohon tunggal penjelas (surrogate) — paling mudah dijelaskan ke dosen

Satu `DecisionTreeRegressor` dilatih untuk **meniru output Gradient Boosting** (bukan data asli). Kalau tiruannya mirip (R² tinggi), aturan pohon ini adalah ringkasan jujur dari logika GBR.

| kedalaman | jumlah daun | R² meniru GBR | R² vs produksi aktual | MAE vs aktual (L) |
|---|---|---|---|---|
| 2 | 4 | 0,889 | 0,844 | 0,807 |
| 3 | 8 | 0,957 | 0,906 | 0,613 |
| 4 | 14 | 0,974 | 0,923 | 0,559 |
| 5 | 24 | 0,983 | 0,931 | 0,530 |

**Pohon kedalaman 3:**

```
|--- dmi_kg <= 8.46
|   |--- genetic_group_Local <= 0.50
|   |   |--- prev_milk_yield_l <= 4.20
|   |   |   |--- value: [3.57]
|   |   |--- prev_milk_yield_l >  4.20
|   |   |   |--- value: [4.30]
|   |--- genetic_group_Local >  0.50
|   |   |--- dmi_kg <= 6.23
|   |   |   |--- value: [1.08]
|   |   |--- dmi_kg >  6.23
|   |   |   |--- value: [1.69]
|--- dmi_kg >  8.46
|   |--- dmi_kg <= 11.64
|   |   |--- prev_milk_yield_l <= 5.42
|   |   |   |--- value: [4.85]
|   |   |--- prev_milk_yield_l >  5.42
|   |   |   |--- value: [6.00]
|   |--- dmi_kg >  11.64
|   |   |--- prev_milk_yield_l <= 8.39
|   |   |   |--- value: [7.36]
|   |   |--- prev_milk_yield_l >  8.39
|   |   |   |--- value: [9.29]
```

**Cek tiap daun ke data training:**

| Aturan | n | prediksi pohon (L) | rata-rata prediksi GBR (L) | rata-rata produksi aktual (L) |
|---|---|---|---|---|
| dmi_kg ≤ 8,46 DAN genetic_group ≠ Local DAN prev_milk_yield_l ≤ 4,20 | 71 | 3,57 | 3,57 | 3,64 |
| dmi_kg ≤ 8,46 DAN genetic_group ≠ Local DAN prev_milk_yield_l > 4,20 | 46 | 4,30 | 4,30 | 4,30 |
| dmi_kg ≤ 8,46 DAN genetic_group = Local DAN dmi_kg ≤ 6,23 | 269 | 1,08 | 1,08 | 1,08 |
| dmi_kg ≤ 8,46 DAN genetic_group = Local DAN dmi_kg > 6,23 | 181 | 1,69 | 1,69 | 1,66 |
| dmi_kg > 8,46 DAN dmi_kg ≤ 11,64 DAN prev_milk_yield_l ≤ 5,42 | 516 | 4,85 | 4,85 | 4,87 |
| dmi_kg > 8,46 DAN dmi_kg ≤ 11,64 DAN prev_milk_yield_l > 5,42 | 591 | 6,00 | 6,00 | 5,99 |
| dmi_kg > 8,46 DAN dmi_kg > 11,64 DAN prev_milk_yield_l ≤ 8,39 | 291 | 7,36 | 7,36 | 7,37 |
| dmi_kg > 8,46 DAN dmi_kg > 11,64 DAN prev_milk_yield_l > 8,39 | 285 | 9,29 | 9,29 | 9,29 |

![Pohon ke-1](gbr_pohon_1.png)

![Pohon penjelas](pohon_surrogate.png)
