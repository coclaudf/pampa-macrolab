"""
Motor dinámico de proyecciones prospectivas (`forecast_fanchart`) y comparador
multi-escuela para el horizonte 2026Q4 - 2028Q4 sin dimensiones hardcodeadas.
"""

from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from data.dataset_loader import NUMERIC_OBS_COLUMNS, next_quarters
from .base_model import BaseDSGEModel
from .kalman import run_kalman_filter
from .scenarios import MacroScenario, build_model_shock_matrix


OBSERVABLE_DOMAIN_FLOORS: Dict[str, float] = {
    "brecha_ccl": 0.0,   # Brecha financiera CCL vs. oficial >= 0 pp
    "embi": 150.0,       # Piso institucional de prima soberana Argentina >= 150 pb
    "tcr": 40.0,         # Índice TCR multilateral estrictamente positivo
    "tasa_bcra": 0.0,    # Cota cero nominal (ZLB >= 0% TNA)
    "tot": 40.0,         # Índice de términos de intercambio estrictamente positivo
}


def forecast_fanchart(
    model: BaseDSGEModel,
    sol: Dict,
    z_last: np.ndarray,
    horizon: int,
    params: Dict[str, float],
    steady_state: Dict[str, float],
    cond_shocks: Optional[np.ndarray] = None,
    P_cov_init: Optional[np.ndarray] = None,
    last_quarter: str = "2026Q3",
    target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
) -> Dict:
    """
    Proyecta estados latentes y variables observables hacia adelante durante `horizon`
    trimestres adaptándose dinámicamente a N = len(model.state_names) y M = len(model.obs_names).
    Soporta sendero prospectivo de metas de estado estacionario (target_steady_states).
    """
    P: np.ndarray = sol["P"]
    Q: np.ndarray = sol["Q"]
    Sigma_eps: np.ndarray = sol["Sigma_eps"]

    n = model.n_states
    k = model.n_shocks
    m = model.n_obs

    if z_last.shape[0] != n:
        raise ValueError(f"Dimensión de z_last ({z_last.shape[0]}) no coincide con N={n} en {model.code}")

    Q_state = Q @ Sigma_eps @ Q.T
    mean_states = np.zeros((horizon, n))
    std_states = np.zeros((horizon, n))
    cov_states = np.zeros((horizon, n, n))

    z_curr = z_last.copy()
    Cov_curr = P_cov_init.copy() if P_cov_init is not None else np.zeros((n, n))

    for h in range(horizon):
        eps_h = cond_shocks[h, :] if (cond_shocks is not None and h < cond_shocks.shape[0]) else np.zeros(k)
        z_curr = P @ z_curr + Q @ eps_h
        Cov_curr = P @ Cov_curr @ P.T + Q_state
        Cov_curr = 0.5 * (Cov_curr + Cov_curr.T)
        mean_states[h, :] = z_curr
        cov_states[h, :, :] = Cov_curr
        std_states[h, :] = np.sqrt(np.maximum(np.diag(Cov_curr), 1e-8))

    # Transformación exacta a observables nativas Y_{t+h} = D + Z z_{t+h} (M observables)
    Z_nat_base, D_nat_base = model.measurement_matrix(params, steady_state)
    Z_all_base, D_all_base, is_native = model.extended_observable_matrix(params, steady_state)
    n_all = len(NUMERIC_OBS_COLUMNS)

    mean_obs = np.zeros((horizon, m))
    mean_all_obs = np.zeros((horizon, n_all))
    for h in range(horizon):
        if target_steady_states and h in target_steady_states:
            ss_h = {**steady_state, **target_steady_states[h]}
            Z_nat_h, D_nat_h = model.measurement_matrix(params, ss_h)
            Z_all_h, D_all_h, _ = model.extended_observable_matrix(params, ss_h)
        else:
            Z_nat_h, D_nat_h = Z_nat_base, D_nat_base
            Z_all_h, D_all_h = Z_all_base, D_all_base
        mean_obs[h, :] = mean_states[h, :] @ Z_nat_h.T + D_nat_h
        mean_all_obs[h, :] = mean_states[h, :] @ Z_all_h.T + D_all_h

    # Cotas de dominio económico aplicadas únicamente en salida observable prospectiva
    # (sin alterar jamás matrices F, G, H, M, transición P, Q ni IRFs en desvíos)
    for j_obs, obs_name in enumerate(model.obs_names):
        if obs_name in OBSERVABLE_DOMAIN_FLOORS:
            floor_val = OBSERVABLE_DOMAIN_FLOORS[obs_name]
            if obs_name == "embi":
                floor_val = min(floor_val, float(steady_state.get("embi_eq", floor_val)))
            mean_obs[:, j_obs] = np.maximum(mean_obs[:, j_obs], floor_val)
    for i_obs, col_name in enumerate(NUMERIC_OBS_COLUMNS):
        if col_name in OBSERVABLE_DOMAIN_FLOORS:
            floor_val = OBSERVABLE_DOMAIN_FLOORS[col_name]
            if col_name == "embi":
                floor_val = min(floor_val, float(steady_state.get("embi_eq", floor_val)))
            mean_all_obs[:, i_obs] = np.maximum(mean_all_obs[:, i_obs], floor_val)

    std_obs = np.zeros((horizon, m))
    for h in range(horizon):
        cov_y_h = Z_nat_base @ cov_states[h] @ Z_nat_base.T
        std_obs[h, :] = np.sqrt(np.maximum(np.diag(cov_y_h), 1e-8))

    std_all_obs = np.zeros((horizon, n_all))
    for h in range(horizon):
        cov_all_h = Z_all_base @ cov_states[h] @ Z_all_base.T
        std_all_obs[h, :] = np.sqrt(np.maximum(np.diag(cov_all_h), 1e-8))

    future_q = next_quarters(last_quarter, horizon)

    df_mean_all = pd.DataFrame(mean_all_obs, index=future_q, columns=NUMERIC_OBS_COLUMNS)
    df_std_all = pd.DataFrame(std_all_obs, index=future_q, columns=NUMERIC_OBS_COLUMNS)
    df_mean_nat = pd.DataFrame(mean_obs, index=future_q, columns=model.obs_names)
    df_std_nat = pd.DataFrame(std_obs, index=future_q, columns=model.obs_names)
    df_states = pd.DataFrame(mean_states, index=future_q, columns=model.state_names)

    return {
        "quarters": future_q,
        "mean_states": mean_states,
        "std_states": std_states,
        "mean_obs": mean_obs,
        "std_obs": std_obs,
        "mean_all_obs": mean_all_obs,
        "std_all_obs": std_all_obs,
        "is_native_map": {col: is_native[i] for i, col in enumerate(NUMERIC_OBS_COLUMNS)},
        "df_mean_all": df_mean_all,
        "df_std_all": df_std_all,
        "df_mean_nat": df_mean_nat,
        "df_std_nat": df_std_nat,
        "df_states": df_states,
    }


