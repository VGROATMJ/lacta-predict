# 1. Cek Manual 3 Segmen K-Means

Dataset: `lacta_predict_dataset_clean_v2.csv` (2.250 baris). Fitur klaster: `feed_efficiency_prev, dmi_kg, prev_milk_yield_l` (distandarkan dengan StandardScaler, K = 3).

Silhouette hanya mengukur seberapa *terpisah* klaster secara geometris. Bagian ini mengecek apakah **isi angka** tiap klaster masuk akal secara peternakan.

## 1a. Rentang angka tiap segmen

**Produksi kemarin (L)** (`prev_milk_yield_l`)

| Segmen | n | min | P5 | P25 | median | rata-rata | P75 | P95 | maks |
|---|---|---|---|---|---|---|---|---|---|
| Rendah | 456 | 0,25 | 0,40 | 0,97 | 1,37 | 1,39 | 1,82 | 2,56 | 3,07 |
| Rata-rata | 1.156 | 3,12 | 3,70 | 4,59 | 5,31 | 5,25 | 5,98 | 6,57 | 7,13 |
| Tinggi | 638 | 6,46 | 6,78 | 7,23 | 8,14 | 8,35 | 9,31 | 10,49 | 12,35 |

**Produksi hari-H (L)** (`milk_yield_l`)

| Segmen | n | min | P5 | P25 | median | rata-rata | P75 | P95 | maks |
|---|---|---|---|---|---|---|---|---|---|
| Rendah | 456 | 0,25 | 0,34 | 0,87 | 1,26 | 1,35 | 1,79 | 2,59 | 4,57 |
| Rata-rata | 1.156 | 1,86 | 3,60 | 4,53 | 5,22 | 5,25 | 5,96 | 6,87 | 8,55 |
| Tinggi | 638 | 5,09 | 6,07 | 7,07 | 8,07 | 8,16 | 9,18 | 10,42 | 12,27 |

**Pakan DMI (kg)** (`dmi_kg`)

| Segmen | n | min | P5 | P25 | median | rata-rata | P75 | P95 | maks |
|---|---|---|---|---|---|---|---|---|---|
| Rendah | 456 | 3,99 | 4,84 | 5,52 | 6,06 | 6,07 | 6,56 | 7,35 | 8,64 |
| Rata-rata | 1.156 | 6,24 | 8,14 | 9,01 | 9,79 | 9,78 | 10,55 | 11,52 | 12,70 |
| Tinggi | 638 | 9,40 | 10,99 | 11,93 | 12,59 | 12,67 | 13,39 | 14,48 | 15,97 |

**Efisiensi pakan (L/kg)** (`feed_efficiency_prev`)

| Segmen | n | min | P5 | P25 | median | rata-rata | P75 | P95 | maks |
|---|---|---|---|---|---|---|---|---|---|
| Rendah | 456 | 0,04 | 0,07 | 0,16 | 0,22 | 0,23 | 0,29 | 0,38 | 0,51 |
| Rata-rata | 1.156 | 0,34 | 0,42 | 0,49 | 0,54 | 0,54 | 0,59 | 0,66 | 0,81 |
| Tinggi | 638 | 0,48 | 0,55 | 0,60 | 0,65 | 0,66 | 0,70 | 0,78 | 0,91 |

## 1b. Pusat klaster (centroid) dalam satuan asli

| Segmen | efisiensi (L/kg) | DMI (kg) | produksi kemarin (L) |
|---|---|---|---|
| Rendah | 0,227 | 6,072 | 1,393 |
| Rata-rata | 0,537 | 9,781 | 5,249 |
| Tinggi | 0,658 | 12,675 | 8,346 |

## 1c. Cek kewajaran (otomatis)

| Cek | Hasil | Angka |
|---|---|---|
| Rata-rata Produksi kemarin (L): Rendah < Rata-rata < Tinggi | ✅ LOLOS | 1,39 < 5,25 < 8,35 |
| Rata-rata Produksi hari-H (L): Rendah < Rata-rata < Tinggi | ✅ LOLOS | 1,35 < 5,25 < 8,16 |
| Rata-rata Pakan DMI (kg): Rendah < Rata-rata < Tinggi | ✅ LOLOS | 6,07 < 9,78 < 12,67 |
| Rata-rata Efisiensi pakan (L/kg): Rendah < Rata-rata < Tinggi | ✅ LOLOS | 0,23 < 0,54 < 0,66 |
| Median Produksi kemarin (L) Rendah < P25 Tinggi (tidak tertukar) | ✅ LOLOS | 1,37 vs 7,23 |
| Median Produksi hari-H (L) Rendah < P25 Tinggi (tidak tertukar) | ✅ LOLOS | 1,26 vs 7,07 |
| Median Pakan DMI (kg) Rendah < P25 Tinggi (tidak tertukar) | ✅ LOLOS | 6,06 vs 11,93 |
| Median Efisiensi pakan (L/kg) Rendah < P25 Tinggi (tidak tertukar) | ✅ LOLOS | 0,22 vs 0,60 |
| Segmen Prioritas berisi sapi produksi rendah (≥90% produksi kemarin < median dataset) | ✅ LOLOS | 100,0% |

