"""
==============================================================================
PAMPA-MACROLAB v3.0 — ARQUITECTURA MODULAR DE PROYECCIÓN MACROECONÓMICA COMPARADA
Horizonte Prospectivo Central: 2026Q4 – 2028Q4 (Ancla Histórica: 2026Q3)
Escuelas: 1) QPM-AR | 2) SOE-Multi Agro/Minería | 3) TANK-AR | 4) HANK-Lite | 5) PK-SFC
==============================================================================
"""

import io
import json
import os
import time
from datetime import datetime
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.stats import gaussian_kde
import streamlit as st

from core import (
    CANONICAL_SHOCK_CHANNELS,
    DEFAULT_PARAMS,
    KEY_OUTPUT_SPECS,
    PARAMETER_CATALOG,
    PARAM_SPEC_MAP,
    REGIME_PRESETS,
    SCENARIOS_2026Q4_2028Q4,
    STEADY_STATE_DEFAULTS,
    BaseDSGEModel,
    compute_irf,
    compute_prior_curve_grid,
    run_bayesian_map_and_mcmc,
    run_comparative_forecasts,
    run_kalman_filter,
    run_school_tournament,
    run_suite_diagnostics,
)
from data import (
    MASTER_COLUMNS,
    NUMERIC_OBS_COLUMNS,
    OBS_LABELS,
    OBS_SHORT_LABELS,
    OBS_UNITS,
    generate_master_dataset_ar,
    load_or_create_master_dataset,
    normalize_uploaded_dataset,
)
from models import FIVE_SCHOOLS_LIST, MODEL_REGISTRY_V3

# ------------------------------------------------------------------------------
# 1. CONFIGURACIÓN DE PÁGINA Y RUTAS DE PERSISTENCIA (AISLADAS DE LEGACY v2.1)
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="PAMPA-MacroLab v3.0 | Proyección Macroeconómica Comparada AR",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

WORKSPACE_DIR = "workspace_dsge_ar"
DATA_MASTER_PATH = os.path.join("data", "dataset_maestro_ar.csv")
STATE_V3_FILE = os.path.join(WORKSPACE_DIR, "estado_v3_macrolab.json")
BAYES_V3_FILE = os.path.join(WORKSPACE_DIR, "estimacion_bayesiana_v3.json")
SNAPSHOTS_V3_DIR = os.path.join(WORKSPACE_DIR, "escenarios_v3")

