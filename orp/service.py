"""Uygulama servis katmanı: API ve arayüz aynı fonksiyonları kullanır."""
from __future__ import annotations

from typing import Any

import pandas as pd

from orp import config
from orp.advisor.recommend import recommend as _recommend
from orp.api import db
from orp.data.mapping import apply_mapping
from orp.data.prepare import load_processed
from orp.domains import DOMAINS, get_domain
from orp.ml import registry
from orp.ml.model import global_importance, train
from orp.twin.simulator import risk_scores, summarize, what_if

DEMO_KEY = __import__("os").environ.get("ORP_DEMO_KEY", "demo-anahtar")
# Demo müşterisine yüklenecek örnek boyutu (gerçek KOBİ hacmine yakın)
DEMO_ROWS = {"lojistik": 3000, "uretim": 2000, "tedarik": None}


def bootstrap(force: bool = False) -> dict:
    """Genel modelleri açık verilerle eğitir ve demo müşterisini hazırlar."""
    report = {}
    for key, spec in DOMAINS.items():
        df = load_processed(key)
        n = DEMO_ROWS[key]
        demo = df.tail(n) if n else df
        if spec.kind == "ml" and (force or registry.load_model(registry.GLOBAL, key) is None):
            # Demo firmanın kayıtları genel modelin eğitiminde kullanılmaz (sızıntı olmasın)
            bundle = train(spec, df.drop(index=demo.index))
            registry.save_model(registry.GLOBAL, bundle)
            report[key] = bundle.metrics.get("test", {})
        if force or registry.load_data(config.DEMO_TENANT, key) is None:
            registry.save_data(config.DEMO_TENANT, key, demo.drop(columns=[spec.target], errors="ignore")
                               if spec.kind == "ml" else demo)
    if not db.tenant_exists(config.DEMO_TENANT):
        db.create_tenant(config.DEMO_TENANT, "Demo Firma A.Ş.", plan="demo", api_key=DEMO_KEY)
    return report


def domains() -> list[dict]:
    return [{"key": s.key, "title": s.title, "description": s.description, "kind": s.kind,
             "target_label": s.target_label, "entity_col": s.entity_col, "required": s.required,
             "levers": [lv.__dict__ for lv in s.levers]} for s in DOMAINS.values()]


def upload(tenant: str, domain: str, df_raw: pd.DataFrame, mapping: dict[str, str] | None = None) -> dict:
    spec = get_domain(domain)
    df, report = apply_mapping(spec, df_raw, mapping)
    if report["missing_required"]:
        report["kaydedildi"] = False
        return report
    if spec.entity_col not in df:
        df[spec.entity_col] = range(1, len(df) + 1)
    registry.save_data(tenant, domain, df)
    report["kaydedildi"] = True
    report["etiketli_satir"] = int(df[spec.target].notna().sum()) if spec.target and spec.target in df else 0
    db.log(tenant, "upload", domain, {"rows": len(df), "mapping": report["mapping"]})
    return report


def _data(tenant: str, domain: str) -> pd.DataFrame:
    df = registry.load_data(tenant, domain)
    if df is None:
        raise LookupError("Bu alan için henüz veri yüklenmedi")
    return df


def train_tenant(tenant: str, domain: str, transfer: bool = True) -> dict:
    spec = get_domain(domain)
    if spec.kind != "ml":
        return {"mesaj": "Bu alan simülasyonla çalışır; eğitim gerekmez."}
    df = _data(tenant, domain)
    if not spec.target or spec.target not in df or df[spec.target].notna().sum() < 30:
        raise ValueError("Eğitim için en az 30 etiketli satır (hedef kolon) gerekli")
    init = registry.load_model(registry.GLOBAL, domain) if transfer else None
    bundle = train(spec, df, init_bundle=init)
    info = bundle.info()
    # Model seçimi: firmanın test verisinde genel model daha iyiyse genel modelle devam edilir
    own = bundle.metrics.get("test", {}).get("auc")
    gen = bundle.metrics.get("genel_model_test", {}).get("auc")
    if own is not None and gen is not None and gen > own + 0.005:
        info["secim"] = "genel model korundu (firmanın test verisinde daha iyi)"
    else:
        registry.save_model(tenant, bundle)
        info["secim"] = "müşteri modeli kaydedildi"
    db.log(tenant, "train", domain, {"transfer": transfer, "metrics": bundle.metrics, "secim": info["secim"]})
    return info


def model_info(tenant: str, domain: str) -> dict | None:
    b = registry.load_model(tenant, domain)
    if b is None:
        return None
    info = b.info()
    info["kaynak"] = "müşteri modeli" if registry.has_own_model(tenant, domain) else "genel model (transfer öncesi)"
    return info


def _bundle(tenant: str, domain: str):
    spec = get_domain(domain)
    if spec.kind != "ml":
        return None
    b = registry.load_model(tenant, domain)
    if b is None:
        raise LookupError("Model bulunamadı; önce bootstrap ya da eğitim çalıştırın")
    return b


def _subset(spec, df: pd.DataFrame, ids: list | None) -> pd.DataFrame:
    if not ids:
        return df
    sub = df[df[spec.entity_col].astype(str).isin([str(i) for i in ids])]
    if sub.empty:
        raise LookupError("Belirtilen kayıtlar bulunamadı")
    return sub


def scores(tenant: str, domain: str, limit: int = 50) -> dict:
    spec = get_domain(domain)
    df = _data(tenant, domain)
    sc = risk_scores(spec, df, _bundle(tenant, domain))
    top = sc.sort_values("risk", ascending=False).head(limit)
    detail = df.loc[top.index, [c for c in df.columns if c != spec.target]]
    rows = pd.concat([top, detail.drop(columns=[spec.entity_col], errors="ignore")], axis=1)
    return {"ozet": summarize(sc), "en_riskliler": rows, "tum_skorlar": sc}


def importance(tenant: str, domain: str) -> pd.Series | None:
    spec = get_domain(domain)
    if spec.kind != "ml":
        return None
    return global_importance(_bundle(tenant, domain), spec, _data(tenant, domain))


def simulate(tenant: str, domain: str, changes: dict[str, Any], ids: list | None = None) -> dict:
    spec = get_domain(domain)
    df = _subset(spec, _data(tenant, domain), ids)
    out = what_if(spec, df, changes, _bundle(tenant, domain))
    db.log(tenant, "simulate", domain, {"changes": changes, "n": len(df)})
    return out


def recommend(tenant: str, domain: str, ids: list | None = None, only_high_risk: bool = True,
              use_llm: bool = True) -> dict:
    spec = get_domain(domain)
    df = _subset(spec, _data(tenant, domain), ids)
    bundle = _bundle(tenant, domain)
    if not ids and only_high_risk:
        sc = risk_scores(spec, df, bundle)
        high = df.loc[sc["risk_bandi"] == "yüksek"]
        df = high if len(high) else df
        if spec.kind == "ml" and len(df) > 500:  # arama maliyetini sınırla
            df = df.sample(500, random_state=0)
    out = _recommend(spec, df, bundle, use_llm=use_llm)
    db.log(tenant, "recommend", domain, {"ids": ids, "n": len(df), "kaynak": out["anlatim_kaynagi"]})
    return out
