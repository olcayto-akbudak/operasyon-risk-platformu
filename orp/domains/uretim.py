"""Üretim: makine arıza riski (Kaggle: Machine Predictive Maintenance / AI4I 2020)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from orp.config import DATA_RAW
from orp.domains.base import DomainSpec, Lever

RAW_FILE = "predictive_maintenance.csv"

COLUMN_MAP = {
    "UDI": "kayit_id",
    "Product ID": "makine_id",
    "Type": "kalite_tipi",
    "Air temperature [K]": "hava_sicakligi_k",
    "Process temperature [K]": "proses_sicakligi_k",
    "Rotational speed [rpm]": "devir_rpm",
    "Torque [Nm]": "tork_nm",
    "Tool wear [min]": "takim_asinmasi_dk",
    "Target": "ariza",
}


def prepare_raw() -> pd.DataFrame:
    raw = pd.read_csv(DATA_RAW / RAW_FILE)
    return raw[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)


def derive(df: pd.DataFrame) -> pd.DataFrame:
    df["sicaklik_farki_k"] = df["proses_sicakligi_k"] - df["hava_sicakligi_k"]
    df["guc_w"] = df["tork_nm"] * df["devir_rpm"] * 2 * np.pi / 60
    df["asinma_x_tork"] = df["takim_asinmasi_dk"] * df["tork_nm"]
    return df


SPEC = DomainSpec(
    key="uretim",
    title="Üretim — makine arıza riski",
    description="Sensör ve proses verisinden bir sonraki çalışma döneminde arıza olasılığını tahmin eder.",
    kind="ml",
    entity_col="kayit_id",
    target="ariza",
    target_label="Arıza riski",
    numeric=["hava_sicakligi_k", "proses_sicakligi_k", "devir_rpm", "tork_nm", "takim_asinmasi_dk",
             "sicaklik_farki_k", "guc_w", "asinma_x_tork"],
    categorical=["kalite_tipi"],
    labels={
        "kayit_id": "Kayıt", "makine_id": "Makine/ürün", "kalite_tipi": "Kalite tipi (L/M/H)",
        "hava_sicakligi_k": "Ortam sıcaklığı (K)", "proses_sicakligi_k": "Proses sıcaklığı (K)",
        "devir_rpm": "Devir (rpm)", "tork_nm": "Tork (Nm)", "takim_asinmasi_dk": "Takım aşınması (dk)",
        "sicaklik_farki_k": "Proses–ortam sıcaklık farkı (K)", "guc_w": "Güç (W)",
        "asinma_x_tork": "Aşınma × tork yükü", "ariza": "Arıza",
    },
    levers=[
        Lever("takim_asinmasi_dk", "Takım aşınması", "numeric", min=0, max=250, step=10, unit=" dk",
              action_text="Takımı değiştirin (aşınma {value} dk seviyesine iner)"),
        Lever("tork_nm", "Tork", "numeric", min=10, max=70, step=2.5, unit=" Nm",
              action_text="Yükü azaltıp torku {value} Nm'ye çekin"),
        Lever("devir_rpm", "Devir", "numeric", min=1200, max=2800, step=100, unit=" rpm",
              action_text="Devri {value} rpm'e ayarlayın"),
        Lever("proses_sicakligi_k", "Proses sıcaklığı", "numeric", min=305, max=314, step=0.5, unit=" K",
              action_text="Soğutmayı iyileştirip proses sıcaklığını {value} K'e indirin"),
        Lever("hava_sicakligi_k", "Ortam sıcaklığı", "numeric", min=295, max=305, step=0.5, unit=" K",
              actionable=False),
    ],
    synonyms={
        "kayit_id": ["udi", "id", "kayıt no", "olay no"],
        "makine_id": ["product id", "machine id", "makine", "tezgah", "ekipman"],
        "kalite_tipi": ["type", "kalite", "quality"],
        "hava_sicakligi_k": ["air temperature [k]", "air temperature", "ortam sıcaklığı"],
        "proses_sicakligi_k": ["process temperature [k]", "process temperature", "proses sıcaklığı"],
        "devir_rpm": ["rotational speed [rpm]", "rpm", "devir", "speed"],
        "tork_nm": ["torque [nm]", "torque", "tork"],
        "takim_asinmasi_dk": ["tool wear [min]", "tool wear", "takım aşınması", "aşınma"],
        "ariza": ["target", "failure", "arıza", "machine failure"],
    },
    required=["kayit_id", "hava_sicakligi_k", "proses_sicakligi_k", "devir_rpm", "tork_nm",
              "takim_asinmasi_dk", "kalite_tipi"],
    prepare_raw=prepare_raw,
    derive=derive,
    playbook={
        "takim_asinmasi_dk": "Takım ömrünün sonuna yaklaşılmış: bir sonraki vardiya başında takım değişimi planlayın.",
        "asinma_x_tork": "Aşınmış takım yüksek yük altında çalışıyor: önce yükü azaltın, ardından takımı değiştirin.",
        "tork_nm": "Tork olağan aralığın dışında: aşırı yük ya da sıkışma kontrol edilmeli.",
        "guc_w": "Güç tüketimi olağan aralığın dışında: motor ve tahrik kontrolü yapın.",
        "devir_rpm": "Devir düşük ve tork yüksek: güç arızası riski; reçete parametrelerini kontrol edin.",
        "sicaklik_farki_k": "Proses ile ortam arasındaki fark düşük: ısı atımı yetersiz, soğutmayı kontrol edin.",
        "proses_sicakligi_k": "Proses sıcaklığı yüksek: soğutma sistemini kontrol edin.",
    },
    unit_cost=25_000,  # TL; varsayılan arıza maliyeti — firmaya göre teyit edilmeli
)
