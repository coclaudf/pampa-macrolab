"""App Streamlit local para Cuentas Nacionales Trimestrales (PIB INDEC).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/indec_pib/app_pib.py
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

from data_scripts.indec_pib.build_pib import (  # noqa: E402
    DEFAULT_CSV_PATH,
    build_pib,
    save_outputs,
)

st.set_page_config(page_title="PIB INDEC — PAMPA MacroLab", page_icon="🏭", layout="wide")


def _to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="PIB_Trimestral")
    return buf.getvalue()


if "pib_df" not in st.session_state:
    st.session_state["pib_df"] = pd.read_csv(DEFAULT_CSV_PATH) if DEFAULT_CSV_PATH.exists() else pd.DataFrame()

with st.sidebar:
    st.title("🏭 PIB INDEC")
    st.caption("`data_scripts/indec_pib`")
    force_dl = st.checkbox("Forzar re-descarga INDEC", value=False)
    if st.button("🔄 Actualizar desde INDEC", type="primary", width="stretch"):
        with st.status("Buscando último sh_oferta_demanda_MM_YY.xls...", expanded=True) as status:
            df_new, src = build_pib(force_download=force_dl, progress_cb=lambda m: status.write(m))
            save_outputs(df_new)
            st.session_state["pib_df"] = df_new
            status.update(label=f"Listo ({len(df_new)} trimestres).", state="complete")

st.title("Cuentas Nacionales Trimestrales — PIB INDEC")
st.markdown(
    "Autodescubre y parsea el último `sh_oferta_demanda_MM_YY.xls` publicado por INDEC "
    "(`pib_corriente`, `pib_total`, `pib_agro_min`, `pib_no_transable`, `pib_industria`)."
)

df = st.session_state["pib_df"]
if df.empty:
    st.info("Tocá **Actualizar desde INDEC** en la barra lateral.")
else:
    lr = df.iloc[-1]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Último trimestre", f"{lr['trimestre']} ({lr['fecha_ym']})")
    k2.metric("PIB Total (% i.a.)", f"{lr['pib_total']:+.2f}%")
    k3.metric("Agro + Minería (% i.a.)", f"{lr['pib_agro_min']:+.2f}%")
    k4.metric("Industria (MM ARS 2004)", f"{lr['pib_industria']:,.1f}")

    sel_col = st.selectbox(
        "Serie a graficar",
        options=[
            "pib_total",
            "pib_agro_min",
            "pib_no_transable",
            "pib_no_transable_ep_real",
            "pib_industria",
            "pib_corriente",
        ],
    )
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["trimestre"], y=df[sel_col], name=sel_col))
    fig.add_hline(y=0, line_color="gray", line_width=1)
    fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig, width="stretch")

    st.dataframe(df.iloc[::-1], hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.download_button(
        "📥 Descargar Excel (.xlsx)",
        data=_to_excel_bytes(df),
        file_name="indec_pib_trimestral.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )
    c2.download_button(
        "📄 Descargar CSV (.csv)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="indec_pib_trimestral.csv",
        mime="text/csv",
        width="stretch",
    )
