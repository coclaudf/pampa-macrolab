"""
Motor de inferencia Bayesiana desacoplado (Priors, MAP L-BFGS-B, Aproximación de Laplace,
Media Armónica Acotada de Geweke y Cadenas MCMC Random-Walk Metropolis-Hastings).
Compatible con cualquiera de las 5 escuelas de PAMPA-MacroLab v3.0.
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import (
    beta as sp_beta,
    gamma as sp_gamma,
    invgamma as sp_invgamma,
    norm as sp_norm,
)
from .base_model import BaseDSGEModel
from .kalman import run_kalman_filter


def evaluate_single_log_prior(val: float, dist_name: str, mean: float, std: float) -> float:
    std = max(float(std), 1e-4)
    dist = dist_name.strip()
    if dist == "Beta":
        if val <= 1e-5 or val >= 1.0 - 1e-5:
            return -1e10
        m = np.clip(mean, 0.01, 0.99)
        v = min(std ** 2, m * (1.0 - m) * 0.95)
        common = (m * (1.0 - m) / v) - 1.0
        lp = float(sp_beta.logpdf(val, max(m * common, 1.01), max((1.0 - m) * common, 1.01)))
        return lp if np.isfinite(lp) else -1e10
    elif dist == "Gamma":
        if val <= 1e-5:
            return -1e10
        m, v = max(mean, 1e-3), std ** 2
        lp = float(sp_gamma.logpdf(val, a=(m ** 2) / v, scale=v / m))
        return lp if np.isfinite(lp) else -1e10
    elif dist == "InvGamma":
        if val <= 1e-5:
            return -1e10
        m, v = max(mean, 1e-3), std ** 2
        a = (m ** 2) / v + 2.0
        lp = float(sp_invgamma.logpdf(val, a=a, scale=m * (a - 1.0)))
        return lp if np.isfinite(lp) else -1e10
    else:
        lp = float(sp_norm.logpdf(val, loc=mean, scale=std))
        return lp if np.isfinite(lp) else -1e10


def compute_prior_curve_grid(
    dist_name: str, mean: float, std: float, min_v: float, max_v: float, n_pts: int = 160
) -> Tuple[np.ndarray, np.ndarray]:
    low, high = max(min_v, mean - 3.5 * std), min(max_v, mean + 3.5 * std)
    if high <= low:
        low, high = min_v, max_v
    x_grid = np.linspace(low, high, n_pts)
    log_p = np.array([evaluate_single_log_prior(float(x), dist_name, mean, std) for x in x_grid])
    return x_grid, np.where(log_p > -1e8, np.exp(log_p), 0.0)


def evaluate_log_posterior_kernel(
    theta_vec: np.ndarray,
    est_specs: List[Dict],
    base_params: Dict[str, float],
    model: BaseDSGEModel,
    df_hist: pd.DataFrame,
    ss: Dict[str, float],
    obs_subset: Optional[List[str]] = None,
) -> Tuple[float, float, float]:
    log_prior = 0.0
    cand_p = base_params.copy()
    for val, spec in zip(theta_vec, est_specs):
        if val < spec["min_val"] or val > spec["max_val"]:
            return -1e10, -1e10, -1e10
        lp = evaluate_single_log_prior(float(val), spec["prior_dist"], spec["prior_mean"], spec["prior_std"])
        if lp <= -1e9:
            return -1e10, -1e10, -1e10
        log_prior += lp
        cand_p[spec["code"]] = float(val)

    sol = model.solve(cand_p, compute_moments=False)
    if not sol["solved"]:
        return -1e10, -1e10, log_prior

    kf = run_kalman_filter(
        model=model,
        sol=sol,
        df_hist=df_hist,
        params=cand_p,
        steady_state=ss,
        only_likelihood=True,
        obs_subset=obs_subset,
    )
    if not kf["valid"] or kf["log_lik"] <= -1e9:
        return -1e10, -1e10, log_prior

    return float(kf["log_lik"] + log_prior), float(kf["log_lik"]), float(log_prior)


def compute_harmonic_mean_mdd(log_post_draws: np.ndarray) -> float:
    """Estimador de Media Armónica Estabilizada (Newton-Raftery / Geweke) para Log-MDD."""
    valid = log_post_draws[np.isfinite(log_post_draws) & (log_post_draws > -1e8)]
    if len(valid) == 0:
        return np.nan
    lp_med = float(np.median(valid))
    # Recorte de colas extremas para varianza finita
    diffs = np.clip(lp_med - valid, -25.0, 25.0)
    return float(lp_med - np.log(np.mean(np.exp(diffs))))


def run_bayesian_map_and_mcmc(
    est_specs: List[Dict],
    base_params: Dict[str, float],
    model: BaseDSGEModel,
    df_hist: pd.DataFrame,
    ss: Dict[str, float],
    n_draws: int = 600,
    burn_in_frac: float = 0.30,
    jump_scale: float = 0.35,
    run_mcmc: bool = True,
    progress_bar=None,
    status_text=None,
    obs_subset: Optional[List[str]] = None,
) -> Dict:
    d = len(est_specs)
    theta_init = np.array([
        np.clip(float(base_params[s["code"]]), float(s["min_val"]) + 1e-3, float(s["max_val"]) - 1e-3)
        for s in est_specs
    ])
    bounds = [(float(s["min_val"]), float(s["max_val"])) for s in est_specs]
    prior_stds = np.array([float(s["prior_std"]) for s in est_specs])

    if status_text is not None:
        status_text.markdown("🔍 **Etapa 1/2:** Optimizando Moda Posterior (MAP)...")

    def neg_post(x: np.ndarray) -> float:
        lp, _, _ = evaluate_log_posterior_kernel(x, est_specs, base_params, model, df_hist, ss, obs_subset)
        return -lp if lp > -1e9 else 1e10

    opt_res = minimize(
        neg_post,
        theta_init,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": 85, "ftol": 1e-5, "eps": 1e-4},
    )
    theta_map = opt_res.x if opt_res.fun < 1e9 else theta_init.copy()
    map_lp, map_ll, map_lpr = evaluate_log_posterior_kernel(
        theta_map, est_specs, base_params, model, df_hist, ss, obs_subset
    )

    diag_hess = np.zeros(d)
    step_h = np.maximum(1e-3 * np.abs(theta_map), 2e-3)
    for i in range(d):
        e_i = np.zeros(d)
        e_i[i] = step_h[i]
        lp_p, _, _ = evaluate_log_posterior_kernel(
            np.clip(theta_map + e_i, [b[0] for b in bounds], [b[1] for b in bounds]),
            est_specs, base_params, model, df_hist, ss, obs_subset,
        )
        lp_m, _, _ = evaluate_log_posterior_kernel(
            np.clip(theta_map - e_i, [b[0] for b in bounds], [b[1] for b in bounds]),
            est_specs, base_params, model, df_hist, ss, obs_subset,
        )
        sec_d = (
            (lp_p - 2.0 * map_lp + lp_m) / (step_h[i] ** 2)
            if (lp_p > -1e9 and lp_m > -1e9)
            else -1.0 / (prior_stds[i] ** 2)
        )
        diag_hess[i] = max(-sec_d, 1.0 / (prior_stds[i] ** 2))

    approx_post_std = 1.0 / np.sqrt(diag_hess)
    laplace_mdd = float(map_lp + 0.5 * d * np.log(2.0 * np.pi) - 0.5 * np.sum(np.log(diag_hess)))

    rng = np.random.default_rng(2026)
    if not run_mcmc or n_draws <= 0:
        draws_clean = np.column_stack([
            np.clip(rng.normal(theta_map[j], approx_post_std[j], 300), bounds[j][0], bounds[j][1])
            for j in range(d)
        ])
        lp_draws = np.full(300, map_lp - 0.5 * d)
        accept_rate = 1.0
    else:
        prop_std = jump_scale * np.minimum(approx_post_std, prior_stds)
        chains = np.zeros((n_draws, d))
        lp_chain = np.zeros(n_draws)
        curr_th, curr_lp, accepted = theta_map.copy(), map_lp, 0
        upd = max(1, n_draws // 25)
        for m_idx in range(n_draws):
            cand_th = curr_th + rng.normal(0.0, prop_std)
            cand_lp, _, _ = evaluate_log_posterior_kernel(
                cand_th, est_specs, base_params, model, df_hist, ss, obs_subset
            )
            if cand_lp > -1e9 and (cand_lp - curr_lp >= 0.0 or np.log(rng.uniform()) < (cand_lp - curr_lp)):
                curr_th, curr_lp, accepted = cand_th, cand_lp, accepted + 1
            chains[m_idx, :] = curr_th
            lp_chain[m_idx] = curr_lp
            if progress_bar is not None and (m_idx % upd == 0 or m_idx == n_draws - 1):
                progress_bar.progress((m_idx + 1) / n_draws)
                if status_text is not None:
                    status_text.markdown(
                        f"⛓️ **Etapa 2/2 (MCMC):** `{m_idx+1}/{n_draws}` | Aceptación: `{(accepted/(m_idx+1))*100:.1f}%`"
                    )
        accept_rate = accepted / float(n_draws)
        burn_idx = int(n_draws * burn_in_frac)
        draws_clean = chains[burn_idx:, :]
        lp_draws = lp_chain[burn_idx:]

    hm_mdd = compute_harmonic_mean_mdd(lp_draws)

    summary_rows = []
    n_post = draws_clean.shape[0]
    na, nb = max(5, int(0.10 * n_post)), max(5, int(0.50 * n_post))
    for j, spec in enumerate(est_specs):
        col = draws_clean[:, j]
        p05, med, p95 = [float(x) for x in np.percentile(col, [5.0, 50.0, 95.0])]
        pa, pb = col[:na], col[-nb:]
        z_gew = float(
            (np.mean(pa) - np.mean(pb))
            / np.sqrt(np.var(pa) / len(pa) + np.var(pb) / len(pb) + 1e-10)
        )
        summary_rows.append({
            "codigo": spec["code"],
            "parametro": spec["name"],
            "distribucion_prior": spec["prior_dist"],
            "media_prior": round(float(spec["prior_mean"]), 4),
            "std_prior": round(float(spec["prior_std"]), 4),
            "moda_posterior_map": round(float(theta_map[j]), 4),
            "media_posterior": round(float(np.mean(col)), 4),
            "mediana_posterior": round(med, 4),
            "std_posterior": round(float(np.std(col)), 4),
            "hpd_5_pct": round(p05, 4),
            "hpd_95_pct": round(p95, 4),
            "z_geweke": round(z_gew, 2),
        })

    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model_code": model.code,
        "model_name": model.name,
        "accept_rate": float(accept_rate),
        "map_log_post": float(map_lp),
        "map_log_lik": float(map_ll),
        "map_log_prior": float(map_lpr),
        "laplace_mdd": float(laplace_mdd),
        "harmonic_mean_mdd": float(hm_mdd) if np.isfinite(hm_mdd) else float(laplace_mdd),
        "summary": summary_rows,
        "draws": {spec["code"]: draws_clean[:, j].tolist() for j, spec in enumerate(est_specs)},
    }
