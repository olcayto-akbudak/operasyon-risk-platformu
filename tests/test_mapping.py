import pandas as pd

from orp.data.mapping import apply_mapping, suggest_mapping
from orp.domains import get_domain


def test_turkce_basliklar_eslenir():
    spec = get_domain("tedarik")
    m = suggest_mapping(spec, ["Stok Kodu", "Tedarikçi", "Eldeki Stok", "Satış Adedi", "Temin Süresi", "Alakasız"])
    assert m == {"Stok Kodu": "sku", "Tedarikçi": "tedarikci", "Eldeki Stok": "stok",
                 "Satış Adedi": "donem_satis", "Temin Süresi": "tedarik_suresi_gun"}


def test_virgullu_sayi_ve_eksik_kolon():
    spec = get_domain("tedarik")
    df = pd.DataFrame({"Stok Kodu": ["A"], "Eldeki Stok": ["12,5"]})
    out, rep = apply_mapping(spec, df)
    assert out["stok"].iloc[0] == 12.5
    assert set(rep["missing_required"]) == {"donem_satis", "tedarik_suresi_gun"}


def test_hedef_evet_hayir_cevrilir():
    spec = get_domain("uretim")
    df = pd.DataFrame({"UDI": [1, 2], "Arıza": ["Evet", "Hayır"]})
    out, _ = apply_mapping(spec, df, {"UDI": "kayit_id", "Arıza": "ariza"})
    assert out["ariza"].tolist() == [1, 0]
