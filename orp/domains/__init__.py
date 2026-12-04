"""Alan (sektör) kayıt defteri. Yeni sektör = yeni modül + buraya bir satır."""
from __future__ import annotations

from orp.domains.base import DomainSpec, Lever
from orp.domains import lojistik, tedarik, uretim

DOMAINS: dict[str, DomainSpec] = {s.key: s for s in (lojistik.SPEC, uretim.SPEC, tedarik.SPEC)}


def get_domain(key: str) -> DomainSpec:
    try:
        return DOMAINS[key]
    except KeyError as e:
        raise KeyError(f"Bilinmeyen alan: {key}. Geçerli alanlar: {', '.join(DOMAINS)}") from e


__all__ = ["DOMAINS", "DomainSpec", "Lever", "get_domain"]
