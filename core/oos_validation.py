"""
Validación Rolling-Window / Expanding-Window Out-of-Sample y Test de Diebold-Mariano (1995)
con corrección de muestra finita de Harvey-Leybourne-Newbold (1997) para PAMPA-MacroLab v3.5.

Permite certificar formalmente la capacidad predictiva fuera de muestra de cada escuela DSGE
(TANK_3S, TANK_MS, TANK_AR) frente al benchmark Random Walk (no-change) a horizontes h=1, 2, 4.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy import stats

from core.backtest import BacktestEngine
from core.base_model import BaseDSGEModel
from core.catalog import DEFAULT_PARAMS, KEY_OUTPUT_SPECS, STEADY_STATE_DEFAULTS


def diebold_mariano_test(
    e_model: np.ndarray,
    e_bench: np.ndarray,
    h: int = 1,
    power: int = 2,
) -> Dict[str, float | str]:
    """
    Test de Diebold-Mariano (1995) con corrección de muestra finita HLN (1997).

    H0: E[|e_model|^p - |e_bench|^p] = 0 (igual precisión predictiva).
    DM < 0 favorece al modelo DSGE frente al benchmark Random Walk.
    """
    em = np.asarray(e_model, dtype=float)
    eb = np.asarray(e_bench, dtype=float)
    mask = np.isfinite(em) & np.isfinite(eb)
    em, eb = em[mask], eb[mask]
    T = len(em)
    if T < 4:
        return {
            "n_obs": int(T),
            "dm_stat": np.nan,
            "p_value": np.nan,
            "verdict": "Muestra insuficiente (N<4)",
        }

    d = np.abs(em) ** power - np.abs(eb) ** power
    d_mean = float(np.mean(d))
    d_centered = d - d_mean

    # Varianza HAC Newey-West con rezago h-1 (truncamiento Bartlett)
    max_lag = max(0, min(h - 1, T - 2))
    gamma0 = float(np.mean(d_centered ** 2))
    var_d = gamma0
    for k in range(1, max_lag + 1):
        w = 1.0 - k / (max_lag + 1.0)
        cov_k = float(np.mean(d_centered[k:] * d_centered[:-k]))
        var_d += 2.0 * w * cov_k

    if var_d <= 1e-12:
        return {
            "n_obs": int(T),
            "dm_stat": 0.0,
            "p_value": 1.0,
            "verdict": "Empate exacto",
        }

    dm_raw = d_mean / np.sqrt(var_d / T)
    # Corrección de muestra finita Harvey-Leybourne-Newbold (1997)
    hln_factor = np.sqrt(max((T + 1.0 - 2.0 * h + (h * (h - 1.0)) / T) / T, 1e-6))
    dm_hln = float(dm_raw * hln_factor)
    p_val = float(2.0 * stats.t.sf(abs(dm_hln), df=max(T - 1, 1)))

    if dm_hln < 0 and p_val < 0.05:
        verdict = "🟢 Supera RW (p<0.05)"
    elif dm_hln < 0 and p_val < 0.15:
        verdict = "🟢 Mejor que RW (p<0.15)"
    elif dm_hln < 0:
        verdict = "🟡 Mejor que RW (n.s.)"
    elif dm_hln > 0 and p_val < 0.05:
        verdict = "🔴 Peor que RW (p<0.05)"
    else:
        verdict = "🟡 Empate estadístico"

    return {
        "n_obs": int(T),
        "dm_stat": round(dm_hln, 3),
        "p_value": round(p_val, 4),
        "verdict": verdict,
    }


def run_rolling_oos_validation(
    models: List[BaseDSGEModel],
    df_hist: pd.DataFrame,
    steady_state: Optional[Dict[str, float]] = None,
    base_params: Optional[Dict[str, float]] = None,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
    memory_start: str = "2024Q1",
    cutoffs: Optional[List[str]] = None,
    horizons: Tuple[int, ...] = (1, 2, 4),
    adaptive_anchors: bool = False,
) -> Dict[str, pd.DataFrame | List[str]]:
    """
    Ejecuta validación pseudo-OOS expanding-window sobre múltiples trimestres de corte,
    recopilando errores de pronóstico para horizontes h in `horizons` frente al benchmark
    Random Walk (último valor observado al corte) y calculando Theil U2 y Diebold-Mariano.
    """
    ss = steady_state or STEADY_STATE_DEFAULTS
    bp = base_params or DEFAULT_PARAMS
    sp = school_params or {}

    quarters = df_hist["trimestre"].astype(str).tolist()
    if memory_start not in quarters:
        memory_start = quarters[0]
    idx_mem = quarters.index(memory_start)

    if cutoffs is None:
        # Al menos 2 trimestres de historia desde memory_start y al menos 1 trimestre futuro observado
        start_c = min(idx_mem + 2, max(len(quarters) - 2, 0))
        cutoffs = quarters[start_c : len(quarters) - 1]

    max_h = max(horizons)
    bt = BacktestEngine(df_hist, ss, memory_start, quarters[-1])
    key_cols = [s["key"] for s in KEY_OUTPUT_SPECS]
    key_labels = {s["key"]: s["short"] for s in KEY_OUTPUT_SPECS}

    # Almacenar errores: errors[code][h][var] = list of (e_model, e_rw)
    errors: Dict[str, Dict[int, Dict[str, List[Tuple[float, float]]]]] = {
        m.code: {h: {v: [] for v in key_cols} for h in horizons} for m in models
    }

    used_cutoffs: List[str] = []
    for cut in cutoffs:
        if cut not in quarters:
            continue
        idx_cut = quarters.index(cut)
        avail_h = len(quarters) - 1 - idx_cut
        if avail_h < 1:
            continue
        h_run = min(max_h, avail_h)
        oos = bt.run_pseudo_out_of_sample(
            models_list=models,
            memory_start=memory_start,
            cutoff_quarter=cut,
            horizon=h_run,
            base_params=bp,
            school_params=sp,
            adaptive_anchors=adaptive_anchors,
        )
        obs_df = oos.df_observed_window
        if cut not in obs_df.index:
            continue
        used_cutoffs.append(cut)
        anchor_row = obs_df.loc[cut]

        for m in models:
            sim_df = oos.dict_simulated_paths.get(m.code)
            if sim_df is None or sim_df.empty:
                continue
            for h in horizons:
                if h > len(sim_df):
                    continue
                target_q = str(sim_df.index[h - 1])
                if target_q not in obs_df.index:
                    continue
                for v in key_cols:
                    y_obs = float(obs_df.loc[target_q, v])
                    y_sim = float(sim_df.iloc[h - 1][v])
                    y_rw = float(anchor_row[v])
                    if np.isfinite(y_obs) and np.isfinite(y_sim) and np.isfinite(y_rw):
                        errors[m.code][h][v].append((y_sim - y_obs, y_rw - y_obs))

    # Construir tabla detallada (Modelo x Horizonte x Variable) y resumen por Modelo x Horizonte
    detail_rows: List[Dict] = []
    summary_rows: List[Dict] = []
    for m in models:
        for h in horizons:
            u2_list: List[float] = []
            rmse_m_list: List[float] = []
            rmse_rw_list: List[float] = []
            all_em_norm: List[float] = []
            all_erw_norm: List[float] = []
            for v in key_cols:
                pairs = errors[m.code][h][v]
                if not pairs:
                    continue
                em = np.array([p[0] for p in pairs], dtype=float)
                erw = np.array([p[1] for p in pairs], dtype=float)
                rmse_m = float(np.sqrt(np.mean(em ** 2)))
                rmse_rw = float(np.sqrt(np.mean(erw ** 2)))
                u2 = rmse_m / rmse_rw if rmse_rw > 1e-9 else np.nan
                dm = diebold_mariano_test(em, erw, h=h)
                detail_rows.append({
                    "Modelo": m.short_name,
                    "model_code": m.code,
                    "Horizonte": f"h={h}",
                    "Variable": key_labels.get(v, v),
                    "var_key": v,
                    "N Cortes": len(pairs),
                    "RMSE Modelo": round(rmse_m, 3),
                    "RMSE RW": round(rmse_rw, 3),
                    "Theil U2 (vs RW)": round(u2, 3) if np.isfinite(u2) else np.nan,
                    "DM Stat (HLN)": dm["dm_stat"],
                    "p-value": dm["p_value"],
                    "Veredicto DM": dm["verdict"],
                })
                if np.isfinite(u2):
                    u2_list.append(u2)
                rmse_m_list.append(rmse_m)
                rmse_rw_list.append(rmse_rw)
                scale_v = max(rmse_rw, 1e-6)
                all_em_norm.extend((em / scale_v).tolist())
                all_erw_norm.extend((erw / scale_v).tolist())

            if u2_list:
                dm_glob = diebold_mariano_test(np.array(all_em_norm), np.array(all_erw_norm), h=h)
                pib_pairs = errors[m.code][h].get("y_growth", [])
                ipc_pairs = errors[m.code][h].get("pi_anual", [])
                pib_u2 = (
                    float(np.sqrt(np.mean([p[0] ** 2 for p in pib_pairs])))
                    / max(float(np.sqrt(np.mean([p[1] ** 2 for p in pib_pairs]))), 1e-9)
                    if pib_pairs else np.nan
                )
                ipc_u2 = (
                    float(np.sqrt(np.mean([p[0] ** 2 for p in ipc_pairs])))
                    / max(float(np.sqrt(np.mean([p[1] ** 2 for p in ipc_pairs]))), 1e-9)
                    if ipc_pairs else np.nan
                )
                summary_rows.append({
                    "Modelo": m.short_name,
                    "model_code": m.code,
                    "Horizonte": f"h={h}",
                    "N Cortes": len(pib_pairs),
                    "Theil U2 Global": round(float(np.mean(u2_list)), 3),
                    "Theil U2 PIB": round(pib_u2, 3) if np.isfinite(pib_u2) else np.nan,
                    "Theil U2 IPC": round(ipc_u2, 3) if np.isfinite(ipc_u2) else np.nan,
                    "DM Global (HLN)": dm_glob["dm_stat"],
                    "p-value": dm_glob["p_value"],
                    "Veredicto vs RW": dm_glob["verdict"],
                })

    return {
        "df_summary": pd.DataFrame(summary_rows),
        "df_detail": pd.DataFrame(detail_rows),
        "cutoffs_used": used_cutoffs,
    }
