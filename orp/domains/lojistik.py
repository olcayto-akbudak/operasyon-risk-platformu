"""Lojistik: sevkiyat gecikme riski (Kaggle: DataCo Smart Supply Chain)."""
from __future__ import annotations

import pandas as pd

from orp.config import DATA_RAW
from orp.domains.base import DomainSpec, Lever

RAW_FILE = "DataCoSupplyChainDataset.csv"

# Ham kolon -> kanonik kolon. Kişisel veriler (müşteri adı, e-posta, şifre, adres)
# bilinçli olarak alınmaz.
COLUMN_MAP = {
    "Order Item Id": "siparis_id",
    "order date (DateOrders)": "siparis_tarihi",
    "Shipping Mode": "gonderim_modu",
    "Days for shipment (scheduled)": "planlanan_gun",
    "Market": "pazar",
    "Order Region": "bolge",
    "Category Name": "kategori",
    "Department Name": "departman",
    "Customer Segment": "musteri_segmenti",
    "Type": "odeme_tipi",
    "Order Item Quantity": "miktar",
    "Order Item Discount Rate": "indirim_orani",
    "Order Item Product Price": "urun_fiyati",
    "Sales": "satis_tutari",
    "Order Item Profit Ratio": "kar_orani",
    "Late_delivery_risk": "gecikme",
}


def prepare_raw() -> pd.DataFrame:
    raw = pd.read_csv(DATA_RAW / RAW_FILE, encoding="latin-1")
    # İptal edilen sevkiyatların teslim durumu anlamsız; eğitimden çıkarılır.
    raw = raw[raw["Delivery Status"] != "Shipping canceled"]
    df = raw[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
    df["siparis_tarihi"] = pd.to_datetime(df["siparis_tarihi"], format="%m/%d/%Y %H:%M")
    return df.sort_values("siparis_tarihi").reset_index(drop=True)


def derive(df: pd.DataFrame) -> pd.DataFrame:
    # Senaryo kolları türetilmiş kolonları (ör. sipariş saati) ezebilsin diye
    # sadece eksik olanlar hesaplanır.
    t = pd.to_datetime(df["siparis_tarihi"]) if "siparis_tarihi" in df else None
    for col, fn in (("siparis_saati", lambda x: x.dt.hour), ("haftanin_gunu", lambda x: x.dt.dayofweek),
                    ("ay", lambda x: x.dt.month)):
        if col not in df and t is not None:
            df[col] = fn(t)
    return df


SPEC = DomainSpec(
    key="lojistik",
    title="Lojistik — sevkiyat gecikme riski",
    description="Siparişin taahhüt edilen sürede teslim edilememe olasılığını tahmin eder.",
    kind="ml",
    entity_col="siparis_id",
    target="gecikme",
    target_label="Gecikme riski",
    time_col="siparis_tarihi",
    # planlanan_gun, gonderim_modu'nun birebir karşılığı olduğu için özellik olarak alınmaz
    numeric=["miktar", "indirim_orani", "urun_fiyati", "satis_tutari", "kar_orani",
             "siparis_saati", "haftanin_gunu", "ay"],
    categorical=["gonderim_modu", "pazar", "bolge", "kategori", "departman",
                 "musteri_segmenti", "odeme_tipi"],
    labels={
        "siparis_id": "Sipariş kalemi", "siparis_tarihi": "Sipariş tarihi",
        "gonderim_modu": "Gönderim modu", "planlanan_gun": "Taahhüt edilen gün",
        "pazar": "Pazar", "bolge": "Bölge", "kategori": "Ürün kategorisi",
        "departman": "Departman", "musteri_segmenti": "Müşteri segmenti",
        "odeme_tipi": "Ödeme tipi", "miktar": "Miktar", "indirim_orani": "İndirim oranı",
        "urun_fiyati": "Ürün fiyatı", "satis_tutari": "Satış tutarı", "kar_orani": "Kâr oranı",
        "siparis_saati": "Sipariş saati", "haftanin_gunu": "Haftanın günü", "ay": "Ay",
        "gecikme": "Gecikti mi",
    },
    levers=[
        Lever("gonderim_modu", "Gönderim modu", "categorical",
              options=["Same Day", "First Class", "Second Class", "Standard Class"],
              action_text="Gönderim modunu '{value}' olarak değiştirin"),
        Lever("miktar", "Kalem miktarı", "numeric", min=1, max=5, step=1, unit=" adet",
              action_text="Sevkiyatı {value} adetlik parçalara bölün"),
        Lever("siparis_saati", "Siparişin işleme alındığı saat", "numeric", min=0, max=23, step=1,
              unit=":00", action_text="Siparişi saat {value}:00 dalgasında işleme alın"),
    ],
    synonyms={
        "siparis_id": ["order id", "order item id", "siparis no", "sipariş no", "fis no", "belge no"],
        "siparis_tarihi": ["order date", "tarih", "sipariş tarihi", "siparis tarihi", "date"],
        "gonderim_modu": ["shipping mode", "gönderi tipi", "kargo tipi", "sevk tipi", "teslimat tipi"],
        "pazar": ["market", "pazar"],
        "bolge": ["region", "bölge", "order region"],
        "kategori": ["category", "category name", "ürün grubu", "stok grubu"],
        "departman": ["department", "department name"],
        "musteri_segmenti": ["customer segment", "segment", "cari grubu"],
        "odeme_tipi": ["type", "payment type", "ödeme şekli"],
        "miktar": ["quantity", "order item quantity", "adet"],
        "indirim_orani": ["discount rate", "order item discount rate", "iskonto oranı"],
        "urun_fiyati": ["price", "product price", "birim fiyat"],
        "satis_tutari": ["sales", "tutar", "net tutar"],
        "kar_orani": ["profit ratio", "order item profit ratio", "kâr oranı"],
        "gecikme": ["late_delivery_risk", "late", "gecikti", "geç teslim"],
    },
    required=["siparis_id", "siparis_tarihi", "gonderim_modu"],
    prepare_raw=prepare_raw,
    derive=derive,
    playbook={
        "gonderim_modu": "Taahhüt edilen teslim süresi bu gönderim modunun gerçek süresinden kısa. "
                         "Ya modu değiştirin ya da müşteriye verilen teslim sözünü gerçek ortalamaya çekin.",
        "bolge": "Bu bölgede gecikme oranı yüksek: bölgesel taşıyıcı performansını gözden geçirin.",
        "siparis_saati": "Gün sonuna yakın gelen siparişler bir sonraki sevk dalgasına kalıyor; kesim saatini netleştirin.",
        "miktar": "Çok kalemli/büyük siparişler hazırlıkta bekliyor; kısmi sevkiyat değerlendirin.",
        "kategori": "Bu kategoride stok/hazırlık süresi uzun; depoda öne alın.",
    },
    value_col="satis_tutari",
)
