"""App Streamlit local para Riesgo País (EMBI+ Argentina).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/embi_riesgo_pais/app_embi.py
"""

from __future__ import annotations

import io
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.embi_riesgo_pais.build_embi import (  # noqa: E402
    compute_monthly,
    compute_quarterly,
    fetch_incremental_update,
    load_existing_daily,
    merge_daily,
    rebuild_full_series,
    run_sanity_checks,
    save_embi_outputs,
)
from data_scripts.embi_riesgo_pais.config import (  # noqa: E402
    DEFAULT_CSV_DIARIO_PATH,
    DEFAULT_CSV_MENSUAL_PATH,
    DEFAULT_XLSX_PATH,
)

st.set_page_config(
    page_title="EMBI+ Riesgo País — PAMPA MacroLab",
    page_icon="📈",
    layout="wide",
)


def _to_excel_bytes(df_daily: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_daily.to_excel(writer, sheet_name="EMBI_Diario", index=False)
        compute_monthly(df_daily).to_excel(writer, sheet_name="EMBI_Mensual", index=False)
        compute_quarterly(df_daily).to_excel(writer, sheet_name="EMBI_Trimestral", index=False)
    return buf.getvalue()


def _init_state() -> None:
    if "embi_df" not in st.session_state:
        st.session_state["embi_df"] = load_existing_daily(DEFAULT_XLSX_PATH)
    if "embi_preview" not in st.session_state:
        st.session_state["embi_preview"] = None
    if "embi_preview_src" not in st.session_state:
        st.session_state["embi_preview_src"] = ""
    if "embi_notes" not in st.session_state:
        st.session_state["embi_notes"] = []


_init_state()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("📈 EMBI+ Argentina")
    st.caption("Riesgo País (pbs) · `data_scripts/embi_riesgo_pais`")

    uploaded = st.file_uploader(
        "Cargar otro Excel/CSV (opcional)",
        type=["xlsx", "xls", "csv"],
    )
    if uploaded is not None:
        if st.button("Usar archivo subido", width="stretch"):
            name = uploaded.name.lower()
            if name.endswith((".xlsx", ".xls")):
                xls = pd.ExcelFile(uploaded)
                sh = "EMBI_Diario" if "EMBI_Diario" in xls.sheet_names else xls.sheet_names[0]
                df_u = pd.read_excel(uploaded, sheet_name=sh)
            else:
                df_u = pd.read_csv(uploaded)
            rename_map = {"Fecha": "fecha", "Valor": "EMBI_pbs", "Puntos": "EMBI_pbs"}
            df_u = df_u.rename(columns={k: v for k, v in rename_map.items() if k in df_u.columns and v not in df_u.columns})
            if "fuente" not in df_u.columns:
                df_u["fuente"] = "subido"
            df_u["fecha"] = pd.to_datetime(df_u["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
            df_u["EMBI_pbs"] = pd.to_numeric(df_u["EMBI_pbs"], errors="coerce")
            st.session_state["embi_df"] = df_u.dropna(subset=["fecha", "EMBI_pbs"]).sort_values("fecha").reset_index(drop=True)
            st.success(f"Cargado: {uploaded.name}")
            st.rerun()

    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["embi_df"] = load_existing_daily(DEFAULT_XLSX_PATH)
        st.session_state["embi_preview"] = None
        st.rerun()

    df_side: pd.DataFrame = st.session_state["embi_df"]
    st.divider()
    if not df_side.empty:
        st.metric("Último dato", f"{df_side.iloc[-1]['EMBI_pbs']:,.0f} pbs")
        st.caption(f"Fecha: **{df_side.iloc[-1]['fecha']}**")
        st.caption(f"Histórico: **{len(df_side):,}** días ({df_side.iloc[0]['fecha']} → {df_side.iloc[-1]['fecha']})")
    else:
        st.warning("Sin histórico cargado.")


# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
st.title("Riesgo País (EMBI+ Argentina)")
st.markdown(
    "Consulta, actualiza el **último dato / rango puntual** o **reconstruye toda la historia desde 1999** "
    "(fuentes: **ArgentinaDatos API** + **Ámbito Financiero**, con agregación **diaria, mensual y trimestral** para DSGE)."
)

tab_hist, tab_inc, tab_full, tab_audit = st.tabs(
    [
        "📊 Serie Histórica",
        "⚡ Actualizar Último / Rango",
        "🔄 Reconstrucción Completa",
        "✅ Auditoría",
    ]
)

# --- Tab 1: Serie Histórica ---
with tab_hist:
    df = st.session_state["embi_df"]
    if df.empty:
        st.info("No hay datos cargados.")
    else:
        freq = st.radio("Frecuencia de visualización", ["Diaria", "Mensual", "Trimestral"], horizontal=True)
        yr_min = int(df["fecha"].iloc[0][:4])
        yr_max = int(df["fecha"].iloc[-1][:4])
        yr_sel = st.slider("Rango de años", yr_min, yr_max, (max(yr_min, 2018), yr_max))

        if freq == "Diaria":
            df_view = df[df["fecha"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])].copy()
            x_col, y_col = "fecha", "EMBI_pbs"
            last_row = df_view.iloc[-1] if not df_view.empty else df.iloc[-1]
            k1, k2, k3 = st.columns(3)
            k1.metric("Último cierre", f"{last_row['EMBI_pbs']:,.0f} pbs", help=last_row["fecha"])
            k2.metric("Promedio período", f"{df_view['EMBI_pbs'].mean():,.1f} pbs")
            k3.metric("Máximo / Mínimo", f"{df_view['EMBI_pbs'].max():,.0f} / {df_view['EMBI_pbs'].min():,.0f} pbs")
        elif freq == "Mensual":
            df_m = compute_monthly(df)
            df_view = df_m[df_m["fecha_ym"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])].copy()
            x_col, y_col = "fecha_ym", "EMBI_promedio"
        else:
            df_q = compute_quarterly(df)
            df_view = df_q[df_q["fecha_yq"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])].copy()
            x_col, y_col = "fecha_yq", "EMBI_promedio"

        if not df_view.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df_view[x_col], y=df_view[y_col], mode="lines", name=y_col))
            if freq in ("Mensual", "Trimestral"):
                fig.add_trace(go.Scatter(x=df_view[x_col], y=df_view["EMBI_cierre"], mode="lines", name="EMBI_cierre", line=dict(dash="dot")))
            fig.update_layout(height=410, margin=dict(l=20, r=20, t=20, b=20), yaxis_title="Puntos básicos (pbs)", hovermode="x unified")
            st.plotly_chart(fig, width="stretch")

        st.dataframe(df_view.iloc[::-1], hide_index=True, width="stretch")

        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "📥 Excel (3 hojas: D/M/Q)",
            data=_to_excel_bytes(df),
            file_name="embi_argentina_historico.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        d2.download_button(
            "📄 CSV Diario",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="embi_argentina_diario.csv",
            mime="text/csv",
            width="stretch",
        )
        d3.download_button(
            "📄 CSV Mensual",
            data=compute_monthly(df).to_csv(index=False).encode("utf-8"),
            file_name="embi_argentina_mensual.csv",
            mime="text/csv",
            width="stretch",
        )