def run_comparative_forecasts(
    models: List[BaseDSGEModel],
    df_hist: pd.DataFrame,
    base_params: Dict[str, float],
    steady_state: Dict[str, float],
    scenario: MacroScenario,
    horizon: int = 9,
    custom_adjustments: Optional[Dict[int, Dict[str, float]]] = None,
    model_weights: Optional[Dict[str, float]] = None,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
    target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
) -> Dict:
    """
    Ejecuta en simultáneo la resolución Klein QZ, el filtrado de Kalman hasta el ancla
    histórica (2026Q3) y la proyección prospectiva (2026Q4-2028Q4, H=9 por defecto)
    para todas las escuelas económicas seleccionadas, más el consenso ponderado BMA.
    """
    last_quarter = str(df_hist["trimestre"].iloc[-1])
    future_q = next_quarters(last_quarter, horizon)

    school_outputs: Dict[str, Dict] = {}

    for model in models:
        raw_m_params = (school_params or {}).get(model.code, base_params)
        eff_params = model.get_params({**raw_m_params, **scenario.param_overrides})
        sol = model.solve(eff_params, compute_moments=True)
        if not sol["solved"]:
            continue
        kf = run_kalman_filter(model, sol, df_hist, eff_params, steady_state, only_likelihood=False)
        if not kf["valid"]:
            continue

        z_last = kf["z_filt"][-1, :]
        cond_mat = build_model_shock_matrix(model.shock_names, horizon, scenario, custom_adjustments)
        fc = forecast_fanchart(
            model=model,
            sol=sol,
            z_last=z_last,
            horizon=horizon,
            params=eff_params,
            steady_state=steady_state,
            cond_shocks=cond_mat,
            P_cov_init=None,
            last_quarter=last_quarter,
            target_steady_states=target_steady_states,
        )
        school_outputs[model.code] = {
            "model": model,
            "solution": sol,
            "kalman": kf,
            "forecast": fc,
            "cond_shocks": cond_mat,
            "params": eff_params,
        }

    # Construcción del Pronóstico de Consenso Ponderado (BMA / Pesos iguales si no se proveen)
    valid_codes = list(school_outputs.keys())
    consensus_df = None
    consensus_std_df = None
    norm_weights: Dict[str, float] = {}

    if valid_codes:
        if model_weights:
            raw_w = np.array([max(float(model_weights.get(c, 1.0 / len(valid_codes))), 1e-6) for c in valid_codes])
        else:
            raw_w = np.ones(len(valid_codes))
        w_vec = raw_w / np.sum(raw_w)
        norm_weights = {c: float(w_vec[i]) for i, c in enumerate(valid_codes)}

        mean_stack = np.stack([school_outputs[c]["forecast"]["mean_all_obs"] for c in valid_codes], axis=0)
        var_stack = np.stack([school_outputs[c]["forecast"]["std_all_obs"] ** 2 for c in valid_codes], axis=0)

        # Media y varianza total de mezcla bayesiana (ley de varianza total: intra + inter escuelas)
        cons_mean = np.tensordot(w_vec, mean_stack, axes=([0], [0]))
        within_var = np.tensordot(w_vec, var_stack, axes=([0], [0]))
        between_var = np.tensordot(w_vec, (mean_stack - cons_mean[None, :, :]) ** 2, axes=([0], [0]))
        cons_std = np.sqrt(np.maximum(within_var + between_var, 1e-8))

        consensus_df = pd.DataFrame(cons_mean, index=future_q, columns=NUMERIC_OBS_COLUMNS)
        consensus_std_df = pd.DataFrame(cons_std, index=future_q, columns=NUMERIC_OBS_COLUMNS)

    return {
        "last_quarter": last_quarter,
        "future_quarters": future_q,
        "scenario": scenario,
        "schools": school_outputs,
        "weights": norm_weights,
        "consensus_mean": consensus_df,
        "consensus_std": consensus_std_df,
    }
