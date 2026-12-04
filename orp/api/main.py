"""REST API (SaaS arka ucu). Çalıştırma: uvicorn orp.api.main:app --reload

Kimlik doğrulama: her istekte `X-API-Key` başlığı (müşteriye özel). Yeni müşteri açmak için
`X-Admin-Token` ile POST /admin/tenants. Belgeler: http://localhost:8000/docs
"""
from __future__ import annotations

import io
import json
import math
from contextlib import asynccontextmanager
from typing import Any

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from orp import __version__, config, service
from orp.api import db
from orp.domains import DOMAINS

@asynccontextmanager
async def lifespan(_app):
    service.bootstrap()  # genel modeller ve demo müşterisi yoksa hazırlanır
    yield


# FastAPI'nin yerleşik OpenTelemetry katmanı kapalı: kurulu opentelemetry-api sürümüyle
# uyumsuz ve şu an gözlemleme altyapısı yok. İzleme eklenince buradan açılır.
app = FastAPI(lifespan=lifespan, telemetry={"tracing": False, "metrics": False, "logs": False},
              title="Operasyonel Risk Platformu API", version=__version__,
              description="Şirket verisinden operasyonel risk tahmini, dijital ikiz simülasyonu ve "
                          "yapay zekâ destekli çözüm önerisi.")

MAX_UPLOAD_MB = 50


def _clean(o: Any) -> Any:
    """numpy/pandas tiplerini JSON'a uygun hale getirir."""
    if isinstance(o, pd.DataFrame):
        return _clean(o.to_dict(orient="records"))
    if isinstance(o, pd.Series):
        return _clean(o.to_dict())
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def tenant(x_api_key: str = Header(..., alias="X-API-Key")) -> dict:
    t = db.tenant_by_key(x_api_key)
    if not t:
        raise HTTPException(401, "Geçersiz API anahtarı")
    return t


def domain_ok(domain: str) -> str:
    if domain not in DOMAINS:
        raise HTTPException(404, f"Bilinmeyen alan: {domain}")
    return domain


def _errors(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


class TenantIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,62}$", examples=["acme-lojistik"])
    name: str
    plan: str = "deneme"


class SimIn(BaseModel):
    degisiklik: dict[str, Any] = Field(examples=[{"takim_asinmasi_dk": 0}])
    kayitlar: list[str] | None = None


class RecIn(BaseModel):
    kayitlar: list[str] | None = None
    sadece_yuksek_risk: bool = True
    llm: bool = True


@app.get("/health")
def health() -> dict:
    return {"durum": "ok", "surum": __version__, "llm": config.LLM_PROVIDER}


@app.post("/admin/tenants", status_code=201)
def create_tenant(body: TenantIn, x_admin_token: str = Header(..., alias="X-Admin-Token")) -> dict:
    if x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(403, "Yetkisiz")
    if db.tenant_exists(body.id):
        raise HTTPException(409, "Bu müşteri zaten var")
    key = db.create_tenant(body.id, body.name, body.plan)
    return {"id": body.id, "api_key": key, "not": "Anahtar sadece bu yanıtta gösterilir; saklayın."}


@app.get("/v1/me")
def me(t: dict = Depends(tenant)) -> dict:
    return {"id": t["id"], "ad": t["name"], "plan": t["plan"]}


@app.get("/v1/domains")
def list_domains(_: dict = Depends(tenant)) -> list[dict]:
    return service.domains()


@app.post("/v1/{domain}/upload")
async def upload(domain: str = Depends(domain_ok), file: UploadFile = File(...),
                 mapping: str | None = Form(None, description='JSON: {"kaynak kolon": "kanonik kolon"}'),
                 t: dict = Depends(tenant)) -> dict:
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Dosya {MAX_UPLOAD_MB} MB sınırını aşıyor")
    name = (file.filename or "").lower()
    try:
        if name.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(raw))
        else:
            text = raw.decode("utf-8-sig", errors="replace")
            sep = ";" if text[:2000].count(";") > text[:2000].count(",") else ","
            df = pd.read_csv(io.StringIO(text), sep=sep)
    except Exception as e:
        raise HTTPException(422, f"Dosya okunamadı: {e}") from e
    m = json.loads(mapping) if mapping else None
    return _clean(_errors(service.upload, t["id"], domain, df, m))


@app.post("/v1/{domain}/train")
def train(domain: str = Depends(domain_ok), transfer: bool = Query(True), t: dict = Depends(tenant)) -> dict:
    return _clean(_errors(service.train_tenant, t["id"], domain, transfer))


@app.get("/v1/{domain}/model")
def model(domain: str = Depends(domain_ok), t: dict = Depends(tenant)) -> dict:
    info = service.model_info(t["id"], domain)
    if info is None:
        raise HTTPException(404, "Model yok")
    return _clean(info)


@app.get("/v1/{domain}/risks")
def risks(domain: str = Depends(domain_ok), limit: int = Query(50, ge=1, le=1000),
          t: dict = Depends(tenant)) -> dict:
    out = _errors(service.scores, t["id"], domain, limit)
    out.pop("tum_skorlar")
    return _clean(out)


@app.post("/v1/{domain}/simulate")
def simulate(body: SimIn, domain: str = Depends(domain_ok), t: dict = Depends(tenant)) -> dict:
    out = _errors(service.simulate, t["id"], domain, body.degisiklik, body.kayitlar)
    out["satirlar"] = out["satirlar"].sort_values("degisim").head(100)
    return _clean(out)


@app.post("/v1/{domain}/recommend")
def recommend(body: RecIn, domain: str = Depends(domain_ok), t: dict = Depends(tenant)) -> dict:
    return _clean(_errors(service.recommend, t["id"], domain, body.kayitlar, body.sadece_yuksek_risk, body.llm))


@app.get("/v1/audit")
def audit(limit: int = Query(50, ge=1, le=500), t: dict = Depends(tenant)) -> list[dict]:
    return _clean(db.recent_audit(t["id"], limit))


@app.exception_handler(Exception)
async def _unhandled(_, exc: Exception):  # iç hata ayrıntısı müşteriye sızdırılmaz
    return JSONResponse(status_code=500, content={"detail": "Beklenmeyen bir hata oluştu"})
