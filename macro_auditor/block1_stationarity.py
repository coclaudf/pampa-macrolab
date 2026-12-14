"""
Bloque 1: Diagnóstico de Estacionariedad y Quiebres Estructurales.
Incluye:
  - ADF (constante 'c' y constante + tendencia 'ct')
  - KPSS (constante 'c' y constante + tendencia 'ct')
  - DF-GLS (Elliott-Rothenberg-Stock vía arch.unitroot.DFGLS, stat y valor crítico 5%)
  - Zivot-Andrews (stat, p-value y fecha exacta del quiebre estructural)
  - Veredicto sugerido (I(0) / I(1) / Ambigua)
"""
from __future__ import annotations

import warnings
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from arch.unitroot import DFGLS
from statsmodels.tsa.stattools import adfuller, kpss, zivot_andrews

from .config import TABLE1_COLUMNS
from .preprocessing import PreparedSeries


def _format_break_date(index: pd.Index, bp_idx: int) -> str:
    if bp_idx < 0 or bp_idx >= len(index):
        return "N/A"
    val = index[bp_idx]
    if isinstance(val, pd.Timestamp):
        return val.strftime("%Y-%m-%d")
    return str(val)


def _suggest_verdict(
    adf_pval: float,
    kpss_pval: float,
    dfgls_stat: float,
    dfgls_crit5: float,
) -> str:
    """
    Regla combinada estándar:
      - ADF p < 0.05 (y/o DF-GLS < crit 5%) + KPSS p >= 0.05 -> I(0)
      - ADF p >= 0.05 (y DF-GLS >= crit 5%) + KPSS p < 0.05  -> I(1)
      - Resto de combinaciones contradictorias               -> Ambigua
    """
    if np.isnan(adf_pval) or np.isnan(kpss_pval):
        return "Ambigua"

    adf_i0 = adf_pval < 0.05
    kpss_i0 = kpss_pval >= 0.05
    dfgls_i0 = (not np.isnan(dfgls_stat) and not np.isnan(dfgls_crit5) and dfgls_stat < dfgls_crit5)

    if adf_i0 and kpss_i0:
        return "I(0)"
    if (not adf_i0) and (not kpss_i0) and (not dfgls_i0):
        return "I(1)"
    if dfgls_i0 and kpss_i0:
        return "I(0)"
    if (not adf_i0) and (not kpss_i0) and dfgls_i0:
        return "Ambigua"
    return "Ambigua"


def run_stationarity_single(
    series: pd.Series,
    series_name: str,
    transform_label: str,
    specs: Tuple[str, ...] = ("c", "ct"),
    run_adf: bool = True,
    run_kpss: bool = True,
    run_dfgls: bool = True,
    run_za: bool = True,
) -> List[Dict[str, object]]:
    """
    Corre la batería de estacionariedad sobre una serie dada para cada especificación ('c', 'ct').
    Devuelve una lista de diccionarios alineados con TABLE1_COLUMNS.
    """
    s = series.dropna().astype(float)
    rows: List[Dict[str, object]] = []
    if len(s) < 12:
        for spec in specs:
            rows.append({
                "Serie": series_name,
                "Transformación": transform_label,
                "Especificación": "Constante (c)" if spec == "c" else "Constante + Tendencia (ct)",
                "ADF_stat": np.nan,
                "ADF_pval": np.nan,
                "KPSS_stat": np.nan,
                "KPSS_pval": np.nan,
                "DFGLS_stat": np.nan,
                "DFGLS_crit_5pct": np.nan,
                "ZA_stat": np.nan,
                "ZA_pval": np.nan,
                "ZA_fecha_quiebre": "Muestra < 12",
                "Veredicto_sugerido": "Ambigua",
            })
        return rows

    vals = s.to_numpy(dtype=float)

    for spec in specs:
        spec_label = "Constante (c)" if spec == "c" else "Constante + Tendencia (ct)"
        adf_stat, adf_pval = np.nan, np.nan
        kpss_stat, kpss_pval = np.nan, np.nan
        dfgls_stat, dfgls_crit5 = np.nan, np.nan
        za_stat, za_pval, za_date = np.nan, np.nan, "N/A"

        if run_adf:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    adf_res = adfuller(vals, regression=spec, autolag="AIC")
                adf_stat = round(float(adf_res[0]), 4)
                adf_pval = round(float(adf_res[1]), 4)
            except Exception:
                pass

        if run_kpss:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    kpss_res = kpss(vals, regression=spec, nlags="auto")
                kpss_stat = round(float(kpss_res[0]), 4)
                kpss_pval = round(float(kpss_res[1]), 4)
            except Exception:
                pass

        if run_dfgls:
            try:
                dfgls_res = DFGLS(s, trend=spec)
                dfgls_stat = round(float(dfgls_res.stat), 4)
                dfgls_crit5 = round(float(dfgls_res.critical_values["5%"]), 4)
            except Exception:
                pass

        if run_za and len(s) >= 20:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    za_res = zivot_andrews(vals, regression=spec, autolag="AIC")
                za_stat = round(float(za_res[0]), 4)
                za_pval = round(float(za_res[1]), 4)
                bp_idx = int(za_res[4])
                za_date = _format_break_date(s.index, bp_idx)
            except Exception:
                za_date = "N/A"

        verdict = _suggest_verdict(adf_pval, kpss_pval, dfgls_stat, dfgls_crit5)
        rows.append({
            "Serie": series_name,
            "Transformación": transform_label,
            "Especificación": spec_label,
            "ADF_stat": adf_stat,
            "ADF_pval": adf_pval,
            "KPSS_stat": kpss_stat,
            "KPSS_pval": kpss_pval,
            "DFGLS_stat": dfgls_stat,
            "DFGLS_crit_5pct": dfgls_crit5,
            "ZA_stat": za_stat,
            "ZA_pval": za_pval,
            "ZA_fecha_quiebre": za_date,
            "Veredicto_sugerido": verdict,
        })

    return rows


