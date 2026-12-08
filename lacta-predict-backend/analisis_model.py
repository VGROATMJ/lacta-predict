"""Analisis & verifikasi model Lacta-Predict (bahan penjelasan ke dosen).

Menghasilkan folder laporan/ berisi:
  1_kmeans_cek_manual.md      cek manual rentang angka tiap segmen K-Means (bukan cuma silhouette)
  2_gbr_pohon_keputusan.md    struktur pohon Gradient Boosting + verifikasi aturannya ke data training
  3_format_input_model.md     format input yang masuk ke model, langkah demi langkah (contoh nyata)
  kmeans_sebaran.png          sebaran klaster (produksi kemarin vs pakan)
  gbr_pohon_1.png             pohon ke-1 Gradient Boosting (ambang dalam satuan asli)
  pohon_surrogate.png         pohon tunggal "penjelas" yang meniru Gradient Boosting

Hanya membaca CSV dan file models/*.joblib — TIDAK menyalakan server, TIDAK menyentuh Supabase/.env.

Jalankan (CMD, dari folder lacta-predict-backend):
    python analisis_model.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, r2_score, silhouette_samples
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor, export_text

import common as C
from train_model import build_X, load_dataset

BASE = Path(__file__).resolve().parent
CSV = BASE / "data" / "lacta_predict_dataset_clean_v2.csv"
MODELS = BASE / "models"
OUT = BASE / "laporan"
SEED = 42

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.tree import plot_tree
    HAS_PLT = True
except Exception:                                    # matplotlib opsional
    HAS_PLT = False


# ------------------------------------------------------------------ util
def f(x, d=2) -> str:
    """Angka format Indonesia (koma desimal)."""
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def md_table(df: pd.DataFrame, d=2) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.astype(object).iterrows():
        cells = [f(v, d) if isinstance(v, (float, np.floating)) else
                 (f(float(v), 0) if isinstance(v, (int, np.integer)) and not isinstance(v, bool) else str(v))
                 for v in r.tolist()]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def ok(flag: bool) -> str:
    return "✅ LOLOS" if flag else "❌ TIDAK"


# ================================================================= 1. K-MEANS
SEG_VARS = {
    "prev_milk_yield_l": "Produksi kemarin (L)",
    "milk_yield_l": "Produksi hari-H (L)",
    "dmi_kg": "Pakan DMI (kg)",
    "feed_efficiency_prev": "Efisiensi pakan (L/kg)",
}


def kmeans_report(df: pd.DataFrame) -> str:
    seg = joblib.load(MODELS / "kmeans_segmen.joblib")
    sc, km, mapping = seg["scaler"], seg["kmeans"], seg["cluster_to_label"]
    W = df[C.SEGMENT_FEATURES].to_numpy(float)
    Z = sc.transform(W)
    cl = km.predict(Z)
    lab = pd.Series(cl).map(mapping).to_numpy()
    d = df.assign(segmen_model=lab)
    order = C.SEGMEN_LABELS
    short = {order[0]: "Rendah", order[1]: "Rata-rata", order[2]: "Tinggi"}

    out = ["# 1. Cek Manual 3 Segmen K-Means\n",
           f"Dataset: `{CSV.name}` ({f(len(df), 0)} baris). Fitur klaster: "
           f"`{', '.join(C.SEGMENT_FEATURES)}` (distandarkan dengan StandardScaler, K = 3).\n",
           "Silhouette hanya mengukur seberapa *terpisah* klaster secara geometris. Bagian ini mengecek "
           "apakah **isi angka** tiap klaster masuk akal secara peternakan.\n"]

    # --- 1a. statistik per segmen
    out.append("## 1a. Rentang angka tiap segmen\n")
    for var, name in SEG_VARS.items():
        rows = []
        for s in order:
            v = d.loc[d.segmen_model == s, var]
            rows.append({"Segmen": short[s], "n": len(v), "min": v.min(), "P5": v.quantile(.05),
                         "P25": v.quantile(.25), "median": v.median(), "rata-rata": v.mean(),
                         "P75": v.quantile(.75), "P95": v.quantile(.95), "maks": v.max()})
        out.append(f"**{name}** (`{var}`)\n\n" + md_table(pd.DataFrame(rows)) + "\n")

    # --- 1b. pusat klaster (satuan asli)
    cen = sc.inverse_transform(km.cluster_centers_)
    rows = []
    for c in np.argsort(cen[:, 2]):
        rows.append({"Segmen": short[mapping[int(c)]], "efisiensi (L/kg)": cen[c, 0],
                     "DMI (kg)": cen[c, 1], "produksi kemarin (L)": cen[c, 2]})
    out.append("## 1b. Pusat klaster (centroid) dalam satuan asli\n\n" + md_table(pd.DataFrame(rows), 3) + "\n")

    # --- 1c. cek kewajaran otomatis
    means = d.groupby("segmen_model")[list(SEG_VARS)].mean().loc[order]
    meds = d.groupby("segmen_model")[list(SEG_VARS)].median().loc[order]
    checks = []
    for var, name in SEG_VARS.items():
        m = means[var].to_numpy()
        checks.append((f"Rata-rata {name}: Rendah < Rata-rata < Tinggi",
                       bool(m[0] < m[1] < m[2]), " < ".join(f(x) for x in m)))
    for var, name in SEG_VARS.items():
        q = [d.loc[d.segmen_model == s, var] for s in order]
        checks.append((f"Median {name} Rendah < P25 Tinggi (tidak tertukar)",
                       bool(q[0].median() < q[2].quantile(.25)),
                       f"{f(q[0].median())} vs {f(q[2].quantile(.25))}"))
    prio = d.loc[d.segmen_model == order[0]]
    checks.append(("Segmen Prioritas berisi sapi produksi rendah (≥90% produksi kemarin < median dataset)",
                   bool((prio.prev_milk_yield_l < df.prev_milk_yield_l.median()).mean() >= .9),
                   f"{f(100 * (prio.prev_milk_yield_l < df.prev_milk_yield_l.median()).mean(), 1)}%"))
    rows = [{"Cek": a, "Hasil": ok(b), "Angka": c} for a, b, c in checks]
    out.append("## 1c. Cek kewajaran (otomatis)\n\n" + md_table(pd.DataFrame(rows)) + "\n")

    # --- 1d. tumpang-tindih rentang antar-segmen bertetangga
    rows = []
    for var, name in SEG_VARS.items():
        for a, b in ((order[0], order[1]), (order[1], order[2])):
            va, vb = d.loc[d.segmen_model == a, var], d.loc[d.segmen_model == b, var]
            lo, hi = vb.min(), va.max()
            n_ov = int(((va >= lo) & (va <= hi)).sum() + ((vb >= lo) & (vb <= hi)).sum())
            rows.append({"Variabel": name, "Pasangan": f"{short[a]} ↔ {short[b]}",
                         "maks bawah": va.max(), "min atas": vb.min(),
                         "baris di zona tumpang": n_ov})
    out.append("## 1d. Tumpang-tindih rentang antar-segmen\n\n"
               "Tumpang-tindih pada SATU variabel itu wajar: klaster ditentukan oleh KOMBINASI 3 variabel. "
               "Contoh: sapi dengan pakan sedang tetapi efisiensi sangat rendah tetap masuk *Rendah*.\n\n"
               + md_table(pd.DataFrame(rows)) + "\n")

    # --- 1e. kecocokan dengan label dataset
    if "segmen_nama" in d.columns:
        ct = pd.crosstab(d.segmen_nama, d.segmen_model).reindex(index=order, columns=order, fill_value=0)
        ct.index = [f"dataset: {short[i]}" for i in ct.index]
        ct.columns = [f"model: {short[c]}" for c in ct.columns]
        agree = float((d.segmen_nama == d.segmen_model).mean())
        out.append(f"## 1e. Cocok dengan kolom `segmen_nama` dataset: **{f(100 * agree, 1)}%**\n\n"
                   + md_table(ct.reset_index().rename(columns={"index": ""}), 0) + "\n")

    # --- 1f. silhouette per segmen
    s = silhouette_samples(Z, cl)
    rows = [{"Segmen": short[sg], "silhouette rata-rata": s[lab == sg].mean(),
             "baris silhouette < 0 (salah tempat?)": int((s[lab == sg] < 0).sum())} for sg in order]
    out.append(f"## 1f. Silhouette per segmen (total {f(float(s.mean()), 3)})\n\n"
               + md_table(pd.DataFrame(rows), 3) + "\n")

    # --- 1g. komposisi genetik & tahap laktasi
    for col, name in (("genetic_group", "Kelompok genetik"), ("tahap_laktasi", "Tahap laktasi")):
        ct = pd.crosstab(d.segmen_model, d[col], normalize="index").loc[order] * 100
        ct.index = [short[i] for i in ct.index]
        out.append(f"**{name} per segmen (% baris)**\n\n" + md_table(ct.reset_index().rename(columns={"index": "Segmen"}), 1) + "\n")

    # --- 1h. aturan sederhana yang setara (untuk dijelaskan lisan)
    dt = DecisionTreeClassifier(max_depth=2, random_state=SEED).fit(W, lab)
    acc = float((dt.predict(W) == lab).mean())
    rules = export_text(dt, feature_names=list(C.SEGMENT_FEATURES), decimals=2)
    out.append("## 1h. Aturan sederhana yang meniru K-Means (untuk penjelasan lisan)\n\n"
               f"Pohon keputusan kedalaman 2 yang dilatih meniru label K-Means: akurasi **{f(100 * acc, 1)}%**.\n\n"
               "```\n" + rules + "```\n")

    # --- 1i. contoh baris di perbatasan
    dist = np.sort(km.transform(Z), axis=1)
    margin = dist[:, 1] - dist[:, 0]
    idx = np.argsort(margin)[:8]
    ex = d.iloc[idx][["animal_id", "prev_milk_yield_l", "dmi_kg", "feed_efficiency_prev", "segmen_model"]].copy()
    ex["segmen_model"] = ex["segmen_model"].map(short)
    ex.insert(len(ex.columns), "margin jarak", margin[idx])
    out.append("## 1i. Contoh sapi di perbatasan klaster (paling ragu)\n\n"
               "Baris dengan selisih jarak ke 2 centroid terdekat paling kecil — cocok untuk dicek manual.\n\n"
               + md_table(ex, 3) + "\n")

    if HAS_PLT:
        fig, ax = plt.subplots(figsize=(7, 5))
        colors = {order[0]: "#d64545", order[1]: "#e0a100", order[2]: "#2e9e5b"}
        for sg in order:
            m = d.segmen_model == sg
            ax.scatter(d.loc[m, "dmi_kg"], d.loc[m, "prev_milk_yield_l"], s=8, alpha=.5,
                       c=colors[sg], label=short[sg])
        ax.scatter(cen[:, 1], cen[:, 2], marker="X", s=180, c="black", label="centroid")
        ax.set_xlabel("Pakan DMI (kg)"); ax.set_ylabel("Produksi kemarin (L)")
        ax.set_title("Segmen K-Means"); ax.legend(); fig.tight_layout()
        fig.savefig(OUT / "kmeans_sebaran.png", dpi=130); plt.close(fig)
        out.append("![Sebaran klaster](kmeans_sebaran.png)\n")
    return "\n".join(out)


# ======================================================= 2. GRADIENT BOOSTING
def tree_in_original_units(est, names, scaler, n_num):
    """Salinan pohon dengan ambang fitur numerik dikembalikan ke satuan asli (bukan z-score)."""
    t = copy.deepcopy(est)
    th, feat = t.tree_.threshold, t.tree_.feature
    for i in range(t.tree_.node_count):
        j = feat[i]
        if 0 <= j < n_num:
            th[i] = th[i] * scaler.scale_[j] + scaler.mean_[j]
    return t


def nice_names(raw):
    out = []
    for n in raw:
        n = n.split("__", 1)[1]
        for cat in C.CAT_FEATURES:
            if n.startswith(cat + "_"):
                n = f"{cat}={n[len(cat) + 1:]}"
        out.append(n)
    return out


def leaf_rules(t, names, n_num):
    """Daftar (leaf_id, aturan) dalam bahasa yang mudah dibaca."""
    tr = t.tree_
    res = []

    def walk(node, conds):
        if tr.children_left[node] == -1:
            res.append((node, " DAN ".join(conds) or "(semua)"))
            return
        j, thr = tr.feature[node], tr.threshold[node]
        nm = names[j]
        if j >= n_num:                                         # one-hot: <=0.5 berarti "bukan"
            left, right = f"{nm.replace('=', ' ≠ ')}", f"{nm.replace('=', ' = ')}"
        else:
            left, right = f"{nm} ≤ {f(thr, 2)}", f"{nm} > {f(thr, 2)}"
        walk(tr.children_left[node], conds + [left])
        walk(tr.children_right[node], conds + [right])

    walk(0, [])
    return res


def what_if(df, pipe, base_pred, label, mutate, expect):
    d2 = mutate(df.copy())
    p2 = pipe.predict(build_X(d2))
    delta = p2 - base_pred
    share = float((np.sign(delta) == expect).mean()) if expect else float("nan")
    return {"Skenario": label, "perubahan prediksi rata-rata (L)": float(delta.mean()),
            "median (L)": float(np.median(delta)),
            "% baris searah logika": "-" if not expect else f(100 * share, 1) + "%"}


def heat_note(df: pd.DataFrame, X: pd.DataFrame) -> str:
    """Kenapa efek suhu langsung kecil: di dataset, panas menurunkan produksi LEWAT pakan (DMI)."""
    thi = X["thi_score"]
    chg = df["milk_yield_l"] - df["prev_milk_yield_l"]
    band = pd.cut(thi, [0, 72, 78, 84, 200], labels=["≤72 (nyaman)", "72–78 (ringan)", "78–84 (sedang)", ">84 (berat)"])
    g = pd.DataFrame({"THI": band, "dmi": df["dmi_kg"], "milk": df["milk_yield_l"], "chg": chg}) \
        .groupby("THI", observed=True).agg(n=("milk", "size"), dmi=("dmi", "mean"), milk=("milk", "mean"), chg=("chg", "mean")) \
        .reset_index().rename(columns={"dmi": "DMI rata-rata (kg)", "milk": "produksi rata-rata (L)",
                                        "chg": "perubahan harian rata-rata (L)"})
    g["THI"] = g["THI"].astype(str)
    return ("**Kenapa efek suhu langsung kecil?** Di dataset ini panas menurunkan produksi terutama *lewat pakan*: "
            f"korelasi THI–DMI = {f(float(thi.corr(df['dmi_kg'])), 3)}, THI–produksi = {f(float(thi.corr(df['milk_yield_l'])), 3)}, "
            f"tetapi THI–perubahan harian = {f(float(thi.corr(chg)), 3)} (sangat lemah). Skenario di atas menaikkan suhu "
            "sambil menahan DMI tetap, sehingga efeknya kecil (bahkan rata-ratanya sedikit naik). Di lapangan, DMI yang "
            "diisi peternak sudah mencerminkan nafsu makan sapi yang turun saat panas, jadi efek panas tetap masuk ke "
            "prediksi lewat DMI. Peringatan heat stress di aplikasi (THI > 72) berasal dari aturan di "
            "`common.build_reason`, bukan dari pohon.\n\n" + md_table(g, 2) + "\n")


def gbr_report(df: pd.DataFrame) -> str:
    reg = joblib.load(MODELS / "regresi_susu.joblib")
    pipe = reg["pipeline"]
    pre, gbr = pipe.named_steps["pre"], pipe.named_steps["est"]
    scaler = pre.named_transformers_["num"]
    n_num = len(C.NUM_FEATURES)
    names = nice_names(pre.get_feature_names_out())
    X = build_X(df)
    y = df[C.TARGET].astype(float).to_numpy()
    Xt = pre.transform(X)
    Xt = Xt.toarray() if hasattr(Xt, "toarray") else np.asarray(Xt)
    f0 = float(gbr.init_.constant_.ravel()[0]) if hasattr(gbr.init_, "constant_") else float(np.mean(y))
    lr = gbr.learning_rate
    pred = pipe.predict(X)

    out = ["# 2. Struktur Pohon Gradient Boosting & Verifikasinya\n",
           "## 2a. Cara model menghitung\n",
           f"Model = **{gbr.n_estimators_} pohon regresi** (kedalaman maks {gbr.max_depth}, "
           f"learning rate {lr}, subsample {gbr.subsample}). Prediksi dihitung:\n",
           "```\nprediksi = F0 + learning_rate × (pohon_1(x) + pohon_2(x) + … + pohon_300(x))\n```\n",
           f"* **F0 = {f(f0, 4)} L** = rata-rata `milk_yield_l` di data training (titik awal).\n"
           "* Tiap pohon tidak menebak produksi langsung, melainkan **koreksi (residual)** atas tebakan pohon-pohon "
           "sebelumnya. Jadi satu pohon saja tidak bisa dibaca sebagai \"model\" — yang dibaca adalah jumlahnya.\n"
           "* Fitur numerik masuk model dalam bentuk z-score (StandardScaler); di laporan ini ambangnya "
           "**sudah dikembalikan ke satuan asli** (L, kg, °C, %, bulan).\n"]

    # --- 2b. verifikasi rumus penjumlahan
    manual = f0 + lr * sum(e[0].predict(Xt) for e in gbr.estimators_)
    diff = float(np.max(np.abs(manual - pred)))
    out.append("## 2b. Verifikasi: menjumlah 300 pohon secara manual = output model\n\n"
               f"Selisih maksimum di {f(len(X), 0)} baris training: **{diff:.2e} L** → {ok(diff < 1e-6)}. "
               "Artinya struktur pohon yang diekspor benar-benar yang dipakai model.\n")

    # --- 2c. pohon ke-1 dalam satuan asli + cek tiap daun ke data training
    t1 = tree_in_original_units(gbr.estimators_[0, 0], names, scaler, n_num)
    txt = export_text(t1, feature_names=names, decimals=2)
    leaf_of = gbr.estimators_[0, 0].apply(Xt.astype(np.float32))
    resid = y - f0
    rows = []
    for leaf, rule in leaf_rules(t1, names, n_num):
        m = leaf_of == leaf
        val = float(t1.tree_.value[leaf].ravel()[0])
        rows.append({"Aturan (daun)": rule, "n training": int(m.sum()),
                     "nilai daun": val, "rata-rata residual data": float(resid[m].mean()),
                     "rata-rata produksi aktual (L)": float(y[m].mean()),
                     "kontribusi ke prediksi (L)": lr * val})
    leaf_df = pd.DataFrame(rows)
    max_gap = float((leaf_df["nilai daun"] - leaf_df["rata-rata residual data"]).abs().max())
    out.append("## 2c. Pohon ke-1 (export_text, satuan asli)\n\n```\n" + txt + "```\n\n"
               "**Cek tiap daun ke data training.** Untuk loss kuadrat, nilai daun pohon ke-1 seharusnya = rata-rata "
               "residual (produksi aktual − F0) dari sapi yang jatuh di daun itu. Selisih kecil wajar karena "
               f"subsample {gbr.subsample} (tiap pohon dilatih dengan 90% data acak).\n\n"
               + md_table(leaf_df, 3) +
               f"\n\nSelisih terbesar nilai daun vs residual data: **{f(max_gap, 3)} L** → "
               f"{ok(max_gap < 0.25)} (ambang 0,25 L).\n")

    # --- 2d. ringkasan pemakaian fitur di semua pohon
    cnt = {}
    for e in gbr.estimators_[:, 0]:
        for j in e.tree_.feature:
            if j >= 0:
                nm = names[j].split("=")[0]
                cnt[nm] = cnt.get(nm, 0) + 1
    imp = pd.Series(gbr.feature_importances_, index=[n.split("=")[0] for n in names]).groupby(level=0).sum()
    pi = permutation_importance(pipe, X, y, n_repeats=5, random_state=SEED,
                                scoring="neg_mean_absolute_error")
    pim = pd.Series(pi.importances_mean, index=X.columns)
    rows = [{"Fitur": k, "dipakai di cabang (×)": cnt.get(k, 0), "importance impurity": float(imp.get(k, 0)),
             "permutation: MAE naik (L) bila diacak": float(pim.get(k, 0))}
            for k in sorted(imp.index, key=lambda k: -imp[k])]
    out.append("## 2d. Fitur mana yang paling menentukan\n\n" + md_table(pd.DataFrame(rows), 3) +
               "\n\n*Permutation importance*: kolom diacak, lalu dilihat seberapa besar kesalahan (MAE) naik. "
               "Semakin besar → model makin bergantung pada fitur itu.\n")

    # --- 2e. uji logika (what-if) — fitur turunan dihitung ulang konsisten
    def add(col, v):
        def m(d):
            d[col] = d[col] + v
            return d
        return m

    def setcol(col, v):
        def m(d):
            d[col] = v
            return d
        return m

    rows = [
        what_if(df, pipe, pred, "Produksi kemarin +1 L", add("prev_milk_yield_l", 1.0), +1),
        what_if(df, pipe, pred, "Pakan DMI +1 kg", add("dmi_kg", 1.0), 0),
        what_if(df, pipe, pred, "Suhu kandang +3 °C (THI naik)", add("suhu_c", 3.0), -1),
        what_if(df, pipe, pred, "Kelembaban +15 %", lambda d: d.assign(kelembapan_pct=(d.kelembapan_pct + 15).clip(0, 100)), -1),
        what_if(df, pipe, pred, "Semua jadi tahap Awal", setcol("tahap_laktasi", "Awal"), 0),
        what_if(df, pipe, pred, "Semua jadi tahap Akhir", setcol("tahap_laktasi", "Akhir"), 0),
        what_if(df, pipe, pred, "Semua jadi Local", setcol("genetic_group", "Local"), 0),
        what_if(df, pipe, pred, "Semua jadi HF87.5", setcol("genetic_group", "HF87.5"), 0),
    ]
    out.append("## 2e. Uji logika model (what-if pada seluruh data training)\n\n"
               "Satu fitur diubah, fitur turunan (THI, efisiensi pakan) dihitung ulang, lalu dilihat perubahan prediksi. "
               "\"% searah logika\" = persentase sapi yang prediksinya bergerak sesuai arah yang diharapkan "
               "(produksi kemarin naik → prediksi naik; panas/lembab naik → prediksi turun).\n\n"
               + md_table(pd.DataFrame(rows), 3) +
               "\n\nCatatan: menambah DMI dengan produksi kemarin tetap membuat efisiensi pakan turun, jadi arahnya "
               "tidak dipaksakan (dibiarkan '-').\n\n" + heat_note(df, X))

    # --- 2f. pohon tunggal penjelas (surrogate)
    Xs = pd.get_dummies(X, columns=C.CAT_FEATURES, dtype=float)
    rows = []
    for depth in (2, 3, 4, 5):
        s = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=40, random_state=SEED).fit(Xs, pred)
        rows.append({"kedalaman": depth, "jumlah daun": s.get_n_leaves(),
                     "R² meniru GBR": r2_score(pred, s.predict(Xs)),
                     "R² vs produksi aktual": r2_score(y, s.predict(Xs)),
                     "MAE vs aktual (L)": mean_absolute_error(y, s.predict(Xs))})
    sur = DecisionTreeRegressor(max_depth=3, min_samples_leaf=40, random_state=SEED).fit(Xs, pred)
    snames = list(Xs.columns)
    stxt = export_text(sur, feature_names=snames, decimals=2)
    leaf = sur.apply(Xs)
    lrows = []
    for lf, rule in leaf_rules(sur, [n.replace("genetic_group_", "genetic_group=").replace("tahap_laktasi_", "tahap_laktasi=")
                                     for n in snames], n_num):
        m = leaf == lf
        lrows.append({"Aturan": rule, "n": int(m.sum()), "prediksi pohon (L)": float(sur.tree_.value[lf].ravel()[0]),
                      "rata-rata prediksi GBR (L)": float(pred[m].mean()),
                      "rata-rata produksi aktual (L)": float(y[m].mean())})
    out.append("## 2f. Pohon tunggal penjelas (surrogate) — paling mudah dijelaskan ke dosen\n\n"
               "Satu `DecisionTreeRegressor` dilatih untuk **meniru output Gradient Boosting** (bukan data asli). "
               "Kalau tiruannya mirip (R² tinggi), aturan pohon ini adalah ringkasan jujur dari logika GBR.\n\n"
               + md_table(pd.DataFrame(rows), 3) + "\n\n**Pohon kedalaman 3:**\n\n```\n" + stxt + "```\n\n"
               "**Cek tiap daun ke data training:**\n\n" + md_table(pd.DataFrame(lrows), 2) + "\n")

    if HAS_PLT:
        fig, ax = plt.subplots(figsize=(20, 8))
        plot_tree(t1, feature_names=names, filled=True, rounded=True, precision=2, fontsize=8, ax=ax)
        ax.set_title("Pohon ke-1 Gradient Boosting (nilai = koreksi/residual, ambang satuan asli)")
        fig.tight_layout(); fig.savefig(OUT / "gbr_pohon_1.png", dpi=120); plt.close(fig)
        fig, ax = plt.subplots(figsize=(20, 8))
        plot_tree(sur, feature_names=snames, filled=True, rounded=True, precision=2, fontsize=8, ax=ax)
        ax.set_title("Pohon penjelas (meniru Gradient Boosting) — nilai = prediksi produksi (L)")
        fig.tight_layout(); fig.savefig(OUT / "pohon_surrogate.png", dpi=120); plt.close(fig)
        out.append("![Pohon ke-1](gbr_pohon_1.png)\n\n![Pohon penjelas](pohon_surrogate.png)\n")
    return "\n".join(out)


# ======================================================= 3. FORMAT INPUT
def input_format_report(df: pd.DataFrame) -> str:
    reg = joblib.load(MODELS / "regresi_susu.joblib")
    seg = joblib.load(MODELS / "kmeans_segmen.joblib")
    pipe = reg["pipeline"]
    pre = pipe.named_steps["pre"]
    cow = {"genetic_group": "HF75", "usia": 52, "tahap_laktasi": "Tengah"}
    log = {"tanggal": "2026-12-01", "prev_milk_yield_l": 8.2, "dmi_kg": 12.4, "suhu_c": 26.5, "kelembapan_pct": 70}
    X = C.build_feature_row(log["prev_milk_yield_l"], log["dmi_kg"], cow["usia"], log["suhu_c"],
                            log["kelembapan_pct"], cow["genetic_group"], cow["tahap_laktasi"])
    Xt = pre.transform(X)
    Xt = Xt.toarray() if hasattr(Xt, "toarray") else np.asarray(Xt)
    names = nice_names(pre.get_feature_names_out())
    vols, cur = [], X.copy()
    for _ in C.HORIZONS:
        v = max(0.0, float(pipe.predict(cur)[0]))
        vols.append(v)
        cur = cur.copy()
        cur.loc[cur.index[0], "prev_milk_yield_l"] = v
        cur.loc[cur.index[0], "feed_efficiency_prev"] = v / max(float(cur["dmi_kg"].iloc[0]), 0.1)
    sf = C.segment_row(log["prev_milk_yield_l"], log["dmi_kg"])
    segmen = seg["cluster_to_label"][int(seg["kmeans"].predict(seg["scaler"].transform(sf))[0])]
    thr = float(reg["alert_threshold"])
    prev = log["prev_milk_yield_l"]

    feat_rows = [
        ("prev_milk_yield_l", "L", "daily_logs.prev_milk_yield_l", "produksi susu yang DIUKUR hari ini"),
        ("dmi_kg", "kg", "daily_logs.dmi_kg", "pakan bahan kering hari ini"),
        ("usia_bulan", "bulan", "cattle.usia", "umur sapi"),
        ("suhu_c", "°C", "daily_logs.suhu_c", "suhu kandang hari ini"),
        ("kelembapan_pct", "%", "daily_logs.kelembapan_pct", "kelembaban kandang hari ini"),
        ("thi_score", "-", "DIHITUNG backend", "(1,8T+32) − (0,55 − 0,0055·RH)(1,8T − 26)"),
        ("feed_efficiency_prev", "L/kg", "DIHITUNG backend", "prev_milk_yield_l / dmi_kg"),
        ("genetic_group", "kategori", "cattle.genetic_group", "Local / HF50 / HF62.5 / HF75 / HF87.5"),
        ("tahap_laktasi", "kategori", "cattle.tahap_laktasi", "Awal / Tengah / Akhir"),
    ]
    rows = [{"#": i + 1, "Kolom fitur": c, "Satuan": u, "Sumber": s, "Keterangan": k,
             "Nilai contoh": (f(X.iloc[0][c], 3) if isinstance(X.iloc[0][c], (float, np.floating, int)) else X.iloc[0][c])}
            for i, (c, u, s, k) in enumerate(feat_rows)]
    vec = pd.DataFrame({"Kolom setelah transformasi": names, "Nilai": Xt[0]})

    return "\n".join([
        "# 3. Format Input yang Masuk ke Model\n",
        "## 3a. Arti satu baris `daily_logs`\n",
        "Satu baris log harian = kondisi sapi **pada tanggal itu**. Model memakai baris TERBARU per sapi "
        "(urut `tanggal` lalu `created_at`) untuk memprediksi produksi **besok (H+1)**, lalu H+2 dan H+3 secara rekursif. "
        "Karena itu prediksi berubah setiap kali log harian baru dicatat — **model tidak perlu dilatih ulang tiap malam**.\n",
        "| Kolom dataset | Diisi peternak di app | Catatan |\n|---|---|---|\n"
        "| `prev_milk_yield_l` | Produksi susu hari ini (L) | Di dataset ini = produksi hari sebelum target. Produksi hari ini menjadi \"prev\" untuk prediksi besok. |\n"
        "| `dmi_kg` | Pakan bahan kering hari ini (kg) | |\n"
        "| `suhu_c`, `kelembapan_pct` | Suhu & kelembaban kandang hari ini | Dipakai sebagai perkiraan kondisi besok. |\n"
        "| `milk_yield_l` | — (tidak diisi) | Ini yang DIPREDIKSI model. |\n",
        "## 3b. Data yang dikirim aplikasi ke Supabase (contoh)\n",
        "```json\n// tabel cattle (sekali, saat sapi didaftarkan)\n"
        '{"tag_nomor_sapi": "Sapi A-017", "genetic_group": "HF75", "usia": 52, "tahap_laktasi": "Tengah"}\n\n'
        "// tabel daily_logs (setiap catat harian)\n"
        '{"cattle_id": "<uuid sapi>", "tanggal": "2026-12-01", "prev_milk_yield_l": 8.2, "dmi_kg": 12.4, '
        '"suhu_c": 26.5, "kelembapan_pct": 70}\n```\n',
        "Lalu aplikasi memanggil backend: `POST /predict {\"cattle_id\": \"<uuid sapi>\"}` "
        "(header `Authorization: Bearer <token Firebase>`).\n",
        "## 3c. Baris fitur yang dibentuk backend (9 kolom, urutan WAJIB sama dengan training)\n",
        md_table(pd.DataFrame(rows), 3) + "\n",
        "## 3d. Setelah praproses pipeline (15 angka yang benar-benar masuk ke pohon)\n",
        "7 fitur numerik → z-score `(x − rata-rata training) / simpangan baku`; 2 fitur kategori → one-hot (0/1).\n",
        md_table(vec, 4) + "\n",
        "## 3e. Hasil untuk contoh ini\n",
        "| Horizon | Tanggal | Prediksi (L) | Turun vs hari ini | Peringatan (≥ "
        f"{f(100 * thr, 0)}%) |\n|---|---|---|---|---|\n" +
        "\n".join(f"| H+{h} | 2026-12-0{1 + h} | {f(v)} | {f(100 * (prev - v) / prev, 1)}% | "
                  f"{'YA' if (prev - v) / prev >= thr else 'tidak'} |" for h, v in zip(C.HORIZONS, vols)) + "\n",
        f"* H+2 memakai prediksi H+1 sebagai `prev_milk_yield_l` (dan efisiensi pakan dihitung ulang); H+3 memakai H+2.\n"
        f"* Segmen K-Means dari `[efisiensi, DMI, produksi hari ini]` = `{[round(float(x), 3) for x in sf[0]]}` → **{segmen}**.\n",
        "## 3f. Validasi input di aplikasi (form Catat Harian)\n",
        "Di luar rentang dataset, model tetap menghitung tetapi kurang bisa dipercaya (ekstrapolasi); "
        "form menampilkan peringatan kuning.\n",
        "| Kolom | Ditolak bila | Rentang dataset (min – maks) |\n|---|---|---|\n"
        f"| Produksi susu (L) | < 0 atau > 50 | {f(df.prev_milk_yield_l.min())} – {f(df.prev_milk_yield_l.max())} |\n"
        f"| Pakan DMI (kg) | ≤ 0 atau > 50 | {f(df.dmi_kg.min())} – {f(df.dmi_kg.max())} |\n"
        f"| Suhu (°C) | < 10 atau > 50 | {f(df.suhu_c.min())} – {f(df.suhu_c.max())} |\n"
        f"| Kelembaban (%) | < 0 atau > 100 | {f(df.kelembapan_pct.min())} – {f(df.kelembapan_pct.max())} |\n"
        "| Tanggal | di masa depan | - |\n",
        "## 3g. Catatan jujur soal H+2 / H+3\n",
        "Dataset hanya punya satu lag (`prev_milk_yield_l`), jadi H+2 dan H+3 adalah **proyeksi rekursif**: "
        "prediksi dipakai lagi sebagai input. Proyeksi ini cenderung turun mendekati rata-rata kelompoknya "
        "(*regression to the mean*), sehingga sapi berproduksi tinggi bisa memicu peringatan di H+2/H+3 walaupun "
        "H+1 aman (seperti contoh di atas). Yang tervalidasi terhadap data hanya **H+1** (MAPE ≈ 10%). "
        "Saat dipresentasikan, jelaskan peringatan H+2/H+3 sebagai indikasi tren, bukan kepastian.\n",
    ])


def dataset_ranges(df) -> str:
    cols = ["prev_milk_yield_l", "milk_yield_l", "dmi_kg", "suhu_c", "kelembapan_pct", "usia_bulan"]
    rows = [{"Kolom": c, "min": df[c].min(), "median": df[c].median(), "maks": df[c].max()} for c in cols]
    return "## Lampiran: rentang dataset\n\n" + md_table(pd.DataFrame(rows)) + "\n"


def main():
    if not CSV.exists():
        sys.exit(f"[galat] Dataset tidak ditemukan: {CSV}")
    for m in ("regresi_susu.joblib", "kmeans_segmen.joblib"):
        if not (MODELS / m).exists():
            sys.exit(f"[galat] {m} belum ada. Jalankan dulu: python train_model.py")
    OUT.mkdir(exist_ok=True)
    df = load_dataset(CSV)
    (OUT / "1_kmeans_cek_manual.md").write_text(kmeans_report(df) + "\n" + dataset_ranges(df), encoding="utf-8")
    print("[ok] laporan/1_kmeans_cek_manual.md")
    (OUT / "2_gbr_pohon_keputusan.md").write_text(gbr_report(df), encoding="utf-8")
    print("[ok] laporan/2_gbr_pohon_keputusan.md")
    (OUT / "3_format_input_model.md").write_text(input_format_report(df) + "\n" + dataset_ranges(df), encoding="utf-8")
    print("[ok] laporan/3_format_input_model.md")
    if not HAS_PLT:
        print("[info] matplotlib tidak terpasang -> gambar PNG dilewati (pip install matplotlib)")


if __name__ == "__main__":
    main()
