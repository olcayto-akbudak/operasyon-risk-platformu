"""Sektör bağımsızlığın temeli: her sektör bir DomainSpec ile tanımlanır.

Çekirdek (model eğitimi, açıklama, simülasyon, öneri, API, arayüz) hiçbir sektörü
bilmez; sadece DomainSpec'i okur. Yeni bir sektör eklemek = yeni bir DomainSpec yazmak.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal

import pandas as pd


@dataclass
class Lever:
    """'Ya şöyle olursa' senaryosunda oynanabilen bir değişken (karar kolu)."""

    feature: str
    label: str
    kind: Literal["numeric", "categorical", "relative"]
    # numeric: mutlak değer aralığı; relative: yüzde değişim aralığı (ör. -50..+100)
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: list[str] | None = None
    unit: str = ""
    # Öneri motorunda aksiyon cümlesi: "{label} değerini {value}{unit} yapın" yerine özel metin
    action_text: str | None = None
    # Öneri motoru bu kolu deneyebilir mi (ör. hava sıcaklığı kontrol edilemez)
    actionable: bool = True


@dataclass
class DomainSpec:
    key: str
    title: str
    description: str
    kind: Literal["ml", "simulation"]
    entity_col: str  # satırı tanımlayan kimlik (sipariş no, makine no, SKU)
    target: str | None = None  # ml alanlarında 0/1 hedef
    target_label: str = "Risk"
    time_col: str | None = None  # varsa zamana göre eğitim/test ayrımı yapılır
    numeric: list[str] = field(default_factory=list)
    categorical: list[str] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)  # kolon -> Türkçe ad
    levers: list[Lever] = field(default_factory=list)
    # Müşteri dosyalarındaki kolon adlarını kanonik adlara eşlemek için eş anlamlılar
    synonyms: dict[str, list[str]] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)
    # Ham Kaggle verisini kanonik tabloya çeviren fonksiyon
    prepare_raw: Callable[[], pd.DataFrame] | None = None
    # Kanonik tablodan türetilmiş özellikleri (feature engineering) ekler
    derive: Callable[[pd.DataFrame], pd.DataFrame] | None = None
    # Sektöre özgü, insan tarafından yazılmış aksiyon ipuçları: faktör -> öneri
    playbook: dict[str, str] = field(default_factory=dict)
    # Beklenen kayıp (TL) = risk × value_col (satır bazında parasal değer) ya da risk × unit_cost
    value_col: str | None = None
    unit_cost: float = 0.0

    @property
    def features(self) -> list[str]:
        return self.numeric + self.categorical

    def label(self, col: str) -> str:
        return self.labels.get(col, col)

    def lever(self, feature: str) -> Lever | None:
        return next((lv for lv in self.levers if lv.feature == feature), None)

    def apply_derive(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.derive(df.copy()) if self.derive else df.copy()