def run_stationarity_battery(
    prepared: PreparedSeries,
    include_transformed: bool = True,
    include_differenced: bool = True,
    include_hp_cycle: bool = False,
    include_hamilton_cycle: bool = False,
    specs: Tuple[str, ...] = ("c", "ct"),
    run_adf: bool = True,
    run_kpss: bool = True,
    run_dfgls: bool = True,
    run_za: bool = True,
) -> pd.DataFrame:
    """
    Corre el Bloque 1 sobre la serie transformada y, opcionalmente, vuelve a correrlo
    sobre la serie diferenciada y sobre las brechas cíclicas HP y Hamilton.
    Devuelve un DataFrame con el esquema exacto de Tabla 1.
    """
    all_rows: List[Dict[str, object]] = []

    if include_transformed:
        all_rows.extend(
            run_stationarity_single(
                prepared.transformed,
                series_name=prepared.name,
                transform_label=prepared.transform_label,
                specs=specs,
                run_adf=run_adf,
                run_kpss=run_kpss,
                run_dfgls=run_dfgls,
                run_za=run_za,
            )
        )

    if include_differenced and prepared.diff_order > 0 and len(prepared.differenced) >= 12:
        diff_lbl = f"Δ^{prepared.diff_order} {prepared.transform_label}" if prepared.diff_order > 1 else f"Δ {prepared.transform_label}"
        all_rows.extend(
            run_stationarity_single(
                prepared.differenced,
                series_name=prepared.name,
                transform_label=diff_lbl,
                specs=specs,
                run_adf=run_adf,
                run_kpss=run_kpss,
                run_dfgls=run_dfgls,
                run_za=run_za,
            )
        )

    if include_hp_cycle and prepared.hp_cycle is not None and len(prepared.hp_cycle) >= 12:
        all_rows.extend(
            run_stationarity_single(
                prepared.hp_cycle,
                series_name=prepared.name,
                transform_label=f"Brecha HP ({prepared.transform_label})",
                specs=("c",),
                run_adf=run_adf,
                run_kpss=run_kpss,
                run_dfgls=run_dfgls,
                run_za=run_za,
            )
        )

    if include_hamilton_cycle and prepared.hamilton_cycle is not None and len(prepared.hamilton_cycle) >= 12:
        all_rows.extend(
            run_stationarity_single(
                prepared.hamilton_cycle,
                series_name=prepared.name,
                transform_label=f"Brecha Hamilton ({prepared.transform_label})",
                specs=("c",),
                run_adf=run_adf,
                run_kpss=run_kpss,
                run_dfgls=run_dfgls,
                run_za=run_za,
            )
        )

    return pd.DataFrame(all_rows, columns=TABLE1_COLUMNS)
