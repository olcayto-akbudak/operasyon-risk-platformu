"""Tedarik dijital ikizi: Monte Carlo ile stok tükenme olasılığı ve kayıp satış.

Model (her ürün için, n_sims senaryo):
  1. Faz — yeni sipariş gelene kadar: temin süresi L ~ Gamma(ortalama=toplam_temin_gun, CV=tedarikçi değişkenliği)
     bu sürede talep D1 ~ Poisson(günlük_talep × L). D1 > stok ise stok tükenir.
  2. Faz — sipariş geldikten sonraki PLAN_UFKU_GUN: gelen kullanılabilir miktar = sipariş × (1 − hata oranı),
     talep D2 ~ Poisson(günlük_talep × ufuk). Toplam talep toplam kullanılabilir stoğu aşarsa tükenir.
Tedarikçi değişkenliği (CV), o tedarikçinin giriş muayenesinden kalma oranından türetilir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PLAN_UFKU_GUN = 30
MUAYENE_CV = {"fail": 0.5, "pending": 0.3, "pass": 0.15}


def supplier_cv(df: pd.DataFrame) -> pd.Series:
    if "muayene" not in df:
        return pd.Series(0.3, index=df.index)
    row_cv = df["muayene"].astype(str).str.lower().map(MUAYENE_CV).fillna(0.3)
    if "tedarikci" in df and df["tedarikci"].notna().any():
        # Aynı tedarikçinin tüm ürünlerindeki muayene sonucunun ortalaması: daha kararlı tahmin
        return row_cv.groupby(df["tedarikci"]).transform("mean").fillna(row_cv)
    return row_cv


def simulate_stockout(d: pd.DataFrame, n_sims: int = 4000, seed: int = 42) -> pd.DataFrame:
    """`d` türetilmiş kolonları içermelidir (DomainSpec.derive)."""
    rng = np.random.default_rng(seed)
    n = len(d)
    lam = d["gunluk_talep"].to_numpy(float)[:, None]
    stock = d["stok"].to_numpy(float)[:, None]
    mean_L = np.clip(d["toplam_temin_gun"].to_numpy(float), 0.1, None)[:, None]
    cv = supplier_cv(d).to_numpy(float)[:, None]
    shape = 1.0 / cv**2
    L = rng.gamma(shape, mean_L / shape, size=(n, n_sims))
    D1 = rng.poisson(lam * L)
    defect = np.clip(d.get("hata_orani", pd.Series(0.0, index=d.index)).to_numpy(float), 0, 100)[:, None] / 100
    usable_in = d.get("siparis_miktari", pd.Series(0.0, index=d.index)).to_numpy(float)[:, None] * (1 - defect)
    D2 = rng.poisson(np.broadcast_to(lam * PLAN_UFKU_GUN, (n, n_sims)))
    out1 = D1 > stock
    out2 = (D1 + D2) > (stock + usable_in)
    lost = np.maximum(0, D1 - stock) + np.maximum(0, D2 - np.maximum(0, stock - D1) - usable_in)
    return pd.DataFrame({
        "risk": (out1 | out2).mean(axis=1),
        "risk_temin_oncesi": out1.mean(axis=1),
        "beklenen_kayip_adet": lost.mean(axis=1),
        "ort_temin_gun": L.mean(axis=1),
    }, index=d.index)
