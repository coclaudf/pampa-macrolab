"""App Streamlit local para series oficiales de `apis.datos.gob.ar` (RIPTE y M2 privado ref.).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/datos_gob_ar/app_datos_gob.py
"""

from __future__ import annotations

import io
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.datos_gob_ar.build_datos_gob import (  # noqa: E402
    build_datos_gob,
    load_existing,
    merge_monthly,
    run_sanity_checks,
    save_outputs,
)
from data_scripts.datos_gob_ar.config import (  # noqa: E402
    DATOS_GOB_SERIES,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
)

st.set_page_config(page_title="RIPTE / datos.gob.ar — PAMPA MacroLab", page_icon="👷", layout="wide")


def _to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Datos_Gob_Mensual")
    return buf.getvalue()


if "dg_df" not in st.session_state:
    st.session_state["dg_df"] = load_existing(DEFAULT_XLSX_PATH)
if "dg_prev" not in st.session_state:
    st.session_state["dg_prev"] = None

with st.sidebar:
    st.title("👷 RIPTE / datos.gob.ar")
    st.caption("`data_scripts/datos_gob_ar`")
    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["dg_df"] = load_existing(DEFAULT_XLSX_PATH)
        st.session_state["dg_prev"] = None
        st.rerun()
    dfd = st.session_state["dg_df"]
    st.divider()
    if not dfd.empty:
        st.metric("Meses en histórico", len(dfd))
        st.caption(f"Rango: **{dfd['fecha_ym'].iloc[0]}** → **{dfd['fecha_ym'].iloc[-1]}**")

st.title("Series Oficiales `apis.datos.gob.ar` — RIPTE & M2 Privado")
st.markdown(
    "**`salarios_nominal_ripte`** (`158.1_REPTE_0_0_5`) coincide exacto con `salarios_nominal` de `Base_de_datos.csv`. "
    "Incluye alerta automática si el último mes repite un valor previo."
)

tab_h, tab_u, tab_a = st.tabs(["📊 Serie Histórica", "⚡ Actualizar / Reconstruir", "✅ Auditoría"])

with tab_h:
    df = st.session_state["dg_df"]
    if df.empty:
        st.info("Sin datos cargados.")
    else:
        cols = [c for c in df.columns if c != "fecha_ym"]
        sel_c = st.selectbox("Serie", options=cols)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df["fecha_ym"], y=df[sel_c], mode="lines", name=sel_c))
        fig.update_layout(height=380, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(df.iloc[::-1], hide_index=True, width="stretch")
        c1, c2 = st.columns(2)
        c1.download_button(
            "📥 Descargar Excel (.xlsx)",
            data=_to_excel_bytes(df),
            file_name="datos_gob_ar_mensual.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        c2.download_button(
            "📄 Descargar CSV (.csv)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="datos_gob_ar_mensual.csv",
            mime="text/csv",
            width="stretch",
        )

with tab_u:
    c1, c2 = st.columns(2)
    desde = c1.text_input("Desde (YYYY-MM)", value="2026-01")
    hasta = c2.text_input("Hasta (YYYY-MM)", value=datetime.today().strftime("%Y-%m"))
    b1, b2 = st.columns(2)
    if b1.button("🚀 Actualizar rango (incremental)", type="primary", width="stretch"):
        with st.status(f"Consultando datos.gob.ar {desde} → {hasta}...", expanded=True) as status:
            ndf = build_datos_gob(ym_from=desde.strip(), ym_to=hasta.strip(), progress_cb=lambda m: status.write(m))
            status.update(label=f"Finalizado ({len(ndf)} meses).", state="complete" if not ndf.empty else "error")
        st.session_state["dg_prev"] = ("merge", ndf)
    if b2.button("🔄 Reconstruir desde 2004-01", width="stretch"):
        with st.status("Descargando desde 2004-01...", expanded=True) as status:
            ndf = build_datos_gob(ym_from="2004-01", ym_to=hasta.strip(), progress_cb=lambda m: status.write(m))
            status.update(label=f"Finalizado ({len(ndf)} meses).", state="complete" if not ndf.empty else "error")
        st.session_state["dg_prev"] = ("replace", ndf)

    if st.session_state["dg_prev"] is not None:
        mode, pdf = st.session_state["dg_prev"]
        if not pdf.empty:
            st.dataframe(pdf.tail(12).iloc[::-1], hide_index=True, width="stretch")
            if st.button("💾 Guardar en histórico local", type="primary"):
                final = merge_monthly(st.session_state["dg_df"], pdf) if mode == "merge" else pdf
                save_outputs(final, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
                st.session_state["dg_df"] = final
                st.session_state["dg_prev"] = None
                st.success(f"Guardado ({len(final)} meses).")
                st.rerun()

with tab_a:
    df_a = st.session_state["dg_df"]
    for chk in run_sanity_checks(df_a):
        if chk["estado"] == "OK":
            st.success(f"**{chk['check']}** — {chk['detalle']}")
        elif chk["estado"] == "WARN":
            st.warning(f"**{chk['check']}** — {chk['detalle']}")
        else:
            st.error(f"**{chk['check']}** — {chk['detalle']}")
    st.dataframe(pd.DataFrame(DATOS_GOB_SERIES), hide_index=True, width="stretch")
