"""App Streamlit local para ITCRM (`tcr`) y REM (`rem_ipc_exp` mensual) del BCRA.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/bcra_itcrm_rem/app_itcrm_rem.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.bcra_itcrm_rem.build_itcrm_rem import (  # noqa: E402
    build_itcrm,
    build_rem_latest_table,
    save_itcrm,
    save_rem,
)
from data_scripts.bcra_itcrm_rem.config import (  # noqa: E402
    DEFAULT_ITCRM_CSV,
    DEFAULT_REM_CSV,
    DEFAULT_TCR_REBASE_FACTOR,
)

st.set_page_config(page_title="ITCRM & REM — PAMPA MacroLab", page_icon="🌐", layout="wide")


def _load_csv(p: Path) -> pd.DataFrame:
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def _to_excel_bytes(df: pd.DataFrame, sheet: str) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet)
    return buf.getvalue()


if "itcrm_df" not in st.session_state:
    st.session_state["itcrm_df"] = _load_csv(DEFAULT_ITCRM_CSV)
if "rem_df" not in st.session_state:
    st.session_state["rem_df"] = _load_csv(DEFAULT_REM_CSV)

with st.sidebar:
    st.title("🌐 ITCRM & REM")
    st.caption("`data_scripts/bcra_itcrm_rem`")
    rebase = st.number_input(
        "Factor rebase TCR (Base_de_datos)",
        value=float(DEFAULT_TCR_REBASE_FACTOR),
        format="%.7f",
        help="Relación constante verificada entre `tcr` en Base_de_datos.csv e ITCRM base 17-12-15=100.",
    )
    force_dl = st.checkbox("Forzar re-descarga BCRA", value=False)

st.title("ITCRM (`tcr`) y Expectativas de Inflación REM (`rem_ipc_exp`)")
tab_tcr, tab_rem = st.tabs(["📊 ITCRM (Tipo de Cambio Real)", "🔮 REM IPC Mensual"])

with tab_tcr:
    if st.button("🔄 Actualizar ITCRM desde BCRA", type="primary"):
        with st.status("Actualizando ITCRMSerie.xlsx...", expanded=True) as status:
            df_i = build_itcrm(force_download=force_dl, rebase_factor=rebase, progress_cb=lambda m: status.write(m))
            save_itcrm(df_i)
            st.session_state["itcrm_df"] = df_i
            status.update(label=f"ITCRM listo ({len(df_i)} meses).", state="complete")

    dfi = st.session_state["itcrm_df"]
    if dfi.empty:
        st.info("Sin datos cargados.")
    else:
        st.caption(f"Rango: **{dfi['fecha_ym'].iloc[0]}** → **{dfi['fecha_ym'].iloc[-1]}** ({len(dfi)} meses)")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=dfi["fecha_ym"], y=dfi["itcrm_base_2015"], name="ITCRM base 17-12-15=100"))
        fig.add_trace(go.Scatter(x=dfi["fecha_ym"], y=dfi["tcr_base_datos"], name="tcr re-expresado (Base_de_datos)", line=dict(dash="dot")))
        fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20), hovermode="x unified")
        st.plotly_chart(fig, width="stretch")
        st.dataframe(dfi.tail(24).iloc[::-1], hide_index=True, width="stretch")
        st.download_button(
            "📥 Descargar ITCRM (.xlsx)",
            data=_to_excel_bytes(dfi, "ITCRM_Mensual"),
            file_name="itcrm_mensual.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

with tab_rem:
    if st.button("🔄 Actualizar último informe REM (BCRA)", type="primary"):
        with st.status("Descargando último Excel de tablas REM...", expanded=True) as status:
            df_r, url = build_rem_latest_table(force_download=force_dl, progress_cb=lambda m: status.write(m))
            save_rem(df_r)
            st.session_state["rem_df"] = df_r
            status.update(label=f"REM listo ({len(df_r)} horizontes).", state="complete")

    dfr = st.session_state["rem_df"]
    if dfr.empty:
        st.info("Sin datos REM cargados.")
    else:
        st.dataframe(dfr, hide_index=True, width="stretch")
        fig_r = go.Figure()
        fig_r.add_trace(go.Bar(x=dfr["fecha_ym"], y=dfr["rem_ipc_mediana_m"], name="Mediana % mensual"))
        fig_r.add_trace(go.Scatter(x=dfr["fecha_ym"], y=dfr["rem_ipc_promedio_m"], name="Promedio % mensual", mode="lines+markers"))
        fig_r.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_r, width="stretch")
        st.download_button(
            "📥 Descargar REM IPC (.xlsx)",
            data=_to_excel_bytes(dfr, "REM_IPC_Mensual"),
            file_name="rem_ipc_mensual.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
