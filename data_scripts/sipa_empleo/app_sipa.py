"""App Streamlit local — Empleo Asalariado Privado y Monotributo puro (SIPA desestacionalizado)."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.sipa_empleo.build_sipa import build_sipa_series, load_existing, save_outputs  # noqa: E402
from data_scripts.sipa_empleo.config import DEFAULT_CSV_PATH  # noqa: E402

st.set_page_config(page_title="SIPA Empleo y Monotributo — M6", page_icon="👷", layout="wide")
st.title("👷 Empleo Asalariado Privado y Monotributo Puro — SIPA")
st.caption("Series **desestacionalizadas** en miles de personas (hoja `T.2.2` de `trabajoregistrado_YYMM_estadisticas.xlsx` + backfill 2009–2011).")

tab_view, tab_upd = st.tabs(["📊 Serie histórica", "🔄 Actualizar desde SIPA"])

df_hist = load_existing()

with tab_view:
    if df_hist.empty:
        st.info("Todavía no hay archivo local. Usá **Actualizar desde SIPA** para descargarlo.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Meses", len(df_hist))
        c2.metric("Desde", str(df_hist["fecha_ym"].iloc[0]))
        c3.metric("Hasta", str(df_hist["fecha_ym"].iloc[-1]))
        col_sel = st.selectbox("Serie a graficar", ["empleo_asalariado_privado", "empleo_monotributo"])
        st.plotly_chart(px.line(df_hist, x="fecha_ym", y=col_sel, title=col_sel), use_container_width=True)
        st.dataframe(df_hist.tail(24).iloc[::-1], hide_index=True, use_container_width=True)

with tab_upd:
    force = st.checkbox("Forzar re-descarga del Excel oficial (ignorar caché)", value=False)
    if st.button("Descargar y actualizar SIPA", type="primary"):
        with st.spinner("Descargando planilla oficial SIPA (~30 MB)..."):
            df_new, notes = build_sipa_series(force_refresh=force)
            for n in notes:
                st.info(n)
            if not df_new.empty:
                save_outputs(df_new)
                st.success(f"Guardado `{DEFAULT_CSV_PATH.name}` ({len(df_new)} meses).")
                st.dataframe(df_new.tail(12).iloc[::-1], hide_index=True, use_container_width=True)
