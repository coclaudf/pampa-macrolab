"""
Preprocesamiento, transformación por tipo de variable, desestacionalización (STL),
diferenciación y filtros de ciclo-tendencia (Hodrick-Prescott y Hamilton 2018).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.filters.hp_filter import hpfilter
from statsmodels.tsa.seasonal import STL

from .config import FREQ_PARAMS, KNOWN_LEVEL_VARS, KNOWN_LOG_VARS


@dataclass
class PreparedSeries:
    name: str
    freq: str
    raw: pd.Series
    transformed: pd.Series
    differenced: pd.Series
    transform_mode: str          # "log" | "level"
    transform_label: str         # ej. "ln(x)" | "Nivel" | "ln(x) + STL"
    seasonal_adjusted: bool
    diff_order: int
    hp_trend: Optional[pd.Series] = None
    hp_cycle: Optional[pd.Series] = None
    hamilton_trend: Optional[pd.Series] = None
    hamilton_cycle: Optional[pd.Series] = None
    notes: Tuple[str, ...] = ()


def recommend_transform(series_name: str, series: pd.Series) -> Tuple[str, str]:
    """
    Recomienda 'log' (cantidades/niveles positivos) o 'level' (tasas/%/negativas)
    junto con una justificación breve para mostrar al usuario.
    """
    s = series.dropna()
    if len(s) == 0:
        return "level", "Serie vacía."

    has_non_positive = bool((s <= 0).any())
    low_name = series_name.lower().strip()

    if has_non_positive:
        return "level", "Contiene valores ≤ 0: se mantiene en niveles (sin logaritmo)."
    if low_name in KNOWN_LEVEL_VARS:
        return "level", "Clasificada como tasa/porcentaje/riesgo/brecha: se mantiene en niveles."
    if low_name in KNOWN_LOG_VARS:
        return "log", "Clasificada como cantidad, índice o nivel de precios positivo: se aplica ln(x)."

    # Heurística por palabras clave para planillas externas del usuario
    level_keywords = ("tasa", "rate", "ipc_m", "inf", "pct", "var", "brecha", "embi", "fisc", "saldo", "crec", "yoy", "mom", "qoq", "desemp")
    if any(k in low_name for k in level_keywords):
        return "level", "Nombre asociado a tasa/variación/saldo: se sugiere mantener en niveles."

    return "log", "Serie estrictamente positiva de nivel/índice: se sugiere aplicar ln(x)."


def apply_seasonal_adjustment_stl(series: pd.Series, freq: str = "M") -> Tuple[pd.Series, str]:
    """
    Desestacionalización robusta mediante STL (Seasonal-Trend decomposition using Loess).
    """
    period = int(FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])["periods_per_year"])
    s = series.dropna().astype(float)
    if len(s) < max(2 * period + 1, 10):
        return s.copy(), f"Muestra corta ({len(s)} obs) para STL con período {period}: se conserva sin ajuste."
    res = STL(s, period=period, robust=True).fit()
    sa = (s - res.seasonal).rename(s.name)
    return sa, f"Desestacionalizada vía STL robusto (período={period})."


def compute_hp_filter(series: pd.Series, freq: str = "M", lamb: Optional[float] = None) -> Tuple[pd.Series, pd.Series]:
    """
    Filtro Hodrick-Prescott:
      - Trimestral: lambda = 1600
      - Mensual:    lambda = 129600
    """
    s = series.dropna().astype(float)
    lam = float(lamb) if lamb is not None else float(FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])["hp_lambda"])
    cycle, trend = hpfilter(s, lamb=lam)
    cycle.name = f"{s.name}_hp_cycle"
    trend.name = f"{s.name}_hp_trend"
    return trend, cycle


def compute_hamilton_filter(
    series: pd.Series,
    freq: str = "M",
    h: Optional[int] = None,
    p: Optional[int] = None,
) -> Tuple[pd.Series, pd.Series]:
    """
    Filtro de Hamilton (2018):
      y_{t+h} = beta_0 + beta_1 y_t + beta_2 y_{t-1} + ... + beta_p y_{t-p+1} + v_{t+h}
      - Trimestral: h = 8,  p = 4
      - Mensual:    h = 24, p = 12
    El residuo v_{t+h} es el componente cíclico (brecha) y el valor ajustado es la tendencia.
    """
    s = series.dropna().astype(float)
    fp = FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])
    h_eff = int(h) if h is not None else int(fp["hamilton_h"])
    p_eff = int(p) if p is not None else int(fp["hamilton_p"])

    min_obs = h_eff + p_eff + 5
    if len(s) < min_obs:
        empty = pd.Series(dtype=float, name=f"{s.name}_ham")
        return empty, empty

    df_reg = pd.DataFrame({"y": s})
    lag_cols = []
    for j in range(p_eff):
        cname = f"lag_{h_eff + j}"
        df_reg[cname] = s.shift(h_eff + j)
        lag_cols.append(cname)
    df_reg = df_reg.dropna()

    X = sm.add_constant(df_reg[lag_cols], has_constant="add")
    ols_res = sm.OLS(df_reg["y"], X).fit()
    trend = ols_res.fittedvalues.rename(f"{s.name}_hamilton_trend")
    cycle = ols_res.resid.rename(f"{s.name}_hamilton_cycle")
    return trend, cycle


def prepare_series(
    raw_series: pd.Series,
    freq: str = "M",
    transform_mode: str = "auto",
    seasonal_adjust: bool = False,
    diff_order: int = 1,
    compute_filters: bool = True,
    hp_lambda: Optional[float] = None,
    hamilton_h: Optional[int] = None,
    hamilton_p: Optional[int] = None,
) -> PreparedSeries:
    """
    Ejecuta el pipeline completo de limpieza y transformación de una serie:
      1) Log natural o Nivel
      2) Desestacionalización STL (opcional)
      3) Diferenciación de orden `diff_order`
      4) Extracción de tendencia y brecha cíclica HP y Hamilton (opcional)
    """
    s_raw = raw_series.dropna().astype(float)
    notes = []

    if transform_mode == "auto":
        mode, reason = recommend_transform(str(s_raw.name), s_raw)
        notes.append(reason)
    else:
        mode = transform_mode
        if mode == "log" and bool((s_raw <= 0).any()):
            mode = "level"
            notes.append("⚠️ Se solicitó ln(x), pero la serie tiene valores ≤ 0; se forzó Nivel.")

    s_work = np.log(s_raw) if mode == "log" else s_raw.copy()
    label = "ln(x)" if mode == "log" else "Nivel"

    sa_applied = False
    if seasonal_adjust:
        s_work, sa_note = apply_seasonal_adjustment_stl(s_work, freq=freq)
        notes.append(sa_note)
        if "STL robusto" in sa_note:
            sa_applied = True
            label = f"{label} + STL"

    s_work.name = s_raw.name

    d_ord = max(0, int(diff_order))
    if d_ord == 0:
        s_diff = s_work.copy()
    else:
        s_diff = s_work.diff(1)
        for _ in range(d_ord - 1):
            s_diff = s_diff.diff(1)
        s_diff = s_diff.dropna()
    s_diff.name = s_raw.name

    hp_tr, hp_cy, ham_tr, ham_cy = None, None, None, None
    if compute_filters and len(s_work) >= 12:
        hp_tr, hp_cy = compute_hp_filter(s_work, freq=freq, lamb=hp_lambda)
        ham_tr, ham_cy = compute_hamilton_filter(s_work, freq=freq, h=hamilton_h, p=hamilton_p)
        if len(ham_cy) == 0:
            notes.append("Filtro de Hamilton omitido por muestra corta para (h, p) configurados.")

    return PreparedSeries(
        name=str(s_raw.name),
        freq=freq,
        raw=s_raw,
        transformed=s_work,
        differenced=s_diff,
        transform_mode=mode,
        transform_label=label,
        seasonal_adjusted=sa_applied,
        diff_order=d_ord,
        hp_trend=hp_tr,
        hp_cycle=hp_cy,
        hamilton_trend=ham_tr,
        hamilton_cycle=ham_cy,
        notes=tuple(notes),
    )
