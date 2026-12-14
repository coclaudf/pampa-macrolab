"""
PAMPA Macro Auditor — Aplicación Streamlit independiente para diagnóstico,
limpieza, filtrado y auditoría econométrica de series macroeconómicas.

Ejecutar desde la raíz del repositorio:
    streamlit run macro_auditor/app_auditor.py
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import streamlit as st

# Permitir ejecución directa con `streamlit run macro_auditor/app_auditor.py`
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from macro_auditor.block1_stationarity import merge_stationarity_tables, run_stationarity_battery
from macro_auditor.block2_cointegration import build_table3, run_cointegration_pair
from macro_auditor.block3_residuals import ResidualAuditResult, run_arima_audit, run_var_audit
from macro_auditor.block4_garch import GarchFitResult, build_table2, run_garch_conditional
from macro_auditor.config import FREQ_PARAMS, HELP_TEXTS, TABLE1_COLUMNS, TABLE2_COLUMNS, TABLE3_COLUMNS
from macro_auditor.data_io import (
    DEFAULT_DATASETS,
    extract_clean_series,
    get_excel_sheets,
    list_local_data_files,
    load_macro_dataframe,
)
from macro_auditor.exporters import export_excel_workbook, export_pdf_report, export_png_zip
from macro_auditor.plotting import (
    plot_acf_pacf,
    plot_cointegration_pair,
    plot_residual_normality,
    plot_stacked_series_and_gaps,
    plot_volatility_and_garch,
)
from macro_auditor.preprocessing import PreparedSeries, prepare_series, recommend_transform


st.set_page_config(
    page_title="PAMPA Macro Auditor · Laboratorio Econométrico",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Estilos CSS modernos y limpios
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .auditor-hero {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 65%, #0c4a6e 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 18px 22px;
        margin-bottom: 16px;
        color: #f8fafc;
    }
    .auditor-hero h1 {
        font-size: 1.55rem;
        margin: 0 0 4px 0;
        color: #f8fafc;
        font-weight: 700;
    }
    .auditor-hero p {
        font-size: 0.88rem;
        margin: 0;
        color: #cbd5e1;
    }
    .kpi-card {
        background: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 12px 14px;
        color: #e2e8f0;
    }
    .kpi-label {
        font-size: 0.74rem;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .kpi-value {
        font-size: 1.32rem;
        font-weight: 700;
        margin-top: 2px;
        color: #f8fafc;
    }
    .kpi-sub {
        font-size: 0.76rem;
        color: #94a3b8;
        margin-top: 2px;
    }
    .badge-ok { color: #34d399; font-weight: 700; }
    .badge-warn { color: #fbbf24; font-weight: 700; }
    .badge-err { color: #fb7185; font-weight: 700; }
    </style>
    """,
    unsafe_allow_html=True,
)


def help_button(topic_key: str, label: str = "(?)") -> None:
    """Muestra un botón compacto '(?)' con explicación didáctica del test o concepto."""
    txt = HELP_TEXTS.get(topic_key, "")
    if not txt:
        return
    if hasattr(st, "popover"):
        with st.popover(label):
            st.markdown(txt)
    else:
        with st.expander(f"{label} Ayuda"):
            st.markdown(txt)


