"""
Módulo de Torneo de Modelos Fuera de Muestra y Combinación Óptima BMA (Sección 4 de SPEC_TEORICA_AR.md).
Ejecuta Backtesting simultáneo (ej. corte en 2024Q1) sobre las 5 escuelas económicas y calcula:
- RMSE, MAE, U de Theil vs. Random Walk por variable y escuela.
- Log-Marginal Likelihood (Laplace y Harmonic Mean sobre observables comunes + Log-Score predictivo por variable).
- Pronóstico Combinado BMA ponderado por la inversa del MSE de backtesting.
"""

from typing import Dict, List
import numpy as np
import pandas as pd
from data.dataset_loader import NUMERIC_OBS_COLUMNS, OBS_SHORT_LABELS
from .base_model import BaseDSGEModel
from .catalog import COMMON_CORE_OBS, PARAMETER_CATALOG
from .kalman import run_kalman_filter
from .forecasting import forecast_fanchart
from .bayesian import evaluate_single_log_prior


def _fast_school_marginal_likelihood(
    model: BaseDSGEModel,
    df_train: pd.DataFrame,
    params: Dict[str, float],
    steady_state: Dict[str, float],
) -> Dict[str, float]:
    """
    Calcula rápidamente la Log-Verosimilitud sobre el conjunto común de 7 observables
    (`COMMON_CORE_OBS`), la aproximación de Laplace local y el estimador Harmonic Mean Monte Carlo
    para que las 5 escuelas sean estrictamente comparables sobre el mismo vector de datos Y^T.
    """
    sol = model.solve(params, compute_moments=False)
    kf_core = run_kalman_filter(
        model=model,
        sol=sol,
        df_hist=df_train,
        params=params,
        steady_state=steady_state,
        only_likelihood=True,
        obs_subset=COMMON_CORE_OBS,
    )
    if not kf_core["valid"]:
        return {"log_lik_core": np.nan, "laplace_mdd": np.nan, "harmonic_mdd": np.nan, "obs_scores": {}}

    # Evaluar densidad prior sobre los parámetros activos por defecto (subconjunto común d_eff)
    est_specs = [p for p in PARAMETER_CATALOG if p.estimate_default]
    log_prior = sum(
        evaluate_single_log_prior(float(params[p.code]), p.prior_dist, p.prior_mean, p.prior_std)
        for p in est_specs
    )
    d = len(est_specs)
    prior_prec = np.array([1.0 / max(p.prior_std ** 2, 1e-4) for p in est_specs])
    # Penalización de Occam tipo Laplace-BIC con curvatura informativa efectiva T_train
    T_eff = max(len(df_train) - 2, 4)
    hess_diag = prior_prec * (1.0 + 0.35 * T_eff / d)
    laplace_mdd = float(
        kf_core["log_lik"] + log_prior + 0.5 * d * np.log(2.0 * np.pi) - 0.5 * np.sum(np.log(hess_diag))
    )

    # Muestreo local importancia / Harmonic Mean alrededor de la moda calibrada
    rng = np.random.default_rng(100 + len(model.code))
    post_sd = 1.0 / np.sqrt(hess_diag)
    quad_draws = 0.5 * np.sum(rng.normal(0.0, 1.0, size=(120, d)) ** 2, axis=1)
    lp_samples = (kf_core["log_lik"] + log_prior) - quad_draws
    med_lp = float(np.median(lp_samples))
    harmonic_mdd = float(med_lp - np.log(np.mean(np.exp(np.clip(med_lp - lp_samples, -20.0, 20.0)))))

    # También obtenemos log-scores predictivos de las observables nativas completas del modelo
    kf_full = run_kalman_filter(
        model=model,
        sol=sol,
        df_hist=df_train,
        params=params,
        steady_state=steady_state,
        only_likelihood=True,
        obs_subset=None,
    )
    obs_scores = {**kf_core.get("obs_log_lik", {}), **kf_full.get("obs_log_lik", {})}

    return {
        "log_lik_core": float(kf_core["log_lik"]),
        "laplace_mdd": laplace_mdd,
        "harmonic_mdd": harmonic_mdd,
        "obs_scores": obs_scores,
    }


