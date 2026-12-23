"""App Streamlit local para consultar, actualizar y reconstruir la serie RIN del BCRA.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/rin_bcra/app_rin.py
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

# Permitir ejecutar tanto como script (`streamlit run data_scripts/rin_bcra/app_rin.py`)
# como dentro del paquete (`data_scripts.rin_bcra`).
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.rin_bcra.build_rin import (  # noqa: E402
    build_rin_series,
    compute_resumen_anual,
    load_existing_series,
    merge_into_existing,
    run_sanity_checks,
    save_series,
)
from data_scripts.rin_bcra.config import (  # noqa: E402
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    SWAP_CUTOFF_YM,
)

st.set_page_config(
    page_title="BCRA RIN — PAMPA MacroLab",
    page_icon="🏦",
    layout="wide",
)


def _df_to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    resumen = compute_resumen_anual(df)
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="RIN_Mensual", index=False)
        resumen.to_excel(writer, sheet_name="Resumen_Fin_de_Año", index=False)
    return buf.getvalue()


def _load_uploaded(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    if name.endswith((".xlsx", ".xls")):
        xls = pd.ExcelFile(uploaded_file)
        sheet = "RIN_Mensual" if "RIN_Mensual" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(uploaded_file, sheet_name=sheet)
    else:
        df = pd.read_csv(uploaded_file)
    df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    return df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)


def _init_state() -> None:
    if "rin_df" not in st.session_state:
        st.session_state["rin_df"] = load_existing_series(DEFAULT_XLSX_PATH)
    if "last_notes" not in st.session_state:
        st.session_state["last_notes"] = []
    if "preview_df" not in st.session_state:
        st.session_state["preview_df"] = None
    if "preview_source" not in st.session_state:
        st.session_state["preview_source"] = ""


def _next_ym(ym: str) -> str:
    return str(pd.Period(ym, freq="M") + 1)


_init_state()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🏦 RIN BCRA")
    st.caption("PAMPA-MacroLab · `data_scripts/rin_bcra`")

    st.subheader("Base histórica")
    uploaded = st.file_uploader(
        "Cargar otro Excel/CSV (opcional)",
        type=["xlsx", "xls", "csv"],
        help="Si no subís nada, se usa el archivo local `data_scripts/rin_bcra/data/rin_bcra_mensual_2004_2026.xlsx`.",
    )
    if uploaded is not None:
        if st.button("Usar archivo subido", width="stretch"):
            st.session_state["rin_df"] = _load_uploaded(uploaded)
            st.success(f"Cargado: {uploaded.name}")
            st.rerun()

    if st.button("Recargar histórico local", width="stretch"):
        st.session_state["rin_df"] = load_existing_series(DEFAULT_XLSX_PATH)
        st.session_state["preview_df"] = None
        st.rerun()

    df_cur: pd.DataFrame = st.session_state["rin_df"]
    st.divider()
    if not df_cur.empty:
        st.metric("Meses en histórico", len(df_cur))
        st.caption(f"Rango: **{df_cur['fecha_ym'].iloc[0]}** → **{df_cur['fecha_ym'].iloc[-1]}**")
        st.caption(f"Archivo local: `{DEFAULT_XLSX_PATH.name}`")
    else:
        st.warning("No hay histórico cargado. Podés reconstruirlo en la pestaña **Reconstrucción Completa**.")

    st.divider()
    swap_cutoff = st.text_input(
        "Inicio Swap en Otros Pasivos",
        value=SWAP_CUTOFF_YM,
        help="Desde este mes (YYYY-MM) se resta el rubro contable OTROS PASIVOS (Swap PBOC/China).",
    )


# ---------------------------------------------------------------------------
# Header & Tabs
# ---------------------------------------------------------------------------
st.title("Reservas Internacionales Netas (RIN) — BCRA")
st.markdown(
    "Herramienta local para **consultar**, **actualizar meses puntuales** o **reconstruir desde cero** "
    "la serie mensual de RIN del BCRA usando balances oficiales (`.xls`) y API Monetaria v4.0."
)

tab_hist, tab_inc, tab_full, tab_audit = st.tabs(
    [
        "📊 Serie Histórica",
        "⚡ Actualizar Fecha / Rango",
        "🔄 Reconstrucción Completa",
        "✅ Auditoría y Resumen",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: Serie Histórica
# ---------------------------------------------------------------------------
with tab_hist:
    df = st.session_state["rin_df"]
    if df.empty:
        st.info("No hay datos cargados todavía.")
    else:
        all_yms = df["fecha_ym"].tolist()
        col_sel, col_info = st.columns([2, 3])
        with col_sel:
            selected_ym = st.selectbox(
                "Inspeccionar mes (KPIs y desglose)",
                options=all_yms,
                index=len(all_yms) - 1,
            )
        row_sel = df[df["fecha_ym"] == selected_ym].iloc[0]
        with col_info:
            st.caption(
                f"Corte balance: **{row_sel.get('fecha_corte_balance', 's/d')}** · "
                f"TC Aplicado: **${row_sel['TC_Aplicado']:,.4f}** · "
                f"TC Implícito Balance: **${row_sel.get('TC_Implicito_Balance', float('nan')):,.4f}**"
            )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Reservas Brutas", f"USD {row_sel['Reservas_Brutas_USD']:,.1f} M")
        k2.metric("RIN Liquidez BCRA", f"USD {row_sel['RIN_Liquidez_BCRA']:,.1f} M")
        k3.metric("RIN Neta Tesoro", f"USD {row_sel['RIN_Neta_Tesoro']:,.1f} M")
        k4.metric("RIN Neta sin BOPREAL", f"USD {row_sel['RIN_Neta_Tesoro_sin_BOPREAL']:,.1f} M")

        st.subheader("Evolución histórica (millones de USD)")
        c_range, c_series = st.columns([2, 3])
        with c_range:
            yr_min = int(df["fecha_ym"].iloc[0][:4])
            yr_max = int(df["fecha_ym"].iloc[-1][:4])
            yr_sel = st.slider("Rango de años", yr_min, yr_max, (max(yr_min, 2015), yr_max))
        with c_series:
            plot_opts = [
                "Reservas_Brutas_USD",
                "RIN_Liquidez_BCRA",
                "RIN_Neta_Tesoro",
                "RIN_Neta_Tesoro_sin_BOPREAL",
            ]
            chosen_series = st.multiselect(
                "Series a graficar",
                options=plot_opts,
                default=["Reservas_Brutas_USD", "RIN_Liquidez_BCRA", "RIN_Neta_Tesoro"],
            )

        df_plot = df[
            df["fecha_ym"].str.slice(0, 4).astype(int).between(yr_sel[0], yr_sel[1])
        ].copy()

        if chosen_series and not df_plot.empty:
            fig = go.Figure()
            for col in chosen_series:
                fig.add_trace(
                    go.Scatter(
                        x=df_plot["fecha_ym"],
                        y=df_plot[col],
                        mode="lines",
                        name=col,
                        hovertemplate="%{x}: %{y:,.1f} MM USD<extra>" + col + "</extra>",
                    )
                )
            fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.6)
            fig.update_layout(
                height=420,
                margin=dict(l=20, r=20, t=20, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                yaxis_title="Millones de USD",
                hovermode="x unified",
            )
            st.plotly_chart(fig, width="stretch")

        with st.expander(f"Desglose contable de {selected_ym} (millones de USD)"):
            breakdown = pd.DataFrame(
                [
                    ("Reservas Brutas", row_sel["Reservas_Brutas_USD"]),
                    ("(-) Encajes en ME (Ctas Ctes Otras Monedas)", -row_sel["Encajes_ME_USD"]),
                    ("(-) Swap / Otros Pasivos ME", -row_sel["Swap_y_Otras_Oblig_ME_USD"]),
                    ("(-) Préstamos BIS / REPO (API 76)", -row_sel["Prestamos_BIS_REPO_USD"]),
                    ("(-) Otros Depósitos / SEDESA ME", -row_sel["Otros_Depositos_SEDESA_ME_USD"]),
                    ("= RIN Liquidez BCRA", row_sel["RIN_Liquidez_BCRA"]),
                    ("(-) Depósitos Gobierno Nacional ME", -row_sel["Depositos_Gobierno_ME_USD"]),
                    ("= RIN Neta Tesoro", row_sel["RIN_Neta_Tesoro"]),
                    ("(-) Títulos ME / BOPREAL (Balance)", -row_sel["Titulos_ME_BOPREAL_USD"]),
                    ("= RIN Neta Tesoro sin BOPREAL", row_sel["RIN_Neta_Tesoro_sin_BOPREAL"]),
                ],
                columns=["Concepto", "MM USD"],
            )
            st.dataframe(breakdown, hide_index=True, width="stretch")

        st.subheader("Tabla de datos")
        st.dataframe(df_plot.iloc[::-1], hide_index=True, width="stretch")

        d1, d2 = st.columns(2)
        d1.download_button(
            "📥 Descargar Excel completo (.xlsx)",
            data=_df_to_excel_bytes(df),
            file_name=f"rin_bcra_mensual_{df['fecha_ym'].iloc[0][:4]}_{df['fecha_ym'].iloc[-1][:4]}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        d2.download_button(
            "📄 Descargar CSV completo (.csv)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=f"rin_bcra_mensual_{df['fecha_ym'].iloc[0][:4]}_{df['fecha_ym'].iloc[-1][:4]}.csv",
            mime="text/csv",
            width="stretch",
        )


# ---------------------------------------------------------------------------
# TAB 2: Actualizar Fecha / Rango (Incremental)
# ---------------------------------------------------------------------------
with tab_inc:
    st.subheader("Actualizar un mes puntual o un rango")
    st.markdown(
        "Evita correr toda la historia desde 2004: consulta únicamente el mes (o rango) elegido "
        "y luego podés **fusionarlo** con el histórico guardado."
    )

    df_base = st.session_state["rin_df"]
    default_start = _next_ym(df_base["fecha_ym"].iloc[-1]) if not df_base.empty else datetime.today().strftime("%Y-%m")
    today_ym = datetime.today().strftime("%Y-%m")
    if default_start > today_ym:
        default_start = today_ym

    mode = st.radio(
        "Modo de selección",
        options=["Un solo mes", "Rango de meses"],
        horizontal=True,
    )

    c1, c2, c3 = st.columns(3)
    if mode == "Un solo mes":
        with c1:
            ym_from = st.text_input("Mes a consultar (YYYY-MM)", value=default_start)
        ym_to = ym_from
    else:
        with c1:
            ym_from = st.text_input("Desde (YYYY-MM)", value=default_start)
        with c2:
            ym_to = st.text_input("Hasta (YYYY-MM)", value=today_ym)

    with c3:
        force_dl = st.checkbox("Forzar re-descarga Excels BCRA", value=False)
        include_partial = st.checkbox(
            "Incluir corte semanal parcial",
            value=False,
            help="Si está activo, incluye el último corte semanal aunque no sea cierre de mes.",
        )

    if st.button("🚀 Consultar / Calcular selección", type="primary"):
        try:
            with st.status(f"Consultando BCRA para {ym_from} → {ym_to}...", expanded=True) as status:
                new_df, notes = build_rin_series(
                    ym_from=ym_from.strip(),
                    ym_to=ym_to.strip(),
                    force_download=force_dl,
                    swap_cutoff_ym=swap_cutoff.strip(),
                    include_latest_partial=include_partial,
                    progress_cb=lambda msg: status.write(msg),
                )
                status.update(
                    label=f"Finalizado ({len(new_df)} mes(es)).",
                    state="complete" if not new_df.empty else "error",
                    expanded=new_df.empty,
                )
            st.session_state["preview_df"] = new_df
            st.session_state["preview_source"] = "incremental"
            st.session_state["last_notes"] = notes
            if new_df.empty:
                st.warning("No se obtuvieron filas para el rango seleccionado. Revisá las notas abajo.")
            else:
                st.success(f"Se obtuvieron **{len(new_df)}** mes(es): {', '.join(new_df['fecha_ym'].tolist())}")
        except Exception as exc:
            st.error(f"Error durante la consulta al BCRA: {exc}")

    if st.session_state["last_notes"] and st.session_state["preview_source"] == "incremental":
        with st.expander("Notas del parser / descarga", expanded=True):
            for n in st.session_state["last_notes"]:
                st.warning(n)

    prev_df: Optional[pd.DataFrame] = st.session_state["preview_df"]
    if prev_df is not None and not prev_df.empty and st.session_state["preview_source"] == "incremental":
        st.subheader("Vista previa obtenida")
        st.dataframe(prev_df, hide_index=True, width="stretch")

        col_b1, col_b2 = st.columns(2)
        with col_b1:
            if st.button("💾 Fusionar con histórico y guardar en disco", type="primary", width="stretch"):
                merged = merge_into_existing(st.session_state["rin_df"], prev_df)
                xlsx_p, csv_p = save_series(merged, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
                st.session_state["rin_df"] = merged
                st.session_state["preview_df"] = None
                st.success(f"Histórico actualizado ({len(merged)} meses) y guardado en `{xlsx_p.name}` y `{csv_p.name}`.")
                st.rerun()
        with col_b2:
            st.download_button(
                "📥 Descargar solo esta selección (.xlsx)",
                data=_df_to_excel_bytes(prev_df),
                file_name=f"rin_bcra_{ym_from}_{ym_to}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )


# ---------------------------------------------------------------------------
# TAB 3: Reconstrucción Completa
# ---------------------------------------------------------------------------
with tab_full:
    st.subheader("Reconstruir toda la serie desde cero")
    st.markdown(
        "Descarga `estados-resumidos-activos-pasivos-bcra-serie-anual-1998-actualidad.xls`, "
        "`balbcrhis.xls` y las series de la API BCRA v4.0 para recalcular todo el rango."
    )

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        full_from = st.text_input("Mes inicial (YYYY-MM)", value="2004-01", key="full_from")
    with fc2:
        full_to = st.text_input("Mes final (YYYY-MM)", value=datetime.today().strftime("%Y-%m"), key="full_to")
    with fc3:
        full_force = st.checkbox("Forzar re-descarga de Excels", value=True, key="full_force")
        full_partial = st.checkbox("Incluir mes parcial en curso", value=False, key="full_partial")

    if st.button("🔄 Ejecutar reconstrucción completa", type="primary"):
        try:
            with st.status("Descargando fuentes oficiales del BCRA y recalculando toda la serie...", expanded=True) as status:
                rebuilt_df, notes = build_rin_series(
                    ym_from=full_from.strip(),
                    ym_to=full_to.strip(),
                    force_download=full_force,
                    swap_cutoff_ym=swap_cutoff.strip(),
                    include_latest_partial=full_partial,
                    progress_cb=lambda msg: status.write(msg),
                )
                status.update(
                    label=f"Finalizado ({len(rebuilt_df)} meses).",
                    state="complete" if not rebuilt_df.empty else "error",
                    expanded=rebuilt_df.empty,
                )
            st.session_state["preview_df"] = rebuilt_df
            st.session_state["preview_source"] = "full"
            st.session_state["last_notes"] = notes
            st.success(f"Reconstrucción completa: **{len(rebuilt_df)}** meses.")
        except Exception as exc:
            st.error(f"Error en reconstrucción completa: {exc}")

    if st.session_state["preview_df"] is not None and st.session_state["preview_source"] == "full":
        rdf = st.session_state["preview_df"]
        if not rdf.empty:
            st.dataframe(rdf.tail(12), hide_index=True, width="stretch")
            if st.session_state["last_notes"]:
                with st.expander(f"Notas de auditoría ({len(st.session_state['last_notes'])})"):
                    for n in st.session_state["last_notes"]:
                        st.info(n)

            checks = run_sanity_checks(rdf)
            st.dataframe(pd.DataFrame(checks), hide_index=True, width="stretch")

            s1, s2 = st.columns(2)
            with s1:
                if st.button("💾 Reemplazar histórico local y guardar", type="primary", width="stretch"):
                    xlsx_p, csv_p = save_series(rdf, DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH)
                    st.session_state["rin_df"] = rdf
                    st.session_state["preview_df"] = None
                    st.success(f"Guardado en `{xlsx_p}` y `{csv_p}`.")
                    st.rerun()
            with s2:
                st.download_button(
                    "📥 Descargar serie reconstruida (.xlsx)",
                    data=_df_to_excel_bytes(rdf),
                    file_name=f"rin_bcra_reconstruida_{full_from}_{full_to}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                )


# ---------------------------------------------------------------------------
# TAB 4: Auditoría y Resumen
# ---------------------------------------------------------------------------
with tab_audit:
    df_a = st.session_state["rin_df"]
    if df_a.empty:
        st.info("No hay datos cargados para auditar.")
    else:
        st.subheader("Sanity Checks Históricos")
        checks = run_sanity_checks(df_a)
        for chk in checks:
            if chk["estado"] == "OK":
                st.success(f"**{chk['check']}** — {chk['detalle']}")
            elif chk["estado"] == "WARN":
                st.warning(f"**{chk['check']}** — {chk['detalle']}")
            else:
                st.error(f"**{chk['check']}** — {chk['detalle']}")

        st.subheader("Resumen Fin de Año (millones de USD)")
        resumen_df = compute_resumen_anual(df_a)
        st.dataframe(resumen_df, hide_index=True, width="stretch")

        st.subheader("Contraste Títulos ME Balance vs API BCRA (idVariable = 158)")
        df_bop = df_a[df_a["fecha_ym"] >= "2023-12"].copy()
        if not df_bop.empty:
            fig_b = go.Figure()
            fig_b.add_trace(
                go.Scatter(
                    x=df_bop["fecha_ym"],
                    y=df_bop["Titulos_ME_BOPREAL_USD"],
                    mode="lines+markers",
                    name="Balance BCRA (Titulos_ME_BOPREAL_USD)",
                )
            )
            fig_b.add_trace(
                go.Scatter(
                    x=df_bop["fecha_ym"],
                    y=df_bop["Titulos_ME_API_158_USD"],
                    mode="lines+markers",
                    name="API 158 (Titulos_ME_API_158_USD)",
                )
            )
            fig_b.update_layout(height=320, margin=dict(l=20, r=20, t=20, b=20), yaxis_title="MM USD")
            st.plotly_chart(fig_b, width="stretch")