os.makedirs(WORKSPACE_DIR, exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs(SNAPSHOTS_V3_DIR, exist_ok=True)

st.markdown(
    """
    <style>
    .main { background-color: #f8fafc; }
    .stMetric { background-color: #ffffff; border: 1px solid #e2e8f0; padding: 11px 14px; border-radius: 10px; }
    .badge-ok { background-color: #dcfce7; color: #166534; padding: 4px 10px; border-radius: 14px; font-size: 0.82rem; font-weight: 600; display: inline-block; }
    .badge-warn { background-color: #fef9c3; color: #854d0e; padding: 4px 10px; border-radius: 14px; font-size: 0.82rem; font-weight: 600; display: inline-block; }
    .badge-fail { background-color: #fee2e2; color: #991b1b; padding: 4px 10px; border-radius: 14px; font-size: 0.82rem; font-weight: 600; display: inline-block; }
    .diag-card { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; }
    .scenario-banner { background-color: #ffffff; border-left: 5px solid #2563eb; padding: 14px 18px; border-radius: 8px; border: 1px solid #e2e8f0; margin-bottom: 12px; }
    .school-pill { padding: 3px 9px; border-radius: 12px; color: #ffffff; font-size: 0.78rem; font-weight: 600; margin-right: 5px; display: inline-block; }
    </style>
    """,
    unsafe_allow_html=True,
)


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


# ------------------------------------------------------------------------------
# 2. GESTIÓN DE ESTADO EN SESIÓN Y PERSISTENCIA
# ------------------------------------------------------------------------------
def generate_default_priors_df() -> pd.DataFrame:
    return pd.DataFrame([
        {
            "estimar": bool(p.estimate_default),
            "codigo": p.code,
            "nombre": p.name,
            "bloque": p.block,
            "distribucion": p.prior_dist,
            "media_prior": float(p.prior_mean),
            "std_prior": float(p.prior_std),
            "minimo": float(p.min_val),
            "maximo": float(p.max_val),
        }
        for p in PARAMETER_CATALOG
    ])


def _sanitize_params_and_priors(
    raw_params: Dict[str, float], saved_priors_records: List[Dict]
) -> Tuple[Dict[str, float], pd.DataFrame]:
    merged_p = {**DEFAULT_PARAMS, **(raw_params or {})}
    for ps in PARAMETER_CATALOG:
        merged_p[ps.code] = float(np.clip(merged_p.get(ps.code, ps.default), ps.min_val, ps.max_val))

    default_df = generate_default_priors_df()
    if not saved_priors_records:
        return merged_p, default_df
    saved_map = {str(r.get("codigo")): r for r in saved_priors_records if "codigo" in r}
    rows = []
    for _, base_r in default_df.iterrows():
        code = str(base_r["codigo"])
        if code in saved_map:
            sr = saved_map[code]
            mn_v, mx_v = float(base_r["minimo"]), float(base_r["maximo"])
            rows.append({
                "estimar": bool(sr.get("estimar", base_r["estimar"])),
                "codigo": code,
                "nombre": str(base_r["nombre"]),
                "bloque": str(base_r["bloque"]),
                "distribucion": str(sr.get("distribucion", base_r["distribucion"])),
                "media_prior": float(np.clip(float(sr.get("media_prior", base_r["media_prior"])), mn_v, mx_v)),
                "std_prior": max(0.01, float(sr.get("std_prior", base_r["std_prior"]))),
                "minimo": mn_v,
                "maximo": mx_v,
            })
        else:
            rows.append(base_r.to_dict())
    return merged_p, pd.DataFrame(rows)


def save_v3_state() -> None:
    payload = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "selected_schools": st.session_state.get("selected_schools", [m.code for m in FIVE_SCHOOLS_LIST]),
        "active_scenario": st.session_state.get("active_scenario", "salida_cepo"),
        "params": st.session_state.get("params", DEFAULT_PARAMS.copy()),
        "steady_state": st.session_state.get("steady_state", STEADY_STATE_DEFAULTS.copy()),
        "priors_config": (
            st.session_state["df_priors"].to_dict(orient="records")
            if "df_priors" in st.session_state
            else generate_default_priors_df().to_dict(orient="records")
        ),
    }
    with open(STATE_V3_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    if "df_hist" in st.session_state:
        st.session_state["df_hist"].to_csv(DATA_MASTER_PATH, index=False, encoding="utf-8")
    if st.session_state.get("bayes_results_v3") is not None:
        with open(BAYES_V3_FILE, "w", encoding="utf-8") as f:
            json.dump(st.session_state["bayes_results_v3"], f, indent=2, ensure_ascii=False)


def init_v3_state() -> None:
    default_school_codes = [m.code for m in FIVE_SCHOOLS_LIST]
    default_priors = generate_default_priors_df()

    if os.path.exists(STATE_V3_FILE):
        try:
            with open(STATE_V3_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            st.session_state["selected_schools"] = [
                c for c in saved.get("selected_schools", default_school_codes) if c in MODEL_REGISTRY_V3
            ] or default_school_codes
            st.session_state["active_scenario"] = (
                saved.get("active_scenario", "salida_cepo")
                if saved.get("active_scenario") in SCENARIOS_2026Q4_2028Q4
                else "salida_cepo"
            )
            clean_p, clean_priors = _sanitize_params_and_priors(
                saved.get("params", {}), saved.get("priors_config", [])
            )
            st.session_state["params"] = clean_p
            st.session_state["steady_state"] = {**STEADY_STATE_DEFAULTS, **saved.get("steady_state", {})}
            st.session_state["df_priors"] = clean_priors
        except Exception:
            st.session_state["selected_schools"] = default_school_codes
            st.session_state["active_scenario"] = "salida_cepo"
            st.session_state["params"] = DEFAULT_PARAMS.copy()
            st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
            st.session_state["df_priors"] = default_priors
    else:
        st.session_state["selected_schools"] = default_school_codes
        st.session_state["active_scenario"] = "salida_cepo"
        st.session_state["params"] = DEFAULT_PARAMS.copy()
        st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
        st.session_state["df_priors"] = default_priors

    st.session_state["df_hist"] = load_or_create_master_dataset(DATA_MASTER_PATH)

    if os.path.exists(BAYES_V3_FILE):
        try:
            with open(BAYES_V3_FILE, "r", encoding="utf-8") as f:
                st.session_state["bayes_results_v3"] = json.load(f)
        except Exception:
            st.session_state["bayes_results_v3"] = None
    else:
        st.session_state["bayes_results_v3"] = None


def build_master_excel_bytes() -> Tuple[bytes, str, str]:
    df_h = st.session_state["df_hist"]
    df_p = pd.DataFrame([
        {
            "codigo_parametro": p.code,
            "bloque": p.block,
            "nombre": p.name,
            "valor_actual": st.session_state["params"][p.code],
            "minimo": p.min_val,
            "maximo": p.max_val,
        }
        for p in PARAMETER_CATALOG
    ])
    df_ss = pd.DataFrame([
        {"codigo_ancla": k, "valor_actual": v} for k, v in st.session_state["steady_state"].items()
    ])
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_h.to_excel(writer, sheet_name="Dataset_Maestro_15Var", index=False)
            df_p.to_excel(writer, sheet_name="Parametros_Estructurales", index=False)
            df_ss.to_excel(writer, sheet_name="Estado_Estacionario", index=False)
            st.session_state["df_priors"].to_excel(writer, sheet_name="Priors_Bayesianos", index=False)
        return (
            buf.getvalue(),
            "dataset_maestro_pampa_macrolab_v3.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception:
        return df_h.to_csv(index=False).encode("utf-8"), "dataset_maestro_ar.csv", "text/csv"


if "params" not in st.session_state:
    init_v3_state()


# ------------------------------------------------------------------------------
# 3. BARRA LATERAL: CONTROL DE ESCUELAS, ESCENARIO ACTIVO Y CALIBRACIÓN RÁPIDA
# ------------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏛️ PAMPA-MacroLab v3.0")
    st.caption("Proyección Macroeconómica Comparada (2026Q4–2028Q4) | Multi-Escuela Argentina")

    all_model_codes = list(MODEL_REGISTRY_V3.keys())
    selected_codes = st.multiselect(
        "Escuelas Económicas Activas:",
        options=all_model_codes,
        default=st.session_state["selected_schools"],
        format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
        help="Por defecto incluye las 5 escuelas de SPEC_TEORICA_AR.md. Podés agregar variantes M1 (Crawl-Cepo / FTPL).",
    )
    if not selected_codes:
        selected_codes = [m.code for m in FIVE_SCHOOLS_LIST]
    if selected_codes != st.session_state["selected_schools"]:
        st.session_state["selected_schools"] = selected_codes
        save_v3_state()

    st.divider()
    st.markdown("### 🔭 Escenario Prospectivo")
    scen_keys = list(SCENARIOS_2026Q4_2028Q4.keys())
    chosen_scen_key = st.selectbox(
        "Escenario Macro 2026Q4–2028Q4:",
        options=scen_keys,
        index=scen_keys.index(st.session_state["active_scenario"]),
        format_func=lambda k: SCENARIOS_2026Q4_2028Q4[k].short_title,
    )
    if chosen_scen_key != st.session_state["active_scenario"]:
        st.session_state["active_scenario"] = chosen_scen_key
        save_v3_state()

    horizon_q = st.slider(
        "Horizonte de Proyección (Trimestres):",
        min_value=4,
        max_value=16,
        value=9,
        step=1,
        help="9 trimestres desde 2026Q3 cubre exactamente el período 2026Q4–2028Q4.",
    )

    consensus_mode = st.radio(
        "Ponderación del Consenso:",
        options=["Óptima BMA / Inv-MSE (Backtesting 2024Q1)", "Equiponderada (1/K entre escuelas)"],
        index=0,
    )

    st.divider()
    st.markdown("### ⚡ Regímenes de Parámetros")
    preset_sel = st.selectbox(
        "Calibración Estructural Rápida:",
        options=["-- Mantener actual --"] + list(REGIME_PRESETS.keys()),
    )
    if st.button("Aplicar Régimen", use_container_width=True) and preset_sel in REGIME_PRESETS:
        for kp, vp in REGIME_PRESETS[preset_sel].items():
            st.session_state["params"][kp] = float(vp)
        save_v3_state()
        st.toast(f"Régimen '{preset_sel}' aplicado.", icon="✅")
        st.rerun()

    st.divider()
    c_sb1, c_sb2 = st.columns(2)
    with c_sb1:
        if st.button("💾 Guardar", use_container_width=True):
            save_v3_state()
            st.toast("Estado v3.0 guardado.", icon="💾")
    with c_sb2:
        if st.button("🔄 Restaurar", use_container_width=True):
            st.session_state["params"] = DEFAULT_PARAMS.copy()
            st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
            st.session_state["df_hist"] = generate_master_dataset_ar()
            st.session_state["df_priors"] = generate_default_priors_df()
            st.session_state["selected_schools"] = [m.code for m in FIVE_SCHOOLS_LIST]
            st.session_state["active_scenario"] = "salida_cepo"
            save_v3_state()
            st.rerun()


# ------------------------------------------------------------------------------
# 4. EJECUCIÓN EN TIEMPO REAL DEL MOTOR MULTI-ESCUELA Y PESOS BMA
# ------------------------------------------------------------------------------
active_models: List[BaseDSGEModel] = [MODEL_REGISTRY_V3[c] for c in st.session_state["selected_schools"]]
active_scenario_obj = SCENARIOS_2026Q4_2028Q4[st.session_state["active_scenario"]]

# Torneo rápido de referencia (corte en 2024Q1) para obtener pesos empíricos BMA / Inv-MSE
tournament_ref = run_school_tournament(
    models=active_models,
    df_full=st.session_state["df_hist"],
    params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    cutoff_quarter="2024Q1",
)
bma_weights_active = (
    tournament_ref["global_weights"]
    if consensus_mode.startswith("Óptima")
    else {m.code: 1.0 / len(active_models) for m in active_models}
)

# Ajustes manuales opcionales de shocks desde session_state
custom_shocks_state: Dict[int, Dict[str, float]] = st.session_state.get("custom_scenario_shocks", {})

comp_forecast = run_comparative_forecasts(
    models=active_models,
    df_hist=st.session_state["df_hist"],
    base_params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    scenario=active_scenario_obj,
    horizon=horizon_q,
    custom_adjustments=custom_shocks_state,
    model_weights=bma_weights_active,
)

suite_diag = run_suite_diagnostics(
    models=active_models,
    params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    horizon=8,
)

# ------------------------------------------------------------------------------
# 5. CABECERA EJECUTIVA Y DIAGNÓSTICO ESPECTRAL MULTI-ESCUELA
# ------------------------------------------------------------------------------
last_q_anchor = comp_forecast["last_quarter"]
fut_quarters = comp_forecast["future_quarters"]
end_q_horizon = fut_quarters[-1]

st.title(f"🏛️ PAMPA-MacroLab v3.0 — Proyección Comparada ({fut_quarters[0]}–{end_q_horizon})")

pills_html = "".join([
    f'<span class="school-pill" style="background-color:{m.color};">{m.short_name} (N={m.n_states}, M={m.n_obs})</span>'
    for m in active_models
])
n_stab_ok = sum(1 for d in suite_diag["by_school"].values() if d["stability"]["stable"])
n_stress_ok = sum(1 for d in suite_diag["by_school"].values() if d["stress"]["all_passed"])
stab_cls = "badge-ok" if n_stab_ok == len(active_models) else "badge-warn"
stress_cls = "badge-ok" if n_stress_ok == len(active_models) else "badge-warn"
st.markdown(
    f'<div style="margin-bottom:10px;">'
    f'<span class="{stab_cls}">Estabilidad BK / Lyapunov: {n_stab_ok}/{len(active_models)} escuelas</span> &nbsp; '
    f'<span class="{stress_cls}">Stress-Testing 3/3: {n_stress_ok}/{len(active_models)} escuelas</span> &nbsp; '
    f'{pills_html}</div>',
    unsafe_allow_html=True,
)

last_hist_row = st.session_state["df_hist"].iloc[-1]
cons_df = comp_forecast["consensus_mean"]

kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
if cons_df is not None and len(cons_df) >= 1:
    q_end_27 = "2027Q4" if "2027Q4" in cons_df.index else cons_df.index[min(4, len(cons_df) - 1)]
    q_end_28 = "2028Q4" if "2028Q4" in cons_df.index else cons_df.index[-1]
    kpi1.metric(
        f"Ancla Observada ({last_q_anchor})",
        f"PIB {last_hist_row['pib_total']:.1f}% | IPC {last_hist_row['ipc_total']:.1f}%",
        delta=f"TCR {last_hist_row['tcr']:.1f} | Brecha {last_hist_row['brecha_ccl']:.1f}%",
        delta_color="off",
    )
    kpi2.metric(
        f"Consenso PIB ({q_end_27} → {q_end_28})",
        f"{cons_df.loc[q_end_27, 'pib_total']:.2f}% → {cons_df.loc[q_end_28, 'pib_total']:.2f}%",
        delta=f"{cons_df.loc[q_end_28, 'pib_total'] - last_hist_row['pib_total']:+.2f} pp vs {last_q_anchor}",
    )
    kpi3.metric(
        f"Consenso IPC ({q_end_27} → {q_end_28})",
        f"{cons_df.loc[q_end_27, 'ipc_total']:.1f}% → {cons_df.loc[q_end_28, 'ipc_total']:.1f}%",
        delta=f"{cons_df.loc[q_end_28, 'ipc_total'] - last_hist_row['ipc_total']:+.1f} pp vs {last_q_anchor}",
        delta_color="inverse",
    )
    kpi4.metric(
        f"TCR & Brecha CCL ({q_end_28})",
        f"TCR {cons_df.loc[q_end_28, 'tcr']:.1f}",
        delta=f"Brecha CCL: {cons_df.loc[q_end_28, 'brecha_ccl']:.1f}%",
        delta_color="off",
    )
    kpi5.metric(
        f"EMBI & Reservas ({q_end_28})",
        f"{cons_df.loc[q_end_28, 'embi']:.0f} pb",
        delta=f"ΔRIN: {cons_df.loc[q_end_28, 'reservas_netas_var']:+.2f} USD MM/trim",
        delta_color="off",
    )

# ------------------------------------------------------------------------------
# 6. NAVEGACIÓN PRINCIPAL EN 8 PESTAÑAS MODULARES
# ------------------------------------------------------------------------------
tabs = st.tabs([
    f"🔭 1. Proyecciones Comparadas ({fut_quarters[0]}–{end_q_horizon})",
    "⚡ 2. Impulso-Respuesta (IRFs Multi-Escuela)",
    "🎛️ 3. Calibración y Dataset Maestro (15 Series)",
    "🔍 4. Filtro de Kalman Adaptativo",
    "🧬 5. Estimación Bayesiana (MAP & MCMC)",
    "🏆 6. Torneo de Modelos y Combinación BMA",
    "🛡️ 7. Diagnóstico y Confiabilidad Teórica",
    "📘 8. Especificación Matemática v3.0",
])

# ==============================================================================
# PESTAÑA 1: TABLERO DE PROYECCIONES FUTURAS COMPARADAS (2026Q4 - 2028Q4)
# ==============================================================================
with tabs[0]:
    st.markdown(
        f"""
        <div class="scenario-banner" style="border-left-color: {active_scenario_obj.badge_color};">
            <div style="font-weight:700; font-size:1.05rem; color:#0f172a;">{active_scenario_obj.title}</div>
            <div style="color:#334155; font-size:0.92rem; margin-top:4px;">{active_scenario_obj.narrative}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Botonera rápida de escenarios principales + editor de shocks finos
    sc_btn_cols = st.columns(len(SCENARIOS_2026Q4_2028Q4))
    for idx_sc, (sc_k, sc_v) in enumerate(SCENARIOS_2026Q4_2028Q4.items()):
        is_curr = sc_k == st.session_state["active_scenario"]
        if sc_btn_cols[idx_sc].button(
            f"{'● ' if is_curr else ''}{sc_v.short_title}",
            key=f"btn_scen_{sc_k}",
            type="primary" if is_curr else "secondary",
            use_container_width=True,
        ):
            st.session_state["active_scenario"] = sc_k
            st.session_state["custom_scenario_shocks"] = {}
            save_v3_state()
            st.rerun()

    with st.expander("🛠️ Personalizar Impulsos Condicionales Adicionales (2026Q4 – 2027Q3) sobre el Escenario Activo"):
        st.caption(
            "Añade deltas personalizados sobre los canales estructurales en los primeros 4 trimestres de proyección "
            "(`T+1=2026Q4` a `T+4=2027Q3`). Los valores base del escenario seleccionado ya están activos."
        )
        adj_cols = st.columns(5)
        new_custom: Dict[int, Dict[str, float]] = {0: {}, 1: {}}
        for idx_ch, (ch_code, ch_label) in enumerate(CANONICAL_SHOCK_CHANNELS[:5]):
            base_q1 = active_scenario_obj.quarterly_shocks.get(0, {}).get(ch_code, 0.0)
            base_q2 = active_scenario_obj.quarterly_shocks.get(1, {}).get(ch_code, 0.0)
            with adj_cols[idx_ch]:
                st.markdown(f"**`{ch_code}`** *(Base Q4: {base_q1:+.1f})*")
                d0 = st.number_input(
                    f"Δ {fut_quarters[0]}", -12.0, 12.0,
                    float(custom_shocks_state.get(0, {}).get(ch_code, 0.0)),
                    0.25, key=f"adj0_{ch_code}_{st.session_state['active_scenario']}",
                    help=ch_label,
                )
                d1 = st.number_input(
                    f"Δ {fut_quarters[1] if len(fut_quarters)>1 else 'T+2'}", -12.0, 12.0,
                    float(custom_shocks_state.get(1, {}).get(ch_code, 0.0)),
                    0.25, key=f"adj1_{ch_code}_{st.session_state['active_scenario']}",
                )
                if abs(d0) > 1e-6:
                    new_custom[0][ch_code] = d0
                if abs(d1) > 1e-6:
                    new_custom[1][ch_code] = d1
        if new_custom != custom_shocks_state:
            st.session_state["custom_scenario_shocks"] = new_custom
            st.rerun()

    # Controles del Visor Comparativo Principal
    ctl1, ctl2, ctl3 = st.columns([1.4, 1.2, 1.1])
    with ctl1:
        focus_var = st.selectbox(
            "Variable Macroeconómica a Inspeccionar en Detalle:",
            options=NUMERIC_OBS_COLUMNS,
            index=NUMERIC_OBS_COLUMNS.index("ipc_total"),
            format_func=lambda c: OBS_LABELS[c],
        )
    with ctl2:
        fanchart_source = st.selectbox(
            "Bandas de Incertidumbre (Fan Chart 50% / 75% / 90%):",
            options=["CONSENSO_BMA", "NINGUNA"] + list(comp_forecast["schools"].keys()),
            format_func=lambda k: (
                "Consenso Combinado Multi-Escuela (Varianza Intra + Inter)"
                if k == "CONSENSO_BMA"
                else ("Ocultar Bandas" if k == "NINGUNA" else comp_forecast["schools"][k]["model"].short_name)
            ),
        )
    with ctl3:
        hist_tail = st.slider("Trimestres Históricos Visibles:", 6, len(st.session_state["df_hist"]), 12, 1)

    # Construcción del Gráfico Principal Superpuesto: Historia + 5 Escuelas + Consenso + Fan Chart
    df_h_sub = st.session_state["df_hist"].iloc[-hist_tail:]
    q_hist_list = [str(q) for q in df_h_sub["trimestre"].tolist()]
    y_hist_vals = df_h_sub[focus_var].to_numpy(dtype=float)
    q_full_axis = q_hist_list + fut_quarters
    q_conn = [q_hist_list[-1]] + fut_quarters
    last_val = float(y_hist_vals[-1])

    fig_comp = go.Figure()

    # 1) Serie Histórica Observada (fija orden cronológico del eje X)
    fig_comp.add_trace(
        go.Scatter(
            x=q_hist_list,
            y=y_hist_vals,
            mode="lines+markers",
            name="Historia Observada (hasta 2026Q3)",
            line=dict(color="#0f172a", width=3.2),
            marker=dict(size=6),
        )
    )

    # 2) Bandas Fan Chart seleccionadas
    if fanchart_source != "NINGUNA" and cons_df is not None:
        if fanchart_source == "CONSENSO_BMA":
            fan_mean = np.concatenate([[last_val], cons_df[focus_var].to_numpy(dtype=float)])
            fan_std = np.concatenate([[0.0], comp_forecast["consensus_std"][focus_var].to_numpy(dtype=float)])
            base_hex = "#334155"
        else:
            sc_fc = comp_forecast["schools"][fanchart_source]["forecast"]
            fan_mean = np.concatenate([[last_val], sc_fc["df_mean_all"][focus_var].to_numpy(dtype=float)])
            fan_std = np.concatenate([[0.0], sc_fc["df_std_all"][focus_var].to_numpy(dtype=float)])
            base_hex = comp_forecast["schools"][fanchart_source]["model"].color

        for z_m, alpha_v, lbl_ic in [(1.645, 0.11, "IC 90%"), (1.150, 0.18, "IC 75%"), (0.674, 0.26, "IC 50%")]:
            up_b = fan_mean + z_m * fan_std
            lo_b = fan_mean - z_m * fan_std
            fig_comp.add_trace(
                go.Scatter(
                    x=q_conn + q_conn[::-1],
                    y=np.concatenate([up_b, lo_b[::-1]]),
                    fill="toself",
                    fillcolor=hex_to_rgba(base_hex, alpha_v),
                    line=dict(color="rgba(0,0,0,0)"),
                    name=lbl_ic,
                    hoverinfo="skip",
                )
            )

    # 3) Trayectorias Proyectadas de cada Escuela Económica
    for s_code, s_bundle in comp_forecast["schools"].items():
        mdl: BaseDSGEModel = s_bundle["model"]
        fc_dict = s_bundle["forecast"]
        y_proj = np.concatenate([[last_val], fc_dict["df_mean_all"][focus_var].to_numpy(dtype=float)])
        is_nat = fc_dict["is_native_map"].get(focus_var, True)
        fig_comp.add_trace(
            go.Scatter(
                x=q_conn,
                y=y_proj,
                mode="lines+markers",
                name=f"{mdl.short_name}" + ("" if is_nat else " [satélite]"),
                line=dict(color=mdl.color, width=2.6, dash="solid" if is_nat else "dot"),
                marker=dict(size=6),
            )
        )

    # 4) Pronóstico Combinado BMA / Consenso
    if cons_df is not None:
        y_cons = np.concatenate([[last_val], cons_df[focus_var].to_numpy(dtype=float)])
        fig_comp.add_trace(
            go.Scatter(
                x=q_conn,
                y=y_cons,
                mode="lines+markers",
                name="⭐ Consenso Ponderado BMA",
                line=dict(color="#111827", width=3.6, dash="dash"),
                marker=dict(size=7, symbol="diamond"),
            )
        )

    fig_comp.add_shape(
        type="line", x0=last_q_anchor, x1=last_q_anchor, y0=0, y1=1, yref="paper",
        line=dict(color="#64748b", width=1.8, dash="dot"),
    )
    fig_comp.add_annotation(
        x=last_q_anchor, y=1.03, yref="paper", text=f"Ancla {last_q_anchor} → Proyección",
        showarrow=False, font=dict(color="#475569", size=11),
    )
    fig_comp.update_layout(
        height=460,
        title=f"Proyección Comparada ({fut_quarters[0]}–{end_q_horizon}): {OBS_LABELS[focus_var]} [{OBS_UNITS[focus_var]}]",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=q_full_axis),
        legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
        margin=dict(l=30, r=25, t=80, b=30),
    )
    st.plotly_chart(fig_comp, use_container_width=True)

    # Panel Multipantalla Sincronizado 2x3 (6 Variables Estratégicas Argentinas)
    st.markdown(f"#### 📊 Panorama Multipantalla de Escuelas ({fut_quarters[0]}–{end_q_horizon})")
    panel_vars = ["pib_total", "ipc_total", "tcr", "brecha_ccl", "salario_real", "reservas_netas_var"]
    fig_grid = make_subplots(
        rows=2,
        cols=3,
        subplot_titles=[OBS_SHORT_LABELS[v] for v in panel_vars],
        vertical_spacing=0.14,
        horizontal_spacing=0.06,
    )
    q_short_hist = [str(q) for q in st.session_state["df_hist"]["trimestre"].iloc[-6:].tolist()]
    q_grid_axis = q_short_hist + fut_quarters
    q_grid_conn = [q_short_hist[-1]] + fut_quarters

    for idx_pv, pv_col in enumerate(panel_vars):
        r_i, c_i = (idx_pv // 3) + 1, (idx_pv % 3) + 1
        h_vals = st.session_state["df_hist"][pv_col].iloc[-6:].to_numpy(dtype=float)
        fig_grid.add_trace(
            go.Scatter(
                x=q_short_hist, y=h_vals, mode="lines", name="Historia",
                line=dict(color="#0f172a", width=2.4), showlegend=(idx_pv == 0),
            ),
            row=r_i, col=c_i,
        )
        for s_code, s_bundle in comp_forecast["schools"].items():
            mdl = s_bundle["model"]
            p_vals = np.concatenate([[h_vals[-1]], s_bundle["forecast"]["df_mean_all"][pv_col].to_numpy(dtype=float)])
            fig_grid.add_trace(
                go.Scatter(
                    x=q_grid_conn, y=p_vals, mode="lines", name=mdl.short_name,
                    line=dict(color=mdl.color, width=2.1), showlegend=(idx_pv == 0),
                ),
                row=r_i, col=c_i,
            )
        if cons_df is not None:
            c_vals = np.concatenate([[h_vals[-1]], cons_df[pv_col].to_numpy(dtype=float)])
            fig_grid.add_trace(
                go.Scatter(
                    x=q_grid_conn, y=c_vals, mode="lines", name="Consenso BMA",
                    line=dict(color="#111827", width=2.6, dash="dash"), showlegend=(idx_pv == 0),
                ),
                row=r_i, col=c_i,
            )
        fig_grid.update_xaxes(categoryorder="array", categoryarray=q_grid_axis, row=r_i, col=c_i)

    fig_grid.update_layout(
        height=540,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
        margin=dict(l=25, r=25, t=65, b=25),
    )
    st.plotly_chart(fig_grid, use_container_width=True)

    # Cuadro Ejecutivo Comparativo por Escuela + Exportación
    st.markdown(f"#### 📋 Matriz Comparativa Trimestral para `{OBS_SHORT_LABELS[focus_var]}` y Resumen Anual 2027–2028")
    comp_rows = []
    for s_code, s_bundle in comp_forecast["schools"].items():
        mdl = s_bundle["model"]
        df_m = s_bundle["forecast"]["df_mean_all"]
        row_d = {
            "Escuela / Modelo": mdl.short_name,
            "Peso BMA (%)": round(100.0 * comp_forecast["weights"].get(s_code, 0.0), 1),
            f"Ancla {last_q_anchor}": round(last_val, 2),
        }
        for fq in fut_quarters:
            row_d[fq] = round(float(df_m.loc[fq, focus_var]), 2)
        q27 = [q for q in fut_quarters if q.startswith("2027")]
        q28 = [q for q in fut_quarters if q.startswith("2028")]
        if q27:
            row_d["Prom. 2027"] = round(float(df_m.loc[q27, focus_var].mean()), 2)
        if q28:
            row_d["Prom. 2028"] = round(float(df_m.loc[q28, focus_var].mean()), 2)
        comp_rows.append(row_d)

    if cons_df is not None:
        cons_row = {
            "Escuela / Modelo": "⭐ Consenso Combinado BMA",
            "Peso BMA (%)": 100.0,
            f"Ancla {last_q_anchor}": round(last_val, 2),
        }
        for fq in fut_quarters:
            cons_row[fq] = round(float(cons_df.loc[fq, focus_var]), 2)
        q27 = [q for q in fut_quarters if q.startswith("2027")]
        q28 = [q for q in fut_quarters if q.startswith("2028")]
        if q27:
            cons_row["Prom. 2027"] = round(float(cons_df.loc[q27, focus_var].mean()), 2)
        if q28:
            cons_row["Prom. 2028"] = round(float(cons_df.loc[q28, focus_var].mean()), 2)
        comp_rows.append(cons_row)

    df_comp_table = pd.DataFrame(comp_rows)
    st.dataframe(df_comp_table, use_container_width=True, hide_index=True)

    # Exportar panel completo de proyecciones 2026Q4-2028Q4 de todas las escuelas
    export_records = []
    for s_code, s_bundle in comp_forecast["schools"].items():
        df_m = s_bundle["forecast"]["df_mean_all"].copy()
        df_m.insert(0, "trimestre", df_m.index)
        df_m.insert(0, "escuela", s_bundle["model"].short_name)
        df_m.insert(0, "escenario", active_scenario_obj.short_title)
        export_records.append(df_m)
    if cons_df is not None:
        df_c_exp = cons_df.copy()
        df_c_exp.insert(0, "trimestre", df_c_exp.index)
        df_c_exp.insert(0, "escuela", "Consenso_BMA")
        df_c_exp.insert(0, "escenario", active_scenario_obj.short_title)
        export_records.append(df_c_exp)

    if export_records:
        df_export_all = pd.concat(export_records, ignore_index=True)
        st.download_button(
            label=f"📥 Descargar Proyecciones Completas ({fut_quarters[0]}–{end_q_horizon}, 14 Variables x Escuelas) en CSV",
            data=df_export_all.to_csv(index=False).encode("utf-8"),
            file_name=f"proyecciones_pampa_v3_{st.session_state['active_scenario']}_{fut_quarters[0]}_{end_q_horizon}.csv",
            mime="text/csv",
        )


# ==============================================================================
# PESTAÑA 2: FUNCIONES DE IMPULSO-RESPUESTA (IRFs) COMPARADAS ENTRE ESCUELAS
# ==============================================================================
with tabs[1]:
    st.subheader("⚡ Funciones de Impulso-Respuesta (IRFs) Comparadas entre Escuelas Macroeconómicas")
    irf1, irf2, irf3 = st.columns([1.5, 1, 1])
    with irf1:
        irf_shock_code = st.selectbox(
            "Seleccionar Canal de Shock Estructural:",
            options=[c[0] for c in CANONICAL_SHOCK_CHANNELS],
            format_func=lambda c: f"{dict(CANONICAL_SHOCK_CHANNELS)[c]} ({c})",
        )
    with irf2:
        irf_mag = st.number_input("Magnitud del Impulso Inicial (t=1):", -15.0, 15.0, 2.5, 0.25)
    with irf3:
        irf_h = st.slider("Horizonte IRF (Trimestres):", 8, 32, 16, 2)

    irf_vars = ["pib_total", "ipc_total", "tcr", "salario_real", "brecha_ccl", "reservas_netas_var"]
    fig_irf = make_subplots(
        rows=2,
        cols=3,
        subplot_titles=[f"Δ {OBS_SHORT_LABELS[v]}" for v in irf_vars],
        vertical_spacing=0.14,
        horizontal_spacing=0.06,
    )
    t_irf = np.arange(1, irf_h + 1)

    for s_code, s_bundle in comp_forecast["schools"].items():
        mdl = s_bundle["model"]
        sol = s_bundle["solution"]
        Z_all, _, _ = mdl.extended_observable_matrix(st.session_state["params"], st.session_state["steady_state"])

        if irf_shock_code in mdl.shock_names:
            irf_states = compute_irf(sol, mdl.shock_index(irf_shock_code), irf_mag, irf_h)
        elif irf_shock_code == "eps_b" and "eps_q" in mdl.shock_names:
            irf_states = compute_irf(sol, mdl.shock_index("eps_q"), 0.18 * irf_mag, irf_h)
        elif irf_shock_code == "eps_agro" and "eps_y" in mdl.shock_names:
            irf_states = compute_irf(sol, mdl.shock_index("eps_y"), 0.22 * irf_mag, irf_h)
        elif irf_shock_code == "eps_res" and "eps_embi" in mdl.shock_names:
            irf_states = compute_irf(sol, mdl.shock_index("eps_embi"), -0.25 * irf_mag, irf_h)
        else:
            irf_states = np.zeros((irf_h, mdl.n_states))

        # Respuesta lineal en unidades de las 14 variables observables (desvío respecto a EE)
        irf_obs_all = irf_states @ Z_all.T
        for idx_v, v_name in enumerate(irf_vars):
            col_j = NUMERIC_OBS_COLUMNS.index(v_name)
            r_i, c_i = (idx_v // 3) + 1, (idx_v % 3) + 1
            fig_irf.add_trace(
                go.Scatter(
                    x=t_irf,
                    y=irf_obs_all[:, col_j],
                    mode="lines+markers",
                    name=mdl.short_name,
                    line=dict(color=mdl.color, width=2.5),
                    marker=dict(size=5),
                    showlegend=(idx_v == 0),
                ),
                row=r_i, col=c_i,
            )

    for idx_v in range(len(irf_vars)):
        fig_irf.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=(idx_v // 3) + 1, col=(idx_v % 3) + 1)

    fig_irf.update_layout(
        height=540,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
        margin=dict(l=25, r=25, t=65, b=25),
    )
    st.plotly_chart(fig_irf, use_container_width=True)


# ==============================================================================
# PESTAÑA 3: CALIBRACIÓN ESTRUCTURAL Y DATASET MAESTRO (15 VARIABLES, 2026Q3)
# ==============================================================================
with tabs[2]:
    st.subheader("🎛️ Calibración Multi-Escuela y Diccionario de Datos Maestro (`dataset_maestro_ar.csv`)")
    cal_c1, cal_c2 = st.columns([1.25, 1])

    with cal_c1:
        st.markdown("#### Parámetros Estructurales por Bloque")
        blocks = sorted(list(set(p.block for p in PARAMETER_CATALOG)))
        sel_block = st.selectbox("Seleccionar Bloque Económico:", options=blocks)
        b_params = [p for p in PARAMETER_CATALOG if p.block == sel_block]
        sl_cols = st.columns(2)
        changed_p = False
        for idx_p, ps in enumerate(b_params):
            with sl_cols[idx_p % 2]:
                cur_val = float(np.clip(st.session_state["params"].get(ps.code, ps.default), ps.min_val, ps.max_val))
                nv = st.slider(
                    f"{ps.name} (`{ps.code}`)",
                    float(ps.min_val),
                    float(ps.max_val),
                    cur_val,
                    float(ps.step),
                    help=ps.help_text,
                    key=f"v3_sl_{ps.code}",
                )
                if abs(nv - st.session_state["params"].get(ps.code, ps.default)) > 1e-6:
                    st.session_state["params"][ps.code] = nv
                    changed_p = True

        with st.expander("🎯 Anclas de Estado Estacionario / Equilibrio de Largo Plazo (13 Anclas)"):
            ss_meta = {
                "pib_pot_growth": ("PIB Potencial Total (%)", -2.0, 8.0, 0.1),
                "pib_prim_pot": ("PIB Potencial Agro/Minería (%)", 0.0, 10.0, 0.1),
                "pib_dom_pot": ("PIB Potencial No Transable (%)", -2.0, 8.0, 0.1),
                "pi_meta": ("Meta Inflación Anual (%)", 2.0, 80.0, 0.5),
                "pi_reg_eq": ("Inflación Regulados Equilibrio (%)", 2.0, 80.0, 0.5),
                "tcr_eq": ("Índice TCR de Equilibrio", 60.0, 180.0, 1.0),
                "brecha_eq": ("Brecha CCL Friccional (%)", 0.0, 60.0, 0.5),
                "r_neutral": ("Tasa Real Neutral (%)", -3.0, 12.0, 0.25),
                "embi_eq": ("Riesgo País Equilibrio (pb)", 150.0, 2000.0, 25.0),
                "superavit_eq": ("Superávit Primario Estructural (% PIB)", -4.0, 5.0, 0.1),
                "tot_eq": ("Términos de Intercambio Equilibrio", 60.0, 160.0, 1.0),
                "salario_real_eq": ("Crecimiento Salario Real Equilibrio (%)", -3.0, 6.0, 0.1),
                "reservas_var_eq": ("Acumulación Trim. RIN Equilibrio (USD MM)", -2.0, 5.0, 0.1),
            }
            ss_grid = st.columns(3)
            for idx_s, (ks, (lbl_s, mn_s, mx_s, stp_s)) in enumerate(ss_meta.items()):
                with ss_grid[idx_s % 3]:
                    n_ss = st.number_input(
                        lbl_s, mn_s, mx_s, float(st.session_state["steady_state"][ks]), stp_s, key=f"v3_ss_{ks}"
                    )
                    if abs(n_ss - st.session_state["steady_state"][ks]) > 1e-6:
                        st.session_state["steady_state"][ks] = n_ss
                        changed_p = True

        if changed_p:
            save_v3_state()
            st.rerun()

    with cal_c2:
        st.markdown("#### 📊 Importar / Exportar Dataset Maestro (15 Series)")
        st.info(
            f"Dataset activo: **`{len(st.session_state['df_hist'])}` trimestres** "
            f"(`{st.session_state['df_hist']['trimestre'].iloc[0]}` a `{st.session_state['df_hist']['trimestre'].iloc[-1]}`) "
            f"con **{len(MASTER_COLUMNS)} columnas** (`SPEC_TEORICA_AR.md`)."
        )
        x_bytes, x_name, x_mime = build_master_excel_bytes()
        st.download_button(
            "📥 Descargar Planilla Maestra v3.0 (.xlsx / .csv)",
            data=x_bytes, file_name=x_name, mime=x_mime, use_container_width=True,
        )
        up_file = st.file_uploader("Subir Dataset Maestro o Planilla Legacy (.csv / .xlsx):", type=["csv", "xlsx"])
        if up_file is not None:
            try:
                if up_file.name.endswith(".xlsx"):
                    xls = pd.ExcelFile(up_file)
                    sheet_h = "Dataset_Maestro_15Var" if "Dataset_Maestro_15Var" in xls.sheet_names else xls.sheet_names[0]
                    st.session_state["df_hist"] = normalize_uploaded_dataset(pd.read_excel(xls, sheet_h))
                else:
                    st.session_state["df_hist"] = normalize_uploaded_dataset(pd.read_csv(up_file))
                save_v3_state()
                st.success("✅ Dataset normalizado a las 15 series maestras y guardado.")
                st.rerun()
            except Exception as exc:
                st.error(f"Error al cargar el dataset: {exc}")

    st.divider()
    st.markdown("#### 📝 Editor Interactivo de `dataset_maestro_ar.csv` (2020Q1 – 2026Q3)")
    ed_hist = st.data_editor(
        st.session_state["df_hist"], num_rows="dynamic", use_container_width=True, key="v3_hist_editor"
    )
    if not ed_hist.equals(st.session_state["df_hist"]):
        st.session_state["df_hist"] = normalize_uploaded_dataset(ed_hist)
        save_v3_state()
        st.rerun()


# ==============================================================================
# PESTAÑA 4: FILTRO DE KALMAN ADAPTATIVO Y DESCOMPOSICIÓN HISTÓRICA (N, M, K DINÁMICOS)
# ==============================================================================
with tabs[3]:
    st.subheader("🔍 Filtro de Kalman Adaptativo en Espacio de Estados y Descomposición de Shocks")
    kf_c1, kf_c2 = st.columns([1.2, 1.3])
    with kf_c1:
        kf_school_code = st.selectbox(
            "Seleccionar Escuela Económica:",
            options=list(comp_forecast["schools"].keys()),
            format_func=lambda c: (
                f"{comp_forecast['schools'][c]['model'].short_name} "
                f"[N={comp_forecast['schools'][c]['model'].n_states}, M={comp_forecast['schools'][c]['model'].n_obs}, K={comp_forecast['schools'][c]['model'].n_shocks}]"
            ),
        )
    kf_bundle = comp_forecast["schools"][kf_school_code]
    kf_model: BaseDSGEModel = kf_bundle["model"]
    kf_res = kf_bundle["kalman"]

    with kf_c2:
        kf_state_idx = st.selectbox(
            "Variable de Estado Latente a Descomponer:",
            options=range(kf_model.n_states),
            index=min(1, kf_model.n_states - 1),
            format_func=lambda i: f"{kf_model.state_labels.get(kf_model.state_names[i], kf_model.state_names[i])} ({kf_model.state_names[i]})",
        )

    q_hist_all = [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
    decomp_mat = kf_res["hist_decomp"][:, kf_state_idx, :]
    filt_state_series = kf_res["z_filt"][:, kf_state_idx]

    shock_palette = [
        "#2563eb", "#dc2626", "#f59e0b", "#10b981", "#8b5cf6",
        "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1",
    ]
    fig_hd = go.Figure()
    for j_sh, sh_code in enumerate(kf_model.shock_names):
        fig_hd.add_trace(
            go.Bar(
                x=q_hist_all,
                y=decomp_mat[:, j_sh],
                name=kf_model.shock_labels.get(sh_code, sh_code),
                marker_color=shock_palette[j_sh % len(shock_palette)],
            )
        )
    fig_hd.add_trace(
        go.Bar(
            x=q_hist_all,
            y=decomp_mat[:, kf_model.n_shocks],
            name="Condición Inicial / Transición",
            marker_color="#cbd5e1",
        )
    )
    fig_hd.add_trace(
        go.Scatter(
            x=q_hist_all,
            y=filt_state_series,
            mode="lines+markers",
            name="Estado Filtrado Total",
            line=dict(color="#0f172a", width=3),
        )
    )
    fig_hd.update_layout(
        barmode="relative",
        height=470,
        title=f"Descomposición Histórica ({kf_model.short_name}): {kf_model.state_names[kf_state_idx]} | Log-Lik Nativa: {kf_res['log_lik']:.2f}",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=q_hist_all),
    )
    st.plotly_chart(fig_hd, use_container_width=True)


# ==============================================================================
# PESTAÑA 5: ESTIMACIÓN BAYESIANA MODULAR (MAP LAPLACE & MCMC)
# ==============================================================================
with tabs[4]:
    st.subheader("🧬 Estimación Bayesiana Multi-Escuela (MAP + Laplace MDD + Cadenas MCMC)")
    by_c1, by_c2 = st.columns([1.4, 1])

    with by_c1:
        ed_priors = st.data_editor(
            st.session_state["df_priors"],
            column_config={
                "estimar": st.column_config.CheckboxColumn("¿Estimar?", default=True),
                "codigo": st.column_config.TextColumn("Código", disabled=True),
                "nombre": st.column_config.TextColumn("Parámetro", disabled=True),
                "bloque": st.column_config.TextColumn("Bloque", disabled=True),
                "distribucion": st.column_config.SelectboxColumn(
                    "Prior", options=["Beta", "Gamma", "InvGamma", "Normal"], required=True
                ),
                "media_prior": st.column_config.NumberColumn("Media Prior", format="%.3f"),
                "std_prior": st.column_config.NumberColumn("SD Prior", format="%.3f"),
                "minimo": st.column_config.NumberColumn("Mín", format="%.2f"),
                "maximo": st.column_config.NumberColumn("Máx", format="%.2f"),
            },
            hide_index=True,
            use_container_width=True,
            height=360,
            key="v3_priors_editor",
        )
        if not ed_priors.equals(st.session_state["df_priors"]):
            st.session_state["df_priors"] = ed_priors
            save_v3_state()

    with by_c2:
        target_bayes_code = st.selectbox(
            "Escuela Objetivo a Estimar:",
            options=list(MODEL_REGISTRY_V3.keys()),
            format_func=lambda c: MODEL_REGISTRY_V3[c].name,
        )
        target_bayes_model = MODEL_REGISTRY_V3[target_bayes_code]
        bayes_mode = st.radio(
            "Modo de Inferencia:",
            options=[
                "Rápida: Moda Posterior (MAP) + Evidencia de Laplace",
                "Completa: MAP + Cadenas MCMC (Metropolis-Hastings)",
            ],
        )
        do_mcmc = bayes_mode.startswith("Completa")
        m_c1, m_c2 = st.columns(2)
        n_draws_mcmc = m_c1.number_input("Draws MCMC:", 200, 3000, 500, 100, disabled=not do_mcmc)
        jump_c = m_c2.slider("Escala Salto:", 0.15, 0.80, 0.35, 0.05, disabled=not do_mcmc)

        est_rows = st.session_state["df_priors"][st.session_state["df_priors"]["estimar"] == True]
        st.caption(
            f"Observables nativas de `{target_bayes_model.short_name}`: **`M={target_bayes_model.n_obs}`** | "
            f"Parámetros activos: **`{len(est_rows)}`**."
        )
        if st.button("🚀 Ejecutar Estimación Bayesiana", type="primary", use_container_width=True):
            if len(est_rows) == 0:
                st.warning("Selecciona al menos un parámetro en la tabla de priors.")
            else:
                specs_b = [
                    {
                        "code": str(r["codigo"]),
                        "name": str(r["nombre"]),
                        "prior_dist": str(r["distribucion"]),
                        "prior_mean": float(r["media_prior"]),
                        "prior_std": float(r["std_prior"]),
                        "min_val": float(r["minimo"]),
                        "max_val": float(r["maximo"]),
                    }
                    for _, r in est_rows.iterrows()
                ]
                p_bar = st.progress(0.0)
                s_txt = st.empty()
                t_start = time.time()
                res_b = run_bayesian_map_and_mcmc(
                    est_specs=specs_b,
                    base_params=st.session_state["params"],
                    model=target_bayes_model,
                    df_hist=st.session_state["df_hist"],
                    ss=st.session_state["steady_state"],
                    n_draws=int(n_draws_mcmc),
                    burn_in_frac=0.30,
                    jump_scale=float(jump_c),
                    run_mcmc=do_mcmc,
                    progress_bar=p_bar,
                    status_text=s_txt,
                )
                p_bar.progress(1.0)
                s_txt.success(f"✅ Estimación completada en {time.time() - t_start:.1f}s")
                st.session_state["bayes_results_v3"] = res_b
                save_v3_state()

    if st.session_state.get("bayes_results_v3") is not None:
        rb = st.session_state["bayes_results_v3"]
        st.divider()
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Escuela Estimada", rb.get("model_code", "QPM_AR"))
        b2.metric("Log-Posterior MAP", f"{rb['map_log_post']:.2f}")
        b3.metric("Log-MDD Laplace", f"{rb['laplace_mdd']:.2f}")
        b4.metric("Log-MDD Harmonic Mean", f"{rb.get('harmonic_mean_mdd', rb['laplace_mdd']):.2f}")

        ap1, ap2 = st.columns(2)
        if ap1.button("🎯 Aplicar Media Posterior a Calibración Global", use_container_width=True):
            for r_s in rb["summary"]:
                st.session_state["params"][r_s["codigo"]] = float(r_s["media_posterior"])
            save_v3_state()
            st.rerun()
        if ap2.button("📍 Aplicar Moda MAP a Calibración Global", use_container_width=True):
            for r_s in rb["summary"]:
                st.session_state["params"][r_s["codigo"]] = float(r_s["moda_posterior_map"])
            save_v3_state()
            st.rerun()

        st.dataframe(pd.DataFrame(rb["summary"]), use_container_width=True, hide_index=True)

        avail_p = [r["codigo"] for r in rb["summary"]]
        sel_p = st.selectbox("Inspeccionar Prior vs. Posterior:", options=avail_p)
        row_p = next(r for r in rb["summary"] if r["codigo"] == sel_p)
        draws_v = np.array(rb["draws"][sel_p], dtype=float)
        spec_obj = PARAM_SPEC_MAP.get(sel_p)
        x_pr, y_pr = compute_prior_curve_grid(
            row_p["distribucion_prior"],
            row_p["media_prior"],
            row_p["std_prior"],
            spec_obj.min_val if spec_obj else float(np.min(draws_v)) * 0.8,
            spec_obj.max_val if spec_obj else float(np.max(draws_v)) * 1.2,
        )
        fig_post = make_subplots(rows=1, cols=2, subplot_titles=(f"Densidad ({sel_p})", f"Cadena ({sel_p})"))
        fig_post.add_trace(
            go.Histogram(x=draws_v, histnorm="probability density", name="Posterior", marker_color="rgba(37,99,235,0.35)"),
            row=1, col=1,
        )
        if np.std(draws_v) > 1e-5:
            try:
                kde = gaussian_kde(draws_v)
                xg = np.linspace(np.min(draws_v), np.max(draws_v), 120)
                fig_post.add_trace(go.Scatter(x=xg, y=kde(xg), mode="lines", name="KDE Posterior", line=dict(color="#1d4ed8", width=2.8)), row=1, col=1)
            except Exception:
                pass
        fig_post.add_trace(go.Scatter(x=x_pr, y=y_pr, mode="lines", name="Prior", line=dict(color="#64748b", dash="dash")), row=1, col=1)
        fig_post.add_trace(go.Scatter(x=np.arange(1, len(draws_v) + 1), y=draws_v, mode="lines", name="Traza", line=dict(color="#2563eb", width=1.1)), row=1, col=2)
        fig_post.update_layout(height=330, template="plotly_white", margin=dict(l=25, r=25, t=45, b=25))
        st.plotly_chart(fig_post, use_container_width=True)


# ==============================================================================
# PESTAÑA 6: TORNEO DE MODELOS Y COMBINACIÓN ÓPTIMA BMA (SECCIÓN 4 SPEC_TEORICA_AR.md)
# ==============================================================================
with tabs[5]:
    st.subheader("🏆 Torneo Fuera de Muestra de Escuelas Económicas y Combinación Óptima BMA")
    st.caption(
        "Ejecuta simultáneamente el filtrado de Kalman hasta la fecha de corte y evalúa la capacidad predictiva "
        "a ciegas sobre las 5 escuelas, reportando RMSE, MAE, U de Theil, Log-Marginal Likelihood (Laplace y Harmonic Mean) "
        "y el Pronóstico Combinado BMA ponderado por la inversa del MSE."
    )

    q_all_hist = [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
    valid_cutoffs = q_all_hist[8:-2]
    default_cut_idx = valid_cutoffs.index("2024Q1") if "2024Q1" in valid_cutoffs else len(valid_cutoffs) // 2

    tn_c1, tn_c2 = st.columns([1.1, 1.3])
    with tn_c1:
        cutoff_sel = st.selectbox(
            "Trimestre de Corte de Entrenamiento (Holdout posterior):",
            options=valid_cutoffs,
            index=default_cut_idx,
        )
    with tn_c2:
        bt_var_sel = st.selectbox(
            "Variable para Gráfico 'Consenso vs. Escuelas' y Métricas:",
            options=[
                "pib_total", "ipc_total", "tcr", "brecha_ccl",
                "tasa_bcra", "embi", "fisc_primario", "salario_real", "reservas_netas_var",
            ],
            index=1,
            format_func=lambda c: OBS_LABELS[c],
        )

    tn_out = (
        tournament_ref
        if cutoff_sel == "2024Q1"
        else run_school_tournament(
            models=active_models,
            df_full=st.session_state["df_hist"],
            params=st.session_state["params"],
            steady_state=st.session_state["steady_state"],
            cutoff_quarter=cutoff_sel,
        )
    )

    # 1) Gráfico Superpuesto: "Consenso vs. Escuelas" contra Dato Real Observado
    q_bt_conn = [tn_out["cutoff_quarter"]] + tn_out["test_quarters"]
    last_train_v = float(tn_out["df_train"][bt_var_sel].iloc[-1])

    fig_tn = go.Figure()
    fig_tn.add_trace(
        go.Scatter(
            x=q_all_hist,
            y=st.session_state["df_hist"][bt_var_sel].to_numpy(dtype=float),
            mode="lines+markers",
            name="Dato Real Observado (Historia)",
            line=dict(color="#0f172a", width=3.4),
            marker=dict(size=6),
        )
    )
    for s_code, s_bt_info in tn_out["school_bt"].items():
        mdl = s_bt_info["model"]
        y_bt_s = np.concatenate([[last_train_v], s_bt_info["forecast"]["df_mean_all"][bt_var_sel].to_numpy(dtype=float)])
        fig_tn.add_trace(
            go.Scatter(
                x=q_bt_conn,
                y=y_bt_s,
                mode="lines+markers",
                name=mdl.short_name,
                line=dict(color=mdl.color, width=2.2),
                marker=dict(size=5),
            )
        )

    y_bt_bma = np.concatenate([[last_train_v], tn_out["df_bma_bt"][bt_var_sel].to_numpy(dtype=float)])
    fig_tn.add_trace(
        go.Scatter(
            x=q_bt_conn,
            y=y_bt_bma,
            mode="lines+markers",
            name="⭐ Pronóstico Combinado BMA (Inversa MSE)",
            line=dict(color="#111827", width=3.6, dash="dash"),
            marker=dict(size=7, symbol="diamond"),
        )
    )
    fig_tn.add_shape(
        type="line", x0=tn_out["cutoff_quarter"], x1=tn_out["cutoff_quarter"], y0=0, y1=1, yref="paper",
        line=dict(color="#64748b", width=2, dash="dot"),
    )
    fig_tn.add_annotation(
        x=tn_out["cutoff_quarter"], y=1.03, yref="paper",
        text=f"Corte Ciego: {tn_out['cutoff_quarter']} ({tn_out['n_holdout']} trim. evaluados)",
        showarrow=False, font=dict(color="#475569", size=11),
    )
    fig_tn.update_layout(
        height=430,
        title=f"Consenso vs. Escuelas (Backtesting Fuera de Muestra desde {tn_out['cutoff_quarter']}): {OBS_LABELS[bt_var_sel]}",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=q_all_hist),
        legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
    )
    st.plotly_chart(fig_tn, use_container_width=True)

    # 2) Ranking Global de Escuelas (Log-Marginal Likelihood Laplace & Harmonic Mean + Pesos BMA)
    st.markdown("#### 🥇 Ranking Global de Escuelas Económicas (Evidencia Marginal Común y Pesos BMA)")
    st.dataframe(tn_out["df_schools"], use_container_width=True, hide_index=True)

    # 3) Tabla Comparativa por Variable: RMSE, MAE, U de Theil y Log-Likelihood
    st.markdown(f"#### 📊 Métricas Detalladas para `{OBS_SHORT_LABELS[bt_var_sel]}` por Escuela")
    df_var_m = tn_out["df_metrics"][tn_out["df_metrics"]["variable_code"] == bt_var_sel].drop(
        columns=["model_code", "variable_code", "MSE"]
    )
    st.dataframe(df_var_m, use_container_width=True, hide_index=True)

    with st.expander("Ver Matriz Completa de Métricas (Todas las Variables × Todas las Escuelas)"):
        st.dataframe(
            tn_out["df_metrics"].drop(columns=["model_code", "variable_code", "MSE"]),
            use_container_width=True,
            hide_index=True,
        )


# ==============================================================================
# PESTAÑA 7: DIAGNÓSTICO ESPECTRAL Y CONFIABILIDAD TEÓRICA (core/diagnostics.py)
# ==============================================================================
with tabs[6]:
    st.subheader("🛡️ Diagnóstico Espectral, Consistencia Contable y Stress-Testing Macroeconómico")
    st.caption(
        "Audita en tiempo real la condición de punto de silla de Blanchard-Kahn (escuelas DSGE), "
        "la estabilidad espectral de Lyapunov (escuela PK-SFC), las cotas empíricas argentinas "
        "y la respuesta dinámica ante 3 shocks estructurales estandarizados a 8 trimestres."
    )

    # 1) Semáforo de Estabilidad por Escuela Económica
    st.markdown("#### 1. Semáforo de Estabilidad Espectral y Determinancia (`check_stability`)")
    sem_cols = st.columns(max(1, len(active_models)))
    any_warning = False
    for idx_m, mdl in enumerate(active_models):
        st_info = suite_diag["by_school"][mdl.code]["stability"]
        b_cls = (
            "badge-ok"
            if st_info["status"] == "PASS"
            else ("badge-warn" if st_info["status"] == "WARN" else "badge-fail")
        )
        if st_info["warnings"]:
            any_warning = True
        with sem_cols[idx_m]:
            st.markdown(
                f'<div class="diag-card" style="border-top: 4px solid {mdl.color};">'
                f'<div style="font-weight:700; font-size:0.95rem; color:#0f172a; margin-bottom:6px;">{mdl.short_name}</div>'
                f'<div style="margin-bottom:6px;"><span class="{b_cls}">{st_info["semaphore"]}</span></div>'
                f'<div style="font-size:0.80rem; color:#334155;">'
                f'<b>Paradigma:</b> {st_info["paradigm"]}<br>'
                f'<b>Raíces ≤ 1:</b> {st_info["n_stable"]} / {st_info["n_states"]}<br>'
                f'<b>Radio ρ(P):</b> {st_info["spectral_radius"]:.4f}<br>'
                f'<b>Lyapunov Σ≥0:</b> {"Sí" if st_info["lyapunov_satisfied"] else "No"}'
                f'</div></div>',
                unsafe_allow_html=True,
            )

    st.dataframe(suite_diag["df_stability"], use_container_width=True, hide_index=True)

    if any_warning:
        for mdl in active_models:
            st_info = suite_diag["by_school"][mdl.code]["stability"]
            for w_msg in st_info["warnings"]:
                if st_info["status"] == "FAIL":
                    st.error(f"**{mdl.short_name}**: {w_msg}")
                else:
                    st.warning(f"**{mdl.short_name}**: {w_msg}")
    else:
        st.success(
            "✅ Todas las escuelas activas verifican determinancia exacta Blanchard-Kahn / estabilidad de Lyapunov "
            "y cumplen las cotas empíricas de inercia inflacionaria (≥ 0.45) y elasticidad de importaciones (> 1.8)."
        )

    st.divider()

    # 2) Resultados del Stress-Testing Estandarizado (3 Shocks a 8 Trimestres)
    st.markdown("#### 2. Stress-Testing Macroeconómico Estandarizado (`run_stress_tests`, H = 8 Trimestres)")
    st.dataframe(suite_diag["df_stress"], use_container_width=True, hide_index=True)

    with st.expander("🔎 Ver Dictamen Económico Detallado por Escuela y Shock (PASS / FAIL)", expanded=False):
        for mdl in active_models:
            sr_info = suite_diag["by_school"][mdl.code]["stress"]
            ov_icon = "✅" if sr_info["all_passed"] else "❌"
            st.markdown(f"**{ov_icon} {mdl.name} (`{mdl.code}`)**")
            for sh_key in ["fx_jump_10", "rate_hike_500bp", "fiscal_exp_15gdp"]:
                t_item = sr_info["tests"][sh_key]
                badge_t = "badge-ok" if t_item["passed"] else "badge-fail"
                st.markdown(
                    f'<div style="margin:4px 0 8px 8px; font-size:0.88rem;">'
                    f'<span class="{badge_t}">{t_item["status"]}</span> '
                    f'<b>{t_item["title"]}:</b> {t_item["explanation"]}</div>',
                    unsafe_allow_html=True,
                )

    st.divider()

    # 3) Gráfico Comparativo de IRFs sobre las 6 Variables Clave Unificadas (Default: Shock Cambiario +10%)
    st.markdown("#### 3. Respuesta Impulso-Respuesta Comparada sobre las 6 Variables Clave Unificadas")
    shock_selector_options = {
        "fx_jump_10": "Shock 1: Salto Cambiario / Crawl (+10%) — Efecto Díaz-Alejandro / Krugman-Taylor",
        "rate_hike_500bp": "Shock 2: Suba de Tasa de Política Monetaria (+500 pb) — Costo en Actividad",
        "fiscal_exp_15gdp": "Shock 3: Expansión de Gasto Público Primario (+1.5% PIB) — Restricción Externa BoP",
    }
    diag_shock_sel = st.selectbox(
        "Seleccionar Escenario de Stress-Test para Comparar IRFs (T+1 a T+8):",
        options=list(shock_selector_options.keys()),
        index=0,
        format_func=lambda k: shock_selector_options[k],
    )

    fig_stress_irf = make_subplots(
        rows=2,
        cols=3,
        subplot_titles=[f"{sp['label']} [{sp['unit']}]" for sp in KEY_OUTPUT_SPECS],
        vertical_spacing=0.15,
        horizontal_spacing=0.06,
    )
    t_stress = [f"T+{h}" for h in range(1, 9)]

    for mdl in active_models:
        sr_info = suite_diag["by_school"][mdl.code]["stress"]
        irf_key_dict = sr_info["tests"][diag_shock_sel]["irf_key"]
        for idx_sp, sp in enumerate(KEY_OUTPUT_SPECS):
            r_i, c_i = (idx_sp // 3) + 1, (idx_sp % 3) + 1
            y_vec = np.asarray(irf_key_dict[sp["key"]], dtype=float)
            fig_stress_irf.add_trace(
                go.Scatter(
                    x=t_stress,
                    y=y_vec,
                    mode="lines+markers",
                    name=mdl.short_name,
                    line=dict(color=mdl.color, width=2.6),
                    marker=dict(size=6),
                    showlegend=(idx_sp == 0),
                ),
                row=r_i,
                col=c_i,
            )

    for idx_sp in range(len(KEY_OUTPUT_SPECS)):
        fig_stress_irf.add_hline(
            y=0.0, line_dash="dot", line_color="#94a3b8", row=(idx_sp // 3) + 1, col=(idx_sp % 3) + 1
        )

    fig_stress_irf.update_layout(
        height=540,
        title=f"IRFs Estandarizadas (Desvíos respecto al Equilibrio): {shock_selector_options[diag_shock_sel]}",
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
        margin=dict(l=25, r=25, t=80, b=25),
    )
    st.plotly_chart(fig_stress_irf, use_container_width=True)


# ==============================================================================
# PESTAÑA 8: ESPECIFICACIÓN TÉCNICA Y MATEMÁTICA (SPEC_TEORICA_AR.md)
# ==============================================================================
with tabs[7]:
    st.subheader("📘 Contrato Matemático, Identidades Contables y Ecuaciones (PAMPA-MacroLab v3.0)")
    st.markdown(r"#### 1. Forma Canónica de Espacio de Estados (Klein, 2000) y Salidas Clave Unificadas")
    st.latex(r"F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P z_{t-1} + Q \varepsilon_t, \quad z_t \in \mathbb{R}^N")
    st.latex(r"Y_t^{\text{key}} = \big[\,\text{y\_growth}_t,\;\text{pi\_anual}_t,\;\text{rer}_t,\;\text{w\_real}_t,\;\text{brecha}_t,\;\text{delta\_nfa}_t\,\big]^\top = D_{\text{key}} + Z_{\text{key}} z_t")

    st.markdown(r"#### 2. Identidades Contables Duras: Balanza de Pagos ($\varepsilon_{M,Y} > 1.8$) y Restricción Cuasifiscal")
    st.latex(r"\Delta \widehat{\text{RIN}}_t = \rho_{\text{res}} \Delta \widehat{\text{RIN}}_{t-1} + \eta_{X,q}\hat{q}_t + \eta_{\text{tot}}\widehat{tot}_t - s_M \varepsilon_{M,Y}\hat{y}_t - \eta_{\text{fin}}\widehat{embi}_t - \eta_{\text{fisc}}\widehat{fisc}_t + \varepsilon_t^{\text{res}}, \quad \varepsilon_{M,Y} \ge 1.85")
    st.latex(r"\widehat{fisc}_t = \rho_{\text{fisc}} \widehat{fisc}_{t-1} - \gamma_{\text{auto}}\hat{y}_t + \theta_{\text{qf}}(\hat{i}_{t-1} - \hat{\pi}_{t-1}) + \varepsilon_t^{\text{fisc}}, \qquad \kappa_{\text{eff}} = \kappa_q(1-\omega_b), \quad \kappa_{b,\text{eff}} = \kappa_b + \kappa_q \omega_b")

    st.markdown(r"#### 3. Ecuaciones Distintivas por Escuela Económica")
    st.markdown(r"**Escuela 1 — QPM-AR / Crawl-Cepo / FTPL** ($N=8, M=7, \beta_{\text{lag}} \ge 0.45$):")
    st.latex(r"\hat{y}_t = \alpha_{y,\text{lead}}\mathbb{E}_t[\hat{y}_{t+1}] + \alpha_{y,\text{lag}}\hat{y}_{t-1} - \alpha_r \hat{r}_t + \alpha_q \hat{q}_t - 0.65\alpha_q \hat{q}_{t-1} + \alpha_{\text{fisc}}\widehat{fisc}_t + \alpha_{\text{ext}}\widehat{tot}_t + \varepsilon_t^y")

    st.markdown(r"**Escuela 2 — SOE-MULTI-AR Multisectorial Agro/Minería vs. No Transable** ($N=11, M=10, \omega_{\text{prim}}=0.22$):")
    st.latex(r"\hat{y}_t = \omega_{\text{prim}}\hat{y}_t^{\text{prim}} + (1-\omega_{\text{prim}})\hat{y}_t^{\text{dom}}, \qquad \widehat{res}_t = 0.35\widehat{res}_{t-1} + 0.28\hat{y}_t^{\text{prim}} - 0.20\varepsilon_{M,Y}\hat{y}_t^{\text{dom}} + 0.08\hat{q}_t + 0.18\widehat{tot}_t - 0.14\widehat{embi}_t - 0.24\widehat{fisc}_t + \varepsilon_t^{\text{res}}")

    st.markdown(r"**Escuela 3 — TANK-AR con Agentes Hand-to-Mouth y Devaluación Contractiva** ($N=10, M=9, \lambda \in [0.35, 0.55]$):")
    st.latex(r"\hat{w}_t = 0.72\hat{w}_{t-1} - \theta_w \Delta \hat{q}_t + \gamma_w \hat{y}_t - 0.08\Delta \hat{\pi}_t + \varepsilon_t^w, \qquad \hat{c}_t^H = \hat{w}_t + \hat{y}_t")

    st.markdown(r"**Escuela 4 — HANK-LITE-AR Liquidez en Pesos y Portafolio Bimonetario** ($N=11, M=9$):")
    st.latex(r"\hat{\pi}_t^{\text{core}} = \beta_{\text{lead}}\mathbb{E}_t[\hat{\pi}_{t+1}^{\text{core}}] + \beta_{\text{lag}}\hat{\pi}_{t-1}^{\text{core}} + \kappa_y \hat{y}_t + 0.85\kappa_{\text{eff}}(\hat{q}_t - 0.5\hat{q}_{t-1}) + \kappa_{b,\text{eff}} \Delta \hat{b}_t + \varepsilon_t^\pi")

    st.markdown(r"**Escuela 5 — PK-SFC-AR Puja Distributiva Estabilizada y Restricción Externa Stop-and-Go** ($N=11, M=10, \psi_1 \ge 0.45$):")
    st.latex(r"\hat{w}_t = (1-\chi_w)\hat{w}_{t-1} + \chi_w(\Omega_0\hat{y}_t - \Omega_q\hat{q}_t) - \theta_w\Delta\hat{q}_t - 0.10\hat{\pi}_t + 0.08\hat{\pi}_{t-1} + \varepsilon_t^w, \qquad \widehat{res}_t = 0.42\widehat{res}_{t-1} - 0.18\varepsilon_{M,Y}\hat{y}_t + 0.24\hat{q}_t + 0.22\widehat{tot}_t - 0.18\widehat{embi}_t - 0.22\widehat{fisc}_t + \varepsilon_t^{\text{res}}")

