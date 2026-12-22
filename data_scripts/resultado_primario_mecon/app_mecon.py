"""App Streamlit local para Resultado Primario SPNF Base Caja (Cuenta AIF — MECON).

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/resultado_primario_mecon/app_mecon.py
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

from data_scripts.resultado_primario_mecon.build_mecon import (  # noqa: E402
    build_mecon_series,
    compute_resumen_anual,
    load_existing_series,
    merge_into_existing,
    run_sanity_checks,
    save_series,
)
from data_scripts.resultado_primario_mecon.config import (  # noqa: E402
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
)

st.set_page_config(
    page_title="Resultado Primario MECON — PAMPA MacroLab",
    page_icon="🏛️",
    layout="wide",
)


def _df_to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    resumen = compute_resumen_anual(df)
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Serie Mensual", index=False)
        resumen.to_excel(writer, sheet_name="Resumen Anual", index=False)
    return buf.getvalue()


def _load_uploaded(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    if name.endswith((".xlsx", ".xls")):
        xls = pd.ExcelFile(uploaded_file)
        sheet = "Serie Mensual" if "Serie Mensual" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(uploaded_file, sheet_name=sheet)
    else:
        df = pd.read_csv(uploaded_file)
    # Normalizar si viene del Excel del chat anterior
    rename_map = {
        "Fecha (Año-Mes)": "fecha_ym",
        "Resultado Primario (Millones ARS)": "Resultado_Primario_MM_ARS",
        "Concepto (Fila XIV)": "Concepto_Fila_XIV",
        "Hoja Origen": "Hoja_Origen",
        "URL Fuente": "URL_Fuente",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df


def _init_state() -> None:
    if "mecon_df" not in st.session_state:
        st.session_state["mecon_df"] = load_existing_series(DEFAULT_XLSX_PATH)
    if "mecon_notes" not in st.session_state:
        st.session_state["mecon_notes"] = []
    if "mecon_preview" not in st.session_state:
        st.session_state["mecon_preview"] = None
    if "mecon_preview_src" not in st.session_state:
        st.session_state["mecon_preview_src"] = ""


def _next_ym(ym: str) -> str:
    return str(pd.Period(ym, freq="M") + 1)


_init_state()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🏛️ MECON — AIF")
    st.caption("Resultado Primario SPNF Base Caja · MM ARS")

    st.subheader("Base histórica")
    uploaded = st.file_uploader(
        "Cargar Excel/CSV previo (opcional)",
        type=["xlsx", "xls", "csv"],
        help="Si ya tenés `resultado_primario_mecon_2004_2026.xlsx`, podés subirlo acá para actualizar solo los meses nuevos.",
    )
    if uploaded is not None:
        if st.button("Usar archivo subido", width="stretch"):
            st.session_state["mecon_df"] = _load_uploaded(uploaded)
            st.success(f"Cargado: {uploaded.name}")
            st.rerun()

    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["mecon_df"] = load_existing_series(DEFAULT_XLSX_PATH)
        st.session_state["mecon_preview"] = None
        st.rerun()

    df_cur: pd.DataFrame = st.session_state["mecon_df"]
    st.divider()
    if not df_cur.empty:
        st.metric("Meses en histórico", len(df_cur))
        st.caption(f"Rango: **{df_cur['fecha_ym'].iloc[0]}** → **{df_cur['fecha_ym'].iloc[-1]}**")
    else:
        st.info("Sin histórico local cargado. Subí tu Excel o ejecutá la **Reconstrucción Completa** en tu PC.")


# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
st.title("Resultado Primario SPNF — Cuenta AIF (MECON)")
st.markdown(
    "Extrae la fila **`XIV)`** de la última columna **`TOTAL`** de los Excel mensuales publicados en "
    "`mecon.gob.ar/onp/ejecucion/{año}` (en **millones de ARS**)."
)

tab_hist, tab_inc, tab_full, tab_audit = st.tabs(
    [
        "📊 Serie Histórica",
        "⚡ Actualizar Fecha / Rango",
        "🔄 Reconstrucción Completa",
        "✅ Auditoría y Resumen",
    ]
)

with tab_hist:
    df = st.session_state["mecon_df"]
    if df.empty:
        st.info("No hay datos cargados todavía. Subí un Excel previo en el panel izquierdo o corré una extracción.")
    else:
        all_yms = df["fecha_ym"].tolist()
        sel_ym = st.selectbox("Inspeccionar mes", options=all_yms, index=len(all_yms) - 1)
        row_sel = df[df["fecha_ym"] == sel_ym].iloc[0]

        k1, k2, k3 = st.columns(3)
        k1.metric("Resultado Primario (MM ARS)", f"${row_sel['Resultado_Primario_MM_ARS']:,.1f} M")
        k2.metric("Hoja origen", str(row_sel.get("Hoja_Origen", "s/d")))
        k3.metric("Concepto", str(row_sel.get("Concepto_Fila_XIV", "s/d"))[:42])

        yr_min = int(df["fecha_ym"].iloc[0][:4])
        yr_max = int(df["fecha_ym"].iloc[-1][:4])
        yr_sel = st.slider("Rango de años", yr_min, yr_max, (max(yr_min, 2020), yr_max))
        df_plot = df[df["fecha_ym"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])].copy()

        fig = go.Figure()
        colors = ["#16a34a" if v >= 0 else "#dc2626" for v in df_plot["Resultado_Primario_MM_ARS"]]
        fig.add_trace(
            go.Bar(
                x=df_plot["fecha_ym"],
                y=df_plot["Resultado_Primario_MM_ARS"],
                marker_color=colors,
                name="Resultado Primario (MM ARS)",
            )
        )
        fig.add_hline(y=0, line_color="gray", line_width=1)
        fig.update_layout(
            height=400,
            margin=dict(l=20, r=20, t=20, b=20),
            yaxis_title="Millones de ARS",
        )
        st.plotly_chart(fig, width="stretch")

        st.dataframe(df_plot.iloc[::-1], hide_index=True, width="stretch")

        d1, d2 = st.columns(2)
        d1.download_button(
            "📥 Descargar Excel (.xlsx)",
            data=_df_to_excel_bytes(df),
            file_name=f"resultado_primario_mecon_{df['fecha_ym'].iloc[0][:4]}_{df['fecha_ym'].iloc[-1][:4]}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        d2.download_button(
            "📄 Descargar CSV (.csv)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=f"resultado_primario_mecon_{df['fecha_ym'].iloc[0][:4]}_{df['fecha_ym'].iloc[-1][:4]}.csv",
            mime="text/csv",
            width="stretch",
        )

with tab_inc:
    st.subheader("Actualizar un mes puntual o un rango")
    df_base = st.session_state["mecon_df"]
    default_start = _next_ym(df_base["fecha_ym"].iloc[-1]) if not df_base.empty else datetime.today().strftime("%Y-%m")
    today_ym = datetime.today().strftime("%Y-%m")
    if default_start > today_ym:
        default_start = today_ym

    mode = st.radio("Modo", ["Un solo mes", "Rango de meses"], horizontal=True)
    c1, c2, c3 = st.columns(3)
    if mode == "Un solo mes":
        with c1:
            ym_from = st.text_input("Mes (YYYY-MM)", value=default_start)
        ym_to = ym_from
    else:
        with c1:
            ym_from = st.text_input("Desde (YYYY-MM)", value=default_start)
        with c2:
            ym_to = st.text_input("Hasta (YYYY-MM)", value=today_ym)
    with c3:
        force_dl = st.checkbox("Forzar re-descarga de Excels", value=False)

    if st.button("🚀 Consultar MECON", type="primary"):
        bar = st.progress(0.0, text="Iniciando...")
        try:
            new_df, notes = build_mecon_series(
                ym_from=ym_from.strip(),
                ym_to=ym_to.strip(),
                force_download=force_dl,
                progress_cb=lambda p, msg: bar.progress(p, text=msg),
            )
            st.session_state["mecon_preview"] = new_df
            st.session_state["mecon_preview_src"] = "inc"
            st.session_state["mecon_notes"] = notes
            if new_df.empty:
                st.warning("No se obtuvieron registros. Revisá las notas abajo.")
            else:
                st.success(f"Obtenidos **{len(new_df)}** mes(es).")
        except Exception as exc:
            st.error(f"Error consultando MECON: {exc}")

    if st.session_state["mecon_notes"] and st.session_state["mecon_preview_src"] == "inc":
        with st.expander("Notas de descarga / parser", expanded=True):
            for n in st.session_state["mecon_notes"]:
                st.warning(n)

    prev: Optional[pd.DataFrame] = st.session_state["mecon_preview"]
    if prev is not None and not prev.empty and st.session_state["mecon_preview_src"] == "inc":
        st.dataframe(prev, hide_index=True, width="stretch")
        if st.button("💾 Fusionar con histórico y guardar", type="primary"):
            merged = merge_into_existing(st.session_state["mecon_df"], prev)
            save_series(merged, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
            st.session_state["mecon_df"] = merged
            st.session_state["mecon_preview"] = None
            st.success(f"Guardado ({len(merged)} meses).")
            st.rerun()

with tab_full:
    st.subheader("Reconstruir toda la serie desde cero (2004–hoy)")
    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        full_from = st.text_input("Mes inicial", value="2004-01", key="m_full_from")
    with fc2:
        full_to = st.text_input("Mes final", value=datetime.today().strftime("%Y-%m"), key="m_full_to")
    with fc3:
        full_force = st.checkbox("Forzar re-descarga", value=True, key="m_full_force")

    if st.button("🔄 Ejecutar reconstrucción completa", type="primary"):
        bar = st.progress(0.0, text="Descargando páginas MECON...")
        try:
            rebuilt, notes = build_mecon_series(
                ym_from=full_from.strip(),
                ym_to=full_to.strip(),
                force_download=full_force,
                progress_cb=lambda p, msg: bar.progress(p, text=msg),
            )
            st.session_state["mecon_preview"] = rebuilt
            st.session_state["mecon_preview_src"] = "full"
            st.session_state["mecon_notes"] = notes
            if rebuilt.empty:
                st.warning("No se extrajeron meses (0 filas). Revisá las notas de diagnóstico abajo.")
            else:
                st.success(f"Listo: **{len(rebuilt)}** meses extraídos.")
        except Exception as exc:
            st.error(f"Error: {exc}")

    if st.session_state["mecon_notes"] and st.session_state["mecon_preview_src"] == "full":
        rdf_check = st.session_state["mecon_preview"]
        is_empty = rdf_check is None or rdf_check.empty
        with st.expander(f"Notas de diagnóstico ({len(st.session_state['mecon_notes'])})", expanded=is_empty):
            for n in st.session_state["mecon_notes"]:
                st.warning(n) if is_empty else st.info(n)

    if st.session_state["mecon_preview"] is not None and st.session_state["mecon_preview_src"] == "full":
        rdf = st.session_state["mecon_preview"]
        if not rdf.empty:
            st.dataframe(rdf.tail(12), hide_index=True, width="stretch")
            if st.button("💾 Reemplazar histórico local y guardar", type="primary"):
                save_series(rdf, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
                st.session_state["mecon_df"] = rdf
                st.session_state["mecon_preview"] = None
                st.success("Guardado correctamente.")
                st.rerun()

with tab_audit:
    df_a = st.session_state["mecon_df"]
    if df_a.empty:
        st.info("No hay datos cargados para auditar.")
    else:
        for chk in run_sanity_checks(df_a):
            if chk["estado"] == "OK":
                st.success(f"**{chk['check']}** — {chk['detalle']}")
            elif chk["estado"] == "WARN":
                st.warning(f"**{chk['check']}** — {chk['detalle']}")
            else:
                st.error(f"**{chk['check']}** — {chk['detalle']}")

        st.subheader("Resumen Anual (millones de ARS)")
        st.dataframe(compute_resumen_anual(df_a), hide_index=True, width="stretch")
