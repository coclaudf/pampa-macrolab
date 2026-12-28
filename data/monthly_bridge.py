"""
Puente Mensual–Trimestral y Desagregación Temporal para PAMPA-MacroLab v3.4.

Convierte la base mensual argentina (`data/Base_de_datos.csv`, 2004-01 en adelante)
al contrato trimestral maestro de 15 series (`MASTER_COLUMNS`), completa series
pendientes mediante identidades contables y puentes econométricos (EMAE -> PIB,
PIB corriente estimado -> Resultado Primario % PIB, identidad sectorial 0.22/0.78),
y desagrega las proyecciones trimestrales de los modelos a frecuencia mensual
preservando consistencia temporal exacta y comparabilidad frente al REM BCRA.
"""

from __future__ import annotations

import io
import os
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator

from data.dataset_loader import MASTER_COLUMNS, NUMERIC_OBS_COLUMNS

MONTHLY_DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "Base_de_datos.csv",
)

RAW_MONTHLY_REQUIRED = {"fecha", "ipc_m", "tasa_badlar", "tcr"}

MONTHLY_VAR_SPECS: Dict[str, Dict[str, str]] = {
    "ipc_m": {"label": "Inflación Mensual IPC (% m/m)", "short": "IPC Mensual (% m/m)", "unit": "% m/m"},
    "ipc_yoy": {"label": "Inflación Interanual IPC (% a/a)", "short": "IPC Interanual (% a/a)", "unit": "% a/a"},
    "ipc_nucleo_m": {"label": "Inflación Núcleo Mensual (% m/m)", "short": "IPC Núcleo (% m/m)", "unit": "% m/m"},
    "ipc_regulados_m": {"label": "Tarifas y Regulados Mensual (% m/m)", "short": "IPC Regulados (% m/m)", "unit": "% m/m"},
    "ipc_bienes_m": {"label": "Inflación Bienes Mensual (% m/m)", "short": "IPC Bienes (% m/m)", "unit": "% m/m"},
    "ipc_servicios_m": {"label": "Inflación Servicios Mensual (% m/m)", "short": "IPC Servicios (% m/m)", "unit": "% m/m"},
    "emae_yoy": {"label": "EMAE Desestacionalizado (% a/a)", "short": "EMAE (% a/a)", "unit": "% a/a"},
    "pib_nowcast_m": {"label": "Actividad / Puente PIB-EMAE (% a/a)", "short": "PIB / EMAE Nowcast (% a/a)", "unit": "% a/a"},
    "ipi_yoy": {"label": "IPI Manufacturero INDEC (% a/a)", "short": "IPI Manufacturero (% a/a)", "unit": "% a/a"},
    "pib_ind_nowcast_m": {"label": "Industria / Puente VAB-IPI (% a/a)", "short": "VAB Industria / IPI (% a/a)", "unit": "% a/a"},
    "salario_real_yoy": {"label": "Salario Real (% a/a)", "short": "Salario Real (% a/a)", "unit": "% a/a"},
    "m2_real_yoy": {"label": "M2 Privado Real (% a/a)", "short": "M2 Privado Real (% a/a)", "unit": "% a/a"},
    "tcr": {"label": "Tipo de Cambio Real Multilateral (ITCRM)", "short": "TCR Multilateral", "unit": "Índice"},
    "brecha_ccl": {"label": "Brecha Cambiaria CCL vs Oficial (%)", "short": "Brecha CCL (%)", "unit": "%"},
    "tasa_badlar": {"label": "Tasa BADLAR Bancos Privados (% TNA)", "short": "Tasa BADLAR (% TNA)", "unit": "% TNA"},
    "embi": {"label": "Riesgo País EMBI+ Argentina (pb)", "short": "EMBI (pb)", "unit": "pb"},
    "tot": {"label": "Términos de Intercambio (2004=100)", "short": "ToT (Índice)", "unit": "Índice"},
    "reservas_usd_bn": {"label": "Reservas Brutas Internacionales (USD Miles de M)", "short": "Reservas Brutas (USD bn)", "unit": "USD bn"},
    "rin_stock_bn": {"label": "Stock Reservas Netas — RIN (USD Miles de M)", "short": "Stock RIN (USD bn)", "unit": "USD bn"},
    "reservas_var_m": {"label": "Variación Mensual Reservas (USD Miles de M)", "short": "Δ Reservas (USD bn)", "unit": "USD bn"},
    "deuda_bruta_usd": {"label": "Deuda Bruta Administración Central (USD M)", "short": "Deuda Bruta (USD M)", "unit": "USD M"},
}


def read_raw_monthly_csv(csv_source: Union[str, bytes, io.IOBase, pd.DataFrame]) -> pd.DataFrame:
    """
    Lee `Base_de_datos.csv` tolerando delimitador `;` o `,`, separadores de miles `,`
    y columnas vacías finales (`Unnamed: ...`).
    """
    if isinstance(csv_source, pd.DataFrame):
        df = csv_source.copy()
    else:
        if isinstance(csv_source, bytes):
            raw_text = csv_source.decode("utf-8-sig", errors="replace")
        elif hasattr(csv_source, "read"):
            pos = csv_source.tell() if hasattr(csv_source, "tell") else None
            content = csv_source.read()
            if pos is not None and hasattr(csv_source, "seek"):
                try:
                    csv_source.seek(pos)
                except Exception:
                    pass
            raw_text = content.decode("utf-8-sig", errors="replace") if isinstance(content, bytes) else str(content)
        else:
            with open(str(csv_source), "r", encoding="utf-8-sig") as f:
                raw_text = f.read()

        first_line = raw_text.splitlines()[0] if raw_text.splitlines() else ""
        if ";" in first_line:
            df = pd.read_csv(io.StringIO(raw_text), sep=";", thousands=",")
        else:
            df = pd.read_csv(io.StringIO(raw_text))

    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed")]]
    return df


def is_monthly_schema(df_raw: pd.DataFrame) -> bool:
    """Detecta si un DataFrame corresponde al esquema mensual (`fecha`, `ipc_m`, `tasa_badlar`)."""
    cols = {str(c).strip() for c in df_raw.columns}
    return "trimestre" not in cols and RAW_MONTHLY_REQUIRED.issubset(cols)


