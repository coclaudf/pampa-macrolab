"""
Bloque 2: Regresión Espuria (Granger-Newbold R² > DW) y Cointegración de Engle-Granger
para pares de series I(1) seleccionadas por el usuario.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.stattools import durbin_watson
from statsmodels.tsa.stattools import coint

from .config import TABLE3_COLUMNS


@dataclass
class CointegrationPairResult:
    pair_label: str
    y_name: str
    x_name: str
    n_obs: int
    r2: float
    dw: float
    alert_r2_gt_dw: bool
    eg_stat: float
    eg_pval: float
    beta_slope: float
    alpha_const: float
    aligned_df: pd.DataFrame   # columnas: y, x, fitted, resid


def run_cointegration_pair(
    y: pd.Series,
    x: pd.Series,
    y_label: str,
    x_label: str,
    trend: str = "c",
) -> CointegrationPairResult:
    """
    Ejecuta para un par (y, x) en niveles (transformados):
      1) OLS simple y_t = alpha + beta * x_t + u_t -> R², DW, alerta booleana R² > DW
      2) Test de cointegración de Engle-Granger sobre los residuos -> stat y p-value
    """
    df_pair = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    pair_label = f"{y_label} ~ {x_label}"
    if len(df_pair) < 15:
        return CointegrationPairResult(
            pair_label=pair_label,
            y_name=y_label,
            x_name=x_label,
            n_obs=len(df_pair),
            r2=np.nan,
            dw=np.nan,
            alert_r2_gt_dw=False,
            eg_stat=np.nan,
            eg_pval=np.nan,
            beta_slope=np.nan,
            alpha_const=np.nan,
            aligned_df=df_pair,
        )

    X = sm.add_constant(df_pair["x"], has_constant="add")
    ols = sm.OLS(df_pair["y"], X).fit()
    r2 = float(ols.rsquared)
    dw = float(durbin_watson(ols.resid))
    alert = bool(r2 > dw)

    try:
        eg_stat, eg_pval, _ = coint(df_pair["y"], df_pair["x"], trend=trend, autolag="AIC")
        eg_stat = float(eg_stat)
        eg_pval = float(eg_pval)
    except Exception:
        eg_stat, eg_pval = np.nan, np.nan

    df_pair["fitted"] = ols.fittedvalues
    df_pair["resid"] = ols.resid

    return CointegrationPairResult(
        pair_label=pair_label,
        y_name=y_label,
        x_name=x_label,
        n_obs=len(df_pair),
        r2=round(r2, 4),
        dw=round(dw, 4),
        alert_r2_gt_dw=alert,
        eg_stat=round(eg_stat, 4) if not np.isnan(eg_stat) else np.nan,
        eg_pval=round(eg_pval, 4) if not np.isnan(eg_pval) else np.nan,
        beta_slope=round(float(ols.params.iloc[1]), 4),
        alpha_const=round(float(ols.params.iloc[0]), 4),
        aligned_df=df_pair,
    )


def build_table3(results: List[CointegrationPairResult]) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for r in results:
        rows.append({
            "Par": r.pair_label,
            "R2": r.r2,
            "DW": r.dw,
            "Alerta_R2_mayor_DW": r.alert_r2_gt_dw,
            "Engle_Granger_pval": r.eg_pval,
        })
    return pd.DataFrame(rows, columns=TABLE3_COLUMNS)
