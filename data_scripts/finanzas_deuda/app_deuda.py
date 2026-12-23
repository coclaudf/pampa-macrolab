"""App Streamlit local para Deuda Bruta de la Administración Central (Secretaría de Finanzas).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/finanzas_deuda/app_deuda.py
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

from data_scripts.finanzas_deuda.build_deuda import (  # noqa: E402
    DEFAULT_CSV_PATH,
    build_deuda,
    save_outputs,
)

st.set_page_config(page_title="Deuda Bruta — PAMPA MacroLab", page_icon="📜", layout="wide")


def _to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Deuda_Bruta_Mensual")
    return buf.getvalue()


if "deuda_df" not in st.session_state:
    st.session_state["deuda_df"] = pd.read_csv(DEFAULT_CSV_PATH) if DEFAULT_CSV_PATH.exists() else pd.DataFrame()

with st.sidebar:
    st.title("📜 Deuda Bruta")
    st.caption("`data_scripts/finanzas_deuda`")
    force_dl = st.checkbox("Forzar re-descarga Finanzas", value=False)
    if st.button("🔄 Actualizar desde Finanzas", type="primary", width="stretch"):
        with st.status("Buscando último boletin_mensual_DD_MM_YYYY.xlsx...", expanded=True) as status:
            df_new, src = build_deuda(force_download=force_dl, progress_cb=lambda m: status.write(m))
            save_outputs(df_new)
            st.session_state["deuda_df"] = df_new
            status.update(label=f"Listo ({len(df_new)} meses).", state="complete")

st.title("Deuda Bruta de la Administración Central (MM USD)")
st.markdown(
    "Autodescubre el último **`boletin_mensual_DD_MM_YYYY.xlsx`** de la Secretaría de Finanzas "
    "(hoja `A.1`, fila `A- DEUDA BRUTA ( I + II )`, match `0.0000` contra `Base_de_datos.csv`)."
)

df = st.session_state["deuda_df"]
if df.empty:
    st.info("Tocá **Actualizar desde Finanzas** en la barra lateral.")
else:
    lr = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else lr
    delta = lr["deuda_bruta_usd"] - prev["deuda_bruta_usd"]
    k1, k2 = st.columns(2)
    k1.metric(f"Último stock ({lr['fecha_ym']})", f"USD {lr['deuda_bruta_usd']:,.1f} M", f"{delta:+,.1f} M vs mes ant.")
    k2.metric("Meses cubiertos", f"{len(df)} ({df['fecha_ym'].iloc[0]} → {lr['fecha_ym']})")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["fecha_ym"], y=df["deuda_bruta_usd"], mode="lines", name="deuda_bruta_usd"))
    fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20), yaxis_title="MM USD")
    st.plotly_chart(fig, width="stretch")

    st.dataframe(df.iloc[::-1], hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.download_button(
        "📥 Descargar Excel (.xlsx)",
        data=_to_excel_bytes(df),
        file_name="deuda_bruta_mensual.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )
    c2.download_button(
        "📄 Descargar CSV (.csv)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="deuda_bruta_mensual.csv",
        mime="text/csv",
        width="stretch",
    )
