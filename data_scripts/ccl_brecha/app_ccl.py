"""App Streamlit local para Dólar CCL y Brecha Cambiaria.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/ccl_brecha/app_ccl.py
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

from data_scripts.ccl_brecha.build_ccl import (  # noqa: E402
    compute_monthly_ccl_brecha,
    fetch_ccl,
    load_existing_daily,
    merge_daily,
    save_outputs,
)
from data_scripts.ccl_brecha.config import (  # noqa: E402
    DEFAULT_CSV_DIARIO_PATH,
    DEFAULT_CSV_MENSUAL_PATH,
    DEFAULT_XLSX_PATH,
)

st.set_page_config(page_title="Dólar CCL & Brecha — PAMPA MacroLab", page_icon="💱", layout="wide")


def _to_excel_bytes(df_daily: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_daily.to_excel(writer, sheet_name="CCL_Diario", index=False)
        compute_monthly_ccl_brecha(df_daily).to_excel(writer, sheet_name="CCL_Brecha_Mensual", index=False)
    return buf.getvalue()


if "ccl_df" not in st.session_state:
    st.session_state["ccl_df"] = load_existing_daily(DEFAULT_XLSX_PATH)
if "ccl_preview" not in st.session_state:
    st.session_state["ccl_preview"] = None

with st.sidebar:
    st.title("💱 CCL & Brecha")
    st.caption("`data_scripts/ccl_brecha`")
    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["ccl_df"] = load_existing_daily(DEFAULT_XLSX_PATH)
        st.session_state["ccl_preview"] = None
        st.rerun()
    dfc = st.session_state["ccl_df"]
    st.divider()
    if not dfc.empty:
        st.metric("Último CCL", f"${dfc.iloc[-1]['tc_ccl']:,.2f}")
        st.caption(f"Fecha: **{dfc.iloc[-1]['fecha']}** · {len(dfc):,} días")

st.title("Dólar CCL y Brecha Cambiaria")
st.markdown(
    "Fuente primaria: **Ámbito Financiero** (match exacto contra `Base_de_datos.csv`). "
    "Calcula **`brecha_ccl = (tc_ccl / tc_oficial) - 1`** en decimal usando `bcra_monetarias`."
)

tab_h, tab_u = st.tabs(["📊 Serie Histórica", "⚡ Actualizar / Reconstruir"])

with tab_h:
    df = st.session_state["ccl_df"]
    if df.empty:
        st.info("Sin datos cargados.")
    else:
        df_m = compute_monthly_ccl_brecha(df)
        freq = st.radio("Frecuencia", ["Mensual (con brecha)", "Diaria"], horizontal=True)
        if freq.startswith("Mensual"):
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df_m["fecha_ym"], y=df_m["tc_ccl"], name="tc_ccl (prom.)"))
            if "tc_oficial" in df_m.columns:
                fig.add_trace(go.Scatter(x=df_m["fecha_ym"], y=df_m["tc_oficial"], name="tc_oficial (prom.)"))
            fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20), hovermode="x unified")
            st.plotly_chart(fig, width="stretch")
            st.dataframe(df_m.iloc[::-1], hide_index=True, width="stretch")
        else:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df["fecha"], y=df["tc_ccl"], name="tc_ccl diario"))
            fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20))
            st.plotly_chart(fig, width="stretch")
            st.dataframe(df.iloc[::-1], hide_index=True, width="stretch")

        c1, c2 = st.columns(2)
        c1.download_button(
            "📥 Descargar Excel (.xlsx)",
            data=_to_excel_bytes(df),
            file_name="ccl_brecha_historico.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        c2.download_button(
            "📄 Descargar CSV Mensual",
            data=df_m.to_csv(index=False).encode("utf-8"),
            file_name="ccl_brecha_mensual.csv",
            mime="text/csv",
            width="stretch",
        )

with tab_u:
    dfb = st.session_state["ccl_df"]
    def_d = dfb["fecha"].max() if not dfb.empty else "2019-01-01"
    c1, c2 = st.columns(2)
    desde = c1.text_input("Desde (YYYY-MM-DD)", value=def_d)
    hasta = c2.text_input("Hasta (YYYY-MM-DD)", value=datetime.today().strftime("%Y-%m-%d"))

    b1, b2 = st.columns(2)
    if b1.button("🚀 Actualizar rango (incremental)", type="primary", width="stretch"):
        with st.status(f"Consultando CCL {desde} → {hasta}...", expanded=True) as status:
            ndf, notes = fetch_ccl(desde=desde.strip(), hasta=hasta.strip(), progress_cb=lambda m: status.write(m))
            status.update(label=f"Finalizado ({len(ndf)} días).", state="complete" if not ndf.empty else "error")
        st.session_state["ccl_preview"] = ("merge", ndf, notes)
    if b2.button("🔄 Reconstruir desde 2019-01-01", width="stretch"):
        with st.status("Descargando serie CCL desde 2019...", expanded=True) as status:
            ndf, notes = fetch_ccl(desde="2019-01-01", hasta=hasta.strip(), progress_cb=lambda m: status.write(m))
            status.update(label=f"Finalizado ({len(ndf)} días).", state="complete" if not ndf.empty else "error")
        st.session_state["ccl_preview"] = ("replace", ndf, notes)

    prev = st.session_state["ccl_preview"]
    if prev is not None:
        mode, pdf, notes = prev
        for n in notes:
            st.warning(n)
        if not pdf.empty:
            st.dataframe(pdf.tail(15).iloc[::-1], hide_index=True, width="stretch")
            if st.button("💾 Guardar en histórico local", type="primary"):
                final = merge_daily(st.session_state["ccl_df"], pdf) if mode == "merge" else pdf
                save_outputs(final, DEFAULT_XLSX_PATH, DEFAULT_CSV_DIARIO_PATH, DEFAULT_CSV_MENSUAL_PATH)
                st.session_state["ccl_df"] = final
                st.session_state["ccl_preview"] = None
                st.success(f"Guardado ({len(final):,} días).")
                st.rerun()
