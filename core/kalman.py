"""
Filtro de Kalman adaptativo, verosimilitud gaussiana exacta y descomposición histórica
de shocks para dimensiones dinámicas arbitrarias (N estados, M observables, K shocks).
"""

from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from .base_model import BaseDSGEModel


def run_kalman_filter(
    model: BaseDSGEModel,
    sol: Dict,
    df_hist: pd.DataFrame,
    params: Dict[str, float],
    steady_state: Dict[str, float],
    only_likelihood: bool = False,
    obs_subset: Optional[List[str]] = None,
) -> Dict:
    """
    Ejecuta el Filtro de Kalman sobre el modelo resuelto `sol` sin ningún tamaño fijo.
    Ecuación de transición:  z_t = P z_{t-1} + Q eps_t,  eps_t ~ N(0, Sigma_eps)
    Ecuación de medida:      Y_t = D + Z z_t + v_t,      v_t   ~ N(0, R)
    """
    if not sol.get("solved", False):
        return {"valid": False, "log_lik": -1e10}

    P: np.ndarray = sol["P"]
    Q: np.ndarray = sol["Q"]
    Sigma_eps: np.ndarray = sol["Sigma_eps"]

    n = model.n_states
    k = model.n_shocks

    Z_full, D_full = model.measurement_matrix(params, steady_state)
    R_full = model.measurement_noise_cov(params)

    if obs_subset is not None:
        nat_map = {obs: idx for idx, obs in enumerate(model.obs_names)}
        sub_indices = [nat_map[o] for o in obs_subset if o in nat_map]
        active_obs_names = [o for o in obs_subset if o in nat_map]
        Z = Z_full[sub_indices, :]
        D = D_full[sub_indices]
        R_meas = R_full[np.ix_(sub_indices, sub_indices)]
    else:
        active_obs_names = list(model.obs_names)
        Z = Z_full
        D = D_full
        R_meas = R_full

    m = len(active_obs_names)
    if m == 0 or Z.shape != (m, n):
        return {"valid": False, "log_lik": -1e10}

    Y_obs = df_hist[active_obs_names].to_numpy(dtype=float)
    T_obs = Y_obs.shape[0]
    Q_state = Q @ Sigma_eps @ Q.T

    # Inicialización de estado latente por pseudoinversa mínima norma sobre t=0
    z_init = np.linalg.pinv(Z) @ (Y_obs[0, :] - D)
    if "r_real" in model.state_names and "i_nom" in model.state_names and "pi" in model.state_names:
        idx_r = model.state_index("r_real")
        idx_i = model.state_index("i_nom")
        idx_pi = model.state_index("pi")
        z_init[idx_r] = z_init[idx_i] - z_init[idx_pi]

    Sigma_z = sol.get("Sigma_z")
    if Sigma_z is not None and np.all(np.isfinite(Sigma_z)):
        P_cov = np.maximum(0.5 * (Sigma_z + Sigma_z.T), 0.0) + 0.5 * np.eye(n)
    else:
        P_cov = np.eye(n) * 2.5

    z_filt = np.zeros((T_obs, n))
    P_filt = np.zeros((T_obs, n, n))
    y_pred_hist = np.zeros((T_obs, m))

    log_lik = 0.0
    obs_log_lik = np.zeros(m)
    burn_t = min(2, max(0, T_obs - 4))
    const_2pi = m * np.log(2.0 * np.pi)

    for t in range(T_obs):
        z_pred = z_init if t == 0 else P @ z_filt[t - 1, :]
        P_pred = P @ P_cov @ P.T + Q_state

        y_hat_t = D + Z @ z_pred
        y_pred_hist[t, :] = y_hat_t
        innov = Y_obs[t, :] - y_hat_t
        S_cov = Z @ P_pred @ Z.T + R_meas + 1e-5 * np.eye(m)

        sign, logdet = np.linalg.slogdet(S_cov)
        if sign <= 0 or not np.isfinite(logdet):
            return {"valid": False, "log_lik": -1e10}

        S_inv = np.linalg.pinv(S_cov)
        if t >= burn_t:
            quad_form = float(innov.T @ S_inv @ innov)
            log_lik += -0.5 * (const_2pi + float(logdet) + quad_form)
            s_diag = np.maximum(np.diag(S_cov), 1e-6)
            obs_log_lik += -0.5 * (np.log(2.0 * np.pi) + np.log(s_diag) + (innov ** 2) / s_diag)

        K_gain = P_pred @ Z.T @ S_inv
        z_curr = z_pred + K_gain @ innov
        P_cov = (np.eye(n) - K_gain @ Z) @ P_pred
        P_cov = 0.5 * (P_cov + P_cov.T)

        z_filt[t, :] = z_curr
        P_filt[t, :, :] = P_cov

    if only_likelihood:
        return {
            "valid": True,
            "log_lik": float(log_lik),
            "obs_log_lik": {obs: float(obs_log_lik[i]) for i, obs in enumerate(active_obs_names)},
        }

    # Recuperación de shocks estructurales e innovaciones reducidas
    shocks_est = np.zeros((T_obs, k))
    W_pinv = Sigma_eps @ Q.T @ np.linalg.pinv(Q_state + 1e-4 * np.eye(n))
    for t in range(T_obs):
        state_innov = z_filt[t, :] - (P @ z_filt[t - 1, :] if t > 0 else np.zeros(n))
        shocks_est[t, :] = W_pinv @ state_innov

    # Descomposición histórica exacta de los N estados en K shocks + condición inicial
    hist_decomp = np.zeros((T_obs, n, k + 1))
    for t in range(T_obs):
        if t == 0:
            hist_decomp[t, :, k] = z_filt[0, :]
        else:
            hist_decomp[t, :, k] = P @ hist_decomp[t - 1, :, k]
            for j in range(k):
                eps_vec = np.zeros(k)
                eps_vec[j] = shocks_est[t, j]
                hist_decomp[t, :, j] = P @ hist_decomp[t - 1, :, j] + Q @ eps_vec

    # Proyección histórica sobre las 14 observables maestras
    Z_all, D_all, is_native = model.extended_observable_matrix(params, steady_state)
    y_filt_all = z_filt @ Z_all.T + D_all[None, :]

    return {
        "valid": True,
        "log_lik": float(log_lik),
        "obs_log_lik": {obs: float(obs_log_lik[i]) for i, obs in enumerate(active_obs_names)},
        "active_obs_names": active_obs_names,
        "Y_obs": Y_obs,
        "y_pred_hist": y_pred_hist,
        "z_filt": z_filt,
        "P_filt": P_filt,
        "y_filt_all": y_filt_all,
        "is_native_all": is_native,
        "shocks_est": shocks_est,
        "hist_decomp": hist_decomp,
    }