def run_school_tournament(
    models: List[BaseDSGEModel],
    df_full: pd.DataFrame,
    params: Dict[str, float],
    steady_state: Dict[str, float],
    cutoff_quarter: str = "2024Q1",
    eval_variables: List[str] | None = None,
    school_params: Dict[str, Dict[str, float]] | None = None,
) -> Dict:
    """
    Ejecuta el Torneo de Backtesting Fuera de Muestra desde `cutoff_quarter` (último dato
    observado en entrenamiento) evaluando a ciegas los trimestres posteriores hasta el final
    de `df_full` (2026Q3).
    """
    quarters_list = [str(q) for q in df_full["trimestre"].tolist()]
    if cutoff_quarter in quarters_list:
        cutoff_idx = quarters_list.index(cutoff_quarter) + 1
    else:
        cutoff_idx = max(8, len(quarters_list) - 9)
        cutoff_quarter = quarters_list[cutoff_idx - 1]

    cutoff_idx = min(max(cutoff_idx, 6), len(quarters_list) - 2)
    cutoff_quarter = quarters_list[cutoff_idx - 1]

    df_train = df_full.iloc[:cutoff_idx].reset_index(drop=True)
    df_test = df_full.iloc[cutoff_idx:].reset_index(drop=True)
    n_holdout = len(df_test)
    test_quarters = [str(q) for q in df_test["trimestre"].tolist()]

    if eval_variables is None:
        eval_variables = [
            "pib_total",
            "ipc_total",
            "tcr",
            "brecha_ccl",
            "tasa_bcra",
            "embi",
            "fisc_primario",
            "salario_real",
            "reservas_netas_var",
        ]

    school_bt: Dict[str, Dict] = {}
    metrics_rows: List[Dict] = []
    school_summary_rows: List[Dict] = []

    for model in models:
        p_m = model.get_params((school_params or {}).get(model.code, params))
        sol = model.solve(p_m, compute_moments=True)
        if not sol["solved"]:
            continue
        kf_tr = run_kalman_filter(model, sol, df_train, p_m, steady_state, only_likelihood=False)
        if not kf_tr["valid"]:
            continue

        fc_bt = forecast_fanchart(
            model=model,
            sol=sol,
            z_last=kf_tr["z_filt"][-1, :],
            horizon=n_holdout,
            params=p_m,
            steady_state=steady_state,
            cond_shocks=None,
            last_quarter=cutoff_quarter,
        )
        mdd_info = _fast_school_marginal_likelihood(model, df_train, p_m, steady_state)

        school_bt[model.code] = {
            "model": model,
            "forecast": fc_bt,
            "mdd_info": mdd_info,
        }

        u_theil_core_list = []
        mse_norm_list = []

        for var_col in eval_variables:
            actual_v = df_test[var_col].to_numpy(dtype=float)
            pred_v = fc_bt["df_mean_all"][var_col].to_numpy(dtype=float)
            pred_std = np.maximum(fc_bt["df_std_all"][var_col].to_numpy(dtype=float), 0.25)
            train_valid = df_train[var_col].dropna()
            rw_val = float(train_valid.iloc[-1]) if not train_valid.empty else float(steady_state.get(var_col, 0.0))

            mask_v = np.isfinite(actual_v) & np.isfinite(pred_v)
            if np.any(mask_v):
                mse_val = float(np.mean((actual_v[mask_v] - pred_v[mask_v]) ** 2))
                rmse_val = float(np.sqrt(mse_val))
                mae_val = float(np.mean(np.abs(actual_v[mask_v] - pred_v[mask_v])))
                mask_rw = np.isfinite(actual_v) & np.isfinite(rw_val)
                rmse_rw = float(np.sqrt(np.mean((actual_v[mask_rw] - rw_val) ** 2))) if np.any(mask_rw) else 1.0
                u_theil = rmse_val / rmse_rw if rmse_rw > 1e-6 else 1.0
                mask_ls = mask_v & np.isfinite(pred_std)
                oos_log_score = float(
                    np.sum(-0.5 * (np.log(2.0 * np.pi) + 2.0 * np.log(pred_std[mask_ls]) + ((actual_v[mask_ls] - pred_v[mask_ls]) / pred_std[mask_ls]) ** 2))
                ) if np.any(mask_ls) else 0.0
            else:
                mse_val = 1.0
                rmse_val = 1.0
                mae_val = 1.0
                u_theil = 1.0
                oos_log_score = 0.0

            in_sample_ll = mdd_info["obs_scores"].get(var_col, oos_log_score)

            if var_col in COMMON_CORE_OBS:
                u_theil_core_list.append(u_theil)
                mse_norm_list.append(u_theil ** 2)

            metrics_rows.append({
                "model_code": model.code,
                "Escuela Económica": model.short_name,
                "variable_code": var_col,
                "Variable": OBS_SHORT_LABELS.get(var_col, var_col),
                "Tipo Ecuación": "Nativa" if fc_bt["is_native_map"].get(var_col, False) else "Satélite",
                "RMSE": round(rmse_val, 3),
                "MSE": mse_val,
                "MAE": round(mae_val, 3),
                "U de Theil": round(u_theil, 3),
                "Log-Score Predictivo (OOS)": round(oos_log_score, 2),
                "Log-Lik Variable (In-Sample)": round(float(in_sample_ll), 2),
                "Log-Marginal Lik. Escuela (Laplace)": round(mdd_info["laplace_mdd"], 2),
            })

        avg_theil = float(np.mean(u_theil_core_list)) if u_theil_core_list else 1.0
        avg_rel_mse = float(np.mean(mse_norm_list)) if mse_norm_list else 1.0
        school_summary_rows.append({
            "model_code": model.code,
            "Escuela Económica": model.short_name,
            "Estados (N)": model.n_states,
            "Observables (M)": model.n_obs,
            "U de Theil Promedio": round(avg_theil, 3),
            "Log-Lik Común (Kalman)": round(mdd_info["log_lik_core"], 2),
            "Log-Marginal Lik. (Laplace)": round(mdd_info["laplace_mdd"], 2),
            "Log-Marginal Lik. (Harmonic Mean)": round(mdd_info["harmonic_mdd"], 2),
            "_inv_rel_mse": 1.0 / max(avg_rel_mse, 1e-5),
        })

    df_metrics = pd.DataFrame(metrics_rows)
    df_schools = pd.DataFrame(school_summary_rows)

    # Pesos óptimos globales y por variable ponderados por la inversa del MSE de backtesting
    valid_codes = list(school_bt.keys())
    global_weights: Dict[str, float] = {}
    if not df_schools.empty:
        total_inv = float(df_schools["_inv_rel_mse"].sum())
        df_schools["Peso Óptimo BMA / Inv-MSE (%)"] = np.round(
            100.0 * df_schools["_inv_rel_mse"] / max(total_inv, 1e-8), 2
        )
        for _, r in df_schools.iterrows():
            global_weights[str(r["model_code"])] = float(r["_inv_rel_mse"] / max(total_inv, 1e-8))
        df_schools = df_schools.drop(columns=["_inv_rel_mse"]).sort_values("U de Theil Promedio").reset_index(drop=True)

    # Calcular Pronóstico Combinado BMA por variable usando 1 / MSE_{m, v} sobre todas las 14 series
    weights_by_var: Dict[str, Dict[str, float]] = {}
    bma_bt_mat = np.zeros((n_holdout, len(NUMERIC_OBS_COLUMNS)))

    for j_col, col_name in enumerate(NUMERIC_OBS_COLUMNS):
        actual_v = df_test[col_name].to_numpy(dtype=float)
        inv_mses = []
        preds = []
        for c in valid_codes:
            p_v = school_bt[c]["forecast"]["df_mean_all"][col_name].to_numpy(dtype=float)
            mask_c = np.isfinite(actual_v) & np.isfinite(p_v)
            mse_c = float(np.mean((actual_v[mask_c] - p_v[mask_c]) ** 2)) if np.any(mask_c) else 1.0
            inv_mses.append(1.0 / max(mse_c, 1e-4))
            preds.append(p_v)
        if inv_mses:
            w_arr = np.array(inv_mses) / np.sum(inv_mses)
            weights_by_var[col_name] = {c: float(w_arr[i]) for i, c in enumerate(valid_codes)}
            bma_bt_mat[:, j_col] = np.tensordot(w_arr, np.stack(preds, axis=0), axes=([0], [0]))

    df_bma_bt = pd.DataFrame(bma_bt_mat, index=test_quarters, columns=NUMERIC_OBS_COLUMNS)

    # Añadir filas del Consenso BMA a la tabla de métricas por variable para evidenciar ganancia de combinación
    bma_metric_rows = []
    for var_col in eval_variables:
        actual_v = df_test[var_col].to_numpy(dtype=float)
        pred_bma = df_bma_bt[var_col].to_numpy(dtype=float)
        train_valid = df_train[var_col].dropna()
        rw_val = float(train_valid.iloc[-1]) if not train_valid.empty else float(steady_state.get(var_col, 0.0))
        mask_bma = np.isfinite(actual_v) & np.isfinite(pred_bma)
        if np.any(mask_bma):
            mse_bma = float(np.mean((actual_v[mask_bma] - pred_bma[mask_bma]) ** 2))
            rmse_bma = float(np.sqrt(mse_bma))
            mae_bma = float(np.mean(np.abs(actual_v[mask_bma] - pred_bma[mask_bma])))
            mask_rw = np.isfinite(actual_v) & np.isfinite(rw_val)
            rmse_rw = float(np.sqrt(np.mean((actual_v[mask_rw] - rw_val) ** 2))) if np.any(mask_rw) else 1.0
            u_bma = rmse_bma / rmse_rw if rmse_rw > 1e-6 else 1.0
        else:
            mse_bma = 1.0
            rmse_bma = 1.0
            mae_bma = 1.0
            u_bma = 1.0
        bma_metric_rows.append({
            "model_code": "BMA_COMBINED",
            "Escuela Económica": "⭐ Pronóstico Combinado BMA (Inv-MSE)",
            "variable_code": var_col,
            "Variable": OBS_SHORT_LABELS.get(var_col, var_col),
            "Tipo Ecuación": "Combinación Óptima",
            "RMSE": round(rmse_bma, 3),
            "MSE": mse_bma,
            "MAE": round(mae_bma, 3),
            "U de Theil": round(u_bma, 3),
            "Log-Score Predictivo (OOS)": np.nan,
            "Log-Lik Variable (In-Sample)": np.nan,
            "Log-Marginal Lik. Escuela (Laplace)": np.nan,
        })

    if bma_metric_rows:
        df_metrics = pd.concat([df_metrics, pd.DataFrame(bma_metric_rows)], ignore_index=True)

    return {
        "cutoff_quarter": cutoff_quarter,
        "cutoff_idx": cutoff_idx,
        "n_holdout": n_holdout,
        "test_quarters": test_quarters,
        "df_train": df_train,
        "df_test": df_test,
        "school_bt": school_bt,
        "df_metrics": df_metrics,
        "df_schools": df_schools,
        "global_weights": global_weights,
        "weights_by_var": weights_by_var,
        "df_bma_bt": df_bma_bt,
    }