# --- Tab 2: Actualizar Último / Rango ---
with tab_inc:
    st.subheader("Actualizar solo el último dato o un rango puntual")
    df_base = st.session_state["embi_df"]
    default_desde = df_base["fecha"].max() if not df_base.empty else "2026-11-01"
    today_str = datetime.today().strftime("%Y-%m-%d")

    mode = st.radio("Modo de actualización", ["Solo último dato", "Rango de fechas"], horizontal=True)
    if mode == "Rango de fechas":
        c1, c2 = st.columns(2)
        desde_in = c1.text_input("Desde (YYYY-MM-DD)", value=default_desde)
        hasta_in = c2.text_input("Hasta (YYYY-MM-DD)", value=today_str)
    else:
        desde_in, hasta_in = "", today_str

    if st.button("🚀 Consultar actualización", type="primary"):
        try:
            with st.spinner("Consultando fuentes..."):
                new_df, notes = fetch_incremental_update(
                    desde=desde_in.strip(),
                    hasta=hasta_in.strip(),
                    only_latest=(mode == "Solo último dato"),
                )
            st.session_state["embi_preview"] = new_df
            st.session_state["embi_preview_src"] = "inc"
            st.session_state["embi_notes"] = notes
            if new_df.empty:
                st.warning("No se obtuvieron datos nuevos.")
            else:
                st.success(f"Obtenidos **{len(new_df)}** registro(s).")
        except Exception as exc:
            st.error(f"Error en actualización: {exc}")

    prev: Optional[pd.DataFrame] = st.session_state["embi_preview"]
    if prev is not None and not prev.empty and st.session_state["embi_preview_src"] == "inc":
        st.dataframe(prev.iloc[::-1], hide_index=True, width="stretch")
        if st.button("💾 Fusionar con histórico y guardar", type="primary"):
            merged = merge_daily(st.session_state["embi_df"], prev)
            save_embi_outputs(merged, DEFAULT_XLSX_PATH, DEFAULT_CSV_DIARIO_PATH, DEFAULT_CSV_MENSUAL_PATH)
            st.session_state["embi_df"] = merged
            st.session_state["embi_preview"] = None
            st.success(f"Histórico actualizado ({len(merged):,} filas diarias).")
            st.rerun()

