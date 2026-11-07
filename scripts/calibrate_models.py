#!/usr/bin/env python3
"""
Motor de Optimización Paramétrica Supervisada (2024Q1–2026Q3) para PAMPA-MacroLab v3.0.

Calibra secuencialmente las 5 escuelas macroeconómicas contra el régimen vigente
(2024Q1–2026Q3, 11 trimestres) mediante `scipy.optimize.minimize` (L-BFGS-B) sujeto a:
1. Cotas empíricas estrictas documentadas en `docs/theory/00_calibration_priors_argentina.md`.
2. Barrera espectral estricta: rho(P) < 0.85 y determinancia Blanchard-Kahn / Lyapunov.
3. Coherencia teórica ante shock cambiario (eps_q > 0): w_real <= 0 y pi_anual >= 0.

Salidas:
- `workspace_dsge_ar/calibrated_regime_2026.json`
- `docs/calibration_report.md`
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.optimize import minimize

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core import (
    BacktestEngine,
    DEFAULT_PARAMS,
    KEY_OUTPUT_SPECS,
    STEADY_STATE_DEFAULTS,
    check_stability,
    compute_irf,
    resolve_structural_params,
    run_stress_tests,
)
from data import load_or_create_master_dataset
from models import FIVE_SCHOOLS_LIST, MODEL_REGISTRY_V3

# Pesos de la función de pérdida cuadrática ponderada (TAREA 2)
LOSS_WEIGHTS: Dict[str, float] = {
    "pi_anual": 1.5,
    "w_real": 1.4,
    "y_growth": 1.2,
    "delta_nfa": 1.2,
    "brecha": 1.0,
}

# Especificación de cotas admisibles por escuela según `docs/theory/00_calibration_priors_argentina.md`
SCHOOL_CALIBRATION_BOUNDS: Dict[str, List[Tuple[str, float, float]]] = {
    "QPM_AR": [
        ("rho_w", 0.55, 0.72),
        ("alpha_w", 0.22, 0.32),
        ("beta_lag", 0.45, 0.65),
        ("kappa_q", 0.28, 0.40),
        ("elas_imp_y", 1.90, 3.00),
        ("chi_costo", 0.035, 0.075),
        ("beta_ccl", 0.65, 0.85),
        ("rho_i", 0.68, 0.78),
        ("phi_pi", 1.03, 1.15),
    ],
    "SOE_MULTI": [
        ("rho_w", 0.55, 0.72),
        ("alpha_w", 0.22, 0.32),
        ("beta_lag", 0.45, 0.65),
        ("kappa_q", 0.28, 0.40),
        ("elas_imp_y", 1.90, 3.00),
        ("chi_costo", 0.035, 0.075),
        ("omega_prim", 0.18, 0.28),
        ("beta_ccl", 0.65, 0.85),
        ("rho_i", 0.68, 0.78),
        ("phi_pi", 1.03, 1.15),
    ],
    "TANK_AR": [
        ("lambda_htm", 0.35, 0.50),
        ("rho_w", 0.55, 0.72),
        ("alpha_w", 0.22, 0.32),
        ("theta_calvo", 0.35, 0.50),
        ("omega_index", 0.45, 0.65),
        ("kappa_q", 0.28, 0.40),
        ("elas_imp_y", 1.90, 3.00),
        ("chi_costo", 0.035, 0.075),
        ("beta_ccl", 0.65, 0.85),
        ("rho_i", 0.68, 0.78),
        ("phi_pi", 1.03, 1.15),
    ],
    "HANK_LITE": [
        ("rho_w", 0.55, 0.72),
        ("alpha_w", 0.22, 0.32),
        ("beta_lag", 0.45, 0.65),
        ("kappa_q", 0.28, 0.40),
        ("elas_imp_y", 1.90, 3.00),
        ("chi_costo", 0.035, 0.075),
        ("beta_ccl", 0.65, 0.85),
        ("rho_i", 0.68, 0.78),
        ("phi_pi", 1.03, 1.15),
    ],
    "PK_SFC": [
        ("rho_w", 0.55, 0.72),
        ("alpha_w_pk", 0.22, 0.32),
        ("psi_1", 0.45, 0.65),
        ("psi_2", 0.28, 0.40),
        ("elas_imp_y", 1.90, 3.00),
        ("chi_costo", 0.035, 0.075),
        ("beta_ccl", 0.65, 0.85),
        ("rho_i", 0.68, 0.78),
    ],
}


def compute_weighted_loss_and_metrics(
    bt_engine: BacktestEngine,
    obs_df,
    obs_vars: Dict[str, float],
    model,
    p_cand: Dict[str, float],
) -> Dict[str, Any]:
    """
    Evalúa la función de pérdida cuadrática ponderada en 2024Q1–2026Q3 más las
    penalizaciones duras de estabilidad (rho < 0.85, BK/Lyapunov) y signos ante eps_q > 0.
    """
    sol = model.solve(p_cand, compute_moments=True)
    stab = check_stability(model, p_cand)

    penalty = 0.0
    if (not sol.get("solved", False)) or (not stab["bk_satisfied"]) or (not stab["lyapunov_satisfied"]):
        return {
            "loss": 50000.0,
            "data_loss": 50000.0,
            "penalty": 50000.0,
            "rho": float(stab.get("spectral_radius", 9.99)),
            "bk_ok": False,
            "fx_signs_ok": False,
            "rmses": {spec["key"]: np.nan for spec in KEY_OUTPUT_SPECS},
            "mean_rmse": np.nan,
            "weighted_rmse": np.nan,
        }

    rho = float(stab["spectral_radius"])
    if rho >= 0.85:
        penalty += 5000.0 * ((rho - 0.85) ** 2)

    # Restricción dura ante shock cambiario positivo (eps_q = +10%): w_real <= 0 y pi_anual >= 0
    irf_fx = compute_irf(sol, model.shock_index("eps_q"), 10.0, 16)
    key_fx = model.project_key_outputs(irf_fx, p_cand, STEADY_STATE_DEFAULTS, deviations_only=True)
    w_max = float(np.max(key_fx["w_real"]))
    pi_min = float(np.min(key_fx["pi_anual"]))
    fx_signs_ok = (w_max <= 0.0) and (pi_min >= 0.0)
    if not fx_signs_ok:
        penalty += 10000.0

    # Verificar preservación de los 3 stress-tests canónicos
    stress = run_stress_tests(model, p_cand, STEADY_STATE_DEFAULTS, horizon=8)
    if not stress["all_passed"]:
        penalty += 10000.0

    sim_df, ok = bt_engine.simulate_school(model, p_cand)
    if not ok or sim_df.isna().any().any():
        return {
            "loss": 50000.0,
            "data_loss": 50000.0,
            "penalty": 50000.0,
            "rho": rho,
            "bk_ok": False,
            "fx_signs_ok": fx_signs_ok,
            "rmses": {spec["key"]: np.nan for spec in KEY_OUTPUT_SPECS},
            "mean_rmse": np.nan,
            "weighted_rmse": np.nan,
        }

    data_loss = 0.0
    rmses: Dict[str, float] = {}
    for spec in KEY_OUTPUT_SPECS:
        k = spec["key"]
        err = obs_df[k].to_numpy(dtype=float) - sim_df[k].to_numpy(dtype=float)
        mse_k = float(np.mean(err ** 2))
        rmses[k] = float(np.sqrt(mse_k))
        if k in LOSS_WEIGHTS:
            data_loss += LOSS_WEIGHTS[k] * (mse_k / max(obs_vars[k], 1e-6))

    mean_rmse = float(np.mean(list(rmses.values())))
    w_sum = sum(LOSS_WEIGHTS.values())
    weighted_rmse = float(
        sum(LOSS_WEIGHTS[k] * rmses[k] for k in LOSS_WEIGHTS) / w_sum
    )

    return {
        "loss": float(data_loss + penalty),
        "data_loss": float(data_loss),
        "penalty": float(penalty),
        "rho": rho,
        "bk_ok": True,
        "fx_signs_ok": fx_signs_ok,
        "rmses": rmses,
        "mean_rmse": mean_rmse,
        "weighted_rmse": weighted_rmse,
    }


def calibrate_all_schools(
    dataset_path: str = os.path.join(ROOT_DIR, "data", "dataset_maestro_ar.csv"),
    json_out_path: str = os.path.join(ROOT_DIR, "workspace_dsge_ar", "calibrated_regime_2026.json"),
    report_out_path: str = os.path.join(ROOT_DIR, "docs", "calibration_report.md"),
    start_quarter: str = "2024Q1",
    end_quarter: str = "2026Q3",
) -> Dict[str, Any]:
    """
    Ejecuta la optimización supervisada L-BFGS-B para las 5 escuelas en la ventana
    `2024Q1–2026Q3`, guarda el JSON de calibración y genera el reporte comparativo Markdown.
    """
    df_master = load_or_create_master_dataset(dataset_path)
    bt_engine = BacktestEngine(
        df_master,
        steady_state=STEADY_STATE_DEFAULTS,
        start_quarter=start_quarter,
        end_quarter=end_quarter,
    )
    obs_df = bt_engine.build_observed_key_dataframe()
    obs_vars = {
        col: float(max(np.var(obs_df[col].to_numpy(dtype=float), ddof=0), 1e-6))
        for col in obs_df.columns
    }

    calibrated_school_params: Dict[str, Dict[str, float]] = {}
    summary_by_school: Dict[str, Dict[str, Any]] = {}

    for school in FIVE_SCHOOLS_LIST:
        s_code = school.code
        school.reset_params()
        base_p = resolve_structural_params(DEFAULT_PARAMS, paradigm=school.paradigm)
        eval_before = compute_weighted_loss_and_metrics(bt_engine, obs_df, obs_vars, school, base_p)

        spec_bounds = SCHOOL_CALIBRATION_BOUNDS[s_code]
        param_names = [b[0] for b in spec_bounds]
        bounds = [(float(b[1]), float(b[2])) for b in spec_bounds]

        # Multi-start supervisado dentro del hipercubo admisible para evitar mínimos planos locales
        mid_init = np.array([0.5 * (lo + hi) for lo, hi in bounds], dtype=float)
        low_inertia_init = np.array(
            [
                lo + 0.18 * (hi - lo)
                if name in ("rho_w", "beta_lag", "omega_index", "psi_1", "theta_calvo", "chi_costo", "rho_i")
                else lo + 0.78 * (hi - lo)
                for (name, lo, hi) in spec_bounds
            ],
            dtype=float,
        )
        clipped_base_init = np.array(
            [float(np.clip(base_p.get(name, 0.5 * (lo + hi)), lo, hi)) for (name, lo, hi) in spec_bounds],
            dtype=float,
        )

        def _objective(x_vec: np.ndarray) -> float:
            p_try = dict(base_p)
            for p_name, val in zip(param_names, x_vec):
                p_try[p_name] = float(val)
            p_try = resolve_structural_params(p_try, paradigm=school.paradigm)
            res_eval = compute_weighted_loss_and_metrics(bt_engine, obs_df, obs_vars, school, p_try)
            return float(res_eval["loss"])

        best_x = mid_init.copy()
        best_fun = float("inf")
        best_nit = 0

        for x0 in (low_inertia_init, mid_init, clipped_base_init):
            opt_res = minimize(
                _objective,
                x0=x0,
                method="L-BFGS-B",
                bounds=bounds,
                options={"eps": 1e-3, "ftol": 1e-9, "gtol": 1e-6, "maxiter": 80},
            )
            if float(opt_res.fun) < best_fun:
                best_fun = float(opt_res.fun)
                best_x = np.array(opt_res.x, dtype=float)
                best_nit = int(getattr(opt_res, "nit", 0))

        opt_p = dict(base_p)
        calibrated_subset: Dict[str, float] = {}
        for (p_name, lo, hi), val in zip(spec_bounds, best_x):
            v_clean = round(float(np.clip(val, lo, hi)), 5)
            opt_p[p_name] = v_clean
            calibrated_subset[p_name] = v_clean
        opt_p = resolve_structural_params(opt_p, paradigm=school.paradigm)

        eval_after = compute_weighted_loss_and_metrics(bt_engine, obs_df, obs_vars, school, opt_p)

        # Validaciones duras post-optimización
        if eval_after["rho"] >= 0.85 or not eval_after["bk_ok"] or not eval_after["fx_signs_ok"]:
            raise RuntimeError(
                f"La calibración de {s_code} violó restricciones duras: "
                f"rho={eval_after['rho']:.4f}, bk={eval_after['bk_ok']}, fx={eval_after['fx_signs_ok']}"
            )

        rmse_before = float(eval_before["mean_rmse"])
        rmse_after = float(eval_after["mean_rmse"])
        rmse_red_pct = 100.0 * (rmse_before - rmse_after) / max(rmse_before, 1e-8)

        w_rmse_before = float(eval_before["weighted_rmse"])
        w_rmse_after = float(eval_after["weighted_rmse"])
        w_rmse_red_pct = 100.0 * (w_rmse_before - w_rmse_after) / max(w_rmse_before, 1e-8)

        # Contribución acumulada paso a paso de cada parámetro para auditoría granular
        param_rows: List[Dict[str, Any]] = []
        p_step = dict(base_p)
        prev_rmse_step = rmse_before
        for p_name, lo, hi in spec_bounds:
            val_prev = float(base_p.get(p_name, DEFAULT_PARAMS.get(p_name, 0.0)))
            val_cal = float(calibrated_subset[p_name])
            p_step[p_name] = val_cal
            p_step_res = resolve_structural_params(p_step, paradigm=school.paradigm)
            ev_step = compute_weighted_loss_and_metrics(bt_engine, obs_df, obs_vars, school, p_step_res)
            step_rmse = float(ev_step["mean_rmse"])
            cum_red_pct = 100.0 * (rmse_before - step_rmse) / max(rmse_before, 1e-8)
            marg_red_pct = 100.0 * (prev_rmse_step - step_rmse) / max(rmse_before, 1e-8)
            prev_rmse_step = step_rmse
            param_rows.append(
                {
                    "parameter": p_name,
                    "before": round(val_prev, 4),
                    "calibrated": round(val_cal, 4),
                    "min_bound": round(float(lo), 4),
                    "max_bound": round(float(hi), 4),
                    "marginal_rmse_reduction_pct": round(float(marg_red_pct), 2),
                    "cumulative_rmse_reduction_pct": round(float(cum_red_pct), 2),
                    "school_rmse_reduction_pct": round(float(rmse_red_pct), 2),
                    "rho_final": round(float(eval_after["rho"]), 4),
                }
            )

        calibrated_school_params[s_code] = opt_p
        summary_by_school[s_code] = {
            "school_code": s_code,
            "school_name": school.short_name,
            "iterations": best_nit,
            "rho_before": round(float(eval_before["rho"]), 4),
            "rho_after": round(float(eval_after["rho"]), 4),
            "bk_lyapunov_stable": bool(eval_after["bk_ok"]),
            "fx_signs_valid": bool(eval_after["fx_signs_ok"]),
            "loss_before": round(float(eval_before["loss"]), 4),
            "loss_after": round(float(eval_after["loss"]), 4),
            "rmse_before": round(rmse_before, 4),
            "rmse_after": round(rmse_after, 4),
            "rmse_reduction_pct": round(float(rmse_red_pct), 2),
            "weighted_rmse_before": round(w_rmse_before, 4),
            "weighted_rmse_after": round(w_rmse_after, 4),
            "weighted_rmse_reduction_pct": round(float(w_rmse_red_pct), 2),
            "per_variable_rmse_before": {k: round(v, 4) for k, v in eval_before["rmses"].items()},
            "per_variable_rmse_after": {k: round(v, 4) for k, v in eval_after["rmses"].items()},
            "calibrated_subset": calibrated_subset,
            "parameter_table": param_rows,
        }

    # Sincronizar satélites auxiliares (CRAWL_CEPO / FTPL_AR) con QPM_AR calibrado
    for aux_code in ("CRAWL_CEPO", "FTPL_AR"):
        if aux_code in MODEL_REGISTRY_V3:
            calibrated_school_params[aux_code] = resolve_structural_params(
                calibrated_school_params["QPM_AR"],
                paradigm=MODEL_REGISTRY_V3[aux_code].paradigm,
            )

    mean_rmse_reduction_pct = float(
        np.mean([summary_by_school[m.code]["rmse_reduction_pct"] for m in FIVE_SCHOOLS_LIST])
    )
    mean_weighted_rmse_reduction_pct = float(
        np.mean([summary_by_school[m.code]["weighted_rmse_reduction_pct"] for m in FIVE_SCHOOLS_LIST])
    )
    max_rho_after = float(
        max(summary_by_school[m.code]["rho_after"] for m in FIVE_SCHOOLS_LIST)
    )

    payload: Dict[str, Any] = {
        "suite": "PAMPA-MacroLab v3.0",
        "calibration_method": "scipy.optimize.minimize (L-BFGS-B) con Priors Acotados y Barrera Espectral",
        "regime_window": f"{bt_engine.start_quarter}-{bt_engine.end_quarter}",
        "n_quarters": len(bt_engine.quarters),
        "quarters": bt_engine.quarters,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "max_spectral_radius_bound": 0.85,
        "max_spectral_radius_achieved": round(max_rho_after, 4),
        "mean_rmse_reduction_pct": round(mean_rmse_reduction_pct, 2),
        "mean_weighted_rmse_reduction_pct": round(mean_weighted_rmse_reduction_pct, 2),
        "loss_weights": LOSS_WEIGHTS,
        "global_params": calibrated_school_params["QPM_AR"],
        "steady_state": STEADY_STATE_DEFAULTS,
        "school_params": calibrated_school_params,
        "summary_by_school": summary_by_school,
    }

    os.makedirs(os.path.dirname(os.path.abspath(json_out_path)), exist_ok=True)
    with open(json_out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    _write_markdown_report(payload, report_out_path)
    return payload


def _write_markdown_report(payload: Dict[str, Any], report_out_path: str) -> None:
    """Genera el reporte comparativo formal `docs/calibration_report.md`."""
    os.makedirs(os.path.dirname(os.path.abspath(report_out_path)), exist_ok=True)
    lines: List[str] = [
        "# Reporte de Calibración Supervisada por Algoritmo (Régimen 2024Q1–2026Q3)",
        "",
        f"- **Suite:** `{payload['suite']}`",
        f"- **Algoritmo:** `{payload['calibration_method']}`",
        f"- **Ventana Muestral del Régimen Vigente:** `{payload['regime_window']}` ($T = {payload['n_quarters']}$ trimestres)",
        f"- **Cota Espectral Estricta Impuesta:** $\\rho(P) < {payload['max_spectral_radius_bound']:.2f}$ "
        f"(máximo alcanzado: $\\rho = {payload['max_spectral_radius_achieved']:.4f}$)",
        f"- **Reducción Media de RMSE en las 5 Escuelas:** **{payload['mean_rmse_reduction_pct']:.2f}%** "
        f"(RMSE ponderado: **{payload['mean_weighted_rmse_reduction_pct']:.2f}%**)",
        "- **Respaldo de Cotas y Priors:** `docs/theory/00_calibration_priors_argentina.md`",
        "- **Archivo Persistido:** `workspace_dsge_ar/calibrated_regime_2026.json`",
        "",
        "---",
        "",
        "## 1. Resumen Ejecutivo Multi-Escuela (2024Q1–2026Q3)",
        "",
        "| Escuela | RMSE Medio Anterior | RMSE Medio Calibrado | Reducción RMSE (%) | Loss Ponderada (Antes → Después) | $\\rho$ Anterior | $\\rho$ Final ($< 0.85$) | Estabilidad BK / Signos FX |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for m in FIVE_SCHOOLS_LIST:
        s = payload["summary_by_school"][m.code]
        badge = "🟢 ESTABLE / OK" if (s["bk_lyapunov_stable"] and s["fx_signs_valid"] and s["rho_after"] < 0.85) else "🔴 REVISAR"
        lines.append(
            f"| **{s['school_name']}** (`{m.code}`) | `{s['rmse_before']:.4f}` | `{s['rmse_after']:.4f}` | "
            f"**{s['rmse_reduction_pct']:.2f}%** | `{s['loss_before']:.3f} → {s['loss_after']:.3f}` | "
            f"`{s['rho_before']:.4f}` | `{s['rho_after']:.4f}` | {badge} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Desglose de RMSE por Variable Clave (Antes → Después)",
            "",
            "| Escuela | PIB (`y_growth`) | Inflación (`pi_anual`) | TCR (`rer`) | Salario Real (`w_real`) | Brecha CCL (`brecha`) | Reservas (`delta_nfa`) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for m in FIVE_SCHOOLS_LIST:
        s = payload["summary_by_school"][m.code]
        rb = s["per_variable_rmse_before"]
        ra = s["per_variable_rmse_after"]
        lines.append(
            f"| **{m.code}** | `{rb['y_growth']:.2f} → {ra['y_growth']:.2f}` | "
            f"`{rb['pi_anual']:.2f} → {ra['pi_anual']:.2f}` | "
            f"`{rb['rer']:.2f} → {ra['rer']:.2f}` | "
            f"`{rb['w_real']:.2f} → {ra['w_real']:.2f}` | "
            f"`{rb['brecha']:.2f} → {ra['brecha']:.2f}` | "
            f"`{rb['delta_nfa']:.2f} → {ra['delta_nfa']:.2f}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Tablas Comparativas de Parámetros por Escuela",
            "",
        ]
    )

    for m in FIVE_SCHOOLS_LIST:
        s = payload["summary_by_school"][m.code]
        lines.extend(
            [
                f"### {s['school_name']} (`{m.code}`)",
                f"- **Reducción total de RMSE medio (2024Q1–2026Q3):** **{s['rmse_reduction_pct']:.2f}%** "
                f"(`{s['rmse_before']:.4f}` → `{s['rmse_after']:.4f}`)",
                f"- **Radio espectral final:** $\\rho(P) = {s['rho_after']:.4f} < 0.85$ (anterior: `{s['rho_before']:.4f}`)",
                "",
                "| Parámetro | Valor Anterior | Valor Calibrado | Cota Mín | Cota Máx | Reducción RMSE (%) | rho final |",
                "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for pr in s["parameter_table"]:
            lines.append(
                f"| `{pr['parameter']}` | `{pr['before']:.4f}` | **{pr['calibrated']:.4f}** | "
                f"`{pr['min_bound']:.4f}` | `{pr['max_bound']:.4f}` | "
                f"`{pr['cumulative_rmse_reduction_pct']:.2f}%` (total `{pr['school_rmse_reduction_pct']:.2f}%`) | "
                f"`{pr['rho_final']:.4f}` |"
            )
        lines.append("")

    with open(report_out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    result = calibrate_all_schools()
    print(
        f"[OK] Calibración supervisada completada ({result['regime_window']}). "
        f"Reducción media RMSE: {result['mean_rmse_reduction_pct']:.2f}% | "
        f"Máximo rho: {result['max_spectral_radius_achieved']:.4f} (< 0.85)"
    )
    for m_obj in FIVE_SCHOOLS_LIST:
        sm = result["summary_by_school"][m_obj.code]
        print(
            f"  - {m_obj.code:10s}: RMSE {sm['rmse_before']:.4f} -> {sm['rmse_after']:.4f} "
            f"(-{sm['rmse_reduction_pct']:.2f}%) | Loss {sm['loss_before']:.3f} -> {sm['loss_after']:.3f} | "
            f"rho={sm['rho_after']:.4f}"
        )
