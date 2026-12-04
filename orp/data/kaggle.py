"""Kaggle'dan açık veri setlerini indirir (kimlik bilgisi gerektirmeyen kagglehub ile)."""
from __future__ import annotations

import shutil
from pathlib import Path

from orp.config import DATA_RAW

# alan -> (Kaggle veri seti, gerekli dosyalar)
DATASETS = {
    "lojistik": ("shashwatwork/dataco-smart-supply-chain-for-big-data-analysis",
                 ["DataCoSupplyChainDataset.csv", "DescriptionDataCoSupplyChain.csv"]),
    "tedarik": ("harshsingh2209/supply-chain-analysis", ["supply_chain_data.csv"]),
    "uretim": ("shivamb/machine-predictive-maintenance-classification", ["predictive_maintenance.csv"]),
}


def download(domains: list[str] | None = None, force: bool = False) -> dict[str, list[Path]]:
    import kagglehub

    out: dict[str, list[Path]] = {}
    for key, (ref, files) in DATASETS.items():
        if domains and key not in domains:
            continue
        targets = [DATA_RAW / f for f in files]
        if not force and all(t.exists() for t in targets):
            out[key] = targets
            continue
        src = Path(kagglehub.dataset_download(ref))
        for f, t in zip(files, targets):
            hit = next(src.rglob(f), None)
            if hit is None:
                raise FileNotFoundError(f"{ref} içinde {f} bulunamadı")
            shutil.copy2(hit, t)
        out[key] = targets
    return out