def load_monthly_dataset(
    csv_source: Union[str, bytes, io.IOBase, pd.DataFrame] = MONTHLY_DEFAULT_PATH,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Carga y estandariza la base mensual, calculando índices acumulados, variaciones interanuales,
    salario real, tasa BCRA = BADLAR, normalización de brecha CCL a puntos porcentuales
    y puente mensual EMAE -> PIB.
    """
    df = read_raw_monthly_csv(csv_source)
    if "fecha" not in df.columns:
        raise ValueError("La base mensual debe contener la columna 'fecha' (ej. '2024-01').")

    df = df.dropna(subset=["fecha"]).copy()
    df["fecha"] = df["fecha"].astype(str).str.strip().str.slice(0, 7)
    df["_dt"] = pd.to_datetime(df["fecha"], format="%Y-%m", errors="coerce")
    df = df.dropna(subset=["_dt"]).sort_values("_dt").reset_index(drop=True)
    df["trimestre"] = df["_dt"].dt.to_period("Q").astype(str)

    num_cols = [c for c in df.columns if c not in ("fecha", "_dt", "trimestre")]
    for c in num_cols:
        if df[c].dtype == object:
            df[c] = (
                df[c]
                .astype(str)
                .str.strip()
                .str.replace(",", "", regex=False)
                .replace({"": np.nan, "nan": np.nan, "NaN": np.nan, "None": np.nan})
            )
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # Normalizar brecha_ccl si está en formato decimal (0.05 -> 5.0 pp)
    brecha_rescaled = False
    if "brecha_ccl" in df.columns and df["brecha_ccl"].notna().any():
        max_abs_b = float(df["brecha_ccl"].abs().max())
        if max_abs_b <= 5.0:
            df["brecha_ccl"] = df["brecha_ccl"] * 100.0
            brecha_rescaled = True

    # Tasa de política mapeada a BADLAR por continuidad de serie histórica 2004-2026
    if "tasa_badlar" in df.columns:
        df["tasa_bcra"] = df["tasa_badlar"]
    elif "tasa_bcra" not in df.columns:
        df["tasa_bcra"] = np.nan

    # Índices de precios acumulados (base 100 en t=-1) y tasas m/m anualizadas e i.a.
    for m_col, idx_col, yoy_col, ann_col in [
        ("ipc_m", "ipc_idx", "ipc_yoy", "ipc_m_ann"),
        ("ipc_nucleo_m", "ipc_nucleo_idx", "ipc_nucleo_yoy", "ipc_nucleo_m_ann"),
        ("ipc_regulados_m", "ipc_regulados_idx", "ipc_regulados_yoy", "ipc_regulados_m_ann"),
        ("ipc_bienes_m", "ipc_bienes_idx", "ipc_bienes_yoy", "ipc_bienes_m_ann"),
        ("ipc_servicios_m", "ipc_servicios_idx", "ipc_servicios_yoy", "ipc_servicios_m_ann"),
    ]:
        if m_col in df.columns:
            rates = df[m_col].fillna(0.0).to_numpy(dtype=float) / 100.0
            df[idx_col] = 100.0 * np.cumprod(1.0 + rates)
            df[yoy_col] = (df[idx_col] / df[idx_col].shift(12) - 1.0) * 100.0
            df[ann_col] = ((1.0 + df[m_col] / 100.0) ** 12 - 1.0) * 100.0
        else:
            df[idx_col] = np.nan
            df[yoy_col] = np.nan
            df[ann_col] = np.nan

    # EMAE y puente OLS mensual -> PIB
    if "emae_desestac" in df.columns:
        df["emae_yoy"] = (df["emae_desestac"] / df["emae_desestac"].shift(12) - 1.0) * 100.0
        df["emae_m_mom"] = (df["emae_desestac"] / df["emae_desestac"].shift(1) - 1.0) * 100.0
    else:
        df["emae_yoy"] = np.nan
        df["emae_m_mom"] = np.nan

    # Ajuste OLS trimestral PIB ~ EMAE_yoy para tener puente calibrado históricamente
    bridge_intercept, bridge_slope, bridge_r, bridge_n = 0.0, 1.0, 1.0, 0
    if "pib_total" in df.columns and "emae_yoy" in df.columns:
        g_fit = df.groupby("trimestre", sort=True)
        fit_df = pd.DataFrame({
            "pib": g_fit["pib_total"].last(),
            "emae_yoy": g_fit["emae_yoy"].mean(),
        }).dropna()
        if len(fit_df) >= 8 and float(fit_df["emae_yoy"].std()) > 1e-6:
            slope, intercept = np.polyfit(fit_df["emae_yoy"], fit_df["pib"], 1)
            bridge_intercept = float(intercept)
            bridge_slope = float(slope)
            bridge_r = float(np.corrcoef(fit_df["emae_yoy"], fit_df["pib"])[0, 1])
            bridge_n = int(len(fit_df))

    df["pib_nowcast_m"] = np.where(
        df["emae_yoy"].notna(),
        bridge_intercept + bridge_slope * df["emae_yoy"],
        np.nan,
    )

    # IPI Manufacturero y puente OLS mensual -> VAB Industria Manufacturera (% i.a.)
    if "ipi_manufacturero" in df.columns:
        df["ipi_yoy"] = (df["ipi_manufacturero"] / df["ipi_manufacturero"].shift(12) - 1.0) * 100.0
        df["ipi_m_mom"] = (df["ipi_manufacturero"] / df["ipi_manufacturero"].shift(1) - 1.0) * 100.0
    else:
        df["ipi_yoy"] = np.nan
        df["ipi_m_mom"] = np.nan

    ipi_intercept, ipi_slope, ipi_r, ipi_n = 0.0, 1.0, 1.0, 0
    pib_ind_was_levels = False
    if "pib_industria" in df.columns and df["pib_industria"].notna().any():
        g_ind = df.groupby("trimestre", sort=True)
        q_ind_raw = g_ind["pib_industria"].last()
        valid_ind_raw = q_ind_raw.dropna()
        if not valid_ind_raw.empty and float(valid_ind_raw.abs().median()) > 200.0:
            pib_ind_was_levels = True
            q_ind_yoy = (q_ind_raw / q_ind_raw.shift(4) - 1.0) * 100.0
        else:
            q_ind_yoy = q_ind_raw

        if "ipi_yoy" in df.columns and df["ipi_yoy"].notna().any():
            q_ipi_m = g_ind["ipi_manufacturero"].mean()
            q_ipi_yoy = (q_ipi_m / q_ipi_m.shift(4) - 1.0) * 100.0
            fit_ind = pd.DataFrame({
                "pib_ind": q_ind_yoy,
                "ipi_yoy": q_ipi_yoy,
            }).dropna()
            if len(fit_ind) >= 8 and float(fit_ind["ipi_yoy"].std()) > 1e-6:
                sl_i, ic_i = np.polyfit(fit_ind["ipi_yoy"], fit_ind["pib_ind"], 1)
                ipi_intercept = float(ic_i)
                ipi_slope = float(sl_i)
                ipi_r = float(np.corrcoef(fit_ind["ipi_yoy"], fit_ind["pib_ind"])[0, 1])
                ipi_n = int(len(fit_ind))

    df["pib_ind_nowcast_m"] = np.where(
        df["ipi_yoy"].notna(),
        ipi_intercept + ipi_slope * df["ipi_yoy"],
        np.nan,
    )

    # Salario real (nivel índice y variación interanual)
    if "salarios_nominal" in df.columns and "ipc_idx" in df.columns:
        df["salario_real_idx"] = (df["salarios_nominal"] / df["ipc_idx"]) * 100.0
        df["salario_real_yoy"] = (df["salario_real_idx"] / df["salario_real_idx"].shift(12) - 1.0) * 100.0
    else:
        df["salario_real_idx"] = np.nan
        df["salario_real_yoy"] = np.nan

    # M2 Privado real (miles de ARS deflactado por ipc_idx -> variación % i.a.)
    if "m2_privado" in df.columns and "ipc_idx" in df.columns:
        df["m2_real_idx"] = (df["m2_privado"] / df["ipc_idx"]) * 100.0
        df["m2_real_yoy"] = (df["m2_real_idx"] / df["m2_real_idx"].shift(12) - 1.0) * 100.0
    else:
        df["m2_real_idx"] = np.nan
        df["m2_real_yoy"] = np.nan

    # REM anualizado como control observacional
    if "rem_ipc_exp" in df.columns:
        df["rem_ipc_exp_ann"] = ((1.0 + df["rem_ipc_exp"] / 100.0) ** 12 - 1.0) * 100.0
    else:
        df["rem_ipc_exp_ann"] = np.nan

    # Reservas brutas en miles de millones de USD y variación mensual
    if "reservas_usd" in df.columns:
        df["reservas_usd_bn"] = df["reservas_usd"] / 1e9
        df["reservas_var_m"] = df["reservas_usd_bn"].diff()
    else:
        df["reservas_usd_bn"] = np.nan
        df["reservas_var_m"] = np.nan

    # Stock de Reservas Internacionales Netas (RIN_Neta_Tesoro, USD millones -> USD miles de millones)
    if "reservas_netas_usd" in df.columns:
        df["rin_stock_bn"] = df["reservas_netas_usd"] / 1000.0
    else:
        df["rin_stock_bn"] = np.nan

    # Resultado primario mensual en miles de millones de ARS
    if "fisc_primario" in df.columns:
        df["fisc_primario_m_bn_ars"] = df["fisc_primario"] / 1000.0
    else:
        df["fisc_primario_m_bn_ars"] = np.nan

    # Detección de discrepancias contables en pib_no_transable del CSV crudo
    nt_discrepancy_count = 0
    nt_max_diff = 0.0
    if {"pib_total", "pib_agro_min", "pib_no_transable"}.issubset(df.columns):
        sub_nt = df[["pib_total", "pib_agro_min", "pib_no_transable"]].dropna()
        if not sub_nt.empty:
            nt_implied = (sub_nt["pib_total"] - 0.22 * sub_nt["pib_agro_min"]) / 0.78
            diffs = (sub_nt["pib_no_transable"] - nt_implied).abs()
            nt_discrepancy_count = int((diffs > 0.25).sum())
            nt_max_diff = float(diffs.max())

    if "ipc_m" in df.columns:
        q_counts = df.groupby("trimestre", sort=True)["ipc_m"].count()
    else:
        q_counts = df.groupby("trimestre", sort=True)["fecha"].count()
    complete_quarters = [str(q) for q, cnt in q_counts.items() if cnt >= 3]
    partial_quarters = [str(q) for q, cnt in q_counts.items() if cnt < 3]

    meta: Dict[str, Any] = {
        "n_months": int(len(df)),
        "first_month": str(df["fecha"].iloc[0]),
        "last_month": str(df["fecha"].iloc[-1]),
        "last_complete_quarter": complete_quarters[-1] if complete_quarters else str(df["trimestre"].iloc[-1]),
        "partial_quarters": partial_quarters,
        "brecha_rescaled": brecha_rescaled,
        "emae_bridge_intercept": round(bridge_intercept, 4),
        "emae_bridge_slope": round(bridge_slope, 4),
        "emae_bridge_corr": round(bridge_r, 4),
        "emae_bridge_n_quarters": bridge_n,
        "ipi_bridge_intercept": round(ipi_intercept, 4),
        "ipi_bridge_slope": round(ipi_slope, 4),
        "ipi_bridge_corr": round(ipi_r, 4),
        "ipi_bridge_n_quarters": ipi_n,
        "pib_industria_was_levels": pib_ind_was_levels,
        "nt_discrepancy_count": nt_discrepancy_count,
        "nt_max_diff_pp": round(nt_max_diff, 2),
    }
    return df, meta


def _compound_ann_from_monthly(series: pd.Series) -> float:
    vals = series.dropna().to_numpy(dtype=float)
    if len(vals) == 0:
        return np.nan
    factor = float(np.prod(1.0 + vals / 100.0))
    if factor <= 0.0:
        return np.nan
    return (factor ** (12.0 / len(vals)) - 1.0) * 100.0


def aggregate_monthly_to_quarterly(
    df_monthly: pd.DataFrame,
    meta: Optional[Dict[str, Any]] = None,
    start_quarter: Optional[str] = "2020Q1",
    end_quarter: Optional[str] = None,
    include_partial_quarter: bool = False,
    fill_formulas: bool = True,
    fill_emae_bridge: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Agrega la base mensual al contrato trimestral de 15 columnas (`MASTER_COLUMNS`).

    Devuelve `(df_quarterly, df_provenance, audit_summary)`:
      - `df_quarterly`: DataFrame trimestral con columnas exactas `MASTER_COLUMNS`.
      - `df_provenance`: Tabla de trazabilidad con el origen de cada celda
        (`"Observado"`, `"Fórmula Contable"`, `"Puente EMAE (OLS)"`, etc.).
      - `audit_summary`: Diccionario con detalles de fórmulas aplicadas y anomalías corregidas.
    """
    if meta is None:
        df_m, meta = load_monthly_dataset(df_monthly)
    else:
        df_m = df_monthly.copy()

    if "trimestre" not in df_m.columns:
        df_m["_dt"] = pd.to_datetime(df_m["fecha"], format="%Y-%m", errors="coerce")
        df_m["trimestre"] = df_m["_dt"].dt.to_period("Q").astype(str)

    quarters_all = sorted(df_m["trimestre"].unique().tolist())
    count_col = "ipc_m" if "ipc_m" in df_m.columns else "fecha"
    q_counts = df_m.groupby("trimestre", sort=True)[count_col].count().to_dict()
    if not include_partial_quarter:
        quarters_all = [q for q in quarters_all if q_counts.get(q, 0) >= 3]

    g = df_m.groupby("trimestre", sort=True)
    q = pd.DataFrame(index=quarters_all)
    q.index.name = "trimestre"
    prov = pd.DataFrame("Observado", index=quarters_all, columns=NUMERIC_OBS_COLUMNS)

    # Series base desde observaciones mensuales
    q["pib_total"] = g["pib_total"].last().reindex(quarters_all) if "pib_total" in df_m.columns else np.nan
    q["pib_agro_min"] = g["pib_agro_min"].last().reindex(quarters_all) if "pib_agro_min" in df_m.columns else np.nan
    q["pib_no_transable"] = (
        g["pib_no_transable"].last().reindex(quarters_all) if "pib_no_transable" in df_m.columns else np.nan
    )
    if "pib_industria" in df_m.columns:
        raw_ind_q = g["pib_industria"].last().reindex(quarters_all)
        valid_ind_q = raw_ind_q.dropna()
        if not valid_ind_q.empty and float(valid_ind_q.abs().median()) > 200.0:
            q["pib_industria"] = (raw_ind_q / raw_ind_q.shift(4) - 1.0) * 100.0
            for qt in quarters_all:
                if pd.notna(q.loc[qt, "pib_industria"]):
                    prov.loc[qt, "pib_industria"] = "Observado (VAB Nivel → % i.a.)"
        else:
            q["pib_industria"] = raw_ind_q
    else:
        q["pib_industria"] = np.nan

    q["pib_corriente"] = g["pib_corriente"].last().reindex(quarters_all) if "pib_corriente" in df_m.columns else np.nan
    q["emae_q"] = g["emae_desestac"].mean().reindex(quarters_all) if "emae_desestac" in df_m.columns else np.nan
    q["emae_yoy"] = (q["emae_q"] / q["emae_q"].shift(4) - 1.0) * 100.0
    q["ipi_q"] = g["ipi_manufacturero"].mean().reindex(quarters_all) if "ipi_manufacturero" in df_m.columns else np.nan
    q["ipi_yoy"] = (q["ipi_q"] / q["ipi_q"].shift(4) - 1.0) * 100.0
    q["ipc_idx_q"] = g["ipc_idx"].mean().reindex(quarters_all)

    q["ipc_total"] = g["ipc_m"].apply(_compound_ann_from_monthly).reindex(quarters_all)
    q["ipc_nucleo"] = (
        g["ipc_nucleo_m"].apply(_compound_ann_from_monthly).reindex(quarters_all)
        if "ipc_nucleo_m" in df_m.columns
        else q["ipc_total"]
    )
    q["ipc_regulados"] = (
        g["ipc_regulados_m"].apply(_compound_ann_from_monthly).reindex(quarters_all)
        if "ipc_regulados_m" in df_m.columns
        else q["ipc_total"]
    )
    q["ipc_bienes"] = (
        g["ipc_bienes_m"].apply(_compound_ann_from_monthly).reindex(quarters_all)
        if "ipc_bienes_m" in df_m.columns
        else q["ipc_nucleo"]
    )
    q["ipc_servicios"] = (
        g["ipc_servicios_m"].apply(_compound_ann_from_monthly).reindex(quarters_all)
        if "ipc_servicios_m" in df_m.columns
        else q["ipc_nucleo"]
    )
    q["tcr"] = g["tcr"].mean().reindex(quarters_all)
    if "tc_oficial" in df_m.columns:
        _tc_q = g["tc_oficial"].mean().reindex(quarters_all)
        q["dep_tc"] = ((_tc_q / _tc_q.shift(1)) ** 4 - 1.0) * 100.0
    else:
        q["dep_tc"] = q["ipc_total"]
    q["brecha_ccl"] = g["brecha_ccl"].mean().reindex(quarters_all)
    q["tasa_bcra"] = g["tasa_bcra"].mean().reindex(quarters_all)
    q["embi"] = g["embi"].mean().reindex(quarters_all)
    q["tot"] = g["tot"].mean().reindex(quarters_all)

    sal_q = g["salario_real_idx"].mean().reindex(quarters_all)
    q["salario_real"] = (sal_q / sal_q.shift(4) - 1.0) * 100.0

    m2_q = g["m2_real_idx"].mean().reindex(quarters_all) if "m2_real_idx" in df_m.columns else pd.Series(np.nan, index=quarters_all)
    q["m2_real_var"] = (m2_q / m2_q.shift(4) - 1.0) * 100.0
    for qt in quarters_all:
        if pd.notna(q.loc[qt, "m2_real_var"]):
            prov.loc[qt, "m2_real_var"] = "Observado (M2 Privado / IPC → % i.a.)"

    res_end_bn = g["reservas_usd_bn"].last().reindex(quarters_all)
    q["reservas_netas_var"] = res_end_bn - res_end_bn.shift(1)

    if "rin_stock_bn" in df_m.columns:
        q["rin_stock_bn"] = g["rin_stock_bn"].last().reindex(quarters_all)
        for qt in quarters_all:
            if pd.notna(q.loc[qt, "rin_stock_bn"]):
                prov.loc[qt, "rin_stock_bn"] = "Observado (RIN_Neta_Tesoro USD mn ÷ 1000)"
    else:
        q["rin_stock_bn"] = np.nan

    # Resultado primario (% PIB) = suma móvil LTM de 4 trimestres (AIF / PIB nominal trimestral INDEC Cuadro 8 ÷ 4)
    # Nota metodológica: INDEC Cuadro 8 (Oferta y Demanda Globales a precios corrientes) reporta el PIB
    # trimestral a valores anualizados (= flujo trimestral × 4) y sin desestacionalizar, al igual que
    # la serie base caja AIF. El cociente LTM 4Q (∑4Q flujos / ∑4Q PIB_corr÷4) elimina el factor de escala ×4
    # y depura la fuerte estacionalidad fiscal de diciembre (aguinaldo / cierre presupuestario).
    fisc_sum = g["fisc_primario"].sum(min_count=1).reindex(quarters_all)
    pib_corr_est_quarters: List[str] = []
    if fill_formulas:
        for i in range(4, len(quarters_all)):
            qt = quarters_all[i]
            if pd.isna(q.loc[qt, "pib_corriente"]):
                q_t4 = quarters_all[i - 4]
                if (
                    pd.notna(q.loc[q_t4, "pib_corriente"])
                    and pd.notna(q.loc[qt, "emae_q"])
                    and pd.notna(q.loc[q_t4, "emae_q"])
                    and float(q.loc[q_t4, "emae_q"]) > 0.0
                    and pd.notna(q.loc[qt, "ipc_idx_q"])
                    and pd.notna(q.loc[q_t4, "ipc_idx_q"])
                    and float(q.loc[q_t4, "ipc_idx_q"]) > 0.0
                ):
                    q.loc[qt, "pib_corriente"] = (
                        float(q.loc[q_t4, "pib_corriente"])
                        * (float(q.loc[qt, "emae_q"]) / float(q.loc[q_t4, "emae_q"]))
                        * (float(q.loc[qt, "ipc_idx_q"]) / float(q.loc[q_t4, "ipc_idx_q"]))
                    )
                    pib_corr_est_quarters.append(qt)

    pib_q_nom = q["pib_corriente"] / 4.0
    valid_fisc_pair = fisc_sum.notna() & pib_q_nom.notna() & (pib_q_nom > 0.0)
    fisc_roll_4q = fisc_sum.where(valid_fisc_pair).rolling(4, min_periods=1).sum()
    pib_q_roll_4q = pib_q_nom.where(valid_fisc_pair).rolling(4, min_periods=1).sum()

    q["fisc_primario"] = np.where(
        valid_fisc_pair & (pib_q_roll_4q > 0.0),
        (fisc_roll_4q / pib_q_roll_4q) * 100.0,
        np.nan,
    )
    for qt in quarters_all:
        if pd.notna(q.loc[qt, "fisc_primario"]):
            if qt in pib_corr_est_quarters:
                prov.loc[qt, "fisc_primario"] = "Fórmula 4Q LTM (AIF / PIB Cuadro 8÷4 Est. EMAE×IPC)"
            else:
                prov.loc[qt, "fisc_primario"] = "Fórmula 4Q LTM (Suma AIF / Suma PIB Cuadro 8÷4)"

    # Deuda Pública Bruta (% PIB) = (deuda_bruta_usd [USD mn] × tc_oficial cierre) / PIB nominal LTM 4Q [ARS mn] × 100
    if "deuda_bruta_usd" in df_m.columns and "tc_oficial" in df_m.columns:
        deuda_usd_end = g["deuda_bruta_usd"].last().reindex(quarters_all)
        tc_end = g["tc_oficial"].last().reindex(quarters_all)
        pib_ltm_all = pib_q_nom.rolling(4, min_periods=4).sum()
        valid_debt = deuda_usd_end.notna() & tc_end.notna() & pib_ltm_all.notna() & (pib_ltm_all > 0.0)
        q["deuda_pib"] = np.where(
            valid_debt,
            (deuda_usd_end * tc_end / pib_ltm_all) * 100.0,
            np.nan,
        )
        for qt in quarters_all:
            if pd.notna(q.loc[qt, "deuda_pib"]):
                if qt in pib_corr_est_quarters:
                    prov.loc[qt, "deuda_pib"] = "Fórmula (Deuda USD × TC cierre / PIB LTM Est. EMAE×IPC)"
                else:
                    prov.loc[qt, "deuda_pib"] = "Fórmula (Deuda USD × TC cierre / PIB LTM 4Q)"
    else:
        q["deuda_pib"] = np.nan

    # Puente sombra EMAE -> PIB Total para trimestres sin publicación oficial aún
    emae_filled_quarters: List[str] = []
    slope = float(meta.get("emae_bridge_slope", 0.9868))
    intercept = float(meta.get("emae_bridge_intercept", 0.0323))
    if fill_emae_bridge:
        for qt in quarters_all:
            if pd.isna(q.loc[qt, "pib_total"]) and pd.notna(q.loc[qt, "emae_yoy"]):
                q.loc[qt, "pib_total"] = intercept + slope * float(q.loc[qt, "emae_yoy"])
                prov.loc[qt, "pib_total"] = f"Puente EMAE (OLS r={meta.get('emae_bridge_corr', 0.99):.3f})"
                emae_filled_quarters.append(qt)

    # Estimar PIB Agro/Minería pendiente (si pib_total ya fue estimado) y corregir identidad No Transable
    agro_filled_quarters: List[str] = []
    for i, qt in enumerate(quarters_all):
        if pd.isna(q.loc[qt, "pib_agro_min"]) and pd.notna(q.loc[qt, "pib_total"]) and fill_emae_bridge:
            prev_agro = float(q.iloc[i - 1]["pib_agro_min"]) if (i > 0 and pd.notna(q.iloc[i - 1]["pib_agro_min"])) else float(q.loc[qt, "pib_total"])
            tot_impulse = 0.0
            if i >= 4 and pd.notna(q.loc[qt, "tot"]) and pd.notna(q.iloc[i - 4]["tot"]) and float(q.iloc[i - 4]["tot"]) > 0:
                tot_pct = (float(q.loc[qt, "tot"]) / float(q.iloc[i - 4]["tot"]) - 1.0) * 100.0
                tot_impulse = 0.08 * tot_pct
            q.loc[qt, "pib_agro_min"] = 0.60 * prev_agro + 0.40 * float(q.loc[qt, "pib_total"]) + tot_impulse
            prov.loc[qt, "pib_agro_min"] = "Puente Agro (AR1 + PIB/EMAE + ToT)"
            agro_filled_quarters.append(qt)

    nt_fixed_quarters: List[str] = []
    if fill_formulas:
        raw_nt = q["pib_no_transable"].copy()
        valid_id = q["pib_total"].notna() & q["pib_agro_min"].notna()
        q.loc[valid_id, "pib_no_transable"] = (
            q.loc[valid_id, "pib_total"] - 0.22 * q.loc[valid_id, "pib_agro_min"]
        ) / 0.78
        for qt in quarters_all:
            if valid_id.loc[qt]:
                if pd.isna(raw_nt.loc[qt]) or abs(float(raw_nt.loc[qt]) - float(q.loc[qt, "pib_no_transable"])) > 0.05:
                    prov.loc[qt, "pib_no_transable"] = "Fórmula Contable (PIB - 0.22·Agro)/0.78"
                    nt_fixed_quarters.append(qt)

    # Puente sombra IPI Manufacturero -> VAB Industria para trimestres pendientes (ej. 2026Q3)
    ipi_filled_quarters: List[str] = []
    ipi_sl = float(meta.get("ipi_bridge_slope", 1.0))
    ipi_ic = float(meta.get("ipi_bridge_intercept", 0.0))
    if fill_emae_bridge:
        for qt in quarters_all:
            if pd.isna(q.loc[qt, "pib_industria"]) and pd.notna(q.loc[qt, "ipi_yoy"]):
                q.loc[qt, "pib_industria"] = ipi_ic + ipi_sl * float(q.loc[qt, "ipi_yoy"])
                prov.loc[qt, "pib_industria"] = f"Puente IPI Manufacturero (OLS r={meta.get('ipi_bridge_corr', 0.99):.3f})"
                ipi_filled_quarters.append(qt)
    if fill_formulas:
        for qt in quarters_all:
            if pd.isna(q.loc[qt, "pib_industria"]) and pd.notna(q.loc[qt, "pib_no_transable"]):
                q.loc[qt, "pib_industria"] = float(q.loc[qt, "pib_no_transable"])
                prov.loc[qt, "pib_industria"] = "Fallback No Transable (sin VAB Ind./IPI)"

    # Marcar tasa_bcra como mapeada de BADLAR
    prov["tasa_bcra"] = "BADLAR (% TNA)"

    # Filtrar ventana solicitada (ej. 2020Q1 .. último trimestre completo)
    q_out = q[NUMERIC_OBS_COLUMNS].copy()
    if start_quarter is not None:
        mask_s = q_out.index >= str(start_quarter)
        q_out = q_out.loc[mask_s]
        prov = prov.loc[mask_s]
    if end_quarter is not None:
        mask_e = q_out.index <= str(end_quarter)
        q_out = q_out.loc[mask_e]
        prov = prov.loc[mask_e]

    q_out = q_out.round(2).reset_index()
    q_out = q_out[MASTER_COLUMNS]
    prov_out = prov.reset_index().rename(columns={"index": "trimestre"})

    audit_summary: Dict[str, Any] = {
        **meta,
        "quarters_out": [str(x) for x in q_out["trimestre"].tolist()],
        "emae_filled_quarters": [x for x in emae_filled_quarters if x in q_out["trimestre"].values],
        "ipi_filled_quarters": [x for x in ipi_filled_quarters if x in q_out["trimestre"].values],
        "agro_filled_quarters": [x for x in agro_filled_quarters if x in q_out["trimestre"].values],
        "pib_corr_est_quarters": [x for x in pib_corr_est_quarters if x in q_out["trimestre"].values],
        "nt_fixed_quarters": [x for x in nt_fixed_quarters if x in q_out["trimestre"].values],
        "remaining_nans": {c: int(q_out[c].isna().sum()) for c in NUMERIC_OBS_COLUMNS if q_out[c].isna().sum() > 0},
    }
    return q_out, prov_out, audit_summary


def estimate_empirical_steady_states(
    df_hist: pd.DataFrame,
    base_ss: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Estima anclas empíricas de equilibrio de largo plazo coherentes con la base de datos activa
    siguiendo el estándar de bancos centrales (mediana del régimen estructural reciente para precios
    relativos e índices de base histórica `tot`/`tcr`, y media muestral larga para crecimiento tendencial).
    """
    ss = dict(base_ss or {})
    if df_hist is None or df_hist.empty:
        return ss

    has_q = "trimestre" in df_hist.columns
    df_reg = df_hist[df_hist["trimestre"].astype(str) >= "2016Q1"] if has_q else df_hist
    if len(df_reg) < 12:
        df_reg = df_hist

    if "tot" in df_reg.columns and df_reg["tot"].notna().any():
        ss["tot_eq"] = round(float(df_reg["tot"].dropna().mean()), 1)
    if "tcr" in df_reg.columns and df_reg["tcr"].notna().any():
        ss["tcr_eq"] = round(float(df_reg["tcr"].dropna().median()), 1)
    if "pib_total" in df_hist.columns and df_hist["pib_total"].notna().sum() >= 20:
        pib_m = float(df_hist["pib_total"].dropna().mean())
        ss["pib_pot_growth"] = round(float(np.clip(pib_m, 1.0, 4.5)), 2)
        if "pib_prim_pot" in ss:
            ss["pib_dom_pot"] = round((ss["pib_pot_growth"] - 0.22 * float(ss["pib_prim_pot"])) / 0.78, 2)
    if "pib_industria" in df_hist.columns and df_hist["pib_industria"].notna().sum() >= 12:
        ind_m = float(df_hist["pib_industria"].dropna().mean())
        ss["pib_ind_pot"] = round(float(np.clip(ind_m, -1.0, 3.0)), 2)
    return ss


def sync_master_from_monthly(
    monthly_path: str = MONTHLY_DEFAULT_PATH,
    master_csv_path: Optional[str] = None,
    start_quarter: str = "2020Q1",
    end_quarter: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Genera y persiste `dataset_maestro_ar.csv` a partir de la base mensual `Base_de_datos.csv`.
    """
    if master_csv_path is None:
        master_csv_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data",
            "dataset_maestro_ar.csv",
        )
    df_m, meta = load_monthly_dataset(monthly_path)
    df_q, prov_q, audit = aggregate_monthly_to_quarterly(
        df_m,
        meta=meta,
        start_quarter=start_quarter,
        end_quarter=end_quarter,
        include_partial_quarter=False,
        fill_formulas=True,
        fill_emae_bridge=True,
    )
    os.makedirs(os.path.dirname(master_csv_path) or ".", exist_ok=True)
    df_q.to_csv(master_csv_path, index=False, encoding="utf-8")
    return df_q, {"audit": audit, "provenance": prov_q, "meta": meta}


def _months_for_quarter(quarter_str: str) -> List[str]:
    p = pd.Period(str(quarter_str).strip(), freq="Q")
    m_start = p.asfreq("M", "start")
    return [str(m_start), str(m_start + 1), str(m_start + 2)]


def _smooth_quarterly_rates_to_monthly(
    anchor_m_rate: float,
    q_ann_rates: np.ndarray,
) -> np.ndarray:
    """
    Interpola suavemente tasas trimestrales anualizadas hacia frecuencia mensual (% m/m)
    garantizando que el compuesto de los 3 meses de cada trimestre reproduzca exactamente
    `(1 + pi_q / 100)**(1/4) - 1`.
    """
    n_q = len(q_ann_rates)
    if n_q == 0:
        return np.array([], dtype=float)

    base_m = ((1.0 + np.maximum(q_ann_rates, -95.0) / 100.0) ** (1.0 / 12.0) - 1.0) * 100.0
    x_pts = np.concatenate([[0.0], np.arange(n_q, dtype=float) * 3.0 + 2.0])
    y_pts = np.concatenate([[anchor_m_rate], base_m])

    if len(x_pts) >= 2:
        interp = PchipInterpolator(x_pts, y_pts, extrapolate=True)
        raw_m = interp(np.arange(1, n_q * 3 + 1, dtype=float))
    else:
        raw_m = np.repeat(base_m, 3)

    # Ajuste multiplicativo por trimestre en factores brutos (1 + r/100) para respetar compuesto exacto
    out = np.empty(n_q * 3, dtype=float)
    for idx_q in range(n_q):
        sl = slice(idx_q * 3, (idx_q + 1) * 3)
        target_q_factor = (1.0 + max(float(q_ann_rates[idx_q]), -95.0) / 100.0) ** 0.25
        gross = np.maximum(1.0 + raw_m[sl] / 100.0, 0.50)
        cur_q_factor = float(np.prod(gross))
        scale = (target_q_factor / cur_q_factor) ** (1.0 / 3.0) if cur_q_factor > 0 else 1.0
        adj_gross = gross * scale
        out[sl] = (adj_gross - 1.0) * 100.0
    return out


def _smooth_quarterly_levels_to_monthly(
    anchor_m_val: float,
    q_vals: np.ndarray,
    preserve_mean: bool = True,
) -> np.ndarray:
    """
    Interpola suavemente promedios trimestrales hacia meses conservando el promedio exacto
    de cada trimestre (método de preservación de media por ajuste aditivo suave).
    """
    n_q = len(q_vals)
    if n_q == 0:
        return np.array([], dtype=float)

    x_pts = np.concatenate([[0.0], np.arange(n_q, dtype=float) * 3.0 + 2.0])
    y_pts = np.concatenate([[anchor_m_val], q_vals])
    interp = PchipInterpolator(x_pts, y_pts, extrapolate=True)
    raw_m = interp(np.arange(1, n_q * 3 + 1, dtype=float))

    if not preserve_mean:
        return raw_m

    out = raw_m.copy()
    for idx_q in range(n_q):
        sl = slice(idx_q * 3, (idx_q + 1) * 3)
        diff = float(q_vals[idx_q]) - float(np.mean(out[sl]))
        out[sl] = out[sl] + diff
    return out


def disaggregate_quarterly_forecasts_to_monthly(
    df_fc_quarterly: pd.DataFrame,
    df_monthly_hist: pd.DataFrame,
    last_complete_quarter: Optional[str] = None,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """
    Desagrega las proyecciones trimestrales (`df_mean_all` de 14 variables, con índice `YYYYQn`)
    a trayectoria mensual (`YYYY-MM`), encadenándola con los últimos meses observados
    (incluyendo meses ya publicados dentro de un trimestre parcial como `2026-10`),
    e incorporando el benchmark del REM BCRA (`rem_ipc_exp`) para control de inflación.
    """
    if df_fc_quarterly is None or df_fc_quarterly.empty:
        return pd.DataFrame()

    df_m = df_monthly_hist.copy()
    if "fecha" not in df_m.columns:
        raise ValueError("Se requiere la columna 'fecha' en el histórico mensual.")

    fut_quarters = [str(q) for q in df_fc_quarterly.index.tolist()]
    if last_complete_quarter is None:
        # Inferir trimestre previo al primer trimestre futuro
        p0 = pd.Period(fut_quarters[0], freq="Q") - 1
        last_complete_quarter = str(p0)

    # Tomar como ancla mensual el último mes perteneciente al último trimestre completo
    hist_anchor_sub = df_m[df_m["trimestre"] <= str(last_complete_quarter)]
    if hist_anchor_sub.empty:
        hist_anchor_sub = df_m
    anchor_row = hist_anchor_sub.iloc[-1]

    months_fut: List[str] = []
    quarters_rep: List[str] = []
    for fq in fut_quarters:
        ms = _months_for_quarter(fq)
        months_fut.extend(ms)
        quarters_rep.extend([fq] * 3)

    # 1) Inflación mensual total, núcleo y regulados (compuesto trimestral exacto)
    ipc_m_fc = _smooth_quarterly_rates_to_monthly(
        float(anchor_row.get("ipc_m", 2.0)),
        df_fc_quarterly["ipc_total"].to_numpy(dtype=float),
    )
    nucleo_m_fc = _smooth_quarterly_rates_to_monthly(
        float(anchor_row.get("ipc_nucleo_m", anchor_row.get("ipc_m", 2.0))),
        df_fc_quarterly["ipc_nucleo"].to_numpy(dtype=float),
    )
    reg_m_fc = _smooth_quarterly_rates_to_monthly(
        float(anchor_row.get("ipc_regulados_m", anchor_row.get("ipc_m", 2.0))),
        df_fc_quarterly["ipc_regulados"].to_numpy(dtype=float),
    )

    # 2) Variables en nivel / tasas medias trimestrales
    def _anchor_val(col: str, fallback_col: Optional[str] = None, default: float = 0.0) -> float:
        for c in (col, fallback_col):
            if c and c in hist_anchor_sub.columns:
                s = hist_anchor_sub[c].dropna()
                if not s.empty:
                    return float(s.iloc[-1])
        return default

    tcr_fc = _smooth_quarterly_levels_to_monthly(
        _anchor_val("tcr", default=100.0), df_fc_quarterly["tcr"].to_numpy(dtype=float)
    )
    brecha_fc = np.maximum(
        0.0,
        _smooth_quarterly_levels_to_monthly(
            _anchor_val("brecha_ccl", default=5.0), df_fc_quarterly["brecha_ccl"].to_numpy(dtype=float)
        ),
    )
    badlar_fc = np.maximum(
        0.0,
        _smooth_quarterly_levels_to_monthly(
            _anchor_val("tasa_badlar", "tasa_bcra", default=22.0), df_fc_quarterly["tasa_bcra"].to_numpy(dtype=float)
        ),
    )
    embi_fc = np.maximum(
        50.0,
        _smooth_quarterly_levels_to_monthly(
            _anchor_val("embi", default=500.0), df_fc_quarterly["embi"].to_numpy(dtype=float)
        ),
    )
    tot_fc = _smooth_quarterly_levels_to_monthly(
        _anchor_val("tot", default=140.0), df_fc_quarterly["tot"].to_numpy(dtype=float)
    )
    sal_yoy_fc = _smooth_quarterly_levels_to_monthly(
        _anchor_val("salario_real_yoy", default=0.0), df_fc_quarterly["salario_real"].to_numpy(dtype=float)
    )
    pib_fc_m = _smooth_quarterly_levels_to_monthly(
        _anchor_val("pib_nowcast_m", default=0.0), df_fc_quarterly["pib_total"].to_numpy(dtype=float)
    )

    # Invertir puente OLS EMAE->PIB para mostrar EMAE interanual implícito
    slope = float((bridge_meta or {}).get("emae_bridge_slope", 0.9868))
    intercept = float((bridge_meta or {}).get("emae_bridge_intercept", 0.0323))
    emae_yoy_fc = (pib_fc_m - intercept) / slope if abs(slope) > 1e-6 else pib_fc_m

    # Reservas: flujo trimestral / 3 suavizado conservando suma del trimestre
    res_q_flows = df_fc_quarterly["reservas_netas_var"].to_numpy(dtype=float)
    res_m_flow = np.repeat(res_q_flows / 3.0, 3)

    # Construir tabla mensual proyectada y sobreescribir con meses ya observados si existen (ej. 2026-10)
    obs_by_fecha = df_m.set_index("fecha")

    out_df = pd.DataFrame({
        "fecha": months_fut,
        "trimestre": quarters_rep,
        "origen": ["Proyectado (Modelo)"] * len(months_fut),
        "ipc_m": ipc_m_fc,
        "ipc_nucleo_m": nucleo_m_fc,
        "ipc_regulados_m": reg_m_fc,
        "emae_yoy": emae_yoy_fc,
        "pib_nowcast_m": pib_fc_m,
        "salario_real_yoy": sal_yoy_fc,
        "tcr": tcr_fc,
        "brecha_ccl": brecha_fc,
        "tasa_badlar": badlar_fc,
        "embi": embi_fc,
        "tot": tot_fc,
        "reservas_var_m": res_m_flow,
    })

    # Anexar REM benchmark donde exista dato observado
    out_df["rem_ipc_exp"] = [
        float(obs_by_fecha.loc[f, "rem_ipc_exp"])
        if (f in obs_by_fecha.index and "rem_ipc_exp" in obs_by_fecha.columns and pd.notna(obs_by_fecha.loc[f, "rem_ipc_exp"]))
        else np.nan
        for f in out_df["fecha"]
    ]

    # Si ya existen observaciones reales en el primer trimestre parcial (ej. 2026-10), preservarlas y marcarlas;
    # si un indicador mensual aún no fue publicado (NaN en Base_de_datos.csv, p. ej. EMAE), dejar NaN y no
    # contaminar la fila "Observado (Trim. Parcial)" con valores invertidos del modelo.
    for idx_r, f_str in enumerate(out_df["fecha"]):
        if f_str in obs_by_fecha.index:
            r_obs = obs_by_fecha.loc[f_str]
            out_df.loc[idx_r, "origen"] = "Observado (Trim. Parcial)"
            for col in ("ipc_m", "ipc_nucleo_m", "ipc_regulados_m", "emae_yoy", "pib_nowcast_m",
                        "salario_real_yoy", "tcr", "brecha_ccl", "tasa_badlar", "embi", "tot", "reservas_var_m"):
                if col in obs_by_fecha.columns and pd.notna(r_obs[col]):
                    out_df.loc[idx_r, col] = float(r_obs[col])
                elif col in ("emae_yoy", "pib_nowcast_m"):
                    out_df.loc[idx_r, col] = np.nan

    # Calcular IPC interanual encadenado desde el último índice observado hasta fin de horizonte
    anchor_idx_series = hist_anchor_sub[["fecha", "ipc_idx"]].dropna().tail(15)
    idx_map: Dict[str, float] = {
        str(r["fecha"]): float(r["ipc_idx"]) for _, r in anchor_idx_series.iterrows()
    }
    prev_idx = float(anchor_row.get("ipc_idx", 100.0))
    ipc_idx_path: List[float] = []
    for _, row in out_df.iterrows():
        cur_idx = prev_idx * (1.0 + float(row["ipc_m"]) / 100.0)
        idx_map[str(row["fecha"])] = cur_idx
        ipc_idx_path.append(cur_idx)
        prev_idx = cur_idx

    # Para meses más antiguos usar df_m completo
    full_idx_map = {
        str(r["fecha"]): float(r["ipc_idx"])
        for _, r in df_m[["fecha", "ipc_idx"]].dropna().iterrows()
    }
    full_idx_map.update(idx_map)

    ipc_yoy_list: List[float] = []
    for f_str, c_idx in zip(out_df["fecha"], ipc_idx_path):
        f_prev12 = str(pd.Period(f_str, freq="M") - 12)
        if f_prev12 in full_idx_map and full_idx_map[f_prev12] > 0:
            ipc_yoy_list.append((c_idx / full_idx_map[f_prev12] - 1.0) * 100.0)
        else:
            ipc_yoy_list.append(np.nan)
    out_df["ipc_yoy"] = ipc_yoy_list

    # Nivel acumulado de reservas (USD Miles de M) encadenado desde último mes disponible
    last_res_bn = float(hist_anchor_sub["reservas_usd_bn"].dropna().iloc[-1]) if hist_anchor_sub["reservas_usd_bn"].notna().any() else 45.0
    res_lvl_list: List[float] = []
    cur_res = last_res_bn
    for _, row in out_df.iterrows():
        f_str = str(row["fecha"])
        if f_str in obs_by_fecha.index and pd.notna(obs_by_fecha.loc[f_str, "reservas_usd_bn"]):
            cur_res = float(obs_by_fecha.loc[f_str, "reservas_usd_bn"])
        else:
            cur_res = max(0.0, cur_res + float(row["reservas_var_m"]))
        res_lvl_list.append(cur_res)
    out_df["reservas_usd_bn"] = res_lvl_list

    out_df["dif_vs_rem_pp"] = np.where(
        out_df["rem_ipc_exp"].notna(),
        out_df["ipc_m"] - out_df["rem_ipc_exp"],
        np.nan,
    )
    return out_df.round(2)


def fill_trailing_nans_with_kalman(
    df_hist: pd.DataFrame,
    comp_forecast: Optional[Dict[str, Any]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Completa cualquier NaN residual (típicamente en el último trimestre por rezagos de publicación)
    usando el estado filtrado de Kalman promedio entre las escuelas activas, para evitar `nan`
    en KPIs, gráficos y matrices de comparación. Devuelve `(df_clean, is_est_mask)`.
    """
    df_clean = df_hist.copy()
    is_est = pd.DataFrame(False, index=df_clean.index, columns=NUMERIC_OBS_COLUMNS)

    # Calcular media del filtro Kalman sobre las 14 observables para cada escuela activa
    kf_mean_mat: Optional[np.ndarray] = None
    if comp_forecast and comp_forecast.get("schools"):
        mats = []
        weights = []
        w_map = comp_forecast.get("weights", {})
        for s_code, s_bundle in comp_forecast["schools"].items():
            kf = s_bundle.get("kalman", {})
            yf = kf.get("y_filt_all")
            if yf is not None and 0 < yf.shape[0] <= len(df_clean) and yf.shape[1] == len(NUMERIC_OBS_COLUMNS):
                if yf.shape[0] == len(df_clean):
                    mats.append(yf)
                else:
                    aligned = np.full((len(df_clean), len(NUMERIC_OBS_COLUMNS)), np.nan, dtype=float)
                    aligned[-yf.shape[0]:, :] = yf
                    mats.append(aligned)
                weights.append(float(w_map.get(s_code, 1.0)))
        if mats:
            w_arr = np.array(weights, dtype=float)
            w_arr = w_arr / np.sum(w_arr)
            kf_mean_mat = np.tensordot(w_arr, np.stack(mats, axis=0), axes=([0], [0]))

    for col_idx, col in enumerate(NUMERIC_OBS_COLUMNS):
        na_mask = df_clean[col].isna()
        if not na_mask.any():
            continue
        is_est.loc[na_mask, col] = True
        if kf_mean_mat is not None:
            for r_idx in np.where(na_mask.to_numpy())[0]:
                v_kf = float(kf_mean_mat[r_idx, col_idx])
                if np.isfinite(v_kf):
                    df_clean.iloc[r_idx, df_clean.columns.get_loc(col)] = round(v_kf, 2)
        # Respaldo final ffill/bfill si aún persistiera algún NaN aislado
        if df_clean[col].isna().any():
            df_clean[col] = df_clean[col].ffill().bfill()

    return df_clean, is_est


# ==============================================================================
# PUENTE TRIMESTRAL EXTENDIDO PARA M6 (TANK_BM_LAB: BIMONETARIO + LABORAL DUAL)
# No altera MASTER_COLUMNS ni dataset_maestro_ar.csv de TANK_3S.
# ==============================================================================

M6_EXTRA_OBS_COLUMNS: List[str] = [
    "cred_ars_real_var",
    "cred_usd_var",
    "dep_usd_var",
    "emp_priv_var",
    "emp_mono_var",
    "tasa_desempleo",
]

M6_OBS_LABELS: Dict[str, str] = {
    "cred_ars_real_var": "Crédito Privado Real en Pesos (% i.a.)",
    "cred_usd_var": "Crédito Privado en Dólares (% i.a.)",
    "dep_usd_var": "Depósitos Privados en Dólares (% i.a.)",
    "emp_priv_var": "Empleo Asalariado Privado Registrado SIPA (% i.a.)",
    "emp_mono_var": "Empleo Independiente Monotributo SIPA (% i.a.)",
    "tasa_desempleo": "Tasa de Desocupación Abierta EPH (%)",
}

M6_OBS_UNITS: Dict[str, str] = {
    "cred_ars_real_var": "% a/a",
    "cred_usd_var": "% a/a",
    "dep_usd_var": "% a/a",
    "emp_priv_var": "% a/a",
    "emp_mono_var": "% a/a",
    "tasa_desempleo": "%",
}


def build_m6_quarterly_dataset(
    df_base_q: pd.DataFrame,
    monthly_csv_path: str = os.path.join("data", "Base_de_datos.csv"),
    df_monthly: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Enriquece un DataFrame trimestral estándar (`df_base_q` con columna `trimestre`)
    con las 6 columnas observables adicionales de M6 (`TANK_BM_LAB`) calculadas desde
    `data/Base_de_datos.csv`, preservando intactas las 21 columnas estándar de `TANK_3S`.
    """
    out = df_base_q.copy()
    if df_monthly is None:
        if not os.path.exists(monthly_csv_path):
            for c in M6_EXTRA_OBS_COLUMNS:
                if c not in out.columns:
                    out[c] = np.nan
            return out
        df_m, _ = load_monthly_dataset(monthly_csv_path)
    else:
        df_m = df_monthly.copy()

    if "trimestre" not in df_m.columns:
        df_m["_dt"] = pd.to_datetime(df_m["fecha"], format="%Y-%m", errors="coerce")
        df_m["trimestre"] = df_m["_dt"].dt.to_period("Q").astype(str)

    if "ipc_nivel" not in df_m.columns and "ipc_m" in df_m.columns:
        df_m["ipc_nivel"] = 100.0 * (1.0 + df_m["ipc_m"].fillna(0.0) / 100.0).cumprod()

    g = df_m.groupby("trimestre", sort=True)
    extra = pd.DataFrame(index=sorted(df_m["trimestre"].unique().tolist()))

    # 1) Crédito privado real en ARS (% i.a.)
    if "credito_privado_ars" in df_m.columns and "ipc_nivel" in df_m.columns:
        cred_real_m = df_m["credito_privado_ars"] / df_m["ipc_nivel"].replace(0.0, np.nan)
        cred_real_q = cred_real_m.groupby(df_m["trimestre"], sort=True).mean()
        extra["cred_ars_real_var"] = (cred_real_q.pct_change(4, fill_method=None) * 100.0).clip(-85.0, 250.0)
    else:
        extra["cred_ars_real_var"] = np.nan

    # 2) Crédito privado en USD (% i.a.)
    if "credito_privado_usd" in df_m.columns:
        cred_usd_q = g["credito_privado_usd"].mean()
        extra["cred_usd_var"] = (cred_usd_q.pct_change(4, fill_method=None) * 100.0).clip(-85.0, 250.0)
    else:
        extra["cred_usd_var"] = np.nan

    # 3) Depósitos privados en USD (% i.a.)
    if "depositos_privados_usd" in df_m.columns:
        dep_usd_q = g["depositos_privados_usd"].mean()
        extra["dep_usd_var"] = (dep_usd_q.pct_change(4, fill_method=None) * 100.0).clip(-85.0, 250.0)
    else:
        extra["dep_usd_var"] = np.nan

    # 4) Empleo asalariado privado SIPA (% i.a.)
    if "empleo_asalariado_privado" in df_m.columns:
        emp_p_q = g["empleo_asalariado_privado"].mean()
        extra["emp_priv_var"] = (emp_p_q.pct_change(4, fill_method=None) * 100.0).clip(-25.0, 25.0)
    else:
        extra["emp_priv_var"] = np.nan

    # 5) Empleo monotributo SIPA (% i.a.)
    if "empleo_monotributo" in df_m.columns:
        emp_m_q = g["empleo_monotributo"].mean()
        extra["emp_mono_var"] = (emp_m_q.pct_change(4, fill_method=None) * 100.0).clip(-30.0, 45.0)
    else:
        extra["emp_mono_var"] = np.nan

    # 6) Tasa de desocupación EPH (%, en niveles, preserva NaN en 2015Q3-2016Q1)
    if "tasa_desempleo" in df_m.columns:
        extra["tasa_desempleo"] = g["tasa_desempleo"].last()
    else:
        extra["tasa_desempleo"] = np.nan

    extra = extra.round(2)
    q_keys = out["trimestre"].astype(str)
    for c in M6_EXTRA_OBS_COLUMNS:
        out[c] = q_keys.map(extra[c]).to_numpy(dtype=float)

    return out

