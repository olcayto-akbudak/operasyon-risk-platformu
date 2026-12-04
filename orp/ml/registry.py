"""Model ve veri deposu: her müşterinin (tenant) modeli ve verisi ayrı klasörde tutulur.

storage/
  global/<alan>/model.joblib          ← açık verilerle eğitilmiş genel model (transferin kaynağı)
  tenants/<tenant>/<alan>/model.joblib
  tenants/<tenant>/<alan>/data.parquet
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import joblib
import pandas as pd

from orp.config import STORAGE
from orp.ml.model import ModelBundle

GLOBAL = "__global__"
_SAFE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


def _dir(tenant: str, domain: str) -> Path:
    if tenant != GLOBAL and not _SAFE.match(tenant):
        raise ValueError("Geçersiz müşteri kimliği")
    base = STORAGE / "global" if tenant == GLOBAL else STORAGE / "tenants" / tenant
    p = base / domain
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_model(tenant: str, bundle: ModelBundle) -> Path:
    d = _dir(tenant, bundle.domain)
    joblib.dump(bundle, d / "model.joblib")
    (d / "model.json").write_text(json.dumps(bundle.info(), ensure_ascii=False, indent=2), encoding="utf-8")
    return d / "model.joblib"


def load_model(tenant: str, domain: str, fallback_global: bool = True) -> ModelBundle | None:
    p = _dir(tenant, domain) / "model.joblib"
    if p.exists():
        return joblib.load(p)
    if fallback_global and tenant != GLOBAL:
        return load_model(GLOBAL, domain, fallback_global=False)
    return None


def has_own_model(tenant: str, domain: str) -> bool:
    return (_dir(tenant, domain) / "model.joblib").exists()


def save_data(tenant: str, domain: str, df: pd.DataFrame) -> Path:
    p = _dir(tenant, domain) / "data.parquet"
    df.to_parquet(p, index=False)
    return p


def load_data(tenant: str, domain: str) -> pd.DataFrame | None:
    p = _dir(tenant, domain) / "data.parquet"
    return pd.read_parquet(p) if p.exists() else None
