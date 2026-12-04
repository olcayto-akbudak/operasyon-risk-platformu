import numpy as np
import pytest

from orp.advisor.recommend import recommend
from orp.data.prepare import load_processed
from orp.domains import get_domain
from orp.ml.model import contributions, predict_proba, train
from orp.twin.simulator import apply_levers, risk_scores, what_if


@pytest.fixture(scope="module")
def uretim():
    spec = get_domain("uretim")
    df = load_processed("uretim")
    return spec, df, train(spec, df.sample(4000, random_state=0))


def test_model_ayirt_edici(uretim):
    spec, df, b = uretim
    assert b.metrics["test"]["auc"] > 0.85


def test_shap_katkilari_tahmini_aciklar(uretim):
    spec, df, b = uretim
    rows = df.head(20)
    raw = contributions(b, spec, rows).sum(axis=1).to_numpy()
    p = predict_proba(b, spec, rows)
    # katkılar + sabit terim = log-odds; sıralama birebir korunmalı
    assert np.corrcoef(raw, np.log(p / (1 - p)))[0, 1] > 0.999


def test_transfer_ince_ayar(uretim):
    spec, df, b = uretim
    small = df.sample(300, random_state=1)
    t = train(spec, small, init_bundle=b, evaluate_holdout=False)
    assert t.transfer_from == "uretim@genel"
    assert 0 <= predict_proba(t, spec, df.head(5)).min() <= 1


def test_tedarik_ikizi_mantikli():
    spec = get_domain("tedarik")
    df = load_processed("tedarik")
    base = risk_scores(spec, df)["risk"].mean()
    more_stock = risk_scores(spec, apply_levers(spec, df, {"stok": 100}))["risk"].mean()
    delayed = risk_scores(spec, apply_levers(spec, df, {"ek_gecikme_gun": 10}))["risk"].mean()
    assert more_stock < base < delayed


def test_what_if_ozeti():
    spec = get_domain("tedarik")
    out = what_if(spec, load_processed("tedarik"), {"stok": 50})
    assert out["sonra"]["ortalama_risk"] < out["once"]["ortalama_risk"]
    assert len(out["satirlar"]) == 100


def test_gecersiz_kol_hata_verir():
    spec = get_domain("tedarik")
    with pytest.raises(ValueError):
        apply_levers(spec, load_processed("tedarik"), {"olmayan": 1})


def test_oneri_riski_dusurur(uretim):
    spec, df, b = uretim
    sc = risk_scores(spec, df, b)
    row = df.loc[[sc["risk"].idxmax()]]
    rec = recommend(spec, row, b, use_llm=False)
    assert rec["aksiyonlar"], "en az bir aksiyon bulunmalı"
    assert all(a["risk_sonra"] < a["risk_once"] for a in rec["aksiyonlar"])
    assert rec["anlatim_kaynagi"] == "kural"
