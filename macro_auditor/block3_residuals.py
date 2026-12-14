"""
Bloque 3: Auditoría de Residuos sobre modelos de prueba ARIMA univariados o VAR multivariados.
Incluye:
  - Selección de rezagos mediante AIC, BIC y HQIC
  - Test de Ljung-Box (rezagos 6, 12, 24 mensual; 4, 8, 12 trimestral)
  - Test de Jarque-Bera, Asimetría (Skewness) y Curtosis (Kurtosis, Normal=3)
  - Test ARCH-LM de Engle (rezagos 1, 5 y 10)
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.tsa.api import VAR
from statsmodels.tsa.arima.model import ARIMA

from .config import ARCH_LM_LAGS, FREQ_PARAMS


@dataclass
class ResidualAuditResult:
    model_label: str
    model_type: str              # "ARIMA" | "VAR"
    freq: str
    selected_lag: int
    lag_aic: int
    lag_bic: int
    lag_hqic: int
    lag_table: pd.DataFrame      # Tabla de criterios AIC/BIC/HQIC por rezago
    residuals: pd.Series         # Serie de residuos (en VAR, por variable objetivo)
    lb_lags: Tuple[int, int, int]
    lb_pval_short: float
    lb_pval_mid: float
    lb_pval_long: float
    jb_stat: float
    jb_pval: float
    skewness: float
    kurtosis: float              # Curtosis Pearson (Normal = 3.0)
    arch_lm_pval_1: float
    arch_lm_pval_5: float
    arch_lm_pval_10: float
    triggers_garch: bool         # True si algún ARCH-LM p-value < 0.05
    extra_notes: List[str] = field(default_factory=list)


def _audit_residual_series(
    resid: pd.Series,
    freq: str,
) -> Dict[str, object]:
    r = resid.dropna().astype(float)
    n = len(r)
    fp = FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])
    lb_lags = tuple(int(x) for x in fp["lb_lags"])

    # Ljung-Box (proteger cuando la muestra es más corta que el rezago máximo)
    lb_pvals = []
    for lg in lb_lags:
        if n > lg + 2:
            try:
                lb_df = acorr_ljungbox(r, lags=[lg], return_df=True)
                lb_pvals.append(round(float(lb_df["lb_pvalue"].iloc[0]), 4))
            except Exception:
                lb_pvals.append(np.nan)
        else:
            lb_pvals.append(np.nan)

    # Jarque-Bera, Skewness, Kurtosis (Pearson: fisher=False -> Normal = 3.0)
    if n >= 8:
        jb_stat, jb_pval = stats.jarque_bera(r)
        skew = float(stats.skew(r, bias=False))
        kurt = float(stats.kurtosis(r, fisher=False, bias=False))
    else:
        jb_stat, jb_pval, skew, kurt = np.nan, np.nan, np.nan, np.nan

    # ARCH-LM en rezagos 1, 5 y 10
    arch_pvals = []
    for lg in ARCH_LM_LAGS:
        if n > lg + 5:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    _, pval, _, _ = het_arch(r, nlags=lg)
                arch_pvals.append(round(float(pval), 4))
            except Exception:
                arch_pvals.append(np.nan)
        else:
            arch_pvals.append(np.nan)

    triggers_garch = any((not np.isnan(p)) and (p < 0.05) for p in arch_pvals)

    return {
        "lb_lags": lb_lags,
        "lb_pval_short": lb_pvals[0],
        "lb_pval_mid": lb_pvals[1],
        "lb_pval_long": lb_pvals[2],
        "jb_stat": round(float(jb_stat), 4) if not np.isnan(jb_stat) else np.nan,
        "jb_pval": round(float(jb_pval), 4) if not np.isnan(jb_pval) else np.nan,
        "skewness": round(skew, 4) if not np.isnan(skew) else np.nan,
        "kurtosis": round(kurt, 4) if not np.isnan(kurt) else np.nan,
        "arch_lm_pval_1": arch_pvals[0],
        "arch_lm_pval_5": arch_pvals[1],
        "arch_lm_pval_10": arch_pvals[2],
        "triggers_garch": triggers_garch,
    }


def run_arima_audit(
    series: pd.Series,
    series_label: str,
    freq: str = "M",
    d: int = 0,
    q: int = 0,
    max_p: Optional[int] = None,
    criterion: str = "BIC",
    forced_p: Optional[int] = None,
) -> ResidualAuditResult:
    """
    Ajusta modelos ARIMA(p, d, q) para p = 1..max_p, selecciona el orden óptimo
    por AIC/BIC/HQIC (o usa forced_p) y audita los residuos.
    """
    s = series.dropna().astype(float)
    fp = FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])
    max_p_eff = int(max_p) if max_p is not None else int(fp["max_ar_lags"])
    max_p_eff = max(1, min(max_p_eff, max(1, len(s) // 5)))

    ic_rows = []
    fitted_models: Dict[int, object] = {}

    for p_ord in range(1, max_p_eff + 1):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = ARIMA(s, order=(p_ord, int(d), int(q))).fit()
            ic_rows.append({
                "Rezago_p": p_ord,
                "AIC": round(float(fit.aic), 3),
                "BIC": round(float(fit.bic), 3),
                "HQIC": round(float(fit.hqic), 3),
            })
            fitted_models[p_ord] = fit
        except Exception:
            continue

    lag_df = pd.DataFrame(ic_rows)
    if lag_df.empty:
        # Fallback AR(1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ARIMA(s, order=(1, int(d), int(q))).fit()
        fitted_models[1] = fit
        lag_df = pd.DataFrame([{"Rezago_p": 1, "AIC": round(float(fit.aic), 3), "BIC": round(float(fit.bic), 3), "HQIC": round(float(fit.hqic), 3)}])

    lag_aic = int(lag_df.loc[lag_df["AIC"].idxmin(), "Rezago_p"])
    lag_bic = int(lag_df.loc[lag_df["BIC"].idxmin(), "Rezago_p"])
    lag_hqic = int(lag_df.loc[lag_df["HQIC"].idxmin(), "Rezago_p"])

    if forced_p is not None and int(forced_p) in fitted_models:
        chosen_p = int(forced_p)
    else:
        crit_map = {"AIC": lag_aic, "BIC": lag_bic, "HQIC": lag_hqic}
        chosen_p = crit_map.get(criterion.upper(), lag_bic)

    best_fit = fitted_models[chosen_p]
    resid = pd.Series(best_fit.resid, index=s.index, name=f"resid_ARIMA({chosen_p},{d},{q})")
    # Descartar las primeras max(d,1) observaciones si hay salto de inicialización
    if int(d) > 0 and len(resid) > int(d) + 5:
        resid = resid.iloc[int(d):]

    diag = _audit_residual_series(resid, freq=freq)
    model_label = f"ARIMA({chosen_p},{d},{q}) — {series_label}"

    return ResidualAuditResult(
        model_label=model_label,
        model_type="ARIMA",
        freq=freq,
        selected_lag=chosen_p,
        lag_aic=lag_aic,
        lag_bic=lag_bic,
        lag_hqic=lag_hqic,
        lag_table=lag_df,
        residuals=resid,
        **diag,
    )


def run_var_audit(
    df_vars: pd.DataFrame,
    freq: str = "M",
    max_lags: Optional[int] = None,
    criterion: str = "BIC",
    forced_lag: Optional[int] = None,
) -> List[ResidualAuditResult]:
    """
    Ajusta un VAR(p) multivariado sobre las columnas de df_vars, selecciona el
    rezago por AIC/BIC/HQIC y devuelve la auditoría de residuos para cada ecuación.
    """
    df_clean = df_vars.dropna().astype(float)
    k = df_clean.shape[1]
    n = len(df_clean)
    fp = FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])
    max_l = int(max_lags) if max_lags is not None else min(int(fp["max_ar_lags"]), 8)
    # Limitar rezago máximo para mantener grados de libertad: n - k*p - 1 > 10
    max_feasible = max(1, min(max_l, (n - 12) // max(k + 1, 2)))

    var_model = VAR(df_clean)
    ic_rows = []
    for p_ord in range(1, max_feasible + 1):
        try:
            res_p = var_model.fit(p_ord)
            ic_rows.append({
                "Rezago_p": p_ord,
                "AIC": round(float(res_p.aic), 4),
                "BIC": round(float(res_p.bic), 4),
                "HQIC": round(float(res_p.hqic), 4),
            })
        except Exception:
            continue

    lag_df = pd.DataFrame(ic_rows)
    if lag_df.empty:
        lag_aic = lag_bic = lag_hqic = chosen_p = 1
        lag_df = pd.DataFrame([{"Rezago_p": 1, "AIC": np.nan, "BIC": np.nan, "HQIC": np.nan}])
    else:
        lag_aic = int(lag_df.loc[lag_df["AIC"].idxmin(), "Rezago_p"])
        lag_bic = int(lag_df.loc[lag_df["BIC"].idxmin(), "Rezago_p"])
        lag_hqic = int(lag_df.loc[lag_df["HQIC"].idxmin(), "Rezago_p"])
        if forced_lag is not None and 1 <= int(forced_lag) <= max_feasible:
            chosen_p = int(forced_lag)
        else:
            crit_map = {"AIC": lag_aic, "BIC": lag_bic, "HQIC": lag_hqic}
            chosen_p = crit_map.get(criterion.upper(), lag_bic)

    fit_var = var_model.fit(chosen_p)
    results: List[ResidualAuditResult] = []
    for col in df_clean.columns:
        resid = fit_var.resid[col].rename(f"resid_VAR({chosen_p})_{col}")
        diag = _audit_residual_series(resid, freq=freq)
        results.append(
            ResidualAuditResult(
                model_label=f"VAR({chosen_p}) [ec: {col}]",
                model_type="VAR",
                freq=freq,
                selected_lag=chosen_p,
                lag_aic=lag_aic,
                lag_bic=lag_bic,
                lag_hqic=lag_hqic,
                lag_table=lag_df,
                residuals=resid,
                **diag,
            )
        )

    return results
