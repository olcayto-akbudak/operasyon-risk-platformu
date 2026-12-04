"""Ham veriyi kanonik tabloya çevirir ve data/processed/<alan>.parquet olarak yazar."""
from __future__ import annotations

import pandas as pd

from orp.config import DATA_PROCESSED
from orp.domains import DOMAINS, get_domain


def processed_path(domain: str):
    return DATA_PROCESSED / f"{domain}.parquet"


def prepare(domain: str) -> pd.DataFrame:
    spec = get_domain(domain)
    df = spec.prepare_raw()
    df.to_parquet(processed_path(domain), index=False)
    return df


def prepare_all() -> dict[str, int]:
    return {k: len(prepare(k)) for k in DOMAINS}


def load_processed(domain: str) -> pd.DataFrame:
    p = processed_path(domain)
    if not p.exists():
        return prepare(domain)
    return pd.read_parquet(p)
