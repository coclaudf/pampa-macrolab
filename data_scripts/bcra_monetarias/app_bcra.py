"""App Streamlit local para series monetarias y cambiarias de la API BCRA v4.0.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/bcra_monetarias/app_bcra.py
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

from data_scripts.bcra_monetarias.build_bcra import (  # noqa: E402
    build_bcra_monthly,
    load_existing,
    merge_monthly,
    run_sanity_checks,
    save_outputs,
)
from data_scripts.bcra_monetarias.config import (  # noqa: E402
    BCRA_VARIABLES,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
)

st.set_page_config(
    page_title="BCRA Monetarias — PAMPA MacroLab",
    page_icon="💵",
    layout="wide",
)


def _to_excel_bytes(df_prom: pd.DataFrame, df_cierre: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_prom.to_excel(writer, sheet_name="Mensual_Promedio", index=False)
        if not df_cierre.empty:
            df_cierre.to_excel(writer, sheet_name="Mensual_Cierre", index=False)
        df_prom.tail(12).to_excel(writer, sheet_name="Ultimos_12_Meses", index=False)
    return buf.getvalue()


def _init_state() -> None:
    if "bcra_prom" not in st.session_state:
        st.session_state["bcra_prom"] = load_existing(DEFAULT_XLSX_PATH, "Mensual_Promedio")
    if "bcra_cierre" not in st.session_state:
        st.session_state["bcra_cierre"] = load_existing(DEFAULT_XLSX_PATH, "Mensual_Cierre")
    if "bcra_prev_prom" not in st.session_state:
        st.session_state["bcra_prev_prom"] = None
    if "bcra_prev_cierre" not in st.session_state:
        st.session_state["bcra_prev_cierre"] = None
    if "bcra_prev_src" not in st.session_state:
        st.session_state["bcra_prev_src"] = ""


def _next_ym(ym: str) -> str:
    return str(pd.Period(ym, freq="M") + 1)


_init_state()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("💵 BCRA Monetarias")
    st.caption("API v4.0 sin clave · `data_scripts/bcra_monetarias`")

    selected_ids = st.multiselect(
        "Variables a consultar",
        options=[v["id"] for v in BCRA_VARIABLES],
        default=[v["id"] for v in BCRA_VARIABLES],
        format_func=lambda vid: next(f"ID {v['id']} — {v['col']}" for v in BCRA_VARIABLES if v["id"] == vid),
    )

    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["bcra_prom"] = load_existing(DEFAULT_XLSX_PATH, "Mensual_Promedio")
        st.session_state["bcra_cierre"] = load_existing(DEFAULT_XLSX_PATH, "Mensual_Cierre")
        st.session_state["bcra_prev_prom"] = None
        st.rerun()

    df_side: pd.DataFrame = st.session_state["bcra_prom"]
    st.divider()
    if not df_side.empty:
        st.metric("Meses en histórico", len(df_side))
        st.caption(f"Rango: **{df_side['fecha_ym'].iloc[0]}** → **{df_side['fecha_ym'].iloc[-1]}**")
    else:
        st.warning("Sin histórico local cargado.")

# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
st.title("Series Monetarias y Cambiarias — API BCRA v4.0")
st.markdown(
    "Actualiza **`reservas_usd` (promedio mensual en USD unidades)**, **`base_monetaria`**, **`tasa_badlar`** "
    "y **`tc_oficial`** con el **exacto mismo criterio** de `data/Base_de_datos.csv` "
    "(más `m2_total_bcra` y `m2_transacc_priv_bcra` como referencia)."
)

tab_hist, tab_inc, tab_full, tab_audit = st.tabs(
    [
        "📊 Serie Histórica",
        "⚡ Actualizar Fecha / Rango",
        "🔄 Reconstrucción Completa",
        "✅ Auditoría",
    ]
)

with tab_hist:
    c_mode, c_col = st.columns([1, 2])
    with c_mode:
        view_mode = st.radio("Criterio", ["Promedio mensual (Base_de_datos)", "Cierre fin de mes"], horizontal=True)
    df_v = st.session_state["bcra_prom"] if view_mode.startswith("Promedio") else st.session_state["bcra_cierre"]

    if df_v.empty:
        st.info("No hay datos cargados.")
    else:
        avail_cols = [c for c in df_v.columns if c != "fecha_ym"]
        with c_col:
            plot_col = st.selectbox("Serie a graficar", options=avail_cols)

        last_valid = df_v.dropna(subset=[plot_col])
        if not last_valid.empty:
            lr = last_valid.iloc[-1]
            st.metric(f"Último valor — {plot_col} ({lr['fecha_ym']})", f"{lr[plot_col]:,.2f}")

        yr_min = int(df_v["fecha_ym"].iloc[0][:4])
        yr_max = int(df_v["fecha_ym"].iloc[-1][:4])
        yr_sel = st.slider("Rango de años", yr_min, yr_max, (max(yr_min, 2020), yr_max))
        df_plot = df_v[df_v["fecha_ym"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])].copy()

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df_plot["fecha_ym"], y=df_plot[plot_col], mode="lines", name=plot_col))
        fig.update_layout(height=390, margin=dict(l=20, r=20, t=20, b=20), hovermode="x unified")
        st.plotly_chart(fig, width="stretch")

        st.dataframe(df_plot.iloc[::-1], hide_index=True, width="stretch")

        d1, d2 = st.columns(2)
        d1.download_button(
            "📥 Descargar Excel (Promedio + Cierre)",
            data=_to_excel_bytes(st.session_state["bcra_prom"], st.session_state["bcra_cierre"]),
            file_name="bcra_monetarias_mensual.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        d2.download_button(
            "📄 Descargar CSV (Promedio mensual)",
            data=st.session_state["bcra_prom"].to_csv(index=False).encode("utf-8"),
            file_name="bcra_monetarias_mensual.csv",
            mime="text/csv",
            width="stretch",
        )

with tab_inc:
    st.subheader("Actualizar un mes puntual o un rango")
    df_base = st.session_state["bcra_prom"]
    today_ym = datetime.today().strftime("%Y-%m")
    default_start = _next_ym(df_base["fecha_ym"].iloc[-1]) if not df_base.empty else "2026-10"
    if default_start > today_ym:
        default_start = today_ym

    mode = st.radio("Modo", ["Un solo mes", "Rango de meses"], horizontal=True)
    c1, c2 = st.columns(2)
    if mode == "Un solo mes":
        ym_from = c1.text_input("Mes (YYYY-MM)", value=default_start)
        ym_to = ym_from
    else:
        ym_from = c1.text_input("Desde (YYYY-MM)", value=default_start)
        ym_to = c2.text_input("Hasta (YYYY-MM)", value=today_ym)

    if st.button("🚀 Consultar API BCRA", type="primary"):
        try:
            with st.status(f"Consultando API BCRA para {ym_from} → {ym_to}...", expanded=True) as status:
                new_p, new_c = build_bcra_monthly(
                    ym_from=ym_from.strip(),
                    ym_to=ym_to.strip(),
                    var_ids=selected_ids or None,
                    progress_cb=lambda msg: status.write(msg),
                )
                status.update(
                    label=f"Finalizado ({len(new_p)} mes(es)).",
                    state="complete" if not new_p.empty else "error",
                    expanded=new_p.empty,
                )
            st.session_state["bcra_prev_prom"] = new_p
            st.session_state["bcra_prev_cierre"] = new_c
            st.session_state["bcra_prev_src"] = "inc"
        except Exception as exc:
            st.error(f"Error consultando API BCRA: {exc}")

    prev_p: Optional[pd.DataFrame] = st.session_state["bcra_prev_prom"]
    if prev_p is not None and not prev_p.empty and st.session_state["bcra_prev_src"] == "inc":
        st.subheader("Vista previa (Promedio mensual)")
        st.dataframe(prev_p, hide_index=True, width="stretch")
        if st.button("💾 Fusionar con histórico y guardar", type="primary"):
            merged_p = merge_monthly(st.session_state["bcra_prom"], prev_p)
            merged_c = merge_monthly(st.session_state["bcra_cierre"], st.session_state["bcra_prev_cierre"])
            save_outputs(merged_p, merged_c, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
            st.session_state["bcra_prom"] = merged_p
            st.session_state["bcra_cierre"] = merged_c
            st.session_state["bcra_prev_prom"] = None
            st.success(f"Guardado ({len(merged_p)} meses).")
            st.rerun()

with tab_full:
    st.subheader("Reconstruir toda la serie desde cero (2004–hoy)")
    c1, c2 = st.columns(2)
    f_from = c1.text_input("Mes inicial", value="2004-01", key="b_full_from")
    f_to = c2.text_input("Mes final", value=datetime.today().strftime("%Y-%m"), key="b_full_to")

    if st.button("🔄 Ejecutar reconstrucción completa", type="primary"):
        try:
            with st.status("Descargando serie histórica desde API BCRA v4.0...", expanded=True) as status:
                rp, rc = build_bcra_monthly(
                    ym_from=f_from.strip(),
                    ym_to=f_to.strip(),
                    var_ids=selected_ids or None,
                    progress_cb=lambda msg: status.write(msg),
                )
                status.update(label=f"Finalizado ({len(rp)} meses).", state="complete", expanded=False)
            st.session_state["bcra_prev_prom"] = rp
            st.session_state["bcra_prev_cierre"] = rc
            st.session_state["bcra_prev_src"] = "full"
        except Exception as exc:
            st.error(f"Error: {exc}")

    if st.session_state["bcra_prev_prom"] is not None and st.session_state["bcra_prev_src"] == "full":
        rp = st.session_state["bcra_prev_prom"]
        if not rp.empty:
            st.dataframe(rp.tail(12).iloc[::-1], hide_index=True, width="stretch")
            if st.button("💾 Reemplazar histórico local y guardar", type="primary"):
                save_outputs(rp, st.session_state["bcra_prev_cierre"], DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
                st.session_state["bcra_prom"] = rp
                st.session_state["bcra_cierre"] = st.session_state["bcra_prev_cierre"]
                st.session_state["bcra_prev_prom"] = None
                st.success("Guardado correctamente.")
                st.rerun()

with tab_audit:
    df_a = st.session_state["bcra_prom"]
    if df_a.empty:
        st.info("No hay datos para auditar.")
    else:
        for chk in run_sanity_checks(df_a):
            if chk["estado"] == "OK":
                st.success(f"**{chk['check']}** — {chk['detalle']}")
            elif chk["estado"] == "WARN":
                st.warning(f"**{chk['check']}** — {chk['detalle']}")
            else:
                st.error(f"**{chk['check']}** — {chk['detalle']}")
        st.subheader("Mapeo oficial de variables BCRA v4.0")
        st.dataframe(pd.DataFrame(BCRA_VARIABLES), hide_index=True, width="stretch")
