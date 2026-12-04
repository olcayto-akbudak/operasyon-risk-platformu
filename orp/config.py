"""Merkezi ayarlar. Tüm değerler ortam değişkeniyle ezilebilir (ORP_ önekiyle)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("ORP_ROOT", Path(__file__).resolve().parent.parent))
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
STORAGE = Path(os.environ.get("ORP_STORAGE", ROOT / "storage"))
DB_URL = os.environ.get("ORP_DB_URL", f"sqlite:///{(STORAGE / 'orp.db').as_posix()}")

# Yönetici anahtarı: yeni müşteri (tenant) açmak için. Üretimde mutlaka değiştirin.
ADMIN_TOKEN = os.environ.get("ORP_ADMIN_TOKEN", "degistir-beni")

# Öneri metni için dil modeli: "ollama" (yerel), "anthropic" ya da "none" (kural tabanlı metin)
LLM_PROVIDER = os.environ.get("ORP_LLM_PROVIDER", "ollama")
OLLAMA_URL = os.environ.get("ORP_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("ORP_OLLAMA_MODEL", "qwen3.5:9b")
ANTHROPIC_MODEL = os.environ.get("ORP_ANTHROPIC_MODEL", "claude-haiku-5-5")
LLM_TIMEOUT = float(os.environ.get("ORP_LLM_TIMEOUT", "180"))

# Risk bantları (olasılık eşikleri)
RISK_BANDS = [(0.7, "yüksek"), (0.4, "orta"), (0.0, "düşük")]

DEMO_TENANT = "demo"

for p in (DATA_RAW, DATA_PROCESSED, STORAGE):
    p.mkdir(parents=True, exist_ok=True)


def risk_band(p: float) -> str:
    for threshold, name in RISK_BANDS:
        if p >= threshold:
            return name
    return "düşük"
