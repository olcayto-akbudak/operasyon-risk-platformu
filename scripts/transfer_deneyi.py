"""Ar-Ge deneyi: az veriye sahip yeni bir firma için transfer öğrenme işe yarıyor mu?

Senaryo: Her 'firma' (lojistikte pazar, üretimde kalite tipi) sırayla yeni müşteri kabul edilir.
  - genel model   : diğer firmaların verisiyle eğitilir, yeni firmaya hiç veri görmeden uygulanır
  - yerel model   : sadece yeni firmanın n satırlık verisiyle sıfırdan eğitilir
  - transfer      : genel modelin üzerine yeni firmanın n satırıyla ince ayar yapılır
Test: yeni firmanın ilerideki (görülmemiş) verisi. Ölçüt: ROC-AUC (yüksek = daha iyi ayırt eder).

Çalıştırma: python scripts/transfer_deneyi.py  → docs/DENEY_SONUCLARI.md
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from orp.config import ROOT  # noqa: E402
from orp.data.prepare import load_processed  # noqa: E402
from orp.domains import get_domain  # noqa: E402
from orp.ml.model import evaluate, predict_proba, train  # noqa: E402

SEEDS = [0, 1, 2]
PLAN = {
    "lojistik": {"group": "pazar", "sizes": [100, 300, 1000, 3000]},
    "uretim": {"group": "kalite_tipi", "sizes": [300, 1000, 2000]},
}


def _auc(spec, bundle, test):
    return evaluate(test[spec.target].to_numpy(), predict_proba(bundle, spec, test)).get("auc", np.nan)


def run_domain(key: str) -> pd.DataFrame:
    spec, cfg = get_domain(key), PLAN[key]
    df = load_processed(key)
    rows = []
    for g in sorted(df[cfg["group"]].unique()):
        other, mine = df[df[cfg["group"]] != g], df[df[cfg["group"]] == g]
        if spec.time_col:
            mine = mine.sort_values(spec.time_col)
            cut = int(len(mine) * 0.7)
            pool, test = mine.iloc[:cut], mine.iloc[cut:]
        else:
            test = mine.sample(frac=0.3, random_state=99)
            pool = mine.drop(index=test.index)
        glob = train(spec, other, evaluate_holdout=False)
        g_auc = _auc(spec, glob, test)
        for n in cfg["sizes"]:
            if n > len(pool):
                continue
            for seed in SEEDS:
                # Zaman bilgisi varsa: yeni firmanın en yakın tarihli n kaydı (kısa geçmiş)
                sample = pool.tail(n) if spec.time_col and seed == 0 else pool.sample(n, random_state=seed)
                rec = {"alan": key, "firma": g, "n": n, "seed": seed, "genel": g_auc}
                try:
                    rec["yerel"] = _auc(spec, train(spec, sample, evaluate_holdout=False, num_boost_round=200), test)
                except ValueError:  # n satırda hiç olumlu örnek yoksa yerel model kurulamaz
                    rec["yerel"] = np.nan
                try:
                    rec["transfer"] = _auc(spec, train(spec, sample, init_bundle=glob, evaluate_holdout=False), test)
                except ValueError:
                    rec["transfer"] = g_auc  # ince ayar yapılamazsa genel model kullanılır
                rows.append(rec)
                print(rec, flush=True)
    return pd.DataFrame(rows)


def main() -> None:
    res = pd.concat([run_domain(k) for k in PLAN], ignore_index=True)
    out_csv = ROOT / "docs" / "deney_sonuclari.csv"
    res.to_csv(out_csv, index=False)
    table = (res.groupby(["alan", "n"])[["yerel", "genel", "transfer"]]
             .agg(lambda s: s.mean(skipna=True)).round(3).reset_index())
    fail = res.groupby(["alan", "n"])["yerel"].apply(lambda s: int(s.isna().sum())).reset_index(name="yerel_kurulamadi")
    table = table.merge(fail, on=["alan", "n"])
    table["transfer_vs_yerel"] = (table["transfer"] - table["yerel"]).round(3)

    md = [f"# Transfer öğrenme deneyi sonuçları\n",
          f"Tarih: {date.today().isoformat()} · Betik: `scripts/transfer_deneyi.py` · Ham sonuç: `docs/deney_sonuclari.csv`\n",
          "Ölçüt: yeni firmanın görülmemiş test verisinde ROC-AUC (ortalama; firmalar × 3 tekrar).\n",
          "| Alan | Yeni firmanın veri sayısı (n) | Yerel model | Genel model (sıfır veri) | Transfer (genel + ince ayar) | Transfer − yerel | Yerel kurulamayan deneme |",
          "|---|---|---|---|---|---|---|"]
    for r in table.itertuples():
        md.append(f"| {r.alan} | {r.n} | {r.yerel} | {r.genel} | {r.transfer} | {r.transfer_vs_yerel:+} | {r.yerel_kurulamadi} |")
    md += ["",
           "## Yorum",
           "- **Yerel kurulamayan deneme**: n satırda hiç arıza/olay örneği olmadığı için firmanın kendi verisiyle model "
           "kurulamayan durumlar. Transfer yaklaşımında bu firmalar yine de genel modelle risk skoru alır.",
           "- Kaggle veri setleri sentetik/yarı-sentetiktir ve 'firmalar' aynı üreteçten geldiği için firmalar arası fark "
           "gerçek hayattakinden küçüktür. Asıl doğrulama, pilot firmaların gerçek verisiyle bu betiğin aynen "
           "tekrar çalıştırılmasıdır.",
           "- İnce ayarın genel modeli geçemediği durumlar için platform, eğitimde firmanın test verisinde iki modeli "
           "karşılaştırır ve daha iyi olanı seçer (`service.train_tenant`).",
           ]
    (ROOT / "docs" / "DENEY_SONUCLARI.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