# --- Tab 3: Reconstrucción Completa ---
with tab_full:
    st.subheader("Reconstruir toda la serie desde cero (1999–hoy)")
    c1, c2 = st.columns(2)
    f_desde = c1.text_input("Fecha inicial (YYYY-MM-DD)", value="1999-01-22", key="embi_f_desde")
    f_hasta = c2.text_input("Fecha final (YYYY-MM-DD)", value=datetime.today().strftime("%Y-%m-%d"), key="embi_f_hasta")

    if st.button("🔄 Ejecutar reconstrucción completa", type="primary"):
        try:
            with st.spinner("Descargando serie histórica completa..."):
                rebuilt, notes = rebuild_full_series(desde=f_desde.strip(), hasta=f_hasta.strip())
            st.session_state["embi_preview"] = rebuilt
            st.session_state["embi_preview_src"] = "full"
            st.session_state["embi_notes"] = notes
            st.success(f"Listo: **{len(rebuilt):,}** observaciones diarias.")
        except Exception as exc:
            st.error(f"Error en reconstrucción: {exc}")

    if st.session_state["embi_preview"] is not None and st.session_state["embi_preview_src"] == "full":
        rdf = st.session_state["embi_preview"]
        if not rdf.empty:
            st.dataframe(rdf.tail(15).iloc[::-1], hide_index=True, width="stretch")
            if st.button("💾 Reemplazar histórico local y guardar", type="primary"):
                save_embi_outputs(rdf, DEFAULT_XLSX_PATH, DEFAULT_CSV_DIARIO_PATH, DEFAULT_CSV_MENSUAL_PATH)
                st.session_state["embi_df"] = rdf
                st.session_state["embi_preview"] = None
                st.success("Guardado correctamente.")
                st.rerun()

# --- Tab 4: Auditoría ---
with tab_audit:
    df_a = st.session_state["embi_df"]
    if df_a.empty:
        st.info("Sin datos para auditar.")
    else:
        for chk in run_sanity_checks(df_a):
            if chk["estado"] == "OK":
                st.success(f"**{chk['check']}** — {chk['detalle']}")
            elif chk["estado"] == "WARN":
                st.warning(f"**{chk['check']}** — {chk['detalle']}")
            else:
                st.error(f"**{chk['check']}** — {chk['detalle']}")

        st.subheader("Últimos 12 meses (resumen mensual)")
        st.dataframe(compute_monthly(df_a).tail(12).iloc[::-1], hide_index=True, width="stretch")
