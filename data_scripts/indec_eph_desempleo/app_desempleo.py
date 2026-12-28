"""App Streamlit local — Tasa de Desocupación Abierta EPH (INDEC, trimestral, escala 0–100)."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.indec_eph_desempleo.build_desempleo import (  # noqa: E402
    build_desempleo,
    load_existing,
    save_outputs,
    upsert_manual_quarter,
)
from data_scripts.indec_eph_desempleo.config import DEFAULT_CSV_PATH  # noqa: E402

st.set_page_config(page_title="EPH Tasa de Desempleo — M6", page_icon="📉", layout="wide")
st.title("📉 Tasa de Desocupación Abierta — EPH (INDEC)")
st.caption(
    "Total 31 aglomerados urbanos · **Trimestral (`03/06/09/12`)** · Escala **`0–100` (`%`)** · "
    "Respeta `NaN` explícitos durante la emergencia estadística EPH."
)

tab_view, tab_upd = st.tabs(["📊 Serie histórica", "🔄 Actualizar / Carga manual"])

df_hist = load_existing()

with tab_view:
    if df_hist.empty:
        st.info("Todavía no hay archivo local. Usá **Actualizar / Carga manual** para descargarlo.")
    else:
        valid = df_hist.dropna(subset=["tasa_desempleo"])
        c1, c2, c3 = st.columns(3)
        c1.metric("Trimestres válidos", len(valid))
        c2.metric("Desde", str(valid["fecha_ym"].iloc[0]) if not valid.empty else "—")
        c3.metric("Hasta", str(valid["fecha_ym"].iloc[-1]) if not valid.empty else "—")
        st.plotly_chart(px.line(valid, x="fecha_ym", y="tasa_desempleo", markers=True, title="tasa_desempleo (%)"), use_container_width=True)
        st.dataframe(df_hist.tail(20).iloc[::-1], hide_index=True, use_container_width=True)

with tab_upd:
    force = st.checkbox("Forzar re-descarga desde datos.gob.ar", value=False)
    if st.button("Descargar serie oficial (`45.2_ECTDT_0_T_33`)", type="primary"):
        with st.spinner("Consultando datos.gob.ar..."):
            df_new = build_desempleo(force_refresh=force)
            save_outputs(df_new)
            st.success(f"Guardado `{DEFAULT_CSV_PATH.name}` ({int(df_new['tasa_desempleo'].notna().sum())} trimestres válidos).")
            st.dataframe(df_new.tail(8).iloc[::-1], hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Cargar último trimestre publicado por INDEC (si aún no espejó datos.gob.ar)")
    mc1, mc2 = st.columns(2)
    q_ym = mc1.text_input("Cierre de trimestre (YYYY-03/06/09/12)", value="2026-09")
    q_val = mc2.number_input("Tasa de desocupación (%)", min_value=0.0, max_value=100.0, value=7.0, step=0.1)
    if st.button("Agregar / actualizar trimestre"):
        try:
            updated = upsert_manual_quarter(df_hist, q_ym, q_val)
            save_outputs(updated)
            st.success(f"Actualizado `{q_ym}` = `{q_val:.2f}%`.")
        except ValueError as exc:
            st.error(str(exc))
