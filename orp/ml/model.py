"""Sektörden bağımsız risk modeli (LightGBM) — eğitim, tahmin, açıklama, transfer.

Ar-Ge katkısı: `init_bundle` verildiğinde müşteri (tenant) modeli sıfırdan değil, diğer
firmaların verisiyle eğitilmiş genel modelin üzerine az veriyle ince ayar (fine-tune) yapılarak
kurulur. Böylece az geçmiş verisi olan KOBİ'ler de ilk günden kullanılabilir bir model alır.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split

from orp.domains.base import DomainSpec

DEFAULT_PARAMS = {
    "objective": "binary",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 20,
    "feature_fraction": 0.9,
    "bagging_fraction": 0.9,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "verbose": -1,
    "seed": 42,
    "num_threads": 4,
}


@dataclass
class ModelBundle:
    domain: str
    booster: lgb.Booster
    features: list[str]
    categories: dict[str, list[str]]
    metrics: dict = field(default_factory=dict)
    base_rate: float = 0.0
    n_rows: int = 0
    transfer_from: str | None = None
    trained_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def info(self) -> dict:
        return {"domain": self.domain, "metrics": self.metrics, "base_rate": self.base_rate,
                "n_rows": self.n_rows, "transfer_from": self.transfer_from,
                "trained_at": self.trained_at, "features": self.features}


def to_matrix(spec: DomainSpec, df: pd.DataFrame, categories: dict[str, list[str]] | None = None
              ) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Kanonik tabloyu modele girecek matrise çevirir (türetilmiş özellikler dahil)."""
    d = spec.apply_derive(df)
    X = pd.DataFrame(index=d.index)
    for c in spec.numeric:
        X[c] = pd.to_numeric(d[c], errors="coerce") if c in d else np.nan
    cats = dict(categories or {})
    for c in spec.categorical:
        col = d[c].astype("string") if c in d else pd.Series(pd.NA, index=d.index, dtype="string")
        if c not in cats:
            cats[c] = sorted(col.dropna().unique().tolist())
        X[c] = pd.Categorical(col, categories=cats[c])
    return X[spec.features], cats


def _split(spec: DomainSpec, df: pd.DataFrame, test_size: float):
    if spec.time_col and spec.time_col in df and df[spec.time_col].notna().all():
        d = df.sort_values(spec.time_col)
        cut = int(len(d) * (1 - test_size))
        return d.iloc[:cut], d.iloc[cut:], "zaman"
    y = df[spec.target]
    strat = y if y.value_counts().min() >= 2 else None
    tr, te = train_test_split(df, test_size=test_size, random_state=42, stratify=strat)
    return tr, te, "rastgele (tabakalı)"


def evaluate(y: np.ndarray, p: np.ndarray) -> dict:
    out = {"n": int(len(y)), "pozitif_orani": float(np.mean(y))}
    if len(np.unique(y)) < 2:
        return out
    order = np.argsort(-p)
    top = order[: max(1, len(p) // 10)]
    out.update({
        "auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        # En riskli %10'da gerçek olay oranı / genel oran
        "lift_ilk_yuzde10": float(np.mean(y[top]) / max(np.mean(y), 1e-9)),
    })
    return out


def train(spec: DomainSpec, df: pd.DataFrame, init_bundle: ModelBundle | None = None,
          params: dict | None = None, test_size: float = 0.2, num_boost_round: int = 600,
          evaluate_holdout: bool = True) -> ModelBundle:
    if spec.kind != "ml" or not spec.target:
        raise ValueError(f"{spec.key} alanı makine öğrenmesi modu kullanmıyor")
    df = df[df[spec.target].notna()].copy()
    df[spec.target] = df[spec.target].astype(int)
    if df[spec.target].nunique() < 2:
        raise ValueError("Hedef kolonda hem olumlu hem olumsuz örnek olmalı")

    categories = init_bundle.categories if init_bundle else None
    p = {**DEFAULT_PARAMS, **(params or {})}
    if init_bundle:  # ince ayarda daha küçük adım, daha az ağaç
        p["learning_rate"] = min(p["learning_rate"], 0.03)
        num_boost_round = min(num_boost_round, 200)

    metrics: dict = {}
    if evaluate_holdout and len(df) >= 50:
        tr, te, how = _split(spec, df, test_size)
        booster, categories = _fit(spec, tr, categories, p, num_boost_round, init_bundle)
        Xte, _ = to_matrix(spec, te, categories)
        pte = booster.predict(Xte)
        metrics = {"test": evaluate(te[spec.target].to_numpy(), pte), "ayrim": how,
                   "egitim_satir": len(tr), "test_satir": len(te)}
        if init_bundle:
            metrics["genel_model_test"] = evaluate(te[spec.target].to_numpy(),
                                                   predict_proba(init_bundle, spec, te))
    # Son model tüm veriyle eğitilir
    booster, categories = _fit(spec, df, categories, p, num_boost_round, init_bundle)
    return ModelBundle(domain=spec.key, booster=booster, features=spec.features,
                       categories=categories, metrics=metrics,
                       base_rate=float(df[spec.target].mean()), n_rows=len(df),
                       transfer_from=(init_bundle.domain + "@genel") if init_bundle else None)


def _fit(spec, df, categories, params, rounds, init_bundle):
    X, categories = to_matrix(spec, df, categories)
    y = df[spec.target].to_numpy()
    ds = lgb.Dataset(X, y, categorical_feature=spec.categorical, free_raw_data=False)
    booster = lgb.train(params, ds, num_boost_round=rounds,
                        init_model=init_bundle.booster if init_bundle else None,
                        keep_training_booster=False)
    return booster, categories


def predict_proba(bundle: ModelBundle, spec: DomainSpec, df: pd.DataFrame) -> np.ndarray:
    X, _ = to_matrix(spec, df, bundle.categories)
    return bundle.booster.predict(X)


def contributions(bundle: ModelBundle, spec: DomainSpec, df: pd.DataFrame) -> pd.DataFrame:
    """Her satır için özelliklerin riske katkısı (log-odds, SHAP değerleri; LightGBM yerleşik)."""
    X, _ = to_matrix(spec, df, bundle.categories)
    c = bundle.booster.predict(X, pred_contrib=True)
    return pd.DataFrame(c[:, :-1], columns=bundle.features, index=df.index)


def global_importance(bundle: ModelBundle, spec: DomainSpec, df: pd.DataFrame, sample: int = 5000
                      ) -> pd.Series:
    d = df.sample(min(sample, len(df)), random_state=0) if len(df) > sample else df
    return contributions(bundle, spec, d).abs().mean().sort_values(ascending=False)
