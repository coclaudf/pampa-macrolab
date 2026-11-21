"""
Filtro de Kalman adaptativo, verosimilitud gaussiana exacta y descomposición histórica
de shocks para dimensiones dinámicas arbitrarias (N estados, M observables, K shocks).
"""

from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from .base_model import BaseDSGEModel
from data.dataset_loader import NUMERIC_OBS_COLUMNS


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

    Y_obs = df_hist.reindex(columns=active_obs_names).to_numpy(dtype=float)
    T_obs = Y_obs.shape[0]
    Q_state = Q @ Sigma_eps @ Q.T

    # Inicialización de estado latente por pseudoinversa mínima norma sobre t=0 con observables válidas
    valid_0 = np.isfinite(Y_obs[0, :]) if T_obs > 0 else np.zeros(m, dtype=bool)
    if np.any(valid_0):
        z_init = np.linalg.pinv(Z[valid_0, :]) @ (Y_obs[0, valid_0] - D[valid_0])
    else:
        z_init = np.zeros(n)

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

    for t in range(T_obs):
        z_pred = z_init if t == 0 else P @ z_filt[t - 1, :]
        P_pred = P @ P_cov @ P.T + Q_state
        P_pred = 0.5 * (P_pred + P_pred.T)

        y_hat_t = D + Z @ z_pred
        y_pred_hist[t, :] = y_hat_t

        valid_t = np.isfinite(Y_obs[t, :])
        m_t = int(np.sum(valid_t))

        if m_t > 0:
            Z_t = Z[valid_t, :]
            D_t = D[valid_t]
            R_t = R_meas[np.ix_(valid_t, valid_t)]
            innov_t = Y_obs[t, valid_t] - (D_t + Z_t @ z_pred)
            S_t = Z_t @ P_pred @ Z_t.T + R_t + 1e-5 * np.eye(m_t)

            sign, logdet = np.linalg.slogdet(S_t)
            if sign <= 0 or not np.isfinite(logdet):
                return {"valid": False, "log_lik": -1e10}

            S_inv = np.linalg.pinv(S_t)
            if t >= burn_t:
                quad_form = float(innov_t.T @ S_inv @ innov_t)
                const_2pi_t = m_t * np.log(2.0 * np.pi)
                log_lik += -0.5 * (const_2pi_t + float(logdet) + quad_form)
                s_diag = np.maximum(np.diag(S_t), 1e-6)
                valid_idx = np.where(valid_t)[0]
                obs_log_lik[valid_idx] += -0.5 * (np.log(2.0 * np.pi) + np.log(s_diag) + (innov_t ** 2) / s_diag)

            K_gain = P_pred @ Z_t.T @ S_inv
            z_curr = z_pred + K_gain @ innov_t
            I_KZ = np.eye(n) - K_gain @ Z_t
            P_cov = I_KZ @ P_pred @ I_KZ.T + K_gain @ R_t @ K_gain.T
            P_cov = 0.5 * (P_cov + P_cov.T)
        else:
            # Sin observables en t: pura proyección del modelo
            z_curr = z_pred
            P_cov = P_pred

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


KEY_DECOMP_OBSERVABLES: List[str] = [
    "pib_total",
    "pib_agro_min",
    "pib_industria",
    "pib_no_transable",
    "salario_real",
    "ipc_total",
    "ipc_bienes",
    "ipc_servicios",
    "ipc_regulados",
]


