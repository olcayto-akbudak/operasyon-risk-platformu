"""Dijital ikiz çekirdeği: skor, 'ya şöyle olursa' senaryosu ve kayıp hesabı.

Tüm alanlar aynı akıştan geçer: kanonik tablo → (senaryo kolları) → türetme → model/simülasyon.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from orp.config import risk_band
from orp.domains.base import DomainSpec
from orp.ml.model import ModelBundle, predict_proba
from orp.twin.supply import simulate_stockout


def apply_levers(spec: DomainSpec, df: pd.DataFrame, changes: dict[str, Any]) -> pd.DataFrame:
    """changes: {kol: değer}. numeric → mutlak değer, relative → yüzde değişim, categorical → seçenek."""
    out = df.copy()
    for feat, val in (changes or {}).items():
        lever = spec.lever(feat)
        if lever is None:
            raise ValueError(f"'{feat}' bu alanda bir senaryo kolu değil")
        if val is None:
            continue
        if lever.kind == "relative":
            out[feat] = pd.to_numeric(out[feat], errors="coerce") * (1 + float(val) / 100)
        elif lever.kind == "numeric":
            out[feat] = float(val)
        else:
            if lever.options and val not in lever.options:
                raise ValueError(f"'{feat}' için geçersiz seçenek: {val}")
            out[feat] = val
    return out


def risk_scores(spec: DomainSpec, df: pd.DataFrame, bundle: ModelBundle | None = None,
                n_sims: int = 4000) -> pd.DataFrame:
    """Her satır için risk, bant ve beklenen kayıp (TL)."""
    if spec.kind == "ml":
        if bundle is None:
            raise ValueError("Bu alan için eğitilmiş model gerekli")
        risk = predict_proba(bundle, spec, df)
        out = pd.DataFrame({"risk": risk}, index=df.index)
        value = (pd.to_numeric(df[spec.value_col], errors="coerce").fillna(0).to_numpy()
                 if spec.value_col and spec.value_col in df else spec.unit_cost)
        out["beklenen_kayip_tl"] = risk * value
    else:
        d = spec.apply_derive(df)
        out = simulate_stockout(d, n_sims=n_sims)
        price = pd.to_numeric(d.get(spec.value_col, 0), errors="coerce").fillna(0)
        out["beklenen_kayip_tl"] = out["beklenen_kayip_adet"] * price
    out["risk_bandi"] = out["risk"].map(risk_band)
    out.insert(0, spec.entity_col, df[spec.entity_col].values if spec.entity_col in df else df.index)
    return out


def summarize(scores: pd.DataFrame) -> dict:
    return {
        "kayit": int(len(scores)),
        "ortalama_risk": float(scores["risk"].mean()),
        "yuksek_riskli": int((scores["risk_bandi"] == "yüksek").sum()),
        "orta_riskli": int((scores["risk_bandi"] == "orta").sum()),
        "beklenen_kayip_tl": float(scores["beklenen_kayip_tl"].sum()),
    }


def what_if(spec: DomainSpec, df: pd.DataFrame, changes: dict[str, Any],
            bundle: ModelBundle | None = None) -> dict:
    before = risk_scores(spec, df, bundle)
    after = risk_scores(spec, apply_levers(spec, df, changes), bundle)
    rows = pd.DataFrame({
        spec.entity_col: before[spec.entity_col].values,
        "risk_once": before["risk"].values, "risk_sonra": after["risk"].values,
        "kayip_once_tl": before["beklenen_kayip_tl"].values,
        "kayip_sonra_tl": after["beklenen_kayip_tl"].values,
    })
    rows["degisim"] = rows["risk_sonra"] - rows["risk_once"]
    return {"once": summarize(before), "sonra": summarize(after), "degisiklik": changes,
            "satirlar": rows}


def lever_grid(spec: DomainSpec, feature: str, current: float | str | None = None) -> list:
    lv = spec.lever(feature)
    if lv.kind == "categorical":
        return [o for o in (lv.options or []) if o != current]
    vals = np.arange(lv.min, lv.max + 1e-9, lv.step).round(4).tolist()
    if lv.kind == "relative":
        return [v for v in vals if v != 0]
    return [v for v in vals if current is None or v != current]
