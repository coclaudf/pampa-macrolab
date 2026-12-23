"""App Streamlit local para EMAE e IPI Manufacturero (INDEC FTP, sin clave API).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/indec_emae_ipi/app_emae_ipi.py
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

from data_scripts.indec_emae_ipi.build_emae_ipi import (  # noqa: E402
    DEFAULT_CSV_PATH,
    build_emae_ipi,
    save_outputs,
)

st.set_page_config(page_title="EMAE & IPI — PAMPA MacroLab", page_icon="📊", layout="wide")


def _to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="EMAE_IPI_Mensual")
    return buf.getvalue()


if "ei_df" not in st.session_state:
    st.session_state["ei_df"] = pd.read_csv(DEFAULT_CSV_PATH) if DEFAULT_CSV_PATH.exists() else pd.DataFrame()

with st.sidebar:
    st.title("📊 EMAE & IPI")
    st.caption("INDEC FTP sin clave · `data_scripts/indec_emae_ipi`")
    force_dl = st.checkbox("Forzar re-descarga INDEC", value=False)
    if st.button("🔄 Actualizar desde INDEC FTP", type="primary", width="stretch"):
        with st.status("Descargando EMAE e IPI Manufacturero...", expanded=True) as status:
            df_new = build_emae_ipi(force_download=force_dl, progress_cb=lambda m: status.write(m))
            save_outputs(df_new)
            st.session_state["ei_df"] = df_new
            status.update(label=f"Listo ({len(df_new)} meses).", state="complete")

st.title("EMAE e IPI Manufacturero (Desestacionalizados — INDEC FTP)")
st.markdown(
    "Descarga directa sin clave API de **`sh_emae_mensual_base2004.xls`** (`emae_desestac`) "
    "y **`sh_ipi_manufacturero_YYYY.xls`** (`ipi_manufacturero`)."
)

df = st.session_state["ei_df"]
if df.empty:
    st.info("Tocá **Actualizar desde INDEC FTP** en la barra lateral.")
else:
    le = df.dropna(subset=["emae_desestac"]).iloc[-1]
    li = df.dropna(subset=["ipi_manufacturero"]).iloc[-1]
    k1, k2 = st.columns(2)
    k1.metric(f"Último EMAE desest. ({le['fecha_ym']})", f"{le['emae_desestac']:,.2f}")
    k2.metric(f"Último IPI Manuf. desest. ({li['fecha_ym']})", f"{li['ipi_manufacturero']:,.2f}")

    sel_c = st.selectbox("Serie a graficar", options=["emae_desestac", "ipi_manufacturero", "emae_original", "ipi_original"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["fecha_ym"], y=df[sel_c], mode="lines", name=sel_c))
    fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig, width="stretch")

    st.dataframe(df.tail(24).iloc[::-1], hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.download_button(
        "📥 Descargar Excel (.xlsx)",
        data=_to_excel_bytes(df),
        file_name="indec_emae_ipi_mensual.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )
    c2.download_button(
        "📄 Descargar CSV (.csv)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="indec_emae_ipi_mensual.csv",
        mime="text/csv",
        width="stretch",
    )
