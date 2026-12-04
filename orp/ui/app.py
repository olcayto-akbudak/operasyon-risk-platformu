"""Web arayüzü (Streamlit). Çalıştırma: streamlit run orp/ui/app.py"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # `streamlit run` proje kökünü görsün

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from orp import config, service
from orp.api import db
from orp.data.mapping import canonical_columns, suggest_mapping
from orp.domains import DOMAINS, get_domain

st.set_page_config(page_title="Operasyonel Risk Platformu", page_icon="📡", layout="wide")


@st.cache_resource(show_spinner="Genel modeller hazırlanıyor (ilk açılışta ~10 sn)…")
def _boot():
    return service.bootstrap()


_boot()

# --- Kimlik -----------------------------------------------------------------------------------
with st.sidebar:
    st.title("📡 Operasyonel Risk")
    key = st.text_input("API anahtarı", value=service.DEMO_KEY, type="password",
                        help="Demo için hazır anahtar dolu gelir.")
    tenant = db.tenant_by_key(key) if key else None
    if not tenant:
        st.error("Geçersiz anahtar")
        st.stop()
    st.caption(f"Firma: **{tenant['name']}** · plan: {tenant['plan']}")
    domain = st.selectbox("Alan", list(DOMAINS), format_func=lambda k: DOMAINS[k].title)
    page = st.radio("Sayfa", ["Risk panosu", "Ya şöyle olursa?", "Öneriler", "Veri yükle ve eğit", "Model"])
    use_llm = st.toggle("Dil modeliyle anlatım", value=False,
                        help=f"Sağlayıcı: {config.LLM_PROVIDER}. Kapalıyken kural tabanlı metin.")

spec = get_domain(domain)
tid = tenant["id"]
pct = lambda x: f"%{x * 100:.0f}"  # noqa: E731
tl = lambda x: f"{x:,.0f} TL".replace(",", ".")  # noqa: E731


def _kpis(summary: dict, ref: dict | None = None):
    c = st.columns(4)
    d = (lambda k, f: f(summary[k] - ref[k]) if ref else None)
    c[0].metric("Kayıt", summary["kayit"])
    c[1].metric(f"Ortalama {spec.target_label.lower()}", pct(summary["ortalama_risk"]),
                d("ortalama_risk", lambda v: f"{v * 100:+.1f} puan"), delta_color="inverse")
    c[2].metric("Yüksek riskli", summary["yuksek_riskli"], d("yuksek_riskli", lambda v: f"{v:+d}"),
                delta_color="inverse")
    c[3].metric("Beklenen kayıp", tl(summary["beklenen_kayip_tl"]),
                d("beklenen_kayip_tl", lambda v: f"{v:+,.0f} TL"), delta_color="inverse")


def _no_data():
    st.info("Bu alan için veri yok. **Veri yükle ve eğit** sayfasından CSV/Excel yükleyin.")
    st.stop()


# --- Sayfalar ---------------------------------------------------------------------------------
st.header(spec.title)
st.caption(spec.description)

if page == "Risk panosu":
    try:
        res = service.scores(tid, domain, limit=200)
    except LookupError:
        _no_data()
    _kpis(res["ozet"])
    left, right = st.columns([3, 2])
    with left:
        fig = px.histogram(res["tum_skorlar"], x="risk", nbins=30, color="risk_bandi",
                           color_discrete_map={"düşük": "#2e7d32", "orta": "#f9a825", "yüksek": "#c62828"},
                           labels={"risk": spec.target_label, "risk_bandi": "Bant"})
        fig.update_layout(height=320, margin=dict(t=10, b=10), bargap=0.05)
        st.plotly_chart(fig, width="stretch")
    with right:
        imp = service.importance(tid, domain)
        if imp is not None:
            top = imp.head(8)[::-1]
            fig = go.Figure(go.Bar(x=top.values, y=[spec.label(i) for i in top.index], orientation="h",
                                   marker_color="#455a64"))
            fig.update_layout(height=320, margin=dict(t=30, b=10), title="Riski en çok belirleyen faktörler")
            st.plotly_chart(fig, width="stretch")
        else:
            st.markdown("**Simülasyon modu**: risk, talep ve tedarik süresi belirsizliği Monte Carlo ile "
                        "simüle edilerek hesaplanır (geçmiş etiket gerekmez).")
    st.subheader("En riskli kayıtlar")
    show = res["en_riskliler"].copy()
    show["risk"] = (show["risk"] * 100).round(1)
    show = show.rename(columns={c: spec.label(c) for c in show.columns} | {"risk": "Risk (%)",
                                "beklenen_kayip_tl": "Beklenen kayıp (TL)", "risk_bandi": "Bant"})
    st.dataframe(show, width="stretch", hide_index=True, height=420)

elif page == "Ya şöyle olursa?":
    st.write("Kolları değiştirin; dijital ikiz tüm kayıtları yeniden hesaplar.")
    changes: dict = {}
    cols = st.columns(min(3, len(spec.levers)))
    for i, lv in enumerate(spec.levers):
        with cols[i % len(cols)]:
            if lv.kind == "categorical":
                v = st.selectbox(lv.label, ["(değiştirme)"] + (lv.options or []))
                if v != "(değiştirme)":
                    changes[lv.feature] = v
            elif lv.kind == "relative":
                v = st.slider(f"{lv.label} değişimi (%)", int(lv.min), int(lv.max), 0, int(lv.step))
                if v:
                    changes[lv.feature] = v
            else:
                on = st.checkbox(f"{lv.label} ayarla", key=f"cb_{lv.feature}")
                v = st.slider(f"{lv.label}{lv.unit}", float(lv.min), float(lv.max),
                              float((lv.min + lv.max) / 2), float(lv.step), disabled=not on)
                if on:
                    changes[lv.feature] = v
    if not changes:
        st.info("En az bir kolu değiştirin.")
        st.stop()
    try:
        with st.spinner("Simüle ediliyor…"):
            out = service.simulate(tid, domain, changes)
    except LookupError:
        _no_data()
    _kpis(out["sonra"], out["once"])
    rows = out["satirlar"]
    fig = go.Figure()
    fig.add_histogram(x=rows["risk_once"], name="Önce", opacity=0.6, nbinsx=30)
    fig.add_histogram(x=rows["risk_sonra"], name="Sonra", opacity=0.6, nbinsx=30)
    fig.update_layout(barmode="overlay", height=320, margin=dict(t=10, b=10), xaxis_title=spec.target_label)
    st.plotly_chart(fig, width="stretch")
    st.subheader("En çok etkilenen kayıtlar")
    st.dataframe(rows.sort_values("degisim").head(50), width="stretch", hide_index=True)

elif page == "Öneriler":
    try:
        res = service.scores(tid, domain, limit=100)
    except LookupError:
        _no_data()
    mode = st.radio("Kapsam", ["Tüm yüksek riskli kayıtlar", "Tek kayıt"], horizontal=True)
    ids = None
    if mode == "Tek kayıt":
        options = res["en_riskliler"][spec.entity_col].astype(str).tolist()
        ids = [st.selectbox(f"{spec.label(spec.entity_col)} (en riskliden başlayarak)", options)]
    if st.button("Öneri üret", type="primary"):
        with st.spinner("Dijital ikizde aksiyonlar deneniyor…"):
            rec = service.recommend(tid, domain, ids=ids, use_llm=use_llm)
        _kpis(rec["ozet"])
        st.subheader("Yönetici özeti")
        st.write(rec["anlatim"])
        st.caption(f"Metin kaynağı: {rec['anlatim_kaynagi']} · sayılar model/simülasyondan gelir.")
        if rec["nedenler"]:
            st.subheader("Nedenler")
            for f in rec["nedenler"]:
                st.markdown(f"- **{f['ad']}**" + (f" ({f['deger']})" if f.get("deger") else "") +
                            (f" — {f['aciklama']}" if f.get("aciklama") else ""))
        if rec["aksiyonlar"]:
            st.subheader("Önerilen aksiyonlar")
            st.dataframe(pd.DataFrame([{
                "Aksiyon": a["metin"], "Risk önce": pct(a["risk_once"]), "Risk sonra": pct(a["risk_sonra"]),
                "Kayıp önce": tl(a["kayip_once_tl"]), "Kayıp sonra": tl(a["kayip_sonra_tl"])}
                for a in rec["aksiyonlar"]]), width="stretch", hide_index=True)
        if rec["birlikte"]:
            st.success(f"İlk iki aksiyon birlikte: risk {pct(rec['birlikte']['risk_sonra'])}, "
                       f"beklenen kayıp {tl(rec['birlikte']['kayip_sonra_tl'])}")

elif page == "Veri yükle ve eğit":
    st.write("Kendi Excel/CSV dosyanızı yükleyin. Kolonlar otomatik eşlenir, gerekirse düzeltin.")
    st.caption("Zorunlu kolonlar: " + ", ".join(spec.label(c) for c in spec.required) +
               (f" · Eğitim için hedef kolon: **{spec.label(spec.target)}** (0/1)" if spec.target else ""))
    up = st.file_uploader("Dosya", type=["csv", "xlsx"])
    if up:
        raw = up.getvalue()
        if up.name.lower().endswith("xlsx"):
            df = pd.read_excel(io.BytesIO(raw))
        else:
            text = raw.decode("utf-8-sig", errors="replace")
            df = pd.read_csv(io.StringIO(text), sep=";" if text[:2000].count(";") > text[:2000].count(",") else ",")
        st.dataframe(df.head(), width="stretch")
        auto = suggest_mapping(spec, list(df.columns))
        canon = ["(kullanma)"] + canonical_columns(spec)
        mapping = {}
        st.subheader("Kolon eşleme")
        grid = st.columns(3)
        for i, col in enumerate(df.columns):
            with grid[i % 3]:
                default = auto.get(col, "(kullanma)")
                sel = st.selectbox(str(col), canon, index=canon.index(default),
                                   format_func=lambda c: c if c == "(kullanma)" else f"{spec.label(c)} ({c})",
                                   key=f"map_{col}")
                if sel != "(kullanma)":
                    mapping[col] = sel
        if st.button("Kaydet", type="primary"):
            rep = service.upload(tid, domain, df, mapping)
            if rep["kaydedildi"]:
                st.success(f"{rep['rows']} satır kaydedildi. Etiketli satır: {rep['etiketli_satir']}")
            else:
                st.error("Eksik zorunlu kolon: " + ", ".join(rep["missing_required"]))
            for w in rep["warnings"]:
                st.warning(w)
    if spec.kind == "ml":
        st.divider()
        transfer = st.checkbox("Genel modelden transfer öğrenme kullan (az veride önerilir)", value=True)
        if st.button("Modeli eğit"):
            try:
                with st.spinner("Eğitiliyor…"):
                    info = service.train_tenant(tid, domain, transfer=transfer)
                st.success("Model eğitildi")
                st.json(info["metrics"])
            except (LookupError, ValueError) as e:
                st.error(str(e))

elif page == "Model":
    info = service.model_info(tid, domain) if spec.kind == "ml" else None
    if info is None:
        st.info("Bu alan simülasyon modunda çalışır; eğitilmiş model yoktur." if spec.kind != "ml"
                else "Model yok.")
    else:
        st.write(f"**Kaynak:** {info['kaynak']} · **Eğitim satırı:** {info['n_rows']} · "
                 f"**Eğitim zamanı:** {info['trained_at']}")
        st.json(info["metrics"])
    st.subheader("Son işlemler (denetim kaydı)")
    st.dataframe(pd.DataFrame(db.recent_audit(tid, 30)), width="stretch", hide_index=True)