## 1d. Tumpang-tindih rentang antar-segmen

Tumpang-tindih pada SATU variabel itu wajar: klaster ditentukan oleh KOMBINASI 3 variabel. Contoh: sapi dengan pakan sedang tetapi efisiensi sangat rendah tetap masuk *Rendah*.

| Variabel | Pasangan | maks bawah | min atas | baris di zona tumpang |
|---|---|---|---|---|
| Produksi kemarin (L) | Rendah ↔ Rata-rata | 3,07 | 3,12 | 0 |
| Produksi kemarin (L) | Rata-rata ↔ Tinggi | 7,13 | 6,46 | 220 |
| Produksi hari-H (L) | Rendah ↔ Rata-rata | 4,57 | 1,86 | 408 |
| Produksi hari-H (L) | Rata-rata ↔ Tinggi | 8,55 | 5,09 | 1.015 |
| Pakan DMI (kg) | Rendah ↔ Rata-rata | 8,64 | 6,24 | 343 |
| Pakan DMI (kg) | Rata-rata ↔ Tinggi | 12,70 | 9,40 | 1.060 |
| Efisiensi pakan (L/kg) | Rendah ↔ Rata-rata | 0,51 | 0,34 | 476 |
| Efisiensi pakan (L/kg) | Rata-rata ↔ Tinggi | 0,81 | 0,48 | 1.525 |

## 1e. Cocok dengan kolom `segmen_nama` dataset: **100,0%**

|  | model: Rendah | model: Rata-rata | model: Tinggi |
|---|---|---|---|
| dataset: Rendah | 456 | 0 | 0 |
| dataset: Rata-rata | 0 | 1.156 | 0 |
| dataset: Tinggi | 0 | 0 | 638 |

## 1f. Silhouette per segmen (total 0,525)

| Segmen | silhouette rata-rata | baris silhouette < 0 (salah tempat?) |
|---|---|---|
| Rendah | 0,694 | 0 |
| Rata-rata | 0,493 | 1 |
| Tinggi | 0,462 | 2 |

**Kelompok genetik per segmen (% baris)**

| Segmen | HF50 | HF62.5 | HF75 | HF87.5 | Local |
|---|---|---|---|---|---|
| Rendah | 1,5 | 0,4 | 0,0 | 0,0 | 98,0 |
| Rata-rata | 38,0 | 36,2 | 22,8 | 2,9 | 0,3 |
| Tinggi | 0,6 | 4,7 | 29,3 | 65,4 | 0,0 |

**Tahap laktasi per segmen (% baris)**

| Segmen | Akhir | Awal | Tengah |
|---|---|---|---|
| Rendah | 34,9 | 32,5 | 32,7 |
| Rata-rata | 40,9 | 27,2 | 31,8 |
| Tinggi | 18,5 | 45,0 | 36,5 |

## 1h. Aturan sederhana yang meniru K-Means (untuk penjelasan lisan)

Pohon keputusan kedalaman 2 yang dilatih meniru label K-Means: akurasi **98,2%**.

```
|--- prev_milk_yield_l <= 6.81
|   |--- prev_milk_yield_l <= 3.09
|   |   |--- class: Performa Rendah (Prioritas)
|   |--- prev_milk_yield_l >  3.09
|   |   |--- class: Performa Rata-rata
|--- prev_milk_yield_l >  6.81
|   |--- dmi_kg <= 9.38
|   |   |--- class: Performa Rata-rata
|   |--- dmi_kg >  9.38
|   |   |--- class: Performa Tinggi
```

## 1i. Contoh sapi di perbatasan klaster (paling ragu)

Baris dengan selisih jarak ke 2 centroid terdekat paling kecil — cocok untuk dicek manual.

| animal_id | prev_milk_yield_l | dmi_kg | feed_efficiency_prev | segmen_model | margin jarak |
|---|---|---|---|---|---|
| 1.410 | 6,500 | 12,040 | 0,540 | Tinggi | 0,003 |
| 411 | 6,460 | 12,170 | 0,531 | Tinggi | 0,007 |
| 2.502 | 6,650 | 11,540 | 0,576 | Rata-rata | 0,010 |
| 407 | 6,520 | 12,010 | 0,543 | Tinggi | 0,010 |
| 2.509 | 6,680 | 11,440 | 0,584 | Rata-rata | 0,012 |
| 2.505 | 6,520 | 12,040 | 0,541 | Tinggi | 0,018 |
| 1.203 | 7,190 | 9,400 | 0,765 | Tinggi | 0,018 |
| 402 | 6,880 | 10,690 | 0,644 | Rata-rata | 0,020 |

![Sebaran klaster](kmeans_sebaran.png)

## Lampiran: rentang dataset

| Kolom | min | median | maks |
|---|---|---|---|
| prev_milk_yield_l | 0,25 | 5,53 | 12,35 |
| milk_yield_l | 0,25 | 5,44 | 12,27 |
| dmi_kg | 3,99 | 9,98 | 15,97 |
| suhu_c | 20,00 | 26,80 | 33,60 |
| kelembapan_pct | 60,00 | 71,50 | 84,90 |
| usia_bulan | 24,00 | 53,00 | 97,00 |
