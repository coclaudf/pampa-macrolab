"""App Streamlit local — Crédito Privado (ARS/USD) y Depósitos USD (BCRA API v4.0)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import plotly.express as px
import streamlit as st

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.bcra_credito_depositos.build_credito import (  # noqa: E402
    fetch_monthly_series,
    load_existing,
    merge_with_existing,
    save_outputs,
)
from data_scripts.bcra_credito_depositos.config import CREDITO_VARIABLES, DEFAULT_CSV_PATH  # noqa: E402

st.set_page_config(page_title="BCRA Crédito y Depósitos USD — M6", page_icon="🏦", layout="wide")
st.title("🏦 Crédito Privado (ARS/USD) y Depósitos en USD — BCRA API v4.0")
st.caption("Series bancarias mensuales (promedio del stock diario) para el modelo `M6` (`TANK_BM_LAB`).")

tab_view, tab_inc, tab_full = st.tabs(["📊 Serie histórica", "➕ Actualización incremental", "🔄 Reconstruir desde 2004"])

df_hist = load_existing()

with tab_view:
    if df_hist.empty:
        st.info("Todavía no hay archivo local. Usá **Reconstruir desde 2004** para descargarlo.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Meses", len(df_hist))
        c2.metric("Desde", str(df_hist["fecha_ym"].iloc[0]))
        c3.metric("Hasta", str(df_hist["fecha_ym"].iloc[-1]))
        col_sel = st.selectbox("Serie a graficar", [s["col"] for s in CREDITO_VARIABLES])
        fig = px.line(df_hist, x="fecha_ym", y=col_sel, title=col_sel)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df_hist.tail(24).iloc[::-1], hide_index=True, use_container_width=True)

with tab_inc:
    cur_ym = datetime.today().strftime("%Y-%m")
    c1, c2 = st.columns(2)
    desde = c1.text_input("Desde (YYYY-MM)", value="2026-08")
    hasta = c2.text_input("Hasta (YYYY-MM)", value=cur_ym)
    force = st.checkbox("Forzar re-descarga (ignorar caché)", value=False)
    if st.button("Actualizar rango y fusionar", type="primary"):
        with st.spinner("Consultando API BCRA v4.0..."):
            new_df, notes = fetch_monthly_series(desde_ym=desde, hasta_ym=hasta, force_refresh=force)
            for n in notes:
                st.warning(n)
            if not new_df.empty:
                merged = merge_with_existing(df_hist, new_df)
                save_outputs(merged)
                st.success(f"Guardado `{DEFAULT_CSV_PATH.name}` ({len(merged)} meses).")
                st.dataframe(new_df.tail(12).iloc[::-1], hide_index=True, use_container_width=True)

with tab_full:
    desde_full = st.text_input("Desde (YYYY-MM)", value="2004-01", key="full_desde")
    if st.button("Descargar historia completa"):
        with st.spinner("Descargando serie histórica desde BCRA v4.0..."):
            full_df, notes = fetch_monthly_series(desde_ym=desde_full, force_refresh=True)
            for n in notes:
                st.warning(n)
            if not full_df.empty:
                save_outputs(full_df)
                st.success(f"Reconstruido `{DEFAULT_CSV_PATH.name}` ({len(full_df)} meses).")
