"""Müşteri dosyasındaki kolonları kanonik şemaya eşler.

Her firmanın Excel'i farklıdır; SaaS'ın en kritik adımı budur. Önce eş anlamlı listesiyle
birebir eşleşme, sonra bulanık (fuzzy) eşleşme denenir. Sonuç kullanıcıya önerilir,
kullanıcı arayüzde düzeltebilir.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

import pandas as pd

from orp.domains.base import DomainSpec

_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s)).translate(_TR).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def canonical_columns(spec: DomainSpec) -> list[str]:
    cols = [spec.entity_col] + list(spec.synonyms)
    if spec.time_col:
        cols.append(spec.time_col)
    if spec.target:
        cols.append(spec.target)
    return list(dict.fromkeys(cols))


def suggest_mapping(spec: DomainSpec, columns: list[str], cutoff: float = 0.82) -> dict[str, str]:
    """Kaynak kolon -> kanonik kolon önerisi döndürür."""
    lookup: dict[str, str] = {}
    for canon in canonical_columns(spec):
        lookup[_norm(canon)] = canon
        lookup[_norm(spec.label(canon))] = canon
        for syn in spec.synonyms.get(canon, []):
            lookup[_norm(syn)] = canon

    mapping: dict[str, str] = {}
    used: set[str] = set()
    # 1) birebir
    for col in columns:
        canon = lookup.get(_norm(col))
        if canon and canon not in used:
            mapping[col] = canon
            used.add(canon)
    # 2) bulanık
    keys = list(lookup)
    for col in columns:
        if col in mapping:
            continue
        best = difflib.get_close_matches(_norm(col), keys, n=1, cutoff=cutoff)
        if best and lookup[best[0]] not in used:
            mapping[col] = lookup[best[0]]
            used.add(lookup[best[0]])
    return mapping


def apply_mapping(spec: DomainSpec, df: pd.DataFrame, mapping: dict[str, str] | None = None
                  ) -> tuple[pd.DataFrame, dict]:
    """Eşlemeyi uygular; eksik zorunlu kolonları ve tip sorunlarını raporlar."""
    mapping = mapping or suggest_mapping(spec, list(df.columns))
    out = df.rename(columns=mapping)
    out = out[[c for c in out.columns if c in set(mapping.values())]].copy()
    missing = [c for c in spec.required if c not in out.columns]
    report = {"mapping": mapping, "missing_required": missing, "rows": len(out), "warnings": []}

    for c in spec.numeric:
        if c in out.columns:
            before = out[c].isna().sum()
            if not pd.api.types.is_numeric_dtype(out[c]):
                out[c] = pd.to_numeric(out[c].astype(str).str.replace(",", ".", regex=False),
                                       errors="coerce")
            bad = int(out[c].isna().sum() - before)
            if bad:
                report["warnings"].append(f"{c}: {bad} satır sayıya çevrilemedi")
    if spec.time_col and spec.time_col in out.columns:
        out[spec.time_col] = pd.to_datetime(out[spec.time_col], errors="coerce", dayfirst=True)
    if spec.target and spec.target in out.columns:
        t = out[spec.target]
        if not pd.api.types.is_numeric_dtype(t):
            t = t.astype(str).map(_norm).map(
                {"1": 1, "0": 0, "evet": 1, "hayir": 0, "yes": 1, "no": 0, "true": 1, "false": 0})
        out[spec.target] = pd.to_numeric(t, errors="coerce")
    return out, report
