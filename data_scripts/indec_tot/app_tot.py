"""App Streamlit local para Términos del Intercambio (ToT — INDEC ICA).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/indec_tot/app_tot.py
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

from data_scripts.indec_tot.build_tot import (  # noqa: E402
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    build_tot,
    save_outputs,
)

st.set_page_config(page_title="ToT INDEC — PAMPA MacroLab", page_icon="🚢", layout="wide")


def _to_excel_bytes(df_m: pd.DataFrame, df_q: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_m.to_excel(writer, index=False, sheet_name="ToT_Mensual")
        if not df_q.empty:
            df_q.to_excel(writer, index=False, sheet_name="ToT_Trimestral_Oficial")
    return buf.getvalue()


if "tot_df" not in st.session_state:
    st.session_state["tot_df"] = pd.read_csv(DEFAULT_CSV_PATH) if DEFAULT_CSV_PATH.exists() else pd.DataFrame()
if "tot_q" not in st.session_state:
    if DEFAULT_XLSX_PATH.exists():
        xls = pd.ExcelFile(DEFAULT_XLSX_PATH)
        st.session_state["tot_q"] = pd.read_excel(DEFAULT_XLSX_PATH, sheet_name="ToT_Trimestral_Oficial") if "ToT_Trimestral_Oficial" in xls.sheet_names else pd.DataFrame()
    else:
        st.session_state["tot_q"] = pd.DataFrame()

with st.sidebar:
    st.title("🚢 ToT (INDEC ICA)")
    st.caption("`data_scripts/indec_tot`")
    force_dl = st.checkbox("Forzar re-descarga ICA", value=False)
    if st.button("🔄 Actualizar desde INDEC ICA", type="primary", width="stretch"):
        with st.status("Buscando último ica_cuadros_DD_MM_YY.xls...", expanded=True) as status:
            df_m, df_q, src = build_tot(force_download=force_dl, progress_cb=lambda m: status.write(m))
            save_outputs(df_m, df_q)
            st.session_state["tot_df"] = df_m
            st.session_state["tot_q"] = df_q
            status.update(label=f"Listo ({len(df_m)} meses).", state="complete")

st.title("Términos del Intercambio (`tot`, base 2004=100)")
st.markdown(
    "Encadena el último **`ica_cuadros_DD_MM_YY.xls`** (hoja `c5`, `var. % i.a.`) sobre el histórico mensual "
    "de `Base_de_datos.csv` e incluye la serie trimestral oficial (`82.2_ITI_2004_T_27`) como referencia."
)

df = st.session_state["tot_df"]
if df.empty:
    st.info("Tocá **Actualizar desde INDEC ICA** en la barra lateral.")
else:
    lr = df.iloc[-1]
    k1, k2 = st.columns(2)
    k1.metric(f"Último ToT ({lr['fecha_ym']})", f"{lr['tot']:,.3f}")
    k2.metric("Fuente último dato", str(lr.get("fuente", "local")))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["fecha_ym"], y=df["tot"], mode="lines", name="ToT mensual (base 2004=100)"))
    fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig, width="stretch")

    st.dataframe(df.iloc[::-1], hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.download_button(
        "📥 Descargar Excel (.xlsx)",
        data=_to_excel_bytes(df, st.session_state["tot_q"]),
        file_name="tot_mensual.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )
    c2.download_button(
        "📄 Descargar CSV (.csv)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="tot_mensual.csv",
        mime="text/csv",
        width="stretch",
    )
