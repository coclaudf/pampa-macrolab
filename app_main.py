r"""
==============================================================================
PAMPA-MACROLAB v3.0 — ARQUITECTURA MODULAR DE PROYECCIÓN MACROECONÓMICA COMPARADA
Horizonte Prospectivo Central: 2026Q4 – 2028Q4 (Ancla Histórica: 2026Q3)
Escuelas: 1) QPM-AR | 2) SOE-Multi Agro/Minería | 3) TANK-AR | 4) HANK-Lite | 5) PK-SFC
==============================================================================
"""

import hashlib
import io
import json
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.stats import gaussian_kde
import streamlit as st

from core.backtest import DEFAULT_FX_BAND_POLICY, FX_BAND_PRESETS
from core import (
    BacktestEngine,
    BaseDSGEModel,
    CANONICAL_SHOCK_CHANNELS,
    DEFAULT_PARAMS,
    KEY_OUTPUT_SPECS,
    PARAMETER_CATALOG,
    PARAM_SPEC_MAP,
    REGIME_PRESETS,
    SANDBOX_SCHOOL_BLOCKS,
    SCENARIOS_2026Q4_2028Q4,
    STEADY_STATE_DEFAULTS,
    check_stability,
    compute_irf,
    compute_composite_irf,
    compute_prior_curve_grid,
    compute_kalman_anchor_path,
    diagnose_theil_error,
    diagnose_theil_oos,
    diagnose_stress_failure,
    diagnose_blanchard_kahn_stability,
    map_semantic_shocks_to_model,
    resolve_structural_params,
    run_bayesian_map_and_mcmc,
    run_comparative_forecasts,
    run_school_tournament,
    run_stress_tests,
    run_suite_diagnostics,
    create_change_log_entry,
    get_differing_params_df,
    build_experiment_export_payload,
    parse_and_validate_experiment_payload,
    generate_scenario_executive_report,
)
from core.kalman import (
    KEY_DECOMP_OBSERVABLES,
    compute_observable_historical_decomposition,
    compute_oos_channel_decomposition,
    run_kalman_filter,
)
from data import (
    MASTER_COLUMNS,
    MONTHLY_VAR_SPECS,
    NUMERIC_OBS_COLUMNS,
    OBS_LABELS,
    OBS_SHORT_LABELS,
    OBS_UNITS,
    aggregate_monthly_to_quarterly,
    disaggregate_quarterly_forecasts_to_monthly,
    estimate_empirical_steady_states,
    fill_trailing_nans_with_kalman,
    generate_master_dataset_ar,
    is_monthly_schema,
    load_extended_quarterly_from_monthly,
    load_monthly_dataset,
    load_or_create_master_dataset,
    next_quarters,
    normalize_uploaded_dataset,
    read_raw_monthly_csv,
    sync_master_from_monthly,
)
import io
from models import FIVE_SCHOOLS_LIST, MODEL_REGISTRY_V3
from data.monthly_bridge import build_m6_quarterly_dataset, M6_EXTRA_OBS_COLUMNS, M6_OBS_LABELS

# Modelos activos: TANK-2S + TANK-3S + M6 TANK-BM-LAB + SOE-TANK
ACTIVE_MODELS_LIST = [
    MODEL_REGISTRY_V3["TANK_MS"],
    MODEL_REGISTRY_V3["TANK_3S"],
    MODEL_REGISTRY_V3["TANK_BM_LAB"],
    MODEL_REGISTRY_V3["TANK_AR"],
]
from scripts.calibrate_models import calibrate_all_schools
from scripts.export_audit_pack import generate_audit_excel, generate_audit_excel_bytes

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
DATA_MONTHLY_PATH = os.path.join("data", "Base_de_datos.csv")
AUDIT_EXCEL_PATH = os.path.join("data", "audit_macro_pampa.xlsx")
STATE_V3_FILE = os.path.join(WORKSPACE_DIR, "estado_v3_macrolab.json")
BAYES_V3_FILE = os.path.join(WORKSPACE_DIR, "estimacion_bayesiana_v3.json")
CALIBRATED_REGIME_2026_FILE = os.path.join(WORKSPACE_DIR, "calibrated_regime_2026.json")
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
    .sandbox-block { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; margin-bottom: 12px; }
    .scenario-banner { background-color: #ffffff; border-left: 5px solid #2563eb; padding: 14px 18px; border-radius: 8px; border: 1px solid #e2e8f0; margin-bottom: 12px; }
    .school-pill { padding: 3px 9px; border-radius: 12px; color: #ffffff; font-size: 0.78rem; font-weight: 600; margin-right: 5px; display: inline-block; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Etiquetas de alias canónicos para el Sandbox Interactivo
CANONICAL_ALIAS_TAG: Dict[str, str] = {
    "beta_lag": "omega_b",
    "psi_1": "omega_b",
    "kappa_q": "gamma_e",
    "psi_2": "gamma_e",
    "kappa_y": "gamma_gap",
    "rho_w": "rho_w",
    "gamma_w_y": "psi_y",
    "elas_imp_y": "eta_m",
}


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


# ------------------------------------------------------------------------------
# 2. GESTIÓN DE ESTADO EN SESIÓN, SINCRONIZACIÓN EN MEMORIA Y PERSISTENCIA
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


def _sanitize_single_param_dict(
    raw_params: Dict[str, Any] | None, paradigm: str = "DSGE"
) -> Dict[str, float]:
    numeric_raw: Dict[str, float] = {}
    if isinstance(raw_params, dict):
        for k, v in raw_params.items():
            try:
                numeric_raw[str(k)] = float(v)
            except (TypeError, ValueError):
                continue
    resolved = resolve_structural_params(numeric_raw, paradigm=paradigm)
    for ps in PARAMETER_CATALOG:
        resolved[ps.code] = float(
            np.clip(resolved.get(ps.code, ps.default), ps.min_val, ps.max_val)
        )
    return resolve_structural_params(resolved, paradigm=paradigm)


def _build_default_school_params(
    base_params: Dict[str, float] | None = None,
) -> Dict[str, Dict[str, float]]:
    bp = base_params if base_params is not None else DEFAULT_PARAMS
    return {
        m_code: _sanitize_single_param_dict(bp, paradigm=m_obj.paradigm)
        for m_code, m_obj in MODEL_REGISTRY_V3.items()
    }


def _load_initial_regime_defaults() -> Tuple[Dict[str, float], Dict[str, Dict[str, float]], Dict[str, float]]:
    """
    Carga `calibrated_regime_2026.json` como configuración inicial recomendada por defecto
    para que la plataforma arranque calibrada al régimen vigente (2024–2026), con fallback
    automático a `DEFAULT_PARAMS` y `STEADY_STATE_DEFAULTS`.
    """
    base_p = _sanitize_single_param_dict(DEFAULT_PARAMS, "DSGE")
    school_p = _build_default_school_params(base_p)
    ss_p = STEADY_STATE_DEFAULTS.copy()
    if os.path.exists(CALIBRATED_REGIME_2026_FILE):
        try:
            with open(CALIBRATED_REGIME_2026_FILE, "r", encoding="utf-8") as f_cal:
                cal = json.load(f_cal)
            if isinstance(cal.get("global_params"), dict):
                base_p = _sanitize_single_param_dict(cal["global_params"], "DSGE")
            if isinstance(cal.get("school_params"), dict):
                for m_code, m_obj in MODEL_REGISTRY_V3.items():
                    if isinstance(cal["school_params"].get(m_code), dict):
                        school_p[m_code] = _sanitize_single_param_dict(
                            cal["school_params"][m_code], paradigm=m_obj.paradigm
                        )
                    elif m_code in ("TANK_MS", "TANK_3S") and isinstance(cal["school_params"].get("TANK_MS"), dict):
                        school_p[m_code] = _sanitize_single_param_dict(
                            cal["school_params"]["TANK_MS"], paradigm=m_obj.paradigm
                        )
                    elif m_code in ("TANK_MS", "TANK_3S") and isinstance(cal["school_params"].get("TANK_AR"), dict):
                        school_p[m_code] = _sanitize_single_param_dict(
                            cal["school_params"]["TANK_AR"], paradigm=m_obj.paradigm
                        )
                    elif m_code in ("CRAWL_CEPO", "FTPL_AR") and isinstance(cal["school_params"].get("QPM_AR"), dict):
                        school_p[m_code] = _sanitize_single_param_dict(
                            cal["school_params"]["QPM_AR"], paradigm=m_obj.paradigm
                        )
            if isinstance(cal.get("steady_state"), dict):
                for ks, vs in cal["steady_state"].items():
                    if ks in ss_p:
                        ss_p[ks] = float(vs)
        except Exception:
            pass
    return base_p, school_p, ss_p


def _classify_sigma_label(z_val: float) -> str:
    """Clasifica un shock estandarizado (en σ) según su severidad."""
    az = abs(float(z_val))
    if az >= 2.0:
        return "🔴 Extremo (|z| ≥ 2.0σ)"
    if az >= 1.0:
        return "🟡 Moderado-Alto (1.0–2.0σ)"
    return "⚪ Normal (< 1.0σ)"


def _style_sigma_df(df_sig: pd.DataFrame):
    """Colorea celdas según la magnitud del shock en desvíos estándar (σ)."""
    def _cell_css(val):
        try:
            av = abs(float(val))
        except Exception:
            return ""
        if av >= 2.0:
            return "background-color: #fee2e2; color: #991b1b; font-weight: 700;"
        if av >= 1.0:
            return "background-color: #fef3c7; color: #92400e; font-weight: 600;"
        return "color: #475569;"

    styler = df_sig.style
    if hasattr(styler, "map"):
        styler = styler.map(_cell_css)
    else:
        styler = styler.applymap(_cell_css)
    return styler.format("{:+.2f}")


def _build_kalman_sigma_summary_df(
    df_sig: pd.DataFrame,
    df_nat: pd.DataFrame,
    shock_labels: Dict[str, str],
    min_abs_sigma: float = 1.0,
    max_rows: Optional[int] = None,
) -> pd.DataFrame:
    """Construye tabla ordenada de shocks relevantes con su interpretación automática."""
    rows = []
    for q_k in df_sig.index:
        for s_k in df_sig.columns:
            z_v = float(df_sig.loc[q_k, s_k])
            if abs(z_v) >= min_abs_sigma:
                rows.append({
                    "Trimestre": str(q_k),
                    "Shock": s_k,
                    "Descripción": shock_labels.get(s_k, s_k),
                    "Desvío (σ)": round(z_v, 2),
                    "Unidad Natural": round(float(df_nat.loc[q_k, s_k]), 3),
                    "Interpretación": _classify_sigma_label(z_v),
                })
    if not rows:
        return pd.DataFrame()
    df_out = pd.DataFrame(rows)
    df_out = df_out.reindex(df_out["Desvío (σ)"].abs().sort_values(ascending=False).index).reset_index(drop=True)
    if max_rows is not None:
        df_out = df_out.head(max_rows)
    return df_out


def sync_models_in_memory() -> None:
    """Sincroniza inmediatamente en memoria `model.params` de todas las instancias."""
    sp_map: Dict[str, Dict[str, float]] = st.session_state.get("school_params", {})
    base_p: Dict[str, float] = st.session_state.get("params", DEFAULT_PARAMS)
    for m_code, m_obj in MODEL_REGISTRY_V3.items():
        if m_code in ("CRAWL_CEPO", "FTPL_AR") and m_code not in sp_map and "QPM_AR" in sp_map:
            eff = _sanitize_single_param_dict(sp_map["QPM_AR"], paradigm=m_obj.paradigm)
        elif m_code == "TANK_3S" and m_code not in sp_map and "TANK_MS" in sp_map:
            eff = _sanitize_single_param_dict(sp_map["TANK_MS"], paradigm=m_obj.paradigm)
        elif m_code in ("TANK_MS", "TANK_3S") and m_code not in sp_map and "TANK_AR" in sp_map:
            eff = _sanitize_single_param_dict(sp_map["TANK_AR"], paradigm=m_obj.paradigm)
        else:
            eff = _sanitize_single_param_dict(sp_map.get(m_code, base_p), paradigm=m_obj.paradigm)
        sp_map[m_code] = eff
        m_obj.set_params(eff)
    st.session_state["school_params"] = sp_map


def log_macro_change(source: str, detail: str) -> None:
    """Registra una modificación en el historial de cambios de la sesión activa con marca temporal."""
    if "change_log" not in st.session_state:
        st.session_state["change_log"] = []
    st.session_state["change_log"].append(create_change_log_entry(source, detail))


def apply_global_param_updates(updates: Dict[str, float], source_name: str = "Preset de Parámetros") -> None:
    """Propaga actualizaciones globales tanto a `params` como a cada escuela en memoria y registra origen."""
    if "param_origins" not in st.session_state:
        st.session_state["param_origins"] = {}

    modified_keys = []
    for kp, vp in updates.items():
        if kp in PARAM_SPEC_MAP:
            ps = PARAM_SPEC_MAP[kp]
            val_c = float(np.clip(float(vp), ps.min_val, ps.max_val))
            st.session_state["params"][kp] = val_c
            st.session_state["param_origins"][kp] = source_name
            modified_keys.append(f"{kp}={val_c:.2f}")
            for m_code, m_obj in MODEL_REGISTRY_V3.items():
                st.session_state["school_params"].setdefault(
                    m_code, _sanitize_single_param_dict(st.session_state["params"], m_obj.paradigm)
                )[kp] = val_c
                st.session_state["param_origins"][f"{m_code}_{kp}"] = source_name
    sync_models_in_memory()
    if modified_keys:
        k_preview = ", ".join(modified_keys[:5]) + ("..." if len(modified_keys) > 5 else "")
        log_macro_change(source_name, f"Actualizados {len(modified_keys)} parámetros ({k_preview})")


def render_active_calibration_panel(
    tab_name: str,
    cutoff_quarter: Optional[str] = None,
    memory_start: Optional[str] = None,
    horizon: Optional[int] = None,
    active_shocks: Optional[Dict[int, Dict[str, float]]] = None,
    active_anchors: Optional[Dict[int, Dict[str, float]]] = None,
) -> None:
    """Panel '📋 Calibración y políticas activas' al pie de pestañas (RFC v3.3 §D)."""
    st.markdown("---")
    with st.expander(f"📋 Panel de Auditoría y Calibración Activa — {tab_name}", expanded=False):
        st.caption(
            "Trazabilidad completa: parámetros que difieren del default canónico, "
            "matriz de shocks aplicada, anclas de régimen, historial de cambios cronológico "
            "y exportación/importación reproducible del experimento."
        )

        c_reg1, c_reg2 = st.columns(2)
        with c_reg1:
            st.markdown("##### ⚙️ Parámetros Activos vs. Defaults Canónicos")
            df_diff = get_differing_params_df(
                school_params=st.session_state.get("school_params", {}),
                default_params=DEFAULT_PARAMS,
                param_spec_map=PARAM_SPEC_MAP,
                param_origins=st.session_state.get("param_origins", {}),
            )
            if not df_diff.empty:
                st.dataframe(df_diff, use_container_width=True, hide_index=True)
            else:
                st.info("Todos los parámetros en memoria coinciden actualmente con los valores DEFAULT_PARAMS.")

        with c_reg2:
            st.markdown("##### 🔬 Configuración de Simulación")
            env_items = []
            if cutoff_quarter:
                env_items.append(f"**Corte:** `{cutoff_quarter}`")
            if memory_start:
                env_items.append(f"**Memoria:** `{memory_start}`")
            if horizon:
                env_items.append(f"**Horizonte:** `{horizon} trimestres`")
            if "active_scenario" in st.session_state:
                env_items.append(f"**Escenario:** `{st.session_state['active_scenario']}`")
            if env_items:
                st.markdown(" · ".join(env_items))

            if active_shocks:
                sh_rows = []
                for stp_idx, s_dict in active_shocks.items():
                    for ch, v_sh in s_dict.items():
                        if abs(v_sh) > 1e-4:
                            sh_rows.append({"Paso (t+h)": f"t+{stp_idx+1}", "Canal": ch, "Magnitud": v_sh})
                if sh_rows:
                    st.markdown("**Matriz de Shocks Exógenos Aplicada:**")
                    st.dataframe(pd.DataFrame(sh_rows), use_container_width=True, hide_index=True)
            else:
                st.caption("Sin shocks exógenos aplicados (trayectoria baseline pura).")

            if active_anchors:
                anc_rows = []
                for stp_idx, a_dict in active_anchors.items():
                    row_a = {"Paso (t+h)": f"t+{stp_idx+1}"}
                    row_a.update(a_dict)
                    anc_rows.append(row_a)
                if anc_rows:
                    st.markdown("**Sendero de Metas Anunciadas (Anclas Activas):**")
                    st.dataframe(pd.DataFrame(anc_rows), use_container_width=True, hide_index=True)

        st.markdown("##### ⏱️ Historial Cronológico de Cambios en la Sesión")
        log_items = st.session_state.get("change_log", [])
        if log_items:
            df_log = pd.DataFrame(log_items[::-1])  # más recientes primero
            st.dataframe(df_log, use_container_width=True, hide_index=True)
        else:
            st.caption("No se han registrado modificaciones manuales ni presets en la sesión actual.")

        st.markdown("##### 💾 Exportación y Carga de Experimento (Reproducibilidad Exacta)")
        c_exp1, c_exp2 = st.columns(2)
        with c_exp1:
            _cur_cond_list: Optional[List[str]] = None
            if "cf_shocks_editor_df" in st.session_state and "Condicional" in st.session_state["cf_shocks_editor_df"].columns:
                _sh_df_cur = st.session_state["cf_shocks_editor_df"]
                _cur_cond_list = [
                    CANONICAL_SHOCK_CHANNELS[i][0]
                    for i in range(min(len(CANONICAL_SHOCK_CHANNELS), len(_sh_df_cur)))
                    if bool(_sh_df_cur["Condicional"].iloc[i])
                ]
            payload = build_experiment_export_payload(
                tab_name=tab_name,
                base_params=st.session_state.get("params", DEFAULT_PARAMS),
                school_params=st.session_state.get("school_params", {}),
                steady_state=st.session_state.get("steady_state", STEADY_STATE_DEFAULTS),
                custom_shocks=active_shocks,
                target_steady_states=active_anchors,
                cutoff_quarter=cutoff_quarter,
                memory_start=memory_start,
                horizon=horizon,
                active_scenario=st.session_state.get("active_scenario"),
                param_origins=st.session_state.get("param_origins", {}),
                change_log=st.session_state.get("change_log", []),
                conditional_channels=_cur_cond_list,
            )
            json_bytes = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            st.download_button(
                label=f"📤 Exportar Experimento ({tab_name}) a JSON",
                data=json_bytes,
                file_name=f"experimento_{tab_name.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                key=f"dl_exp_json_{tab_name.lower().replace(' ', '_')}",
                use_container_width=True,
            )

        with c_exp2:
            _exp_up_ver = int(st.session_state.get("exp_json_ver", 0))
            _tab_slug = tab_name.lower().replace(" ", "_")
            up_file = st.file_uploader(
                f"📥 Cargar Experimento ({tab_name}) desde JSON",
                type=["json"],
                key=f"up_exp_json_{_tab_slug}_{_exp_up_ver}",
            )
            if up_file is not None:
                _raw_exp_bytes = up_file.getvalue()
                _exp_digest = hashlib.sha256(_raw_exp_bytes).hexdigest()
                if _exp_digest != st.session_state.get(f"exp_upload_digest_{_tab_slug}", ""):
                    ok, parsed_data, msg = parse_and_validate_experiment_payload(_raw_exp_bytes)
                    if ok:
                        # 1. Aplicar parámetros y steady state si vienen en el JSON (si es un JSON liviano de escenario, conserva la calibración activa)
                        if any(k in parsed_data for k in ("base_params", "global_params", "school_params", "steady_state")):
                            apply_uploaded_calibration_json(parsed_data)
                        if "param_origins" in parsed_data and isinstance(parsed_data["param_origins"], dict):
                            st.session_state["param_origins"] = parsed_data["param_origins"]
                        if "change_log" in parsed_data and isinstance(parsed_data["change_log"], list):
                            st.session_state["change_log"] = parsed_data["change_log"]

                        # 2. Restaurar entorno del Laboratorio OOS (corte, memoria, horizonte)
                        _env_in = parsed_data.get("environment") or {}
                        _cut_in = _env_in.get("cutoff_quarter") or cutoff_quarter or st.session_state.get("oos_sel_cutoff_val", "2025Q3")
                        _mem_in = _env_in.get("memory_start") or memory_start or st.session_state.get("oos_sel_mem_start_val", "2024Q1")
                        _hor_in = int(_env_in.get("horizon") or horizon or st.session_state.get("oos_sel_horizon_val", 4))
                        _hor_in = max(1, min(_hor_in, 16))

                        # 2b. Si el JSON requiere trimestres anteriores al inicio actual de df_hist (ej. 2016Q1 / 2017Q4),
                        # expandir automáticamente la ventana histórica desde Base_de_datos.csv para que el selectbox
                        # y la tabla de shocks reconozcan esas fechas sin descartarlas al hacer rerun.
                        _df_h_cur = st.session_state.get("df_hist")
                        _cur_first_q = (
                            str(_df_h_cur["trimestre"].iloc[0])
                            if (_df_h_cur is not None and not _df_h_cur.empty and "trimestre" in _df_h_cur.columns)
                            else st.session_state.get("history_start_quarter", "2020Q1")
                        )
                        _min_req_q = min(str(_mem_in).split()[0], str(_cut_in).split()[0])
                        _expanded_depth_in = None
                        if _min_req_q < _cur_first_q and os.path.exists(DATA_MONTHLY_PATH):
                            _new_depth = "2005Q1" if _min_req_q < "2016Q1" else "2016Q1"
                            try:
                                st.session_state["history_start_quarter"] = _new_depth
                                st.session_state["df_hist"] = load_extended_quarterly_from_monthly(
                                    start_quarter=_new_depth, monthly_path=DATA_MONTHLY_PATH
                                )
                                _refresh_monthly_session_state()
                                st.session_state["_df_hist_dirty"] = True
                                _expanded_depth_in = _new_depth
                            except Exception:
                                pass

                        if _cut_in:
                            st.session_state["oos_sel_cutoff_val"] = str(_cut_in)
                        if _mem_in:
                            st.session_state["oos_sel_mem_start_val"] = str(_mem_in)
                        st.session_state["oos_sel_horizon_val"] = _hor_in
                        if _env_in.get("active_scenario"):
                            st.session_state["active_scenario"] = str(_env_in["active_scenario"])

                        # 3. Restaurar Matriz de Shocks y columna ¿Condicional? en el editor del Laboratorio OOS
                        _sh_int: Dict[int, Dict[str, float]] = parsed_data.get("custom_shocks_int", {})
                        _clean_cut_in = str(_cut_in).split()[0]
                        _oos_qs_in = next_quarters(_clean_cut_in, _hor_in)
                        _cond_in_list = parsed_data.get("conditional_channels")
                        if _cond_in_list is None and isinstance(_env_in, dict):
                            _cond_in_list = _env_in.get("conditional_channels")
                        if isinstance(_cond_in_list, list):
                            _cond_set_in = {str(c) for c in _cond_in_list}
                        else:
                            # Inferir canales condicionales para JSONs v3.3 que no guardaban conditional_channels:
                            # Todo canal con datos cargados (excepto shocks puros como eps_cost o eps_d) se marca condicional
                            _used_chs = {str(ch) for sd in _sh_int.values() for ch, val in sd.items() if abs(float(val)) > 1e-4}
                            _cond_set_in = (_used_chs - {"eps_cost", "eps_d"}) | {"eps_e", "eps_w"}

                        _sh_mat_in: Dict[str, Any] = {
                            "Canal": [f"{c[0]} — {c[1]}" for c in CANONICAL_SHOCK_CHANNELS],
                            "Condicional": [c[0] in _cond_set_in for c in CANONICAL_SHOCK_CHANNELS],
                        }
                        for _h_i, _q_n in enumerate(_oos_qs_in):
                            _step_d = _sh_int.get(_h_i, {})
                            _sh_mat_in[_q_n] = [float(_step_d.get(ch_code, 0.0)) for ch_code, _ in CANONICAL_SHOCK_CHANNELS]
                        st.session_state["cf_shocks_editor_df"] = pd.DataFrame(_sh_mat_in)
                        st.session_state["cf_enable_shocks"] = len(_sh_int) > 0

                        _cur_pers_in = st.session_state.get(
                            "cf_pers_radio",
                            "⚡ Impulso Transitorio (Solo en t=1, primer trimestre post-corte)",
                        )
                        st.session_state["_last_quick_signature"] = (
                            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, str(_cur_pers_in), _clean_cut_in, _hor_in
                        )
                        # Invalidar versión del data_editor y caché de corrida OOS para que recalcule con los shocks importados
                        st.session_state["oos_shocks_editor_ver"] = int(st.session_state.get("oos_shocks_editor_ver", 0)) + 1
                        st.session_state.pop("oos_lab_cached_run", None)

                        # 4. Restaurar sendero de metas anunciadas (target_steady_states) si viene en el JSON
                        _anc_int: Dict[int, Dict[str, float]] = parsed_data.get("target_steady_states_int", {})
                        _pending_w_updates: Dict[str, Any] = {
                            "oos_sel_cutoff": str(_cut_in),
                            "oos_sel_mem_start": str(_mem_in),
                            "oos_sel_horizon": int(_hor_in),
                            "cf_enable_shocks_toggle": len(_sh_int) > 0,
                            "cf_sh_e_in": 0.0,
                            "cf_sh_q_in": 0.0,
                            "cf_sh_i_in": 0.0,
                            "cf_sh_fisc_in": 0.0,
                            "cf_sh_tot_in": 0.0,
                            "cf_sh_b_in": 0.0,
                        }
                        if _expanded_depth_in is not None:
                            _pending_w_updates["tab9_hist_depth_sel"] = _expanded_depth_in
                        if _anc_int:
                            _def_ss_in = st.session_state.get("steady_state", STEADY_STATE_DEFAULTS)
                            _anc_specs_in = [
                                ("pi_meta", "Meta Inflación Anualizada (%)", float(_def_ss_in.get("pi_meta", 14.0))),
                                ("brecha_eq", "Brecha CCL de Equilibrio (pp)", float(_def_ss_in.get("brecha_eq", 5.0))),
                                ("tcr_eq", "TCR de Equilibrio (Índice)", float(_def_ss_in.get("tcr_eq", 116.7))),
                                ("salario_real_eq", "Salario Real de Equilibrio (%)", float(_def_ss_in.get("salario_real_eq", 2.0))),
                                ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", float(_def_ss_in.get("reservas_var_eq", 1.2))),
                            ]
                            _anc_df_in: Dict[str, Any] = {"Variable": [f"{a[0]} — {a[1]}" for a in _anc_specs_in]}
                            for _h_i, _q_n in enumerate(_oos_qs_in):
                                _a_step = _anc_int.get(_h_i, {})
                                _anc_df_in[_q_n] = [float(_a_step.get(a[0], a[2])) for a in _anc_specs_in]
                            st.session_state["cf_anchors_editor_df"] = pd.DataFrame(_anc_df_in)
                            _pending_w_updates["cf_use_target_ss"] = True
                            _pending_w_updates["cf_anc_preset_choice"] = "✏️ Calibración Manual Libre (Personalizar tabla)"
                            st.session_state["prev_oos_anc_preset"] = "✏️ Calibración Manual Libre (Personalizar tabla)"
                        else:
                            _pending_w_updates["cf_use_target_ss"] = False

                        # Encolar actualizaciones de widgets ya instanciados para aplicarlas al inicio del rerun antes de crear widgets
                        st.session_state["_pending_oos_widget_updates"] = _pending_w_updates
                        st.session_state["exp_applied_notice"] = (
                            f"✅ Experimento JSON cargado: corte `{_clean_cut_in}`, memoria `{_mem_in}`, "
                            f"horizonte `H={_hor_in}` y `{len(_sh_int)}` trimestres con shocks restaurados en la tabla."
                        )

                        st.session_state[f"exp_upload_digest_{_tab_slug}"] = _exp_digest
                        st.session_state["exp_json_ver"] = _exp_up_ver + 1
                        st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
                        log_macro_change(
                            "Importación JSON",
                            f"Cargado experimento exportado de '{parsed_data.get('tab', 'Archivo')}' (corte {_clean_cut_in}, H={_hor_in}, {len(_sh_int)} trim. con shocks).",
                        )
                        save_v3_state()
                        st.toast(f"✅ Experimento y matriz de shocks cargados ({parsed_data.get('created_at', '')[:19]}).", icon="📥")
                        st.rerun()
                    else:
                        st.error(msg)


def _sanitize_params_and_priors(
    raw_params: Dict[str, float], saved_priors_records: List[Dict]
) -> Tuple[Dict[str, float], pd.DataFrame]:
    merged_p = _sanitize_single_param_dict(raw_params, paradigm="DSGE")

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


STEADY_STATE_VERSION = "v3.5_cuadro8"


def save_v3_state() -> None:
    payload = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "steady_state_version": STEADY_STATE_VERSION,
        "selected_schools": st.session_state.get("selected_schools", ["TANK_MS"]),
        "active_scenario": st.session_state.get("active_scenario", "salida_cepo"),
        "global_memory_start": st.session_state.get("global_memory_start", "2024Q1"),
        "regime_memory_mode": st.session_state.get(
            "regime_memory_mode", "2024Q1 – Régimen Actual (Estabilización / Ancla Fiscal)"
        ),
        "params": st.session_state.get("params", DEFAULT_PARAMS.copy()),
        "school_params": st.session_state.get("school_params", _build_default_school_params()),
        "steady_state": st.session_state.get("steady_state", STEADY_STATE_DEFAULTS.copy()),
        "priors_config": (
            st.session_state["df_priors"].to_dict(orient="records")
            if "df_priors" in st.session_state
            else generate_default_priors_df().to_dict(orient="records")
        ),
    }
    with open(STATE_V3_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    if "df_hist" in st.session_state and st.session_state.get("_df_hist_dirty", False):
        st.session_state["df_hist"].to_csv(DATA_MASTER_PATH, index=False, encoding="utf-8")
        st.session_state["_df_hist_dirty"] = False
    if st.session_state.get("bayes_results_v3") is not None:
        with open(BAYES_V3_FILE, "w", encoding="utf-8") as f:
            json.dump(st.session_state["bayes_results_v3"], f, indent=2, ensure_ascii=False)


def init_v3_state() -> None:
    default_school_codes = ["TANK_MS"]
    default_priors = generate_default_priors_df()
    st.session_state.setdefault("sandbox_ver", 0)
    st.session_state.setdefault("cal_upload_digest", "")
    st.session_state.setdefault("global_memory_start", "2024Q1")
    st.session_state.setdefault("tab1_use_adaptive_anchors", True)
    st.session_state.setdefault(
        "regime_memory_mode", "2024Q1 – Régimen Actual (Estabilización / Ancla Fiscal)"
    )

    if os.path.exists(STATE_V3_FILE):
        try:
            with open(STATE_V3_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            st.session_state["selected_schools"] = [
                c for c in saved.get("selected_schools", default_school_codes)
                if c in ("TANK_MS", "TANK_3S", "TANK_BM_LAB", "TANK_AR")
            ] or default_school_codes
            st.session_state["active_scenario"] = (
                saved.get("active_scenario", "salida_cepo")
                if saved.get("active_scenario") in SCENARIOS_2026Q4_2028Q4
                else "salida_cepo"
            )
            st.session_state["global_memory_start"] = saved.get("global_memory_start", "2024Q1")
            st.session_state["regime_memory_mode"] = saved.get(
                "regime_memory_mode", "2024Q1 – Régimen Actual (Estabilización / Ancla Fiscal)"
            )
            clean_p, clean_priors = _sanitize_params_and_priors(
                saved.get("params", {}), saved.get("priors_config", [])
            )
            st.session_state["params"] = clean_p
            raw_sp = saved.get("school_params", {})
            school_params_loaded: Dict[str, Dict[str, float]] = {}
            for m_code, m_obj in MODEL_REGISTRY_V3.items():
                if isinstance(raw_sp, dict) and isinstance(raw_sp.get(m_code), dict):
                    src_p = raw_sp[m_code]
                elif m_code == "TANK_3S" and isinstance(raw_sp, dict) and isinstance(raw_sp.get("TANK_MS"), dict):
                    src_p = raw_sp["TANK_MS"]
                elif m_code in ("TANK_MS", "TANK_3S") and isinstance(raw_sp, dict) and isinstance(raw_sp.get("TANK_AR"), dict):
                    src_p = raw_sp["TANK_AR"]
                else:
                    src_p = clean_p
                school_params_loaded[m_code] = _sanitize_single_param_dict(src_p, m_obj.paradigm)
            st.session_state["school_params"] = school_params_loaded
            saved_ss = saved.get("steady_state", {})
            is_legacy_ss = (
                saved.get("steady_state_version") != STEADY_STATE_VERSION
                and isinstance(saved_ss, dict)
                and float(saved_ss.get("tot_eq", 100.0)) < 115.0
                and float(saved_ss.get("tcr_eq", 100.0)) < 105.0
            )
            if is_legacy_ss:
                st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
            else:
                st.session_state["steady_state"] = {**STEADY_STATE_DEFAULTS, **saved_ss}
            st.session_state["df_priors"] = clean_priors
        except Exception:
            init_p, init_sp, init_ss = _load_initial_regime_defaults()
            st.session_state["selected_schools"] = default_school_codes
            st.session_state["active_scenario"] = "salida_cepo"
            st.session_state["global_memory_start"] = "2024Q1"
            st.session_state["regime_memory_mode"] = "2024Q1 – Régimen Actual (Estabilización / Ancla Fiscal)"
            st.session_state["params"] = init_p
            st.session_state["school_params"] = init_sp
            st.session_state["steady_state"] = init_ss
            st.session_state["df_priors"] = default_priors
    else:
        init_p, init_sp, init_ss = _load_initial_regime_defaults()
        st.session_state["selected_schools"] = default_school_codes
        st.session_state["active_scenario"] = "salida_cepo"
        st.session_state["global_memory_start"] = "2024Q1"
        st.session_state["regime_memory_mode"] = "2024Q1 – Régimen Actual (Estabilización / Ancla Fiscal)"
        st.session_state["params"] = init_p
        st.session_state["school_params"] = init_sp
        st.session_state["steady_state"] = init_ss
        st.session_state["df_priors"] = default_priors

    sync_models_in_memory()
    st.session_state["df_hist"] = load_or_create_master_dataset(DATA_MASTER_PATH, monthly_path=DATA_MONTHLY_PATH)
    _refresh_monthly_session_state()

    if os.path.exists(BAYES_V3_FILE):
        try:
            with open(BAYES_V3_FILE, "r", encoding="utf-8") as f:
                st.session_state["bayes_results_v3"] = json.load(f)
        except Exception:
            st.session_state["bayes_results_v3"] = None
    else:
        st.session_state["bayes_results_v3"] = None


def _refresh_monthly_session_state() -> None:
    """Carga `data/Base_de_datos.csv` en sesión junto a sus metadatos y trazabilidad contable."""
    if os.path.exists(DATA_MONTHLY_PATH):
        try:
            df_m, meta_m = load_monthly_dataset(DATA_MONTHLY_PATH)
            start_q = st.session_state.get("history_start_quarter", "2020Q1")
            _, prov_m, audit_m = aggregate_monthly_to_quarterly(
                df_m, meta=meta_m, start_quarter=start_q, include_partial_quarter=False
            )
            st.session_state["df_monthly"] = df_m
            st.session_state["monthly_meta"] = meta_m
            st.session_state["monthly_provenance"] = prov_m
            st.session_state["monthly_audit"] = audit_m
            return
        except Exception:
            pass
    st.session_state["df_monthly"] = None
    st.session_state["monthly_meta"] = {}
    st.session_state["monthly_provenance"] = None
    st.session_state["monthly_audit"] = {}


def build_calibration_json_bytes() -> bytes:
    payload = {
        "suite": "PAMPA-MacroLab v3.0",
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "global_params": _sanitize_single_param_dict(st.session_state["params"], "DSGE"),
        "steady_state": st.session_state["steady_state"],
        "school_params": {
            m.code: _sanitize_single_param_dict(
                st.session_state["school_params"].get(m.code, st.session_state["params"]),
                paradigm=m.paradigm,
            )
            for m in ACTIVE_MODELS_LIST
        },
    }
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def apply_uploaded_calibration_json(parsed: Dict[str, Any]) -> None:
    if not isinstance(parsed, dict):
        raise ValueError("El archivo JSON debe contener un objeto raíz.")

    if "steady_state" in parsed and isinstance(parsed["steady_state"], dict):
        for ks, vs in parsed["steady_state"].items():
            if ks in STEADY_STATE_DEFAULTS:
                st.session_state["steady_state"][ks] = float(vs)

    if "global_params" in parsed and isinstance(parsed["global_params"], dict):
        st.session_state["params"] = _sanitize_single_param_dict(parsed["global_params"], "DSGE")
    elif "params" in parsed and isinstance(parsed["params"], dict):
        st.session_state["params"] = _sanitize_single_param_dict(parsed["params"], "DSGE")
    elif "school_params" not in parsed:
        # Formato plano {param: valor}
        st.session_state["params"] = _sanitize_single_param_dict(parsed, "DSGE")

    if "school_params" in parsed and isinstance(parsed["school_params"], dict):
        sp_in = parsed["school_params"]
        for m_code, m_obj in MODEL_REGISTRY_V3.items():
            if m_code in sp_in and isinstance(sp_in[m_code], dict):
                st.session_state["school_params"][m_code] = _sanitize_single_param_dict(
                    sp_in[m_code], m_obj.paradigm
                )
            elif m_code == "TANK_3S" and isinstance(sp_in.get("TANK_MS"), dict):
                st.session_state["school_params"][m_code] = _sanitize_single_param_dict(
                    sp_in["TANK_MS"], m_obj.paradigm
                )
            elif m_code in ("TANK_MS", "TANK_3S") and isinstance(sp_in.get("TANK_AR"), dict):
                st.session_state["school_params"][m_code] = _sanitize_single_param_dict(
                    sp_in["TANK_AR"], m_obj.paradigm
                )
            elif m_code in ("CRAWL_CEPO", "FTPL_AR") and "QPM_AR" in sp_in:
                st.session_state["school_params"][m_code] = _sanitize_single_param_dict(
                    sp_in["QPM_AR"], m_obj.paradigm
                )
            else:
                st.session_state["school_params"][m_code] = _sanitize_single_param_dict(
                    st.session_state["params"], m_obj.paradigm
                )
    else:
        st.session_state["school_params"] = _build_default_school_params(st.session_state["params"])

    sync_models_in_memory()


def build_master_excel_bytes() -> Tuple[bytes, str, str]:
    df_h = st.session_state["df_hist"]
    df_p = pd.DataFrame([
        {
            "codigo_parametro": p.code,
            "bloque": p.block,
            "nombre": p.name,
            "valor_global": st.session_state["params"][p.code],
            **{
                f"val_{m.code}": st.session_state["school_params"][m.code][p.code]
                for m in ACTIVE_MODELS_LIST
            },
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


@st.cache_data(show_spinner=False, max_entries=8)
def _compute_cached_audit_excel(
    state_digest: str,
    df_hist_json: str,
    base_params_json: str,
    steady_state_json: str,
    school_params_json: str,
) -> bytes:
    _ = state_digest
    df_h = pd.read_json(io.StringIO(df_hist_json), orient="split", convert_dates=False)
    bp = json.loads(base_params_json)
    ss = json.loads(steady_state_json)
    sp = json.loads(school_params_json)
    xlsx_bytes = generate_audit_excel_bytes(
        df_hist=df_h,
        base_params=bp,
        steady_state=ss,
        school_params=sp,
        baseline_scenario_key="piloto_automatico",
    )
    try:
        os.makedirs(os.path.dirname(AUDIT_EXCEL_PATH) or ".", exist_ok=True)
        with open(AUDIT_EXCEL_PATH, "wb") as f_out:
            f_out.write(xlsx_bytes)
    except Exception:
        pass
    return xlsx_bytes


def get_audit_pack_excel_bytes() -> bytes:
    """Genera en memoria (con caché reactiva) o lee `data/audit_macro_pampa.xlsx`."""
    try:
        df_h_json = st.session_state["df_hist"].to_json(orient="split")
        bp_json = json.dumps(st.session_state["params"], sort_keys=True)
        ss_json = json.dumps(st.session_state["steady_state"], sort_keys=True)
        sp_clean = {
            m.code: st.session_state["school_params"].get(m.code, st.session_state["params"])
            for m in ACTIVE_MODELS_LIST
        }
        sp_json = json.dumps(sp_clean, sort_keys=True)
        digest = hashlib.sha256(
            f"{df_h_json}|{bp_json}|{ss_json}|{sp_json}".encode("utf-8")
        ).hexdigest()
        return _compute_cached_audit_excel(digest, df_h_json, bp_json, ss_json, sp_json)
    except Exception:
        if os.path.exists(AUDIT_EXCEL_PATH):
            with open(AUDIT_EXCEL_PATH, "rb") as f_in:
                return f_in.read()
        out_p = generate_audit_excel(AUDIT_EXCEL_PATH)
        with open(out_p, "rb") as f_in:
            return f_in.read()


def style_backtest_dataframe(df: pd.DataFrame) -> Any:
    """Aplica semáforo de colores por celda según Semáforo, U de Theil y RMSE normalizado."""
    def _sem_style(val: Any) -> str:
        s = str(val)
        if "🟢" in s:
            return "background-color: #dcfce7; color: #166534; font-weight: 700;"
        if "🟡" in s:
            return "background-color: #fef9c3; color: #854d0e; font-weight: 600;"
        if "🔴" in s:
            return "background-color: #fee2e2; color: #991b1b; font-weight: 600;"
        return ""

    def _theil_style(val: Any) -> str:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return ""
        if v <= 0.345:
            return "background-color: #ecfdf5; color: #065f46; font-weight: 600;"
        if v <= 0.48:
            return "background-color: #fefce8; color: #854d0e;"
        return "background-color: #fef2f2; color: #991b1b;"

    def _nrmse_style(val: Any) -> str:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return ""
        if v <= 0.85:
            return "background-color: #ecfdf5; color: #065f46; font-weight: 600;"
        if v <= 1.08:
            return "background-color: #fefce8; color: #854d0e;"
        return "background-color: #fef2f2; color: #991b1b;"

    def _hit_style(val: Any) -> str:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return ""
        if v >= 60.0:
            return "background-color: #ecfdf5; color: #065f46; font-weight: 600;"
        if v >= 45.0:
            return "background-color: #fefce8; color: #854d0e;"
        return "background-color: #fef2f2; color: #991b1b;"

    def _theil_u2_style(val: Any) -> str:
        try:
            v = float(val)
        except (TypeError, ValueError):
            return ""
        if v < 1.0:
            return "background-color: #dcfce7; color: #166534; font-weight: 700;"
        if v <= 1.15:
            return "background-color: #fef9c3; color: #854d0e; font-weight: 600;"
        return "background-color: #fee2e2; color: #991b1b; font-weight: 600;"

    styler = df.style
    if "Semáforo" in df.columns:
        styler = styler.map(_sem_style, subset=["Semáforo"])
    for col_u in ("U de Theil", "U de Theil Medio", "U de Theil OOS", "Theil U1 (Calidad Pronóstico)"):
        if col_u in df.columns:
            styler = styler.map(_theil_style, subset=[col_u])
    if "Theil U2 (vs Random Walk)" in df.columns:
        styler = styler.map(_theil_u2_style, subset=["Theil U2 (vs Random Walk)"])
    for col_r in ("RMSE / σ_obs", "RMSE Normalizado Medio", "RMSE Normalizado OOS"):
        if col_r in df.columns:
            styler = styler.map(_nrmse_style, subset=[col_r])
    if "Acierto Dirección (%)" in df.columns:
        styler = styler.map(_hit_style, subset=["Acierto Dirección (%)"])
    return styler


if "params" not in st.session_state or "school_params" not in st.session_state:
    init_v3_state()
else:
    sync_models_in_memory()

if "change_log" not in st.session_state:
    st.session_state["change_log"] = []
if "param_origins" not in st.session_state:
    st.session_state["param_origins"] = {}


# ------------------------------------------------------------------------------
# 3. BARRA LATERAL: CONTROL DE ESCUELAS, ESCENARIO ACTIVO Y CALIBRACIÓN RÁPIDA
# ------------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏛️ PAMPA-MacroLab v3.0")
    st.caption("Proyección Macroeconómica Comparada (2026Q4–2028Q4) | Multi-Escuela Argentina")

    all_model_codes = list(MODEL_REGISTRY_V3.keys())

    st.markdown("### 🏛️ Selector de Modelo Activo")
    _model_mode_options = [
        "🎯 TANK-2S Multisectorial (`TANK_MS` — Transable + No Transable)",
        "🏭 TANK-3S 3 Sectores (`TANK_3S` — Primario + Industria + Servicios)",
        "🧬 M6: TANK-BM-LAB (`TANK_BM_LAB` — Bimonetario + Crédito + Laboral Dual)",
        "👤 SOE-TANK (`TANK_AR` — PIB Agregado 1 Sector)",
        "⚖️ Comparar `TANK_BM_LAB` vs `TANK_3S`",
        "⚖️ Comparar `TANK_3S` vs `TANK_MS`",
        "⚖️ Comparar los 3 TANK (`TANK_3S` + `TANK_MS` + `TANK_AR`)",
    ]
    _mode_to_codes = {
        _model_mode_options[0]: ["TANK_MS"],
        _model_mode_options[1]: ["TANK_3S"],
        _model_mode_options[2]: ["TANK_BM_LAB"],
        _model_mode_options[3]: ["TANK_AR"],
        _model_mode_options[4]: ["TANK_BM_LAB", "TANK_3S"],
        _model_mode_options[5]: ["TANK_3S", "TANK_MS"],
        _model_mode_options[6]: ["TANK_3S", "TANK_MS", "TANK_AR"],
    }
    if st.session_state.pop("_reset_sidebar_model_mode", False):
        st.session_state["sidebar_model_mode"] = _model_mode_options[0]
    elif (
        "sidebar_model_mode" not in st.session_state
        or st.session_state["sidebar_model_mode"] not in _model_mode_options
    ):
        _cur_sel_list = st.session_state.get("selected_schools", ["TANK_MS"])
        if len(_cur_sel_list) >= 3 or set(_cur_sel_list) == {"TANK_MS", "TANK_AR"}:
            st.session_state["sidebar_model_mode"] = _model_mode_options[6]
        elif set(_cur_sel_list) == {"TANK_BM_LAB", "TANK_3S"}:
            st.session_state["sidebar_model_mode"] = _model_mode_options[4]
        elif set(_cur_sel_list) == {"TANK_3S", "TANK_MS"}:
            st.session_state["sidebar_model_mode"] = _model_mode_options[5]
        elif _cur_sel_list == ["TANK_BM_LAB"]:
            st.session_state["sidebar_model_mode"] = _model_mode_options[2]
        elif _cur_sel_list == ["TANK_3S"]:
            st.session_state["sidebar_model_mode"] = _model_mode_options[1]
        elif _cur_sel_list == ["TANK_AR"]:
            st.session_state["sidebar_model_mode"] = _model_mode_options[3]
        else:
            st.session_state["sidebar_model_mode"] = _model_mode_options[0]

    chosen_model_mode = st.radio(
        "Modo de Modelado:",
        options=_model_mode_options,
        key="sidebar_model_mode",
        help=(
            "Elegí operar con TANK-2S, TANK-3S, el nuevo M6 TANK-BM-LAB (Bimonetario + Crédito + Laboral Dual), "
            "SOE-TANK o comparar modelos en paralelo."
        ),
    )
    selected_codes = _mode_to_codes[chosen_model_mode]
    if selected_codes != st.session_state.get("selected_schools"):
        st.session_state["selected_schools"] = selected_codes
        save_v3_state()

    if selected_codes == ["TANK_MS"]:
        st.info("🎯 **TANK-2S Multisectorial (`TANK_MS`)**\n\nEvolución de `TANK_AR` con VAB Transable (22%) + No Transable HtM (78%). Calibración y pruebas individuales activas.")
    elif selected_codes == ["TANK_3S"]:
        st.info("🏭 **TANK-3S 3 Sectores (`TANK_3S`, N=21, M=20, K=14)**\n\nSepara **Servicios Puros (63%)**, **Industria Manufacturera (15%)** y **Primario Exportador (22%)**, con **5 observables de IPC** (Total, Núcleo, Regulados, Bienes, Servicios) y **cierre Stock-Flujo** de Deuda/PIB y RIN.")
    elif selected_codes == ["TANK_BM_LAB"]:
        st.info("🧬 **M6: TANK-BM-LAB (`TANK_BM_LAB`, N=29, M=27, K=21)**\n\nEscalamiento sobre 3 sectores con **Bloque Bimonetario** (M2 real, Crédito ARS/USD, Depósitos USD) y **Mercado Laboral Dual** (Empleo SIPA, Monotributo, Desempleo EPH y salario informal latente). No modifica `TANK_3S`.")
    elif selected_codes == ["TANK_AR"]:
        st.info("👤 **SOE-TANK (`TANK_AR`)**\n\nModelo de PIB agregado (1 sector) seleccionado. Alterná a `TANK_MS`, `TANK_3S`, `TANK_BM_LAB` o compará en paralelo arriba.")
    else:
        _comp_lbl = " vs ".join(f"`{c}`" for c in selected_codes)
        st.info(f"⚖️ **Modo Comparativo ({_comp_lbl})**\n\nLos modelos corren en paralelo en Proyecciones, IRFs, Sandbox, Backtesting, OOS Lab y Torneo BMA.")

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
        help="9 trimestres desde el último trimestre completo cubren el horizonte prospectivo de dos años y cuarto (p. ej. 2026Q4–2028Q4).",
    )

    consensus_mode = "Equiponderada (1/K entre escuelas)"
    st.caption("🏛️ *Memoria Temporal Modular:* La ventana de referencia y memoria histórica se configura de forma independiente en cada pestaña.")

    st.divider()
    st.markdown("### 📅 Períodos, Frecuencia y Ejes")
    vis_freq = st.radio(
        "Frecuencia de Visualización:",
        options=["Trimestral", "Mensual (Anualizada i.a.)", "Mensual (Mensualizada m/m)"],
        index=0,
        key="global_vis_freq",
        help="Permite ver historia y estimaciones en frecuencia trimestral o mensual (anualizada i.a. o mensualizada m/m) en variables de frecuencia mensual.",
    )
    _avail_hist_qs = st.session_state["df_hist"]["trimestre"].astype(str).tolist()
    _default_hist_idx = _avail_hist_qs.index("2022Q1") if "2022Q1" in _avail_hist_qs else 0
    hist_start_q = st.selectbox(
        "Inicio de Historia Visible:",
        options=_avail_hist_qs,
        index=_default_hist_idx,
        key="global_hist_start_q",
    )
    with st.expander("📐 Ajustar Ejes Y de Gráficos", expanded=False):
        y_axis_manual = st.checkbox("Fijar rango eje Y manualmente", value=False, key="global_y_manual")
        _yc1, _yc2 = st.columns(2)
        y_min_val = _yc1.number_input("Y Mín:", value=0.0, step=5.0, key="global_y_min")
        y_max_val = _yc2.number_input("Y Máx:", value=100.0, step=5.0, key="global_y_max")

    st.divider()
    st.markdown("### 📈 Tendencia del PIB (`TANK`)")
    endog_trend_on = st.checkbox(
        "Tendencia Endógena / Histéresis (g_pot)",
        value=bool(st.session_state.get("global_endog_trend_mode", False)),
        key="global_endog_trend_mode",
        help=(
            "Desactivado (default): PIB converge al potencial fijo (pib_pot_growth). "
            "Activado: el crecimiento tendencial g_pot se ajusta endógenamente por histéresis (scarring) "
            "y se filtra en Kalman en todas las pestañas."
        ),
    )
    for _tc in ("TANK_AR", "TANK_MS", "TANK_3S", "TANK_BM_LAB"):
        if _tc in st.session_state.get("school_params", {}):
            st.session_state["school_params"][_tc]["endog_trend_active"] = 1.0 if endog_trend_on else 0.0
    if "params" in st.session_state:
        st.session_state["params"]["endog_trend_active"] = 1.0 if endog_trend_on else 0.0

    fae_open_on = st.checkbox(
        "Régimen Sin Cepo / FAE SPNF (`TANK_3S` / `M6`)",
        value=bool(st.session_state.get("global_fae_open_regime", False)),
        key="global_fae_open_regime",
        help=(
            "Desactivado (default): régimen con cepo (2020–2025Q1), preserva calibración histórica. "
            "Activado: incorpora en Ec. 5 de TANK_3S y M6 el atesoramiento / salidas de capitales SPNF "
            "(calibrado con BCRA bal040 en 2016–2019 y 2025–2026) sensible a EMBI, atraso del TCR y tasa real. "
            "Recomendado para escenarios 2025Q2–2027."
        ),
    )
    for _fc in ("TANK_3S", "TANK_BM_LAB"):
        if _fc in st.session_state.get("school_params", {}):
            st.session_state["school_params"][_fc]["fae_open_regime"] = 1.0 if fae_open_on else 0.0
    if "params" in st.session_state:
        st.session_state["params"]["fae_open_regime"] = 1.0 if fae_open_on else 0.0

    st.divider()
    st.markdown("### ⚡ Regímenes de Parámetros")
    preset_sel = st.selectbox(
        "Calibración Estructural Rápida:",
        options=["-- Mantener actual --"] + list(REGIME_PRESETS.keys()),
    )
    if st.button("Aplicar Régimen", use_container_width=True) and preset_sel in REGIME_PRESETS:
        apply_global_param_updates(REGIME_PRESETS[preset_sel])
        st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
        save_v3_state()
        st.toast(f"Régimen '{preset_sel}' aplicado en los modelos activos.", icon="✅")
        st.rerun()

    st.divider()
    st.markdown("### 📑 Auditoría Cuantitativa")
    st.download_button(
        label="📥 Descargar Pack Completo de Auditoría Cuantitativa (Excel)",
        data=get_audit_pack_excel_bytes(),
        file_name="audit_macro_pampa.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
        type="primary",
        key="btn_dl_audit_pack_sidebar",
        help="Exporta las 6 hojas maestras: Backtest, Series Históricas, IRFs a 16T (FX, Tasa, Gasto) y Proyecciones Base.",
    )

    st.divider()
    c_sb1, c_sb2 = st.columns(2)
    with c_sb1:
        if st.button("💾 Guardar", use_container_width=True):
            save_v3_state()
            st.toast("Estado v3.0 guardado.", icon="💾")
    with c_sb2:
        if st.button("🔄 Restaurar", use_container_width=True):
            st.session_state["params"] = _sanitize_single_param_dict(DEFAULT_PARAMS, "DSGE")
            st.session_state["school_params"] = _build_default_school_params()
            for m_obj in MODEL_REGISTRY_V3.values():
                m_obj.reset_params()
            st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
            st.session_state["history_start_quarter"] = "2020Q1"
            if os.path.exists(DATA_MONTHLY_PATH):
                st.session_state["df_hist"], _ = sync_master_from_monthly(
                    monthly_path=DATA_MONTHLY_PATH, master_csv_path=DATA_MASTER_PATH, start_quarter="2020Q1"
                )
            else:
                st.session_state["df_hist"] = generate_master_dataset_ar()
            _refresh_monthly_session_state()
            st.session_state["_df_hist_dirty"] = True
            st.session_state["df_priors"] = generate_default_priors_df()
            st.session_state["selected_schools"] = ["TANK_MS"]
            st.session_state["_reset_sidebar_model_mode"] = True
            st.session_state["active_scenario"] = "salida_cepo"
            st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
            st.session_state["cal_upload_digest"] = ""
            save_v3_state()
            st.rerun()


# ------------------------------------------------------------------------------
# 4. EJECUCIÓN EN TIEMPO REAL DEL MOTOR MULTI-ESCUELA (CACHÉ REACTIVA P1)
# ------------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def get_cached_school_tournament(
    model_codes: Tuple[str, ...],
    df_full: pd.DataFrame,
    params: Dict[str, float],
    steady_state: Dict[str, float],
    cutoff_quarter: str,
    school_params: Dict[str, Dict[str, float]],
) -> Dict[str, Any]:
    models = [MODEL_REGISTRY_V3[c] for c in model_codes]
    return run_school_tournament(
        models=models,
        df_full=df_full,
        params=params,
        steady_state=steady_state,
        cutoff_quarter=cutoff_quarter,
        school_params=school_params,
    )


@st.cache_data(show_spinner=False)
def get_cached_comparative_forecasts(
    model_codes: Tuple[str, ...],
    df_hist: pd.DataFrame,
    base_params: Dict[str, float],
    steady_state: Dict[str, float],
    scenario_key: str,
    horizon: int,
    custom_adjustments: Dict[int, Dict[str, float]],
    model_weights: Dict[str, float],
    school_params: Dict[str, Dict[str, float]],
    target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    models = [MODEL_REGISTRY_V3[c] for c in model_codes]
    scenario_obj = SCENARIOS_2026Q4_2028Q4[scenario_key]
    df_hist_eff = df_hist
    if "TANK_BM_LAB" in model_codes and "cred_ars_real_var" not in df_hist.columns:
        df_hist_eff = build_m6_quarterly_dataset(df_hist, DATA_MONTHLY_PATH)
    return run_comparative_forecasts(
        models=models,
        df_hist=df_hist_eff,
        base_params=base_params,
        steady_state=steady_state,
        scenario=scenario_obj,
        horizon=horizon,
        custom_adjustments=custom_adjustments,
        model_weights=model_weights,
        school_params=school_params,
        target_steady_states=target_steady_states,
    )


@st.cache_data(show_spinner=False)
def get_cached_suite_diagnostics(
    model_codes: Tuple[str, ...],
    params: Dict[str, float],
    steady_state: Dict[str, float],
    horizon: int,
    school_params: Dict[str, Dict[str, float]],
) -> Dict[str, Any]:
    models = [MODEL_REGISTRY_V3[c] for c in model_codes]
    return run_suite_diagnostics(
        models=models,
        params=params,
        steady_state=steady_state,
        horizon=horizon,
        school_params=school_params,
    )


@st.cache_data(show_spinner=False)
def get_cached_rolling_monthly_bt(
    df_monthly_hist: pd.DataFrame,
    horizon_months: int,
    n_eval_months: int,
    bridge_meta: Dict[str, Any],
) -> Dict[str, Any]:
    from core.monthly_nowcast import run_rolling_monthly_backtest

    return run_rolling_monthly_backtest(
        df_monthly_hist=df_monthly_hist,
        horizon_months=horizon_months,
        n_eval_months=n_eval_months,
        bridge_meta=bridge_meta,
    )


@st.cache_data(show_spinner=False)
def get_cached_ridge_ipc_nowcast(
    df_monthly_hist: pd.DataFrame,
    n_eval_months: int,
    announced_regulados_m: Optional[float],
    bridge_meta: Dict[str, Any],
) -> Dict[str, Any]:
    from core.monthly_nowcast import run_ridge_ipc_nowcast

    return run_ridge_ipc_nowcast(
        df_monthly=df_monthly_hist,
        n_eval_months=n_eval_months,
        announced_regulados_m=announced_regulados_m,
        bridge_meta=bridge_meta,
    )


@st.cache_data(show_spinner=False)
def get_cached_pseudo_oos(
    model_codes: Tuple[str, ...],
    df_hist: pd.DataFrame,
    memory_start: str,
    cutoff_quarter: str,
    horizon: int,
    base_params: Dict[str, float],
    school_params: Dict[str, Dict[str, float]],
    custom_shocks: Optional[Dict[int, Dict[str, float]]],
    target_steady_states: Optional[Dict[int, Dict[str, float]]],
    steady_state: Dict[str, float],
    adaptive_anchors: bool = False,
    credibility_weight: float = 1.0,
    fx_band_policy: Optional[Dict[str, Any]] = None,
):
    models = [MODEL_REGISTRY_V3[c] for c in model_codes]
    df_hist_eff = (
        build_m6_quarterly_dataset(df_hist, DATA_MONTHLY_PATH)
        if ("TANK_BM_LAB" in model_codes and "cred_ars_real_var" not in df_hist.columns)
        else df_hist
    )
    engine = BacktestEngine(df_hist_eff, steady_state=steady_state)
    return engine.run_pseudo_out_of_sample(
        models_list=models,
        memory_start=memory_start,
        cutoff_quarter=cutoff_quarter,
        horizon=horizon,
        base_params=base_params,
        school_params=school_params,
        custom_shocks=custom_shocks,
        target_steady_states=target_steady_states,
        adaptive_anchors=adaptive_anchors,
        credibility_weight=credibility_weight,
        fx_band_policy=fx_band_policy,
    )


@st.cache_data(show_spinner=False)
def get_cached_pseudo_oos_extended(
    model_codes: Tuple[str, ...],
    df_hist: pd.DataFrame,
    memory_start: str,
    cutoff_quarter: str,
    horizon: int,
    base_params: Dict[str, float],
    school_params: Dict[str, Dict[str, float]],
    custom_shocks: Optional[Dict[int, Dict[str, float]]],
    target_steady_states: Optional[Dict[int, Dict[str, float]]],
    steady_state: Dict[str, float],
    adaptive_anchors: bool = False,
    credibility_weight: float = 1.0,
    fx_band_policy: Optional[Dict[str, Any]] = None,
) -> Tuple[Any, Dict[str, pd.DataFrame]]:
    models = [MODEL_REGISTRY_V3[c] for c in model_codes]
    df_hist_eff = (
        build_m6_quarterly_dataset(df_hist, DATA_MONTHLY_PATH)
        if ("TANK_BM_LAB" in model_codes and "cred_ars_real_var" not in df_hist.columns)
        else df_hist
    )
    engine = BacktestEngine(df_hist_eff, steady_state=steady_state)
    res = engine.run_pseudo_out_of_sample(
        models_list=models,
        memory_start=memory_start,
        cutoff_quarter=cutoff_quarter,
        horizon=horizon,
        base_params=base_params,
        school_params=school_params,
        custom_shocks=custom_shocks,
        target_steady_states=target_steady_states,
        adaptive_anchors=adaptive_anchors,
        credibility_weight=credibility_weight,
        fx_band_policy=fx_band_policy,
    )
    return res, dict(engine.last_oos_extended)


active_codes: Tuple[str, ...] = tuple(st.session_state["selected_schools"])
active_models: List[BaseDSGEModel] = [MODEL_REGISTRY_V3[c] for c in active_codes]
active_scenario_key: str = st.session_state["active_scenario"]
active_scenario_obj = SCENARIOS_2026Q4_2028Q4[active_scenario_key]

# Torneo rápido de referencia (corte en 2024Q1) para obtener pesos empíricos BMA / Inv-MSE
tournament_ref = get_cached_school_tournament(
    model_codes=active_codes,
    df_full=st.session_state["df_hist"],
    params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    cutoff_quarter="2024Q1",
    school_params=st.session_state["school_params"],
)
bma_weights_active = (
    tournament_ref["global_weights"]
    if consensus_mode.startswith("Óptima")
    else {m.code: 1.0 / len(active_models) for m in active_models}
)

custom_shocks_state: Dict[int, Dict[str, float]] = st.session_state.get("custom_scenario_shocks", {})

tab1_active_mem = st.session_state.get("tab1_mem_start", "2024Q1")
df_hist_mem = st.session_state["df_hist"][
    st.session_state["df_hist"]["trimestre"] >= tab1_active_mem
].reset_index(drop=True)
if df_hist_mem.empty or len(df_hist_mem) < 4:
    df_hist_mem = st.session_state["df_hist"]

tab1_target_steady_states: Optional[Dict[int, Dict[str, float]]] = None
if st.session_state.get("tab1_use_custom_anchors", False) and "tab1_anchors_editor_df" in st.session_state:
    anc_df_p1 = st.session_state["tab1_anchors_editor_df"]
    fut_cols_p1 = [c for c in anc_df_p1.columns if c != "Variable"]
    t_ss_dict_p1: Dict[int, Dict[str, float]] = {}
    for h_idx, q_name in enumerate(fut_cols_p1):
        col_vals = anc_df_p1[q_name].to_numpy()
        step_ss: Dict[str, float] = {}
        for r_idx, var_lbl in enumerate(anc_df_p1["Variable"]):
            c_code = var_lbl.split()[0]
            try:
                step_ss[c_code] = float(col_vals[r_idx])
            except (ValueError, TypeError):
                pass
        if step_ss:
            t_ss_dict_p1[h_idx] = step_ss
    if t_ss_dict_p1:
        tab1_target_steady_states = t_ss_dict_p1
elif st.session_state.get("tab1_use_adaptive_anchors", True):
    try:
        _kf_df_auto = compute_kalman_anchor_path(
            df_hist=st.session_state["df_hist"],
            steady_state=st.session_state["steady_state"],
            cutoff_quarter=str(st.session_state["df_hist"]["trimestre"].iloc[-1]),
            horizon=horizon_q,
            params=st.session_state.get("params"),
        )
        _fut_cols_auto = [c for c in _kf_df_auto.columns if c != "Variable"]
        _t_ss_auto: Dict[int, Dict[str, float]] = {}
        for h_idx, q_name in enumerate(_fut_cols_auto):
            col_vals = _kf_df_auto[q_name].to_numpy()
            step_ss_a: Dict[str, float] = {}
            for r_idx, var_lbl in enumerate(_kf_df_auto["Variable"]):
                c_code = var_lbl.split()[0]
                try:
                    step_ss_a[c_code] = float(col_vals[r_idx])
                except (ValueError, TypeError):
                    pass
            if step_ss_a:
                _t_ss_auto[h_idx] = step_ss_a
        if _t_ss_auto:
            tab1_target_steady_states = _t_ss_auto
    except Exception:
        tab1_target_steady_states = None

comp_forecast = get_cached_comparative_forecasts(
    model_codes=active_codes,
    df_hist=df_hist_mem,
    base_params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    scenario_key=active_scenario_key,
    horizon=horizon_q,
    custom_adjustments=custom_shocks_state,
    model_weights=bma_weights_active,
    school_params=st.session_state["school_params"],
    target_steady_states=tab1_target_steady_states,
)

suite_diag = get_cached_suite_diagnostics(
    model_codes=active_codes,
    params=st.session_state["params"],
    steady_state=st.session_state["steady_state"],
    horizon=8,
    school_params=st.session_state["school_params"],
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

df_hist_disp, df_hist_est_mask = fill_trailing_nans_with_kalman(
    st.session_state["df_hist"], comp_forecast
)
monthly_audit_info = st.session_state.get("monthly_audit", {})
emae_filled_qs = set(monthly_audit_info.get("emae_filled_quarters", []))

last_hist_row = df_hist_disp.iloc[-1]
pib_anchor_est = bool(df_hist_est_mask["pib_total"].iloc[-1]) or (last_q_anchor in emae_filled_qs)
ipc_anchor_est = bool(df_hist_est_mask["ipc_total"].iloc[-1])
anchor_badge_est = " (Est.)" if (pib_anchor_est or ipc_anchor_est) else ""
cons_df = comp_forecast["consensus_mean"]
_avail_fut_qs = list(fut_quarters)
_c_proj_end, _ = st.columns([1.4, 3.6])
proj_end_q = _c_proj_end.selectbox(
    "📅 Fin de Proyección Visible (Tarjetas y Gráficos):",
    options=_avail_fut_qs,
    index=len(_avail_fut_qs) - 1,
    key="global_proj_end_q",
    help="Define hasta qué trimestre se muestran las proyecciones en gráficos, tablas y tarjetas KPI.",
)
fut_quarters_vis = [q for q in _avail_fut_qs if q <= proj_end_q]

kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
if cons_df is not None and len(cons_df) >= 1:
    cons_df_vis = cons_df.loc[[q for q in cons_df.index if q <= proj_end_q]]
    q_end_28 = cons_df_vis.index[-1]
    q_end_27 = "2027Q4" if ("2027Q4" in cons_df_vis.index and "2027Q4" < q_end_28) else cons_df_vis.index[min(4, len(cons_df_vis) - 1)]
    kpi1.metric(
        f"Ancla ({last_q_anchor}{anchor_badge_est})",
        f"PIB {last_hist_row['pib_total']:.1f}%{'*' if pib_anchor_est else ''} | IPC {last_hist_row['ipc_total']:.1f}%",
        delta=f"TCR {last_hist_row['tcr']:.1f} | Brecha {last_hist_row['brecha_ccl']:.1f}%",
        delta_color="off",
    )
    kpi_prefix = (
        "TANK-2S"
        if active_codes == ("TANK_MS",)
        else (
            "TANK-3S"
            if active_codes == ("TANK_3S",)
            else ("SOE-TANK" if active_codes == ("TANK_AR",) else "Consenso")
        )
    )
    _pib_delta_str = f"{cons_df_vis.loc[q_end_28, 'pib_total'] - last_hist_row['pib_total']:+.2f} pp vs {last_q_anchor}"
    if any(c in active_codes for c in ("TANK_MS", "TANK_3S")) and "pib_agro_min" in cons_df_vis.columns and "pib_no_transable" in cons_df_vis.columns:
        _pib_delta_str += f" (T {cons_df_vis.loc[q_end_28, 'pib_agro_min']:.1f}% | NT {cons_df_vis.loc[q_end_28, 'pib_no_transable']:.1f}%)"
    kpi2.metric(
        f"{kpi_prefix} PIB ({q_end_27} → {q_end_28})",
        f"{cons_df_vis.loc[q_end_27, 'pib_total']:.2f}% → {cons_df_vis.loc[q_end_28, 'pib_total']:.2f}%",
        delta=_pib_delta_str,
    )
    kpi3.metric(
        f"{kpi_prefix} IPC ({q_end_27} → {q_end_28})",
        f"{cons_df_vis.loc[q_end_27, 'ipc_total']:.1f}% → {cons_df_vis.loc[q_end_28, 'ipc_total']:.1f}%",
        delta=f"{cons_df_vis.loc[q_end_28, 'ipc_total'] - last_hist_row['ipc_total']:+.1f} pp vs {last_q_anchor}",
        delta_color="inverse",
    )
    kpi4.metric(
        f"TCR & Brecha CCL ({q_end_28})",
        f"TCR {cons_df_vis.loc[q_end_28, 'tcr']:.1f}",
        delta=f"Brecha CCL: {cons_df_vis.loc[q_end_28, 'brecha_ccl']:.1f}%",
        delta_color="off",
    )
    kpi5.metric(
        f"EMBI & Reservas ({q_end_28})",
        f"{cons_df_vis.loc[q_end_28, 'embi']:.0f} pb",
        delta=f"ΔRIN: {cons_df_vis.loc[q_end_28, 'reservas_netas_var']:+.2f} USD bn/trim",
        delta_color="off",
    )

# ------------------------------------------------------------------------------
# 6. NAVEGACIÓN PRINCIPAL MODULAR
# ------------------------------------------------------------------------------
first_q_hist_tab = str(st.session_state["df_hist"]["trimestre"].iloc[0])
last_q_hist_tab = str(st.session_state["df_hist"]["trimestre"].iloc[-1])
tabs = st.tabs([
    f"🔭 Proyecciones ({fut_quarters[0]}–{end_q_horizon})",
    "⚡ Impulso-Respuesta (IRFs)",
    "🎛️ Sandbox de Calibración Paramétrica",
    f"📊 Backtesting y Validación Histórica ({first_q_hist_tab[:4]}–{last_q_hist_tab[:4]})",
    "🛡️ Diagnóstico y Confiabilidad Teórica",
    "🏆 Torneo BMA Fuera de Muestra",
    "🔍 Filtro de Kalman Adaptativo",
    "🧬 Estimación Bayesiana (MAP & MCMC)",
    "📂 Dataset Maestro (15 Series)",
    "📘 Especificación Matemática v3.4",
])

# ==============================================================================
# PESTAÑA 1: TABLERO DE PROYECCIONES FUTURAS COMPARADAS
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

    c_p1_mem1, c_p1_mem2 = st.columns([1.3, 1.7])
    with c_p1_mem1:
        hist_trimestres_all = (
            [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
            if "df_hist" in st.session_state
            else ["2020Q1", "2024Q1"]
        )
        valid_p1_mem = hist_trimestres_all[:-4] if len(hist_trimestres_all) > 4 else hist_trimestres_all
        cur_p1_mem = st.session_state.get("tab1_mem_start", "2024Q1")
        idx_p1 = valid_p1_mem.index(cur_p1_mem) if cur_p1_mem in valid_p1_mem else 0
        tab1_mem_start = st.selectbox(
            "📅 Trimestre Base de Memoria (Filtro de Kalman):",
            options=valid_p1_mem,
            index=idx_p1,
            key="tab1_mem_start_sel",
            help=f"Define la ventana histórica utilizada por el filtro causal para acondicionar el estado latente z_0 en {last_q_anchor}.",
        )
        if tab1_mem_start != st.session_state.get("tab1_mem_start"):
            st.session_state["tab1_mem_start"] = tab1_mem_start
            st.rerun()
    with c_p1_mem2:
        n_p1_q = len([q for q in hist_trimestres_all if q >= tab1_mem_start])
        st.caption(f"📌 **Memoria de Proyección:** Desde **{tab1_mem_start}** hasta **{last_q_anchor}** ({n_p1_q} trimestres).")

    with st.expander(f"🛠️ Personalizar Impulsos Condicionales Adicionales ({fut_quarters[0]} – {end_q_horizon}) sobre el Escenario Activo", expanded=False):
        st.caption(
            "Añade deltas personalizados trimestre a trimestre sobre la totalidad de los canales estructurales "
            "(incluyendo Riesgo País EMBI `eps_embi`, demanda de dinero `eps_m`, salarios `eps_w`, tipo de cambio real `eps_q`, etc.). "
            "Los valores base del escenario seleccionado ya están activos."
        )

        c_p1_sh1, c_p1_sh2 = st.columns([1.5, 2.5])
        with c_p1_sh1:
            enable_proj_shocks = st.checkbox(
                "⚡ Inyectar Shocks Condicionales Adicionales",
                value=bool(custom_shocks_state),
                key="p1_enable_custom_shocks",
                help="Si está desactivado o la matriz contiene ceros, las escuelas proyectan según los shocks canónicos del escenario activo.",
            )
        with c_p1_sh2:
            st.caption("💡 Para evaluar una suba exógena del riesgo país en trimestres venideros, ingresa el delta deseado en la fila `eps_embi`.")

        proj_h_cols = fut_quarters[:min(8, len(fut_quarters))]
        p1_table_key = f"p1_shocks_editor_df_{st.session_state['active_scenario']}"
        if p1_table_key not in st.session_state or list(st.session_state[p1_table_key].columns[1:]) != proj_h_cols:
            p1_init_dict = {"Canal": [f"{c[0]} — {c[1]}" for c in CANONICAL_SHOCK_CHANNELS]}
            for h_idx, q_name in enumerate(proj_h_cols):
                p1_init_dict[q_name] = [
                    float(custom_shocks_state.get(h_idx, {}).get(c[0], 0.0))
                    for c in CANONICAL_SHOCK_CHANNELS
                ]
            st.session_state[p1_table_key] = pd.DataFrame(p1_init_dict)

        edited_p1_df = st.data_editor(
            st.session_state[p1_table_key],
            use_container_width=True,
            hide_index=True,
            disabled=["Canal"],
            key=f"data_editor_p1_shocks_{st.session_state['active_scenario']}",
        )
        st.session_state[p1_table_key] = edited_p1_df

        new_custom: Dict[int, Dict[str, float]] = {}
        if enable_proj_shocks:
            for h_idx, q_name in enumerate(proj_h_cols):
                if q_name in edited_p1_df.columns:
                    col_vals = edited_p1_df[q_name].to_numpy()
                    step_dict = {}
                    for ch_idx, (ch_code, _) in enumerate(CANONICAL_SHOCK_CHANNELS):
                        v_ch = float(col_vals[ch_idx])
                        if abs(v_ch) > 1e-4:
                            step_dict[ch_code] = v_ch
                    if step_dict:
                        new_custom[h_idx] = step_dict

        if new_custom != custom_shocks_state:
            st.session_state["custom_scenario_shocks"] = new_custom
            log_macro_change("Proyecciones (Shocks)", f"Actualizada matriz de shocks en {len(new_custom)} trimestres.")
            st.rerun()

    with st.expander("🎯 Personalizar Anclas y Metas Prospectivas (2026Q4 – 2028Q4)", expanded=False):
        st.caption(
            "Permite fijar senderos prospectivos de metas o anclas macroeconómicas de equilibrio "
            "(inflación meta, brecha cambiaria, TCR, salario real y reservas netas) para las proyecciones futuras, "
            "o auto-calibrarlas automáticamente mediante el Filtro Causal de Kalman."
        )
        c_p1_anc1, c_p1_anc2, c_p1_anc3 = st.columns([1.5, 1.2, 1.3])
        with c_p1_anc1:
            tab1_use_custom_anc = st.checkbox(
                "🎯 Activar Anclas Prospectivas Personalizadas",
                value=st.session_state.get("tab1_use_custom_anchors", False),
                key="tab1_chk_use_custom_anc",
                help="Si está desactivado, el modelo utiliza el estado estacionario base por defecto.",
            )
            if tab1_use_custom_anc != st.session_state.get("tab1_use_custom_anchors", False):
                st.session_state["tab1_use_custom_anchors"] = tab1_use_custom_anc
                st.rerun()

        with c_p1_anc2:
            if st.button("🤖 Auto-Calibrar (Kalman)", key="tab1_btn_auto_kalman", use_container_width=True, help="Estima las anclas prospectivas proyectadas mediante el Filtro Causal de Kalman."):
                kf_p1_df = compute_kalman_anchor_path(
                    df_hist=st.session_state["df_hist"],
                    steady_state=st.session_state.get("steady_state", STEADY_STATE_DEFAULTS),
                    cutoff_quarter=str(st.session_state["df_hist"]["trimestre"].iloc[-1]),
                    horizon=len(fut_quarters),
                    params=st.session_state.get("params"),
                )
                st.session_state["tab1_anchors_editor_df"] = kf_p1_df
                st.session_state["tab1_use_custom_anchors"] = True
                log_macro_change("Proyecciones (Anclas)", "Auto-calibración de anclas vía Filtro de Kalman")
                st.session_state["preset_applied_notice"] = "🤖 Anclas de proyección auto-calibradas con éxito mediante Filtro Causal de Kalman."
                st.rerun()

        with c_p1_anc3:
            if st.button("🔄 Restablecer a Defaults", key="tab1_btn_reset_anc", use_container_width=True, help="Blanquea y restablece las anclas al estado estacionario canónico."):
                st.session_state["tab1_use_custom_anchors"] = False
                st.session_state.pop("tab1_anchors_editor_df", None)
                log_macro_change("Proyecciones (Anclas)", "Restablecimiento de anclas a defaults")
                st.session_state["preset_applied_notice"] = "🔄 Anclas de proyección restablecidas a defaults estructurales."
                st.rerun()

        if "tab1_anchors_editor_df" not in st.session_state or list(st.session_state["tab1_anchors_editor_df"].columns[1:]) != fut_quarters:
            def_ss_p1 = st.session_state.get("steady_state", STEADY_STATE_DEFAULTS)
            anc_specs_p1 = [
                ("pi_meta", "Meta Inflación Anualizada (%)", float(def_ss_p1.get("pi_meta", 12.0))),
                ("brecha_eq", "Brecha CCL de Equilibrio (pp)", float(def_ss_p1.get("brecha_eq", 5.0))),
                ("tcr_eq", "TCR de Equilibrio (Índice)", float(def_ss_p1.get("tcr_eq", 100.0))),
                ("salario_real_eq", "Salario Real de Equilibrio (%)", float(def_ss_p1.get("salario_real_eq", 2.0))),
                ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", float(def_ss_p1.get("reservas_var_eq", 1.2))),
            ]
            init_p1_anc = {"Variable": [f"{a[0]} — {a[1]}" for a in anc_specs_p1]}
            for q_n in fut_quarters:
                init_p1_anc[q_n] = [a[2] for a in anc_specs_p1]
            st.session_state["tab1_anchors_editor_df"] = pd.DataFrame(init_p1_anc)

        edited_tab1_anc = st.data_editor(
            st.session_state["tab1_anchors_editor_df"],
            use_container_width=True,
            hide_index=True,
            disabled=["Variable"],
            key="tab1_data_editor_anchors",
        )
        if not edited_tab1_anc.equals(st.session_state["tab1_anchors_editor_df"]):
            st.session_state["tab1_anchors_editor_df"] = edited_tab1_anc
            log_macro_change("Proyecciones (Anclas)", "Modificación manual de anclas prospectivas")
            st.rerun()

    ctl1, ctl2 = st.columns([1.4, 1.2])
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
            options=list(comp_forecast["schools"].keys()) + ["NINGUNA"],
            format_func=lambda k: (
                "Ocultar Bandas" if k == "NINGUNA" else comp_forecast["schools"][k]["model"].short_name
            ),
        )

    df_h_sub = df_hist_disp[df_hist_disp["trimestre"].astype(str) >= str(hist_start_q)]
    if len(df_h_sub) == 0:
        df_h_sub = df_hist_disp.iloc[-12:]
    q_hist_list = [str(q) for q in df_h_sub["trimestre"].tolist()]
    y_hist_vals = df_h_sub[focus_var].to_numpy(dtype=float)
    q_full_axis = q_hist_list + fut_quarters_vis
    q_conn = [q_hist_list[-1]] + fut_quarters_vis
    last_val = float(y_hist_vals[-1])
    is_anchor_est = bool(df_hist_est_mask[focus_var].iloc[-1]) or (
        focus_var in ("pib_total", "pib_agro_min", "pib_no_transable") and last_q_anchor in emae_filled_qs
    ) or (
        focus_var == "pib_industria" and last_q_anchor in set(monthly_audit_info.get("ipi_filled_quarters", []))
    ) or (
        focus_var == "fisc_primario" and last_q_anchor in set(monthly_audit_info.get("pib_corr_est_quarters", []))
    )
    anchor_col_lbl = f"Ancla {last_q_anchor}{' (Est.)' if is_anchor_est else ''}"

    fig_comp = go.Figure()
    fig_comp.add_trace(
        go.Scatter(
            x=q_hist_list,
            y=y_hist_vals,
            mode="lines+markers",
            name=f"Historia / Nowcast (hasta {last_q_anchor})",
            line=dict(color="#0f172a", width=3.2),
            marker=dict(size=6),
        )
    )

    if fanchart_source != "NINGUNA" and cons_df is not None:
        if fanchart_source == "CONSENSO_BMA":
            fan_mean = np.concatenate([[last_val], cons_df.loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
            fan_std = np.concatenate([[0.0], comp_forecast["consensus_std"].loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
            base_hex = "#334155"
        else:
            sc_fc = comp_forecast["schools"][fanchart_source]["forecast"]
            fan_mean = np.concatenate([[last_val], sc_fc["df_mean_all"].loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
            fan_std = np.concatenate([[0.0], sc_fc["df_std_all"].loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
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

    for s_code, s_bundle in comp_forecast["schools"].items():
        mdl: BaseDSGEModel = s_bundle["model"]
        fc_dict = s_bundle["forecast"]
        y_proj = np.concatenate([[last_val], fc_dict["df_mean_all"].loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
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

    if cons_df is not None and len(comp_forecast["schools"]) > 1:
        y_cons = np.concatenate([[last_val], cons_df.loc[fut_quarters_vis, focus_var].to_numpy(dtype=float)])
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
        title=f"Proyección Comparada ({fut_quarters_vis[0]}–{proj_end_q}): {OBS_LABELS[focus_var]} [{OBS_UNITS[focus_var]}]",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=q_full_axis),
        legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
        margin=dict(l=30, r=25, t=80, b=30),
    )
    if y_axis_manual and y_max_val > y_min_val:
        fig_comp.update_yaxes(range=[float(y_min_val), float(y_max_val)])
    st.plotly_chart(fig_comp, use_container_width=True)

    st.markdown(f"#### 📊 Panorama Multipantalla de Escuelas ({fut_quarters[0]}–{end_q_horizon})")
    panel_vars = ["pib_total", "ipc_total", "tcr", "brecha_ccl", "salario_real", "reservas_netas_var"]
    fig_grid = make_subplots(
        rows=2,
        cols=3,
        subplot_titles=[OBS_SHORT_LABELS[v] for v in panel_vars],
        vertical_spacing=0.14,
        horizontal_spacing=0.06,
    )
    q_short_hist = [str(q) for q in df_hist_disp["trimestre"].iloc[-6:].tolist()]
    q_grid_axis = q_short_hist + fut_quarters
    q_grid_conn = [q_short_hist[-1]] + fut_quarters

    for idx_pv, pv_col in enumerate(panel_vars):
        r_i, c_i = (idx_pv // 3) + 1, (idx_pv % 3) + 1
        h_vals = df_hist_disp[pv_col].iloc[-6:].to_numpy(dtype=float)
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

    st.markdown(f"#### 📋 Matriz Comparativa Trimestral para `{OBS_SHORT_LABELS[focus_var]}` y Resumen Anual 2027–2028")
    comp_rows = []
    for s_code, s_bundle in comp_forecast["schools"].items():
        mdl = s_bundle["model"]
        df_m = s_bundle["forecast"]["df_mean_all"]
        row_d = {
            "Escuela / Modelo": mdl.short_name,
            "Peso BMA (%)": round(100.0 * comp_forecast["weights"].get(s_code, 0.0), 1),
            anchor_col_lbl: round(last_val, 2),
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
            anchor_col_lbl: round(last_val, 2),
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

    # --------------------------------------------------------------------------
    # PANEL EXTENDIDO M6 (TANK_BM_LAB): BIMONETARISMO, CRÉDITO Y LABORAL DUAL
    # --------------------------------------------------------------------------
    if "TANK_BM_LAB" in comp_forecast.get("schools", {}):
        _m6_bundle = comp_forecast["schools"]["TANK_BM_LAB"]
        _m6_nat = _m6_bundle["forecast"].get("df_mean_nat", pd.DataFrame())
        _m6_st = _m6_bundle["forecast"].get("df_states", pd.DataFrame())
        if not _m6_nat.empty and "tasa_desempleo" in _m6_nat.columns:
            st.markdown("---")
            with st.expander("🧬 Panel M6 (`TANK_BM_LAB`): Bimonetarismo, Crédito y Mercado de Trabajo Dual", expanded=True):
                st.caption(
                    "Proyecciones nativas del bloque extendido **M6 (`TANK_BM_LAB`)**: demanda real de pesos (`M2`), "
                    "crédito privado en ARS y USD, depósitos en USD, empleo asalariado SIPA, monotributo SIPA, "
                    "desempleo EPH y **salario real informal latente (`w_inf`)**."
                )
                _df_m6_hist_view = build_m6_quarterly_dataset(st.session_state["df_hist"], DATA_MONTHLY_PATH)
                _last_q_fc = str(_m6_nat.index[min(4, len(_m6_nat) - 1)])
                k_m6_1, k_m6_2, k_m6_3, k_m6_4, k_m6_5 = st.columns(5)
                k_m6_1.metric(f"M2 Real ({_last_q_fc})", f"{float(_m6_nat.loc[_last_q_fc, 'm2_real_var']):+.1f}% i.a.")
                k_m6_2.metric(f"Crédito ARS Real ({_last_q_fc})", f"{float(_m6_nat.loc[_last_q_fc, 'cred_ars_real_var']):+.1f}% i.a.")
                k_m6_3.metric(f"Depósitos USD ({_last_q_fc})", f"{float(_m6_nat.loc[_last_q_fc, 'dep_usd_var']):+.1f}% i.a.")
                k_m6_4.metric(f"Empleo SIPA ({_last_q_fc})", f"{float(_m6_nat.loc[_last_q_fc, 'emp_priv_var']):+.2f}% i.a.")
                k_m6_5.metric(f"Desempleo EPH ({_last_q_fc})", f"{float(_m6_nat.loc[_last_q_fc, 'tasa_desempleo']):.2f}%")

                cm6_l, cm6_r = st.columns(2)
                _h_tail = _df_m6_hist_view.tail(12)
                _hx = _h_tail["trimestre"].astype(str).tolist()
                _fx = [str(q) for q in _m6_nat.index]

                with cm6_l:
                    fig_m6_bm = go.Figure()
                    for _col, _lbl, _clr in [
                        ("m2_real_var", "M2 Real (% i.a.)", "#0d9488"),
                        ("cred_ars_real_var", "Crédito ARS Real (% i.a.)", "#2563eb"),
                        ("dep_usd_var", "Depósitos USD (% i.a.)", "#f59e0b"),
                        ("cred_usd_var", "Crédito USD (% i.a.)", "#7c3aed"),
                    ]:
                        if _col in _h_tail.columns:
                            fig_m6_bm.add_trace(go.Scatter(x=_hx, y=_h_tail[_col], mode="lines", name=f"{_lbl} (Hist)", line=dict(color=_clr, width=1.8, dash="dot"), showlegend=False))
                        if _col in _m6_nat.columns:
                            _conn_x = [_hx[-1]] + _fx if _hx else _fx
                            _conn_y = ([float(_h_tail[_col].iloc[-1])] if _hx and _col in _h_tail.columns else []) + _m6_nat[_col].tolist()
                            fig_m6_bm.add_trace(go.Scatter(x=_conn_x, y=_conn_y, mode="lines+markers", name=_lbl, line=dict(color=_clr, width=2.4)))
                    fig_m6_bm.update_layout(height=320, title="Bloque Bimonetario y Crédito (% i.a.)", template="plotly_white", legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0), margin=dict(l=20, r=20, t=55, b=20))
                    st.plotly_chart(fig_m6_bm, use_container_width=True, key="p1_m6_bm_chart")

                with cm6_r:
                    fig_m6_lab = go.Figure()
                    for _col, _lbl, _clr in [
                        ("emp_priv_var", "Empleo SIPA (% i.a.)", "#059669"),
                        ("emp_mono_var", "Monotributo SIPA (% i.a.)", "#0284c7"),
                        ("tasa_desempleo", "Desempleo EPH (%)", "#dc2626"),
                    ]:
                        if _col in _h_tail.columns:
                            fig_m6_lab.add_trace(go.Scatter(x=_hx, y=_h_tail[_col], mode="lines", name=f"{_lbl} (Hist)", line=dict(color=_clr, width=1.8, dash="dot"), showlegend=False))
                        if _col in _m6_nat.columns:
                            _conn_x = [_hx[-1]] + _fx if _hx else _fx
                            _conn_y = ([float(_h_tail[_col].iloc[-1])] if _hx and _col in _h_tail.columns else []) + _m6_nat[_col].tolist()
                            fig_m6_lab.add_trace(go.Scatter(x=_conn_x, y=_conn_y, mode="lines+markers", name=_lbl, line=dict(color=_clr, width=2.4)))
                    if "w_inf" in _m6_st.columns:
                        fig_m6_lab.add_trace(go.Scatter(x=_fx, y=_m6_st["w_inf"], mode="lines+markers", name="Salario Informal Latente (brecha %)", line=dict(color="#9333ea", width=2.0, dash="dash")))
                    fig_m6_lab.update_layout(height=320, title="Mercado de Trabajo Dual (SIPA + EPH + w_inf Latente)", template="plotly_white", legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0), margin=dict(l=20, r=20, t=55, b=20))
                    st.plotly_chart(fig_m6_lab, use_container_width=True, key="p1_m6_lab_chart")

                _m6_tbl = _m6_nat[["m2_real_var"] + M6_EXTRA_OBS_COLUMNS].copy()
                if "w_inf" in _m6_st.columns:
                    _m6_tbl["w_inf_latente_brecha"] = _m6_st["w_inf"]
                _m6_tbl.index.name = "Trimestre"
                st.dataframe(_m6_tbl.round(2), use_container_width=True)
                st.download_button(
                    "📥 Descargar Proyecciones Bloque M6 (CSV)",
                    data=_m6_tbl.round(3).to_csv().encode("utf-8"),
                    file_name="proyecciones_m6_tank_bm_lab.csv",
                    mime="text/csv",
                    key="dl_m6_panel_csv",
                )

    # --------------------------------------------------------------------------
    # VISTA MENSUAL DE COYUNTURA, DESAGREGACIÓN DE PRONÓSTICOS Y CONTROL REM
    # --------------------------------------------------------------------------
    df_monthly_hist = st.session_state.get("df_monthly")
    monthly_meta = st.session_state.get("monthly_meta", {})
    if df_monthly_hist is not None and not df_monthly_hist.empty and cons_df is not None:
        st.markdown("---")
        with st.expander("📅 Vista Mensual de Coyuntura, Control REM y Estimación a 1 Mes", expanded=True):
            sub_m_track, sub_m_lab = st.tabs([
                "📈 Evolución Mensual, Control REM y Predicción t|t-h",
                "🎯 Estimación a 1 Mes (Histórico y Shocks con Rezago)",
            ])

            # ------------------------------------------------------------------
            # SUB-TAB 1: Evolución Mensual + Predicción Rodante t|t-h + REM
            # ------------------------------------------------------------------
            with sub_m_track:
                st.caption(
                    f"Base mensual activa: **`{monthly_meta.get('first_month', '2004-01')}` → `{monthly_meta.get('last_month', '')}`** "
                    f"({monthly_meta.get('n_months', len(df_monthly_hist))} meses). "
                    "Compara la historia observada, la **proyección futura**, el **REM BCRA** y —con cero *look-ahead*— "
                    "la serie **`Modelo (t|t-h)`** que muestra **qué predecía el motor mensual antes de conocerse cada dato real**."
                )
                mc1, mc2, mc3, mc4 = st.columns([1.35, 1.15, 0.85, 0.95])
                monthly_var_keys = list(MONTHLY_VAR_SPECS.keys())
                with mc1:
                    m_var = st.selectbox(
                        "Indicador Mensual:",
                        options=monthly_var_keys,
                        index=0,
                        format_func=lambda k: MONTHLY_VAR_SPECS[k]["label"],
                        key="p1_monthly_var_sel",
                    )
                with mc2:
                    m_source_opts = list(comp_forecast["schools"].keys())
                    m_source = st.selectbox(
                        "Trayectoria Mensualizada:",
                        options=m_source_opts,
                        format_func=lambda k: comp_forecast["schools"][k]["model"].short_name,
                        key="p1_monthly_src_sel",
                    )
                with mc3:
                    m_hist_tail = st.slider("Meses Hist.:", 12, 60, 24, 3, key="p1_monthly_tail")
                with mc4:
                    show_rolling_pred = st.checkbox("Ver pred. t|t-h", value=True, key="p1_show_roll_pred")
                    roll_h = st.selectbox("Rezago pred.:", [1, 2, 3], format_func=lambda h: f"h={h} mes{'es' if h>1 else ''} antes", key="p1_roll_h")

                df_q_target = comp_forecast["schools"][m_source]["forecast"]["df_mean_all"]
                df_m_fc = disaggregate_quarterly_forecasts_to_monthly(
                    df_fc_quarterly=df_q_target,
                    df_monthly_hist=df_monthly_hist,
                    last_complete_quarter=last_q_anchor,
                    bridge_meta=monthly_meta,
                )
                if not df_m_fc.empty and "trimestre" in df_m_fc.columns:
                    df_m_fc = df_m_fc[df_m_fc["trimestre"].astype(str) <= str(proj_end_q)].copy()

                df_m_recent = df_monthly_hist.tail(m_hist_tail).copy()
                df_m_recent["origen"] = "Observado"

                # Rolling 1-step (or h-step) ahead monthly prediction (Zero Look-Ahead)
                df_roll_eval = pd.DataFrame()
                roll_rem_metrics: Dict[str, Any] = {}
                roll_var_metrics: Dict[str, Any] = {}
                if show_rolling_pred:
                    bt_res = get_cached_rolling_monthly_bt(
                        df_monthly_hist=df_monthly_hist,
                        horizon_months=int(roll_h),
                        n_eval_months=int(m_hist_tail),
                        bridge_meta=monthly_meta,
                    )
                    df_roll_eval = bt_res.get("df_eval", pd.DataFrame())
                    roll_rem_metrics = bt_res.get("rem_metrics", {}) or {}
                    df_rm = bt_res.get("df_metrics", pd.DataFrame())
                    if not df_rm.empty and m_var in df_rm["variable"].values:
                        roll_var_metrics = df_rm[df_rm["variable"] == m_var].iloc[0].to_dict()

                def _to_vis_freq_series(s: pd.Series, col_name: str) -> pd.Series:
                    _ann_cols = (
                        "ipc_yoy", "ipc_m_ann", "ipc_nucleo_m_ann", "ipc_regulados_m_ann",
                        "ipc_bienes_m_ann", "ipc_servicios_m_ann", "emae_yoy", "salario_yoy",
                        "salario_real_yoy", "m2_real_yoy",
                    )
                    if vis_freq == "Mensual (Mensualizada m/m)" and col_name in _ann_cols:
                        vals = pd.to_numeric(s, errors="coerce")
                        return ((1.0 + np.maximum(vals, -95.0) / 100.0) ** (1.0 / 12.0) - 1.0) * 100.0
                    return pd.to_numeric(s, errors="coerce")

                # KPI strip comparativo Modelo (t|t-h) vs REM
                if show_rolling_pred and roll_var_metrics:
                    if m_var == "ipc_m" and roll_rem_metrics:
                        _mm = roll_rem_metrics["modelo"]
                        _rr = roll_rem_metrics["rem"]
                        kc1, kc2, kc3, kc4 = st.columns(4)
                        kc1.metric(
                            f"MAE IPC Modelo (t|t-{roll_h})",
                            f"{_mm['mae']:.2f} pp",
                            delta=f"{_mm['mae'] - _rr['mae']:+.2f} pp vs REM",
                            delta_color="inverse",
                        )
                        kc2.metric(f"MAE IPC REM (N={_rr['n']})", f"{_rr['mae']:.2f} pp")
                        kc3.metric(
                            "Sesgo Prom. Modelo / REM",
                            f"{_mm['bias']:+.2f} / {_rr['bias']:+.2f} pp",
                            help="Media de (Observado - Pronóstico). Cerca de 0 = sin sesgo sistemático.",
                        )
                        kc4.metric(
                            "Acierto Direccional (Mod / REM)",
                            f"{_mm['hit_rate']:.0f}% / {_rr['hit_rate']:.0f}%",
                        )
                    else:
                        kc1, kc2, kc3, kc4 = st.columns(4)
                        kc1.metric(f"MAE Modelo (t|t-{roll_h})", f"{roll_var_metrics['mae']:.2f}")
                        kc2.metric("RMSE Modelo", f"{roll_var_metrics['rmse']:.2f}")
                        kc3.metric("Sesgo Prom. (Obs − Pred)", f"{roll_var_metrics['bias']:+.2f}")
                        kc4.metric("Acierto Direccional", f"{roll_var_metrics['hit_rate']:.0f}%")

                fig_m = go.Figure()
                if m_var in df_m_recent.columns:
                    fig_m.add_trace(
                        go.Scatter(
                            x=df_m_recent["fecha"].tolist(),
                            y=_to_vis_freq_series(df_m_recent[m_var], m_var).to_numpy(dtype=float),
                            mode="lines+markers",
                            name="Historia Mensual Observada",
                            line=dict(color="#0f172a", width=2.8),
                            marker=dict(size=5),
                        )
                    )

                # Serie rodante: qué predecía el modelo h meses antes para cada mes observado
                pred_col = f"{m_var}_pred"
                if show_rolling_pred and not df_roll_eval.empty and pred_col in df_roll_eval.columns:
                    r_sub = df_roll_eval[["fecha", pred_col]].dropna(subset=[pred_col])
                    if not r_sub.empty:
                        fig_m.add_trace(
                            go.Scatter(
                                x=r_sub["fecha"].tolist(),
                                y=_to_vis_freq_series(r_sub[pred_col], m_var).to_numpy(dtype=float),
                                mode="lines+markers",
                                name=f"Pred. Modelo (t|t-{roll_h}, Zero Look-Ahead)",
                                line=dict(color="#9333ea", width=2.1, dash="longdash"),
                                marker=dict(size=5, symbol="square-open"),
                            )
                        )

                if not df_m_fc.empty and m_var in df_m_fc.columns:
                    df_m_fc_fut = df_m_fc[df_m_fc["fecha"].astype(str) > str(df_m_recent["fecha"].iloc[-1])].copy()
                    if not df_m_fc_fut.empty:
                        conn_x = [str(df_m_recent["fecha"].iloc[-1])] + df_m_fc_fut["fecha"].tolist()
                        last_obs_y = float(_to_vis_freq_series(df_m_recent[m_var], m_var).dropna().iloc[-1]) if (m_var in df_m_recent.columns and df_m_recent[m_var].notna().any()) else np.nan
                        conn_y = [last_obs_y] + _to_vis_freq_series(df_m_fc_fut[m_var], m_var).to_numpy(dtype=float).tolist()
                        src_color = "#1d4ed8" if m_source == "CONSENSO_BMA" else comp_forecast["schools"][m_source]["model"].color
                        src_lbl = "Consenso BMA" if m_source == "CONSENSO_BMA" else comp_forecast["schools"][m_source]["model"].short_name
                        fig_m.add_trace(
                            go.Scatter(
                                x=conn_x,
                                y=conn_y,
                                mode="lines+markers",
                                name=f"Proyección Futura ({src_lbl})",
                                line=dict(color=src_color, width=2.8, dash="dash"),
                                marker=dict(size=5),
                            )
                        )

                if m_var == "ipc_m" and "rem_ipc_exp" in df_m_recent.columns:
                    rem_df_comb = pd.concat(
                        [
                            df_m_recent[["fecha", "rem_ipc_exp"]],
                            df_m_fc[["fecha", "rem_ipc_exp"]] if (not df_m_fc.empty and "rem_ipc_exp" in df_m_fc.columns) else pd.DataFrame(columns=["fecha", "rem_ipc_exp"]),
                        ],
                        ignore_index=True,
                    ).drop_duplicates(subset=["fecha"])
                    rem_valid = rem_df_comb.dropna(subset=["rem_ipc_exp"])
                    if not rem_valid.empty:
                        fig_m.add_trace(
                            go.Scatter(
                                x=rem_valid["fecha"].tolist(),
                                y=rem_valid["rem_ipc_exp"].to_numpy(dtype=float),
                                mode="lines+markers",
                                name="REM BCRA (Control Observacional)",
                                line=dict(color="#f59e0b", width=2.0, dash="dot"),
                                marker=dict(size=6, symbol="diamond-open"),
                            )
                        )

                fig_m.update_layout(
                    height=400,
                    title=f"Trayectoria Mensual: {MONTHLY_VAR_SPECS[m_var]['label']} ({df_m_recent['fecha'].iloc[0]} → {df_m_fc['fecha'].iloc[-1] if not df_m_fc.empty else df_m_recent['fecha'].iloc[-1]})",
                    template="plotly_white",
                    legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
                    margin=dict(l=25, r=25, t=70, b=25),
                )
                if y_axis_manual and y_max_val > y_min_val:
                    fig_m.update_yaxes(range=[float(y_min_val), float(y_max_val)])
                st.plotly_chart(fig_m, use_container_width=True, key="p1_monthly_chart")

                # Tabla consolidada con predicción t|t-h y errores Modelo vs REM
                df_m_hist_tail = df_m_recent.tail(12).copy()
                if not df_roll_eval.empty and pred_col in df_roll_eval.columns:
                    err_col = f"{m_var}_err"
                    df_m_hist_tail = df_m_hist_tail.merge(
                        df_roll_eval[["fecha", pred_col, err_col]].rename(
                            columns={pred_col: f"modelo_t_minus_{roll_h}", err_col: "err_modelo"}
                        ),
                        on="fecha",
                        how="left",
                    )
                if "rem_ipc_exp" in df_m_hist_tail.columns and "ipc_m" in df_m_hist_tail.columns:
                    df_m_hist_tail["dif_vs_rem_pp"] = np.where(
                        df_m_hist_tail["rem_ipc_exp"].notna(),
                        df_m_hist_tail["ipc_m"] - df_m_hist_tail["rem_ipc_exp"],
                        np.nan,
                    )

                df_m_fc_show = df_m_fc[df_m_fc["fecha"].astype(str) > str(df_m_recent["fecha"].iloc[-1])].copy() if not df_m_fc.empty else pd.DataFrame()
                cols_m_table = [
                    "fecha", "trimestre", "origen", "ipc_m", f"modelo_t_minus_{roll_h}", "err_modelo",
                    "rem_ipc_exp", "dif_vs_rem_pp", "ipc_yoy", "ipc_nucleo_m", "ipc_regulados_m",
                    "emae_yoy", "tcr", "brecha_ccl", "tasa_badlar", "embi", "reservas_usd_bn",
                ]
                df_m_comb = pd.concat(
                    [
                        df_m_hist_tail[[c for c in cols_m_table if c in df_m_hist_tail.columns]],
                        df_m_fc_show[[c for c in cols_m_table if c in df_m_fc_show.columns]] if not df_m_fc_show.empty else pd.DataFrame(),
                    ],
                    ignore_index=True,
                ).round(2)
                st.dataframe(df_m_comb, use_container_width=True, hide_index=True, height=320)
                st.download_button(
                    label=f"📥 Descargar Trayectoria Mensual + Pred. t|t-{roll_h} (CSV)",
                    data=df_m_comb.to_csv(index=False).encode("utf-8"),
                    file_name=f"proyecciones_mensuales_tracking_h{roll_h}_{st.session_state['active_scenario']}.csv",
                    mime="text/csv",
                    key="dl_monthly_fc_csv",
                )

                # Nowcast IPC Mensual Mejorado (Ridge ARX + Drivers Macro + Tarifas Anunciadas)
                with st.expander("🧠 Nowcast IPC Mensual Mejorado (Ridge ARX + FX/CCL/M2/Tasa + Tarifas Anunciadas)", expanded=True):
                    st.caption(
                        "Agrega señales en tiempo real (`ΔTC Oficial`, `ΔCCL`, `Brecha CCL`) + drivers rezagados "
                        "(`M2 Real`, `Tasa Real BADLAR`, brechas Núcleo/Regulados vs Total) y estacionalidad. "
                        "Evaluado en **ventana expansiva sin *look-ahead*** sobre los últimos 24 meses."
                    )
                    rc1, rc2 = st.columns([1.2, 2.8])
                    with rc1:
                        _use_reg_ann = st.checkbox("Cargar Regulados anunciados (% m/m)", value=False, key="p1_ridge_use_reg")
                        _reg_ann_val = None
                        if _use_reg_ann:
                            _reg_ann_val = st.number_input(
                                "Var. mensual Regulados anunciada (%):",
                                min_value=-5.0,
                                max_value=30.0,
                                value=2.5,
                                step=0.1,
                                key="p1_ridge_reg_val",
                            )
                    _ridge_res = get_cached_ridge_ipc_nowcast(
                        df_monthly_hist=df_monthly_hist,
                        n_eval_months=24,
                        announced_regulados_m=_reg_ann_val,
                        bridge_meta=monthly_meta,
                    )
                    if _ridge_res.get("valid"):
                        _lt = _ridge_res["latest"]
                        _tgt_lbl = _lt.get("fecha", "")
                        with rc2:
                            rk1, rk2, rk3, rk4 = st.columns(4)
                            _r_val = _lt.get("ridge_pred_reg_adj" if _use_reg_ann else "ridge_pred", np.nan)
                            _b_own = _lt.get("blend_propio_reg_adj" if _use_reg_ann else "blend_propio", np.nan)
                            _rem_v = _lt.get("rem_ipc_exp", np.nan)
                            _b_opt = _lt.get("blend_rem_ridge", np.nan)
                            rk1.metric(f"Ridge ({_tgt_lbl})", f"{_r_val:.2f}%" if np.isfinite(_r_val) else "—")
                            rk2.metric("Blend 50/50 Propio", f"{_b_own:.2f}%" if np.isfinite(_b_own) else "—")
                            rk3.metric("REM BCRA", f"{_rem_v:.2f}%" if np.isfinite(_rem_v) else "—")
                            rk4.metric("65% REM + 35% Ridge", f"{_b_opt:.2f}%" if np.isfinite(_b_opt) else "—")
                        ct_l, ct_r = st.columns([1.35, 1.0])
                        with ct_l:
                            st.dataframe(_ridge_res["df_metrics"], use_container_width=True, hide_index=True)
                        with ct_r:
                            st.caption(f"Principales drivers para **`{_tgt_lbl}`** (aporte en pp sobre `ΔIPC`):")
                            st.dataframe(_ridge_res["latest_contribs"].head(7), use_container_width=True, hide_index=True)

            # ------------------------------------------------------------------
            # SUB-TAB 2: Laboratorio de Estimación a 1 Mes (Selector + Shocks)
            # ------------------------------------------------------------------
            with sub_m_lab:
                from core.monthly_nowcast import SINGLE_MONTH_SHOCK_COLS, run_single_month_lab

                st.caption(
                    "Elegí **cualquier mes de la serie histórica** (o el próximo mes futuro) para auditar "
                    "qué estimaba el modelo a 1 mes vista (`t|t-1`, sin *look-ahead*) e **inyectar shocks con rezago** "
                    "en una ventana de **6 meses (`t-2` → `t+3`)**."
                )

                all_hist_yms = df_monthly_hist["fecha"].astype(str).tolist()
                next_ym_lab = str(pd.Period(all_hist_yms[-1], freq="M") + 1)
                ym_options = [next_ym_lab] + list(reversed(all_hist_yms[18:]))

                lc1, lc2 = st.columns([1.2, 1.4])
                with lc1:
                    sel_target_ym = st.selectbox(
                        "🎯 Mes objetivo a estimar:",
                        options=ym_options,
                        index=1 if len(ym_options) > 1 else 0,
                        help="Si elegís un mes histórico, la base se corta automáticamente en el mes anterior (t-1).",
                        key="p1_1m_target_ym",
                    )
                with lc2:
                    lab_plot_vars = ["ipc_m", "ipc_nucleo_m", "ipc_bienes_m", "ipc_servicios_m", "ipc_regulados_m", "emae_yoy", "ipi_yoy", "brecha_ccl", "tasa_badlar", "embi", "tc_oficial"]
                    lab_plot_vars = [v for v in lab_plot_vars if v in df_monthly_hist.columns or v in ("emae_yoy", "ipi_yoy")]
                    sel_lab_var = st.selectbox(
                        "Variable a visualizar en la ventana:",
                        options=lab_plot_vars,
                        index=0,
                        format_func=lambda k: MONTHLY_VAR_SPECS.get(k, {"label": k})["label"],
                        key="p1_1m_plot_var",
                    )

                p_tgt = pd.Period(sel_target_ym, freq="M")
                win_yms = [str(p_tgt + d) for d in range(-2, 4)]

                # Armar grilla editable de shocks/overrides (vacía = sin shocks adicionales)
                shk_rows_init = []
                for ym_w in win_yms:
                    r_obs = df_monthly_hist[df_monthly_hist["fecha"].astype(str) == ym_w]
                    rol = "🎯 TARGET (t)" if ym_w == sel_target_ym else (f"t{(pd.Period(ym_w,'M')-p_tgt).n:+d}")
                    row_e: Dict[str, Any] = {"mes": ym_w, "ventana": rol}
                    for sc in SINGLE_MONTH_SHOCK_COLS:
                        row_e[sc] = np.nan
                        if not r_obs.empty and sc in r_obs.columns and pd.notna(r_obs[sc].iloc[0]):
                            # Dejar referencia solo como tooltip/columna informativa aparte no editable
                            pass
                    shk_rows_init.append(row_e)

                st.markdown("##### ⚡ Shocks / Overrides en ventana de rezagos (`t-2` → `t+3`)")
                st.caption(
                    "Dejá las celdas vacías para ver el **baseline puro (`t|t-1`)**. "
                    "Cargá un valor puntual en cualquier mes de la ventana (por ejemplo `tc_oficial = 1650` o `embi = 1100`) "
                    "para ver el impacto contemporáneo y con rezago."
                )
                edited_shk = st.data_editor(
                    pd.DataFrame(shk_rows_init),
                    use_container_width=True,
                    hide_index=True,
                    disabled=["mes", "ventana"],
                    key=f"p1_1m_shk_ed_{sel_target_ym}",
                )

                lab_overrides: Dict[str, Dict[str, float]] = {}
                for _, erow in edited_shk.iterrows():
                    ym_k = str(erow["mes"])
                    d_k: Dict[str, float] = {}
                    for sc in SINGLE_MONTH_SHOCK_COLS:
                        v = erow.get(sc, np.nan)
                        if pd.notna(v) and np.isfinite(float(v)):
                            d_k[sc] = float(v)
                    if d_k:
                        lab_overrides[ym_k] = d_k

                lab_res = run_single_month_lab(
                    df_monthly_hist=df_monthly_hist,
                    target_ym=sel_target_ym,
                    overrides=lab_overrides if lab_overrides else None,
                    lag_back=2,
                    lag_fwd=3,
                    bridge_meta=monthly_meta,
                )

                df_cmp_lab = lab_res.get("df_compare", pd.DataFrame())
                if not df_cmp_lab.empty:
                    tgt_row = df_cmp_lab[df_cmp_lab["fecha"] == sel_target_ym].iloc[0]
                    r_col = f"{sel_lab_var}_real"
                    b_col = f"{sel_lab_var}_base"
                    s_col = f"{sel_lab_var}_shock"

                    def _fmt_v(val: Any) -> str:
                        return "s/d" if (val is None or pd.isna(val)) else f"{float(val):.2f}"

                    st.caption(
                        f"Corte de información utilizado: **`{lab_res['cutoff_ym']}`** "
                        f"({'histórico con cero look-ahead' if lab_res['is_historical'] else 'último dato disponible'})."
                    )
                    lk1, lk2, lk3, lk4 = st.columns(4)
                    lk1.metric(f"Observado Real ({sel_target_ym})", _fmt_v(tgt_row.get(r_col)))
                    b_val = tgt_row.get(b_col)
                    r_val = tgt_row.get(r_col)
                    d_br = f"{float(b_val) - float(r_val):+.2f} vs real" if (pd.notna(b_val) and pd.notna(r_val)) else None
                    lk2.metric("Baseline Modelo (t|t-1)", _fmt_v(b_val), delta=d_br)
                    s_val = tgt_row.get(s_col)
                    d_sb = f"{float(s_val) - float(b_val):+.2f} vs base" if (pd.notna(s_val) and pd.notna(b_val) and lab_res["has_overrides"]) else None
                    lk3.metric("Con Shocks (Contrafáctico)", _fmt_v(s_val), delta=d_sb)
                    rem_t = tgt_row.get("rem_ipc_exp") if sel_lab_var == "ipc_m" else np.nan
                    lk4.metric("REM BCRA (si aplica)", _fmt_v(rem_t))

                    # Desglose explicativo automático (Kalman + Estacionalidad + Pass-Through TCN)
                    df_dec_t = lab_res.get("df_target_decomp", pd.DataFrame())
                    t_meta = lab_res.get("target_meta", {}) or {}
                    if not df_dec_t.empty:
                        with st.expander(f"🧩 ¿Qué explica la estimación de IPC para `{sel_target_ym}`? (Kalman + Estacionalidad + Pass-Through)", expanded=True):
                            st.caption(
                                f"Corte estricto en **`{lab_res['cutoff_ym']}`** (cero *look-ahead*). "
                                f"Crawl base proyectado: **`{t_meta.get('base_crawl_m', 0.0):.2f}%/m`** · "
                                f"Sorpresa cambiaria baseline en `t`: **`{t_meta.get('de_surp', 0.0):+.2f} pp`** · "
                                f"en `t-1`: **`{t_meta.get('prev_de_surp', 0.0):+.2f} pp`**."
                            )
                            dec_cols = [c for c in ["Bloque", "Nivel_Kalman_%", "Estacionalidad_pp", "PassThrough_Base_pp", "Pred_Base_%", "PassThrough_Shock_pp", "Con_Shocks_%", "Real_%", "Error_Base_pp"] if c in df_dec_t.columns]
                            if not lab_res["has_overrides"]:
                                dec_cols = [c for c in dec_cols if c not in ("PassThrough_Shock_pp", "Con_Shocks_%")]
                            st.dataframe(df_dec_t[dec_cols], use_container_width=True, hide_index=True)

                    # Gráfico de ventana t-2 .. t+3
                    fig_lab = go.Figure()
                    x_w = df_cmp_lab["fecha"].tolist()
                    if r_col in df_cmp_lab.columns and df_cmp_lab[r_col].notna().any():
                        fig_lab.add_trace(
                            go.Scatter(x=x_w, y=df_cmp_lab[r_col], mode="lines+markers", name="Observado Real", line=dict(color="#0f172a", width=2.8), marker=dict(size=7))
                        )
                    if b_col in df_cmp_lab.columns and df_cmp_lab[b_col].notna().any():
                        fig_lab.add_trace(
                            go.Scatter(x=x_w, y=df_cmp_lab[b_col], mode="lines+markers", name="Baseline Modelo (t|t-1)", line=dict(color="#9333ea", width=2.4, dash="dash"), marker=dict(size=6, symbol="square-open"))
                        )
                    if lab_res["has_overrides"] and s_col in df_cmp_lab.columns and df_cmp_lab[s_col].notna().any():
                        fig_lab.add_trace(
                            go.Scatter(x=x_w, y=df_cmp_lab[s_col], mode="lines+markers", name="Contrafáctico Con Shocks", line=dict(color="#dc2626", width=2.6, dash="solid"), marker=dict(size=7, symbol="triangle-up"))
                        )
                    if sel_lab_var == "ipc_m" and df_cmp_lab["rem_ipc_exp"].notna().any():
                        fig_lab.add_trace(
                            go.Scatter(x=x_w, y=df_cmp_lab["rem_ipc_exp"], mode="lines+markers", name="REM BCRA", line=dict(color="#f59e0b", width=2.0, dash="dot"), marker=dict(size=7, symbol="diamond-open"))
                        )
                    fig_lab.add_vline(x=sel_target_ym, line_dash="dash", line_color="#10b981")
                    fig_lab.add_annotation(
                        x=sel_target_ym,
                        y=1.0,
                        yref="paper",
                        text="TARGET",
                        showarrow=False,
                        yshift=10,
                        font=dict(color="#10b981", size=11),
                    )
                    fig_lab.update_layout(
                        height=360,
                        title=f"Ventana de Rezagos ({win_yms[0]} → {win_yms[-1]}): {MONTHLY_VAR_SPECS.get(sel_lab_var, {'label': sel_lab_var})['label']}",
                        template="plotly_white",
                        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
                        margin=dict(l=25, r=25, t=65, b=25),
                    )
                    st.plotly_chart(fig_lab, use_container_width=True, key="p1_1m_lab_chart")

                    show_cols_lab = [c for c in ["fecha", "es_objetivo", r_col, b_col, s_col, "rem_ipc_exp"] if c in df_cmp_lab.columns]
                    st.dataframe(df_cmp_lab[show_cols_lab].round(2), use_container_width=True, hide_index=True)
                    st.download_button(
                        label=f"📥 Descargar Estimación 1 Mes {sel_target_ym} (CSV)",
                        data=df_cmp_lab.round(3).to_csv(index=False).encode("utf-8"),
                        file_name=f"estimacion_1mes_{sel_target_ym}.csv",
                        mime="text/csv",
                        key="dl_1m_lab_csv",
                    )

    render_active_calibration_panel(
        "Proyecciones",
        memory_start=tab1_mem_start,
        horizon=horizon_q,
        active_shocks=st.session_state.get("custom_scenario_shocks"),
    )


# ==============================================================================
# PESTAÑA 2: FUNCIONES DE IMPULSO-RESPUESTA (IRFs) COMPARADAS ENTRE ESCUELAS
# ==============================================================================
with tabs[1]:
    st.subheader("⚡ Funciones de Impulso-Respuesta (IRFs) Comparadas entre Escuelas Macroeconómicas")

    c_p2_mem1, c_p2_mem2 = st.columns([1.3, 1.7])
    with c_p2_mem1:
        hist_trimestres_all = (
            [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
            if "df_hist" in st.session_state
            else ["2020Q1", "2024Q1"]
        )
        cur_p2_mem = st.session_state.get("tab2_mem_ref", hist_trimestres_all[-1])
        idx_p2 = (
            hist_trimestres_all.index(cur_p2_mem)
            if cur_p2_mem in hist_trimestres_all
            else len(hist_trimestres_all) - 1
        )
        tab2_mem_ref = st.selectbox(
            "📅 Trimestre de Memoria / Referencia Histórica:",
            options=hist_trimestres_all,
            index=idx_p2,
            key="tab2_mem_ref_sel",
            help="Trimestre histórico tomado como ancla empírica de referencia para la calibración y el análisis IRF.",
        )
        if tab2_mem_ref != st.session_state.get("tab2_mem_ref"):
            st.session_state["tab2_mem_ref"] = tab2_mem_ref
            st.rerun()
    with c_p2_mem2:
        st.caption(f"📌 **Referencia Histórica en Sandbox:** Anclado a observaciones de **{tab2_mem_ref}**.")

    c_p2_mode, c_p2_hor = st.columns([2.2, 1.2])
    with c_p2_mode:
        irf_sim_type = st.radio(
            "Modalidad de Simulación IRF:",
            ["Canal Canónico Individual", "Paquete Multi-Shock Compuesto (Políticas Simultáneas)"],
            horizontal=True,
            key="irf_sim_type_mode",
            help="Permite simular un canal estructural único o un paquete compuesto de shocks simultáneos con magnitudes personalizadas.",
        )
    with c_p2_hor:
        irf_h = st.slider("Horizonte IRF (Trimestres):", 8, 32, 16, 2, key="irf_h_slider")

    # Contenedor de shocks aplicados en t=1
    irf_shock_dict = {}

    if irf_sim_type == "Canal Canónico Individual":
        irf1, irf2 = st.columns([1.8, 1.2])
        with irf1:
            irf_shock_code = st.selectbox(
                "Seleccionar Canal de Shock Estructural:",
                options=[c[0] for c in CANONICAL_SHOCK_CHANNELS],
                index=2,  # eps_q por defecto para visualizar histéresis salarial y TCR
                format_func=lambda c: f"{dict(CANONICAL_SHOCK_CHANNELS)[c]} ({c})",
                key="irf_single_channel_sel",
            )
        with irf2:
            irf_mag = st.number_input(
                "Magnitud del Impulso Inicial (t=1):",
                min_value=-50.0,
                max_value=150.0,
                value=10.0,
                step=0.5,
                key="irf_single_mag_input",
                help="Tamaño del shock aplicado en el período 1 (ej. +10.0 representa un salto de 10% en el tipo de cambio oficial).",
            )
        irf_shock_dict = {irf_shock_code: float(irf_mag)}
    else:
        st.markdown("##### 🎛️ Configuración de Magnitudes del Paquete de Política Económica")
        # Botones rápidos de preajustes para paquetes de política
        pr1, pr2, pr3, pr4, pr5 = st.columns(5)
        if pr1.button("🇦🇷 Plan Choque Fiscal-FX", key="btn_irf_pr1", use_container_width=True, help="Devaluación 25% + Ajuste Fiscal -3.5% + Suba Tasa 10%"):
            st.session_state["irf_pkg_q"] = 25.0
            st.session_state["irf_pkg_i"] = 10.0
            st.session_state["irf_pkg_fisc"] = -3.5
            st.session_state["irf_pkg_tot"] = 0.0
            st.session_state["irf_pkg_b"] = -15.0
            st.rerun()
        if pr2.button("🌾 Shock Externo / Sequía", key="btn_irf_pr2", use_container_width=True, help="Términos de Intercambio -18% + Tensión Cambiaria"):
            st.session_state["irf_pkg_q"] = 15.0
            st.session_state["irf_pkg_i"] = 5.0
            st.session_state["irf_pkg_fisc"] = 0.0
            st.session_state["irf_pkg_tot"] = -18.0
            st.session_state["irf_pkg_b"] = 20.0
            st.rerun()
        if pr3.button("🏛️ Endurecimiento Monetario", key="btn_irf_pr3", use_container_width=True, help="Suba de Tasa 15% + Disciplina Fiscal -2%"):
            st.session_state["irf_pkg_q"] = 0.0
            st.session_state["irf_pkg_i"] = 15.0
            st.session_state["irf_pkg_fisc"] = -2.0
            st.session_state["irf_pkg_tot"] = 0.0
            st.session_state["irf_pkg_b"] = -10.0
            st.rerun()
        if pr4.button("⚡ Corrida / Salto Brecha", key="btn_irf_pr4", use_container_width=True, help="Salto Brecha CCL 35% + Tasa 8%"):
            st.session_state["irf_pkg_q"] = 10.0
            st.session_state["irf_pkg_i"] = 8.0
            st.session_state["irf_pkg_fisc"] = 0.0
            st.session_state["irf_pkg_tot"] = 0.0
            st.session_state["irf_pkg_b"] = 35.0
            st.rerun()
        if pr5.button("🔄 Reiniciar Shocks", key="btn_irf_pr5", use_container_width=True, help="Reiniciar todas las magnitudes a 0"):
            st.session_state["irf_pkg_q"] = 0.0
            st.session_state["irf_pkg_i"] = 0.0
            st.session_state["irf_pkg_fisc"] = 0.0
            st.session_state["irf_pkg_tot"] = 0.0
            st.session_state["irf_pkg_b"] = 0.0
            st.rerun()

        col_q, col_i, col_f, col_tot, col_b = st.columns(5)
        with col_q:
            pkg_q = st.number_input(
                "Salto Cambiario (eps_q %):",
                -50.0, 150.0,
                value=float(st.session_state.get("irf_pkg_q", 10.0)),
                step=1.0,
                key="irf_pkg_q_in",
            )
        with col_i:
            pkg_i = st.number_input(
                "Tasa BCRA (eps_i pb/%):",
                -30.0, 50.0,
                value=float(st.session_state.get("irf_pkg_i", 5.0)),
                step=0.5,
                key="irf_pkg_i_in",
            )
        with col_f:
            pkg_f = st.number_input(
                "Gasto Fiscal (eps_fisc % PIB):",
                -15.0, 15.0,
                value=float(st.session_state.get("irf_pkg_fisc", -2.0)),
                step=0.5,
                key="irf_pkg_fisc_in",
            )
        with col_tot:
            pkg_tot = st.number_input(
                "Términos Intercambio (eps_tot %):",
                -40.0, 40.0,
                value=float(st.session_state.get("irf_pkg_tot", 0.0)),
                step=1.0,
                key="irf_pkg_tot_in",
            )
        with col_b:
            pkg_b = st.number_input(
                "Brecha CCL (eps_b %):",
                -50.0, 100.0,
                value=float(st.session_state.get("irf_pkg_b", 0.0)),
                step=2.0,
                key="irf_pkg_b_in",
            )

        st.session_state["irf_pkg_q"] = pkg_q
        st.session_state["irf_pkg_i"] = pkg_i
        st.session_state["irf_pkg_fisc"] = pkg_f
        st.session_state["irf_pkg_tot"] = pkg_tot
        st.session_state["irf_pkg_b"] = pkg_b

        for k_s, v_s in [("eps_q", pkg_q), ("eps_i", pkg_i), ("eps_fisc", pkg_f), ("eps_tot", pkg_tot), ("eps_b", pkg_b)]:
            if abs(v_s) > 1e-4:
                irf_shock_dict[k_s] = float(v_s)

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
        p_school = s_bundle.get("params", st.session_state["school_params"].get(s_code, st.session_state["params"]))
        Z_all, _, _ = mdl.extended_observable_matrix(p_school, st.session_state["steady_state"])

        if irf_shock_dict:
            eps_vec = map_semantic_shocks_to_model(irf_shock_dict, mdl.shock_names)
            irf_states = compute_composite_irf(sol, eps_vec, irf_h)
        else:
            irf_states = np.zeros((irf_h, mdl.n_states))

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

    if any(c in comp_forecast["schools"] for c in ("TANK_MS", "TANK_3S")):
        _sec_vars = ["pib_total", "pib_agro_min", "pib_no_transable"]
        if "TANK_3S" in comp_forecast["schools"] and "pib_industria" in NUMERIC_OBS_COLUMNS:
            _sec_vars.append("pib_industria")
        st.markdown("##### 🌾 Descomposición Sectorial de Actividad (VAB Transable 22% | No Transable 78% | Industria 15%)")
        _fig_sec_irf = make_subplots(
            rows=1,
            cols=len(_sec_vars),
            subplot_titles=[f"Δ {OBS_SHORT_LABELS[v]}" for v in _sec_vars],
            horizontal_spacing=0.05,
        )
        for s_code, s_bundle in comp_forecast["schools"].items():
            mdl = s_bundle["model"]
            sol = s_bundle["solution"]
            p_school = s_bundle.get("params", st.session_state["school_params"].get(s_code, st.session_state["params"]))
            Z_all, _, _ = mdl.extended_observable_matrix(p_school, st.session_state["steady_state"])
            if irf_shock_dict:
                eps_vec = map_semantic_shocks_to_model(irf_shock_dict, mdl.shock_names)
                irf_states = compute_composite_irf(sol, eps_vec, irf_h)
            else:
                irf_states = np.zeros((irf_h, mdl.n_states))
            irf_obs_all = irf_states @ Z_all.T
            for idx_v, v_name in enumerate(_sec_vars):
                col_j = NUMERIC_OBS_COLUMNS.index(v_name)
                _fig_sec_irf.add_trace(
                    go.Scatter(
                        x=t_irf,
                        y=irf_obs_all[:, col_j],
                        mode="lines+markers",
                        name=mdl.short_name,
                        line=dict(color=mdl.color, width=2.4),
                        marker=dict(size=5),
                        showlegend=(idx_v == 0),
                    ),
                    row=1,
                    col=idx_v + 1,
                )
        for idx_v in range(len(_sec_vars)):
            _fig_sec_irf.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=1, col=idx_v + 1)
        _fig_sec_irf.update_layout(
            height=290,
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="left", x=0),
            margin=dict(l=25, r=25, t=60, b=20),
        )
        st.plotly_chart(_fig_sec_irf, use_container_width=True, key="fig_irf_sectoral_tank_ms")

    if "TANK_3S" in comp_forecast["schools"]:
        st.markdown("##### 🏭 Descomposición Interna `TANK_3S`: 3 Sectores (`y_serv`, `y_ind`, `y_prim`) y 2 Curvas de Phillips (`pi_nt`, `pi_t`)")
        _b3s = comp_forecast["schools"]["TANK_3S"]
        _m3s = _b3s["model"]
        _s3s = _b3s["solution"]
        if irf_shock_dict:
            _eps3s = map_semantic_shocks_to_model(irf_shock_dict, _m3s.shock_names)
            _st3s = compute_composite_irf(_s3s, _eps3s, irf_h)
        else:
            _st3s = np.zeros((irf_h, _m3s.n_states))
        _fig_3s = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=[
                "Actividad por Sector (Servicios 63% | Industria 15% | Primario 22%)",
                "Curvas de Phillips Sectoriales (IPC No Transable vs. IPC Transable)",
            ],
            horizontal_spacing=0.08,
        )
        for _sname, _slbl, _scol in [
            ("y_serv", "Servicios Puros (63%)", "#2563eb"),
            ("y_ind", "Industria Manufacturera (15%)", "#0d9488"),
            ("y_prim", "Primario Exportador (22%)", "#16a34a"),
        ]:
            _si = _m3s.state_names.index(_sname)
            _fig_3s.add_trace(
                go.Scatter(x=t_irf, y=_st3s[:, _si], mode="lines+markers", name=_slbl, line=dict(color=_scol, width=2.4), marker=dict(size=5)),
                row=1, col=1,
            )
        for _sname, _slbl, _scol, _sdash in [
            ("pi_nt", "Núcleo No Transable (pi_nt)", "#7c3aed", "solid"),
            ("pi_t", "Núcleo Transable (pi_t)", "#dc2626", "solid"),
            ("pi_reg", "Tarifas / Regulados (pi_reg)", "#f59e0b", "dot"),
            ("pi", "IPC Total Ponderado (pi)", "#0f172a", "dash"),
        ]:
            _si = _m3s.state_names.index(_sname)
            _fig_3s.add_trace(
                go.Scatter(x=t_irf, y=_st3s[:, _si], mode="lines+markers", name=_slbl, line=dict(color=_scol, width=2.2, dash=_sdash), marker=dict(size=4)),
                row=1, col=2,
            )
        _fig_3s.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=1, col=1)
        _fig_3s.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=1, col=2)
        _fig_3s.update_layout(
            height=300,
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0),
            margin=dict(l=25, r=25, t=65, b=20),
        )
        st.plotly_chart(_fig_3s, use_container_width=True, key="fig_irf_internal_tank_3s")

    # --------------------------------------------------------------------------
    # Panel Explicativo Conceptual: Mecanismos Estructuralistas y Escuelas Macroeconómicas
    # --------------------------------------------------------------------------
    st.divider()
    st.markdown("#### 📖 Fundamentos Teóricos y Mecanismos de Transmisión Dinámica")
    c_exp_sch, _ = st.columns([1.5, 2])
    with c_exp_sch:
        irf_school_inspect = st.selectbox(
            "Seleccionar Escuela Económica para Inspección Conceptual:",
            options=list(comp_forecast["schools"].keys()),
            index=0,
            format_func=lambda c: comp_forecast["schools"][c]["model"].name,
            key="irf_school_conceptual_select",
        )

    if irf_school_inspect == "PK_SFC":
        st.markdown(
            """
            <div style="background-color: #fef2f2; border-left: 5px solid #dc2626; padding: 16px 20px; border-radius: 8px; border: 1px solid #fecaca; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #991b1b; margin-bottom: 8px;">
                    🏛️ Escuela 5: PostKeynesiano SFC (Díaz-Alejandro, Mark-up Frenkel & Consistencia Stock-Flujo)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Efecto Díaz-Alejandro (Devaluación Contractiva por Caída de Masa Salarial):</b><br>
                            Siguiendo a <i>Díaz-Alejandro (1963)</i> y <i>Krugman & Taylor (1978)</i>, una depreciación cambiaria redistribuye regresivamente el ingreso desde los asalariados (cuya propensión marginal a consumir ronda 0.90–1.00) hacia exportadores primarios y perceptores de rentas (con menor propensión marginal al gasto doméstico). Al licuarse la masa salarial real (<code>w_real &lt; 0</code>), el consumo privado y las ventas domésticas se desploman, induciendo una contracción transitoria del producto interno (<code>y_gap &lt; 0</code> en \(t=1..3\)) en lugar de una reactivación automática.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Dinámica de Reservas y Curva J (Compresión de Importaciones en \(t=2..4\)):</b><br>
                            Las reservas netas no saltan inmediatamente en el impacto (\(t=1\)): el encarecimiento en pesos de los contratos de importación vigentes y las deudas en moneda extranjera (efecto precio perverso \(-\chi_{\text{costo}} \Delta e_t\)) neutraliza las ganancias comerciales iniciales (Curva J). Es recién a partir de \(t=2..4\) cuando el desplome del PIB comprime drásticamente las cantidades importadas (elasticidad ingreso \(\eta_m \ge 1.90\)), generando un superávit comercial por recesión que recompone genuinamente las Reservas Internacionales Netas (<code>delta_nfa &gt; 0</code>).
                        </li>
                        <li>
                            <b>3. Puja Distributiva e Inercia Contractual sin Creación Mágica de Salario Real:</b><br>
                            Los precios se fijan por mark-up sobre costos con inercia indexatoria (\(\omega_{\text{inercia}} = 0.50\), \(\alpha_w = 0.40\), \(\alpha_e = 0.35\), \(\alpha_m = 0.25\); <i>Frenkel, 1983; Blecker, 2002</i>). Las paritarias salariales reaccionan con rezago contractual; bajo la regla de consistencia estricta \(\Delta w\_real_t = \hat{w}_t - \pi_t\), una devaluación pura nunca puede generar ganancias netas de poder adquisitivo. El salario real cae en \(t=1..2\) y converge de forma estrictamente monótona y asintótica hacia 0 (<code>w_real &le; 0</code> en todo el horizonte, sin cruzar jamás a terreno positivo).
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "QPM_AR":
        st.markdown(
            """
            <div style="background-color: #eff6ff; border-left: 5px solid #2563eb; padding: 16px 20px; border-radius: 8px; border: 1px solid #dbeafe; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #1e40af; margin-bottom: 8px;">
                    🏛️ Escuela 1: QPM-AR (Línea Base FPAS de Banca Central adaptada a Economía Bimonetaria y Crawling Peg)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Arquitectura Canónica del FPAS de Banca Central (Berg, Karam & Laxton, 2006; Benes et al., 2014):</b><br>
                            El modelo estándar de proyección trimestral integra cuatro bloques microfundamentados en espacio de estados:
                            Curva IS abierta con suavización intertemporal, Curva de Phillips híbrida con anclaje de expectativas,
                            Paridad Descubierta de Tasas (UIP) modificada y Regla de Política de Taylor con suavizamiento de tasa nominal (\(\\rho_i = 0.60\)).
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Canal de Absorción Salarial y Devaluación Contractiva (\(\\beta_w \\, w\\_real_t\)):</b><br>
                            Siguiendo las regularidades empíricas de economías en desarrollo y la literatura bimonetaria (<i>Castillo, Montoro & Tuesta, 2013; Escudé, 2012</i>),
                            la curva IS incorpora el poder adquisitivo del salario real urbano formal (\(\\beta_w = 0.07\)). Ante un salto cambiario oficial (\(\\varepsilon_q &gt; 0\)),
                            la licuación inmediata del salario real (\(w\\_real_t &lt; 0\)) deprime el gasto de los hogares, generando una contracción de corto plazo del PIB
                            en lugar del estímulo expansivo del modelo de sustitución intertemporal puro.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Inercia Inflacionaria Argentina y Erradicación de Deflación Espuria:</b><br>
                            La curva de Phillips incorpora una inercia retrospectiva contractual de paritarias y tarifas (\(a_1 = 0.52 \\ge 0.45\)) y un pass-through cambiario
                            ponderado por el tipo de cambio oficial mayorista y la brecha financiera CCL (\(a_3 = 0.23, a_4 = 0.043\)). La persistencia de costos importados
                            y contractuales supera a la fuerza desinflacionaria de la brecha recesiva, garantizando que la inflación se mantenga <b>estrictamente positiva (\(\\pi_t \\ge 0\))</b>
                            en todo el horizonte sin oscilaciones deflacionarias artificiales.
                        </li>
                        <li>
                            <b>4. Regla Mixta con Miedo a Flotar, Dominancia Cuasifiscal y Balanza de Pagos:</b><br>
                            El BCRA interviene frente al desvío del tipo de cambio oficial (\(\\phi_q = 0.25\)) coordinando la tasa de interés con el ritmo de <i>crawling peg</i>,
                            al tiempo que la restricción presupuestaria consolidada internaliza el costo de esterilización cuasifiscal (\(\\theta_{\\text{qf}} = 0.10\)).
                            La Balanza de Pagos impone un cierre estricto donde la contracción de la demanda comprime importaciones con elasticidad \(\\varepsilon_{M,Y} \\ge 1.90\),
                            asegurando acumulación genuina de reservas internacionales netas (\(\\Delta\\text{RIN}_1 \\approx +2.75\) USD Miles de Millones (bn)).
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "SOE_MULTI":
        st.markdown(
            """
            <div style="background-color: #ecfdf5; border-left: 5px solid #059669; padding: 16px 20px; border-radius: 8px; border: 1px solid #d1fae5; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #065f46; margin-bottom: 8px;">
                    🌾 Escuela 2: SOE-Multisectorial (Agro Pampa Húmeda, Vaca Muerta y Minería vs. Mercado Interno No Transable)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Conflicto de Precios Relativos Transables vs. No Transables (\(P_T\) en dólares vs. \(P_N\) en pesos):</b><br>
                            El modelo dual (<i>Salter, 1959; Swan, 1960; Bruno, 1976</i>) desacopla la economía en dos esferas con regímenes de fijación de precios opuestos:
                            el <b>Sector Transable (\(T\))</b> (Agro, Hidrocarburos no convencionales de Vaca Muerta y Minería, \(\\omega_{\\text{prim}} = 0.22, \\gamma_T = 0.38\)) es tomador de precios internacionales en moneda extranjera (\(P_T^*\)), por lo que una devaluación del tipo de cambio oficial (\(\\Delta e_t\)) se traslada <b>1:1 de inmediato</b> a la inflación transable (\(\\pi_{T,t}\)). En contraste, el <b>Sector No Transable (\(N\))</b> (Servicios urbanos, Construcción, Comercio local) fija precios por mark-up doméstico sobre salarios con inercia contractual (\(\\omega_N \\ge 0.50\)). El precio relativo \(p_{\\text{rel}} = P_T / P_N\) altera drásticamente la distribución del ingreso en favor de los exportadores y en detrimento de la canasta salarial urbana.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Dinámica Salarial y Efecto Balassa-Samuelson Inverso (Devaluación Contractiva Díaz-Alejandro):</b><br>
                            En Argentina opera el mecanismo de devaluación contractiva de <i>Díaz-Alejandro (1963)</i> y <i>Frenkel & Rapetti (2012)</i>: la canasta de consumo salarial es intensiva en bienes transables (alimentos, energía). Al devaluar, el salto inmediato de \(\\pi_{T,t}\) empuja la inflación general (\(\\pi_t\)) muy por encima del reajuste paritario rezagado (\(\\hat{w}_t\)), provocando una <b>fuerte contracción del salario real (\(w\\_real_t &lt; 0\)) en \(t=1..3\)</b> (piso en \(-8.9\\%\) en \(t=3\)). Dado que la demanda de no transables depende centralmente del poder adquisitivo salarial (\(\\beta_w = 0.25\)), la actividad urbana se desploma (\(y\\_dom_t &lt; 0\)), generando recesión interna de corto plazo mientras la inflación se mantiene <b>estrictamente positiva (\(\\pi_t \\ge 0\))</b> sin deflación espuria.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Shock en Términos de Intercambio (Soja, Vaca Muerta, Minería) y Cierre Fiscal:</b><br>
                            Un shock positivo en los precios internacionales de exportación (\(\\varepsilon_{\\text{tot}} &gt; 0\)) expande directamente la producción primaria (\(\\hat{y}_T = +3.6\\%\)) y aporta divisas comerciales genuinas al Banco Central (\(\\phi_{\\text{tot}} = 0.18\)). A través de la recaudación de retenciones aduaneras (derechos de exportación DEX, \(\\tau_{\\text{dex}} = 0.06\)), el auge de commodities fortalece de forma automática el superávit primario del Tesoro, aliviando la restricción externa sin requerir un ajuste contractivo del mercado interno.
                        </li>
                        <li>
                            <b>4. Cierre Estricto de Balanza de Pagos y Compresión Importadora de No Transables (\(\\varepsilon_{M,Y} \\ge 1.90\)):</b><br>
                            El drenaje importador está fuertemente atado a la absorción doméstica no transable (\(\\mu_{\\text{imp}} \\approx 0.43\)). Ante una devaluación oficial, la recesión del mercado interno desploma elásticamente las importaciones de insumos y bienes finales, generando un <b>inmediato superávit en divisas (\(\\Delta\\text{RIN}_1 \\approx +3.8\) USD Miles de Millones (bn); \(+5.3\) USD Miles de Millones (bn) en \(t=2\))</b>. Esta acumulación neta de reservas comprime endógenamente la prima de riesgo soberana (\(\\Delta\\widehat{\\text{embi}}_t = -0.18\\,\\Delta\\text{RIN}_t\)), estabilizando la brecha cambiaria y recomponiendo la solvencia externa del BCRA.
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "TANK_AR":
        st.markdown(
            """
            <div style="background-color: #fffbeb; border-left: 5px solid #d97706; padding: 16px 20px; border-radius: 8px; border: 1px solid #fef3c7; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #92400e; margin-bottom: 8px;">
                    👥 Escuela 3: TANK-AR (Agentes Hand-to-Mouth, Precios Calvo-Galí-Gertler y Estanflación Bimonetaria)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Precios Escalonados Calvo (1983) con Indexación Galí & Gertler (1999):</b><br>
                            Las firmas reoptimizan precios con probabilidad trimestral \(1 - \\theta = 0.55\) (contratos de ~5.5 meses adaptados a regímenes de inflación moderada-alta) y una fracción \(\\omega = 0.55\) indexa a la inflación rezagada (\(\\pi_{t-1}\)). Esto genera coeficientes estructurales \(\\gamma_b = 0.51\) y \(\\gamma_f = 0.41\), asegurando alta persistencia inflacionaria sin caer en indeterminancia.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Mecánica Distributiva Heterogénea e Hipoteca al Consumo Hand-to-Mouth:</b><br>
                            Siguiendo a <i>Campbell & Mankiw (1989)</i> y <i>Galí, López-Salido & Vallés (2007)</i>, el \(45\\%\) de los hogares son <b>Hand-to-Mouth (H2M)</b>: sin acceso a crédito ni ahorro en divisas, consumen íntegramente su ingreso corriente (\(c_{h2m, t} = w\\_real_t + l_t\)). Al devaluar, la licuación paritaria (\(w\\_real &lt; 0\)) destruye directamente el consumo asalariado, induciendo una contracción inmediata del PIB (efecto <i>Díaz-Alejandro, 1963</i>) en lugar del estímulo expansivo del modelo ricardiano puro.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Por qué la Recesión genera Estanflación y No Deflación en una Economía Bimonetaria:</b><br>
                            En el marco bimonetario argentino, los insumos importados, la energía y el costo de reposición de inventarios (\(\\alpha_{imp} = 0.40\)) elevan el costo marginal real (\(mc_t\)). El shock de costos (\(\\kappa_e \\, q\\_gap_t\)) y la inercia contractual (\(\\gamma_b \\, \\pi_{t-1}\)) superan holgadamente la fuerza desinflacionaria de la brecha recesiva (\(\\kappa_y |y\\_gap_t|\)). Por ello, la inflación se mantiene <b>estrictamente positiva (\(\\pi_t \\ge 0\))</b>, convergiendo suavemente a 0 desde arriba y descartando la deflación espuria.
                        </li>
                        <li>
                            <b>4. Curva J y Balanza de Pagos (\(t=1\) vs \(t=2..5\)):</b><br>
                            En \(t=1\), el encarecimiento en pesos de las importaciones comprometidas (término Curva J \(-\\chi_j \\Delta e_t\)) neutraliza el flujo externo inicial (\(\\Delta rin_1 \\approx +0.20\) USD Miles de Millones (bn)). Es recién a partir de \(t=2..5\) cuando la contracción de la demanda absorbe el shock con una elasticidad importadora \(\\eta_m = 2.15 \\ge 1.90\), permitiendo una robusta y sostenida acumulación de reservas internacionales netas.
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "TANK_MS":
        st.markdown(
            """
            <div style="background-color: #fff7ed; border-left: 5px solid #ea580c; padding: 16px 20px; border-radius: 8px; border: 1px solid #ffedd5; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #9a3412; margin-bottom: 8px;">
                    🌾👥 Escuela 3B: TANK-2S Multisectorial (`TANK_MS` — VAB Transable 22% + No Transable HtM 78%)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Descomposición Sectorial Exacta sobre Microfundamentos TANK:</b><br>
                            Evolución directa de <code>TANK_AR</code> (<code>N=13, M=12, K=11</code>) que particiona la actividad real en
                            <b>VAB Transable Primario (Agro/Energía/Minería, \(\\omega_{\\text{prim}} = 22\\%\))</b> y
                            <b>VAB No Transable Doméstico (Industria/Comercio/Construcción/Servicios, \(78\\%\))</b>,
                            cumpliendo la identidad contable exacta \(\\hat{y}_t = (1-\\omega_{\\text{prim}})\\hat{y}_t^{\\text{dom}} + \\omega_{\\text{prim}}\\hat{y}_t^{\\text{prim}} + g_{\\text{pot},t}\).
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Bloque No Transable con Hogares Hand-to-Mouth (\(\\lambda_{\\text{htm}}\\)) y Precios Calvo-Galí-Gertler:</b><br>
                            El \(78\\%\) urbano del VAB absorbe los shocks de tasa real (\(-r_{\\text{is}}\\)), ingreso laboral Hand-to-Mouth (\(w\\_real_t\)), impulso fiscal y tipo de cambio real, preservando el canal de devaluación contractiva de <i>Díaz-Alejandro (1963)</i> y la persistencia inflacionaria (\(\\theta_{\\text{calvo}}, \\omega_{\\text{index}}\\)).
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Bloque Transable (Agro/Vaca Muerta/Minería) Desacoplado de la Tasa Local:</b><br>
                            El sector primario exportador (\(\\hat{y}_t^{\\text{prim}}\)) responde a los Términos de Intercambio (\\(\\theta_{\\text{tot,prim}} \\widehat{tot}_t\\)), la competitividad real rezagada (\\(\\hat{q}_{t-1}\\)) y perturbaciones sectoriales propias (\\(\\varepsilon_t^{\\text{agro}}\\)), sin responder a la tasa de interés doméstica.
                        </li>
                        <li>
                            <b>4. Cierre Externo Sectorial e Histéresis de Tendencia (<code>g_pot</code>):</b><br>
                            La acumulación de reservas netas combina las exportaciones primarias (\(+0.28\\hat{y}_t^{\\text{prim}}\)) con la compresión importadora impulsada por la demanda interna no transable (\(-0.20\\eta_m\\hat{y}_t^{\\text{dom}}\)), y soporta histéresis tendencial compartida cuando <code>g_pot</code> está activo en la barra lateral.
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "TANK_3S":
        st.markdown(
            """
            <div style="background-color: #f0fdfa; border-left: 5px solid #0f766e; padding: 16px 20px; border-radius: 8px; border: 1px solid #ccfbf1; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #115e59; margin-bottom: 8px;">
                    🏭🌾 Escuela 3C: TANK-3S 3 Sectores + 2 Curvas de Phillips (`TANK_3S` — Servicios 63% + Industria 15% + Primario 22%)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Separación Explícita de la Industria Manufacturera, 5 Bloques IPC y Cierre Stock-Flujo (<code>N=20, M=19, K=14</code>):</b><br>
                            Desdobla el VAB No Transable en <b>Servicios Puros (\\(63\\%\\), <code>y_serv</code>)</b> e <b>Industria Manufacturera (\\(15\\%\\), <code>y_ind</code>)</b>, manteniendo el <b>Sector Primario Exportador (\\(22\\%\\), <code>y_prim</code>)</b>. Cumple la identidad contable exacta \\(\\hat{y}_t = 0.63\\hat{y}_t^{\\text{serv}} + 0.15\\hat{y}_t^{\\text{ind}} + 0.22\\hat{y}_t^{\\text{prim}} + g_{\\text{pot},t}\\).
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Industria con Doble Exposición (Demanda Interna HtM vs. Competitividad / Sustitución de Importaciones):</b><br>
                            En \\(t=0\\), una devaluación o suba de tasa contrae la industria por costos de insumos importados y caída del salario real HtM; pero en \\(t \\ge 1\\) el tipo de cambio real (\\(+\\eta_{\\text{ind},q}\\hat{q}_{t-1}\\)) activa sustitución de importaciones y exportaciones MOI, mientras que una apreciación cambiaria golpea directamente al margen industrial.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Curvas de Phillips Sectoriales Observables (Bienes, Servicios y Regulados):</b><br>
                            Filtra directamente en Kalman las 5 series de precios: <b>IPC Bienes (<code>pi_t</code>)</b>, <b>IPC Servicios (<code>pi_nt</code>)</b>, <b>IPC Núcleo (<code>pi_core</code>)</b>, <b>IPC Regulados (<code>pi_reg</code>)</b> e <b>IPC Total (<code>pi</code>)</b>, capturando el diferencial de pass-through cambiario e inercia salarial.
                        </li>
                        <li>
                            <b>4. Cierre Stock-Flujo de Solvencia (Deuda/PIB) y Liquidez (Stock RIN):</b><br>
                            Incorpora ecuaciones explícitas de acumulación para <b>Deuda Pública Bruta / PIB (<code>d_pib</code>)</b> y <b>Stock de Reservas Netas (<code>rin_stock</code>)</b> que retroalimentan la prima soberana (EMBI) y la paridad cambiaria (UIP), preservando los 3 stress-tests estructurales.
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif irf_school_inspect == "HANK_LITE":
        st.markdown(
            """
            <div style="background-color: #faf5ff; border-left: 5px solid #7c3aed; padding: 16px 20px; border-radius: 8px; border: 1px solid #f3e8ff; margin-top: 8px;">
                <div style="font-weight: 700; font-size: 1.05rem; color: #5b21b6; margin-bottom: 8px;">
                    ⚡ Escuela 4: HANK-Lite Bimonetario (Acelerador Financiero, Descalce Patrimonial y Portafolio CCL)
                </div>
                <div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">
                    <ul>
                        <li style="margin-bottom: 8px;">
                            <b>1. Descalce Patrimonial y Efecto Hoja de Balance (Calvo, Izquierdo & Talvi, 2003):</b><br>
                            En una economía con pasivos dolarizados y flujos de ingresos en pesos, una devaluación del tipo de cambio oficial (\(q\\_gap &gt; 0\)) deteriora bruscamente la posición de riqueza neta de las empresas y del Estado. A través del acelerador financiero (<i>Bernanke, Gertler & Gilchrist, 1999</i>), el salto cambiario tensa inicialmente el riesgo soberano (\(embi_t\)), encareciendo el crédito corporativo y frenando la inversión productiva de corto plazo.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>2. Por qué la Brecha CCL y el EMBI Condicionan la Efectividad de la Tasa de Interés:</b><br>
                            Los agentes con capacidad de ahorro arbitran entre depósitos remunerados en moneda local (\(i_t\)) y dólares financieros libres (\(ccl_t\)) según el diferencial \(spread\\_ccl_t = \\mathbb{E}_t[\\Delta ccl_{t+1}] + embi_t - (i_t - \\pi_{t+1}^e)\). Si el riesgo país es elevado o las expectativas de devaluación son agudas, subas en la tasa de política del BCRA resultan impotentes para contener la brecha cambiaria, forzando primas de tasa real extraordinarias que dañan la solvencia cuasifiscal.
                        </li>
                        <li style="margin-bottom: 8px;">
                            <b>3. Costos Financieros de Capital de Trabajo y Ausencia de Deflación:</b><br>
                            Las firmas financian nóminas e insumos mediante crédito bancario de corto plazo (\(\\alpha_{fin} [i_t - \\pi_t]\)). Las altas tasas de política requeridas para estabilizar la brecha, combinadas con los costos de reposición de insumos transables (\(\\alpha_{imp} = 0.38\)), ejercen un empuje de costos (cost-push) que supera la presión desinflacionaria de la recesión. Por ello, la inflación se mantiene <b>estrictamente positiva (\(\\pi_t \\ge 0\))</b>, erradicando oscilaciones deflacionarias espurias.
                        </li>
                        <li>
                            <b>4. Curva J y Dinámica Asintótica del TCR y Reservas Netas:</b><br>
                            En \(t=1\), el efecto precio perverso de las importaciones dolarizadas comprometidas neutraliza el superávit inicial (\(\\Delta rin_1 \\approx +0.28\) USD Miles de Millones (bn)). A partir de \(t=2..5\), el desplome de la absorción interna (\(\\eta_m = 1.95 \\ge 1.90\)) revierte la cuenta corriente, permitiendo acumular reservas (\(\\Delta rin &gt; +3.5\) USD Miles de Millones (bn)) y comprimiendo el EMBI. El TCR (\(rer_t\)) converge suavemente hacia el equilibrio sin registrar sobreapreciaciones cíclicas artificiales bajo cero.
                        </li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ==============================================================================
# PESTAÑA 3: SANDBOX INTERACTIVO DE CALIBRACIÓN PARAMÉTRICA POR ESCUELA
# ==============================================================================
with tabs[2]:
    st.subheader("🎛️ Sandbox Interactivo de Calibración Paramétrica por Modelo")
    st.caption(
        "Modifica en memoria los parámetros estructurales de los modelos activos "
        "y audita su efecto inmediato sobre estabilidad Blanchard-Kahn/Lyapunov, funciones impulso-respuesta (IRFs), "
        "proyecciones 2026Q4–2028Q4 y desempeño histórico."
    )

    c_p3_mem1, c_p3_mem2 = st.columns([1.3, 1.7])
    with c_p3_mem1:
        hist_trimestres_all = (
            [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
            if "df_hist" in st.session_state
            else ["2020Q1", "2024Q1"]
        )
        cur_p3_mem = st.session_state.get("tab3_mem_ref", hist_trimestres_all[-1])
        idx_p3 = (
            hist_trimestres_all.index(cur_p3_mem)
            if cur_p3_mem in hist_trimestres_all
            else len(hist_trimestres_all) - 1
        )
        tab3_mem_ref = st.selectbox(
            "📅 Trimestre de Memoria / Referencia en Sandbox:",
            options=hist_trimestres_all,
            index=idx_p3,
            key="tab3_mem_ref_sel",
            help="Trimestre histórico tomado como referencia empírica para contrastar las calibraciones y parámetros del Sandbox.",
        )
        if tab3_mem_ref != st.session_state.get("tab3_mem_ref"):
            st.session_state["tab3_mem_ref"] = tab3_mem_ref
            st.rerun()
    with c_p3_mem2:
        st.caption(f"📌 **Referencia Histórica en Sandbox:** Anclado a observaciones de **{tab3_mem_ref}**.")

    if st.button(
        "⚡ Cargar Calibración Optimizada por Algoritmo (2024–2026)",
        use_container_width=True,
        type="primary",
        key="btn_load_calibrated_regime_2026",
    ):
        try:
            if os.path.exists(CALIBRATED_REGIME_2026_FILE):
                with open(CALIBRATED_REGIME_2026_FILE, "r", encoding="utf-8") as f_cal:
                    cal_payload = json.load(f_cal)
            else:
                cal_payload = calibrate_all_schools(
                    dataset_path=DATA_MASTER_PATH,
                    json_out_path=CALIBRATED_REGIME_2026_FILE,
                )

            apply_uploaded_calibration_json(cal_payload)
            st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
            st.session_state["cal_upload_digest"] = ""

            rhos_live = {
                m.code: round(
                    float(check_stability(m, st.session_state["school_params"][m.code])["spectral_radius"]),
                    4,
                )
                for m in active_models
            }
            summary_map = cal_payload.get("summary_by_school", {})
            _red_vals = [float(summary_map[m.code]["rmse_reduction_pct"]) for m in active_models if m.code in summary_map]
            if _red_vals:
                mean_red = float(np.mean(_red_vals))
                per_school_red = {
                    m.code: round(float(summary_map[m.code]["rmse_reduction_pct"]), 2)
                    for m in active_models
                    if m.code in summary_map
                }
            else:
                mean_red = float(cal_payload.get("mean_rmse_reduction_pct", 0.0))
                per_school_red = {}

            st.session_state["calibrated_regime_banner"] = {
                "window": str(cal_payload.get("regime_window", "2024Q1-2026Q3")),
                "mean_rmse_reduction_pct": round(mean_red, 2),
                "max_rho": round(max(rhos_live.values()), 4),
                "rhos": rhos_live,
                "per_school_red": per_school_red,
            }
            save_v3_state()
            st.toast("Calibración optimizada (2024–2026) cargada en los modelos activos.", icon="⚡")
            st.rerun()
        except Exception as exc:
            st.error(f"Error al cargar la calibración optimizada 2024–2026: {exc}")

    if st.session_state.get("calibrated_regime_banner"):
        b_info = st.session_state["calibrated_regime_banner"]
        detail_parts = [
            f"`{code}`: ρ={b_info['rhos'][code]:.4f}"
            + (f" (-{b_info['per_school_red'][code]:.1f}% RMSE)" if code in b_info.get("per_school_red", {}) else "")
            for code in b_info.get("rhos", {})
        ]
        st.success(
            f"✅ **Calibración Optimizada ({b_info['window']}) Activa en Memoria** — "
            f"Reducción media de RMSE: **{b_info['mean_rmse_reduction_pct']:.2f}%** | "
            f"Radio espectral máximo: **ρ = {b_info['max_rho']:.4f} < 0.85** "
            f"({' · '.join(detail_parts)})"
        )

    act_c1, act_c2, act_c3 = st.columns([1.15, 1.15, 1.4])
    with act_c1:
        if st.button(
            "🔄 Restablecer Valores de Fábrica / Calibración Empírica",
            use_container_width=True,
            type="secondary",
        ):
            st.session_state["params"] = _sanitize_single_param_dict(DEFAULT_PARAMS, "DSGE")
            st.session_state["school_params"] = _build_default_school_params()
            for m_obj in MODEL_REGISTRY_V3.values():
                m_obj.reset_params()
            st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
            st.session_state["cal_upload_digest"] = ""
            st.session_state["calibrated_regime_banner"] = None
            save_v3_state()
            st.toast("Calibración empírica de fábrica restablecida en los modelos activos.", icon="🔄")
            st.rerun()

    with act_c2:
        st.download_button(
            label="📥 Descargar Calibración Actual (JSON)",
            data=build_calibration_json_bytes(),
            file_name=f"calibracion_pampa_macrolab_v3_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            use_container_width=True,
        )

    with act_c3:
        up_cal_json = st.file_uploader(
            "📤 Cargar Archivo de Calibración (JSON)",
            type=["json"],
            key=f"cal_json_uploader_{st.session_state.get('sandbox_ver', 0)}",
        )
        if up_cal_json is not None:
            raw_bytes = up_cal_json.getvalue()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest != st.session_state.get("cal_upload_digest", ""):
                try:
                    parsed_cal = json.loads(raw_bytes.decode("utf-8"))
                    apply_uploaded_calibration_json(parsed_cal)
                    st.session_state["cal_upload_digest"] = digest
                    st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
                    save_v3_state()
                    st.toast("Archivo de calibración JSON cargado y aplicado en memoria.", icon="✅")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Error al procesar el archivo JSON de calibración: {exc}")

    st.divider()

    school_subtabs = st.tabs([f"{m.short_name}" for m in active_models])
    sb_ver = int(st.session_state.get("sandbox_ver", 0))

    for idx_sm, s_model in enumerate(active_models):
        with school_subtabs[idx_sm]:
            s_code = s_model.code
            cur_sp = st.session_state["school_params"][s_code]
            live_stab = check_stability(s_model, cur_sp)
            live_stress = run_stress_tests(s_model, cur_sp, st.session_state["steady_state"], horizon=8)

            b_cls_sb = (
                "badge-ok"
                if live_stab["status"] == "PASS"
                else ("badge-warn" if live_stab["status"] == "WARN" else "badge-fail")
            )
            st_cls_sb = "badge-ok" if live_stress["all_passed"] else "badge-warn"

            st.markdown(
                f'<div class="diag-card" style="border-left: 5px solid {s_model.color};">'
                f'<span style="font-weight:700; font-size:1.0rem; color:#0f172a;">{s_model.name}</span> &nbsp; '
                f'<span class="{b_cls_sb}">{live_stab["semaphore"]} | ρ(P)={live_stab["spectral_radius"]:.4f} '
                f'({live_stab["n_stable"]}/{live_stab["n_states"]})</span> &nbsp; '
                f'<span class="{st_cls_sb}">Stress-Tests: '
                f'{sum(1 for t in live_stress["tests"].values() if t["passed"])}/3 PASS</span>'
                f'<div style="font-size:0.82rem; color:#475569; margin-top:6px;">'
                f'<b>Alias Canónicos Activos:</b> '
                f'<code>omega_b={cur_sp["omega_b"]:.2f}</code> · '
                f'<code>gamma_e={cur_sp["gamma_e"]:.2f}</code> · '
                f'<code>gamma_gap={cur_sp["gamma_gap"]:.2f}</code> · '
                f'<code>rho_w={cur_sp["rho_w"]:.2f}</code> · '
                f'<code>psi_y={cur_sp["psi_y"]:.2f}</code> · '
                f'<code>eta_m={cur_sp["eta_m"]:.2f}</code>'
                f'</div></div>',
                unsafe_allow_html=True,
            )

            diag_bk = diagnose_blanchard_kahn_stability(s_model, cur_sp)
            with st.expander(f"🩺 Diagnóstico Clínico de Estabilidad y Blanchard-Kahn — {diag_bk['headline']}", expanded=(diag_bk["status"] != "PASS")):
                st.markdown(f"**Causa Raíz:** {diag_bk['root_cause']}")
                st.markdown(f"**Explicación Teórica:** {diag_bk['theoretical_explanation']}")
                if diag_bk["suggested_actions"]:
                    st.markdown("**Acciones Sugeridas:**")
                    for act in diag_bk["suggested_actions"]:
                        st.markdown(f"- {act}")
                if diag_bk["recommended_sliders"]:
                    st.markdown("**Perillas recomendadas a calibrar en los bloques inferiores:**")
                    for sl in diag_bk["recommended_sliders"]:
                        st.markdown(f"- **`{sl['param']}`** (*{sl['block']}*): **{sl['direction']}** — {sl['reason']}.")

            blocks_spec = SANDBOX_SCHOOL_BLOCKS[s_code]
            block_items = list(blocks_spec.items())
            changed_school_param = False

            for row_pair in (block_items[:2], block_items[2:]):
                b_cols = st.columns(2)
                for col_idx, (block_title, p_codes) in enumerate(row_pair):
                    with b_cols[col_idx]:
                        st.markdown(f"**{block_title}**")
                        for p_code in p_codes:
                            ps = PARAM_SPEC_MAP[p_code]
                            alias_lbl = CANONICAL_ALIAS_TAG.get(p_code)
                            tag_str = f"`{alias_lbl}` / `{p_code}`" if alias_lbl and alias_lbl != p_code else f"`{p_code}`"
                            cur_v = float(np.clip(cur_sp.get(p_code, ps.default), ps.min_val, ps.max_val))
                            new_v = st.slider(
                                f"{ps.name} ({tag_str})",
                                min_value=float(ps.min_val),
                                max_value=float(ps.max_val),
                                value=cur_v,
                                step=float(ps.step),
                                help=ps.help_text,
                                key=f"sb_sl_{s_code}_{p_code}_v{sb_ver}",
                            )
                            if abs(new_v - cur_v) > 1e-6:
                                cur_sp[p_code] = float(new_v)
                                changed_school_param = True

            if changed_school_param:
                updated_clean = _sanitize_single_param_dict(cur_sp, paradigm=s_model.paradigm)
                st.session_state["school_params"][s_code] = updated_clean
                s_model.set_params(updated_clean)
                if s_code == "QPM_AR":
                    for m_var in ("CRAWL_CEPO", "FTPL_AR"):
                        if m_var in MODEL_REGISTRY_V3:
                            var_clean = _sanitize_single_param_dict(updated_clean, MODEL_REGISTRY_V3[m_var].paradigm)
                            st.session_state["school_params"][m_var] = var_clean
                            MODEL_REGISTRY_V3[m_var].set_params(var_clean)
                save_v3_state()
                st.rerun()

            # Vista previa instantánea de respuesta dinámica (+10% salto cambiario) en la escuela activa
            fx_irf_key = live_stress["tests"]["fx_jump_10"]["irf_key"]
            t_mini = [f"T+{h}" for h in range(1, 9)]
            fig_mini = make_subplots(
                rows=1,
                cols=3,
                subplot_titles=(
                    "Salario Real w_real (%) [Shock FX +10%]",
                    "TCR rer (%) [Shock FX +10%]",
                    "Flujo RIN delta_nfa (USD bn) [Shock FX +10%]",
                ),
                horizontal_spacing=0.07,
            )
            for c_idx, k_name in enumerate(("w_real", "rer", "delta_nfa"), start=1):
                fig_mini.add_trace(
                    go.Scatter(
                        x=t_mini,
                        y=np.asarray(fx_irf_key[k_name], dtype=float),
                        mode="lines+markers",
                        name=k_name,
                        line=dict(color=s_model.color, width=2.6),
                        marker=dict(size=6),
                        showlegend=False,
                    ),
                    row=1,
                    col=c_idx,
                )
                fig_mini.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=1, col=c_idx)
            fig_mini.update_layout(
                height=265,
                template="plotly_white",
                margin=dict(l=20, r=20, t=42, b=20),
            )
            st.plotly_chart(fig_mini, use_container_width=True, key=f"sb_mini_plot_{s_code}")

    render_active_calibration_panel(
        "Sandbox",
        memory_start=tab3_mem_ref,
    )


# ==============================================================================
# PESTAÑA 4: BACKTESTING Y VALIDACIÓN HISTÓRICA RETROSPECTIVA (2020-2026)
# ==============================================================================
with tabs[3]:
    active_mem_start = st.session_state.get("global_memory_start", "2024Q1")
    bt_engine = BacktestEngine(
        df_hist=st.session_state["df_hist"],
        steady_state=st.session_state["steady_state"],
        start_quarter=active_mem_start,
        end_quarter="2026Q3",
    )

    tab_bt_hist, tab_bt_oos = st.tabs([
        "📊 Backtesting Retrospectivo Histórico (Métricas Theil y Asistente Clínico)",
        "🔬 Laboratorio de Experimentación Contrafáctica y Shocks de Política (Pseudo Out-of-Sample)",
    ])

    # --------------------------------------------------------------------------
    # SUBPESTAÑA 1: LABORATORIO DE EXPERIMENTACIÓN CONTRAFÁCTICA Y SHOCKS DE POLÍTICA
    # --------------------------------------------------------------------------
    with tab_bt_oos:
        # Aplicar actualizaciones de widgets encoladas por importación de JSON ANTES de instanciar widgets
        _pend_w = st.session_state.pop("_pending_oos_widget_updates", None)
        if isinstance(_pend_w, dict):
            for _wk, _wv in _pend_w.items():
                st.session_state[_wk] = _wv

        st.subheader("🔬 Laboratorio de Experimentación Contrafáctica y Shocks de Política (Pseudo Out-of-Sample)")
        if st.session_state.get("exp_applied_notice"):
            st.success(st.session_state["exp_applied_notice"])
        st.caption(
            "Permite seleccionar **cualquier trimestre histórico** como fecha de corte e inyectar "
            "**shocks de política económica o eventos exógenos** (salto cambiario, ajuste fiscal, suba de tasas, sequía, brecha) "
            "con magnitudes y persistencias personalizadas, contrastando las respuestas dinámicas de los modelos activos "
            "frente a la **realidad observada de la economía argentina (INDEC / BCRA)**."
        )

        hist_trimestres_all = (
            [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
            if "df_hist" in st.session_state
            else ["2020Q1", "2024Q1"]
        )

        # 1. Barra de control: Selección flexible de Corte, Memoria y Horizonte
        avail_cutoffs = hist_trimestres_all[2:] if len(hist_trimestres_all) > 2 else hist_trimestres_all
        cur_cutoff = st.session_state.get("oos_sel_cutoff_val", "2024Q4" if "2024Q4" in avail_cutoffs else avail_cutoffs[-1])
        idx_cut_def = avail_cutoffs.index(cur_cutoff) if cur_cutoff in avail_cutoffs else len(avail_cutoffs) - 1

        c_cut, c_mem, c_hor = st.columns([1.4, 1.3, 1.3])
        with c_cut:
            sel_cutoff = st.selectbox(
                "📅 Fecha de Corte (Origen del Experimento):",
                options=avail_cutoffs,
                index=idx_cut_def,
                key="oos_sel_cutoff",
                help="Trimestre histórico donde se congela la información empírica y se inician las proyecciones.",
            )
            st.session_state["oos_sel_cutoff_val"] = sel_cutoff

        idx_full_cut = hist_trimestres_all.index(sel_cutoff)
        clean_cut = sel_cutoff.split()[0]
        avail_oos_mem = hist_trimestres_all[:idx_full_cut] if idx_full_cut > 0 else [hist_trimestres_all[0]]
        cur_oos_mem = st.session_state.get(
            "oos_sel_mem_start_val",
            "2024Q1" if "2024Q1" in avail_oos_mem else avail_oos_mem[0],
        )
        idx_mem_def = avail_oos_mem.index(cur_oos_mem) if cur_oos_mem in avail_oos_mem else 0

        with c_mem:
            sel_mem_start = st.selectbox(
                "🏛️ Inicio de Memoria del Filtro Causal:",
                options=avail_oos_mem,
                index=idx_mem_def,
                key="oos_sel_mem_start",
                help="Trimestre inicial a partir del cual el filtro causal acondiciona el estado latente z_0 sin sesgo de anticipación.",
            )
            st.session_state["oos_sel_mem_start_val"] = sel_mem_start

        clean_mem = sel_mem_start.split()[0]
        n_obs_remaining = max(0, len(hist_trimestres_all) - 1 - idx_full_cut)
        cur_hor = max(1, min(int(st.session_state.get("oos_sel_horizon_val", 4)), 16))
        with c_hor:
            sel_horizon = st.slider(
                "🔭 Horizonte a Simular (Trimestres):",
                min_value=1,
                max_value=16,
                value=cur_hor,
                step=1,
                key="oos_sel_horizon",
                help=f"Trimestres proyectados a partir del corte (1 a 16). Observaciones reales disponibles en el dataset para contrastar: {n_obs_remaining} trimestres.",
            )
            st.session_state["oos_sel_horizon_val"] = sel_horizon

        oos_sim_quarters = next_quarters(clean_cut, int(sel_horizon))

        # 2. Panel de Inyección de Shocks y Políticas Contrafácticas (RFC v3.3 §A, §B, §C)
        with st.expander("🎛️ Inyección de Shocks de Política Económica y Eventos Exógenos", expanded=True):
            st.caption(
                "Personaliza los impulsos aplicados a partir del corte. Puedes usar un preajuste histórico "
                "o calibrar libremente las magnitudes trimestre a trimestre en la matriz inferior."
            )
            b_pr1, b_pr2, b_pr3, b_pr4, b_pr5, b_pr6 = st.columns(6)
            if b_pr1.button("🇦🇷 Plan Dic-2023 (Ex-Post)", key="cf_btn_pr1", use_container_width=True, help="Evaluación contrafáctica: Devaluación + Ajuste Fiscal -4.5% + Brecha -25% + Anclas Ex-Post Observadas 2024 (desmarcar 'Usar Anclas de Régimen' para modo Ex-Ante puro)"):
                if clean_cut >= "2023Q4":
                    t_q, t_fisc, t_b, t_i = 0.0, -4.5, -25.0, 0.0
                    p_msg = "Corte >= 2023Q4: eps_q=0.0 (devaluación ya capturada en datos), eps_fisc=-4.5, eps_b=-25.0, eps_i=0.0"
                elif clean_cut == "2023Q3":
                    t_q, t_fisc, t_b, t_i = 36.0, -4.5, -25.0, 0.0
                    p_msg = "Corte 2023Q3: eps_q=+36.0 (salto TCR real 92 a 128), eps_fisc=-4.5, eps_b=-25.0, eps_i=0.0"
                else:
                    t_q, t_fisc, t_b, t_i = 36.0, -4.5, -25.0, 0.0
                    p_msg = f"Corte {clean_cut}: eps_q=+36.0, eps_fisc=-4.5, eps_b=-25.0, eps_i=0.0"

                st.session_state["cf_sh_q_in"] = float(t_q)
                st.session_state["cf_sh_fisc_in"] = float(t_fisc)
                st.session_state["cf_sh_b_in"] = float(t_b)
                st.session_state["cf_sh_i_in"] = float(t_i)
                st.session_state["cf_sh_tot_in"] = 0.0
                st.session_state["cf_pers_radio"] = "⚡ Impulso Transitorio (Solo en t=1, primer trimestre post-corte)"
                st.session_state["cf_use_target_ss"] = True
                st.session_state["cf_enable_shocks"] = True

                sh_matrix_data = {"Canal": [f"{c[0]} — {c[1]}" for c in CANONICAL_SHOCK_CHANNELS]}
                for h_idx, q_name in enumerate(oos_sim_quarters):
                    c_vals = []
                    for ch_code, _ in CANONICAL_SHOCK_CHANNELS:
                        if h_idx == 0:
                            if ch_code == "eps_q": c_vals.append(t_q)
                            elif ch_code == "eps_fisc": c_vals.append(t_fisc)
                            elif ch_code == "eps_b": c_vals.append(t_b)
                            elif ch_code == "eps_i": c_vals.append(t_i)
                            else: c_vals.append(0.0)
                        else:
                            c_vals.append(0.0)
                    sh_matrix_data[q_name] = c_vals
                st.session_state["cf_shocks_editor_df"] = pd.DataFrame(sh_matrix_data)

                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [175.0, 72.0, 46.0, 34.0]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [25.0, 26.0, 28.0, 16.0]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [112.0, 98.0, 95.0, 94.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [-15.0, -8.0, -1.0, 2.0]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [4.5, 3.0, -1.0, 2.5]),
                ]
                anc_data = {"Variable": [f"{a[0]} — {a[1]}" for a in anc_specs]}
                for h_idx, q_name in enumerate(oos_sim_quarters):
                    anc_data[q_name] = [a[2][min(h_idx, len(a[2]) - 1)] for a in anc_specs]
                st.session_state["cf_anchors_editor_df"] = pd.DataFrame(anc_data)

                if "Estabilización de Shock 2024 (Recomendación Auditoría Independiente)" in REGIME_PRESETS:
                    apply_global_param_updates(
                        REGIME_PRESETS["Estabilización de Shock 2024 (Recomendación Auditoría Independiente)"],
                        source_name="Preset Plan Dic-2023",
                    )
                log_macro_change("Preset Plan Dic-2023", f"{p_msg} + anclas ex-post observadas 2024")
                st.session_state["preset_applied_notice"] = f"🇦🇷 Preset Plan Dic-2023 aplicado: {p_msg}."
                st.rerun()

            if b_pr2.button("🇦🇷 Consolidación 2025", key="cf_btn_pr2_2025", use_container_width=True, help="Corte 2024Q4 + Anclas Observadas 2025 (Desinflación 28% → 19.5% y Rebote)"):
                st.session_state["oos_sel_cutoff_val"] = "2024Q4"
                st.session_state["oos_sel_mem_start_val"] = "2024Q1"
                st.session_state["oos_sel_horizon_val"] = 4
                st.session_state["cf_sh_q_in"] = 0.0
                st.session_state["cf_sh_fisc_in"] = 0.0
                st.session_state["cf_sh_b_in"] = 0.0
                st.session_state["cf_sh_i_in"] = 0.0
                st.session_state["cf_sh_tot_in"] = 0.0
                st.session_state["cf_enable_shocks"] = False
                st.session_state["cf_use_target_ss"] = True
                st.session_state["cf_anc_preset_choice"] = "🇦🇷 Anclas Ex-Post Observadas (Plan 2025: Desinflación 28% → 19.5% y Rebote)"

                anc_specs_25 = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [28.0, 24.0, 21.0, 19.5]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [14.0, 12.5, 11.0, 9.8]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [96.0, 97.5, 98.5, 99.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [4.8, 4.5, 3.6, 3.1]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [1.5, 2.0, 1.0, 1.2]),
                ]
                q_2025 = ["2025Q1", "2025Q2", "2025Q3", "2025Q4"]
                anc_data_25 = {"Variable": [f"{a[0]} — {a[1]}" for a in anc_specs_25]}
                for h_i, q_n in enumerate(q_2025):
                    anc_data_25[q_n] = [a[2][h_i] for a in anc_specs_25]
                st.session_state["cf_anchors_editor_df"] = pd.DataFrame(anc_data_25)
                st.session_state.pop("cf_shocks_editor_df", None)

                if "Estabilización de Shock 2024 (Recomendación Auditoría Independiente)" in REGIME_PRESETS:
                    apply_global_param_updates(
                        REGIME_PRESETS["Estabilización de Shock 2024 (Recomendación Auditoría Independiente)"],
                        source_name="Preset Consolidación 2025",
                    )
                log_macro_change("Preset Consolidación 2025", "Corte 2024Q4, horizonte 4, anclas observadas 2025 (pi 28%→19.5%, salario +4.8%→+3.1%)")
                st.session_state["preset_applied_notice"] = "🇦🇷 Preset Consolidación 2025 aplicado: Corte 2024Q4, horizonte 4, anclas observadas 2025."
                st.rerun()

            if b_pr3.button("🌾 Sequía Histórica 2023", key="cf_btn_pr2", use_container_width=True, help="Shock Términos de Intercambio -18% + Tensión Cambiaria"):
                st.session_state["cf_sh_q_in"] = 20.0
                st.session_state["cf_sh_fisc_in"] = 0.0
                st.session_state["cf_sh_i_in"] = 5.0
                st.session_state["cf_sh_tot_in"] = -18.0
                st.session_state["cf_sh_b_in"] = 30.0
                st.session_state["cf_enable_shocks"] = True
                log_macro_change("Preset Sequía 2023", "eps_tot=-18.0%, eps_q=20.0%, eps_b=+30.0%")
                st.session_state["preset_applied_notice"] = "🌾 Preset Sequía 2023 aplicado con éxito."
                st.session_state.pop("cf_shocks_editor_df", None)
                st.rerun()

            if b_pr3.button("😷 Pandemia 2020Q2", key="cf_btn_pr3", use_container_width=True, help="Colapso Términos de Intercambio + Expansión Fiscal"):
                st.session_state["cf_sh_q_in"] = 5.0
                st.session_state["cf_sh_fisc_in"] = 4.5
                st.session_state["cf_sh_i_in"] = -10.0
                st.session_state["cf_sh_tot_in"] = -10.0
                st.session_state["cf_sh_b_in"] = 35.0
                st.session_state["cf_enable_shocks"] = True
                log_macro_change("Preset Pandemia", "eps_fisc=+4.5% PIB, eps_tot=-10.0%, eps_b=+35.0%")
                st.session_state["preset_applied_notice"] = "😷 Preset Pandemia 2020Q2 aplicado con éxito."
                st.session_state.pop("cf_shocks_editor_df", None)
                st.rerun()

            if b_pr4.button("🏛️ Ajuste Ortodoxo Puro", key="cf_btn_pr4", use_container_width=True, help="Ajuste Fiscal Fuerte -5.0% + Ancla Monetaria"):
                st.session_state["cf_sh_q_in"] = 0.0
                st.session_state["cf_sh_fisc_in"] = -5.0
                st.session_state["cf_sh_i_in"] = 10.0
                st.session_state["cf_sh_tot_in"] = 0.0
                st.session_state["cf_sh_b_in"] = -15.0
                st.session_state["cf_enable_shocks"] = True
                log_macro_change("Preset Ajuste Ortodoxo", "eps_fisc=-5.0% PIB, eps_i=+10.0%, eps_b=-15.0%")
                st.session_state["preset_applied_notice"] = "🏛️ Preset Ajuste Ortodoxo Puro aplicado con éxito."
                st.session_state.pop("cf_shocks_editor_df", None)
                st.rerun()

            if b_pr5.button("🔄 Sin Shocks (Base)", key="cf_btn_pr5", use_container_width=True, help="Reinicia todos los shocks a 0 (Pronóstico Ciego Puro)"):
                st.session_state["cf_sh_q_in"] = 0.0
                st.session_state["cf_sh_fisc_in"] = 0.0
                st.session_state["cf_sh_i_in"] = 0.0
                st.session_state["cf_sh_tot_in"] = 0.0
                st.session_state["cf_sh_b_in"] = 0.0
                st.session_state["cf_enable_shocks"] = False
                log_macro_change("Reset Sin Shocks", "Shocks reiniciados a 0.0 (pronóstico ciego baseline puro).")
                st.session_state["preset_applied_notice"] = "🔄 Shocks reiniciados a 0 (pronóstico ciego baseline puro)."
                st.session_state.pop("cf_shocks_editor_df", None)
                st.rerun()

            # Ayudante interactivo Salto Nominal % y Pass-Through % (RFC v3.3 §A.2)
            with st.expander("🧮 Ayudante de Salto Cambiario (Nominal → TCR Real)", expanded=False):
                c_hlp1, c_hlp2, c_hlp3 = st.columns([1.5, 1.5, 1.2])
                with c_hlp1:
                    hlp_nom = st.number_input("Salto Cambiario Nominal Oficial (%):", -50.0, 300.0, 118.0, 1.0, key="hlp_fx_nominal")
                with c_hlp2:
                    hlp_pt = st.slider("Pass-Through Estimado a Precios (%):", 0.0, 100.0, 70.0, 5.0, key="hlp_fx_pt")
                with c_hlp3:
                    calc_q_val = round(hlp_nom * (1.0 - hlp_pt / 100.0), 2)
                    st.metric("Shock TCR real (eps_q)", f"{calc_q_val:+.2f} pp")
                    if st.button("Cargar a eps_q", key="btn_apply_hlp_fx", use_container_width=True):
                        st.session_state["cf_sh_q_in"] = float(calc_q_val)
                        if "cf_shocks_editor_df" in st.session_state and oos_sim_quarters[0] in st.session_state["cf_shocks_editor_df"].columns:
                            st.session_state["cf_shocks_editor_df"].loc[0, oos_sim_quarters[0]] = float(calc_q_val)
                        log_macro_change("Ayudante Cambiario", f"eps_q={calc_q_val:+.2f} pp calculado desde {hlp_nom}% nominal con {hlp_pt}% pass-through")
                        st.toast(f"eps_q = {calc_q_val:+.2f} pp inyectado en el primer trimestre.", icon="🧮")
                        st.rerun()
                st.caption(f"💡 Fórmula teórica: `eps_q = Nominal × (1 - PassThrough)` $\\Rightarrow$ `{hlp_nom:.1f}% × (1 − {hlp_pt/100:.2f}) = {calc_q_val:.2f}` pp.")

            # Casilleros rápidos de control (RFC v3.3 §A.2 renombra eps_q)
            # Casilleros rápidos de control (RFC v3.3 §A.2 renombra eps_q e incorpora eps_e)
            c_sh0, c_sh1, c_sh2, c_sh3, c_sh4, c_sh5 = st.columns(6)
            with c_sh0:
                cf_e = st.number_input(
                    "Deval. Nominal (Δe %):",
                    -50.0, 300.0,
                    value=float(st.session_state.get("cf_sh_e_in", 0.0)),
                    step=1.0,
                    key="cf_sh_e_in",
                    help="Salto Cambiario Nominal Oficial (ej. +18% propuesto por consultoras). El modelo deduce endógenamente el pass-through y el TCR residual.",
                )
                if abs(cf_e) > 1e-4:
                    _mag_e = abs(cf_e)
                    _pt_e = 0.35 if _mag_e <= 20.0 else min(0.72, 0.35 + 0.004 * (_mag_e - 20.0))
                    _q_res = (1.0 - _pt_e) * cf_e
                    st.caption(f"ℹ️ **Pass-Through:** `{_pt_e*100:.1f}%` $\\rightarrow$ **ΔTCR:** `{_q_res:+.1f} pp` (*Calvo & Reinhart 2002*).")
            with c_sh1:
                cf_q = st.number_input(
                    "Shock TCR real (pp) (eps_q):",
                    -50.0, 150.0,
                    value=float(st.session_state.get("cf_sh_q_in", 0.0)),
                    step=1.0,
                    key="cf_sh_q_in",
                    help="Salto directo exógeno del tipo de cambio real (eps_q).",
                )
            with c_sh2:
                cf_i = st.number_input(
                    "Tasa BCRA (eps_i pp):",
                    -100.0, 100.0,
                    value=float(st.session_state.get("cf_sh_i_in", 0.0)),
                    step=0.5,
                    key="cf_sh_i_in",
                    help="Variación en puntos porcentuales de la Tasa de Política Monetaria. Ej: -33.0 representa una baja de 33 puntos (3.300 pb).",
                )
            with c_sh3:
                cf_fisc = st.number_input(
                    "Impulso Fiscal (+Gasto / -Ajuste % PIB):",
                    -25.0, 25.0,
                    value=float(st.session_state.get("cf_sh_fisc_in", 0.0)),
                    step=0.5,
                    key="cf_sh_fisc_in",
                    help="Impulso de gasto primario. Positivo (+) = mayor déficit/gasto; Negativo (-) = ajuste fiscal / superávit.",
                )
            with c_sh4:
                cf_tot = st.number_input(
                    "Términos Intercambio (eps_tot %):",
                    -40.0, 40.0,
                    value=float(st.session_state.get("cf_sh_tot_in", 0.0)),
                    step=1.0,
                    key="cf_sh_tot_in",
                )
            with c_sh5:
                cf_b = st.number_input(
                    "Brecha CCL (eps_b %):",
                    -50.0, 100.0,
                    value=float(st.session_state.get("cf_sh_b_in", 0.0)),
                    step=2.0,
                    key="cf_sh_b_in",
                )

            st.session_state["cf_sh_e"] = cf_e
            st.session_state["cf_sh_q"] = cf_q
            st.session_state["cf_sh_i"] = cf_i
            st.session_state["cf_sh_fisc"] = cf_fisc
            st.session_state["cf_sh_tot"] = cf_tot
            st.session_state["cf_sh_b"] = cf_b

            c_p_rad, c_p_btn = st.columns([2.5, 1.5])
            with c_p_rad:
                pers_options = [
                    "⚡ Impulso Transitorio (Solo en t=1, primer trimestre post-corte)",
                    "⏱️ Shock de Corto Plazo (Aplicado en t=1 y t=2)",
                    "🔄 Shock Permanente / Sostenido (Durante todo el horizonte simulado)",
                ]
                cur_pers = st.session_state.get("cf_pers_radio", pers_options[0])
                idx_pers = pers_options.index(cur_pers) if cur_pers in pers_options else 0
                cf_pers = st.radio(
                    "Persistencia Temporal (Atajo para rellenar tabla):",
                    pers_options,
                    index=idx_pers,
                    horizontal=True,
                    key="cf_pers_radio",
                )
            with c_p_btn:
                st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                if st.button("⚡ Aplicar Atajo a Tabla", key="btn_apply_pers_to_table", use_container_width=True):
                    st.session_state["_last_quick_signature"] = None
                    st.toast("Tabla actualizada con el esquema de persistencia seleccionado.", icon="⚡")
                    st.rerun()

            # Auto-sincronización reactiva: si el usuario modifica los inputs rápidos o la persistencia, sincronizar la matriz
            cur_quick_sig = (float(cf_e), float(cf_q), float(cf_i), float(cf_fisc), float(cf_tot), float(cf_b), str(cf_pers), str(clean_cut), int(sel_horizon))
            last_quick_sig = st.session_state.get("_last_quick_signature")
            has_quick_nonzero = any(abs(v) > 1e-4 for v in (cf_e, cf_q, cf_i, cf_fisc, cf_tot, cf_b))

            if last_quick_sig != cur_quick_sig:
                st.session_state["_last_quick_signature"] = cur_quick_sig
                if has_quick_nonzero:
                    st.session_state["cf_enable_shocks"] = True

                sh_matrix_data = {"Canal": [f"{c[0]} — {c[1]}" for c in CANONICAL_SHOCK_CHANNELS]}
                for h_idx, q_name in enumerate(oos_sim_quarters):
                    c_vals = []
                    for ch_code, _ in CANONICAL_SHOCK_CHANNELS:
                        apply_val = False
                        if "Transitorio" in cf_pers and h_idx == 0: apply_val = True
                        elif "Corto Plazo" in cf_pers and h_idx in (0, 1): apply_val = True
                        elif "Permanente" in cf_pers: apply_val = True

                        if apply_val:
                            if ch_code == "eps_e": c_vals.append(cf_e)
                            elif ch_code == "eps_q": c_vals.append(cf_q)
                            elif ch_code == "eps_i": c_vals.append(cf_i)
                            elif ch_code == "eps_fisc": c_vals.append(cf_fisc)
                            elif ch_code == "eps_tot": c_vals.append(cf_tot)
                            elif ch_code == "eps_b": c_vals.append(cf_b)
                            else: c_vals.append(0.0)
                        else:
                            c_vals.append(0.0)
                    sh_matrix_data[q_name] = c_vals
                st.session_state["cf_shocks_editor_df"] = pd.DataFrame(sh_matrix_data)

            # Matriz de shocks completa trimestre a trimestre (RFC v3.3 §B.4 & §B.5)
            st.markdown("##### 📊 Matriz Trimestre a Trimestre de Shocks Exógenos (Editor Detallado)")
            st.caption(
                "Edita directamente cualquier celda para inyectar shocks específicos en cualquier trimestre y canal "
                "(incluyendo Riesgo País EMBI `eps_embi`, demanda interna `eps_y`, reservas `eps_res`, salarios `eps_w`, dinero `eps_m`)."
            )

            c_tgl1, c_tgl2 = st.columns([1.5, 2.5])
            with c_tgl1:
                enable_custom_shocks = st.checkbox(
                    "⚡ Inyectar Matriz de Shocks a la Simulación",
                    value=st.session_state.get("cf_enable_shocks", True),
                    key="cf_enable_shocks_toggle",
                    help="Si está desactivado o la matriz contiene ceros, las escuelas proyectan según su dinámica estimada pura sin shocks exógenos.",
                )
                st.session_state["cf_enable_shocks"] = enable_custom_shocks
            with c_tgl2:
                st.info(
                    "🔄 **Condicionamiento por Variable:** tildá **`¿Condicional?`** en cualquier fila para que "
                    "el valor ingresado distinto de `0` se interprete como **dato observado / proyección propia** "
                    "(el modelo deduce la sorpresa neta paso a paso). Si queda destildado, entra como **shock puro**."
                )
                st.caption("💡 Editá la matriz y las anclas tranquilo; el laboratorio solo recalcula cuando presionás **▶ Ejecutar Simulación del Laboratorio**.")

            _expected_sh_cols = ["Canal", "Condicional"] + list(oos_sim_quarters)
            if (
                "cf_shocks_editor_df" not in st.session_state
                or list(st.session_state["cf_shocks_editor_df"].columns) != _expected_sh_cols
            ):
                _prev_sh_df = st.session_state.get("cf_shocks_editor_df")
                _default_cond = [c[0] in ("eps_e", "eps_w") for c in CANONICAL_SHOCK_CHANNELS]
                if _prev_sh_df is not None and "Condicional" in _prev_sh_df.columns and len(_prev_sh_df) == len(CANONICAL_SHOCK_CHANNELS):
                    _default_cond = [bool(x) for x in _prev_sh_df["Condicional"].tolist()]
                sh_matrix_data = {
                    "Canal": [f"{c[0]} — {c[1]}" for c in CANONICAL_SHOCK_CHANNELS],
                    "Condicional": _default_cond,
                }
                for h_idx, q_name in enumerate(oos_sim_quarters):
                    c_vals = []
                    for ch_code, _ in CANONICAL_SHOCK_CHANNELS:
                        if _prev_sh_df is not None and q_name in _prev_sh_df.columns and len(_prev_sh_df) == len(CANONICAL_SHOCK_CHANNELS):
                            _r_i = [c[0] for c in CANONICAL_SHOCK_CHANNELS].index(ch_code)
                            c_vals.append(float(_prev_sh_df[q_name].iloc[_r_i]))
                            continue
                        apply_val = False
                        if "Transitorio" in cf_pers and h_idx == 0: apply_val = True
                        elif "Corto Plazo" in cf_pers and h_idx in (0, 1): apply_val = True
                        elif "Permanente" in cf_pers: apply_val = True

                        if apply_val:
                            if ch_code == "eps_q": c_vals.append(cf_q)
                            elif ch_code == "eps_i": c_vals.append(cf_i)
                            elif ch_code == "eps_fisc": c_vals.append(cf_fisc)
                            elif ch_code == "eps_tot": c_vals.append(cf_tot)
                            elif ch_code == "eps_b": c_vals.append(cf_b)
                            else: c_vals.append(0.0)
                        else:
                            c_vals.append(0.0)
                    sh_matrix_data[q_name] = c_vals
                st.session_state["cf_shocks_editor_df"] = pd.DataFrame(sh_matrix_data)

            _sh_ed_ver = int(st.session_state.get("oos_shocks_editor_ver", 0))
            edited_sh_df = st.data_editor(
                st.session_state["cf_shocks_editor_df"],
                column_config={
                    "Canal": st.column_config.TextColumn("Canal", disabled=True),
                    "Condicional": st.column_config.CheckboxColumn(
                        "¿Condicional?",
                        default=False,
                        help="Tildado: el valor distinto de 0 se interpreta como dato observado/objetivo y el modelo deduce la sorpresa neta. Destildado: shock estructural puro.",
                    ),
                },
                use_container_width=True,
                hide_index=True,
                disabled=["Canal"],
                key=f"cf_shocks_data_editor_{_sh_ed_ver}",
            )
            st.session_state["cf_shocks_editor_df"] = edited_sh_df

        cond_channels_set = {
            CANONICAL_SHOCK_CHANNELS[ch_idx][0]
            for ch_idx in range(len(CANONICAL_SHOCK_CHANNELS))
            if bool(edited_sh_df["Condicional"].iloc[ch_idx])
        }
        seq_expect_mode = len(cond_channels_set) > 0

        cf_custom_shocks = None
        if enable_custom_shocks:
            active_cf_dict: Dict[int, Dict[str, float]] = {}
            for h_idx, q_name in enumerate(oos_sim_quarters):
                if q_name in edited_sh_df.columns:
                    col_vals = edited_sh_df[q_name].to_numpy()
                    step_sh = {}
                    for ch_idx, (ch_code, _) in enumerate(CANONICAL_SHOCK_CHANNELS):
                        v_sh = float(col_vals[ch_idx])
                        if abs(v_sh) > 1e-4:
                            step_sh[ch_code] = v_sh
                    if step_sh:
                        active_cf_dict[h_idx] = step_sh
            if active_cf_dict:
                cf_custom_shocks = active_cf_dict
        has_cf_shocks = cf_custom_shocks is not None and len(cf_custom_shocks) > 0

        # Desacople del ancla nominal / sendero prospectivo de metas (RFC v3.3 §B.6)
        c_anc1, c_anc2 = st.columns([1.3, 1.7])
        with c_anc1:
            use_prospective_anchor = st.checkbox(
                "🎯 Activar Sendero de Metas Anunciadas (Desacople de Ancla)",
                value=st.session_state.get("cf_use_target_ss", clean_cut in ("2023Q4", "2024Q4")),
                help="Permite desacoplar el ancla nominal y estructural prospectiva del estado histórico previo al corte, modelando desinflaciones y reformas creíbles forward-looking.",
                key="cf_use_target_ss",
            )
            enable_adaptive_anchors = st.checkbox(
                "⚡ Anclas Adaptativas Endógenas (Aprendizaje Dinámico)",
                value=st.session_state.get("cf_adaptive_anchors", False),
                disabled=not use_prospective_anchor,
                help="Si está activo y la credibilidad es imperfecta (<1.0), los agentes ajustan sus expectativas de inflación período a período si la inflación efectiva supera la meta anunciada (Crítica de Lucas / Aprendizaje Bayesiano).",
                key="cf_adaptive_anchors",
            )
            anc_options = [
                "🇦🇷 Anclas Ex-Post Observadas (Plan 2024)",
                "🇦🇷 Anclas Ex-Post Observadas (Consolidación 2025)",
                "🤖 Auto-Calibración Causal Kalman (Frontera Econométrica)",
                "✏️ Calibración Manual Libre (Personalizar tabla)",
                "Desinflación Gradual (100% → 80% → 60% → 40%)",
                "Shock Anti-inflacionario Rápido (80% → 50% → 30% → 15%)",
                "Steady State Base Canónico",
            ]
            _ANALOG_REGIME_MAP = {
                "Automático (Steady State actual)": (None, None),
                "Análogo: Estabilización sin Cepo (2016Q4–2018Q1)": ("2016Q4", "2018Q1"),
                "Análogo: Corrida y Cambio de Régimen (2018Q2–2019Q4)": ("2018Q2", "2019Q4"),
                "Análogo: Cepo y Brecha Alta (2020Q1–2023Q4)": ("2020Q1", "2023Q4"),
                "Ventana Histórica Personalizada": ("CUSTOM", "CUSTOM"),
            }
            _sel_analog_regime = st.selectbox(
                "📚 Régimen Análogo Histórico (para Auto-Calibrar Kalman):",
                options=list(_ANALOG_REGIME_MAP.keys()),
                index=0,
                key="cf_analog_regime_sel",
                help="Opcional: orienta la transición de anclas hacia un régimen histórico real de Argentina (ej. 2018Q2–2019Q4) combinable con Aprendizaje Adaptativo.",
            )
            _an_s, _an_e = _ANALOG_REGIME_MAP[_sel_analog_regime]
            if _an_s == "CUSTOM":
                _ca1, _ca2 = st.columns(2)
                with _ca1:
                    _an_s = st.text_input("Desde (YYYYQ#):", value="2018Q2", key="cf_analog_custom_s").strip()
                with _ca2:
                    _an_e = st.text_input("Hasta (YYYYQ#):", value="2019Q4", key="cf_analog_custom_e").strip()
            _analog_nom_only = st.checkbox(
                "Aplicar análogo solo a anclas nominales (proteger `tcr_eq`)",
                value=True,
                key="cf_analog_nom_only",
                help="Recomendado: evita que subir tcr_eq absorba el salto cambiario y apague el pass-through inflacionario.",
            )

            def _cb_kalman_auto_oos():
                _sel_ar = st.session_state.get("cf_analog_regime_sel", "Automático (Steady State actual)")
                _a_s, _a_e = _ANALOG_REGIME_MAP.get(_sel_ar, (None, None))
                if _a_s == "CUSTOM":
                    _a_s = str(st.session_state.get("cf_analog_custom_s", "2018Q2")).strip()
                    _a_e = str(st.session_state.get("cf_analog_custom_e", "2019Q4")).strip()
                _nom_only = bool(st.session_state.get("cf_analog_nom_only", True))
                _analog_df_in = None
                if _a_s and _a_e:
                    _df_m_an = st.session_state.get("df_monthly")
                    if _df_m_an is not None and not _df_m_an.empty:
                        try:
                            _analog_df_in, _, _ = aggregate_monthly_to_quarterly(
                                _df_m_an,
                                meta=st.session_state.get("monthly_meta", {}),
                                start_quarter="2004Q1",
                            )
                        except Exception:
                            _analog_df_in = st.session_state["df_hist"]
                    else:
                        _analog_df_in = st.session_state["df_hist"]

                st.session_state["cf_anchors_editor_df"] = compute_kalman_anchor_path(
                    df_hist=st.session_state["df_hist"],
                    steady_state=st.session_state.get("steady_state", STEADY_STATE_DEFAULTS),
                    cutoff_quarter=clean_cut,
                    horizon=int(sel_horizon),
                    params=st.session_state.get("params"),
                    analog_df=_analog_df_in,
                    analog_start=_a_s,
                    analog_end=_a_e,
                    nominal_only_analog=_nom_only,
                )
                st.session_state["cf_anc_preset_choice"] = "🤖 Auto-Calibración Causal Kalman (Frontera Econométrica)"
                st.session_state["prev_oos_anc_preset"] = "🤖 Auto-Calibración Causal Kalman (Frontera Econométrica)"
                st.session_state["cf_use_target_ss"] = True
                _lbl_log = f"{_sel_ar} [{_a_s}–{_a_e}]" if (_a_s and _a_e) else f"Kalman estándar ({clean_cut})"
                log_macro_change("Calibración Anclas", f"Auto-calibración {_lbl_log} (H={sel_horizon})")
                st.session_state["preset_applied_notice"] = f"🤖 Anclas auto-calibradas: {_lbl_log}."

            def _cb_kalman_reset_oos():
                def_ss = st.session_state.get("steady_state", STEADY_STATE_DEFAULTS)
                blank_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", float(def_ss.get("pi_meta", 14.0))),
                    ("pi_bienes_eq", "Ancla Inflación Bienes (%)", float(def_ss.get("pi_bienes_eq", 13.0))),
                    ("pi_servicios_eq", "Ancla Inflación Servicios (%)", float(def_ss.get("pi_servicios_eq", 17.0))),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", float(def_ss.get("brecha_eq", 5.0))),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", float(def_ss.get("tcr_eq", 116.7))),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", float(def_ss.get("salario_real_eq", 2.0))),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", float(def_ss.get("reservas_var_eq", 1.2))),
                ]
                anc_data = {"Variable": [f"{a[0]} — {a[1]}" for a in blank_specs]}
                for q_name in oos_sim_quarters:
                    anc_data[q_name] = [a[2] for a in blank_specs]
                st.session_state["cf_anchors_editor_df"] = pd.DataFrame(anc_data)
                st.session_state["cf_anc_preset_choice"] = "Steady State Base Canónico"
                st.session_state["prev_oos_anc_preset"] = "Steady State Base Canónico"
                log_macro_change("Calibración Anclas", f"Restablecimiento de anclas a defaults base para {clean_cut}")
                st.session_state["preset_applied_notice"] = "🔄 Tabla de anclas blanqueada y restablecida a defaults."

            c_b_kf, c_b_rst = st.columns(2)
            with c_b_kf:
                st.button(
                    "🤖 Auto-Calibrar (Kalman)",
                    key="btn_kalman_auto_oos",
                    use_container_width=True,
                    help="Estima el sendero de anclas óptimo mediante el Filtro Causal Adaptativo de Kalman (y Régimen Análogo si fue seleccionado).",
                    on_click=_cb_kalman_auto_oos,
                )

            with c_b_rst:
                st.button(
                    "🔄 Blanquear / Defaults",
                    key="btn_kalman_reset_oos",
                    use_container_width=True,
                    help="Blanquea la tabla y restablece las anclas a valores de steady-state canónicos.",
                    on_click=_cb_kalman_reset_oos,
                )

        with c_anc2:
            def_anc_idx = 1 if clean_cut == "2024Q4" else 0
            cur_anc_choice = st.session_state.get("cf_anc_preset_choice", anc_options[def_anc_idx])
            if cur_anc_choice not in anc_options:
                cur_anc_choice = anc_options[def_anc_idx]
            idx_anc_opt = anc_options.index(cur_anc_choice)
            anc_preset_choice = st.selectbox(
                "Preajustes de Sendero de Anclas Prospectivas:",
                options=anc_options,
                index=idx_anc_opt,
                disabled=not use_prospective_anchor,
                key="cf_anc_preset_choice",
            )
            credibility_val = st.slider(
                "Índice de Credibilidad del Ancla (1.0 = Plena / 0.0 = Desanclaje Total):",
                min_value=0.0,
                max_value=1.0,
                value=float(st.session_state.get("cf_credibility_weight", 0.85)),
                step=0.05,
                disabled=not use_prospective_anchor,
                help="1.0 representa ancla perfectamente creíble (metas fijas como en la hipótesis Cohan). Valores menores simulan pérdida de credibilidad donde la devaluación reabre la espiral inflacionaria.",
                key="cf_credibility_weight",
            )

        target_steady_states = None
        if use_prospective_anchor:
            if "Consolidación 2025" in anc_preset_choice or (clean_cut == "2024Q4" and "Plan 2024" not in anc_preset_choice and "Manual" not in anc_preset_choice and "Kalman" not in anc_preset_choice):
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [28.0, 24.0, 21.0, 19.5]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [14.0, 12.5, 11.0, 9.8]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [96.0, 97.5, 98.5, 99.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [4.8, 4.5, 3.6, 3.1]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [1.5, 2.0, 1.0, 1.2]),
                ]
            elif "Desinflación Gradual" in anc_preset_choice:
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [100.0, 80.0, 60.0, 40.0]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [25.0, 26.0, 28.0, 16.0]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [112.0, 98.0, 95.0, 94.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [-15.0, -8.0, -1.0, 2.0]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [4.5, 3.0, -1.0, 2.5]),
                ]
            elif "Shock Anti-inflacionario" in anc_preset_choice:
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [80.0, 50.0, 30.0, 15.0]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [25.0, 26.0, 28.0, 16.0]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [112.0, 98.0, 95.0, 94.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [-15.0, -8.0, -1.0, 2.0]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [4.5, 3.0, -1.0, 2.5]),
                ]
            elif "Steady State Base" in anc_preset_choice:
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [10.0, 10.0, 10.0, 10.0]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [0.0, 0.0, 0.0, 0.0]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [100.0, 100.0, 100.0, 100.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [0.0, 0.0, 0.0, 0.0]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [0.0, 0.0, 0.0, 0.0]),
                ]
                for a_i, (k_anc, lbl, _) in enumerate(anc_specs):
                    def_val = float(st.session_state.get("steady_state", STEADY_STATE_DEFAULTS).get(k_anc, 10.0))
                    anc_specs[a_i] = (k_anc, lbl, [def_val] * 4)
            elif "Calibración Manual" in anc_preset_choice:
                def_ss = st.session_state.get("steady_state", STEADY_STATE_DEFAULTS)
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [float(def_ss.get("pi_meta", 12.0))] * 4),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [float(def_ss.get("brecha_eq", 5.0))] * 4),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [float(def_ss.get("tcr_eq", 100.0))] * 4),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [float(def_ss.get("salario_real_eq", 2.0))] * 4),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [float(def_ss.get("reservas_var_eq", 1.2))] * 4),
                ]
            else:
                anc_specs = [
                    ("pi_meta", "Meta Inflación Anualizada (%)", [175.0, 72.0, 46.0, 34.0]),
                    ("brecha_eq", "Brecha CCL de Equilibrio (pp)", [25.0, 26.0, 28.0, 16.0]),
                    ("tcr_eq", "TCR de Equilibrio (Índice)", [112.0, 98.0, 95.0, 94.0]),
                    ("salario_real_eq", "Salario Real de Equilibrio (%)", [-15.0, -8.0, -1.0, 2.0]),
                    ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", [4.5, 3.0, -1.0, 2.5]),
                ]

            if anc_preset_choice != st.session_state.get("prev_oos_anc_preset"):
                st.session_state["prev_oos_anc_preset"] = anc_preset_choice
                if "Kalman" in anc_preset_choice:
                    st.session_state["cf_anchors_editor_df"] = compute_kalman_anchor_path(
                        df_hist=st.session_state["df_hist"],
                        steady_state=st.session_state.get("steady_state", STEADY_STATE_DEFAULTS),
                        cutoff_quarter=clean_cut,
                        horizon=int(sel_horizon),
                        params=st.session_state.get("params"),
                    )
                elif "Manual" not in anc_preset_choice:
                    anc_data = {"Variable": [f"{a[0]} — {a[1]}" for a in anc_specs]}
                    for h_idx, q_name in enumerate(oos_sim_quarters):
                        anc_data[q_name] = [a[2][min(h_idx, len(a[2]) - 1)] for a in anc_specs]
                    st.session_state["cf_anchors_editor_df"] = pd.DataFrame(anc_data)

            if "cf_anchors_editor_df" not in st.session_state or list(st.session_state["cf_anchors_editor_df"].columns[1:]) != oos_sim_quarters:
                if "Kalman" in anc_preset_choice:
                    st.session_state["cf_anchors_editor_df"] = compute_kalman_anchor_path(
                        df_hist=st.session_state["df_hist"],
                        steady_state=st.session_state.get("steady_state", STEADY_STATE_DEFAULTS),
                        cutoff_quarter=clean_cut,
                        horizon=int(sel_horizon),
                        params=st.session_state.get("params"),
                    )
                else:
                    anc_data = {"Variable": [f"{a[0]} — {a[1]}" for a in anc_specs]}
                    for h_idx, q_name in enumerate(oos_sim_quarters):
                        anc_data[q_name] = [a[2][min(h_idx, len(a[2]) - 1)] for a in anc_specs]
                    st.session_state["cf_anchors_editor_df"] = pd.DataFrame(anc_data)

            if "Kalman" in anc_preset_choice:
                st.caption("🤖 **Auto-Calibración Kalman Activa:** Trayectoria empírica latente estimada causalmente por el Filtro Adaptativo de Nivel Local (óptimo de frontera econométrica).")
            elif "Calibración Manual" in anc_preset_choice:
                st.caption("✏️ **Calibración Manual Libre:** Edita libremente los valores en la tabla inferior según tus supuestos.")
            elif "Consolidación 2025" in anc_preset_choice or clean_cut == "2024Q4":
                st.caption("🏷️ **Ancla ex-post (observada 2025):** Sendero empírico de consolidación de 2025 (desinflación al 19.5%, rebote del PIB y recomposición salarial).")
            elif "Plan 2024" in anc_preset_choice or clean_cut == "2023Q4":
                st.caption("🏷️ **Ancla ex-post (observada 2024):** Sendero histórico empírico con el que operó la estabilización de 2024.")

            edited_anc_df = st.data_editor(
                st.session_state["cf_anchors_editor_df"],
                use_container_width=True,
                hide_index=True,
                disabled=["Variable"],
                key="cf_anchors_data_editor",
            )
            st.session_state["cf_anchors_editor_df"] = edited_anc_df

            target_steady_states = {}
            anc_code_map = {f"{a[0]} — {a[1]}": a[0] for a in anc_specs}
            for h_idx, q_name in enumerate(oos_sim_quarters):
                if q_name in edited_anc_df.columns:
                    col_vals = edited_anc_df[q_name].to_numpy()
                    step_ss = {}
                    for r_idx, var_lbl in enumerate(edited_anc_df["Variable"]):
                        c_code = anc_code_map.get(var_lbl, var_lbl.split()[0])
                        step_ss[c_code] = float(col_vals[r_idx])
                    target_steady_states[h_idx] = step_ss

        seq_ref_code = active_codes[0]
        oos_pi_ext_q = 0.70
        if seq_expect_mode:
            _c_seq_ref, _c_pi_ext = st.columns([1.4, 1.2])
            if len(active_codes) > 1:
                seq_ref_code = _c_seq_ref.selectbox(
                    "Modelo de referencia para deducir sorpresas secuenciales:",
                    options=list(active_codes),
                    index=0,
                    format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
                    key="cf_seq_ref_model",
                )
            else:
                _c_seq_ref.caption(f"🎯 Modelo de referencia secuencial: **`{MODEL_REGISTRY_V3[seq_ref_code].short_name}`**")
            oos_pi_ext_q = float(
                _c_pi_ext.number_input(
                    "Inflación internacional π* (% trim., solo TCN → TCR):",
                    min_value=-5.0,
                    max_value=10.0,
                    value=float(st.session_state.get("cf_oos_pi_ext_q", 0.70)),
                    step=0.10,
                    format="%.2f",
                    key="cf_oos_pi_ext_q",
                    help=(
                        "Supuesto de inflación internacional / socios comerciales (default +0.70% trim. ≈ 2.8% anual) "
                        "aplicado exclusivamente en el numerador del pasaje eps_e (TCN nominal → TCR real): "
                        "Δq = ((1 + ΔTCN)·(1 + π*) / (1 + IPCq)) - 1. Modificalo si querés simular cambios en precios externos o monedas socias."
                    ),
                )
            )

        # ----------------------------------------------------------------------
        # Panel Opcional: Bandas Cambiarias y Escalera de Reacción de Política
        # ----------------------------------------------------------------------
        _tcn_cut_default = 1514.0
        _df_m_bp = st.session_state.get("df_monthly")
        if _df_m_bp is not None and not _df_m_bp.empty and "tc_oficial" in _df_m_bp.columns:
            _df_m_bp_q = _df_m_bp.copy()
            if "trimestre" not in _df_m_bp_q.columns:
                _df_m_bp_q["trimestre"] = pd.to_datetime(_df_m_bp_q["fecha"].astype(str) + "-01", errors="coerce").dt.to_period("Q").astype(str)
            _sub_tc = _df_m_bp_q[_df_m_bp_q["trimestre"].astype(str) == str(clean_cut)]["tc_oficial"].dropna()
            if not _sub_tc.empty:
                _tcn_cut_default = round(float(_sub_tc.iloc[-1]), 2)

        fx_band_policy: Optional[Dict[str, Any]] = None
        with st.expander("🛡️ Bandas Cambiarias y Escalera de Reacción de Política (Opcional)", expanded=False):
            bp_enabled = st.checkbox(
                "Activar Bandas Cambiarias y Reglas de Defensa ante Estrés",
                value=False,
                key="cf_fx_band_enabled",
                help=(
                    "Desactivado (default): comportamiento clásico sin cambios. "
                    "Activado: evalúa en cada trimestre el TCR sombra (tanto endógeno como con shocks eps_e) contra el techo explícito "
                    "de la banda en ARS y dispara en el orden elegido Tasa / Venta de RIN hasta el desenlace final (Soltar TC o Cepo)."
                ),
            )
            if bp_enabled:
                _bp_preset_opts = ["-- Personalizado --"] + list(FX_BAND_PRESETS.keys())
                _bp_preset_sel = st.selectbox(
                    "Preset de Escalera de Reacción:",
                    options=_bp_preset_opts,
                    index=1,
                    key="cf_fx_band_preset",
                )
                _bp_pvals = FX_BAND_PRESETS.get(_bp_preset_sel, DEFAULT_FX_BAND_POLICY)

                _bc1, _bc2, _bc3 = st.columns(3)
                _bp_tcn_cut = float(_bc1.number_input("TCN Oficial al corte (ARS):", min_value=1.0, value=float(_tcn_cut_default), step=10.0, key="cf_bp_tcn_cut"))
                _bp_upper_ars = float(_bc2.number_input("Techo Banda Superior al corte (ARS):", min_value=1.0, value=round(_tcn_cut_default * 1.11, 0), step=10.0, key="cf_bp_upper_ars"))
                _bp_rule = _bc3.selectbox(
                    "Regla de ajuste del techo:",
                    options=["ipc_lag", "fixed_crawl"],
                    format_func=lambda r: "Indexada a Inflación pasada (π_{t-1})" if r == "ipc_lag" else "Crawling fijo (% mensual)",
                    key="cf_bp_upper_rule",
                )

                _bc4, _bc5, _bc6 = st.columns(3)
                _bp_order_lbl = _bc4.selectbox(
                    "Orden de Reacción del Gobierno:",
                    options=["rate_first", "fx_first"],
                    index=0 if _bp_pvals.get("defense_order", ["rate", "fx_interv"])[0] == "rate" else 1,
                    format_func=lambda o: "1° Suba de Tasa → 2° Venta de RIN" if o == "rate_first" else "1° Venta de RIN → 2° Suba de Tasa",
                    key="cf_bp_order",
                )
                _bp_endgame = _bc5.radio(
                    "Desenlace si se agotan defensas:",
                    options=["float", "cepo"],
                    index=0 if _bp_pvals.get("endgame", "float") == "float" else 1,
                    format_func=lambda e: "🔴 Soltar TC (Flotación / Overshooting)" if e == "float" else "🔒 Reimponer Cepo (Apaga FAE → Brecha)",
                    key="cf_bp_endgame",
                )
                _bp_crawl_m = float(_bc6.number_input("Crawling techo (% mens., si fijo):", min_value=0.0, max_value=15.0, value=1.0, step=0.25, key="cf_bp_crawl_m"))

                _bd1, _bd2, _bd3, _bd4 = st.columns(4)
                _bp_en_rate = _bd1.checkbox("Activar Defensa Tasa", value=bool(_bp_pvals.get("enable_rate_defense", True)), key="cf_bp_en_rate")
                _bp_rate_cap = float(_bd2.slider("Tope Tasa (% TNA):", 25.0, 90.0, float(_bp_pvals.get("rate_cap_tna", 55.0)), 1.0, key="cf_bp_rate_cap"))
                _bp_en_fx = _bd3.checkbox("Activar Venta RIN", value=bool(_bp_pvals.get("enable_fx_interv", True)), key="cf_bp_en_fx")
                _bp_rin_floor = float(_bd4.slider("Piso RIN (USD bn):", -15.0, 5.0, float(_bp_pvals.get("rin_floor_bn", -5.0)), 0.5, key="cf_bp_rin_floor"))

                _be1, _be2 = st.columns(2)
                _bp_gamma_iv = float(_be1.slider("Intensidad Venta RIN (USD bn por +1% TCR defendido):", 0.20, 1.50, float(_bp_pvals.get("gamma_interv_bn", 0.65)), 0.05, key="cf_bp_gamma_iv"))
                _bp_alert_m = float(_be2.slider("Zona de alerta previa al techo (%):", 0.0, 8.0, 3.0, 0.5, key="cf_bp_alert_m"))

                fx_band_policy = {
                    **DEFAULT_FX_BAND_POLICY,
                    "enabled": True,
                    "tcn_cut": _bp_tcn_cut,
                    "band_upper_ars": _bp_upper_ars,
                    "upper_rule": _bp_rule,
                    "upper_crawl_m_pct": _bp_crawl_m,
                    "alert_margin_pct": _bp_alert_m,
                    "defense_order": ["rate", "fx_interv"] if _bp_order_lbl == "rate_first" else ["fx_interv", "rate"],
                    "enable_rate_defense": _bp_en_rate,
                    "rate_cap_tna": _bp_rate_cap,
                    "enable_fx_interv": _bp_en_fx,
                    "gamma_interv_bn": _bp_gamma_iv,
                    "rin_floor_bn": _bp_rin_floor,
                    "endgame": _bp_endgame,
                }
                _tcr_cut_preview = float(st.session_state["df_hist"].loc[st.session_state["df_hist"]["trimestre"].astype(str) == str(clean_cut), "tcr"].iloc[0]) if not st.session_state["df_hist"].empty else 103.0
                _tcr_max_preview = _tcr_cut_preview * (_bp_upper_ars / max(_bp_tcn_cut, 1.0))
                st.caption(
                    f"📐 Techo real inicial implícito al corte `{clean_cut}`: **`TCR = {_tcr_max_preview:.1f}`** "
                    f"(margen `+{(_bp_upper_ars / max(_bp_tcn_cut, 1.0) - 1.0) * 100.0:.1f}%` desde `${_bp_tcn_cut:,.0f}` hasta `${_bp_upper_ars:,.0f}`)."
                )

        _run_ctx_key = (
            str(clean_cut),
            int(sel_horizon),
            str(clean_mem),
            tuple(active_codes),
            str(seq_ref_code),
            tuple(sorted(cond_channels_set)),
            round(float(oos_pi_ext_q), 4),
            json.dumps(fx_band_policy, sort_keys=True) if fx_band_policy else "no_band",
        )
        _c_btn_oos, _c_info_oos = st.columns([1.4, 2.6])
        run_oos_clicked = _c_btn_oos.button(
            "▶ Ejecutar Simulación del Laboratorio",
            type="primary",
            use_container_width=True,
            key="btn_run_oos_lab",
        )
        if seq_expect_mode:
            _cond_lbls = ", ".join(f"`{c}`" for c in sorted(cond_channels_set))
            _c_info_oos.info(f"🔄 **Condicionamiento Activo en:** {_cond_lbls} — al presionar **Ejecutar**, los valores cargados distintos de `0` se tratarán como datos observados/objetivo.")
        else:
            _c_info_oos.caption("💡 Editá la matriz de shocks y anclas sin recálculos automáticos; presioná **▶ Ejecutar Simulación del Laboratorio** para proyectar.")

        _cached_oos_bundle = st.session_state.get("oos_lab_cached_run")
        _need_init_run = (_cached_oos_bundle is None) or (_cached_oos_bundle.get("ctx") != _run_ctx_key)

        if run_oos_clicked or _need_init_run:
            _active_oos_shocks = cf_custom_shocks
            _audit_df_out = None

            if seq_expect_mode and cf_custom_shocks:
                # Orden causal intra-trimestre: primero shocks de costos/política/financieros,
                # luego cambiarios (eps_e/eps_q) y al final salario (eps_w), re-evaluando
                # expectativas intra-trimestre para que la deflación nominal→real y el passthrough
                # cambiario del mismo trimestre no desvíen el salario real objetivo.
                _late_fx = {"eps_e", "eps_q"}
                _late_w = {"eps_w"}
                _cond_all = [c[0] for c in CANONICAL_SHOCK_CHANNELS if c[0] in cond_channels_set]
                _cond_order = (
                    [c for c in _cond_all if c not in _late_fx and c not in _late_w]
                    + [c for c in _cond_all if c in _late_fx]
                    + [c for c in _cond_all if c in _late_w]
                )
                _seq_shocks: Dict[int, Dict[str, float]] = {
                    int(_step): {
                        str(_sk): float(_sv)
                        for _sk, _sv in _sd.items()
                        if str(_sk) not in cond_channels_set
                    }
                    for _step, _sd in cf_custom_shocks.items()
                }
                _seq_shocks = {_step: _sd for _step, _sd in _seq_shocks.items() if _sd}

                _anchor_tcr = float(
                    st.session_state["df_hist"]
                    .loc[st.session_state["df_hist"]["trimestre"].astype(str) == str(clean_cut), "tcr"]
                    .iloc[-1]
                )
                _hist_to_cut = st.session_state["df_hist"][
                    st.session_state["df_hist"]["trimestre"].astype(str) <= str(clean_cut)
                ]
                _df_m_seq = st.session_state.get("df_monthly")
                _w_q_factors = []
                if _df_m_seq is not None and not _df_m_seq.empty and "salario_real_idx" in _df_m_seq.columns:
                    _q_sal_s = _df_m_seq.groupby("trimestre")["salario_real_idx"].mean().sort_index()
                    _q_sal_s = _q_sal_s[_q_sal_s.index.astype(str) <= str(clean_cut)]
                    _q_sal_fac = (_q_sal_s / _q_sal_s.shift(1)).dropna().tail(3).to_numpy(dtype=float)
                    _w_q_factors = [float(max(_fv, 0.2)) for _fv in _q_sal_fac]
                if len(_w_q_factors) < 3:
                    _w_tail3 = _hist_to_cut["salario_real"].tail(3).to_numpy(dtype=float)
                    _w_q_factors = [float(max(1.0 + _wv / 100.0, 0.2)) ** 0.25 for _wv in _w_tail3]
                while len(_w_q_factors) < 3:
                    _w_q_factors.insert(0, 1.0)

                _tot_eq_ref = max(float(st.session_state["steady_state"].get("tot_eq", 136.8)), 1.0)
                _cond_obs_map = {
                    "eps_pi": ("ipc_total", 1.0, "% i.a."),
                    "eps_reg": ("ipc_regulados", 1.0, "% i.a."),
                    "eps_y": ("pib_total", 1.0, "% i.a."),
                    "eps_agro": ("pib_agro_min", 1.0, "% i.a."),
                    "eps_ind": ("pib_industria", 1.0, "% i.a."),
                    "eps_i": ("tasa_bcra", 1.0, "% TNA"),
                    "eps_embi": ("embi", 0.01, "pb→100pb"),
                    "eps_b": ("brecha_ccl", 1.0, "% brecha"),
                    "eps_res": ("reservas_netas_var", 1.0, "USD MM"),
                    "eps_fisc": ("fisc_primario", -1.0, "% PIB"),
                    "eps_tot": ("tot", 100.0 / _tot_eq_ref, "índice TdI→%"),
                }

                # Factor de ganancia contemporánea (Z @ Q) del modelo primario para que el condicionamiento
                # (¿Condicional? = True) alcance con precisión el nivel objetivo ingresado en ese trimestre.
                _cond_ref_model = next((m for m in active_models if m.code == seq_ref_code), active_models[0])
                _cond_ref_p = st.session_state["school_params"].get(_cond_ref_model.code, st.session_state["params"])
                _cond_ref_sol = _cond_ref_model.solve(_cond_ref_p)
                _cond_Z_ext, _, _ = _cond_ref_model.extended_observable_matrix(_cond_ref_p, st.session_state["steady_state"])
                _cond_Q = _cond_ref_sol.get("Q") if _cond_ref_sol.get("solved", False) else None

                def _gain_for_channel(_ch_code: str, _obs_col: Optional[str], _scale_mult: float = 1.0) -> float:
                    if _cond_Q is None or _obs_col is None or _obs_col not in NUMERIC_OBS_COLUMNS:
                        return 1.0
                    try:
                        _obs_i = NUMERIC_OBS_COLUMNS.index(_obs_col)
                        _e_unit = map_semantic_shocks_to_model({_ch_code: 1.0}, _cond_ref_model.shock_names)
                        _dy_unit = float(_cond_Z_ext[_obs_i, :] @ (_cond_Q @ _e_unit))
                        if _ch_code in ("eps_e", "eps_q"):
                            # En TCR, _surp está expresado en % de variación sobre _prev_tcr (~100), mientras Z_ext proyecta puntos de índice
                            _tcr_eq_g = max(float(st.session_state["steady_state"].get("tcr_eq", 116.7)), 1.0)
                            _g_eff = _dy_unit * (100.0 / _tcr_eq_g)
                        else:
                            _g_eff = _dy_unit * _scale_mult
                        return float(_g_eff) if abs(_g_eff) > 0.15 else 1.0
                    except Exception:
                        return 1.0

                def _eval_seq_state(_cur_shocks: Dict[int, Dict[str, float]]):
                    _r_s, _e_s = get_cached_pseudo_oos_extended(
                        model_codes=active_codes,
                        df_hist=st.session_state["df_hist"],
                        memory_start=clean_mem,
                        cutoff_quarter=clean_cut,
                        horizon=sel_horizon,
                        base_params=st.session_state["params"],
                        school_params=st.session_state["school_params"],
                        custom_shocks=_cur_shocks if _cur_shocks else None,
                        target_steady_states=target_steady_states,
                        steady_state=st.session_state["steady_state"],
                        adaptive_anchors=bool(enable_adaptive_anchors) if use_prospective_anchor else False,
                        credibility_weight=float(credibility_val) if use_prospective_anchor else 1.0,
                    )
                    return _r_s.dict_simulated_paths.get(seq_ref_code), _e_s.get(seq_ref_code)

                _audit_rows = []
                for _h in range(sel_horizon):
                    _qn = oos_sim_quarters[_h]
                    _step_targets = cf_custom_shocks.get(_h, {})
                    _has_seq_target = any(_k in _step_targets for _k in _cond_order)
                    if not _has_seq_target:
                        _df_noop, _ = _eval_seq_state(_seq_shocks)
                        _w_exp_noop = float(_df_noop["w_real"].iloc[_h]) if (_df_noop is not None and len(_df_noop) > _h) else 0.0
                        _w_q_factors.append(float(max(1.0 + _w_exp_noop / 100.0, 0.2)) ** 0.25)
                        continue

                    _qpm_df, _ext_df = _eval_seq_state(_seq_shocks)
                    _dirty_intra_q = False

                    for _sc in _cond_order:
                        if _sc not in _step_targets:
                            continue
                        # Re-evaluar expectativas intra-trimestre cada vez que un shock previo en este mismo
                        # trimestre ya alteró el estado (ej. eps_tot -> eps_agro, eps_i/eps_e -> eps_ind, etc.)
                        if _dirty_intra_q:
                            _qpm_df, _ext_df = _eval_seq_state(_seq_shocks)
                            _dirty_intra_q = False

                        _obj_f = float(_step_targets[_sc])
                        _exp_val = 0.0
                        _obj_eff = _obj_f
                        _surp = _obj_f
                        _note_extra = ""
                        _ch_label = _sc

                        if _sc in ("eps_e", "eps_q") and _qpm_df is not None and len(_qpm_df) > _h:
                            _col_q = "rer" if "rer" in _qpm_df.columns else "tcr"
                            _prev_tcr = _anchor_tcr if _h == 0 else float(_qpm_df[_col_q].iloc[_h - 1])
                            _curr_tcr = float(_qpm_df[_col_q].iloc[_h])
                            _exp_val = ((_curr_tcr / _prev_tcr) - 1.0) * 100.0 if _prev_tcr > 0 else 0.0
                            if _sc == "eps_e":
                                _pi_ann_h = float(_step_targets["eps_pi"]) if ("eps_pi" in _step_targets and "eps_pi" in cond_channels_set) else (float(_qpm_df["pi_anual"].iloc[_h]) if "pi_anual" in _qpm_df.columns else 20.0)
                                _pi_q_fac = float(max(1.0 + _pi_ann_h / 100.0, 0.2)) ** 0.25
                                _pi_ext_fac = 1.0 + float(oos_pi_ext_q) / 100.0
                                _obj_eff = ((((1.0 + _obj_f / 100.0) * _pi_ext_fac) / _pi_q_fac) - 1.0) * 100.0
                                _note_extra = f"TCN {_obj_f:+.2f}% · π* {oos_pi_ext_q:+.2f}% / IPCq {(_pi_q_fac - 1)*100:+.2f}%"
                                _ch_label = "eps_e (Nom→Real)"
                            else:
                                _ch_label = "eps_q (ΔTCR %)"
                            _g_fx = _gain_for_channel(_sc, "tcr", 1.0)
                            _surp = (_obj_eff - _exp_val) / _g_fx
                        elif _sc == "eps_w" and _qpm_df is not None and len(_qpm_df) > _h:
                            _col_w = "w_real" if "w_real" in _qpm_df.columns else "salario_real"
                            _exp_val = float(_qpm_df[_col_w].iloc[_h])
                            _pi_ann_h = float(_step_targets["eps_pi"]) if ("eps_pi" in _step_targets and "eps_pi" in cond_channels_set) else (float(_qpm_df["pi_anual"].iloc[_h]) if "pi_anual" in _qpm_df.columns else 20.0)
                            _pi_q_fac = float(max(1.0 + _pi_ann_h / 100.0, 0.2)) ** 0.25
                            _dw_q_fac = (1.0 + _obj_f / 100.0) / _pi_q_fac
                            _w_q_factors.append(_dw_q_fac)
                            _prod4 = float(np.prod(_w_q_factors[-4:]))
                            _obj_eff = (_prod4 - 1.0) * 100.0
                            _note_extra = f"Nom {_obj_f:+.2f}% / IPCq {(_pi_q_fac - 1)*100:+.2f}%"
                            _ch_label = "eps_w (Nom→Real)"
                            _g_w = _gain_for_channel("eps_w", "salario_real", 1.0)
                            _surp = (_obj_eff - _exp_val) / _g_w
                        elif _sc in _cond_obs_map and _ext_df is not None and len(_ext_df) > _h:
                            _obs_c, _scale_s, _unit_s = _cond_obs_map[_sc]
                            if _obs_c in _ext_df.columns:
                                _exp_val = float(_ext_df[_obs_c].iloc[_h])
                                _g_ch = _gain_for_channel(_sc, _obs_c, _scale_s)
                                _surp = ((_obj_f - _exp_val) * _scale_s) / _g_ch
                                _note_extra = f"Obs: {_obs_c} ({_unit_s})"
                        else:
                            _note_extra = "Sin observable directo; shock puro"
                            _surp = _obj_f

                        if _h not in _seq_shocks:
                            _seq_shocks[_h] = {}
                        _seq_shocks[_h][_sc] = float(_surp)
                        _dirty_intra_q = True
                        _audit_rows.append({
                            "Trimestre": _qn,
                            "Canal": _ch_label,
                            "Esperado Actualizado": round(_exp_val, 2),
                            "Objetivo Cargado": round(_obj_eff, 2),
                            "Sorpresa Neta Inyectada": round(_surp, 2),
                            "Detalle": _note_extra,
                        })

                    if "eps_w" not in _step_targets or "eps_w" not in cond_channels_set:
                        _df_post_w, _ = _eval_seq_state(_seq_shocks) if _dirty_intra_q else (_qpm_df, _ext_df)
                        _w_exp_skip = float(_df_post_w["w_real"].iloc[_h]) if (_df_post_w is not None and len(_df_post_w) > _h and "w_real" in _df_post_w.columns) else 0.0
                        _w_q_factors.append(float(max(1.0 + _w_exp_skip / 100.0, 0.2)) ** 0.25)

                _active_oos_shocks = _seq_shocks if _seq_shocks else None
                if _audit_rows:
                    _audit_df_out = pd.DataFrame(_audit_rows)

            _oos_res_new = get_cached_pseudo_oos(
                model_codes=active_codes,
                df_hist=st.session_state["df_hist"],
                memory_start=clean_mem,
                cutoff_quarter=clean_cut,
                horizon=sel_horizon,
                base_params=st.session_state["params"],
                school_params=st.session_state["school_params"],
                custom_shocks=_active_oos_shocks,
                target_steady_states=target_steady_states,
                steady_state=st.session_state["steady_state"],
                adaptive_anchors=bool(enable_adaptive_anchors) if use_prospective_anchor else False,
                credibility_weight=float(credibility_val) if use_prospective_anchor else 1.0,
                fx_band_policy=fx_band_policy,
            )
            st.session_state["oos_lab_cached_run"] = {
                "ctx": _run_ctx_key,
                "oos_res": _oos_res_new,
                "audit_df": _audit_df_out,
                "has_shocks": _active_oos_shocks is not None and len(_active_oos_shocks) > 0,
            }
            if run_oos_clicked:
                st.success("✅ Simulación del laboratorio ejecutada.")

        _active_bundle = st.session_state["oos_lab_cached_run"]
        oos_res = _active_bundle["oos_res"]
        has_cf_shocks = bool(_active_bundle.get("has_shocks", has_cf_shocks))
        if _active_bundle.get("audit_df") is not None:
            with st.expander("📋 Auditoría de Expectativas y Sorpresas Netas (Ajuste Secuencial)", expanded=True):
                st.dataframe(_active_bundle["audit_df"], use_container_width=True, hide_index=True)

        _band_ev_map = getattr(oos_res, "dict_band_events", {}) or {}
        _band_ev_primary = _band_ev_map.get(active_codes[0], []) if active_codes else []
        if _band_ev_primary:
            with st.expander(f"🛡️ Bitácora Trimestral de Bandas Cambiarias y Reacciones ({active_codes[0]})", expanded=True):
                st.dataframe(pd.DataFrame(_band_ev_primary), use_container_width=True, hide_index=True)

        df_obs_win = oos_res.df_observed_window
        sim_paths_oos = oos_res.dict_simulated_paths
        df_metrics_oos = oos_res.df_metrics_oos
        ext_paths_oos = getattr(oos_res, "dict_extended_paths", {}) or {}
        df_obs_ext = getattr(oos_res, "df_observed_extended", None)

        if active_codes and active_codes[0] in ext_paths_oos and "tcn_ars" in ext_paths_oos[active_codes[0]].columns:
            _df_tcn_p = ext_paths_oos[active_codes[0]]
            _tcn_end = float(_df_tcn_p["tcn_ars"].iloc[-1])
            _tcn_q_end = str(_df_tcn_p.index[-1])
            _tcn_q0 = float(_df_tcn_p["tcn_ars"].iloc[0])
            _tcn_dic_var = ((_tcn_end / _tcn_q0) - 1.0) * 100.0 if _tcn_q0 > 0 else 0.0
            _tcn_strip = " · ".join(
                f"**{q}**: ${float(_df_tcn_p.loc[q, 'tcn_ars']):,.0f}" for q in _df_tcn_p.index
            )
            st.info(
                f"💵 **TCN Oficial Derivado ({active_codes[0]}, ARS/USD):** {_tcn_strip} "
                f"*(cierre {_tcn_q_end}: **${_tcn_end:,.0f}**, var. vs {_df_tcn_p.index[0]}: **{_tcn_dic_var:+.1f}%**)*"
            )

        # Simulación baseline sin shocks (para comparar si hay shocks activos)
        sim_paths_base = None
        ext_paths_base = {}
        if has_cf_shocks:
            base_res = get_cached_pseudo_oos(
                model_codes=active_codes,
                df_hist=st.session_state["df_hist"],
                memory_start=clean_mem,
                cutoff_quarter=clean_cut,
                horizon=sel_horizon,
                base_params=st.session_state["params"],
                school_params=st.session_state["school_params"],
                custom_shocks=None,
                target_steady_states=target_steady_states,
                steady_state=st.session_state["steady_state"],
                adaptive_anchors=bool(enable_adaptive_anchors) if use_prospective_anchor else False,
                credibility_weight=float(credibility_val) if use_prospective_anchor else 1.0,
            )
            sim_paths_base = base_res.dict_simulated_paths
            ext_paths_base = getattr(base_res, "dict_extended_paths", {}) or {}

        # Diagnóstico Kalman sobre la ventana real (clean_mem .. último observado) para explicar la realidad y los errores OOS
        _kf_oos_bundle = None
        try:
            _kf_primary_model = active_models[0]
            _kf_p = st.session_state["school_params"].get(_kf_primary_model.code, st.session_state["params"])
            _kf_sol = _kf_primary_model.solve(_kf_p)
            _df_kf_win = st.session_state["df_hist"][
                st.session_state["df_hist"]["trimestre"].astype(str) >= str(clean_mem)
            ].reset_index(drop=True)
            if _kf_sol.get("solved", False) and len(_df_kf_win) >= 2:
                _kf_out = run_kalman_filter(_kf_primary_model, _kf_sol, _df_kf_win, _kf_p, st.session_state["steady_state"])
                _kf_qs = _df_kf_win["trimestre"].astype(str).tolist()
                _kf_eps_nat = pd.DataFrame(
                    _kf_out["shocks_est"], index=_kf_qs, columns=_kf_primary_model.shock_names
                ).round(3)
                _kf_sig_vec = np.sqrt(np.maximum(np.diag(_kf_sol["Sigma_eps"]), 1e-12))
                _kf_eps_sig = _kf_eps_nat.div(_kf_sig_vec, axis=1).round(2)
                # Descomposición histórica de PIB (y_serv/y_dom/y_gap) e Inflación (pi)
                _st_names = _kf_primary_model.state_names
                _hd_cols = list(_kf_primary_model.shock_names) + ["cond_inicial"]
                _idx_pi = _st_names.index("pi") if "pi" in _st_names else 0
                _hd_pi = pd.DataFrame(_kf_out["hist_decomp"][:, _idx_pi, :], index=_kf_qs, columns=_hd_cols).round(2)
                if "y_serv" in _st_names and "y_ind" in _st_names and "y_prim" in _st_names:
                    _w_p = float(np.clip(_kf_p.get("omega_prim", 0.22), 0.10, 0.35))
                    _w_i = float(np.clip(_kf_p.get("omega_ind", 0.15), 0.08, 0.25))
                    _w_s = max(1.0 - _w_p - _w_i, 0.40)
                    _ws = _w_s + _w_i + _w_p
                    _hd_y_arr = (
                        (_w_s / _ws) * _kf_out["hist_decomp"][:, _st_names.index("y_serv"), :]
                        + (_w_i / _ws) * _kf_out["hist_decomp"][:, _st_names.index("y_ind"), :]
                        + (_w_p / _ws) * _kf_out["hist_decomp"][:, _st_names.index("y_prim"), :]
                    )
                elif "y_dom" in _st_names and "y_prim" in _st_names:
                    _w_p = float(np.clip(_kf_p.get("omega_prim", 0.22), 0.10, 0.35))
                    _hd_y_arr = (
                        (1.0 - _w_p) * _kf_out["hist_decomp"][:, _st_names.index("y_dom"), :]
                        + _w_p * _kf_out["hist_decomp"][:, _st_names.index("y_prim"), :]
                    )
                else:
                    _idx_y = _st_names.index("y_gap") if "y_gap" in _st_names else 0
                    _hd_y_arr = _kf_out["hist_decomp"][:, _idx_y, :]
                _hd_y = pd.DataFrame(_hd_y_arr, index=_kf_qs, columns=_hd_cols).round(2)
                _oos_obs_qs = [q for q in oos_sim_quarters if q in _kf_qs]
                _kf_obs_decomp = compute_observable_historical_decomposition(
                    _kf_primary_model, _kf_out, _kf_qs, _kf_p, st.session_state["steady_state"]
                )
                _kf_oos_bundle = {
                    "model": _kf_primary_model,
                    "eps_nat": _kf_eps_nat,
                    "eps_sig": _kf_eps_sig,
                    "hd_y": _hd_y,
                    "hd_pi": _hd_pi,
                    "obs_decomp": _kf_obs_decomp,
                    "oos_obs_qs": _oos_obs_qs,
                }
        except Exception as _e_kf_oos:
            st.caption(f"⚠️ Diagnóstico Kalman OOS no disponible: {_e_kf_oos}")
            _kf_oos_bundle = None

        # Descomposición del escenario estimado OOS (Baseline + contribución exacta en pp de cada shock cargado)
        _sim_obs_decomp = {}
        try:
            _m_dec = active_models[0]
            _p_dec = st.session_state["school_params"].get(_m_dec.code, st.session_state["params"])
            _sol_dec = _m_dec.solve(_p_dec)
            _base_ext_dec = ext_paths_base.get(_m_dec.code) if ext_paths_base else ext_paths_oos.get(_m_dec.code)
            _sh_for_dec = _active_oos_shocks if "_active_oos_shocks" in locals() and _active_oos_shocks else cf_custom_shocks
            _sim_obs_decomp = compute_oos_channel_decomposition(
                model=_m_dec,
                sol=_sol_dec,
                oos_quarters=list(oos_sim_quarters),
                params=_p_dec,
                steady_state=st.session_state["steady_state"],
                custom_shocks=_sh_for_dec,
                baseline_ext=_base_ext_dec,
            )
        except Exception as _e_sim_dec:
            st.caption(f"⚠️ Descomposición de escenario OOS no disponible: {_e_sim_dec}")
            _sim_obs_decomp = {}

        # Tabla de errores Simulado - Observado para las 20 variables en los trimestres observados del horizonte
        _df_err_ext = None
        _prim_code_xl = active_models[0].code
        if _prim_code_xl in ext_paths_oos and df_obs_ext is not None:
            _common_qs = [q for q in ext_paths_oos[_prim_code_xl].index if q in df_obs_ext.index]
            _common_cols = [c for c in df_obs_ext.columns if c in ext_paths_oos[_prim_code_xl].columns]
            if _common_qs and _common_cols:
                _df_err_ext = (
                    ext_paths_oos[_prim_code_xl].loc[_common_qs, _common_cols] - df_obs_ext.loc[_common_qs, _common_cols]
                ).round(3)

        # Tabla mensualizada OOS (si vis_freq != "Trimestral")
        _df_oos_monthly_tbl = None
        if _prim_code_xl in ext_paths_oos:
            _ext_m_src = ext_paths_oos[_prim_code_xl].copy()
            _m_rows = []
            _ipc_cols_m = [c for c in ("ipc_total", "ipc_nucleo", "ipc_bienes", "ipc_servicios", "ipc_regulados") if c in _ext_m_src.columns]
            for _q_str in _ext_m_src.index:
                _p_q = pd.Period(str(_q_str), freq="Q")
                _m_start = _p_q.asfreq("M", "start")
                for _mo_off in range(3):
                    _m_lbl = str(_m_start + _mo_off)
                    _r_m = {"mes": _m_lbl, "trimestre": str(_q_str)}
                    for _ic in _ipc_cols_m:
                        _ann_v = float(_ext_m_src.loc[_q_str, _ic])
                        if vis_freq == "Mensual (Mensualizada m/m)":
                            _r_m[f"{_ic}_mm%"] = round(((1.0 + max(_ann_v, -95.0) / 100.0) ** (1.0 / 12.0) - 1.0) * 100.0, 2)
                        else:
                            _r_m[f"{_ic}_ia%"] = round(_ann_v, 2)
                    for _lev_c in ("tcn_ars", "tcr", "brecha_ccl", "tasa_bcra", "embi", "pib_total", "salario_real", "rin_stock_bn", "deuda_pib"):
                        if _lev_c in _ext_m_src.columns:
                            _r_m[_lev_c] = round(float(_ext_m_src.loc[_q_str, _lev_c]), 2)
                    _m_rows.append(_r_m)
            if _m_rows:
                _df_oos_monthly_tbl = pd.DataFrame(_m_rows)

        # Descarga en Excel del experimento del Laboratorio OOS (TODAS las 20 variables + Errores + Descomp + Kalman)
        try:
            _xl_buf = io.BytesIO()
            _xl_proj_names = {"TANK_MS": "Proyeccion_TANK_2S", "TANK_3S": "Proyeccion_TANK_3S", "TANK_BM_LAB": "Proyeccion_M6_BM_LAB", "TANK_AR": "Proyeccion_SOE_TANK"}
            _xl_base_names = {"TANK_MS": "Baseline_TANK_2S", "TANK_3S": "Baseline_TANK_3S", "TANK_BM_LAB": "Baseline_M6_BM_LAB", "TANK_AR": "Baseline_SOE_TANK"}
            with pd.ExcelWriter(_xl_buf, engine="openpyxl") as _xl_writer:
                for _m in active_models:
                    if _m.code in ext_paths_oos:
                        ext_paths_oos[_m.code].round(3).to_excel(
                            _xl_writer, sheet_name=_xl_proj_names.get(_m.code, f"Proyeccion_{_m.code}")[:31]
                        )
                    elif _m.code in sim_paths_oos:
                        sim_paths_oos[_m.code].round(3).to_excel(
                            _xl_writer, sheet_name=_xl_proj_names.get(_m.code, f"Proyeccion_{_m.code}")[:31]
                        )
                if df_obs_ext is not None and not df_obs_ext.empty:
                    df_obs_ext.round(3).to_excel(_xl_writer, sheet_name="Observado")
                elif df_obs_win is not None and not df_obs_win.empty:
                    df_obs_win.round(3).to_excel(_xl_writer, sheet_name="Observado")
                if ext_paths_base or sim_paths_base:
                    for _m in active_models:
                        if _m.code in ext_paths_base:
                            ext_paths_base[_m.code].round(3).to_excel(
                                _xl_writer, sheet_name=_xl_base_names.get(_m.code, f"Baseline_{_m.code}")[:31]
                            )
                        elif sim_paths_base and _m.code in sim_paths_base:
                            sim_paths_base[_m.code].round(3).to_excel(
                                _xl_writer, sheet_name=_xl_base_names.get(_m.code, f"Baseline_{_m.code}")[:31]
                            )
                if _df_err_ext is not None and not _df_err_ext.empty:
                    _df_err_ext.to_excel(_xl_writer, sheet_name="Errores_Sim_vs_Obs")
                if _sim_obs_decomp:
                    _sim_dec_rows = []
                    for _vc_d, _df_d in _sim_obs_decomp.items():
                        _tmp_d = _df_d.copy()
                        _tmp_d.insert(0, "Trimestre", _tmp_d.index)
                        _tmp_d.insert(0, "Variable", _vc_d)
                        _tmp_d["Total_Estimado"] = _df_d.sum(axis=1).round(3)
                        _sim_dec_rows.append(_tmp_d.reset_index(drop=True))
                    if _sim_dec_rows:
                        pd.concat(_sim_dec_rows, ignore_index=True).to_excel(
                            _xl_writer, sheet_name="Descomp_Sim_Componentes", index=False
                        )
                if df_metrics_oos is not None and not df_metrics_oos.empty:
                    df_metrics_oos.to_excel(_xl_writer, sheet_name="Metricas_OOS", index=False)
                if _active_bundle.get("audit_df") is not None:
                    _active_bundle["audit_df"].to_excel(_xl_writer, sheet_name="Auditoria_Secuencial", index=False)
                if cf_custom_shocks:
                    pd.DataFrame.from_dict(cf_custom_shocks, orient="index").to_excel(_xl_writer, sheet_name="Shocks_Cargados")
                if _kf_oos_bundle is not None:
                    _kf_oos_bundle["eps_nat"].to_excel(_xl_writer, sheet_name="Kalman_Shocks_Nat")
                    _kf_oos_bundle["eps_sig"].to_excel(_xl_writer, sheet_name="Kalman_Shocks_Sigma")
                    _kf_oos_bundle["hd_y"].to_excel(_xl_writer, sheet_name="Kalman_Descomp_PIB")
                    _kf_oos_bundle["hd_pi"].to_excel(_xl_writer, sheet_name="Kalman_Descomp_IPC")
                    if _kf_oos_bundle.get("obs_decomp"):
                        _kf_dec_rows = []
                        for _vc_k, _df_k in _kf_oos_bundle["obs_decomp"].items():
                            _sub_k = _df_k.loc[_kf_oos_bundle["oos_obs_qs"]] if _kf_oos_bundle["oos_obs_qs"] else _df_k.tail(6)
                            _tmp_k = _sub_k.copy()
                            _tmp_k.insert(0, "Trimestre", _tmp_k.index)
                            _tmp_k.insert(0, "Variable", _vc_k)
                            _tmp_k["Total_Kalman"] = _sub_k.sum(axis=1).round(3)
                            _kf_dec_rows.append(_tmp_k.reset_index(drop=True))
                        if _kf_dec_rows:
                            pd.concat(_kf_dec_rows, ignore_index=True).to_excel(
                                _xl_writer, sheet_name="Kalman_Obs_Componentes", index=False
                            )
                if vis_freq != "Trimestral" and _df_oos_monthly_tbl is not None:
                    _df_oos_monthly_tbl.to_excel(_xl_writer, sheet_name="Mensualizado_OOS", index=False)
                _df_m_xl = st.session_state.get("df_monthly")
                _meta_m_xl = st.session_state.get("monthly_meta", {})
                if _df_m_xl is not None and not _df_m_xl.empty:
                    from core.monthly_nowcast import (
                        disaggregate_tank3s_to_monthly_dynamic,
                        run_monthly_nowcast,
                    )

                    _xl_overrides = None
                    if st.session_state.get("oos_m_use_rt_ov", False):
                        _last_m_xl = str(_df_m_xl["fecha"].iloc[-1])
                        _next_m_xl = str(pd.Period(_last_m_xl, freq="M") + 1)
                        _xl_overrides = {
                            _next_m_xl: {
                                "tc_oficial": float(st.session_state.get("oos_m_ov_tc", 1525.0)),
                                "embi": float(st.session_state.get("oos_m_ov_embi", 660.0)),
                                "brecha_ccl": float(st.session_state.get("oos_m_ov_br", 7.0)),
                                "tasa_badlar": float(st.session_state.get("oos_m_ov_bad", 22.6)),
                            }
                        }

                    _xl_m_code = (
                        st.session_state.get("oos_m_dyn_school")
                        if st.session_state.get("oos_m_dyn_school") in ext_paths_oos
                        else ("TANK_3S" if "TANK_3S" in ext_paths_oos else (active_codes[0] if active_codes and active_codes[0] in ext_paths_oos else None))
                    )
                    if _xl_m_code is not None:
                        _df_m_dyn_xl = disaggregate_tank3s_to_monthly_dynamic(
                            df_fc_quarterly=ext_paths_oos[_xl_m_code],
                            df_monthly_hist=_df_m_xl,
                            last_complete_quarter=clean_cut,
                            overrides=_xl_overrides,
                            bridge_meta=_meta_m_xl,
                        )
                        if not _df_m_dyn_xl.empty:
                            _df_m_dyn_xl.to_excel(
                                _xl_writer,
                                sheet_name=f"Mensual_Dinamico_{_xl_m_code}"[:31],
                                index=False,
                            )

                    _nc_xl = run_monthly_nowcast(
                        df_monthly_hist=_df_m_xl,
                        overrides=_xl_overrides,
                        horizon_months=4,
                        bridge_meta=_meta_m_xl,
                    )
                    _q_nc_xl = _nc_xl.get("quarter_nowcast", {})
                    _co_nc_xl = _nc_xl.get("carryover_next_quarter", {})
                    if _q_nc_xl:
                        _nc_rows_xl = [{"Indicador": k, "Valor": v} for k, v in _q_nc_xl.items()]
                        _nc_rows_xl.extend([{"Indicador": k, "Valor": v} for k, v in _co_nc_xl.items()])
                        pd.DataFrame(_nc_rows_xl).to_excel(
                            _xl_writer,
                            sheet_name="Nowcast_Cierre_Q",
                            index=False,
                        )

                    if _xl_m_code is not None:
                        from core.monthly_nowcast import build_level_indices_dataframe

                        _df_idx_xl = build_level_indices_dataframe(
                            df_monthly_hist=_df_m_xl,
                            df_hist_quarterly=st.session_state["df_hist"],
                            df_fc_quarterly=ext_paths_oos[_xl_m_code],
                            cutoff_quarter=clean_cut,
                            bridge_meta=_meta_m_xl,
                            start_display_quarter="2020Q1",
                        )
                        if not _df_idx_xl.empty:
                            _df_idx_xl.to_excel(
                                _xl_writer,
                                sheet_name="Indices_Nivel_Base100",
                                index=False,
                            )
            st.download_button(
                label="📥 Descargar Excel Completo del Laboratorio (20 Variables + Componentes + Kalman + Mensual + Índices Base 100) (.xlsx)",
                data=_xl_buf.getvalue(),
                file_name=f"laboratorio_oos_{'_'.join(active_codes)}_{clean_cut}_H{sel_horizon}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="btn_dl_oos_excel",
            )
        except Exception as _xl_err:
            st.warning(f"No se pudo generar el Excel del laboratorio: {_xl_err}")

        if has_cf_shocks and cf_custom_shocks:
            shock_summary_list = []
            for h_idx, step_sh in sorted(cf_custom_shocks.items()):
                q_lbl = oos_sim_quarters[h_idx] if h_idx < len(oos_sim_quarters) else f"T+{h_idx+1}"
                pairs = ", ".join([f"**{k}** = {v:+.1f}" for k, v in step_sh.items()])
                shock_summary_list.append(f"{q_lbl} [{pairs}]")
            sh_str = " | ".join(shock_summary_list)
            cf_pers_name = cf_pers.split('(')[0].strip() if "cf_pers" in locals() else "Personalizado"
            st.info(
                f"🔬 **Experimento Contrafáctico Activo:** Evaluando la respuesta de los modelos activos "
                f"frente a la realidad observada con los siguientes shocks: {sh_str} ({cf_pers_name})."
            )

            if sim_paths_base:
                cons_oos_q = pd.concat([sim_paths_oos[m.code] for m in active_models if m.code in sim_paths_oos]).groupby(level=0).mean()
                cons_base_q = pd.concat([sim_paths_base[m.code] for m in active_models if m.code in sim_paths_base]).groupby(level=0).mean()
                q1_target = oos_sim_quarters[0]
                if q1_target in cons_oos_q.index and q1_target in cons_base_q.index:
                    d_pi_val = float(cons_oos_q.loc[q1_target, "pi_anual"] - cons_base_q.loc[q1_target, "pi_anual"])
                    d_y_val = float(cons_oos_q.loc[q1_target, "y_growth"] - cons_base_q.loc[q1_target, "y_growth"])
                    d_w_val = float(cons_oos_q.loc[q1_target, "w_real"] - cons_base_q.loc[q1_target, "w_real"])
                    d_rer_val = float(cons_oos_q.loc[q1_target, "rer"] - cons_base_q.loc[q1_target, "rer"])
                    d_nfa_val = float(cons_oos_q.loc[q1_target, "delta_nfa"] - cons_base_q.loc[q1_target, "delta_nfa"])

                    _oos_imp_lbl = "Consenso" if len(active_models) > 1 else active_models[0].short_name
                    st.markdown(f"##### ⚡ Impacto Neto Inmediato del Shock en `{q1_target}` ({_oos_imp_lbl} vs Baseline)")
                    m_c1, m_c2, m_c3, m_c4, m_c5 = st.columns(5)
                    m_c1.metric("Δ Inflación (T+1)", f"{d_pi_val:+.2f} pp", delta=f"Nivel: {cons_oos_q.loc[q1_target, 'pi_anual']:.1f}%", delta_color="inverse")
                    m_c2.metric("Δ PIB Crecimiento (T+1)", f"{d_y_val:+.2f} pp", delta=f"Nivel: {cons_oos_q.loc[q1_target, 'y_growth']:.1f}%")
                    m_c3.metric("Δ Salario Real (T+1)", f"{d_w_val:+.2f} pp", delta=f"Nivel: {cons_oos_q.loc[q1_target, 'w_real']:.1f}%")
                    m_c4.metric("Δ TCR Multilateral (T+1)", f"{d_rer_val:+.2f}", delta=f"Nivel: {cons_oos_q.loc[q1_target, 'rer']:.1f}")
                    m_c5.metric("Δ Reservas Netas (T+1)", f"{d_nfa_val:+.2f} bn", delta=f"Nivel: {cons_oos_q.loc[q1_target, 'delta_nfa']:.2f} USD bn")

        c_vis_m, c_vis_opt = st.columns([2.0, 1.2])
        with c_vis_m:
            vis_mode = st.radio(
                "Modo de Visualización del Experimento:",
                [
                    "📊 Trayectoria Contrafáctica vs. Realidad Observada (Niveles y Brechas)",
                    "⚡ Desvío Teórico Puro del Shock (Respuesta neta respecto al Baseline Ciego)",
                ],
                horizontal=True,
                key="cf_vis_mode_radio",
            )
        with c_vis_opt:
            show_base_lines = st.checkbox(
                "Superponer Baseline Ciego (Líneas Finas Punteadas)",
                value=has_cf_shocks,
                disabled=not has_cf_shocks,
                help="Muestra cómo habría proyectado cada escuela sin los shocks de política inyectados.",
                key="cf_show_base_chk",
            )

        # Gráfico Superpuesto OOS (Variables Clave en Tasas + Índices de Nivel Base 100)
        _OOS_INDEX_SPECS = [
            {"key": "pib_total_idx", "label": "PIB Total (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "emae_idx", "label": "EMAE Desestacionalizado (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "pib_agro_min_idx", "label": "VAB Agro/Energía/Minería (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "pib_industria_idx", "label": "VAB Industria Manufacturera (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "pib_no_transable_idx", "label": "VAB No Transable / Servicios (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "salario_real_idx", "label": "Salario Real (Nivel)", "unit": "Índice Base 2004 = 100"},
            {"key": "tcr_idx", "label": "TCR Multilateral ITCRM (Nivel)", "unit": "Índice Base dic-2015 = 100"},
        ]
        _OOS_ALL_SPECS = list(KEY_OUTPUT_SPECS) + _OOS_INDEX_SPECS
        _OOS_INDEX_KEYS = {sp["key"] for sp in _OOS_INDEX_SPECS}

        c_ch_v, c_ch_s = st.columns([1.3, 1.7])
        with c_ch_v:
            sel_oos_key = st.selectbox(
                "Seleccionar Variable Clave o Índice Base 100 para el Gráfico Fuera de Muestra:",
                options=[sp["key"] for sp in _OOS_ALL_SPECS],
                index=1,
                format_func=lambda k: next(f"{sp['label']} [{sp['unit']}]" for sp in _OOS_ALL_SPECS if sp["key"] == k),
                key="oos_chart_var",
            )
        with c_ch_s:
            sel_oos_schools = st.multiselect(
                "Escuelas Proyectadas en la Ventana Ciega:",
                options=list(active_codes),
                default=list(active_codes),
                format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
                key=f"oos_chart_schools_{'_'.join(active_codes)}",
            )
            if not sel_oos_schools:
                sel_oos_schools = list(active_codes)

        sel_oos_spec = next(sp for sp in _OOS_ALL_SPECS if sp["key"] == sel_oos_key)
        _is_idx_oos = sel_oos_key in _OOS_INDEX_KEYS
        quarters_win = list(df_obs_win.index)
        q_left = [q for q in quarters_win if q <= clean_cut]

        # Trimestres completos proyectados por los modelos (pueden proyectar prospectivamente al futuro)
        sim_sample_m = next(iter(sim_paths_oos.values()))
        oos_sim_quarters = list(sim_sample_m.index)
        q_sim_right = [clean_cut] + oos_sim_quarters

        # Trimestres observados estrictamente posteriores al corte (para contrastar contra la realidad)
        q_obs_after = [q for q in quarters_win if q > clean_cut]
        q_obs_right = [clean_cut] + q_obs_after

        # Eje temporal completo consolidado para Plotly
        all_plot_quarters = q_left + [q for q in oos_sim_quarters if q not in q_left]

        # Si el usuario eligió un Índice Base 100, construir series observadas (hasta el último dato real)
        # y proyectadas (estrictamente desde clean_cut, cero look-ahead) por escuela.
        _obs_idx_series = None
        _sim_idx_by_school: Dict[str, pd.Series] = {}
        _base_idx_by_school: Dict[str, pd.Series] = {}
        if _is_idx_oos:
            _df_m_ch = st.session_state.get("df_monthly")
            _meta_m_ch = st.session_state.get("monthly_meta", {})
            if _df_m_ch is not None and not _df_m_ch.empty:
                from core.monthly_nowcast import build_level_indices_dataframe

                _last_real_q_ch = str(st.session_state["df_hist"]["trimestre"].iloc[-1])
                _dummy_fc_obs = pd.DataFrame(index=[_last_real_q_ch], data={"tcr": [np.nan]})
                _df_obs_idx_full = build_level_indices_dataframe(
                    df_monthly_hist=_df_m_ch,
                    df_hist_quarterly=st.session_state["df_hist"],
                    df_fc_quarterly=_dummy_fc_obs,
                    cutoff_quarter=_last_real_q_ch,
                    bridge_meta=_meta_m_ch,
                    start_display_quarter=str(clean_mem),
                )
                if not _df_obs_idx_full.empty and sel_oos_key in _df_obs_idx_full.columns:
                    _obs_idx_series = _df_obs_idx_full.set_index("trimestre")[sel_oos_key]

                for _m_c in sel_oos_schools:
                    if _m_c in ext_paths_oos:
                        _df_s_idx = build_level_indices_dataframe(
                            df_monthly_hist=_df_m_ch,
                            df_hist_quarterly=st.session_state["df_hist"],
                            df_fc_quarterly=ext_paths_oos[_m_c],
                            cutoff_quarter=clean_cut,
                            bridge_meta=_meta_m_ch,
                            start_display_quarter=str(clean_mem),
                        )
                        if not _df_s_idx.empty and sel_oos_key in _df_s_idx.columns:
                            _sim_idx_by_school[_m_c] = _df_s_idx.set_index("trimestre")[sel_oos_key]
                    if ext_paths_base and _m_c in ext_paths_base:
                        _df_b_idx = build_level_indices_dataframe(
                            df_monthly_hist=_df_m_ch,
                            df_hist_quarterly=st.session_state["df_hist"],
                            df_fc_quarterly=ext_paths_base[_m_c],
                            cutoff_quarter=clean_cut,
                            bridge_meta=_meta_m_ch,
                            start_display_quarter=str(clean_mem),
                        )
                        if not _df_b_idx.empty and sel_oos_key in _df_b_idx.columns:
                            _base_idx_by_school[_m_c] = _df_b_idx.set_index("trimestre")[sel_oos_key]

        fig_oos = go.Figure()

        if "Trayectoria Contrafáctica" in vis_mode:
            # Línea histórica observada (a la izquierda del corte)
            if q_left:
                _y_left_vals = (
                    [_obs_idx_series.get(q, np.nan) for q in q_left]
                    if (_is_idx_oos and _obs_idx_series is not None)
                    else df_obs_win.loc[q_left, sel_oos_key].to_numpy(dtype=float)
                )
                fig_oos.add_trace(
                    go.Scatter(
                        x=q_left,
                        y=_y_left_vals,
                        mode="lines+markers",
                        name=f"Serie Histórica Observada ({clean_mem}–{clean_cut})",
                        line=dict(color="#475569", width=2.5),
                        marker=dict(size=5),
                    )
                )

            # Realidad observada (a la derecha del corte: línea negra gruesa)
            if len(q_obs_right) > 1:
                _y_right_obs = (
                    [_obs_idx_series.get(q, np.nan) for q in q_obs_right]
                    if (_is_idx_oos and _obs_idx_series is not None)
                    else df_obs_win.loc[q_obs_right, sel_oos_key].to_numpy(dtype=float)
                )
                fig_oos.add_trace(
                    go.Scatter(
                        x=q_obs_right,
                        y=_y_right_obs,
                        mode="lines+markers",
                        name="Realidad Observada INDEC/BCRA (Ventana Ciega)",
                        line=dict(color="#000000", width=4.0),
                        marker=dict(size=7, symbol="circle"),
                    )
                )

            # Proyecciones ciegas / contrafácticas de cada escuela (a la derecha del corte)
            val_cutoff = (
                float(_obs_idx_series.get(clean_cut, np.nan))
                if (_is_idx_oos and _obs_idx_series is not None)
                else float(df_obs_win.loc[clean_cut, sel_oos_key])
            )

            for m_obj in active_models:
                if m_obj.code in sel_oos_schools and m_obj.code in sim_paths_oos:
                    if _is_idx_oos:
                        _s_idx_m = _sim_idx_by_school.get(m_obj.code)
                        if _s_idx_m is None:
                            continue
                        y_proj = [val_cutoff] + [float(_s_idx_m.get(q, np.nan)) for q in oos_sim_quarters]
                    else:
                        sim_df_m = sim_paths_oos[m_obj.code]
                        y_proj = [val_cutoff] + [
                            float(sim_df_m.loc[q, sel_oos_key]) if q in sim_df_m.index else np.nan
                            for q in oos_sim_quarters
                        ]
                    lbl = f"{m_obj.short_name} (Contrafáctico)" if has_cf_shocks else f"{m_obj.short_name} (Proyección Ciega)"
                    fig_oos.add_trace(
                        go.Scatter(
                            x=q_sim_right,
                            y=y_proj,
                            mode="lines+markers",
                            name=lbl,
                            line=dict(color=m_obj.color, width=2.6, dash="dash" if not has_cf_shocks else "solid"),
                            marker=dict(size=5),
                        )
                    )
                    # Baseline sin shocks punteado si está activo
                    if has_cf_shocks and show_base_lines and sim_paths_base and m_obj.code in sim_paths_base:
                        if _is_idx_oos:
                            _b_idx_m = _base_idx_by_school.get(m_obj.code)
                            y_base = (
                                [val_cutoff] + [float(_b_idx_m.get(q, np.nan)) for q in oos_sim_quarters]
                                if _b_idx_m is not None
                                else None
                            )
                        else:
                            sim_base_m = sim_paths_base[m_obj.code]
                            y_base = [val_cutoff] + [
                                float(sim_base_m.loc[q, sel_oos_key]) if q in sim_base_m.index else np.nan
                                for q in oos_sim_quarters
                            ]
                        if y_base is not None:
                            fig_oos.add_trace(
                                go.Scatter(
                                    x=q_sim_right,
                                    y=y_base,
                                    mode="lines",
                                    name=f"{m_obj.short_name} (Base sin shocks)",
                                    line=dict(color=m_obj.color, width=1.4, dash="dot"),
                                    opacity=0.6,
                                    showlegend=False,
                                )
                            )
            y_title_lbl = f"{sel_oos_spec['label']} [{sel_oos_spec['unit']}]"
        else:
            # Modo Desvío Teórico Puro: Delta = y_shock - y_base
            y_title_lbl = f"Δ {sel_oos_spec['label']} (Desvío neto respecto al baseline)"
            for m_obj in active_models:
                if m_obj.code in sel_oos_schools and m_obj.code in sim_paths_oos:
                    if _is_idx_oos:
                        _s_idx_m = _sim_idx_by_school.get(m_obj.code)
                        _b_idx_m = _base_idx_by_school.get(m_obj.code, _s_idx_m)
                        if _s_idx_m is None or _b_idx_m is None:
                            continue
                        y_diff = [0.0] + [
                            float(_s_idx_m.get(q, 0.0) - _b_idx_m.get(q, 0.0))
                            for q in oos_sim_quarters
                        ]
                    else:
                        sim_df_m = sim_paths_oos[m_obj.code]
                        base_df_m = sim_paths_base[m_obj.code] if (sim_paths_base and m_obj.code in sim_paths_base) else sim_df_m
                        y_diff = [0.0] + [
                            float(sim_df_m.loc[q, sel_oos_key] - base_df_m.loc[q, sel_oos_key])
                            if (q in sim_df_m.index and q in base_df_m.index)
                            else 0.0
                            for q in oos_sim_quarters
                        ]
                    fig_oos.add_trace(
                        go.Scatter(
                            x=q_sim_right,
                            y=y_diff,
                            mode="lines+markers",
                            name=f"{m_obj.short_name} (Δ Shock)",
                            line=dict(color=m_obj.color, width=2.6),
                            marker=dict(size=5),
                        )
                    )
            fig_oos.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8")

        # Línea vertical discontinua roja en la fecha de corte (shape robusto para ejes categóricos)
        fig_oos.add_shape(
            type="line",
            x0=clean_cut,
            x1=clean_cut,
            y0=0,
            y1=1,
            yref="paper",
            line=dict(color="#ef4444", width=2.5, dash="dash"),
        )
        fig_oos.add_annotation(
            x=clean_cut,
            y=1.03,
            yref="paper",
            text="Corte / Inyección",
            showarrow=False,
            font=dict(color="#dc2626", size=12),
        )

        title_chart = (
            f"Simulación Contrafáctica: {sel_oos_spec['label']} (Corte en {clean_cut}, Memoria desde {clean_mem})"
            if has_cf_shocks
            else f"Validación Ciega Fuera de Muestra: {sel_oos_spec['label']} (Corte en {clean_cut}, Memoria desde {clean_mem})"
        )

        fig_oos.update_layout(
            height=480,
            title=title_chart,
            yaxis_title=y_title_lbl,
            template="plotly_white",
            xaxis=dict(categoryorder="array", categoryarray=all_plot_quarters),
            legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
            margin=dict(l=30, r=25, t=80, b=30),
        )
        st.plotly_chart(fig_oos, use_container_width=True, key="oos_plotly_chart")

        # Tarjetas de desempeño y precisión
        if not df_metrics_oos.empty:
            top_oos = df_metrics_oos.iloc[0]
            ok1, ok2, ok3, ok4 = st.columns(4)
            ok1.metric(
                "Escuela #1 en Precisión",
                str(top_oos["Escuela Económica"]),
                delta=f"{top_oos['Semáforo']} | Rank #1",
                delta_color="off",
            )
            ok2.metric(
                f"Menor U de Theil ({clean_cut}+{sel_horizon}Q)",
                f"{top_oos['U de Theil OOS']:.4f}",
                delta=f"RMSE Normalizado: {top_oos['RMSE Normalizado OOS']:.3f}",
                delta_color="off",
            )
            ok3.metric(
                "Acierto de Dirección Máximo",
                f"{df_metrics_oos['Acierto Dirección (%)'].max():.1f}%",
                delta=str(df_metrics_oos.loc[df_metrics_oos["Acierto Dirección (%)"].idxmax(), "Escuela Económica"]),
                delta_color="off",
            )
            ok4.metric(
                "RMSE Global Promedio",
                f"{df_metrics_oos['RMSE Global OOS'].mean():.2f}",
                delta=f"Corte: {clean_cut} | Memoria: {clean_mem}",
                delta_color="off",
            )

        # Tabla de ranking estilizada de precisión fuera de muestra
        if not df_metrics_oos.empty:
            st.markdown("#### 🏆 Ranking de Precisión y Ajuste Contrafáctico (Out-of-Sample)")
            df_oos_disp = df_metrics_oos.drop(columns=["model_code"], errors="ignore")
            st.dataframe(
                style_backtest_dataframe(df_oos_disp),
                use_container_width=True,
                hide_index=True,
            )

            # Tarjeta Interactiva de Diagnóstico Clínico de Pronóstico (Theil U1 / U2)
            has_weak_theil = any(df_metrics_oos["Theil U2 (vs Random Walk)"] >= 1.0) or any(df_metrics_oos["U de Theil OOS"] > 0.40)
            with st.expander(
                f"🩺 Tarjeta Interactiva de Diagnóstico Clínico: ¿Por qué Theil U1/U2 es Débil o Falla frente a Random Walk? {'(⚠️ Alerta Activa)' if has_weak_theil else '(🟢 Sólido)'}",
                expanded=has_weak_theil,
            ):
                for _, r_oos in df_metrics_oos.iterrows():
                    m_cod = str(r_oos.get("model_code", ""))
                    m_name = str(r_oos.get("Escuela Económica", m_cod))
                    u1_val = float(r_oos.get("U de Theil OOS", 0.5))
                    u2_val = float(r_oos.get("Theil U2 (vs Random Walk)", 1.0))
                    nrmse_val = float(r_oos.get("RMSE Normalizado OOS", 0.5))

                    diag_oos = diagnose_theil_oos(
                        theil_u1=u1_val,
                        theil_u2=u2_val,
                        nrmse=nrmse_val,
                        cutoff_quarter=clean_cut,
                        horizon=sel_horizon,
                    )

                    st.markdown(f"##### {m_name}: {diag_oos['headline']}")
                    st.markdown(f"**Causa Raíz:** {diag_oos['cause']}")
                    st.markdown(f"**Explicación Metodológica:** {diag_oos['explanation']}")
                    if diag_oos.get("suggested_actions"):
                        st.markdown("**Acciones de Calibración Recomendadas en Pantalla:**")
                        for act in diag_oos["suggested_actions"]:
                            st.markdown(f"- {act}")
                    if diag_oos.get("tips"):
                        st.caption(f"💡 *Tip de Frontera:* {diag_oos['tips']}")
                    st.markdown("---")
        else:
            st.info(
                f"🔭 **Proyección Prospectiva Pura ({clean_cut} → {oos_sim_quarters[-1]}):** "
                f"El origen del experimento se sitúa al final de las observaciones disponibles. "
                f"Todas las escuelas proyectan autónomamente hacia el futuro; no existen observaciones en el dataset posteriores al corte para computar Theil o RMSE."
            )

        # ----------------------------------------------------------------------
        # PANEL DE VARIABLES DESAGREGADAS (20 SERIES: VAB, 5 IPCs, TASA, EMBI, DEUDA, RIN, M2)
        # ----------------------------------------------------------------------
        _prim_code_ui = active_models[0].code
        if _prim_code_ui in ext_paths_oos:
            _df_ext_proj = ext_paths_oos[_prim_code_ui]
            _df_ext_base_ui = ext_paths_base.get(_prim_code_ui)
            st.markdown("---")
            with st.expander(
                f"📊 Variables Desagregadas del Laboratorio — {active_models[0].short_name} (VAB Sectorial, 5 Bloques IPC, Tasa, EMBI, Stock-Flujo e Índices Base 100)",
                expanded=True,
            ):
                _IDX_EXT_LABELS = {
                    "pib_total_idx": "PIB Total [Índice Base 2004 = 100]",
                    "emae_idx": "EMAE Desestacionalizado [Índice Base 2004 = 100]",
                    "pib_agro_min_idx": "VAB Agro/Energía/Minería [Índice Base 2004 = 100]",
                    "pib_industria_idx": "VAB Industria Manufacturera [Índice Base 2004 = 100]",
                    "pib_no_transable_idx": "VAB No Transable / Servicios [Índice Base 2004 = 100]",
                    "salario_real_idx": "Salario Real [Índice Base 2004 = 100]",
                    "tcr_idx": "TCR Multilateral ITCRM [Índice Base dic-2015 = 100]",
                }
                _IDX_EXT_SHORT = {
                    "pib_total_idx": "PIB Total (Base 2004=100)",
                    "emae_idx": "EMAE (Base 2004=100)",
                    "pib_agro_min_idx": "VAB Agro/Min (Base 2004=100)",
                    "pib_industria_idx": "VAB Industria (Base 2004=100)",
                    "pib_no_transable_idx": "VAB No Trans. (Base 2004=100)",
                    "salario_real_idx": "Salario Real (Base 2004=100)",
                    "tcr_idx": "TCR ITCRM (Base dic-15=100)",
                }
                _IDX_EXT_UNITS = {
                    "pib_total_idx": "Índice Base 2004 = 100",
                    "emae_idx": "Índice Base 2004 = 100",
                    "pib_agro_min_idx": "Índice Base 2004 = 100",
                    "pib_industria_idx": "Índice Base 2004 = 100",
                    "pib_no_transable_idx": "Índice Base 2004 = 100",
                    "salario_real_idx": "Índice Base 2004 = 100",
                    "tcr_idx": "Índice Base dic-2015 = 100",
                }

                # Construir tablas de índices Base 100 (proyectado, baseline y observado real) si existe histórico mensual
                _df_m_ext_u = st.session_state.get("df_monthly")
                _meta_m_ext_u = st.session_state.get("monthly_meta", {})
                _df_ext_idx_proj = pd.DataFrame()
                _df_ext_idx_base = pd.DataFrame()
                _df_ext_idx_obs = pd.DataFrame()
                if _df_m_ext_u is not None and not _df_m_ext_u.empty:
                    from core.monthly_nowcast import build_level_indices_dataframe

                    _df_ext_idx_proj = build_level_indices_dataframe(
                        df_monthly_hist=_df_m_ext_u,
                        df_hist_quarterly=st.session_state["df_hist"],
                        df_fc_quarterly=_df_ext_proj,
                        cutoff_quarter=clean_cut,
                        bridge_meta=_meta_m_ext_u,
                        start_display_quarter=str(clean_mem),
                    ).set_index("trimestre")
                    if _df_ext_base_ui is not None and not _df_ext_base_ui.empty:
                        _df_ext_idx_base = build_level_indices_dataframe(
                            df_monthly_hist=_df_m_ext_u,
                            df_hist_quarterly=st.session_state["df_hist"],
                            df_fc_quarterly=_df_ext_base_ui,
                            cutoff_quarter=clean_cut,
                            bridge_meta=_meta_m_ext_u,
                            start_display_quarter=str(clean_mem),
                        ).set_index("trimestre")
                    _last_real_ext_q = str(st.session_state["df_hist"]["trimestre"].iloc[-1])
                    _dummy_fc_ext_obs = pd.DataFrame(index=[_last_real_ext_q], data={"tcr": [np.nan]})
                    _df_ext_idx_obs = build_level_indices_dataframe(
                        df_monthly_hist=_df_m_ext_u,
                        df_hist_quarterly=st.session_state["df_hist"],
                        df_fc_quarterly=_dummy_fc_ext_obs,
                        cutoff_quarter=_last_real_ext_q,
                        bridge_meta=_meta_m_ext_u,
                        start_display_quarter=str(clean_mem),
                    ).set_index("trimestre")

                _grp_map = {
                    "🏭 Actividad Sectorial (VAB)": [
                        "pib_total", "pib_agro_min", "pib_industria", "pib_no_transable",
                        "pib_total_idx", "emae_idx", "pib_agro_min_idx", "pib_industria_idx", "pib_no_transable_idx",
                    ],
                    "🔥 Inflación Desagregada (5 Bloques)": ["ipc_total", "ipc_nucleo", "ipc_bienes", "ipc_servicios", "ipc_regulados"],
                    "🏦 Tasa, Cambiario y Riesgo": ["tasa_bcra", "tcr", "tcr_idx", "brecha_ccl", "salario_real", "salario_real_idx", "embi"],
                    "🏛️ Fiscal, Externo y Stock-Flujo": ["fisc_primario", "tot", "reservas_netas_var", "rin_stock_bn", "deuda_pib", "m2_real_var"],
                    "📈 Índices de Nivel (Base 100)": [
                        "pib_total_idx", "emae_idx", "pib_agro_min_idx", "pib_industria_idx",
                        "pib_no_transable_idx", "salario_real_idx", "tcr_idx",
                    ],
                }
                _g_col1, _g_col2 = st.columns([1.2, 1.3])
                with _g_col1:
                    _sel_grp = st.selectbox(
                        "Bloque de Variables a Inspeccionar:",
                        options=list(_grp_map.keys()),
                        key="oos_ext_grp_sel",
                    )
                _grp_vars = [
                    v for v in _grp_map[_sel_grp]
                    if (v in _df_ext_proj.columns) or (v in _IDX_EXT_LABELS and not _df_ext_idx_proj.empty and v in _df_ext_idx_proj.columns)
                ]
                with _g_col2:
                    _sel_ext_var = st.selectbox(
                        "Variable Específica (Gráfico Comparativo):",
                        options=_grp_vars,
                        format_func=lambda v: _IDX_EXT_LABELS[v] if v in _IDX_EXT_LABELS else f"{OBS_LABELS.get(v, v)} ({v})",
                        key="oos_ext_var_sel",
                    )

                _is_ext_idx = _sel_ext_var in _IDX_EXT_LABELS
                _fig_ext = go.Figure()
                if _is_ext_idx:
                    _proj_qs_ext = [str(q) for q in _df_ext_proj.index.tolist()]
                    if not _df_ext_idx_obs.empty and _sel_ext_var in _df_ext_idx_obs.columns:
                        _obs_qs_plot = [q for q in _df_ext_idx_obs.index if q <= str(df_obs_ext.index[-1])] if df_obs_ext is not None else list(_df_ext_idx_obs.index)
                        _fig_ext.add_trace(
                            go.Scatter(
                                x=_obs_qs_plot,
                                y=_df_ext_idx_obs.loc[_obs_qs_plot, _sel_ext_var].to_numpy(dtype=float),
                                mode="lines+markers",
                                name="Real Observado",
                                line=dict(color="#0f172a", width=3),
                                marker=dict(size=6),
                            )
                        )
                    if not _df_ext_idx_base.empty and _sel_ext_var in _df_ext_idx_base.columns:
                        _base_qs_plot = [q for q in _proj_qs_ext if q in _df_ext_idx_base.index]
                        _fig_ext.add_trace(
                            go.Scatter(
                                x=_base_qs_plot,
                                y=_df_ext_idx_base.loc[_base_qs_plot, _sel_ext_var].to_numpy(dtype=float),
                                mode="lines",
                                name="Baseline (sin shocks)",
                                line=dict(color="#94a3b8", width=2, dash="dot"),
                            )
                        )
                    if not _df_ext_idx_proj.empty and _sel_ext_var in _df_ext_idx_proj.columns:
                        _sim_qs_plot = [q for q in _proj_qs_ext if q in _df_ext_idx_proj.index]
                        _fig_ext.add_trace(
                            go.Scatter(
                                x=_sim_qs_plot,
                                y=_df_ext_idx_proj.loc[_sim_qs_plot, _sel_ext_var].to_numpy(dtype=float),
                                mode="lines+markers",
                                name=f"Proyectado ({active_models[0].code})",
                                line=dict(color=active_models[0].color, width=3, dash="dash"),
                                marker=dict(size=6),
                            )
                        )
                    _ext_title = f"{_IDX_EXT_LABELS[_sel_ext_var]} — Observado vs. Proyectado ({active_models[0].code})"
                    _ext_ytitle = _IDX_EXT_UNITS[_sel_ext_var]
                else:
                    if df_obs_ext is not None and _sel_ext_var in df_obs_ext.columns:
                        _fig_ext.add_trace(
                            go.Scatter(
                                x=df_obs_ext.index.tolist(),
                                y=df_obs_ext[_sel_ext_var].to_numpy(dtype=float),
                                mode="lines+markers",
                                name="Real Observado",
                                line=dict(color="#0f172a", width=3),
                                marker=dict(size=6),
                            )
                        )
                    if _df_ext_base_ui is not None and _sel_ext_var in _df_ext_base_ui.columns:
                        _fig_ext.add_trace(
                            go.Scatter(
                                x=_df_ext_base_ui.index.tolist(),
                                y=_df_ext_base_ui[_sel_ext_var].to_numpy(dtype=float),
                                mode="lines",
                                name="Baseline (sin shocks)",
                                line=dict(color="#94a3b8", width=2, dash="dot"),
                            )
                        )
                    _fig_ext.add_trace(
                        go.Scatter(
                            x=_df_ext_proj.index.tolist(),
                            y=_df_ext_proj[_sel_ext_var].to_numpy(dtype=float),
                            mode="lines+markers",
                            name=f"Proyectado ({active_models[0].code})",
                            line=dict(color=active_models[0].color, width=3, dash="dash"),
                            marker=dict(size=6),
                        )
                    )
                    _ext_title = f"{OBS_LABELS.get(_sel_ext_var, _sel_ext_var)} — Observado vs. Proyectado ({active_models[0].code})"
                    _ext_ytitle = OBS_LABELS.get(_sel_ext_var, _sel_ext_var)

                _fig_ext.update_layout(
                    height=340,
                    title=_ext_title,
                    yaxis_title=_ext_ytitle,
                    template="plotly_white",
                    margin=dict(t=45, b=30, l=45, r=20),
                )
                st.plotly_chart(_fig_ext, use_container_width=True, key="oos_ext_chart")

                st.caption("📋 **Tabla Comparativa del Bloque Seleccionado (Proyectado vs. Observado en Ventana OOS):**")
                _tbl_blk_rows = []
                for _v_b in _grp_vars:
                    _lbl_v = _IDX_EXT_SHORT[_v_b] if _v_b in _IDX_EXT_SHORT else OBS_SHORT_LABELS.get(_v_b, _v_b)
                    _r_sim = {"Variable": _lbl_v, "Serie": "Proyectado"}
                    _r_obs = {"Variable": _lbl_v, "Serie": "Observado"}
                    for _q_b in _df_ext_proj.index:
                        _q_s = str(_q_b)
                        if _v_b in _IDX_EXT_LABELS:
                            _r_sim[_q_s] = round(float(_df_ext_idx_proj.loc[_q_s, _v_b]), 2) if (not _df_ext_idx_proj.empty and _q_s in _df_ext_idx_proj.index) else np.nan
                            _r_obs[_q_s] = round(float(_df_ext_idx_obs.loc[_q_s, _v_b]), 2) if (not _df_ext_idx_obs.empty and _q_s in _df_ext_idx_obs.index and pd.notna(_df_ext_idx_obs.loc[_q_s, _v_b])) else np.nan
                        else:
                            _r_sim[_q_s] = round(float(_df_ext_proj.loc[_q_b, _v_b]), 2)
                            if df_obs_ext is not None and _q_b in df_obs_ext.index and _v_b in df_obs_ext.columns and pd.notna(df_obs_ext.loc[_q_b, _v_b]):
                                _r_obs[_q_s] = round(float(df_obs_ext.loc[_q_b, _v_b]), 2)
                            else:
                                _r_obs[_q_s] = np.nan
                    _tbl_blk_rows.append(_r_obs)
                    _tbl_blk_rows.append(_r_sim)
                st.dataframe(pd.DataFrame(_tbl_blk_rows), use_container_width=True, hide_index=True)

                if _df_err_ext is not None and not _df_err_ext.empty:
                    with st.expander("🎯 Tabla de Errores (Proyectado − Observado) en las 20 Variables", expanded=False):
                        st.dataframe(_df_err_ext.T.round(2), use_container_width=True)

        # Vista mensualizada automática en Tab 4 cuando el usuario eligió Mensual en la barra lateral
        if vis_freq != "Trimestral" and _df_oos_monthly_tbl is not None and not _df_oos_monthly_tbl.empty:
            with st.expander(f"📅 Proyección Mensualizada del Laboratorio OOS ({vis_freq})", expanded=True):
                st.caption(
                    "Desagregación mensual consistente con el selector lateral (`Frecuencia de Visualización`). "
                    "En modo `Mensualizada m/m`, las tasas de IPC se convierten exactamente con $(1+\\pi_{anual})^{1/12}-1$."
                )
                st.dataframe(_df_oos_monthly_tbl, use_container_width=True, hide_index=True)

        # ----------------------------------------------------------------------
        # DIAGNÓSTICO KALMAN INTEGRADO EN EL LABORATORIO OOS (¿QUÉ SHOCKS EXPLICAN LA REALIDAD?)
        # ----------------------------------------------------------------------
        if _kf_oos_bundle is not None:
            with st.expander(
                f"🔬 Diagnóstico Kalman de la Ventana OOS ({_kf_oos_bundle['model'].short_name}) — ¿Qué shocks reales explican la realidad y los desvíos?",
                expanded=True,
            ):
                _kf_oos_qs = _kf_oos_bundle["oos_obs_qs"]
                _eps_sig_show = _kf_oos_bundle["eps_sig"].loc[_kf_oos_qs] if _kf_oos_qs else _kf_oos_bundle["eps_sig"].tail(4)
                _eps_nat_show = _kf_oos_bundle["eps_nat"].loc[_kf_oos_qs] if _kf_oos_qs else _kf_oos_bundle["eps_nat"].tail(4)

                # Ranking automático de los shocks más fuertes en |sigma|
                _df_top_shks = _build_kalman_sigma_summary_df(
                    _eps_sig_show,
                    _eps_nat_show,
                    _kf_oos_bundle["model"].shock_labels,
                    min_abs_sigma=1.0,
                    max_rows=12,
                )
                if not _df_top_shks.empty:
                    st.markdown("##### 🎯 Top Shocks Estructurales Reales Detectados por Kalman (`|z| >= 1.0σ`)")
                    st.caption(
                        "Estos son los shocks que efectivamente golpearon la economía real en la ventana evaluada. "
                        "Comparalos con tus `Shocks_Cargados` para detectar qué canal explica el error de tu pronóstico."
                    )
                    st.dataframe(_df_top_shks, use_container_width=True, hide_index=True)

                _k_t1, _k_t2 = st.columns(2)
                with _k_t1:
                    st.markdown("##### 📐 Shocks Kalman en Desvíos Estándar (`σ`)")
                    st.caption("⚪ `< 1.0σ`: Normal | 🟡 `1.0–2.0σ`: Moderado-Alto | 🔴 `≥ 2.0σ`: Extremo")
                    st.dataframe(_style_sigma_df(_eps_sig_show), use_container_width=True)
                with _k_t2:
                    st.markdown("##### 🔢 Shocks Kalman en Unidades Naturales")
                    st.caption("Magnitud directa en la unidad de cada ecuación (`pp` trimestrales / brecha).")
                    st.dataframe(_eps_nat_show, use_container_width=True)

                # Gráfico de descomposición histórica de PIB o Inflación en la ventana
                _hd_var_sel = st.radio(
                    "Descomposición Histórica Kalman (Contribución de cada shock):",
                    options=["PIB Agregado (brecha)", "Inflación Total (pi)"],
                    horizontal=True,
                    key="oos_kf_hd_radio",
                )
                _hd_df_plot = _kf_oos_bundle["hd_y"] if "PIB" in _hd_var_sel else _kf_oos_bundle["hd_pi"]
                if _kf_oos_qs:
                    _hd_df_plot = _hd_df_plot.loc[_kf_oos_qs]
                _fig_kf_oos = go.Figure()
                _kf_pal = ["#2563eb", "#dc2626", "#f59e0b", "#10b981", "#8b5cf6", "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1", "#14b8a6", "#e11d48", "#a855f7", "#64748b", "#cbd5e1"]
                for _j_c, _c_hd in enumerate(_hd_df_plot.columns):
                    if float(_hd_df_plot[_c_hd].abs().max()) < 0.05:
                        continue
                    _fig_kf_oos.add_trace(
                        go.Bar(
                            x=_hd_df_plot.index.tolist(),
                            y=_hd_df_plot[_c_hd].to_numpy(dtype=float),
                            name=_c_hd,
                            marker_color=_kf_pal[_j_c % len(_kf_pal)],
                        )
                    )
                _fig_kf_oos.update_layout(
                    barmode="relative",
                    height=340,
                    title=f"Descomposición Kalman — {_hd_var_sel} (Ventana OOS Observada)",
                    template="plotly_white",
                    margin=dict(t=45, b=30, l=45, r=20),
                )
                st.plotly_chart(_fig_kf_oos, use_container_width=True, key="oos_kf_hd_chart")

        # ----------------------------------------------------------------------
        # DESCOMPOSICIÓN EXPLÍCITA DE COMPONENTES: REALIDAD OBSERVADA vs ESTIMADO
        # ----------------------------------------------------------------------
        if (_kf_oos_bundle is not None and _kf_oos_bundle.get("obs_decomp")) or _sim_obs_decomp:
            with st.expander(
                "🧩 Descomposición de Componentes: ¿Qué explica el Valor Observado vs. el Valor Estimado?",
                expanded=True,
            ):
                _dec_opts = [c for c in KEY_DECOMP_OBSERVABLES if c in (_sim_obs_decomp or _kf_oos_bundle.get("obs_decomp", {}))]
                _sel_dec_var = st.selectbox(
                    "Seleccionar Variable para Auditar sus Componentes (en pp):",
                    options=_dec_opts,
                    format_func=lambda v: f"{OBS_LABELS.get(v, v)} ({v})",
                    key="oos_comp_decomp_var_sel",
                )
                _dc_c1, _dc_c2 = st.columns(2)
                _dc_pal = [
                    "#94a3b8", "#2563eb", "#dc2626", "#f59e0b", "#10b981", "#8b5cf6",
                    "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1", "#14b8a6",
                    "#e11d48", "#a855f7", "#64748b", "#cbd5e1",
                ]

                with _dc_c1:
                    st.markdown("##### 📍 Realidad Observada (Kalman — Aporte por Shock)")
                    _kf_obs_d_map = _kf_oos_bundle.get("obs_decomp", {}) if _kf_oos_bundle else {}
                    if _sel_dec_var in _kf_obs_d_map:
                        _df_k_v = _kf_obs_d_map[_sel_dec_var].copy()
                        _q_show_k = _kf_oos_bundle["oos_obs_qs"] if _kf_oos_bundle.get("oos_obs_qs") else _df_k_v.index[-4:].tolist()
                        _df_k_v = _df_k_v.loc[_q_show_k]
                        # Separar Ancla_SS + cond_inicial de los shocks con impacto >= 0.05 pp
                        _sh_cols_k = [c for c in _df_k_v.columns if c not in ("Ancla_SS",) and float(_df_k_v[c].abs().max()) >= 0.05]
                        _fig_dk = go.Figure()
                        for _ji, _ck in enumerate(["Ancla_SS"] + _sh_cols_k):
                            if _ck in _df_k_v.columns:
                                _fig_dk.add_trace(
                                    go.Bar(
                                        x=_df_k_v.index.tolist(),
                                        y=_df_k_v[_ck].to_numpy(dtype=float),
                                        name=_ck,
                                        marker_color=_dc_pal[_ji % len(_dc_pal)],
                                    )
                                )
                        if df_obs_ext is not None and _sel_dec_var in df_obs_ext.columns:
                            _obs_pts_k = df_obs_ext.reindex(_q_show_k)[_sel_dec_var].to_numpy(dtype=float)
                            _fig_dk.add_trace(
                                go.Scatter(
                                    x=_q_show_k, y=_obs_pts_k, mode="lines+markers",
                                    name="Dato Real Observado", line=dict(color="#0f172a", width=3),
                                )
                            )
                        _fig_dk.update_layout(
                            barmode="relative", height=350, template="plotly_white",
                            margin=dict(t=30, b=30, l=40, r=15),
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, font=dict(size=10)),
                        )
                        st.plotly_chart(_fig_dk, use_container_width=True, key="oos_decomp_obs_chart")
                        _df_k_tbl = _df_k_v[["Ancla_SS"] + _sh_cols_k].copy()
                        _df_k_tbl["Total_Kalman"] = _df_k_v.sum(axis=1).round(2)
                        st.dataframe(_df_k_tbl.round(2), use_container_width=True)
                    else:
                        st.info("Sin datos observados en el horizonte para descomposición Kalman.")

                with _dc_c2:
                    st.markdown("##### 🔭 Escenario Estimado (Baseline + Aporte por Shock)")
                    if _sel_dec_var in _sim_obs_decomp:
                        _df_s_v = _sim_obs_decomp[_sel_dec_var].copy()
                        _cols_s_show = [c for c in _df_s_v.columns if c == "Baseline_sin_shocks" or float(_df_s_v[c].abs().max()) >= 0.02]
                        _fig_ds = go.Figure()
                        for _ji, _cs in enumerate(_cols_s_show):
                            _fig_ds.add_trace(
                                go.Bar(
                                    x=_df_s_v.index.tolist(),
                                    y=_df_s_v[_cs].to_numpy(dtype=float),
                                    name=_cs,
                                    marker_color=_dc_pal[_ji % len(_dc_pal)],
                                )
                            )
                        if _prim_code_ui in ext_paths_oos and _sel_dec_var in ext_paths_oos[_prim_code_ui].columns:
                            _sim_pts = ext_paths_oos[_prim_code_ui][_sel_dec_var].to_numpy(dtype=float)
                            _fig_ds.add_trace(
                                go.Scatter(
                                    x=ext_paths_oos[_prim_code_ui].index.tolist(), y=_sim_pts,
                                    mode="lines+markers", name="Total Proyectado",
                                    line=dict(color=active_models[0].color, width=3, dash="dash"),
                                )
                            )
                        _fig_ds.update_layout(
                            barmode="relative", height=350, template="plotly_white",
                            margin=dict(t=30, b=30, l=40, r=15),
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, font=dict(size=10)),
                        )
                        st.plotly_chart(_fig_ds, use_container_width=True, key="oos_decomp_sim_chart")
                        _df_s_tbl = _df_s_v[_cols_s_show].copy()
                        _df_s_tbl["Total_Estimado"] = _df_s_v.sum(axis=1).round(2)
                        st.dataframe(_df_s_tbl.round(2), use_container_width=True)
                    else:
                        st.info("Sin descomposición de escenario disponible.")

        # Dictamen Clínico y Resumen Ejecutivo Automatizado del Escenario (RFC v3.3 Copiable)
        exec_report_md = generate_scenario_executive_report(
            cutoff_quarter=clean_cut,
            memory_start=clean_mem,
            horizon=sel_horizon,
            sim_paths_oos=sim_paths_oos,
            sim_paths_base=sim_paths_base,
            custom_shocks=cf_custom_shocks,
            target_steady_states=target_steady_states,
            active_schools=list(active_codes),
        )

        with st.expander("📑 Dictamen Clínico y Resumen Ejecutivo del Escenario (Listo para Copiar)", expanded=True):
            st.markdown(exec_report_md)
            st.markdown("---")
            st.caption("📋 **Texto Plano en Markdown para copiar en tus informes:**")
            st.code(exec_report_md, language="markdown")

        if not df_metrics_oos.empty:
            dl_data = df_metrics_oos.to_csv(index=False).encode("utf-8")
            dl_name = f"metricas_contrafactico_{clean_cut}_{clean_mem}.csv"
        else:
            df_dl_list = []
            for m_code, s_df in sim_paths_oos.items():
                if m_code in active_codes:
                    sub = s_df.copy()
                    sub["escuela"] = m_code
                    sub["trimestre"] = sub.index
                    df_dl_list.append(sub)
            df_dl = pd.concat(df_dl_list, ignore_index=True) if df_dl_list else pd.DataFrame()
            dl_data = df_dl.to_csv(index=False).encode("utf-8")
            dl_name = f"proyecciones_contrafactico_{clean_cut}.csv"

        st.download_button(
            label="📥 Descargar Trayectorias y Métricas de la Simulación (CSV)",
            data=dl_data,
            file_name=dl_name,
            mime="text/csv",
            key="oos_dl_btn",
        )

        with st.expander(
            "📈 Índices de Nivel (Base Original = 100): TCR, Salario Real, EMAE, PIB y VAB Sectoriales",
            expanded=False,
        ):
            st.caption(
                "Reconstrucción en niveles preservando las bases originales (`Base 2004 = 100` para EMAE, Salario Real, "
                "PIB Total y los 3 VAB; `Base dic-2015 = 100` para TCR ITCRM). Cada variación interanual `% i.a.` se encadena "
                "exactamente año contra año (`I_t = I_{t-4} * (1 + g_t/100)`), sin alterar ninguna tasa del modelo."
            )
            _df_m_idx_ui = st.session_state.get("df_monthly")
            _meta_idx_ui = st.session_state.get("monthly_meta", {})
            _idx_src_codes = [c for c in active_codes if c in ext_paths_oos]
            if _df_m_idx_ui is not None and not _df_m_idx_ui.empty and _idx_src_codes:
                from core.monthly_nowcast import build_level_indices_dataframe

                _ic1, _ic2 = st.columns([1.2, 1.0])
                with _ic1:
                    _def_idx_i = _idx_src_codes.index("TANK_3S") if "TANK_3S" in _idx_src_codes else 0
                    _sel_idx_school = st.selectbox(
                        "Escuela a visualizar en Índices de Nivel:",
                        options=_idx_src_codes,
                        index=_def_idx_i,
                        key="oos_idx_school_sel",
                    )
                with _ic2:
                    _idx_start_q = st.selectbox(
                        "Mostrar historia desde:",
                        options=["2020Q1", "2022Q1", "2024Q1"],
                        index=2,
                        key="oos_idx_start_q",
                    )

                _df_idx_ui = build_level_indices_dataframe(
                    df_monthly_hist=_df_m_idx_ui,
                    df_hist_quarterly=st.session_state["df_hist"],
                    df_fc_quarterly=ext_paths_oos[_sel_idx_school],
                    cutoff_quarter=clean_cut,
                    bridge_meta=_meta_idx_ui,
                    start_display_quarter=_idx_start_q,
                )
                _df_idx_base_ui = (
                    build_level_indices_dataframe(
                        df_monthly_hist=_df_m_idx_ui,
                        df_hist_quarterly=st.session_state["df_hist"],
                        df_fc_quarterly=ext_paths_base[_sel_idx_school],
                        cutoff_quarter=clean_cut,
                        bridge_meta=_meta_idx_ui,
                        start_display_quarter=_idx_start_q,
                    )
                    if ext_paths_base and _sel_idx_school in ext_paths_base
                    else pd.DataFrame()
                )

                if not _df_idx_ui.empty:
                    _g_idx1, _g_idx2 = st.columns(2)
                    with _g_idx1:
                        _fig_rel = go.Figure()
                        _fig_rel.add_trace(go.Scatter(
                            x=_df_idx_ui["trimestre"], y=_df_idx_ui["tcr_idx"],
                            mode="lines+markers", name="TCR (Base dic-15=100)",
                            line=dict(color="#2563eb", width=2.4),
                        ))
                        _fig_rel.add_trace(go.Scatter(
                            x=_df_idx_ui["trimestre"], y=_df_idx_ui["salario_real_idx"],
                            mode="lines+markers", name="Salario Real (Base 2004=100)",
                            line=dict(color="#16a34a", width=2.4),
                        ))
                        if not _df_idx_base_ui.empty:
                            _sub_b_rel = _df_idx_base_ui[_df_idx_base_ui["origen"] == "Proyectado"]
                            _fig_rel.add_trace(go.Scatter(
                                x=_sub_b_rel["trimestre"], y=_sub_b_rel["tcr_idx"],
                                mode="lines", name="TCR Baseline",
                                line=dict(color="#93c5fd", width=1.6, dash="dot"),
                            ))
                            _fig_rel.add_trace(go.Scatter(
                                x=_sub_b_rel["trimestre"], y=_sub_b_rel["salario_real_idx"],
                                mode="lines", name="Salario Real Baseline",
                                line=dict(color="#86efac", width=1.6, dash="dot"),
                            ))
                        _fig_rel.add_vline(x=clean_cut, line_dash="dash", line_color="#64748b")
                        _fig_rel.update_layout(
                            title="Precios Relativos e Ingresos (Índices Base 100)",
                            height=330, margin=dict(l=20, r=15, t=40, b=20),
                            legend=dict(orientation="h", y=-0.22),
                        )
                        st.plotly_chart(_fig_rel, use_container_width=True)

                    with _g_idx2:
                        _fig_act = go.Figure()
                        _act_specs = [
                            ("pib_total_idx", "PIB Total (2004=100)", "#0f172a", 2.6),
                            ("emae_idx", "EMAE (2004=100)", "#64748b", 1.8),
                            ("pib_agro_min_idx", "VAB Agro/Min (2004=100)", "#16a34a", 2.0),
                            ("pib_industria_idx", "VAB Industria (2004=100)", "#dc2626", 2.0),
                            ("pib_no_transable_idx", "VAB No Transable (2004=100)", "#7c3aed", 2.0),
                        ]
                        for _c_a, _lbl_a, _col_a, _w_a in _act_specs:
                            _fig_act.add_trace(go.Scatter(
                                x=_df_idx_ui["trimestre"], y=_df_idx_ui[_c_a],
                                mode="lines+markers", name=_lbl_a,
                                line=dict(color=_col_a, width=_w_a),
                            ))
                        _fig_act.add_vline(x=clean_cut, line_dash="dash", line_color="#64748b")
                        _fig_act.update_layout(
                            title="Actividad Real y VAB Sectoriales (Base 2004 = 100)",
                            height=330, margin=dict(l=20, r=15, t=40, b=20),
                            legend=dict(orientation="h", y=-0.22),
                        )
                        st.plotly_chart(_fig_act, use_container_width=True)

                    st.dataframe(_df_idx_ui, use_container_width=True, hide_index=True)
                    st.download_button(
                        label=f"📥 Descargar Índices de Nivel Base 100 — {_sel_idx_school} (CSV)",
                        data=_df_idx_ui.to_csv(index=False).encode("utf-8"),
                        file_name=f"indices_base100_{_sel_idx_school}_{clean_cut}.csv",
                        mime="text/csv",
                        key="oos_idx_dl_btn",
                    )
            else:
                st.info("No se encontró el histórico mensual (`Base_de_datos.csv`) o proyecciones activas.")

        with st.expander(
            "📅 Complemento Mensual: Nowcasting de Coyuntura (Borde Dentado) y Desagregación Dinámica",
            expanded=False,
        ):
            st.caption(
                "Módulo satélite complementario (no altera la proyección trimestral DSGE). "
                "Permite inyectar datos frescos del mes en curso (ej. EMBI > 1100 pb, TC > $1600) "
                "para nowcastear el cierre del trimestre parcial, medir el arrastre (carry-over) al trimestre siguiente "
                "y desagregar la proyección trimestral con estacionalidad empírica reconciliada exactamente."
            )
            _df_m_oos = st.session_state.get("df_monthly")
            _meta_m_oos = st.session_state.get("monthly_meta", {})
            if _df_m_oos is not None and not _df_m_oos.empty:
                from core.monthly_nowcast import (
                    disaggregate_tank3s_to_monthly_dynamic,
                    run_monthly_nowcast,
                )

                _last_m_obs = str(_df_m_oos["fecha"].iloc[-1])
                _next_m_def = str(pd.Period(_last_m_obs, freq="M") + 1)

                _use_rt_ov = st.checkbox(
                    f"Inyectar datos frescos de coyuntura para {_next_m_def} (sin modificar Base_de_datos.csv)",
                    value=False,
                    key="oos_m_use_rt_ov",
                )
                _rt_overrides = None
                if _use_rt_ov:
                    _ov_c1, _ov_c2, _ov_c3, _ov_c4 = st.columns(4)
                    _last_tc = float(pd.to_numeric(_df_m_oos["tc_oficial"], errors="coerce").dropna().iloc[-1])
                    _last_embi = float(pd.to_numeric(_df_m_oos["embi"], errors="coerce").dropna().iloc[-1])
                    _last_br = float(pd.to_numeric(_df_m_oos["brecha_ccl"], errors="coerce").dropna().iloc[-1])
                    _last_bad = float(pd.to_numeric(_df_m_oos["tasa_badlar"], errors="coerce").dropna().iloc[-1])
                    with _ov_c1:
                        _ov_tc = st.number_input("TC Oficial ($/USD)", value=round(_last_tc, 1), step=10.0, key="oos_m_ov_tc")
                    with _ov_c2:
                        _ov_embi = st.number_input("EMBI (pb)", value=round(_last_embi, 0), step=25.0, key="oos_m_ov_embi")
                    with _ov_c3:
                        _ov_br = st.number_input("Brecha CCL (%)", value=round(_last_br, 1), step=0.5, key="oos_m_ov_br")
                    with _ov_c4:
                        _ov_bad = st.number_input("Tasa BADLAR (% TNA)", value=round(_last_bad, 1), step=0.5, key="oos_m_ov_bad")
                    _rt_overrides = {
                        _next_m_def: {
                            "tc_oficial": float(_ov_tc),
                            "embi": float(_ov_embi),
                            "brecha_ccl": float(_ov_br),
                            "tasa_badlar": float(_ov_bad),
                        }
                    }

                _nc_res = run_monthly_nowcast(
                    df_monthly_hist=_df_m_oos,
                    overrides=_rt_overrides,
                    horizon_months=4,
                    bridge_meta=_meta_m_oos,
                )
                _q_nc = _nc_res.get("quarter_nowcast", {})
                _co_nc = _nc_res.get("carryover_next_quarter", {})
                if _q_nc:
                    st.markdown(f"##### 📡 Nowcast de Cierre `{_q_nc.get('trimestre', '')}` y Arrastre Estadístico")
                    _k1, _k2, _k3, _k4, _k5 = st.columns(5)
                    _k1.metric("IPC Total (% anualiz.)", f"{_q_nc.get('ipc_total', 0.0):.1f}%")
                    _k2.metric("Δ TC Oficial (eps_e trim.)", f"{_q_nc.get('eps_e_trim_pct', 0.0):+.2f}%")
                    _k3.metric("EMBI Promedio (pb)", f"{_q_nc.get('embi', 0.0):.0f}")
                    _k4.metric("PIB Nowcast (% i.a.)", f"{_q_nc.get('pib_total_nowcast', 0.0):+.2f}%")
                    _k5.metric(
                        f"Arrastre TC → {_co_nc.get('trimestre_siguiente', '')}",
                        f"{_co_nc.get('tc_oficial_carryover_pct', 0.0):+.2f}%",
                    )

                _m_src_codes = [c for c in active_codes if c in ext_paths_oos]
                if _m_src_codes:
                    _def_m_idx = _m_src_codes.index("TANK_3S") if "TANK_3S" in _m_src_codes else 0
                    _sel_m_school = st.selectbox(
                        "Escuela a desagregar dinámicamente a frecuencia mensual:",
                        options=_m_src_codes,
                        index=_def_m_idx,
                        key="oos_m_dyn_school",
                    )
                    _df_m_dyn = disaggregate_tank3s_to_monthly_dynamic(
                        df_fc_quarterly=ext_paths_oos[_sel_m_school],
                        df_monthly_hist=_df_m_oos,
                        last_complete_quarter=clean_cut,
                        overrides=_rt_overrides,
                        bridge_meta=_meta_m_oos,
                    )
                    if not _df_m_dyn.empty:
                        st.markdown(f"##### 📆 Trayectoria Mensual Dinámica Reconciliada (`{_sel_m_school}`)")
                        st.dataframe(_df_m_dyn, use_container_width=True, hide_index=True)
                        st.download_button(
                            label=f"📥 Descargar Serie Mensual Dinámica {_sel_m_school} (CSV)",
                            data=_df_m_dyn.to_csv(index=False).encode("utf-8"),
                            file_name=f"mensual_dinamico_{_sel_m_school}_{clean_cut}.csv",
                            mime="text/csv",
                            key="oos_m_dyn_dl_btn",
                        )
            else:
                st.info("No se encontró el histórico mensual (`Base_de_datos.csv`) en la sesión.")

        render_active_calibration_panel(
            "Laboratorio OOS",
            cutoff_quarter=clean_cut,
            memory_start=clean_mem,
            horizon=sel_horizon,
            active_shocks=cf_custom_shocks,
            active_anchors=target_steady_states,
        )

    # --------------------------------------------------------------------------
    # SUBPESTAÑA 2: BACKTESTING RETROSPECTIVO MUESTRA COMPLETA
    # --------------------------------------------------------------------------
    with tab_bt_hist:
        c_bth_m1, c_bth_m2 = st.columns([1.3, 1.7])
        with c_bth_m1:
            hist_trimestres_all = (
                [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
                if "df_hist" in st.session_state
                else ["2020Q1", "2024Q1"]
            )
            avail_bth_mem = hist_trimestres_all[:-4] if len(hist_trimestres_all) > 4 else hist_trimestres_all
            cur_bth_mem = st.session_state.get("tab4_bt_mem_start", "2024Q1")
            def_bth_idx = avail_bth_mem.index(cur_bth_mem) if cur_bth_mem in avail_bth_mem else 0
            tab4_bt_mem_start = st.selectbox(
                "📅 Trimestre de Inicio de Memoria para Backtesting:",
                options=avail_bth_mem,
                index=def_bth_idx,
                key="tab4_bt_mem_sel",
                help="Permite elegir con total flexibilidad el trimestre de inicio para evaluar retrospectivamente las escuelas.",
            )
            if tab4_bt_mem_start != st.session_state.get("tab4_bt_mem_start"):
                st.session_state["tab4_bt_mem_start"] = tab4_bt_mem_start
                st.rerun()
        with c_bth_m2:
            end_q_hist = hist_trimestres_all[-1] if hist_trimestres_all else last_q_anchor
            n_eval_trim = len([q for q in hist_trimestres_all if q >= tab4_bt_mem_start])
            st.caption(f"📌 **Ventana Retrospectiva:** Desde **{tab4_bt_mem_start}** hasta **{end_q_hist}** ({n_eval_trim} trimestres).")

        st.subheader(f"📊 Backtesting y Validación Histórica Condicionada ({tab4_bt_mem_start} – {end_q_hist})")
        st.caption(
            f"Evalúa retrospectivamente la precisión empírica de los modelos activos sobre el período "
            f"{tab4_bt_mem_start}–{end_q_hist} condicionando en factores externos y de política exógena, desglosando RMSE, "
            f"Coeficiente U de Theil (Sesgo UM + Varianza US + Covarianza UC = 1) y correlación dinámica contemporánea."
        )

        bt_engine_hist = BacktestEngine(
            df_hist=st.session_state["df_hist"],
            steady_state=st.session_state["steady_state"],
            start_quarter=tab4_bt_mem_start,
            end_quarter=end_q_hist,
        )

        bt_res = bt_engine_hist.run(
            models=active_models,
            base_params=st.session_state["params"],
            school_params=st.session_state["school_params"],
        )

        df_bt_rank = bt_res["df_ranking"]
        df_bt_metrics = bt_res["df_metrics"]
        obs_key_df = bt_res["observed_df"]
        sim_by_school = bt_res["simulated_by_school"]
        bt_quarters = bt_res["quarters"]

        if not df_bt_rank.empty:
            top_r = df_bt_rank.iloc[0]
            bk1, bk2, bk3, bk4 = st.columns(4)
            bk1.metric(
                "Escuela #1 en Precisión Histórica",
                str(top_r["Escuela Económica"]),
                delta=f"{top_r['Semáforo']} | Score {top_r['Índice Precisión (0-100)']:.1f}/100",
                delta_color="off",
            )
            bk2.metric(
                f"Menor U de Theil Medio ({bt_res['start_quarter']}–{bt_res['end_quarter']})",
                f"{top_r['U de Theil Medio']:.4f}",
                delta=f"RMSE/σ medio: {top_r['RMSE Normalizado Medio']:.3f}",
                delta_color="off",
            )
            bk3.metric(
                "Mayor Correlación Dinámica Media",
                f"{df_bt_rank['Correlación Dinámica Media'].max():.3f}",
                delta=str(df_bt_rank.loc[df_bt_rank["Correlación Dinámica Media"].idxmax(), "Escuela Económica"]),
                delta_color="off",
            )
            bk4.metric(
                "Prop. Covarianza Media (UC Óptima)",
                f"{df_bt_rank['Prop. Covarianza (UC)'].mean():.3f}",
                delta=f"Sesgo medio UM: {df_bt_rank['Prop. Sesgo (UM)'].mean():.3f}",
                delta_color="off",
            )

        # 1) Gráfico Superpuesto: Serie Observada vs. Trayectoria Simulada de cada Escuela
        bt_ctl1, bt_ctl2 = st.columns([1.3, 1.5])
        with bt_ctl1:
            sel_bt_key = st.selectbox(
                "Seleccionar Variable Clave para Inspección Histórica Detallada:",
                options=[sp["key"] for sp in KEY_OUTPUT_SPECS],
                index=1,  # pi_anual por defecto
                format_func=lambda k: next(f"{sp['label']} [{sp['unit']}]" for sp in KEY_OUTPUT_SPECS if sp["key"] == k),
                key="hist_chart_var",
            )
        with bt_ctl2:
            sel_bt_schools = st.multiselect(
                "Escuelas Visibles en la Superposición:",
                options=list(active_codes),
                default=list(active_codes),
                format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
                key=f"hist_chart_schools_{'_'.join(active_codes)}",
            )
            if not sel_bt_schools:
                sel_bt_schools = list(active_codes)

        sel_spec = next(sp for sp in KEY_OUTPUT_SPECS if sp["key"] == sel_bt_key)
        fig_bt_main = go.Figure()
        fig_bt_main.add_trace(
            go.Scatter(
                x=bt_quarters,
                y=obs_key_df[sel_bt_key].to_numpy(dtype=float),
                mode="lines+markers",
                name=f"Serie Histórica Observada ({bt_res['start_quarter']}–{bt_res['end_quarter']})",
                line=dict(color="#0f172a", width=3.5),
                marker=dict(size=6),
            )
        )
        for m_obj in active_models:
            if m_obj.code in sel_bt_schools and m_obj.code in sim_by_school:
                fig_bt_main.add_trace(
                    go.Scatter(
                        x=bt_quarters,
                        y=sim_by_school[m_obj.code][sel_bt_key].to_numpy(dtype=float),
                        mode="lines+markers",
                        name=f"{m_obj.short_name} (Simulada)",
                        line=dict(color=m_obj.color, width=2.3),
                        marker=dict(size=5),
                    )
                )
        fig_bt_main.update_layout(
            height=440,
            title=f"Serie Observada vs. Trayectorias Simuladas ({bt_res['start_quarter']}–{bt_res['end_quarter']}): {sel_spec['label']}",
            template="plotly_white",
            xaxis=dict(categoryorder="array", categoryarray=bt_quarters),
            legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
            margin=dict(l=30, r=25, t=80, b=30),
        )
        st.plotly_chart(fig_bt_main, use_container_width=True, key="hist_plotly_main")

        with st.expander(f"🔎 Ver Mosaico Multipantalla de las 6 Variables Clave ({bt_res['start_quarter']}–{bt_res['end_quarter']})", expanded=False):
            fig_bt_grid = make_subplots(
                rows=2,
                cols=3,
                subplot_titles=[f"{sp['short']} [{sp['unit']}]" for sp in KEY_OUTPUT_SPECS],
                vertical_spacing=0.14,
                horizontal_spacing=0.06,
            )
            for idx_sp, sp in enumerate(KEY_OUTPUT_SPECS):
                r_i, c_i = (idx_sp // 3) + 1, (idx_sp % 3) + 1
                k_c = sp["key"]
                fig_bt_grid.add_trace(
                    go.Scatter(
                        x=bt_quarters,
                        y=obs_key_df[k_c].to_numpy(dtype=float),
                        mode="lines",
                        name="Observada",
                        line=dict(color="#0f172a", width=2.8),
                        showlegend=(idx_sp == 0),
                    ),
                    row=r_i,
                    col=c_i,
                )
                for m_obj in active_models:
                    if m_obj.code in sel_bt_schools and m_obj.code in sim_by_school:
                        fig_bt_grid.add_trace(
                            go.Scatter(
                                x=bt_quarters,
                                y=sim_by_school[m_obj.code][k_c].to_numpy(dtype=float),
                                mode="lines",
                                name=m_obj.short_name,
                                line=dict(color=m_obj.color, width=1.9),
                                showlegend=(idx_sp == 0),
                            ),
                            row=r_i,
                            col=c_i,
                        )
                fig_bt_grid.update_xaxes(categoryorder="array", categoryarray=bt_quarters, row=r_i, col=c_i)
            fig_bt_grid.update_layout(
                height=540,
                template="plotly_white",
                legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
                margin=dict(l=25, r=25, t=65, b=25),
            )
            st.plotly_chart(fig_bt_grid, use_container_width=True, key="hist_plotly_grid")

        st.divider()

        # 2) Ranking Global de Precisión Empírica con Semáforo de Colores
        st.markdown(f"#### 🥇 Ranking Global de Precisión Empírica por Escuela ({bt_res['start_quarter']} – {bt_res['end_quarter']})")
        df_rank_disp = df_bt_rank.drop(columns=["model_code"], errors="ignore")
        st.dataframe(
            style_backtest_dataframe(df_rank_disp),
            use_container_width=True,
            hide_index=True,
        )

        # 3) Tabla de Desempeño por Variable con Semáforo
        st.markdown(f"#### 📋 Tabla de Desempeño y Descomposición de Theil para `{sel_spec['label']}`")
        df_var_bt = df_bt_metrics[df_bt_metrics["key"] == sel_bt_key].drop(
            columns=["model_code", "key", "Variable Clave"], errors="ignore"
        )
        st.dataframe(
            style_backtest_dataframe(df_var_bt),
            use_container_width=True,
            hide_index=True,
        )

        c_theil_chart, c_full_matrix = st.columns([1.05, 1.35])
        with c_theil_chart:
            fig_theil = go.Figure()
            fig_theil.add_trace(
                go.Bar(
                    y=df_bt_rank["Escuela Económica"],
                    x=df_bt_rank["Prop. Sesgo (UM)"],
                    name="Sesgo (UM)",
                    orientation="h",
                    marker_color="#ef4444",
                )
            )
            fig_theil.add_trace(
                go.Bar(
                    y=df_bt_rank["Escuela Económica"],
                    x=df_bt_rank["Prop. Varianza (US)"],
                    name="Varianza (US)",
                    orientation="h",
                    marker_color="#f59e0b",
                )
            )
            fig_theil.add_trace(
                go.Bar(
                    y=df_bt_rank["Escuela Económica"],
                    x=df_bt_rank["Prop. Covarianza (UC)"],
                    name="Covarianza No Sistemática (UC)",
                    orientation="h",
                    marker_color="#10b981",
                )
            )
            fig_theil.update_layout(
                barmode="stack",
                height=320,
                title="Descomposición Media de U de Theil (UM + US + UC = 1)",
                template="plotly_white",
                xaxis=dict(range=[0, 1.0]),
                legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
                margin=dict(l=20, r=20, t=65, b=25),
            )
            st.plotly_chart(fig_theil, use_container_width=True, key="hist_plotly_theil")

        with c_full_matrix:
            st.markdown(
                f"**Matriz Completa ({len(active_models)} Modelo(s) × 6 Variables Clave = {len(active_models) * 6} Evaluaciones)**"
            )
            df_all_bt_disp = df_bt_metrics.drop(columns=["model_code", "key"], errors="ignore")
            st.dataframe(
                style_backtest_dataframe(df_all_bt_disp),
                use_container_width=True,
                hide_index=True,
                height=275,
            )

        st.divider()

        st.divider()

        # 4) Asistente Clínico de Diagnóstico de Theil: Tarjetas Explicativas por Escuela
        st.markdown("### 🩺 Asistente Clínico de Diagnóstico de Theil (Causas Probables y Corrección en Sandbox)")
        st.caption(
            "Traduce la descomposición matemática de Theil (Sesgo $U^M$, Varianza $U^S$, Covarianza $U^C$) "
            "a fundamentos macroeconómicos para cada escuela. Si un modelo presenta desempeño Débil o Inconsistencia, "
            "se despliega una tarjeta explicativa que traduce la matemática y especifica exactamente qué slider mover en el Sandbox."
        )

        for _, r_school in df_bt_rank.iterrows():
            sc_code = str(r_school["model_code"])
            sc_name = str(r_school["Escuela Económica"])
            sc_sem = str(r_school["Semáforo"])
            sc_u = float(r_school["U de Theil Medio"])
            sc_um = float(r_school["Prop. Sesgo (UM)"])
            sc_us = float(r_school["Prop. Varianza (US)"])
            sc_uc = float(r_school["Prop. Covarianza (UC)"])

            is_debil = ("🔴" in sc_sem) or (sc_u > 0.45) or (sc_um >= 0.20) or (sc_us >= 0.25)

            sc_vars = df_bt_metrics[df_bt_metrics["model_code"] == sc_code]
            worst_v_row = (
                sc_vars.sort_values(by="U de Theil", ascending=False).iloc[0]
                if not sc_vars.empty
                else None
            )
            w_v_name = str(worst_v_row["Variable Clave"]) if worst_v_row is not None else "Variables Clave"
            w_v_key = str(worst_v_row["key"]) if worst_v_row is not None else "pi_anual"

            th_stats_sc = {
                "theil_u": sc_u,
                "bias_prop": sc_um,
                "var_prop": sc_us,
                "cov_prop": sc_uc,
                "mean_obs": float(worst_v_row.get("mean_obs", 0.0)) if worst_v_row is not None else 0.0,
                "mean_sim": float(worst_v_row.get("mean_sim", 0.0)) if worst_v_row is not None else 0.0,
                "std_obs": float(worst_v_row.get("std_obs", 1.0)) if worst_v_row is not None else 1.0,
                "std_sim": float(worst_v_row.get("std_sim", 1.0)) if worst_v_row is not None else 1.0,
            }
            diag_school = bt_engine_hist.diagnose_theil_error(sc_code, w_v_key, th_stats_sc)

            if is_debil:
                st.error(
                    f"#### 🔴 {sc_name} — Desempeño Débil / Inconsistencia Sistemática (U Theil = {sc_u:.4f})\n\n"
                    f"• **Variable de Mayor Desajuste:** `{w_v_name}` (U de Theil = {float(worst_v_row['U de Theil']):.4f}).\n\n"
                    f"• **Diagnóstico Cuantitativo:** {diag_school['diagnosis']}\n\n"
                    f"• **Causa Macroeconómica Probable:** {diag_school['macro_explanation']}\n\n"
                    f"• **🎛️ Qué slider mover exactamente en el Sandbox (Pestaña 2):**\n"
                    + "\n".join([f"  - {act}" for act in diag_school["suggested_actions"]])
                )
            else:
                st.success(
                    f"#### 🟢 {sc_name} — Ajuste Empírico Sólido (U Theil = {sc_u:.4f}, Covarianza U^C = {sc_uc*100:.1f}%)\n\n"
                    f"• **Diagnóstico:** El error se concentra en perturbaciones no sistemáticas ({sc_uc*100:.1f}%). "
                    f"Los microfundamentos y anclas reproducen fielmente la trayectoria observada. Mantener calibración paramétrica actual."
                )

        # 2) Selector Interactivo para Inspección Detallada por Variable
        with st.expander("🔎 Inspección Interactiva Detallada por Escuela y Variable Específica", expanded=False):
            col_diag_s, col_diag_v = st.columns([1.2, 1.4])
            with col_diag_s:
                sel_diag_school = st.selectbox(
                    "Seleccionar Escuela Económica a Diagnosticar:",
                    options=list(active_codes),
                    format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
                    key="asist_diag_school_sel",
                )
            with col_diag_v:
                sel_diag_var = st.selectbox(
                    "Seleccionar Variable Clave a Diagnosticar:",
                    options=[sp["key"] for sp in KEY_OUTPUT_SPECS],
                    index=1,
                    format_func=lambda k: next(
                        f"{sp['label']} [{sp['unit']}]" for sp in KEY_OUTPUT_SPECS if sp["key"] == k
                    ),
                    key="asist_diag_var_sel",
                )

            row_sel_diag = df_bt_metrics[
                (df_bt_metrics["model_code"] == sel_diag_school)
                & (df_bt_metrics["key"] == sel_diag_var)
            ]
            if not row_sel_diag.empty:
                r_diag = row_sel_diag.iloc[0]
                th_stats = {
                    "theil_u": float(r_diag["U de Theil"]),
                    "bias_prop": float(r_diag["Prop. Sesgo (UM)"]),
                    "var_prop": float(r_diag["Prop. Varianza (US)"]),
                    "cov_prop": float(r_diag["Prop. Covarianza (UC)"]),
                    "mean_obs": float(r_diag.get("mean_obs", 0.0)),
                    "mean_sim": float(r_diag.get("mean_sim", 0.0)),
                    "std_obs": float(r_diag.get("std_obs", 1.0)),
                    "std_sim": float(r_diag.get("std_sim", 1.0)),
                }
                diag_info = bt_engine_hist.diagnose_theil_error(sel_diag_school, sel_diag_var, th_stats)

                c_tm1, c_tm2, c_tm3, c_tm4 = st.columns(4)
                c_tm1.metric("Coeficiente U Theil", f"{diag_info['theil_u']:.4f}")
                c_tm2.metric("Prop. Sesgo (U^M)", f"{diag_info['um'] * 100:.1f}%")
                c_tm3.metric("Prop. Varianza (U^S)", f"{diag_info['us'] * 100:.1f}%")
                c_tm4.metric("Prop. Covarianza (U^C)", f"{diag_info['uc'] * 100:.1f}%")

                alert_text = (
                    f"### {diag_info['headline']}\n\n"
                    f"**Diagnóstico Cuantitativo:** {diag_info['diagnosis']}\n\n"
                    f"**Fundamento Teórico Estructural:** {diag_info['macro_explanation']}"
                )
                if diag_info["severity"] == "error":
                    st.error(alert_text)
                elif diag_info["severity"] == "warning":
                    st.warning(alert_text)
                elif diag_info["severity"] == "success":
                    st.success(alert_text)
                else:
                    st.info(alert_text)

                st.markdown("##### 🛠️ Guía de Acción Correctiva:")
                for s_act in diag_info["suggested_actions"]:
                    st.markdown(f"- {s_act}")

                if diag_info["recommended_params"]:
                    st.markdown("##### 🎛️ Parámetros Recomendados para Modificar en el Sandbox:")
                    cur_school_p = st.session_state["school_params"].get(
                        sel_diag_school, st.session_state["params"]
                    )
                    diag_p_rows = []
                    for pc in diag_info["recommended_params"]:
                        if pc in PARAM_SPEC_MAP:
                            pspec = PARAM_SPEC_MAP[pc]
                            diag_p_rows.append({
                                "Parámetro": pspec.name,
                                "Código": pc,
                                "Valor Actual": round(float(cur_school_p.get(pc, pspec.default)), 3),
                                "Rango Admisible": f"[{pspec.min_val:.2f}, {pspec.max_val:.2f}]",
                                "Bloque": pspec.block,
                            })
                    if diag_p_rows:
                        st.dataframe(pd.DataFrame(diag_p_rows), use_container_width=True, hide_index=True)

                st.info(
                    "👉 **¿Cómo corregir este desajuste?** Dirígete a la pestaña **'2. Sandbox de Calibración'**, "
                    f"selecciona la subpestaña de **{MODEL_REGISTRY_V3[sel_diag_school].short_name}** y ajusta "
                    f"los parámetros listados arriba para verificar la corrección del desajuste en tiempo real."
                )

        st.download_button(
            label="📥 Descargar Métricas Completas de Backtesting Histórico (CSV)",
            data=df_bt_metrics.to_csv(index=False).encode("utf-8"),
            file_name="backtesting_historico_2020_2026_pampa_v3.csv",
            mime="text/csv",
            key="hist_dl_btn",
        )


# ==============================================================================
# PESTAÑA 5: DIAGNÓSTICO ESPECTRAL Y CONFIABILIDAD TEÓRICA (core/diagnostics.py)
# ==============================================================================
with tabs[4]:
    st.subheader("🛡️ Diagnóstico Espectral, Consistencia Contable y Stress-Testing Macroeconómico")
    st.caption(
        "Audita en tiempo real la condición de punto de silla de Blanchard-Kahn (escuelas DSGE), "
        "la estabilidad espectral de Lyapunov (escuela PK-SFC), las cotas empíricas argentinas "
        "(inercia >= 0.45, elasticidad importaciones >= 1.90) y la respuesta monótona sin sobrepaso salarial "
        "ante 3 shocks estructurales estandarizados a 8 trimestres."
    )

    c_p5_mem1, c_p5_mem2 = st.columns([1.3, 1.7])
    with c_p5_mem1:
        hist_trimestres_all = (
            [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
            if "df_hist" in st.session_state
            else ["2020Q1", "2024Q1"]
        )
        cur_p5_mem = st.session_state.get("tab5_mem_ref", hist_trimestres_all[-1])
        idx_p5 = (
            hist_trimestres_all.index(cur_p5_mem)
            if cur_p5_mem in hist_trimestres_all
            else len(hist_trimestres_all) - 1
        )
        tab5_mem_ref = st.selectbox(
            "📅 Trimestre de Memoria / Referencia para Diagnóstico:",
            options=hist_trimestres_all,
            index=idx_p5,
            key="tab5_mem_ref_sel",
            help="Trimestre histórico tomado como referencia empírica para la auditoría de estabilidad y stress-testing.",
        )
        if tab5_mem_ref != st.session_state.get("tab5_mem_ref"):
            st.session_state["tab5_mem_ref"] = tab5_mem_ref
            st.rerun()
    with c_p5_mem2:
        st.caption(f"📌 **Referencia para Diagnóstico:** Anclado a observaciones de **{tab5_mem_ref}**.")

    aud_col_info, aud_col_btn = st.columns([1.65, 1.15])
    with aud_col_info:
        st.markdown(
            '<div class="diag-card" style="border-left: 5px solid #0f172a; margin-bottom: 8px;">'
            '<div style="font-weight:700; font-size:0.96rem; color:#0f172a;">'
            '📊 Pack Maestro de Auditoría Cuantitativa Integral (<code>data/audit_macro_pampa.xlsx</code>)'
            '</div>'
            '<div style="font-size:0.84rem; color:#334155; margin-top:4px;">'
            'Consolida en 6 hojas auditables las métricas RMSE y U de Theil (2020Q1–2026Q3), series observadas vs. simuladas, '
            'IRFs a 16 trimestres (Shock Cambiario +10%, Tasa +500 pb, Gasto +1.5% PIB) y el sendero base 2026Q4–2028Q4 de los modelos activos.'
            '</div></div>',
            unsafe_allow_html=True,
        )
    with aud_col_btn:
        st.write("")
        st.download_button(
            label="📥 Descargar Pack Completo de Auditoría Cuantitativa (Excel)",
            data=get_audit_pack_excel_bytes(),
            file_name="audit_macro_pampa.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="primary",
            key="btn_dl_audit_pack_tab",
        )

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
            "y cumplen las cotas empíricas de inercia inflacionaria (≥ 0.45), histéresis salarial sin sobrepaso "
            "y compresión importadora con elasticidad ingreso ≥ 1.90."
        )

    st.divider()

    st.markdown("#### 2. Stress-Testing Macroeconómico Estandarizado (`run_stress_tests`, H = 8 Trimestres)")
    st.dataframe(suite_diag["df_stress"], use_container_width=True, hide_index=True)

    # 2.1 Asistente Clínico de Diagnóstico de Stress-Testing (Causas Probables y Corrección en Sandbox)
    any_stress_fail = any(
        not suite_diag["by_school"][m.code]["stress"]["all_passed"]
        for m in active_models
    )

    if any_stress_fail:
        st.markdown("##### 🩺 Asistente Clínico de Diagnóstico de Stress-Testing (Causas Probables y Corrección en Sandbox)")
        for mdl in active_models:
            sr_info = suite_diag["by_school"][mdl.code]["stress"]
            if not sr_info["all_passed"]:
                for sh_key in ["fx_jump_10", "rate_hike_500bp", "fiscal_exp_15gdp"]:
                    t_item = sr_info["tests"][sh_key]
                    if (not t_item.get("passed", False)) or (t_item.get("status") in ["FAIL", "REVISAR", "WARN"]):
                        diag_st = t_item.get("diagnostic") or diagnose_stress_failure(mdl.code, sh_key, t_item)
                        st.error(
                            f"#### 🔴 {mdl.short_name} — {diag_st['headline']}\n\n"
                            f"• **Problema Macroeconómico Detectado:** {diag_st['macro_problem']}\n\n"
                            f"• **Fundamento Teórico Estructural:** {diag_st['theoretical_explanation']}\n\n"
                            f"• **Detalle de la Prueba Cuantitativa:** {t_item['explanation']}\n\n"
                            f"• **🎛️ Qué slider mover exactamente en el Sandbox (Pestaña 2):** {diag_st['suggested_fix']}"
                        )
                        if diag_st.get("recommended_params"):
                            cur_school_p = st.session_state["school_params"].get(mdl.code, st.session_state["params"])
                            diag_st_p_rows = []
                            for pc in diag_st["recommended_params"]:
                                if pc in PARAM_SPEC_MAP:
                                    pspec = PARAM_SPEC_MAP[pc]
                                    diag_st_p_rows.append({
                                        "Parámetro": pspec.name,
                                        "Código": pc,
                                        "Valor Actual": round(float(cur_school_p.get(pc, pspec.default)), 3),
                                        "Rango Admisible": f"[{pspec.min_val:.2f}, {pspec.max_val:.2f}]",
                                        "Bloque": pspec.block,
                                    })
                            if diag_st_p_rows:
                                st.dataframe(pd.DataFrame(diag_st_p_rows), use_container_width=True, hide_index=True)
    else:
        st.success(
            "#### 🟢 Consistencia Dinámica Verificada en los Modelos Activos (3/3 Shocks Aprobados)\n\n"
            "• **Shock 1 (Salto Cambiario +10%):** Se valida la devaluación contractiva (efecto Díaz-Alejandro, 1963), "
            "con histéresis salarial estricta sin rebote espurio y compresión importadora con acumulación neta de reservas externas.\n\n"
            "• **Shock 2 (Suba de Tasa +500 pb):** Se valida una postura real ex-ante contractiva (Principio de Taylor), "
            "con enfriamiento de la demanda agregada sin 'price puzzle' y anclaje de expectativas de inflación.\n\n"
            "• **Shock 3 (Expansión Fiscal +1.5% PIB):** Se valida un multiplicador fiscal positivo con restricción de Balanza de Pagos "
            "(déficits gemelos) y drenaje genuino de reservas internacionales netas sin crowding-out artificial."
        )

    # 2.2 Consultorio Clínico Interactivo de Stress-Testing & Guía de Sliders por Escuela
    st.markdown("##### 🩺 Consultorio Clínico de Stress-Testing & Guía de Sliders por Escuela")
    col_st_sc, col_st_sh = st.columns([1.2, 1.4])
    with col_st_sc:
        sel_st_school = st.selectbox(
            "Seleccionar Escuela Económica para Dictamen Clínico:",
            options=[m.code for m in active_models],
            format_func=lambda c: MODEL_REGISTRY_V3[c].short_name,
            key="consult_st_school_sel",
        )
    with col_st_sh:
        sel_st_shock = st.selectbox(
            "Seleccionar Prueba de Estrés Estructural:",
            options=["fx_jump_10", "rate_hike_500bp", "fiscal_exp_15gdp"],
            format_func=lambda k: {
                "fx_jump_10": "Shock 1: Salto Cambiario (+10%)",
                "rate_hike_500bp": "Shock 2: Suba de Tasa (+500 pb)",
                "fiscal_exp_15gdp": "Shock 3: Expansión de Gasto (+1.5% PIB)",
            }[k],
            key="consult_st_shock_sel",
        )

    st_item_sel = suite_diag["by_school"][sel_st_school]["stress"]["tests"][sel_st_shock]
    diag_st_sel = st_item_sel.get("diagnostic") or diagnose_stress_failure(sel_st_school, sel_st_shock, st_item_sel)

    if not st_item_sel.get("passed", False):
        st.error(
            f"#### 🔴 {MODEL_REGISTRY_V3[sel_st_school].short_name} — {diag_st_sel['headline']}\n\n"
            f"• **Problema Macroeconómico Detectado:** {diag_st_sel['macro_problem']}\n\n"
            f"• **Fundamento Teórico Estructural:** {diag_st_sel['theoretical_explanation']}\n\n"
            f"• **Detalle Cuantitativo de la Prueba:** {st_item_sel['explanation']}\n\n"
            f"• **🎛️ Qué slider mover exactamente en el Sandbox (Pestaña 2):** {diag_st_sel['suggested_fix']}"
        )
    else:
        st.success(
            f"#### 🟢 {MODEL_REGISTRY_V3[sel_st_school].short_name} — {diag_st_sel['headline']}\n\n"
            f"• **Dictamen Macroeconómico:** {diag_st_sel['macro_problem']}\n\n"
            f"• **Mecanismo Estructural:** {st_item_sel['explanation']}\n\n"
            f"• **Guía de Calibración:** {diag_st_sel['suggested_fix']}"
        )

    p_inspect_list = diag_st_sel.get("recommended_params") or ["rho_w", "alpha_w", "phi_pi", "chi_costo", "elas_imp_y"]
    cur_school_p = st.session_state["school_params"].get(sel_st_school, st.session_state["params"])
    diag_st_rows = []
    for pc in p_inspect_list:
        if pc in PARAM_SPEC_MAP:
            pspec = PARAM_SPEC_MAP[pc]
            diag_st_rows.append({
                "Parámetro": pspec.name,
                "Código": pc,
                "Valor Actual": round(float(cur_school_p.get(pc, pspec.default)), 3),
                "Rango Admisible": f"[{pspec.min_val:.2f}, {pspec.max_val:.2f}]",
                "Bloque": pspec.block,
            })
    if diag_st_rows:
        st.markdown("##### 🎛️ Sliders Asociados a este Canal de Stress en el Sandbox (Pestaña 2):")
        st.dataframe(pd.DataFrame(diag_st_rows), use_container_width=True, hide_index=True)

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

    st.markdown("#### 3. Respuesta Impulso-Respuesta Comparada sobre las 6 Variables Clave Unificadas")
    shock_selector_options = {
        "fx_jump_10": "Shock 1: Salto Cambiario / Crawl (+10%) — Histéresis Salarial y Compresión Importadora",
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

    st.divider()
    with st.expander("🧪 Validación Rolling-Window OOS + Test de Diebold-Mariano (HLN 1997)", expanded=False):
        st.caption(
            "Evalúa la capacidad predictiva fuera de muestra de los modelos activos sobre **múltiples trimestres de corte** "
            "(ventana expansiva desde `2024Q1`) a horizontes `h=1, 2, 4` trimestres frente al benchmark **Random Walk (sin cambio)**, "
            "reportando `Theil U2` (`< 1.0` supera al RW) y el estadístico **Diebold-Mariano con corrección de muestra finita HLN**."
        )
        _c_rw1, _c_rw2 = st.columns([1.2, 2.8])
        _rw_mem_opts = [q for q in st.session_state["df_hist"]["trimestre"].astype(str).tolist() if q <= "2024Q4"]
        _rw_mem_default = _rw_mem_opts.index("2024Q1") if "2024Q1" in _rw_mem_opts else 0
        _rw_mem_start = _c_rw1.selectbox(
            "Inicio de memoria para Rolling OOS:",
            options=_rw_mem_opts,
            index=_rw_mem_default,
            key="diag_rolling_mem_start",
        )
        _run_rolling_btn = _c_rw2.button(
            "▶️ Ejecutar Validación Rolling-Window OOS + Diebold-Mariano",
            use_container_width=True,
            key="btn_run_rolling_oos_dm",
        )
        if _run_rolling_btn:
            from core.oos_validation import run_rolling_oos_validation
            with st.spinner("Ejecutando evaluación expanding-window multi-corte y tests Diebold-Mariano..."):
                st.session_state["diag_rolling_oos_res"] = run_rolling_oos_validation(
                    models=active_models,
                    df_hist=st.session_state["df_hist"],
                    steady_state=st.session_state["steady_state"],
                    base_params=st.session_state["params"],
                    school_params=st.session_state["school_params"],
                    memory_start=_rw_mem_start,
                    horizons=(1, 2, 4),
                    adaptive_anchors=False,
                )
        _roll_res = st.session_state.get("diag_rolling_oos_res")
        if _roll_res and not _roll_res["df_summary"].empty:
            st.markdown(f"**Cortes evaluados ({len(_roll_res['cutoffs_used'])}):** `{', '.join(_roll_res['cutoffs_used'])}`")
            st.markdown("##### Resumen por Modelo y Horizonte (`DM < 0` y `Theil U2 < 1.0` favorecen al modelo DSGE)")
            st.dataframe(
                _roll_res["df_summary"].drop(columns=["model_code"], errors="ignore"),
                use_container_width=True,
                hide_index=True,
            )
            with st.expander("📋 Detalle Variable por Variable (PIB, Inflación, TCR, Salario, Brecha, Reservas)", expanded=False):
                st.dataframe(
                    _roll_res["df_detail"].drop(columns=["model_code", "var_key"], errors="ignore"),
                    use_container_width=True,
                    hide_index=True,
                )


# ==============================================================================
# PESTAÑA 6: TORNEO DE MODELOS Y COMBINACIÓN ÓPTIMA BMA
# ==============================================================================
with tabs[5]:
    st.subheader("🏆 Torneo Fuera de Muestra de Escuelas Económicas y Combinación Óptima BMA")
    if len(active_models) <= 1:
        st.info(
            f"🎯 **Torneo BMA en pausa en modo de un solo modelo (`{active_models[0].short_name}`).** "
            "Seleccioná **\"⚖️ Comparar `TANK_3S` vs `TANK_MS`\"** o **\"⚖️ Comparar los 3 TANK\"** en el selector de la barra lateral para correr el Torneo BMA y comparar pesos óptimos."
        )
    else:
        st.caption(
            "Ejecuta simultáneamente el filtrado de Kalman hasta la fecha de corte y evalúa la capacidad predictiva "
            "a ciegas sobre las escuelas activas, reportando RMSE, MAE, U de Theil, Log-Marginal Likelihood "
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
            else get_cached_school_tournament(
                model_codes=active_codes,
                df_full=st.session_state["df_hist"],
                params=st.session_state["params"],
                steady_state=st.session_state["steady_state"],
                cutoff_quarter=cutoff_sel,
                school_params=st.session_state["school_params"],
            )
        )

        q_bt_conn = [tn_out["cutoff_quarter"]] + tn_out["test_quarters"]
        _s_train = tn_out["df_train"][bt_var_sel].dropna()
        last_train_v = float(_s_train.iloc[-1]) if not _s_train.empty else 0.0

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
            title=f"Consenso vs. Escuelas (Holdout Ciego desde {tn_out['cutoff_quarter']}): {OBS_LABELS[bt_var_sel]}",
            template="plotly_white",
            xaxis=dict(categoryorder="array", categoryarray=q_all_hist),
            legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="left", x=0),
        )
        st.plotly_chart(fig_tn, use_container_width=True)

        st.markdown("#### 🥇 Ranking Global de Escuelas Económicas (Evidencia Marginal Común y Pesos BMA)")
        st.dataframe(tn_out["df_schools"], use_container_width=True, hide_index=True)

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
# PESTAÑA 7: FILTRO DE KALMAN ADAPTATIVO Y DESCOMPOSICIÓN HISTÓRICA
# ==============================================================================
with tabs[6]:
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
    _kf_hist_scope = st.radio(
        "🗂️ Cobertura Histórica del Filtro de Kalman:",
        options=[
            "Muestra Maestro (2020Q1–actual)",
            "Extendida (2016Q1–actual · incluye 2018–2019)",
            "Histórica Completa (2005Q1–actual)",
        ],
        index=0,
        horizontal=True,
        key="kf_tab7_hist_scope",
    )
    _df_kf_full_tab7 = st.session_state["df_hist"].reset_index(drop=True)
    if _kf_hist_scope != "Muestra Maestro (2020Q1–actual)":
        _df_m_k7 = st.session_state.get("df_monthly")
        if _df_m_k7 is not None and not _df_m_k7.empty:
            try:
                _s_q_k7 = "2016Q1" if "2016Q1" in _kf_hist_scope else "2005Q1"
                _df_q_ext7, _, _ = aggregate_monthly_to_quarterly(
                    _df_m_k7,
                    meta=st.session_state.get("monthly_meta", {}),
                    start_quarter=_s_q_k7,
                )
                # Combinar historia pre-2020 con dataset_maestro_ar (2020Q1+) para preservar reconciliación exacta
                _pre_2020 = _df_q_ext7[_df_q_ext7["trimestre"].astype(str) < "2020Q1"].copy()
                _df_kf_full_tab7 = pd.concat([_pre_2020, _df_kf_full_tab7], ignore_index=True)
            except Exception:
                pass
    _kf_p_tab7 = st.session_state["school_params"].get(kf_model.code, st.session_state["params"])
    _kf_sol_tab7 = kf_model.solve(_kf_p_tab7)
    if _kf_sol_tab7.get("solved", False) and len(_df_kf_full_tab7) >= 2:
        kf_res = run_kalman_filter(
            kf_model,
            _kf_sol_tab7,
            _df_kf_full_tab7,
            _kf_p_tab7,
            st.session_state["steady_state"],
        )
    else:
        kf_res = kf_bundle["kalman"]
        _kf_sol_tab7 = kf_bundle.get("solution")

    with kf_c2:
        kf_state_idx = st.selectbox(
            "Variable de Estado Latente a Descomponer:",
            options=range(kf_model.n_states),
            index=min(1, kf_model.n_states - 1),
            format_func=lambda i: f"{kf_model.state_labels.get(kf_model.state_names[i], kf_model.state_names[i])} ({kf_model.state_names[i]})",
        )

    _n_kf_rows = int(len(kf_res["shocks_est"]))
    q_hist_all = [str(q) for q in _df_kf_full_tab7["trimestre"].tolist()][-_n_kf_rows:]
    _kf_n_total = len(q_hist_all)
    if _kf_n_total >= 2:
        _kf_d1, _kf_d2 = st.columns(2)
        with _kf_d1:
            _kf_q_start = st.selectbox(
                "📅 Trimestre de Inicio (Muestra Kalman):",
                options=q_hist_all,
                index=0,
                key="kf_tab7_q_start",
            )
        with _kf_d2:
            _kf_q_end = st.selectbox(
                "📅 Trimestre de Fin (Último con Datos):",
                options=q_hist_all,
                index=_kf_n_total - 1,
                key="kf_tab7_q_end",
            )
        _kf_i0 = q_hist_all.index(_kf_q_start)
        _kf_i1 = q_hist_all.index(_kf_q_end)
        if _kf_i0 > _kf_i1:
            _kf_i0, _kf_i1 = _kf_i1, _kf_i0
            st.caption("ℹ️ El trimestre de inicio era posterior al de fin; se invirtió el rango automáticamente.")
    else:
        _kf_i0, _kf_i1 = 0, max(_kf_n_total - 1, 0)
    _q_kf_view = q_hist_all[_kf_i0 : _kf_i1 + 1]

    decomp_mat_full = kf_res["hist_decomp"][:, kf_state_idx, :]
    decomp_mat = decomp_mat_full[_kf_i0 : _kf_i1 + 1, :]
    filt_state_series = kf_res["z_filt"][_kf_i0 : _kf_i1 + 1, kf_state_idx]

    shock_palette = [
        "#2563eb", "#dc2626", "#f59e0b", "#10b981", "#8b5cf6",
        "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1",
    ]
    fig_hd = go.Figure()
    for j_sh, sh_code in enumerate(kf_model.shock_names):
        fig_hd.add_trace(
            go.Bar(
                x=_q_kf_view,
                y=decomp_mat[:, j_sh],
                name=kf_model.shock_labels.get(sh_code, sh_code),
                marker_color=shock_palette[j_sh % len(shock_palette)],
            )
        )
    fig_hd.add_trace(
        go.Bar(
            x=_q_kf_view,
            y=decomp_mat[:, kf_model.n_shocks],
            name="Condición Inicial / Transición",
            marker_color="#cbd5e1",
        )
    )
    fig_hd.add_trace(
        go.Scatter(
            x=_q_kf_view,
            y=filt_state_series,
            mode="lines+markers",
            name="Estado Filtrado Total",
            line=dict(color="#0f172a", width=3),
        )
    )
    fig_hd.update_layout(
        barmode="relative",
        height=470,
        title=f"Descomposición Histórica ({kf_model.short_name}): {kf_model.state_names[kf_state_idx]} ({_q_kf_view[0]}–{_q_kf_view[-1]}) | Log-Lik Nativa: {kf_res['log_lik']:.2f}",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=_q_kf_view),
    )
    st.plotly_chart(fig_hd, use_container_width=True)

    # Tabla de Shocks Estructurales y Exportación Completa a Excel desde Pestaña 7 (Kalman)
    _q_kf_idx = q_hist_all
    _kf_eps_nat_7 = pd.DataFrame(kf_res["shocks_est"], index=_q_kf_idx, columns=kf_model.shock_names).round(3)
    if _kf_sol_tab7 is not None and "Sigma_eps" in _kf_sol_tab7:
        _kf_sig_7 = np.sqrt(np.maximum(np.diag(_kf_sol_tab7["Sigma_eps"]), 1e-12))
        _kf_eps_sig_7 = _kf_eps_nat_7.div(_kf_sig_7, axis=1).round(2)
    else:
        _kf_eps_sig_7 = _kf_eps_nat_7.copy()
    _kf_states_7 = pd.DataFrame(kf_res["z_filt"], index=_q_kf_idx, columns=kf_model.state_names).round(3)
    _kf_decomp_7 = pd.DataFrame(
        decomp_mat_full, index=_q_kf_idx, columns=list(kf_model.shock_names) + ["cond_inicial"]
    ).round(3)
    _kf_obs_fit_7 = (
        pd.DataFrame(kf_res["y_filt_all"], index=_q_kf_idx, columns=NUMERIC_OBS_COLUMNS).round(3)
        if "y_filt_all" in kf_res and kf_res["y_filt_all"] is not None
        else pd.DataFrame()
    )

    _kf_eps_sig_view = _kf_eps_sig_7.loc[_kf_eps_sig_7.index.isin(_q_kf_view)]
    _kf_eps_nat_view = _kf_eps_nat_7.loc[_kf_eps_nat_7.index.isin(_q_kf_view)]

    with st.expander(f"📋 Tabla de Shocks Estructurales Extraídos por Kalman ({_q_kf_view[0]}–{_q_kf_view[-1]})", expanded=False):
        _df_kf7_summary = _build_kalman_sigma_summary_df(
            _kf_eps_sig_view,
            _kf_eps_nat_view,
            kf_model.shock_labels,
            min_abs_sigma=1.0,
            max_rows=20,
        )
        if not _df_kf7_summary.empty:
            st.markdown("##### 🎯 Interpretación Automática de Shocks Relevantes (`|z| >= 1.0σ`)")
            st.dataframe(_df_kf7_summary, use_container_width=True, hide_index=True)
        else:
            st.info("No se detectaron shocks con magnitud `|z| >= 1.0σ` en el rango seleccionado (todos dentro del rango normal).")

        _kt7_1, _kt7_2 = st.columns(2)
        with _kt7_1:
            st.markdown("##### 📐 En Desvíos Estándar (`σ`)")
            st.caption("⚪ `< 1.0σ`: Normal | 🟡 `1.0–2.0σ`: Moderado-Alto | 🔴 `≥ 2.0σ`: Extremo")
            st.dataframe(_style_sigma_df(_kf_eps_sig_view), use_container_width=True)
        with _kt7_2:
            st.markdown("##### 🔢 En Unidades Naturales")
            st.caption("Magnitud directa en la unidad de cada ecuación (`pp` trimestrales / brecha).")
            st.dataframe(_kf_eps_nat_view, use_container_width=True)

    try:
        _kf_xl_buf = io.BytesIO()
        with pd.ExcelWriter(_kf_xl_buf, engine="openpyxl") as _kf_xl_w:
            _kf_eps_sig_7.to_excel(_kf_xl_w, sheet_name="Shocks_Sigma")
            _kf_eps_nat_7.to_excel(_kf_xl_w, sheet_name="Shocks_Naturales")
            _kf_decomp_7.to_excel(_kf_xl_w, sheet_name=f"Descomp_{kf_model.state_names[kf_state_idx]}"[:31])
            _kf_states_7.to_excel(_kf_xl_w, sheet_name="Estados_Filtrados")
            if not _kf_obs_fit_7.empty:
                _kf_obs_fit_7.to_excel(_kf_xl_w, sheet_name="Observables_Filtradas")
        st.download_button(
            label=f"📥 Descargar Diagnóstico Kalman Completo — {kf_model.code} (.xlsx)",
            data=_kf_xl_buf.getvalue(),
            file_name=f"kalman_diagnostico_{kf_model.code}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="btn_dl_kalman_excel",
        )
    except Exception as _kf_xl_err:
        st.warning(f"No se pudo generar el Excel de Kalman: {_kf_xl_err}")


# ==============================================================================
# PESTAÑA 8: ESTIMACIÓN BAYESIANA MODULAR (MAP LAPLACE & MCMC)
# ==============================================================================
with tabs[7]:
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
        _bayes_opts = list(MODEL_REGISTRY_V3.keys())
        _bayes_def_idx = _bayes_opts.index(active_codes[0]) if (active_codes and active_codes[0] in _bayes_opts) else 0
        target_bayes_code = st.selectbox(
            "Escuela Objetivo a Estimar:",
            options=_bayes_opts,
            index=_bayes_def_idx,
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
        _b_qs = [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()] if not st.session_state["df_hist"].empty else []
        if _b_qs:
            _def_b_start_idx = _b_qs.index("2024Q1") if "2024Q1" in _b_qs else 0
            bw_c1, bw_c2 = st.columns(2)
            bayes_q_start = bw_c1.selectbox(
                "Inicio Ventana Muestral:",
                options=_b_qs,
                index=_def_b_start_idx,
                key="v3_bayes_q_start",
            )
            bayes_q_end = bw_c2.selectbox(
                "Fin Ventana Muestral:",
                options=_b_qs,
                index=len(_b_qs) - 1,
                key="v3_bayes_q_end",
            )
            _df_hist_bayes = st.session_state["df_hist"][
                (st.session_state["df_hist"]["trimestre"].astype(str) >= str(bayes_q_start))
                & (st.session_state["df_hist"]["trimestre"].astype(str) <= str(bayes_q_end))
            ].reset_index(drop=True)
        else:
            bayes_q_start, bayes_q_end = "-", "-"
            _df_hist_bayes = st.session_state["df_hist"]

        st.caption(
            f"Observables nativas de `{target_bayes_model.short_name}`: **`M={target_bayes_model.n_obs}`** | "
            f"Parámetros activos: **`{len(est_rows)}`** | Ventana activa: **`{bayes_q_start}–{bayes_q_end}`** ({len(_df_hist_bayes)} trimestres)."
        )
        if st.button("🚀 Ejecutar Estimación Bayesiana", type="primary", use_container_width=True):
            if len(est_rows) == 0:
                st.warning("Selecciona al menos un parámetro en la tabla de priors.")
            elif len(_df_hist_bayes) < 4:
                st.warning("Seleccioná una ventana muestral válida de al menos 4 trimestres (Inicio <= Fin).")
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
                    base_params=st.session_state["school_params"].get(target_bayes_code, st.session_state["params"]),
                    model=target_bayes_model,
                    df_hist=_df_hist_bayes,
                    ss=st.session_state["steady_state"],
                    n_draws=int(n_draws_mcmc),
                    burn_in_frac=0.30,
                    jump_scale=float(jump_c),
                    run_mcmc=do_mcmc,
                    progress_bar=p_bar,
                    status_text=s_txt,
                )
                res_b["sample_window"] = f"{bayes_q_start}–{bayes_q_end}"
                res_b["n_quarters"] = int(len(_df_hist_bayes))
                p_bar.progress(1.0)
                s_txt.success(f"✅ Estimación completada en {time.time() - t_start:.1f}s ({bayes_q_start}–{bayes_q_end})")
                st.session_state["bayes_results_v3"] = res_b
                save_v3_state()

    if st.session_state.get("bayes_results_v3") is not None:
        rb = st.session_state["bayes_results_v3"]
        est_code = rb.get("model_code", "TANK_MS")
        st.divider()
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Escuela Estimada", est_code)
        b2.metric("Log-Posterior MAP", f"{rb['map_log_post']:.2f}")
        b3.metric("Log-MDD Laplace", f"{rb['laplace_mdd']:.2f}")
        b4.metric("Log-MDD Harmonic Mean", f"{rb.get('harmonic_mean_mdd', rb['laplace_mdd']):.2f}")

        ap1, ap2 = st.columns(2)
        if ap1.button("🎯 Aplicar Media Posterior a Escuela / Global", use_container_width=True):
            upd = {r_s["codigo"]: float(r_s["media_posterior"]) for r_s in rb["summary"]}
            if est_code in st.session_state["school_params"]:
                st.session_state["school_params"][est_code].update(upd)
                sync_models_in_memory()
                log_macro_change("Bayesiano", f"Media Posterior aplicada a {est_code} ({len(upd)} parámetros)")
            else:
                apply_global_param_updates(upd, source_name="Bayesiano (Media Posterior)")
            st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
            save_v3_state()
            st.toast(f"Media Posterior aplicada a {est_code} en el Sandbox.", icon="🎯")
            st.rerun()
        if ap2.button("📍 Aplicar Moda MAP a Escuela / Global", use_container_width=True):
            upd = {r_s["codigo"]: float(r_s["moda_posterior_map"]) for r_s in rb["summary"]}
            if est_code in st.session_state["school_params"]:
                st.session_state["school_params"][est_code].update(upd)
                sync_models_in_memory()
                log_macro_change("Bayesiano", f"Moda MAP aplicada a {est_code} ({len(upd)} parámetros)")
            else:
                apply_global_param_updates(upd, source_name="Bayesiano (Moda MAP)")
            st.session_state["sandbox_ver"] = int(st.session_state.get("sandbox_ver", 0)) + 1
            save_v3_state()
            st.toast(f"Moda MAP aplicada a {est_code} en el Sandbox.", icon="📍")
            st.rerun()

        def _build_bayes_export_json(stat_col: str) -> bytes:
            upd_b = {r_s["codigo"]: float(r_s[stat_col]) for r_s in rb["summary"]}
            target_m_obj = MODEL_REGISTRY_V3.get(est_code)
            target_paradigm = target_m_obj.paradigm if target_m_obj else "DSGE"
            base_school_p = dict(
                st.session_state["school_params"].get(est_code, st.session_state["params"])
            )
            base_school_p.update(upd_b)
            school_payload = {
                m.code: _sanitize_single_param_dict(
                    base_school_p if m.code == est_code else st.session_state["school_params"].get(m.code, st.session_state["params"]),
                    paradigm=m.paradigm,
                )
                for m in ACTIVE_MODELS_LIST
            }
            if est_code not in school_payload:
                school_payload[est_code] = _sanitize_single_param_dict(base_school_p, paradigm=target_paradigm)
            payload_b = {
                "suite": "PAMPA-MacroLab v3.0 (Calibración Bayesiana)",
                "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "target_model": est_code,
                "estimator": stat_col,
                "global_params": _sanitize_single_param_dict(
                    {**st.session_state["params"], **upd_b}, "DSGE"
                ),
                "steady_state": st.session_state["steady_state"],
                "school_params": school_payload,
            }
            return json.dumps(payload_b, indent=2, ensure_ascii=False).encode("utf-8")

        dl_b1, dl_b2 = st.columns(2)
        dl_b1.download_button(
            label=f"📥 Exportar Media Posterior {est_code} (.json)",
            data=_build_bayes_export_json("media_posterior"),
            file_name=f"bayes_media_{est_code}.json",
            mime="application/json",
            use_container_width=True,
            key="btn_dl_bayes_mean_json",
            help="Descarga un JSON compatible con el cargador del Sandbox (Pestaña 3) sin sobrescribir tu calibración actual.",
        )
        dl_b2.download_button(
            label=f"📥 Exportar Moda MAP {est_code} (.json)",
            data=_build_bayes_export_json("moda_posterior_map"),
            file_name=f"bayes_map_{est_code}.json",
            mime="application/json",
            use_container_width=True,
            key="btn_dl_bayes_map_json",
            help="Descarga un JSON compatible con el cargador del Sandbox (Pestaña 3) sin sobrescribir tu calibración actual.",
        )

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
# PESTAÑA 9: DATASET MAESTRO (15 VARIABLES) Y BASE MENSUAL (`Base_de_datos.csv`)
# ==============================================================================
with tabs[8]:
    st.subheader("📂 Diccionario Maestro (`dataset_maestro_ar.csv`), Base Mensual (`Base_de_datos.csv`) y Anclas")
    cal_c1, cal_c2 = st.columns([1.2, 1])

    with cal_c1:
        st.markdown("#### 🎯 Anclas de Estado Estacionario / Equilibrio de Largo Plazo (13 Anclas)")
        ss_meta = {
            "pib_pot_growth": ("PIB Potencial Total (%)", -2.0, 8.0, 0.1),
            "pib_prim_pot": ("PIB Potencial Agro/Minería (%)", 0.0, 10.0, 0.1),
            "pib_dom_pot": ("PIB Potencial No Transable (%)", -2.0, 8.0, 0.1),
            "pi_meta": ("Meta Inflación Anual (%)", 2.0, 80.0, 0.5),
            "pi_reg_eq": ("Inflación Regulados Equilibrio (%)", 2.0, 80.0, 0.5),
            "tcr_eq": ("Índice TCR de Equilibrio", 60.0, 220.0, 1.0),
            "brecha_eq": ("Brecha CCL Friccional (%)", 0.0, 60.0, 0.5),
            "r_neutral": ("Tasa Real Neutral (%)", -3.0, 12.0, 0.25),
            "embi_eq": ("Riesgo País Equilibrio (pb)", 150.0, 2000.0, 25.0),
            "superavit_eq": ("Superávit Primario Estructural (% PIB)", -4.0, 5.0, 0.1),
            "tot_eq": ("Términos de Intercambio Equilibrio", 60.0, 200.0, 1.0),
            "salario_real_eq": ("Crecimiento Salario Real Equilibrio (%)", -3.0, 6.0, 0.1),
            "reservas_var_eq": ("Acumulación Trim. RIN Equilibrio (USD Miles de Millones bn)", -2.0, 5.0, 0.1),
        }
        ss_grid = st.columns(3)
        changed_ss = False
        for idx_s, (ks, (lbl_s, mn_s, mx_s, stp_s)) in enumerate(ss_meta.items()):
            with ss_grid[idx_s % 3]:
                n_ss = st.number_input(
                    lbl_s, mn_s, mx_s, float(st.session_state["steady_state"][ks]), stp_s, key=f"v3_ss_{ks}"
                )
                if abs(n_ss - st.session_state["steady_state"][ks]) > 1e-6:
                    st.session_state["steady_state"][ks] = n_ss
                    changed_ss = True
        if changed_ss:
            save_v3_state()
            st.rerun()

        if st.button("⚖️ Recalibrar Equilibrios Empíricos (ToT / TCR / PIB Potencial)", use_container_width=True, key="btn_est_emp_ss"):
            df_for_emp = (
                load_extended_quarterly_from_monthly("2005Q1", monthly_path=DATA_MONTHLY_PATH)
                if os.path.exists(DATA_MONTHLY_PATH)
                else st.session_state["df_hist"]
            )
            st.session_state["steady_state"] = estimate_empirical_steady_states(
                df_for_emp, st.session_state["steady_state"]
            )
            log_macro_change("Estado Estacionario", "Recalibración empírica de anclas (ToT, TCR, PIB potencial)")
            save_v3_state()
            st.toast("Anclas empíricas actualizadas según la base activa.", icon="⚖️")
            st.rerun()

    with cal_c2:
        st.markdown("#### 📊 Importar / Exportar Dataset Maestro y Base Mensual")
        first_q_cur = str(st.session_state["df_hist"]["trimestre"].iloc[0])
        last_q_cur = str(st.session_state["df_hist"]["trimestre"].iloc[-1])
        st.info(
            f"Dataset trimestral activo: **`{len(st.session_state['df_hist'])}` trimestres** "
            f"(`{first_q_cur}` a `{last_q_cur}`) con **{len(MASTER_COLUMNS)} columnas** (`SPEC_TEORICA_AR.md`)."
        )

        # Selector de profundidad histórica desde Base_de_datos.csv (2005Q1+ vs 2016Q1+ vs 2020Q1+)
        if os.path.exists(DATA_MONTHLY_PATH):
            hist_depth_opts = ["2020Q1", "2016Q1", "2005Q1"]
            cur_depth = st.session_state.get("history_start_quarter", "2020Q1")
            if cur_depth not in hist_depth_opts:
                cur_depth = "2020Q1"
            sel_depth = st.selectbox(
                "🕰️ Ventana Histórica desde Base Mensual (`Base_de_datos.csv`):",
                options=hist_depth_opts,
                index=hist_depth_opts.index(cur_depth),
                format_func=lambda q: {
                    "2020Q1": "2020Q1 – actual (Estándar 27+ trimestres)",
                    "2016Q1": "2016Q1 – actual (Serie Media 43+ trimestres)",
                    "2005Q1": "2005Q1 – actual (Serie Larga Completa 87+ trimestres)",
                }[q],
                key="tab9_hist_depth_sel",
            )
            if sel_depth != cur_depth:
                st.session_state["history_start_quarter"] = sel_depth
                st.session_state["df_hist"] = load_extended_quarterly_from_monthly(
                    start_quarter=sel_depth, monthly_path=DATA_MONTHLY_PATH
                )
                _refresh_monthly_session_state()
                st.session_state["_df_hist_dirty"] = True
                save_v3_state()
                st.rerun()

        x_bytes, x_name, x_mime = build_master_excel_bytes()
        st.download_button(
            "📥 Descargar Planilla Maestra v3.0 (.xlsx / .csv)",
            data=x_bytes, file_name=x_name, mime=x_mime, use_container_width=True,
        )
        up_file = st.file_uploader(
            "Subir Base Mensual (`Base_de_datos.csv`), Dataset Maestro o Planilla Legacy (.csv / .xlsx):",
            type=["csv", "xlsx"],
        )
        if up_file is not None:
            try:
                cur_start_q = st.session_state.get("history_start_quarter", "2020Q1")
                if up_file.name.endswith(".xlsx"):
                    xls = pd.ExcelFile(up_file)
                    sheet_h = "Dataset_Maestro_15Var" if "Dataset_Maestro_15Var" in xls.sheet_names else xls.sheet_names[0]
                    raw_df_up = pd.read_excel(xls, sheet_h)
                    st.session_state["df_hist"] = normalize_uploaded_dataset(raw_df_up, start_quarter=cur_start_q)
                else:
                    raw_bytes = up_file.getvalue()
                    raw_df_up = read_raw_monthly_csv(raw_bytes)
                    if is_monthly_schema(raw_df_up):
                        with open(DATA_MONTHLY_PATH, "wb") as f_m_out:
                            f_m_out.write(raw_bytes)
                        st.session_state["df_hist"], _ = sync_master_from_monthly(
                            monthly_path=DATA_MONTHLY_PATH,
                            master_csv_path=DATA_MASTER_PATH,
                            start_quarter=cur_start_q,
                        )
                        _refresh_monthly_session_state()
                    else:
                        st.session_state["df_hist"] = normalize_uploaded_dataset(raw_df_up, start_quarter=cur_start_q)
                st.session_state["_df_hist_dirty"] = True
                save_v3_state()
                st.success("✅ Dataset actualizado, normalizado a las 15 series maestras y guardado.")
                st.rerun()
            except Exception as exc:
                st.error(f"Error al cargar el dataset: {exc}")

    # Auditoría del Puente Mensual -> Trimestral
    audit_m = st.session_state.get("monthly_audit", {})
    if audit_m:
        with st.expander("🔬 Auditoría de Fórmulas, Puente EMAE e Identidades Contables (`Base_de_datos.csv`)", expanded=False):
            st.markdown(
                f"- **Cobertura mensual:** `{audit_m.get('first_month')}` → `{audit_m.get('last_month')}` "
                f"(`{audit_m.get('n_months')}` meses; último trimestre completo: `{audit_m.get('last_complete_quarter')}`; "
                f"trimestre parcial en curso: `{', '.join(audit_m.get('partial_quarters', [])) or 'Ninguno'}`).\n"
                f"- **Tasa de política:** Mapeada íntegramente a **`tasa_badlar`** (% TNA, serie continua 2004–2026).\n"
                f"- **Puente Sombra EMAE → PIB:** Ajuste OLS `PIB = {audit_m.get('emae_bridge_intercept')} + "
                f"{audit_m.get('emae_bridge_slope')} · EMAE_a/a` ($r = {audit_m.get('emae_bridge_corr')}$, "
                f"N={audit_m.get('emae_bridge_n_quarters')} trim.). Trimestres completados por EMAE: "
                f"`{', '.join(audit_m.get('emae_filled_quarters', [])) or 'Ninguno'}`.\n"
                f"- **Resultado Fiscal Primario (% PIB):** Estándar móvil 4Q LTM (`∑4Q AIF ÷ ∑4Q [PIB Cuadro 8 ÷ 4] × 100`), "
                f"ajustando el PIB anualizado de INDEC Cuadro 8 a flujo trimestral y depurando estacionalidad de aguinaldo. "
                f"Trimestres con PIB corriente estimado (`EMAE × IPC`): `{', '.join(audit_m.get('pib_corr_est_quarters', [])) or 'Ninguno'}`.\n"
                f"- **Identidad Sectorial Contable (0.22·Agro + 0.78·NoTransable = PIB Total):** "
                f"Recalculada automáticamente sobre `{len(audit_m.get('nt_fixed_quarters', []))}` trimestres para garantizar consistencia estructural "
                f"(discrepancia máxima detectada en columna cruda: `{audit_m.get('nt_max_diff_pp', 0):.2f} pp`).\n"
                f"- **Brecha CCL:** {'Reescalada de ratio decimal a puntos porcentuales (×100)' if audit_m.get('brecha_rescaled') else 'En puntos porcentuales'}."
            )
            prov_df = st.session_state.get("monthly_provenance")
            if prov_df is not None:
                st.dataframe(prov_df.tail(8), use_container_width=True, hide_index=True)

    df_m_full = st.session_state.get("df_monthly")
    if df_m_full is not None and not df_m_full.empty:
        with st.expander(f"📅 Explorador Mensual Completo (`Base_de_datos.csv`: {df_m_full['fecha'].iloc[0]} – {df_m_full['fecha'].iloc[-1]})", expanded=False):
            m_exp_var = st.selectbox(
                "Serie Mensual a Graficar:",
                options=list(MONTHLY_VAR_SPECS.keys()),
                index=0,
                format_func=lambda k: MONTHLY_VAR_SPECS[k]["label"],
                key="tab9_monthly_explorer_sel",
            )
            fig_m_exp = go.Figure()
            fig_m_exp.add_trace(
                go.Scatter(
                    x=df_m_full["fecha"].tolist(),
                    y=df_m_full[m_exp_var].to_numpy(dtype=float),
                    mode="lines",
                    name=MONTHLY_VAR_SPECS[m_exp_var]["short"],
                    line=dict(color="#0f172a", width=2.0),
                )
            )
            if m_exp_var == "ipc_m" and "rem_ipc_exp" in df_m_full.columns:
                rem_all = df_m_full.dropna(subset=["rem_ipc_exp"])
                fig_m_exp.add_trace(
                    go.Scatter(
                        x=rem_all["fecha"].tolist(),
                        y=rem_all["rem_ipc_exp"].to_numpy(dtype=float),
                        mode="lines",
                        name="REM BCRA (% m/m)",
                        line=dict(color="#f59e0b", width=1.6, dash="dot"),
                    )
                )
            fig_m_exp.update_layout(height=340, template="plotly_white", margin=dict(l=25, r=25, t=40, b=25))
            st.plotly_chart(fig_m_exp, use_container_width=True, key="tab9_monthly_explorer_chart")
            st.dataframe(df_m_full.drop(columns=["_dt"], errors="ignore").tail(36), use_container_width=True, hide_index=True, height=280)

    st.divider()
    st.markdown(f"#### 📝 Editor Interactivo de `dataset_maestro_ar.csv` ({first_q_cur} – {last_q_cur})")
    ed_hist = st.data_editor(
        st.session_state["df_hist"], num_rows="dynamic", use_container_width=True, key="v3_hist_editor"
    )
    if not ed_hist.equals(st.session_state["df_hist"]):
        st.session_state["df_hist"] = normalize_uploaded_dataset(ed_hist)
        st.session_state["_df_hist_dirty"] = True
        save_v3_state()
        st.rerun()


# ==============================================================================
# PESTAÑA 10: ESPECIFICACIÓN TÉCNICA Y MATEMÁTICA (SPEC_TEORICA_AR.md)
# ==============================================================================
with tabs[9]:
    st.subheader("📘 Contrato Matemático, Identidades Contables y Ecuaciones (PAMPA-MacroLab v3.0)")
    st.markdown(r"#### 1. Forma Canónica de Espacio de Estados (Klein, 2000) y Salidas Clave Unificadas")
    st.latex(r"F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P z_{t-1} + Q \varepsilon_t, \quad z_t \in \mathbb{R}^N")
    st.latex(r"Y_t^{\text{key}} = \big[\,\text{y\_growth}_t,\;\text{pi\_anual}_t,\;\text{rer}_t,\;\text{w\_real}_t,\;\text{brecha}_t,\;\text{delta\_nfa}_t\,\big]^\top = D_{\text{key}} + Z_{\text{key}} z_t")

    st.markdown(r"#### 2. Identidades Contables Duras: Balanza de Pagos ($\eta_m \ge 1.90$) e Histéresis Salarial")
    st.latex(r"\Delta \widehat{\text{RIN}}_t = \rho_{\text{res}} \Delta \widehat{\text{RIN}}_{t-1} + \eta_{X,q}\hat{q}_t + \eta_{\text{tot}}\widehat{tot}_t - s_M \eta_m\hat{y}_t - \eta_{\text{fin}}\widehat{embi}_t - \eta_{\text{fisc}}\widehat{fisc}_t + \varepsilon_t^{\text{res}}, \quad \eta_m \ge 1.90")
    st.latex(r"\hat{w}_t = \rho_w \hat{w}_{t-1} - \theta_w \hat{q}_t + \psi_y \hat{y}_t - \chi_\pi \hat{\pi}_t + \varepsilon_t^w \quad \Longrightarrow \quad \max_{h \ge 1}\left.\hat{w}_{t+h}\right|_{\varepsilon_t^q > 0} \le 0")

    st.markdown(r"#### 3. Ecuaciones Distintivas por Escuela Económica")
    st.markdown(r"**Escuela 1 — QPM-AR / Crawl-Cepo / FTPL** ($N=10, M=7, \omega_b \ge 0.45$):")
    st.latex(r"\hat{y}_t = \alpha_{y,\text{lead}}\mathbb{E}_t[\hat{y}_{t+1}] + \alpha_{y,\text{lag}}\hat{y}_{t-1} - \alpha_r \hat{r}_t - |\alpha_q|\hat{q}_t + \alpha_{\text{fisc}}\widehat{fisc}_t + \alpha_{\text{ext}}\widehat{tot}_t + \varepsilon_t^y")

    st.markdown(r"**Escuela 2 — SOE-MULTI-AR Multisectorial Agro/Minería vs. No Transable** ($N=12, M=10, \omega_{\text{prim}}=0.22$):")
    st.latex(r"\hat{y}_t = \omega_{\text{prim}}\hat{y}_t^{\text{prim}} + (1-\omega_{\text{prim}})\hat{y}_t^{\text{dom}}, \qquad \widehat{res}_t = 0.35\widehat{res}_{t-1} + 0.28\hat{y}_t^{\text{prim}} - 0.20\eta_m\hat{y}_t^{\text{dom}} + \eta_{X,q}\hat{q}_t + 0.18\widehat{tot}_t - 0.10\widehat{embi}_t - 0.22\widehat{fisc}_t + \varepsilon_t^{\text{res}}")

    st.markdown(r"**Escuela 3 — TANK-AR con Agentes Hand-to-Mouth y Devaluación Contractiva** ($N=11, M=9, \lambda \in [0.35, 0.55]$):")
    st.latex(r"\hat{w}_t = \rho_w\hat{w}_{t-1} - \theta_w(\hat{q}_t - 0.30\hat{q}_{t-1}) + \psi_y \hat{y}_t - 0.08\hat{\pi}_t + \varepsilon_t^w, \qquad \hat{c}_t^H = \hat{w}_t + \hat{y}_t")

    st.markdown(r"**Escuela 3B — TANK-2S Multisectorial (`TANK_MS`, VAB Transable + No Transable)** ($N=13, M=12, K=11, \omega_{\text{prim}}=0.22$):")
    st.latex(r"\hat{y}_t = (1-\omega_{\text{prim}})\hat{y}_t^{\text{dom}} + \omega_{\text{prim}}\hat{y}_t^{\text{prim}} + g_{\text{pot},t}, \qquad \hat{y}_t^{\text{prim}} = \rho_{\text{prim}}\hat{y}_{t-1}^{\text{prim}} + \theta_{\text{tot,prim}}\widehat{tot}_t + 0.12\hat{q}_{t-1} + \varepsilon_t^{\text{agro}}")
    st.latex(r"\hat{y}_t^{\text{dom}} = \alpha_{y,\text{lead}}\mathbb{E}_t[\hat{y}_{t+1}^{\text{dom}}] + \alpha_{y,\text{lag}}\hat{y}_{t-1}^{\text{dom}} + \alpha_{w,\text{HtM}}\hat{w}_t - \alpha_r\hat{r}_t + \alpha_{\text{fisc}}\widehat{fisc}_t + \varepsilon_t^y")

    st.markdown(r"**Escuela 3C — TANK-3S 3 Sectores + 5 Bloques IPC + Stock-Flujo (`TANK_3S`, Servicios + Industria + Primario + Bienes/Servicios/Núcleo/Regulados + Deuda/RIN)** ($N=20, M=19, K=14$):")
    st.latex(r"\hat{y}_t = \omega_{\text{serv}}\hat{y}_t^{\text{serv}} + \omega_{\text{ind}}\hat{y}_t^{\text{ind}} + \omega_{\text{prim}}\hat{y}_t^{\text{prim}} + g_{\text{pot},t} \qquad (0.63 + 0.15 + 0.22 = 1)")
    st.latex(r"\hat{y}_t^{\text{ind}} = \alpha_{\text{ind,lead}}\mathbb{E}_t[\hat{y}_{t+1}^{\text{ind}}] + \alpha_{\text{ind,lag}}\hat{y}_{t-1}^{\text{ind}} + \alpha_{w,\text{ind}}\hat{w}_t - \alpha_{r,\text{ind}}\hat{r}_t - \theta_{q,\text{ind}}\hat{q}_t + \eta_{\text{ind},q}\hat{q}_{t-1} + \varepsilon_t^{\text{ind}}")
    st.latex(r"\hat{\pi}_t^{\text{core}} = (1-\omega_{\text{cpi,t}})\hat{\pi}_t^{\text{nt}} + \omega_{\text{cpi,t}}\hat{\pi}_t^{\text{t}}, \qquad \hat{\pi}_t = 0.80\hat{\pi}_t^{\text{core}} + 0.20\hat{\pi}_t^{\text{reg}}")
    st.latex(r"\hat{d}_t = 0.78\hat{d}_{t-1} + 0.95\widehat{fisc}_t + 0.35\hat{q}_t + 0.12\hat{r}_t - 0.30\hat{y}_t + \varepsilon_t^d, \qquad \widehat{rin}_t = 0.78\widehat{rin}_{t-1} + 0.35\widehat{res}_t")

    st.markdown(r"**Escuela 4 — HANK-LITE-AR Liquidez en Pesos y Portafolio Bimonetario** ($N=13, M=9$):")
    st.latex(r"\hat{\pi}_t^{\text{core}} = \beta_{\text{lead}}\mathbb{E}_t[\hat{\pi}_{t+1}^{\text{core}}] + \omega_b\hat{\pi}_{t-1}^{\text{core}} + \gamma_{\text{gap}}\hat{y}_t + \gamma_{e,\text{eff}}(\hat{q}_t - 0.28\hat{q}_{t-1}) + \kappa_{b,\text{eff}}\Delta\hat{b}_t + \varepsilon_t^\pi")

    st.markdown(r"**Escuela 5 — PK-SFC-AR Puja Distributiva con Histéresis y Restricción Externa** ($N=11, M=10, \omega_b \ge 0.45$):")
    st.latex(r"\hat{w}_t = \rho_w\hat{w}_{t-1} + (1-\rho_w)(\psi_y\hat{y}_t - \Omega_q\hat{q}_t) - \theta_w(\hat{q}_t - 0.22\hat{q}_{t-1}) - 0.10\hat{\pi}_t + \varepsilon_t^w, \qquad \widehat{res}_t = 0.35\widehat{res}_{t-1} - 0.20\eta_m\hat{y}_t + \eta_{X,q}\hat{q}_t + 0.18\widehat{tot}_t - 0.08\widehat{embi}_t - 0.16\widehat{fisc}_t + \varepsilon_t^{\text{res}}")
