"""Müşteri (tenant) ve denetim kaydı veritabanı. Varsayılan SQLite; üretimde ORP_DB_URL ile PostgreSQL."""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, create_engine, insert, select

from orp import config

engine = create_engine(config.DB_URL, future=True)
meta = MetaData()

tenants = Table(
    "tenants", meta,
    Column("id", String(63), primary_key=True),
    Column("name", String(200), nullable=False),
    Column("plan", String(30), nullable=False, default="deneme"),
    Column("api_key_hash", String(64), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

audit = Table(
    "audit", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("tenant_id", String(63), nullable=False, index=True),
    Column("action", String(50), nullable=False),
    Column("domain", String(50)),
    Column("detail", Text),
    Column("at", DateTime(timezone=True), nullable=False),
)

meta.create_all(engine)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_tenant(tenant_id: str, name: str, plan: str = "deneme", api_key: str | None = None) -> str:
    """Yeni müşteri açar; API anahtarını **bir kez** döndürür (veritabanında sadece özeti tutulur)."""
    key = api_key or "orp_" + secrets.token_urlsafe(24)
    with engine.begin() as c:
        c.execute(insert(tenants).values(id=tenant_id, name=name, plan=plan, api_key_hash=_hash(key),
                                         created_at=datetime.now(timezone.utc)))
    return key


def tenant_by_key(key: str) -> dict | None:
    with engine.connect() as c:
        row = c.execute(select(tenants).where(tenants.c.api_key_hash == _hash(key))).mappings().first()
    return dict(row) if row else None


def tenant_exists(tenant_id: str) -> bool:
    with engine.connect() as c:
        return c.execute(select(tenants.c.id).where(tenants.c.id == tenant_id)).first() is not None


def log(tenant_id: str, action: str, domain: str | None = None, detail: dict | None = None) -> None:
    with engine.begin() as c:
        c.execute(insert(audit).values(tenant_id=tenant_id, action=action, domain=domain,
                                       detail=json.dumps(detail or {}, ensure_ascii=False, default=str),
                                       at=datetime.now(timezone.utc)))


def recent_audit(tenant_id: str, limit: int = 50) -> list[dict]:
    with engine.connect() as c:
        rows = c.execute(select(audit).where(audit.c.tenant_id == tenant_id)
                         .order_by(audit.c.id.desc()).limit(limit)).mappings().all()
    return [dict(r) for r in rows]
