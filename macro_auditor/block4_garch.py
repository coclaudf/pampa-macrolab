"""
Bloque 4 (Condicional): Modelado de Volatilidad Condicional GARCH(1,1) y variantes
asimétricas (GJR-GARCH o EGARCH) cuando ARCH-LM tiene p-value < 0.05 (o activación manual).
Incluye diagnóstico post-GARCH (Ljung-Box y ARCH-LM sobre residuos estandarizados al cuadrado)
y armado de la Tabla 2 obligatoria.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from arch import arch_model
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch

from .block3_residuals import ResidualAuditResult
from .config import FREQ_PARAMS, TABLE2_COLUMNS


@dataclass
class GarchFitResult:
    executed: bool
    reason: str
    garch_alpha: float
    garch_beta: float
    garch_sum: float
    asym_variant: str                    # "GJR-GARCH" | "EGARCH"
    asym_param: float                    # gamma[1]
    asym_alpha: float
    asym_beta: float
    post_lb_pval: float
    post_arch_pval: float
    cond_vol_garch: Optional[pd.Series] = None
    cond_vol_asym: Optional[pd.Series] = None
    std_resid_sq: Optional[pd.Series] = None
    scale_factor: float = 1.0


def _fit_single_garch(
    resid: pd.Series,
    freq: str = "M",
    asym_variant: str = "GJR-GARCH",
    force_run: bool = False,
    triggered: bool = False,
) -> GarchFitResult:
    if not triggered and not force_run:
        return GarchFitResult(
            executed=False,
            reason="ARCH-LM p ≥ 0.05 en rezagos 1, 5 y 10 (homocedasticidad no rechazada).",
            garch_alpha=np.nan,
            garch_beta=np.nan,
            garch_sum=np.nan,
            asym_variant=asym_variant,
            asym_param=np.nan,
            asym_alpha=np.nan,
            asym_beta=np.nan,
            post_lb_pval=np.nan,
            post_arch_pval=np.nan,
        )

    r = resid.dropna().astype(float)
    if len(r) < 30:
        return GarchFitResult(
            executed=False,
            reason=f"Muestra insuficiente ({len(r)} obs; mínimo recomendado 30) para estimar GARCH.",
            garch_alpha=np.nan,
            garch_beta=np.nan,
            garch_sum=np.nan,
            asym_variant=asym_variant,
            asym_param=np.nan,
            asym_alpha=np.nan,
            asym_beta=np.nan,
            post_lb_pval=np.nan,
            post_arch_pval=np.nan,
        )

    # Reescalar automáticamente si la desviación estándar es muy chica (ej. diferencias logarítmicas ~0.01)
    std_r = float(r.std())
    scale = 100.0 if (std_r > 0 and std_r < 0.2) else 1.0
    r_scaled = r * scale

    g_alpha = g_beta = g_sum = np.nan
    a_param = a_alpha = a_beta = np.nan
    post_lb = post_arch = np.nan
    cond_vol_g = None
    cond_vol_a = None
    std_resid_sq = None

    # 1) GARCH(1,1) simétrico
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            am_g = arch_model(r_scaled, mean="Zero", vol="GARCH", p=1, o=0, q=1, dist="normal", rescale=False)
            res_g = am_g.fit(disp="off")
        g_alpha = round(float(res_g.params.get("alpha[1]", np.nan)), 4)
        g_beta = round(float(res_g.params.get("beta[1]", np.nan)), 4)
        g_sum = round(g_alpha + g_beta, 4) if (not np.isnan(g_alpha) and not np.isnan(g_beta)) else np.nan
        cond_vol_g = (res_g.conditional_volatility / scale).rename("vol_GARCH(1,1)")
        std_res = pd.Series(res_g.std_resid, index=r.index).dropna()
        std_resid_sq = (std_res ** 2).rename("std_resid_sq")

        # Re-correr Ljung-Box y ARCH-LM sobre residuos estandarizados al cuadrado
        fp = FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])
        lb_lag = int(fp["lb_lags"][1])  # rezago medio (12 mensual / 8 trimestral)
        if len(std_resid_sq) > lb_lag + 2:
            post_lb = round(float(acorr_ljungbox(std_resid_sq, lags=[lb_lag], return_df=True)["lb_pvalue"].iloc[0]), 4)
        if len(std_res) > 10:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                _, p_arch, _, _ = het_arch(std_res, nlags=5)
            post_arch = round(float(p_arch), 4)
    except Exception:
        pass

    # 2) Variante asimétrica: GJR-GARCH(1,1,1) o EGARCH(1,1,1)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if asym_variant.upper() == "EGARCH":
                am_a = arch_model(r_scaled, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="normal", rescale=False)
            else:
                am_a = arch_model(r_scaled, mean="Zero", vol="GARCH", p=1, o=1, q=1, dist="normal", rescale=False)
            res_a = am_a.fit(disp="off")
        a_alpha = round(float(res_a.params.get("alpha[1]", np.nan)), 4)
        a_beta = round(float(res_a.params.get("beta[1]", np.nan)), 4)
        a_param = round(float(res_a.params.get("gamma[1]", np.nan)), 4)
        cond_vol_a = (res_a.conditional_volatility / scale).rename(f"vol_{asym_variant}")
    except Exception:
        pass

    reason = (
        "Disparado automáticamente (ARCH-LM p < 0.05)."
        if triggered
        else "Ejecutado manualmente por el usuario (ARCH-LM p ≥ 0.05)."
    )

    return GarchFitResult(
        executed=True,
        reason=reason,
        garch_alpha=g_alpha,
        garch_beta=g_beta,
        garch_sum=g_sum,
        asym_variant=asym_variant,
        asym_param=a_param,
        asym_alpha=a_alpha,
        asym_beta=a_beta,
        post_lb_pval=post_lb,
        post_arch_pval=post_arch,
        cond_vol_garch=cond_vol_g,
        cond_vol_asym=cond_vol_a,
        std_resid_sq=std_resid_sq,
        scale_factor=scale,
    )


def run_garch_conditional(
    audit: ResidualAuditResult,
    asym_variant: str = "GJR-GARCH",
    force_run: bool = False,
) -> GarchFitResult:
    return _fit_single_garch(
        resid=audit.residuals,
        freq=audit.freq,
        asym_variant=asym_variant,
        force_run=force_run,
        triggered=audit.triggers_garch,
    )


def build_table2(
    pairs: List[Tuple[ResidualAuditResult, GarchFitResult]],
) -> pd.DataFrame:
    """
    Construye la Tabla 2 obligatoria (Auditoría de residuos + GARCH condicional).
    """
    rows: List[Dict[str, object]] = []
    for audit, garch in pairs:
        rows.append({
            "Modelo": audit.model_label,
            "Rezagos_AIC": audit.lag_aic,
            "Rezagos_BIC": audit.lag_bic,
            "LB_pval_corto": audit.lb_pval_short,
            "LB_pval_medio": audit.lb_pval_mid,
            "LB_pval_largo": audit.lb_pval_long,
            "JB_pval": audit.jb_pval,
            "Skewness": audit.skewness,
            "Kurtosis": audit.kurtosis,
            "ARCH_LM_pval_1": audit.arch_lm_pval_1,
            "ARCH_LM_pval_5": audit.arch_lm_pval_5,
            "ARCH_LM_pval_10": audit.arch_lm_pval_10,
            "GARCH_alpha": garch.garch_alpha if garch.executed else np.nan,
            "GARCH_beta": garch.garch_beta if garch.executed else np.nan,
            "GARCH_suma": garch.garch_sum if garch.executed else np.nan,
            "GARCH_asimetria": garch.asym_param if garch.executed else np.nan,
            "PostGARCH_LB_pval": garch.post_lb_pval if garch.executed else np.nan,
            "PostGARCH_ARCH_pval": garch.post_arch_pval if garch.executed else np.nan,
        })
    return pd.DataFrame(rows, columns=TABLE2_COLUMNS)