def _init_state() -> None:
    defaults = {
        "aud_table1": pd.DataFrame(columns=TABLE1_COLUMNS),
        "aud_table2": pd.DataFrame(columns=TABLE2_COLUMNS),
        "aud_table3": pd.DataFrame(columns=TABLE3_COLUMNS),
        "aud_charts_png": {},
        "aud_prepared_map": {},
        "aud_last_meta": {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="auditor-hero">
      <h1>🧪 PAMPA Macro Auditor — Diagnóstico, Limpieza y Auditoría Econométrica</h1>
      <p>Laboratorio modular e independiente del DSGE para ejercitar y auditar series temporales: estacionariedad, quiebres estructurales, filtros HP vs. Hamilton, cointegración, residuos ARIMA/VAR y volatilidad GARCH.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: Fuente de Datos + Parámetros Globales
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("1. Fuente de Datos")
    source_mode = st.radio(
        "Origen de la base:",
        ["Base del repositorio DSGE", "Carpeta local", "Subir archivo (.csv / .xlsx)"],
        index=0,
    )

    df_loaded = None
    meta_loaded: Dict[str, object] = {}

    if source_mode == "Base del repositorio DSGE":
        avail_presets = {k: v for k, v in DEFAULT_DATASETS.items() if v.exists()}
        if not avail_presets:
            st.error("No se encontraron archivos CSV por defecto en `data/`.")
        else:
            sel_preset = st.selectbox("Seleccioná base del repo:", list(avail_presets.keys()))
            df_loaded, meta_loaded = load_macro_dataframe(avail_presets[sel_preset])

    elif source_mode == "Carpeta local":
        default_dir = str(_REPO_ROOT / "data")
        folder_in = st.text_input("Ruta de carpeta local:", value=default_dir)
        files_found = list_local_data_files(folder_in)
        if not files_found:
            st.warning("No se encontraron archivos `.csv` o `.xlsx` en esa carpeta.")
        else:
            sel_file = st.selectbox("Archivo en carpeta:", files_found, format_func=lambda p: p.name)
            sheet_sel = 0
            if sel_file.suffix.lower() in (".xlsx", ".xls"):
                sheets = get_excel_sheets(sel_file)
                if sheets:
                    sheet_sel = st.selectbox("Hoja de Excel:", sheets)
            df_loaded, meta_loaded = load_macro_dataframe(sel_file, sheet_name=sheet_sel)

    else:
        up = st.file_uploader("Subí CSV o Excel:", type=["csv", "xlsx", "xls"])
        if up is not None:
            sheet_sel = 0
            if up.name.lower().endswith((".xlsx", ".xls")):
                sheets = get_excel_sheets(up)
                if sheets:
                    sheet_sel = st.selectbox("Hoja de Excel:", sheets)
            df_loaded, meta_loaded = load_macro_dataframe(io.BytesIO(up.getvalue()), filename=up.name, sheet_name=sheet_sel)

    if df_loaded is None or df_loaded.empty:
        st.info("Cargá una base de datos válida para comenzar.")
        st.stop()

    st.session_state["aud_last_meta"] = meta_loaded
    st.caption(
        f"📄 **{meta_loaded['source_name']}** · {meta_loaded['n_rows']} filas × {meta_loaded['n_cols']} series "
        f"({meta_loaded['start_date']} → {meta_loaded['end_date']})"
    )

    st.divider()
    st.header("2. Frecuencia y Rango")
    inf_freq = str(meta_loaded.get("inferred_freq", "M"))
    freq_override = st.selectbox(
        "Frecuencia base del archivo:",
        ["Automática", "Mensual (M)", "Trimestral (Q)"],
        index=0,
        help="Si una columna dentro de un CSV mensual solo tiene datos trimestrales (ej. PIB), el auditor la detecta automáticamente como trimestral.",
    )
    dataset_freq = inf_freq if freq_override == "Automática" else ("M" if "Mensual" in freq_override else "Q")

    start_date_str, end_date_str = None, None
    if isinstance(df_loaded.index, pd.DatetimeIndex) and len(df_loaded) > 0:
        min_d, max_d = df_loaded.index.min().date(), df_loaded.index.max().date()
        c_d1, c_d2 = st.columns(2)
        d_from = c_d1.date_input("Desde:", value=min_d, min_value=min_d, max_value=max_d)
        d_to = c_d2.date_input("Hasta:", value=max_d, min_value=min_d, max_value=max_d)
        start_date_str, end_date_str = str(d_from), str(d_to)

    st.divider()
    st.header("3. Estilo Visual")
    chart_theme = st.radio("Tema de gráficos PNG:", ["dark", "light"], format_func=lambda x: "🌑 Oscuro" if x == "dark" else "☀️ Claro", horizontal=True)

    if st.button("🗑️ Limpiar resultados acumulados", width="stretch"):
        st.session_state["aud_table1"] = pd.DataFrame(columns=TABLE1_COLUMNS)
        st.session_state["aud_table2"] = pd.DataFrame(columns=TABLE2_COLUMNS)
        st.session_state["aud_table3"] = pd.DataFrame(columns=TABLE3_COLUMNS)
        st.session_state["aud_charts_png"] = {}
        st.session_state["aud_prepared_map"] = {}
        st.rerun()


# ---------------------------------------------------------------------------
# Selección y Preprocesamiento de Series
# ---------------------------------------------------------------------------
all_cols = list(df_loaded.columns)
default_sel = [c for c in ["emae_desestac", "ipc_m", "tcr", "embi"] if c in all_cols]
if not default_sel:
    default_sel = all_cols[: min(2, len(all_cols))]

col_sel_l, col_sel_r = st.columns([4, 1])
with col_sel_l:
    selected_series = st.multiselect(
        "Seleccioná una o más series para auditar:",
        options=all_cols,
        default=default_sel[:2],
    )
with col_sel_r:
    st.write("")
    help_button("log_vs_level", "(?) ¿Log o Nivel?")

if not selected_series:
    st.warning("Elegí al menos una serie en el selector superior para habilitar los bloques.")
    st.stop()

# Panel de tratamiento individual por serie seleccionada
with st.expander("⚙️ Tratamiento por variable, desestacionalización (STL) y parámetros de filtros", expanded=False):
    c_h1, c_h2, c_h3 = st.columns([3, 1, 1])
    with c_h1:
        st.caption("Por defecto se aplica **ln(x)** a cantidades/niveles positivos y **Nivel** a tasas, porcentajes o variables negativas.")
    with c_h2:
        help_button("seasonal_adj", "(?) Desestacionalizar")
    with c_h3:
        help_button("hp_vs_hamilton", "(?) HP vs Hamilton")

    series_cfg: Dict[str, Dict[str, object]] = {}
    for sname in selected_series:
        s_raw_tmp, eff_f = extract_clean_series(df_loaded, sname, dataset_freq, start_date_str, end_date_str)
        rec_mode, rec_reason = recommend_transform(sname, s_raw_tmp)
        c1, c2, c3, c4 = st.columns([2.2, 1.5, 1.3, 1.2])
        c1.markdown(f"**`{sname}`** *(freq: {FREQ_PARAMS[eff_f]['label']}, N={len(s_raw_tmp)})*<br><span style='font-size:0.78rem;color:#94a3b8;'>{rec_reason}</span>", unsafe_allow_html=True)
        mode_choice = c2.selectbox(
            f"Transformación ({sname})",
            ["auto", "log", "level"],
            format_func=lambda x, r=rec_mode: f"Auto ({'ln(x)' if r=='log' else 'Nivel'})" if x == "auto" else ("Log natural ln(x)" if x == "log" else "Nivel (sin log)"),
            key=f"tr_{sname}",
            label_visibility="collapsed",
        )
        sa_choice = c3.checkbox("Desestacionalizar (STL)", value=False, key=f"sa_{sname}")
        diff_choice = c4.selectbox("Diferenciación", [1, 2, 0], format_func=lambda d: f"Δ^{d}" if d > 0 else "Sin Δ", key=f"df_{sname}", label_visibility="collapsed")
        series_cfg[sname] = {"mode": mode_choice, "sa": sa_choice, "diff": diff_choice}

# Preparar todas las series seleccionadas
prepared_map: Dict[str, PreparedSeries] = {}
for sname in selected_series:
    s_clean, eff_f = extract_clean_series(df_loaded, sname, dataset_freq, start_date_str, end_date_str)
    cfg = series_cfg[sname]
    prepared_map[sname] = prepare_series(
        s_clean,
        freq=eff_f,
        transform_mode=str(cfg["mode"]),
        seasonal_adjust=bool(cfg["sa"]),
        diff_order=int(cfg["diff"]),
        compute_filters=True,
    )
st.session_state["aud_prepared_map"] = prepared_map


# ---------------------------------------------------------------------------
# Pestañas Principales
# ---------------------------------------------------------------------------
tab_b1, tab_b2, tab_b34, tab_exp = st.tabs([
    "📊 Bloque 1 · Estacionariedad, Quiebres y Filtros",
    "🔗 Bloque 2 · Cointegración (Pares I(1))",
    "🔬 Bloques 3 & 4 · Residuos (ARIMA/VAR) y GARCH",
    "📦 Exportar (Excel, CSV, PDF y PNGs)",
])

# ===========================================================================
# TAB 1: BLOQUE 1 — ESTACIONARIEDAD, QUIEBRES Y FILTROS HP vs HAMILTON
# ===========================================================================
with tab_b1:
    st.subheader("Bloque 1 · Estacionariedad, Quiebres Estructurales y Filtros Cíclicos")
    ch_1, ch_2, ch_3, ch_4, ch_5 = st.columns(5)
    with ch_1:
        help_button("adf", "(?) ADF")
    with ch_2:
        help_button("kpss", "(?) KPSS")
    with ch_3:
        help_button("dfgls", "(?) DF-GLS")
    with ch_4:
        help_button("zivot_andrews", "(?) Zivot-Andrews")
    with ch_5:
        help_button("hp_vs_hamilton", "(?) HP vs Hamilton")

    c_opt1, c_opt2, c_opt3 = st.columns(3)
    with c_opt1:
        st.markdown("**Tests a ejecutar:**")
        chk_adf = st.checkbox("ADF (c y ct)", value=True)
        chk_kpss = st.checkbox("KPSS (c y ct)", value=True)
        chk_dfgls = st.checkbox("DF-GLS (stat + crit 5%)", value=True)
        chk_za = st.checkbox("Zivot-Andrews (quiebre estructural)", value=True)
    with c_opt2:
        st.markdown("**Versiones de la serie a testear:**")
        chk_on_tr = st.checkbox("Serie transformada (ln / Nivel)", value=True)
        chk_on_diff = st.checkbox("Re-correr tras diferenciar (Δ)", value=True)
        chk_on_hp = st.checkbox("Re-correr sobre brecha Filtro HP", value=True)
        chk_on_ham = st.checkbox("Re-correr sobre brecha Filtro Hamilton", value=True)
    with c_opt3:
        st.markdown("**Especificaciones determinísticas:**")
        chk_c = st.checkbox("Constante ('c')", value=True)
        chk_ct = st.checkbox("Constante + Tendencia ('ct')", value=True)
        specs_b1 = tuple([s for s, flag in (("c", chk_c), ("ct", chk_ct)) if flag]) or ("c",)

    if st.button("▶️ Ejecutar Bloque 1 sobre series seleccionadas", type="primary", width="stretch"):
        if not any([chk_adf, chk_kpss, chk_dfgls, chk_za]):
            st.warning("Tildá al menos un test (ADF, KPSS, DF-GLS o Zivot-Andrews) antes de ejecutar.")
        elif not any([chk_on_tr, chk_on_diff, chk_on_hp, chk_on_ham]):
            st.warning("Tildá al menos una versión de la serie (transformada, diferenciada, HP o Hamilton).")
        else:
            try:
                with st.spinner("Ejecutando tests del Bloque 1 y generando gráficos..."):
                    frames_t1 = []
                    charts_out = dict(st.session_state["aud_charts_png"])
                    for sname, prep in prepared_map.items():
                        df_t1 = run_stationarity_battery(
                            prep,
                            include_transformed=chk_on_tr,
                            include_differenced=chk_on_diff,
                            include_hp_cycle=chk_on_hp,
                            include_hamilton_cycle=chk_on_ham,
                            specs=specs_b1,
                            run_adf=chk_adf,
                            run_kpss=chk_kpss,
                            run_dfgls=chk_dfgls,
                            run_za=chk_za,
                        )
                        frames_t1.append(df_t1)

                        # Fecha de quiebre ZA de la serie transformada (para marcar en Gráfico 1)
                        za_date = None
                        if not df_t1.empty and "ZA_fecha_quiebre" in df_t1.columns:
                            cand = df_t1.loc[df_t1["Transformación"] == prep.transform_label, "ZA_fecha_quiebre"].dropna()
                            if len(cand) > 0:
                                za_date = str(cand.iloc[0])

                        charts_out[f"1_panel_{sname}.png"] = plot_stacked_series_and_gaps(prep, za_break_date=za_date, theme=chart_theme)
                        clean_for_acf = prep.differenced if (prep.diff_order > 0 and len(prep.differenced) >= 10) else prep.transformed
                        acf_lbl = f"Δ {prep.transform_label}" if prep.diff_order > 0 else prep.transform_label
                        charts_out[f"2_acf_pacf_serie_{sname}.png"] = plot_acf_pacf(
                            clean_for_acf,
                            title=f"Correlogramas ACF / PACF — {sname} ({acf_lbl})",
                            freq=prep.freq,
                            theme=chart_theme,
                        )

                    df_new_t1 = pd.concat(frames_t1, ignore_index=True) if frames_t1 else pd.DataFrame(columns=TABLE1_COLUMNS)
                    st.session_state["aud_table1"] = merge_stationarity_tables(st.session_state["aud_table1"], df_new_t1)
                    st.session_state["aud_charts_png"] = charts_out
                st.success(f"✅ Bloque 1 ejecutado sobre {', '.join(selected_series)} ({len(df_new_t1)} filas calculadas y combinadas en Tabla 1).")
            except Exception as exc:
                st.error(f"Error al ejecutar Bloque 1: {exc}")

    df_t1_show = st.session_state["aud_table1"]
    if not df_t1_show.empty:
        st.markdown("### Tabla 1 — Diagnóstico de Estacionariedad y Quiebres")
        st.dataframe(df_t1_show, width="stretch", hide_index=True)

        # Mostrar gráficos por serie seleccionada
        for sname in selected_series:
            k_panel = f"1_panel_{sname}.png"
            k_acf = f"2_acf_pacf_serie_{sname}.png"
            if k_panel in st.session_state["aud_charts_png"]:
                with st.expander(f"📈 Gráficos de `{sname}` (Panel Apilado + Brechas HP/Hamilton + ACF/PACF)", expanded=True):
                    st.image(st.session_state["aud_charts_png"][k_panel], width="stretch")
                    st.download_button(
                        f"⬇️ Descargar PNG — Panel {sname}",
                        data=st.session_state["aud_charts_png"][k_panel],
                        file_name=k_panel,
                        mime="image/png",
                        key=f"dl_{k_panel}",
                    )
                    if k_acf in st.session_state["aud_charts_png"]:
                        st.image(st.session_state["aud_charts_png"][k_acf], width="stretch")
                        st.download_button(
                            f"⬇️ Descargar PNG — ACF/PACF {sname}",
                            data=st.session_state["aud_charts_png"][k_acf],
                            file_name=k_acf,
                            mime="image/png",
                            key=f"dl_{k_acf}",
                        )


# ===========================================================================
# TAB 2: BLOQUE 2 — COINTEGRACIÓN Y REGRESIÓN ESPURIA (PARES I(1))
# ===========================================================================
with tab_b2:
    st.subheader("Bloque 2 · Regresión Espuria (R² > DW) y Cointegración de Engle-Granger")
    c_b2h1, c_b2h2, _ = st.columns([1, 1, 3])
    with c_b2h1:
        help_button("spurious_ols", "(?) Alerta R² > DW")
    with c_b2h2:
        help_button("engle_granger", "(?) Engle-Granger")

    if len(selected_series) < 2:
        st.info("Seleccioná **al menos 2 series** en el selector superior para testear pares `I(1)`.")
    else:
        c_p1, c_p2, c_p3 = st.columns([2, 2, 1.5])
        y_var = c_p1.selectbox("Variable dependiente (Y, en niveles transformados):", selected_series, index=0, key="b2_y")
        x_opts = [s for s in selected_series if s != y_var]
        x_var = c_p2.selectbox("Variable explicativa (X, en niveles transformados):", x_opts, index=0, key="b2_x")
        eg_trend = c_p3.selectbox("Tendencia Engle-Granger:", ["c", "ct"], format_func=lambda t: "Constante (c)" if t == "c" else "Constante + Tendencia (ct)")

        if st.button("▶️ Ejecutar Bloque 2 sobre el par seleccionado", type="primary", width="stretch"):
            res_pair = run_cointegration_pair(
                prepared_map[y_var].transformed,
                prepared_map[x_var].transformed,
                y_label=f"{y_var} ({prepared_map[y_var].transform_label})",
                x_label=f"{x_var} ({prepared_map[x_var].transform_label})",
                trend=eg_trend,
            )
            df_t3_new = build_table3([res_pair])
            prev_t3 = st.session_state["aud_table3"]
            if not prev_t3.empty:
                prev_t3 = prev_t3[prev_t3["Par"] != res_pair.pair_label]
            st.session_state["aud_table3"] = pd.concat([prev_t3, df_t3_new], ignore_index=True)

            k_coint = f"5_cointegracion_{y_var}_vs_{x_var}.png"
            st.session_state["aud_charts_png"][k_coint] = plot_cointegration_pair(res_pair, theme=chart_theme)

            # Tarjetas interpretativas rápidas
            kc1, kc2, kc3 = st.columns(3)
            kc1.markdown(
                f"<div class='kpi-card'><div class='kpi-label'>R² vs. Durbin-Watson</div>"
                f"<div class='kpi-value'>{res_pair.r2} / {res_pair.dw}</div>"
                f"<div class='kpi-sub'>{'<span class=\"badge-err\">⚠️ ALERTA: R² > DW (posible espuria)</span>' if res_pair.alert_r2_gt_dw else '<span class=\"badge-ok\">✅ R² ≤ DW</span>'}</div></div>",
                unsafe_allow_html=True,
            )
            eg_ok = (not np.isnan(res_pair.eg_pval)) and (res_pair.eg_pval < 0.05)
            kc2.markdown(
                f"<div class='kpi-card'><div class='kpi-label'>Engle-Granger p-value</div>"
                f"<div class='kpi-value'>{res_pair.eg_pval}</div>"
                f"<div class='kpi-sub'>{'<span class=\"badge-ok\">✅ Cointegradas al 5%</span>' if eg_ok else '<span class=\"badge-warn\">No se rechaza ausencia de cointegración</span>'}</div></div>",
                unsafe_allow_html=True,
            )
            kc3.markdown(
                f"<div class='kpi-card'><div class='kpi-label'>Pendiente OLS (β)</div>"
                f"<div class='kpi-value'>{res_pair.beta_slope}</div>"
                f"<div class='kpi-sub'>N = {res_pair.n_obs} obs alineadas</div></div>",
                unsafe_allow_html=True,
            )

    if not st.session_state["aud_table3"].empty:
        st.markdown("### Tabla 3 — Resultados de Cointegración y Alerta Espuria")
        st.dataframe(st.session_state["aud_table3"], width="stretch", hide_index=True)
        for k, png_b in st.session_state["aud_charts_png"].items():
            if k.startswith("5_cointegracion_"):
                st.image(png_b, width="stretch")
                st.download_button(f"⬇️ Descargar PNG — {k}", data=png_b, file_name=k, mime="image/png", key=f"dl_{k}")


# ===========================================================================
# TAB 3: BLOQUES 3 Y 4 — AUDITORÍA DE RESIDUOS (ARIMA / VAR) Y GARCH CONDICIONAL
# ===========================================================================
with tab_b34:
    st.subheader("Bloques 3 & 4 · Auditoría de Residuos (ARIMA / VAR) y Volatilidad Condicional GARCH")
    ch3_1, ch3_2, ch3_3, ch3_4, ch3_5 = st.columns(5)
    with ch3_1:
        help_button("lag_selection", "(?) AIC / BIC / HQIC")
    with ch3_2:
        help_button("ljung_box", "(?) Ljung-Box")
    with ch3_3:
        help_button("jarque_bera", "(?) Jarque-Bera")
    with ch3_4:
        help_button("arch_lm", "(?) ARCH-LM")
    with ch3_5:
        help_button("garch", "(?) GARCH / Asimetría")

    c_m1, c_m2, c_m3, c_m4 = st.columns([1.4, 1.8, 1.3, 1.5])
    model_family = c_m1.radio("Modelo de prueba:", ["ARIMA univariado", "VAR multivariado"], index=0)
    input_stage = c_m2.selectbox(
        "Serie de entrada al modelo:",
        ["Diferenciada (Δ)", "Transformada (ln / Nivel)", "Brecha Filtro HP", "Brecha Filtro Hamilton"],
        help="Permite pasar la auditoría sobre la serie diferenciada, en niveles transformados o sobre las brechas filtradas.",
    )
    lag_criterion = c_m3.selectbox("Criterio de rezagos:", ["BIC", "AIC", "HQIC"])
    asym_variant = c_m4.selectbox("Variante asimétrica Bloque 4:", ["GJR-GARCH", "EGARCH"])

    c_x1, c_x2, c_x3 = st.columns([2, 1.5, 1.5])
    if model_family == "ARIMA univariado":
        target_arima = c_x1.selectbox("Serie objetivo para ARIMA:", selected_series)
        arima_q = c_x2.number_input("Orden MA (q):", min_value=0, max_value=3, value=0, step=1)
        force_garch = c_x3.checkbox("Forzar Bloque 4 (GARCH) aunque ARCH-LM p ≥ 0.05", value=False)
    else:
        var_series = c_x1.multiselect("Series para el VAR (mínimo 2):", selected_series, default=selected_series[: min(3, len(selected_series))])
        force_garch = c_x3.checkbox("Forzar Bloque 4 (GARCH) aunque ARCH-LM p ≥ 0.05", value=False)

    def _pick_stage_series(prep: PreparedSeries, stage: str) -> Tuple[pd.Series, str]:
        if stage == "Diferenciada (Δ)":
            return prep.differenced, f"Δ {prep.transform_label}" if prep.diff_order > 0 else prep.transform_label
        if stage == "Brecha Filtro HP" and prep.hp_cycle is not None and len(prep.hp_cycle) > 0:
            return prep.hp_cycle, f"Brecha HP ({prep.transform_label})"
        if stage == "Brecha Filtro Hamilton" and prep.hamilton_cycle is not None and len(prep.hamilton_cycle) > 0:
            return prep.hamilton_cycle, f"Brecha Hamilton ({prep.transform_label})"
        return prep.transformed, prep.transform_label

    if st.button("▶️ Ejecutar Bloques 3 y 4 (Auditoría de Residuos + GARCH)", type="primary", width="stretch"):
        audit_pairs: List[Tuple[ResidualAuditResult, GarchFitResult]] = []
        charts_out = dict(st.session_state["aud_charts_png"])

        if model_family == "ARIMA univariado":
            prep = prepared_map[target_arima]
            s_in, lbl_in = _pick_stage_series(prep, input_stage)
            if len(s_in) < 15:
                st.error(f"La serie `{target_arima}` ({lbl_in}) tiene muy pocas observaciones ({len(s_in)}) para ARIMA.")
            else:
                aud = run_arima_audit(
                    s_in,
                    series_label=f"{target_arima} [{lbl_in}]",
                    freq=prep.freq,
                    d=0,
                    q=int(arima_q),
                    criterion=lag_criterion,
                )
                gch = run_garch_conditional(aud, asym_variant=asym_variant, force_run=force_garch)
                audit_pairs.append((aud, gch))
        else:
            if len(var_series) < 2:
                st.error("Seleccioná al menos 2 series para ajustar un VAR.")
            else:
                cols_dict = {}
                freq_var = prepared_map[var_series[0]].freq
                for vs in var_series:
                    s_v, _ = _pick_stage_series(prepared_map[vs], input_stage)
                    cols_dict[vs] = s_v
                df_var_in = pd.DataFrame(cols_dict).dropna()
                if len(df_var_in) < 20:
                    st.error(f"Muestra alineada muy corta ({len(df_var_in)} obs) para estimar un VAR.")
                else:
                    aud_list = run_var_audit(df_var_in, freq=freq_var, criterion=lag_criterion)
                    for aud in aud_list:
                        gch = run_garch_conditional(aud, asym_variant=asym_variant, force_run=force_garch)
                        audit_pairs.append((aud, gch))

        if audit_pairs:
            df_t2_new = build_table2(audit_pairs)
            prev_t2 = st.session_state["aud_table2"]
            if not prev_t2.empty:
                new_models = set(df_t2_new["Modelo"].tolist())
                prev_t2 = prev_t2[~prev_t2["Modelo"].isin(new_models)]
            st.session_state["aud_table2"] = pd.concat([prev_t2, df_t2_new], ignore_index=True)

            # Guardar gráficos obligatorios (2: ACF/PACF residuos, 3: Normalidad/QQ, 4: Residuos² / GARCH)
            for aud, gch in audit_pairs:
                slug = aud.model_label.replace(" ", "_").replace("—", "").replace("[", "").replace("]", "").replace(":", "").replace("/", "_")
                charts_out[f"2_acf_pacf_resid_{slug}.png"] = plot_acf_pacf(
                    aud.residuals,
                    title=f"ACF / PACF de Residuos — {aud.model_label}",
                    freq=aud.freq,
                    theme=chart_theme,
                )
                charts_out[f"3_normalidad_{slug}.png"] = plot_residual_normality(aud, theme=chart_theme)
                charts_out[f"4_volatilidad_garch_{slug}.png"] = plot_volatility_and_garch(aud, garch=gch, theme=chart_theme)

            st.session_state["aud_charts_png"] = charts_out
            st.session_state["aud_last_pairs"] = audit_pairs

    if not st.session_state["aud_table2"].empty:
        st.markdown("### Tabla 2 — Auditoría de Residuos y GARCH Condicional")
        st.dataframe(st.session_state["aud_table2"], width="stretch", hide_index=True)

    last_pairs = st.session_state.get("aud_last_pairs", [])
    for aud, gch in last_pairs:
        with st.expander(f"🔎 Detalle y Gráficos — {aud.model_label}", expanded=True):
            c_l1, c_l2 = st.columns([1.2, 2.8])
            with c_l1:
                st.markdown("**Selección de rezagos (AIC / BIC / HQIC):**")
                st.dataframe(aud.lag_table, width="stretch", hide_index=True)
                if gch.executed:
                    st.success(f"**Bloque 4 ejecutado:** {gch.reason}")
                    st.caption(
                        f"GARCH(1,1): α={gch.garch_alpha}, β={gch.garch_beta}, α+β={gch.garch_sum} · "
                        f"{gch.asym_variant} γ={gch.asym_param} · "
                        f"Post-GARCH LB p={gch.post_lb_pval}, ARCH p={gch.post_arch_pval}"
                    )
                else:
                    st.info(f"**Bloque 4 omitido:** {gch.reason}")
            with c_l2:
                slug = aud.model_label.replace(" ", "_").replace("—", "").replace("[", "").replace("]", "").replace(":", "").replace("/", "_")
                for gk, gtitle in [
                    (f"2_acf_pacf_resid_{slug}.png", "ACF / PACF Residuos"),
                    (f"3_normalidad_{slug}.png", "Histograma + Q-Q Plot"),
                    (f"4_volatilidad_garch_{slug}.png", "Residuos² y Volatilidad Condicional"),
                ]:
                    if gk in st.session_state["aud_charts_png"]:
                        st.image(st.session_state["aud_charts_png"][gk], width="stretch")
                        st.download_button(
                            f"⬇️ PNG — {gtitle}",
                            data=st.session_state["aud_charts_png"][gk],
                            file_name=gk,
                            mime="image/png",
                            key=f"dl_{gk}",
                        )


# ===========================================================================
# TAB 4: EXPORTACIÓN CENTRALIZADA (EXCEL, CSV, PDF Y ZIP PNG)
# ===========================================================================
with tab_exp:
    st.subheader("📦 Exportación de Resultados (Excel, CSV, PDF y Gráficos PNG)")
    t1 = st.session_state["aud_table1"]
    t2 = st.session_state["aud_table2"]
    t3 = st.session_state["aud_table3"]
    ch_map = st.session_state["aud_charts_png"]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Filas Tabla 1 (Estacionariedad)", len(t1))
    k2.metric("Filas Tabla 2 (Residuos/GARCH)", len(t2))
    k3.metric("Filas Tabla 3 (Cointegración)", len(t3))
    k4.metric("Gráficos PNG generados", len(ch_map))

    c_e1, c_e2, c_e3 = st.columns(3)
    excel_bytes = export_excel_workbook(t1, t2, t3, prepared_map=st.session_state["aud_prepared_map"], meta_info=st.session_state["aud_last_meta"])
    c_e1.download_button(
        "📊 Descargar Excel Completo (.xlsx)",
        data=excel_bytes,
        file_name="pampa_macro_auditor_reporte.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        width="stretch",
    )

    pdf_bytes = export_pdf_report(t1, t2, t3, charts_png=ch_map, meta_info=st.session_state["aud_last_meta"])
    c_e2.download_button(
        "📄 Descargar Reporte PDF (.pdf)",
        data=pdf_bytes,
        file_name="pampa_macro_auditor_reporte.pdf",
        mime="application/pdf",
        width="stretch",
    )

    if ch_map:
        zip_bytes = export_png_zip(ch_map)
        c_e3.download_button(
            "🖼️ Descargar Todos los PNG (.zip)",
            data=zip_bytes,
            file_name="pampa_macro_auditor_graficos_png.zip",
            mime="application/zip",
            width="stretch",
        )
    else:
        c_e3.info("Corré al menos un bloque para habilitar el ZIP de PNGs.")

    st.markdown("#### Descargas CSV individuales")
    cc1, cc2, cc3 = st.columns(3)
    cc1.download_button("⬇️ Tabla 1 (.csv)", data=t1.to_csv(index=False).encode("utf-8"), file_name="tabla1_estacionariedad.csv", mime="text/csv", width="stretch")
    cc2.download_button("⬇️ Tabla 2 (.csv)", data=t2.to_csv(index=False).encode("utf-8"), file_name="tabla2_auditoria_residuos.csv", mime="text/csv", width="stretch")
    cc3.download_button("⬇️ Tabla 3 (.csv)", data=t3.to_csv(index=False).encode("utf-8"), file_name="tabla3_cointegracion.csv", mime="text/csv", width="stretch")
