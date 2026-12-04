"""Tedarik: stok tükenme riski (Kaggle: Supply Chain Analysis).

Bu veri setinde geçmiş "stok tükendi" etiketi yoktur ve sadece 100 ürün vardır; makine
öğrenmesi için yetersizdir. Bu yüzden bu alan bir **dijital ikiz simülasyonu** ile çalışır:
talep ve tedarik süresi olasılık dağılımlarıyla modellenir, Monte Carlo ile her ürünün
yeni sipariş gelene kadar stoksuz kalma olasılığı hesaplanır. Etiketli veri biriktikçe
aynı alan ML moduna geçirilebilir.
"""
from __future__ import annotations

import pandas as pd

from orp.config import DATA_RAW
from orp.domains.base import DomainSpec, Lever

RAW_FILE = "supply_chain_data.csv"

COLUMN_MAP = {
    "SKU": "sku",
    "Product type": "urun_tipi",
    "Supplier name": "tedarikci",
    "Price": "fiyat",
    "Stock levels": "stok",
    "Number of products sold": "donem_satis",
    "Lead times": "tedarik_suresi_gun",
    "Order quantities": "siparis_miktari",
    "Shipping times": "sevk_suresi_gun",
    "Defect rates": "hata_orani",
    "Inspection results": "muayene",
    "Transportation modes": "tasima_modu",
    "Shipping carriers": "tasiyici",
    "Location": "lokasyon",
}

# Veri setinde satış adedinin hangi döneme ait olduğu belirtilmemiş. Varsayım: 180 gün.
# Gerçek müşteri verisinde bu değer, yüklenen satış döneminden hesaplanır.
SATIS_PERIYODU_GUN = 180


def prepare_raw() -> pd.DataFrame:
    raw = pd.read_csv(DATA_RAW / RAW_FILE)
    df = raw[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
    df["ek_gecikme_gun"] = 0.0
    return df


def derive(df: pd.DataFrame) -> pd.DataFrame:
    if "ek_gecikme_gun" not in df:
        df["ek_gecikme_gun"] = 0.0
    if "muayene" not in df:
        df["muayene"] = "Pending"
    if "hata_orani" not in df:
        df["hata_orani"] = 0.0
    if "sevk_suresi_gun" not in df:
        df["sevk_suresi_gun"] = 0.0
    df["gunluk_talep"] = df["donem_satis"] / SATIS_PERIYODU_GUN
    df["stok_kapsama_gun"] = df["stok"] / df["gunluk_talep"].clip(lower=1e-6)
    df["toplam_temin_gun"] = df["tedarik_suresi_gun"] + df["sevk_suresi_gun"] + df["ek_gecikme_gun"]
    return df


SPEC = DomainSpec(
    key="tedarik",
    title="Tedarik — stok tükenme riski (dijital ikiz)",
    description="Talep ve tedarik süresi belirsizliğini simüle ederek her ürünün yeni sipariş "
                "gelmeden stoksuz kalma olasılığını ve kayıp satışı hesaplar.",
    kind="simulation",
    entity_col="sku",
    target_label="Stok tükenme riski",
    numeric=["fiyat", "stok", "donem_satis", "tedarik_suresi_gun", "siparis_miktari",
             "sevk_suresi_gun", "hata_orani", "ek_gecikme_gun", "gunluk_talep",
             "stok_kapsama_gun", "toplam_temin_gun"],
    categorical=["urun_tipi", "tedarikci", "muayene", "tasima_modu", "tasiyici", "lokasyon"],
    labels={
        "sku": "Ürün (SKU)", "urun_tipi": "Ürün tipi", "tedarikci": "Tedarikçi", "fiyat": "Birim fiyat",
        "stok": "Stok", "donem_satis": f"Satış ({SATIS_PERIYODU_GUN} gün)",
        "tedarik_suresi_gun": "Tedarik süresi (gün)", "siparis_miktari": "Sipariş miktarı",
        "sevk_suresi_gun": "Sevk süresi (gün)", "hata_orani": "Hata oranı (%)",
        "muayene": "Giriş muayenesi", "tasima_modu": "Taşıma modu", "tasiyici": "Taşıyıcı",
        "lokasyon": "Lokasyon", "ek_gecikme_gun": "Ek tedarikçi gecikmesi (gün)",
        "gunluk_talep": "Günlük talep", "stok_kapsama_gun": "Stok kapsama (gün)",
        "toplam_temin_gun": "Toplam temin süresi (gün)",
    },
    levers=[
        Lever("stok", "Stok", "relative", min=-50, max=200, step=10, unit="%",
              action_text="Stoğu %{value} artırın (emniyet stoğu)"),
        Lever("donem_satis", "Talep", "relative", min=-50, max=100, step=10, unit="%", actionable=False),
        Lever("tedarik_suresi_gun", "Tedarik süresi", "relative", min=-50, max=100, step=10, unit="%",
              action_text="Tedarik süresini %{value} kısaltın (alternatif tedarikçi / hızlı sipariş)"),
        Lever("ek_gecikme_gun", "Tedarikçi gecikmesi", "numeric", min=0, max=30, step=1, unit=" gün",
              actionable=False),
        Lever("hata_orani", "Hata oranı", "relative", min=-80, max=200, step=10, unit="%",
              action_text="Kalite iyileştirmesiyle hata oranını %{value} düşürün"),
    ],
    synonyms={
        "sku": ["sku", "stok kodu", "ürün kodu", "malzeme kodu", "item"],
        "urun_tipi": ["product type", "ürün tipi", "stok grubu", "kategori"],
        "tedarikci": ["supplier name", "supplier", "tedarikçi", "cari", "satıcı"],
        "fiyat": ["price", "fiyat", "birim fiyat"],
        "stok": ["stock levels", "stock", "stok", "eldeki stok", "mevcut"],
        "donem_satis": ["number of products sold", "sold", "satış adedi", "satılan", "çıkış"],
        "tedarik_suresi_gun": ["lead times", "lead time", "tedarik süresi", "temin süresi"],
        "siparis_miktari": ["order quantities", "order quantity", "sipariş miktarı"],
        "sevk_suresi_gun": ["shipping times", "shipping time", "sevk süresi", "nakliye süresi"],
        "hata_orani": ["defect rates", "defect rate", "hata oranı", "fire oranı"],
        "muayene": ["inspection results", "inspection", "muayene", "kalite kontrol"],
        "tasima_modu": ["transportation modes", "transport mode", "taşıma modu"],
        "tasiyici": ["shipping carriers", "carrier", "taşıyıcı", "nakliyeci"],
        "lokasyon": ["location", "lokasyon", "depo"],
    },
    required=["sku", "stok", "donem_satis", "tedarik_suresi_gun"],
    prepare_raw=prepare_raw,
    derive=derive,
    playbook={
        "stok_kapsama_gun": "Stok, temin süresini karşılamıyor: emniyet stoğunu artırın veya siparişi öne çekin.",
        "toplam_temin_gun": "Temin süresi uzun: alternatif/yerel tedarikçi ya da hızlı taşıma değerlendirin.",
        "tedarikci": "Bu tedarikçinin teslim değişkenliği yüksek: performans görüşmesi ve ikinci kaynak.",
        "hata_orani": "Gelen ürünün bir kısmı hatalı çıkıyor ve kullanılabilir stok azalıyor: giriş kalite kontrolünü sıkılaştırın.",
    },
    value_col="fiyat",
)
