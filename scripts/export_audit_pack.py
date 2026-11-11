r"""
Exportador Maestro de Auditoría Cuantitativa Integral — PAMPA-MacroLab v3.0.

Genera un único libro Excel estructurado (`data/audit_macro_pampa.xlsx`) con 6 hojas:
  1. `Resumen_Metricas_Backtest`: Ranking empírico (2020Q1–2026Q3), RMSE y U de Theil
     global y desagregado por las 6 variables macroeconómicas clave para las 5 escuelas.
  2. `Series_Backtest_Historico`: Serie observada vs. predicciones simuladas por escuela
     para cada trimestre (2020Q1–2026Q3) y cada variable clave.
  3. `IRF_Shock_Cambiario`: Respuestas a 16 trimestres ante salto cambiario oficial (+10%).
  4. `IRF_Shock_Tasa`: Respuestas a 16 trimestres ante suba de tasa de política (+500 pb).
  5. `IRF_Shock_Gasto`: Respuestas a 16 trimestres ante expansión de gasto público (+1.5% PIB).
  6. `Proyecciones_2026_2028`: Sendero base trimestral (2026Q4–2028Q4) de las 5 escuelas
     y Consenso BMA para las 6 variables clave.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.backtest import BacktestEngine
from core.catalog import DEFAULT_PARAMS, KEY_OUTPUT_SPECS, STEADY_STATE_DEFAULTS
from core.diagnostics import _calibrated_shock_size, check_stability
from core.forecasting import run_comparative_forecasts
from core.scenarios import SCENARIOS_2026Q4_2028Q4
from core.solver import compute_irf
from core.tournament import run_school_tournament
from data.dataset_loader import load_or_create_master_dataset
from models import build_five_schools

AUDIT_SHEET_NAMES: List[str] = [
    "Resumen_Metricas_Backtest",
    "Series_Backtest_Historico",
    "IRF_Shock_Cambiario",
    "IRF_Shock_Tasa",
    "IRF_Shock_Gasto",
    "Proyecciones_2026_2028",
]

SCHOOL_COL_MAP: Dict[str, str] = {
    "QPM_AR": "QPM",
    "SOE_MULTI": "SOE",
    "TANK_AR": "TANK",
    "HANK_LITE": "HANK-Lite",
    "PK_SFC": "PK-SFC",
}

VAR_SHORT_AUDIT: Dict[str, Dict[str, str]] = {
    "y_growth": {"name": "PIB", "col_tag": "PIB", "obs_col": "pib_total", "unit": "%"},
    "pi_anual": {"name": "Inflación", "col_tag": "Inflacion", "obs_col": "ipc_total", "unit": "%"},
    "rer": {"name": "TCR", "col_tag": "TCR", "obs_col": "tcr", "unit": "% / Índ."},
    "w_real": {"name": "Salario Real", "col_tag": "Salario_Real", "obs_col": "salario_real", "unit": "%"},
    "brecha": {"name": "Brecha", "col_tag": "Brecha", "obs_col": "brecha_ccl", "unit": "pp"},
    "delta_nfa": {"name": "Reservas", "col_tag": "Reservas", "obs_col": "reservas_netas_var", "unit": "USD MM"},
}


def _build_irf_sheet_df(
    schools: List[Any],
    eff_params_by_school: Dict[str, Dict[str, float]],
    steady_state: Dict[str, float],
    shock_name: str,
    target_state: str,
    target_impact: float,
    shock_title: str,
    horizon: int = 16,
) -> pd.DataFrame:
    """Construye una tabla auditable (horizon * 6 filas) para un shock estructural estandarizado."""
    irf_by_school: Dict[str, Dict[str, np.ndarray]] = {}
    for mdl in schools:
        p_m = eff_params_by_school[mdl.code]
        sol = mdl.solve(p_m)
        if not sol.get("solved", False):
            irf_by_school[mdl.code] = {sp["key"]: np.full(horizon, np.nan) for sp in KEY_OUTPUT_SPECS}
            continue
        s_size = _calibrated_shock_size(mdl, sol, shock_name, target_state, target_impact)
        irf_states = compute_irf(sol, mdl.shock_index(shock_name), s_size, horizon=horizon)
        irf_by_school[mdl.code] = mdl.project_key_outputs(
            irf_states, p_m, steady_state, deviations_only=True
        )

    rows: List[Dict[str, Any]] = []
    for sp in KEY_OUTPUT_SPECS:
        k_code = sp["key"]
        v_meta = VAR_SHORT_AUDIT[k_code]
        for h in range(horizon):
            vals_5 = [float(irf_by_school[mdl.code][k_code][h]) for mdl in schools]
            row_d: Dict[str, Any] = {
                "Horizonte": h + 1,
                "Trimestre_Relativo": f"T+{h + 1}",
                "Shock_Auditado": shock_title,
                "Codigo_Variable": k_code,
                "Variable": v_meta["name"],
                "Unidad": v_meta["unit"],
            }
            for mdl, val_m in zip(schools, vals_5):
                row_d[SCHOOL_COL_MAP[mdl.code]] = round(val_m, 4)
            row_d["Promedio_5_Escuelas"] = round(float(np.nanmean(vals_5)), 4)
            row_d["Dispersion_SD"] = round(float(np.nanstd(vals_5, ddof=0)), 4)
            rows.append(row_d)

    return pd.DataFrame(rows)


def build_audit_dataframes(
    df_hist: Optional[pd.DataFrame] = None,
    base_params: Optional[Dict[str, float]] = None,
    steady_state: Optional[Dict[str, float]] = None,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
    baseline_scenario_key: str = "piloto_automatico",
) -> Dict[str, pd.DataFrame]:
    """
    Ejecuta backtesting (2020Q1–2026Q3), IRFs a 16 trimestres (FX, Tasa, Gasto) y
    proyecciones del sendero base (2026Q4–2028Q4) para las 5 escuelas canónicas,
    devolviendo un diccionario ordenado `{sheet_name: DataFrame}`.
    """
    hist_path = os.path.join(ROOT_DIR, "data", "dataset_maestro_ar.csv")
    df_h = df_hist.copy() if df_hist is not None else load_or_create_master_dataset(hist_path)
    bp = dict(DEFAULT_PARAMS if base_params is None else {**DEFAULT_PARAMS, **base_params})
    ss = dict(STEADY_STATE_DEFAULTS if steady_state is None else {**STEADY_STATE_DEFAULTS, **steady_state})

    schools = build_five_schools()
    eff_params_by_school: Dict[str, Dict[str, float]] = {}
    for mdl in schools:
        raw_p = (school_params or {}).get(mdl.code, bp)
        eff_p = mdl.get_params(raw_p)
        mdl.set_params(eff_p)
        eff_params_by_school[mdl.code] = eff_p

    # ------------------------------------------------------------------
    # 1 & 2. Backtesting Histórico Retrospectivo Condicionado (2020Q1-2026Q3)
    # ------------------------------------------------------------------
    bt_engine = BacktestEngine(
        df_hist=df_h,
        steady_state=ss,
        start_quarter="2020Q1",
        end_quarter="2026Q3",
    )
    bt_res = bt_engine.run(
        models=schools,
        base_params=bp,
        school_params=eff_params_by_school,
    )
    df_bt_rank = bt_res["df_ranking"]
    df_bt_metrics = bt_res["df_metrics"]
    obs_df = bt_res["observed_df"]
    sim_by_school = bt_res["simulated_by_school"]
    quarters_hist = bt_res["quarters"]

    # Hoja 1: Resumen_Metricas_Backtest (5 escuelas en filas, global + 6 variables)
    summary_rows: List[Dict[str, Any]] = []
    mdl_by_code = {m.code: m for m in schools}

    for _, r_rk in df_bt_rank.iterrows():
        m_code = str(r_rk["model_code"])
        mdl = mdl_by_code[m_code]
        stab = check_stability(mdl, eff_params_by_school[m_code])
        sub_m = df_bt_metrics[df_bt_metrics["model_code"] == m_code].set_index("key")
        mean_raw_rmse = float(sub_m["RMSE"].mean()) if not sub_m.empty else np.nan

        row_summary: Dict[str, Any] = {
            "Ranking": str(r_rk["Ranking"]),
            "Escuela": SCHOOL_COL_MAP[m_code],
            "Nombre_Completo": mdl.short_name,
            "Periodo_Evaluado": f"{bt_res['start_quarter']}-{bt_res['end_quarter']}",
            "Semaforo_Global": str(r_rk["Semáforo"]),
            "Indice_Precision_0_100": float(r_rk["Índice Precisión (0-100)"]),
            "RMSE_Global_Medio": round(mean_raw_rmse, 3),
            "RMSE_Norm_Global": float(r_rk["RMSE Normalizado Medio"]),
            "U_Theil_Global": float(r_rk["U de Theil Medio"]),
            "Correlacion_Dinamica_Media": float(r_rk["Correlación Dinámica Media"]),
        }

        for sp in KEY_OUTPUT_SPECS:
            k_code = sp["key"]
            tag = VAR_SHORT_AUDIT[k_code]["col_tag"]
            if k_code in sub_m.index:
                row_summary[f"RMSE_{tag}"] = float(sub_m.loc[k_code, "RMSE"])
                row_summary[f"U_Theil_{tag}"] = float(sub_m.loc[k_code, "U de Theil"])
            else:
                row_summary[f"RMSE_{tag}"] = np.nan
                row_summary[f"U_Theil_{tag}"] = np.nan

        row_summary["Prop_Sesgo_UM"] = float(r_rk["Prop. Sesgo (UM)"])
        row_summary["Prop_Varianza_US"] = float(r_rk["Prop. Varianza (US)"])
        row_summary["Prop_Covarianza_UC"] = float(r_rk["Prop. Covarianza (UC)"])
        row_summary["Radio_Espectral_rho"] = round(float(stab["spectral_radius"]), 4)
        row_summary["Estabilidad_BK_Lyapunov"] = str(stab["semaphore"])
        summary_rows.append(row_summary)

    df_sheet_1 = pd.DataFrame(summary_rows)

    # Hoja 2: Series_Backtest_Historico
    hist_rows: List[Dict[str, Any]] = []
    for sp in KEY_OUTPUT_SPECS:
        k_code = sp["key"]
        v_meta = VAR_SHORT_AUDIT[k_code]
        for q_str in quarters_hist:
            obs_val = float(obs_df.loc[q_str, k_code])
            preds_q = [float(sim_by_school[m.code].loc[q_str, k_code]) for m in schools]
            row_h: Dict[str, Any] = {
                "Fecha": q_str,
                "Codigo_Variable": k_code,
                "Variable": v_meta["name"],
                "Unidad": v_meta["unit"],
                "Valor_Observado_Real": round(obs_val, 4),
            }
            for mdl, p_val in zip(schools, preds_q):
                row_h[SCHOOL_COL_MAP[mdl.code]] = round(p_val, 4)
            row_h["Consenso_Equiponderado"] = round(float(np.nanmean(preds_q)), 4)
            hist_rows.append(row_h)

    df_sheet_2 = pd.DataFrame(hist_rows)

    # ------------------------------------------------------------------
    # 3, 4 & 5. IRFs Estandarizadas a 16 Trimestres
    # ------------------------------------------------------------------
    df_sheet_3 = _build_irf_sheet_df(
        schools=schools,
        eff_params_by_school=eff_params_by_school,
        steady_state=ss,
        shock_name="eps_q",
        target_state="q_gap",
        target_impact=10.0,
        shock_title="Shock Cambiario Oficial (+10% TCR)",
        horizon=16,
    )

    df_sheet_4 = _build_irf_sheet_df(
        schools=schools,
        eff_params_by_school=eff_params_by_school,
        steady_state=ss,
        shock_name="eps_i",
        target_state="i_nom",
        target_impact=5.0,
        shock_title="Shock Tasa de Política Monetaria (+500 pb)",
        horizon=16,
    )

    df_sheet_5 = _build_irf_sheet_df(
        schools=schools,
        eff_params_by_school=eff_params_by_school,
        steady_state=ss,
        shock_name="eps_fisc",
        target_state="fisc",
        target_impact=1.5,
        shock_title="Shock Gasto Público Primario (+1.5% PIB)",
        horizon=16,
    )

    # ------------------------------------------------------------------
    # 6. Proyecciones Sendero Base Trimestral 2026Q4 - 2028Q4 (H = 9)
    # ------------------------------------------------------------------
    scen_obj = SCENARIOS_2026Q4_2028Q4.get(
        baseline_scenario_key, SCENARIOS_2026Q4_2028Q4["piloto_automatico"]
    )
    tn_ref = run_school_tournament(
        models=schools,
        df_full=df_h,
        params=bp,
        steady_state=ss,
        cutoff_quarter="2024Q1",
        school_params=eff_params_by_school,
    )
    comp_fc = run_comparative_forecasts(
        models=schools,
        df_hist=df_h,
        base_params=bp,
        steady_state=ss,
        scenario=scen_obj,
        horizon=9,
        model_weights=tn_ref.get("global_weights"),
        school_params=eff_params_by_school,
    )

    fut_quarters = comp_fc["future_quarters"]
    last_anchor_row = df_h.iloc[-1]
    cons_df = comp_fc["consensus_mean"]

    proj_rows: List[Dict[str, Any]] = []
    for sp in KEY_OUTPUT_SPECS:
        k_code = sp["key"]
        v_meta = VAR_SHORT_AUDIT[k_code]
        obs_col = v_meta["obs_col"]
        valid_series = df_h[obs_col].dropna()
        anchor_val = float(valid_series.iloc[-1]) if not valid_series.empty else float(ss.get(obs_col, 0.0))

        for fq in fut_quarters:
            vals_fq = [
                float(comp_fc["schools"][m.code]["forecast"]["df_mean_all"].loc[fq, obs_col])
                for m in schools
            ]
            row_p: Dict[str, Any] = {
                "Fecha": fq,
                "Escenario_Base": scen_obj.short_title,
                "Codigo_Variable": k_code,
                "Variable": v_meta["name"],
                "Unidad": v_meta["unit"],
                f"Ancla_{comp_fc['last_quarter']}": round(anchor_val, 4),
            }
            for mdl, v_f in zip(schools, vals_fq):
                row_p[SCHOOL_COL_MAP[mdl.code]] = round(v_f, 4)
            row_p["Consenso_BMA"] = (
                round(float(cons_df.loc[fq, obs_col]), 4)
                if cons_df is not None
                else round(float(np.nanmean(vals_fq)), 4)
            )
            row_p["Dispersion_SD"] = round(float(np.nanstd(vals_fq, ddof=0)), 4)
            proj_rows.append(row_p)

    df_sheet_6 = pd.DataFrame(proj_rows)

    return {
        "Resumen_Metricas_Backtest": df_sheet_1,
        "Series_Backtest_Historico": df_sheet_2,
        "IRF_Shock_Cambiario": df_sheet_3,
        "IRF_Shock_Tasa": df_sheet_4,
        "IRF_Shock_Gasto": df_sheet_5,
        "Proyecciones_2026_2028": df_sheet_6,
    }


def _format_audit_workbook(writer: pd.ExcelWriter) -> None:
    """Aplica formato institucional legible a las 6 hojas del libro Excel."""
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="0F172A")
    thin_side = Side(border_style="thin", color="E2E8F0")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    for ws in writer.book.worksheets:
        ws.freeze_panes = "A2"
        if ws.max_row >= 1 and ws.max_column >= 1:
            ws.auto_filter.ref = ws.dimensions

        for col_idx in range(1, ws.max_column + 1):
            cell_h = ws.cell(row=1, column=col_idx)
            cell_h.fill = header_fill
            cell_h.font = header_font
            cell_h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        ws.row_dimensions[1].height = 26

        for row_idx in range(2, ws.max_row + 1):
            use_zebra = (row_idx % 2) == 0
            for col_idx in range(1, ws.max_column + 1):
                c = ws.cell(row=row_idx, column=col_idx)
                c.font = body_font
                c.border = cell_border
                if use_zebra:
                    c.fill = zebra_fill
                if isinstance(c.value, float):
                    col_header = str(ws.cell(row=1, column=col_idx).value or "")
                    if "Theil" in col_header or "Radio_Espectral" in col_header:
                        c.number_format = "0.0000"
                    elif "Prop_" in col_header or "Correlacion" in col_header or "RMSE_Norm" in col_header:
                        c.number_format = "0.000"
                    else:
                        c.number_format = "0.00"

        for col_idx in range(1, ws.max_column + 1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                len(str(ws.cell(row=r_i, column=col_idx).value or ""))
                for r_i in range(1, min(ws.max_row + 1, 120))
            )
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 34)


def generate_audit_excel_bytes(
    df_hist: Optional[pd.DataFrame] = None,
    base_params: Optional[Dict[str, float]] = None,
    steady_state: Optional[Dict[str, float]] = None,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
    baseline_scenario_key: str = "piloto_automatico",
) -> bytes:
    """Genera en memoria el archivo Excel completo de auditoría cuantitativa y retorna sus bytes."""
    sheets_map = build_audit_dataframes(
        df_hist=df_hist,
        base_params=base_params,
        steady_state=steady_state,
        school_params=school_params,
        baseline_scenario_key=baseline_scenario_key,
    )
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for sheet_name in AUDIT_SHEET_NAMES:
            sheets_map[sheet_name].to_excel(writer, sheet_name=sheet_name, index=False)
        _format_audit_workbook(writer)
    return buf.getvalue()


def generate_audit_excel(
    filepath: str | os.PathLike[str] = "data/audit_macro_pampa.xlsx",
    df_hist: Optional[pd.DataFrame] = None,
    base_params: Optional[Dict[str, float]] = None,
    steady_state: Optional[Dict[str, float]] = None,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
    baseline_scenario_key: str = "piloto_automatico",
) -> str:
    """
    Ejecuta la auditoría integral de las 5 escuelas macroeconómicas y persiste el
    archivo Excel estructurado en `filepath` (por defecto `data/audit_macro_pampa.xlsx`).
    """
    out_path = Path(filepath)
    if not out_path.is_absolute():
        out_path = Path(ROOT_DIR) / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    excel_bytes = generate_audit_excel_bytes(
        df_hist=df_hist,
        base_params=base_params,
        steady_state=steady_state,
        school_params=school_params,
        baseline_scenario_key=baseline_scenario_key,
    )
    out_path.write_bytes(excel_bytes)
    return str(out_path)


if __name__ == "__main__":
    saved_file = generate_audit_excel("data/audit_macro_pampa.xlsx")
    xls_check = pd.ExcelFile(saved_file)
    print(f"✅ Pack de Auditoría Cuantitativa generado en: {saved_file}")
    for s_name in xls_check.sheet_names:
        df_s = pd.read_excel(xls_check, sheet_name=s_name)
        print(f"   • {s_name:28s}: {df_s.shape[0]:3d} filas × {df_s.shape[1]:2d} columnas")