def compute_observable_historical_decomposition(
    model: BaseDSGEModel,
    kf_out: Dict,
    quarters: List[str],
    params: Dict[str, float],
    steady_state: Dict[str, float],
    target_obs: Optional[List[str]] = None,
) -> Dict[str, pd.DataFrame]:
    """
    Proyecta la descomposición histórica de Kalman (`hist_decomp`) directamente sobre
    las variables observables relevantes (`pib_total`, `pib_agro_min`, `pib_industria`,
    `pib_no_transable`, `salario_real`, `ipc_total`, `ipc_bienes`, `ipc_servicios`, `ipc_regulados`),
    devolviendo la contribución exacta en pp de cada shock estructural + condición inicial + Ancla SS.
    """
    if not kf_out or not kf_out.get("valid", False) or "hist_decomp" not in kf_out:
        return {}
    hd_mat = np.asarray(kf_out["hist_decomp"], dtype=float)  # (T, N, K+1)
    Z_all, D_all, _ = model.extended_observable_matrix(params, steady_state)
    obs_cols = list(NUMERIC_OBS_COLUMNS)
    targets = target_obs or KEY_DECOMP_OBSERVABLES
    cols_df = ["Ancla_SS"] + list(model.shock_names) + ["cond_inicial"]
    out: Dict[str, pd.DataFrame] = {}

    for col in targets:
        if col not in obs_cols:
            continue
        idx_o = obs_cols.index(col)
        z_row = Z_all[idx_o, :]
        d_val = float(D_all[idx_o])
        # (T, K+1)
        contrib = np.einsum("s,tsj->tj", z_row, hd_mat)
        ancla_col = np.full((contrib.shape[0], 1), d_val)
        mat = np.hstack([ancla_col, contrib])
        out[col] = pd.DataFrame(mat, index=quarters, columns=cols_df).round(3)
    return out


def compute_oos_channel_decomposition(
    model: BaseDSGEModel,
    sol: Dict,
    oos_quarters: List[str],
    params: Dict[str, float],
    steady_state: Dict[str, float],
    custom_shocks: Optional[Dict[int, Dict[str, float]]],
    baseline_ext: Optional[pd.DataFrame] = None,
    target_obs: Optional[List[str]] = None,
) -> Dict[str, pd.DataFrame]:
    """
    Descompone el escenario estimado del Laboratorio OOS en:
      `Baseline_sin_shocks` + contribución marginal exacta en pp de cada canal de shock cargado.
    Permite auditar qué shock explica cuánto del valor estimado en PIB, VAB sectoriales,
    Salario Real e Inflaciones desagregadas.
    """
    if not sol.get("solved", False) or not oos_quarters:
        return {}
    from core.scenarios import map_semantic_shocks_to_model

    P = sol["P"]
    Q = sol["Q"]
    Z_all, _, _ = model.extended_observable_matrix(params, steady_state)
    obs_cols = list(NUMERIC_OBS_COLUMNS)
    targets = target_obs or KEY_DECOMP_OBSERVABLES
    H = len(oos_quarters)

    # Identificar canales presentes en custom_shocks
    active_channels: List[str] = []
    if custom_shocks:
        seen = set()
        for h_i in sorted(custom_shocks.keys()):
            for ch in custom_shocks[h_i].keys():
                if ch not in seen and abs(float(custom_shocks[h_i][ch])) > 1e-6:
                    seen.add(ch)
                    active_channels.append(ch)

    # Simular respuesta marginal por cada canal en isolation
    n = model.n_states
    ch_obs_effects: Dict[str, np.ndarray] = {}
    for ch in active_channels:
        z_ch = np.zeros(n)
        y_ch = np.zeros((H, len(obs_cols)))
        for h_i in range(H):
            step_val = float(custom_shocks.get(h_i, {}).get(ch, 0.0)) if custom_shocks else 0.0
            eps_vec = (
                map_semantic_shocks_to_model({ch: step_val}, model.shock_names)
                if abs(step_val) > 1e-9
                else np.zeros(model.n_shocks)
            )
            z_ch = P @ z_ch + Q @ eps_vec
            y_ch[h_i, :] = Z_all @ z_ch
        ch_obs_effects[ch] = y_ch

    out: Dict[str, pd.DataFrame] = {}
    for col in targets:
        if col not in obs_cols:
            continue
        idx_o = obs_cols.index(col)
        data_d: Dict[str, np.ndarray] = {}
        if baseline_ext is not None and col in baseline_ext.columns:
            data_d["Baseline_sin_shocks"] = baseline_ext.loc[oos_quarters, col].to_numpy(dtype=float)
        for ch in active_channels:
            data_d[ch] = ch_obs_effects[ch][:, idx_o]
        out[col] = pd.DataFrame(data_d, index=oos_quarters).round(3)
    return out

