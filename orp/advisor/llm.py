"""Dil modeli katmanı. Sadece **anlatır**; sayıların hepsi model/simülasyondan gelir.

Sağlayıcı: ORP_LLM_PROVIDER = ollama (yerel, veri dışarı çıkmaz) | anthropic | none.
Erişilemezse sessizce kural tabanlı metne düşülür (sistem hiçbir zaman LLM'e bağımlı değildir).
"""
from __future__ import annotations

import os

import requests

from orp import config

SYSTEM = (
    "Sen bir operasyon danışmanısın. Sana bir risk modelinin ve simülasyonun ürettiği sayılar "
    "verilecek. Türkçe, sade, en fazla 6 cümlelik bir yönetici özeti yaz: durum, nedenler, "
    "önerilen aksiyonlar ve beklenen etki. Verilmeyen hiçbir sayı ya da bilgi uydurma; "
    "sadece verilen sayıları kullan."
)


def narrate(prompt: str, provider: str | None = None) -> tuple[str | None, str]:
    provider = (provider or config.LLM_PROVIDER).lower()
    try:
        if provider == "ollama":
            r = requests.post(f"{config.OLLAMA_URL}/api/chat", timeout=config.LLM_TIMEOUT, json={
                "model": config.OLLAMA_MODEL, "stream": False, "think": False,
                "options": {"temperature": 0.2},
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            })
            r.raise_for_status()
            return r.json()["message"]["content"].strip(), f"ollama:{config.OLLAMA_MODEL}"
        if provider == "anthropic":
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                return None, "none"
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=config.LLM_TIMEOUT,
                              headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                       "content-type": "application/json"},
                              json={"model": config.ANTHROPIC_MODEL, "max_tokens": 600, "system": SYSTEM,
                                    "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"]).strip(), f"anthropic:{config.ANTHROPIC_MODEL}"
    except Exception:  # LLM yoksa/yanıt vermezse kural tabanlı metin kullanılır
        return None, "none"
    return None, "none"
