"""Yapay zekâ destekli çözüm önerisi.

1. Nedenler: risk modelinin satır bazlı SHAP katkıları (ML) ya da ikizin göstergeleri (simülasyon).
2. Aksiyonlar: her kontrol edilebilir senaryo kolu için olası değerler dijital ikizde denenir
   (karşı-olgusal arama); riski en çok düşüren **en küçük** değişiklik seçilir.
3. Anlatım: sayılar dil modeline verilir, dil modeli sadece yönetici özetini yazar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from orp.advisor.llm import narrate
from orp.domains.base import DomainSpec
from orp.ml.model import ModelBundle, contributions
from orp.twin.simulator import apply_levers, lever_grid, risk_scores, summarize
from orp.twin.supply import supplier_cv


def _fmt(v) -> str:
    if isinstance(v, (int, float, np.floating)):
        v = float(v)
        return str(int(v)) if v.is_integer() else f"{v:.1f}"
    return str(v)


def factors(spec: DomainSpec, df: pd.DataFrame, bundle: ModelBundle | None, top: int = 4) -> list[dict]:
    if spec.kind == "ml" and bundle is not None:
        contrib = contributions(bundle, spec, df).mean()
        d = spec.apply_derive(df)
        out = []
        for feat, val in contrib.sort_values(ascending=False).items():
            if val <= 0 or len(out) >= top:
                break
            sample = d[feat].iloc[0] if len(d) == 1 and feat in d else None
            out.append({"ozellik": feat, "ad": spec.label(feat), "deger": _fmt(sample) if sample is not None else None,
                        "katki": float(val), "aciklama": spec.playbook.get(feat)})
        return out
    # Simülasyon alanı: ikizin göstergelerinden neden çıkarımı
    d = spec.apply_derive(df)
    out = []
    cover, lead = d["stok_kapsama_gun"].mean(), d["toplam_temin_gun"].mean()
    if cover < lead + 7:
        out.append({"ozellik": "stok_kapsama_gun", "ad": spec.label("stok_kapsama_gun"),
                    "deger": f"{cover:.1f} gün (temin {lead:.1f} gün)", "katki": float(lead - cover),
                    "aciklama": spec.playbook["stok_kapsama_gun"]})
    if lead > 20:
        out.append({"ozellik": "toplam_temin_gun", "ad": spec.label("toplam_temin_gun"),
                    "deger": f"{lead:.1f} gün", "katki": float(lead / 10),
                    "aciklama": spec.playbook["toplam_temin_gun"]})
    cv = supplier_cv(d).mean()
    if cv >= 0.3:
        out.append({"ozellik": "tedarikci", "ad": "Tedarikçi teslim değişkenliği", "deger": f"CV≈{cv:.2f}",
                    "katki": float(cv), "aciklama": spec.playbook["tedarikci"]})
    if "hata_orani" in d and d["hata_orani"].mean() > 2:
        out.append({"ozellik": "hata_orani", "ad": spec.label("hata_orani"),
                    "deger": f"%{d['hata_orani'].mean():.1f}", "katki": float(d["hata_orani"].mean() / 5),
                    "aciklama": spec.playbook["hata_orani"]})
    return sorted(out, key=lambda x: -x["katki"])[:top]


def _action_text(spec: DomainSpec, feat: str, value) -> str:
    lv = spec.lever(feat)
    shown = abs(value) if lv.kind == "relative" else value
    tmpl = lv.action_text or f"{lv.label} değerini {{value}}{lv.unit} yapın"
    return tmpl.format(value=_fmt(shown))


def best_actions(spec: DomainSpec, df: pd.DataFrame, bundle: ModelBundle | None,
                 max_actions: int = 3, tolerance: float = 0.9, n_sims: int = 1500) -> list[dict]:
    kw = {"n_sims": n_sims} if spec.kind == "simulation" else {}
    base = risk_scores(spec, df, bundle, **kw)
    base_risk, base_loss = float(base["risk"].mean()), float(base["beklenen_kayip_tl"].sum())
    d = spec.apply_derive(df)  # kollar türetilmiş kolonlar da olabilir (ör. sipariş saati)
    actions = []
    for lv in spec.levers:
        if not lv.actionable:
            continue
        current = d[lv.feature].iloc[0] if (len(d) == 1 and lv.feature in d) else None
        trials = []
        for v in lever_grid(spec, lv.feature, current):
            if lv.kind == "relative" and lv.feature in ("tedarik_suresi_gun", "hata_orani") and v > 0:
                continue  # süreyi/hatayı artırmak bir aksiyon değildir
            if lv.kind == "relative" and lv.feature == "stok" and v < 0:
                continue
            sc = risk_scores(spec, apply_levers(spec, df, {lv.feature: v}), bundle, **kw)
            trials.append((v, float(sc["risk"].mean()), float(sc["beklenen_kayip_tl"].sum())))
        if not trials:
            continue
        best = min(t[1] for t in trials)
        gain = base_risk - best
        if gain <= 0.005:
            continue
        # Kazancın %90'ını sağlayan en küçük değişiklik (gereksiz büyük müdahaleyi önler)
        ok = [t for t in trials if base_risk - t[1] >= tolerance * gain]

        def size(t):
            if lv.kind == "categorical":
                return 0
            ref = 0 if lv.kind == "relative" else (float(current) if current is not None
                                                   else float(pd.to_numeric(d[lv.feature]).mean()))
            return abs(float(t[0]) - ref)
        v, r, loss = min(ok, key=size)
        actions.append({"kol": lv.feature, "ad": lv.label, "deger": v, "metin": _action_text(spec, lv.feature, v),
                        "risk_once": base_risk, "risk_sonra": r, "kayip_once_tl": base_loss,
                        "kayip_sonra_tl": loss})
    actions.sort(key=lambda a: a["risk_sonra"])
    return actions[:max_actions]


def recommend(spec: DomainSpec, df: pd.DataFrame, bundle: ModelBundle | None = None,
              use_llm: bool = True, max_actions: int = 3) -> dict:
    scores = risk_scores(spec, df, bundle)
    summary = summarize(scores)
    facts = factors(spec, df, bundle)
    acts = best_actions(spec, df, bundle, max_actions=max_actions)
    combo = None
    if len(acts) >= 2:
        changes = {a["kol"]: a["deger"] for a in acts[:2]}
        sc = risk_scores(spec, apply_levers(spec, df, changes), bundle)
        combo = {"degisiklik": changes, "risk_sonra": float(sc["risk"].mean()),
                 "kayip_sonra_tl": float(sc["beklenen_kayip_tl"].sum())}

    text = _template(spec, summary, facts, acts, combo)
    source = "kural"
    if use_llm:
        llm_text, src = narrate(_prompt(spec, summary, facts, acts, combo))
        if llm_text:
            text, source = llm_text, src
    return {"ozet": summary, "nedenler": facts, "aksiyonlar": acts, "birlikte": combo,
            "anlatim": text, "anlatim_kaynagi": source}


def _template(spec, summary, facts, acts, combo) -> str:
    lines = [f"{spec.target_label}: ortalama %{summary['ortalama_risk'] * 100:.0f} "
             f"({summary['kayit']} kayıt, {summary['yuksek_riskli']} yüksek riskli). "
             f"Beklenen kayıp ≈ {summary['beklenen_kayip_tl']:,.0f} TL."]
    if facts:
        lines.append("Başlıca nedenler: " + "; ".join(
            f"{f['ad']}" + (f" ({f['deger']})" if f.get("deger") else "") for f in facts[:3]) + ".")
    for a in acts:
        lines.append(f"• {a['metin']} → risk %{a['risk_once'] * 100:.0f} → %{a['risk_sonra'] * 100:.0f}.")
    if combo:
        lines.append(f"İlk iki aksiyon birlikte uygulanırsa risk %{combo['risk_sonra'] * 100:.0f}, "
                     f"beklenen kayıp ≈ {combo['kayip_sonra_tl']:,.0f} TL olur.")
    if not acts:
        lines.append("Kontrol edilebilir kollarla anlamlı bir iyileşme bulunamadı; süreç incelemesi önerilir.")
    return "\n".join(lines)


def _prompt(spec, summary, facts, acts, combo) -> str:
    return (f"Alan: {spec.title}\n"
            f"Özet (sayılar kesin, değiştirme):\n{_template(spec, summary, facts, acts, combo)}\n\n"
            "Nedenlere ilişkin uzman notları:\n" +
            "\n".join(f"- {f['ad']}: {f['aciklama']}" for f in facts if f.get("aciklama")) +
            "\n\nBunu bir operasyon müdürüne hitaben kısa bir yönetici özetine çevir.")
