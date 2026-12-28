r"""
Módulo Satélite Mensual Complementario: Nowcasting de Borde Dentado (Jagged Edge)
y Desagregación Dinámica Reconciliada con TANK_3S.

No modifica el motor DSGE trimestral (`TANK_3S`, `TANK_MS`, `TANK_AR`) ni `core/backtest.py`.
Aporta dos capacidades complementarias para análisis de coyuntura argentina:
1. `run_monthly_nowcast`: Filtro de Kalman mensual de nivel local con manejo nativo de `NaN`
   (jagged edge), estacionalidad empírica robusta y transmisión mensual de alta frecuencia
   (pass-through cambiario de `tc_oficial` a bloques de IPC y canal financiero de `embi` hacia
   brecha, tasa y actividad EMAE/IPI). Permite inyectar *overrides* en tiempo real (ej. mes en
   curso con EMBI > 1100 pb y TC > $1600) sin alterar `Base_de_datos.csv`, calculando el
   cierre nowcasteado del trimestre en curso y el efecto arrastre (*carry-over*) hacia el
   trimestre siguiente.
2. `disaggregate_tank3s_to_monthly_dynamic`: Desagrega cualquier proyección trimestral de
   `TANK_3S` a frecuencia mensual incorporando estacionalidad empírica y meses observados /
   overrides, con reconciliación exacta (compuesta en los 5 bloques del IPC, promedio exacto
   en niveles/tasas y suma exacta en flujos de reservas).
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from data.monthly_bridge import _months_for_quarter, _smooth_quarterly_levels_to_monthly


IPC_MONTHLY_COLS: Tuple[str, ...] = (
    "ipc_m",
    "ipc_nucleo_m",
    "ipc_bienes_m",
    "ipc_servicios_m",
    "ipc_regulados_m",
)

IPC_Q_TO_M_MAP: Dict[str, str] = {
    "ipc_total": "ipc_m",
    "ipc_nucleo": "ipc_nucleo_m",
    "ipc_bienes": "ipc_bienes_m",
    "ipc_servicios": "ipc_servicios_m",
    "ipc_regulados": "ipc_regulados_m",
}


def _next_months(last_ym: str, n_months: int) -> List[str]:
    p0 = pd.Period(str(last_ym), freq="M")
    return [str(p0 + i) for i in range(1, int(n_months) + 1)]


def _quarter_of_ym(ym: str) -> str:
    return str(pd.Period(str(ym), freq="M").asfreq("Q"))


def _kalman_local_level_1d(
    y: np.ndarray,
    q_var: float = 0.25,
    r_var: float = 0.50,
    clip_min: Optional[float] = None,
    clip_max: Optional[float] = None,
) -> Tuple[np.ndarray, float]:
    """Filtro de Kalman escalar de nivel local con soporte nativo para NaNs (jagged edge)."""
    arr = np.asarray(y, dtype=float)
    valid_idx = np.where(np.isfinite(arr))[0]
    if valid_idx.size == 0:
        return np.zeros_like(arr), 0.0

    level = float(arr[valid_idx[0]])
    p_var = max(r_var, 1.0)
    out = np.zeros_like(arr, dtype=float)

    for t in range(len(arr)):
        p_pred = p_var + q_var
        val = arr[t]
        if np.isfinite(val):
            innov = float(val) - level
            s_var = p_pred + r_var
            k_gain = p_pred / max(s_var, 1e-8)
            level = level + k_gain * innov
            p_var = (1.0 - k_gain) * p_pred
        else:
            p_var = p_pred
        if clip_min is not None:
            level = max(level, clip_min)
        if clip_max is not None:
            level = min(level, clip_max)
        out[t] = level

    return out, float(level)


def estimate_monthly_seasonality(
    df_monthly: pd.DataFrame,
    cols: Tuple[str, ...] = IPC_MONTHLY_COLS,
    min_year: int = 2020,
    max_abs_effect: float = 0.55,
) -> Dict[str, Dict[int, float]]:
    """
    Estima factores estacionales aditivos centrados en 0 por mes calendario (1..12)
    usando la mediana histórica de desvíos respecto a la media móvil centrada de 5 meses
    (robusto ante picos extremos como dic-2023).
    """
    out: Dict[str, Dict[int, float]] = {}
    if df_monthly is None or df_monthly.empty or "fecha" not in df_monthly.columns:
        for col in cols:
            out[col] = {m: 0.0 for m in range(1, 13)}
        return out

    df = df_monthly.copy()
    dt = pd.to_datetime(df["fecha"].astype(str) + "-01", errors="coerce")
    df["_year"] = dt.dt.year
    df["_month"] = dt.dt.month
    df = df[df["_year"] >= int(min_year)].copy()

    for col in cols:
        if col not in df.columns:
            out[col] = {m: 0.0 for m in range(1, 13)}
            continue
        s = pd.to_numeric(df[col], errors="coerce")
        trend = s.rolling(window=5, center=True, min_periods=3).median()
        dev = s - trend
        raw_fac = {}
        for m in range(1, 13):
            vals_m = dev[df["_month"] == m].dropna()
            raw_fac[m] = float(np.median(vals_m)) if len(vals_m) >= 2 else 0.0
        mean_f = float(np.mean(list(raw_fac.values())))
        out[col] = {
            m: float(np.clip(raw_fac[m] - mean_f, -max_abs_effect, max_abs_effect))
            for m in range(1, 13)
        }
    return out


def _reconcile_monthly_rates_exact(
    raw_m_rates: np.ndarray,
    target_q_ann: float,
) -> np.ndarray:
    """
    Ajusta aditivamente 3 tasas mensuales (% m/m) para que su composición anualizada
    [(1+r1/100)(1+r2/100)(1+r3/100)]^4 - 1 coincida exactamente con `target_q_ann`,
    preservando el perfil relativo intra-trimestral (estacionalidad + pass-through).
    """
    r = np.asarray(raw_m_rates, dtype=float).copy()
    target_q_fac = float(max(1.0 + float(target_q_ann) / 100.0, 0.05)) ** 0.25

    for _ in range(18):
        facs = np.maximum(1.0 + r / 100.0, 0.25)
        cur_q_fac = float(np.prod(facs))
        ratio = target_q_fac / max(cur_q_fac, 1e-8)
        if abs(ratio - 1.0) < 1e-9:
            break
        mult = ratio ** (1.0 / 3.0)
        r = (facs * mult - 1.0) * 100.0
    return r


def run_monthly_nowcast(
    df_monthly_hist: pd.DataFrame,
    overrides: Optional[Dict[str, Dict[str, float]]] = None,
    horizon_months: int = 6,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Ejecuta el nowcast mensual de borde dentado (jagged edge) con Kalman escalar +
    transmisión de alta frecuencia (pass-through cambiario y riesgo país) + estacionalidad.

    Parámetros
    ----------
    df_monthly_hist : DataFrame
        Salida de `load_monthly_dataset("data/Base_de_datos.csv")`.
    overrides : dict, opcional
        Diccionario `{ "YYYY-MM": { "tc_oficial": 1610.0, "embi": 1120.0, ... } }` para
        inyectar datos frescos del mes en curso o escenarios cortos sin modificar el CSV.
    horizon_months : int
        Cantidad de meses futuros a proyectar después del último mes presente en el histórico.
    bridge_meta : dict, opcional
        Metadatos OLS (`emae_bridge_slope`, `ipi_bridge_slope`, etc.) de `load_monthly_dataset`.

    Retorna
    -------
    dict con:
        - `df_monthly`: DataFrame mensual (últimos 6 meses históricos + meses nowcast/proyectados).
        - `quarter_nowcast`: dict con el cierre estimado del trimestre en curso (en unidades DSGE).
        - `carryover_next_quarter`: dict con el efecto arrastre estadístico hacia el trimestre siguiente.
        - `seasonality`: factores estacionales estimados.
    """
    if df_monthly_hist is None or df_monthly_hist.empty:
        return {
            "df_monthly": pd.DataFrame(),
            "quarter_nowcast": {},
            "carryover_next_quarter": {},
            "seasonality": {},
        }

    df = df_monthly_hist.sort_values("fecha").reset_index(drop=True).copy()
    seasonality = estimate_monthly_seasonality(df, cols=IPC_MONTHLY_COLS)

    last_hist_ym = str(df["fecha"].iloc[-1])
    overrides_clean: Dict[str, Dict[str, float]] = {}
    if overrides:
        for ym, d_vals in overrides.items():
            if isinstance(d_vals, dict) and d_vals:
                overrides_clean[str(ym)] = {str(k): float(v) for k, v in d_vals.items() if np.isfinite(v)}

    # Determinar horizonte total de meses a construir
    fut_months = _next_months(last_hist_ym, max(int(horizon_months), 3))
    extra_ov_months = sorted([ym for ym in overrides_clean.keys() if ym > last_hist_ym and ym not in fut_months])
    all_fut_months = sorted(set(fut_months + extra_ov_months))

    # Construir tabla extendida de trabajo (últimos 36 meses históricos + meses futuros)
    work_hist = df.tail(36).copy()
    work_hist["origen"] = "Observado"

    # Aplicar overrides que caigan sobre meses ya existentes en histórico
    for ym, d_vals in overrides_clean.items():
        mask = work_hist["fecha"].astype(str) == ym
        if mask.any():
            for k, v in d_vals.items():
                if k in work_hist.columns:
                    work_hist.loc[mask, k] = v
            work_hist.loc[mask, "origen"] = "Override"

    fut_rows = []
    for ym in all_fut_months:
        row = {c: np.nan for c in work_hist.columns}
        row["fecha"] = ym
        row["trimestre"] = _quarter_of_ym(ym)
        row["origen"] = "Nowcast"
        if ym in overrides_clean:
            for k, v in overrides_clean[ym].items():
                if k in row:
                    row[k] = v
            row["origen"] = "Override + Nowcast"
        fut_rows.append(row)

    work = pd.concat([work_hist, pd.DataFrame(fut_rows)], ignore_index=True)
    n_hist = len(work_hist)
    n_tot = len(work)

    # Estimar crawl cambiario mensual base pre-nowcast (últimos 3 meses observados)
    tc_s = pd.to_numeric(work["tc_oficial"], errors="coerce").to_numpy(dtype=float)
    tc_pct_hist = np.diff(tc_s[:n_hist]) / np.maximum(tc_s[: n_hist - 1], 1.0) * 100.0
    valid_tc_pct = tc_pct_hist[np.isfinite(tc_pct_hist)]
    base_crawl_m = float(np.median(valid_tc_pct[-3:])) if valid_tc_pct.size >= 1 else 1.5
    base_crawl_m = float(np.clip(base_crawl_m, 0.5, 6.0))

    # Niveles Kalman base al cierre del histórico para cada serie clave
    def _last_kalman(col: str, q_v: float, r_v: float, default: float) -> float:
        if col not in work.columns:
            return default
        arr = pd.to_numeric(work[col].iloc[:n_hist], errors="coerce").to_numpy(dtype=float)
        if not np.any(np.isfinite(arr)):
            return default
        _, lvl = _kalman_local_level_1d(arr, q_var=q_v, r_var=r_v)
        return float(lvl)

    lvl_embi = _last_kalman("embi", 4000.0, 2500.0, 550.0)
    lvl_brecha = _last_kalman("brecha_ccl", 2.0, 1.5, 6.0)
    lvl_badlar = _last_kalman("tasa_badlar", 2.5, 1.5, 23.0)
    lvl_ipc_b = _last_kalman("ipc_bienes_m", 0.15, 0.25, 1.8)
    lvl_ipc_s = _last_kalman("ipc_servicios_m", 0.15, 0.25, 2.5)
    lvl_ipc_n = _last_kalman("ipc_nucleo_m", 0.15, 0.25, 2.0)
    lvl_ipc_r = _last_kalman("ipc_regulados_m", 0.20, 0.30, 2.0)
    lvl_emae_yoy = _last_kalman("emae_yoy", 0.60, 1.20, 0.0)
    lvl_ipi_yoy = _last_kalman("ipi_yoy", 1.00, 1.80, -2.0)

    # Completar NaNs rezagados (jagged edge) en el último bloque histórico y proyectar meses futuros
    prev_de_surp = 0.0
    prev_dembi_100 = 0.0

    # Asegurar columnas derivadas
    for col_req in ("emae_yoy", "ipi_yoy", "pib_nowcast_m", "pib_ind_nowcast_m", "tc_oficial_mom"):
        if col_req not in work.columns:
            work[col_req] = np.nan

    # Calcular emae_yoy e ipi_yoy donde existan índices en histórico
    if "emae_desestac" in work.columns:
        emae_idx = pd.to_numeric(work["emae_desestac"], errors="coerce")
        emae_yoy_calc = (emae_idx / emae_idx.shift(12) - 1.0) * 100.0
        work["emae_yoy"] = work["emae_yoy"].combine_first(emae_yoy_calc)
    if "ipi_manufacturero" in work.columns:
        ipi_idx = pd.to_numeric(work["ipi_manufacturero"], errors="coerce")
        ipi_yoy_calc = (ipi_idx / ipi_idx.shift(12) - 1.0) * 100.0
        work["ipi_yoy"] = work["ipi_yoy"].combine_first(ipi_yoy_calc)

    # Recalcular niveles Kalman de EMAE/IPI YoY ahora que están poblados
    lvl_emae_yoy = _last_kalman("emae_yoy", 0.60, 1.20, 0.0)
    lvl_ipi_yoy = _last_kalman("ipi_yoy", 1.00, 1.80, -2.0)

    slope_emae = float((bridge_meta or {}).get("emae_bridge_slope", 0.9868))
    inter_emae = float((bridge_meta or {}).get("emae_bridge_intercept", 0.0323))
    slope_ipi = float((bridge_meta or {}).get("ipi_bridge_slope", 0.95))
    inter_ipi = float((bridge_meta or {}).get("ipi_bridge_intercept", 0.0))

    # Desglose explicativo por mes (Nivel Kalman + Estacionalidad + Pass-through TCN)
    ipc_decomp: Dict[str, Dict[str, Dict[str, float]]] = {}

    # Recorrer desde el inicio del trimestre parcial (últimos 3 meses del histórico) hasta el final
    start_fill = max(1, n_hist - 3)
    for t in range(start_fill, n_tot):
        ym_t = str(work.loc[t, "fecha"])
        cal_m = int(ym_t.split("-")[1])

        # 1) TC Oficial (% m/m y sorpresa cambiaria)
        tc_prev = float(work.loc[t - 1, "tc_oficial"])
        if pd.isna(work.loc[t, "tc_oficial"]):
            work.loc[t, "tc_oficial"] = tc_prev * (1.0 + base_crawl_m / 100.0)
        tc_curr = float(work.loc[t, "tc_oficial"])
        de_m = ((tc_curr / max(tc_prev, 1.0)) - 1.0) * 100.0
        work.loc[t, "tc_oficial_mom"] = de_m
        de_surp = de_m - base_crawl_m if t >= n_hist - 1 else 0.0

        # 2) EMBI (pb y sorpresa en 100 pb)
        embi_prev = float(work.loc[t - 1, "embi"]) if pd.notna(work.loc[t - 1, "embi"]) else lvl_embi
        if pd.isna(work.loc[t, "embi"]):
            # Reversión gradual hacia nivel local / equilibrio reciente
            work.loc[t, "embi"] = float(np.clip(0.82 * embi_prev + 0.18 * lvl_embi, 250.0, 3000.0))
        embi_curr = float(work.loc[t, "embi"])
        dembi_100 = (embi_curr - embi_prev) / 100.0 if t >= n_hist - 1 else 0.0

        # 3) Brecha CCL (%)
        br_prev = float(work.loc[t - 1, "brecha_ccl"]) if pd.notna(work.loc[t - 1, "brecha_ccl"]) else lvl_brecha
        if pd.isna(work.loc[t, "brecha_ccl"]):
            br_est = 0.78 * br_prev + 0.22 * lvl_brecha + 1.15 * dembi_100 - 0.12 * max(de_surp, 0.0)
            work.loc[t, "brecha_ccl"] = float(np.clip(br_est, 0.5, 180.0))

        # 4) Tasa BADLAR (% TNA)
        bad_prev = float(work.loc[t - 1, "tasa_badlar"]) if pd.notna(work.loc[t - 1, "tasa_badlar"]) else lvl_badlar
        if pd.isna(work.loc[t, "tasa_badlar"]):
            bad_est = 0.80 * bad_prev + 0.20 * lvl_badlar + 0.85 * dembi_100 + 0.35 * max(de_surp, 0.0)
            work.loc[t, "tasa_badlar"] = float(np.clip(bad_est, 8.0, 150.0))

        # 5) Bloques IPC mensuales (% m/m) con estacionalidad + pass-through diferenciado
        s_b = seasonality["ipc_bienes_m"][cal_m]
        s_s = seasonality["ipc_servicios_m"][cal_m]
        s_n = seasonality["ipc_nucleo_m"][cal_m]
        s_r = seasonality["ipc_regulados_m"][cal_m]

        pt_b = 0.22 * de_surp + 0.14 * prev_de_surp
        pt_s = 0.06 * de_surp + 0.08 * prev_de_surp
        pt_n = 0.14 * de_surp + 0.11 * prev_de_surp
        pt_r = 0.05 * de_surp + 0.04 * prev_de_surp

        if pd.isna(work.loc[t, "ipc_bienes_m"]):
            work.loc[t, "ipc_bienes_m"] = float(np.clip(lvl_ipc_b + s_b + pt_b, 0.1, 25.0))
        if pd.isna(work.loc[t, "ipc_servicios_m"]):
            work.loc[t, "ipc_servicios_m"] = float(np.clip(lvl_ipc_s + s_s + pt_s, 0.2, 25.0))
        if pd.isna(work.loc[t, "ipc_nucleo_m"]):
            core_raw = lvl_ipc_n + s_n + pt_n
            core_bs = 0.55 * float(work.loc[t, "ipc_servicios_m"]) + 0.45 * float(work.loc[t, "ipc_bienes_m"])
            work.loc[t, "ipc_nucleo_m"] = float(np.clip(0.55 * core_raw + 0.45 * core_bs, 0.1, 25.0))
        if pd.isna(work.loc[t, "ipc_regulados_m"]):
            work.loc[t, "ipc_regulados_m"] = float(np.clip(lvl_ipc_r + s_r + pt_r, 0.1, 30.0))
        if pd.isna(work.loc[t, "ipc_m"]):
            work.loc[t, "ipc_m"] = float(
                0.80 * float(work.loc[t, "ipc_nucleo_m"]) + 0.20 * float(work.loc[t, "ipc_regulados_m"])
            )

        ipc_decomp[ym_t] = {
            "ipc_bienes_m": {"lvl": float(lvl_ipc_b), "seas": float(s_b), "pt": float(pt_b), "pred": float(work.loc[t, "ipc_bienes_m"])},
            "ipc_servicios_m": {"lvl": float(lvl_ipc_s), "seas": float(s_s), "pt": float(pt_s), "pred": float(work.loc[t, "ipc_servicios_m"])},
            "ipc_nucleo_m": {"lvl": float(lvl_ipc_n), "seas": float(s_n), "pt": float(pt_n), "pred": float(work.loc[t, "ipc_nucleo_m"])},
            "ipc_regulados_m": {"lvl": float(lvl_ipc_r), "seas": float(s_r), "pt": float(pt_r), "pred": float(work.loc[t, "ipc_regulados_m"])},
            "ipc_m": {"lvl": np.nan, "seas": np.nan, "pt": float(0.80 * pt_n + 0.20 * pt_r), "pred": float(work.loc[t, "ipc_m"])},
            "_meta": {"de_m": float(de_m), "de_surp": float(de_surp), "prev_de_surp": float(prev_de_surp), "base_crawl_m": float(base_crawl_m)},
        }

        # 6) TCR mensual coherente con tc_oficial, pi* (0.23%/m) e ipc_m
        tcr_prev = float(work.loc[t - 1, "tcr"]) if pd.notna(work.loc[t - 1, "tcr"]) else 103.0
        if pd.isna(work.loc[t, "tcr"]):
            pi_m_t = float(work.loc[t, "ipc_m"])
            work.loc[t, "tcr"] = float(tcr_prev * ((1.0 + de_m / 100.0) * 1.0023 / max(1.0 + pi_m_t / 100.0, 0.5)))

        # 7) Actividad mensual (EMAE YoY -> PIB nowcast; IPI YoY -> Industria nowcast)
        emae_prev = float(work.loc[t - 1, "emae_yoy"]) if pd.notna(work.loc[t - 1, "emae_yoy"]) else lvl_emae_yoy
        if pd.isna(work.loc[t, "emae_yoy"]):
            emae_est = 0.78 * emae_prev + 0.22 * lvl_emae_yoy - 0.20 * dembi_100 - 0.15 * prev_dembi_100 - 0.08 * max(de_surp, 0.0)
            work.loc[t, "emae_yoy"] = float(np.clip(emae_est, -15.0, 15.0))
        ipi_prev = float(work.loc[t - 1, "ipi_yoy"]) if pd.notna(work.loc[t - 1, "ipi_yoy"]) else lvl_ipi_yoy
        if pd.isna(work.loc[t, "ipi_yoy"]):
            ipi_est = 0.74 * ipi_prev + 0.26 * lvl_ipi_yoy - 0.30 * dembi_100 - 0.20 * prev_dembi_100 - 0.12 * max(de_surp, 0.0) + 0.10 * max(prev_de_surp, 0.0)
            work.loc[t, "ipi_yoy"] = float(np.clip(ipi_est, -20.0, 20.0))

        work.loc[t, "pib_nowcast_m"] = inter_emae + slope_emae * float(work.loc[t, "emae_yoy"])
        work.loc[t, "pib_ind_nowcast_m"] = inter_ipi + slope_ipi * float(work.loc[t, "ipi_yoy"])

        # Actualizar niveles suaves solo con datos observados/overrides
        if t < n_hist:
            lvl_ipc_b = 0.75 * lvl_ipc_b + 0.25 * (float(work.loc[t, "ipc_bienes_m"]) - s_b)
            lvl_ipc_s = 0.75 * lvl_ipc_s + 0.25 * (float(work.loc[t, "ipc_servicios_m"]) - s_s)
            lvl_ipc_n = 0.75 * lvl_ipc_n + 0.25 * (float(work.loc[t, "ipc_nucleo_m"]) - s_n)
            lvl_ipc_r = 0.75 * lvl_ipc_r + 0.25 * (float(work.loc[t, "ipc_regulados_m"]) - s_r)

        prev_de_surp = de_surp
        prev_dembi_100 = dembi_100

    # Resumen del trimestre parcial en curso (ej. 2026Q4) y arrastre estadístico hacia el siguiente (2027Q1)
    curr_q = _quarter_of_ym(last_hist_ym)
    q_sub = work[work["trimestre"].astype(str) == curr_q]
    prev_q = str(pd.Period(curr_q, freq="Q") - 1)
    prev_q_sub = work[work["trimestre"].astype(str) == prev_q]

    def _comp_ann(s: pd.Series) -> float:
        vals = pd.to_numeric(s, errors="coerce").dropna().to_numpy(dtype=float)
        if vals.size == 0:
            return np.nan
        return float((np.prod(1.0 + vals / 100.0) ** (12.0 / vals.size) - 1.0) * 100.0)

    quarter_nowcast: Dict[str, Any] = {"trimestre": curr_q}
    if len(q_sub) == 3:
        tc_q_avg = float(q_sub["tc_oficial"].mean())
        tc_prev_q_avg = float(prev_q_sub["tc_oficial"].mean()) if len(prev_q_sub) > 0 else tc_q_avg
        eps_e_q = ((tc_q_avg / max(tc_prev_q_avg, 1.0)) - 1.0) * 100.0
        quarter_nowcast.update({
            "ipc_total": round(_comp_ann(q_sub["ipc_m"]), 2),
            "ipc_nucleo": round(_comp_ann(q_sub["ipc_nucleo_m"]), 2),
            "ipc_bienes": round(_comp_ann(q_sub["ipc_bienes_m"]), 2),
            "ipc_servicios": round(_comp_ann(q_sub["ipc_servicios_m"]), 2),
            "ipc_regulados": round(_comp_ann(q_sub["ipc_regulados_m"]), 2),
            "tc_oficial_prom": round(tc_q_avg, 2),
            "eps_e_trim_pct": round(eps_e_q, 2),
            "tcr": round(float(q_sub["tcr"].mean()), 2),
            "embi": round(float(q_sub["embi"].mean()), 1),
            "brecha_ccl": round(float(q_sub["brecha_ccl"].mean()), 2),
            "tasa_badlar": round(float(q_sub["tasa_badlar"].mean()), 2),
            "pib_total_nowcast": round(float(q_sub["pib_nowcast_m"].mean()), 2),
            "pib_industria_nowcast": round(float(q_sub["pib_ind_nowcast_m"].mean()), 2),
        })

        # Efecto arrastre (carry-over) hacia el trimestre siguiente si dic se mantuviera plano
        tc_dec = float(q_sub["tc_oficial"].iloc[-1])
        tc_carryover = ((tc_dec / max(tc_q_avg, 1.0)) - 1.0) * 100.0
        ipc_facs = 1.0 + q_sub["ipc_m"].to_numpy(dtype=float) / 100.0
        idx_q = np.cumprod(ipc_facs)
        ipc_carryover_q = ((idx_q[-1] / float(np.mean(idx_q))) - 1.0) * 100.0
        carryover_next = {
            "trimestre_siguiente": str(pd.Period(curr_q, freq="Q") + 1),
            "tc_oficial_carryover_pct": round(float(tc_carryover), 2),
            "ipc_carryover_trim_pct": round(float(ipc_carryover_q), 2),
        }
    else:
        carryover_next = {}

    keep_cols = [
        "fecha", "trimestre", "origen",
        "ipc_m", "ipc_nucleo_m", "ipc_bienes_m", "ipc_servicios_m", "ipc_regulados_m",
        "tc_oficial", "tc_oficial_mom", "tcr", "brecha_ccl", "embi", "tasa_badlar",
        "emae_yoy", "ipi_yoy", "pib_nowcast_m", "pib_ind_nowcast_m",
    ]
    keep_cols = [c for c in keep_cols if c in work.columns]
    df_out = work.iloc[max(0, n_hist - 6) :][keep_cols].reset_index(drop=True)

    return {
        "df_monthly": df_out,
        "quarter_nowcast": quarter_nowcast,
        "carryover_next_quarter": carryover_next,
        "seasonality": seasonality,
        "ipc_decomp": ipc_decomp,
    }


def disaggregate_tank3s_to_monthly_dynamic(
    df_fc_quarterly: pd.DataFrame,
    df_monthly_hist: pd.DataFrame,
    last_complete_quarter: Optional[str] = None,
    overrides: Optional[Dict[str, Dict[str, float]]] = None,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """
    Desagrega una proyección trimestral de `TANK_3S` (`df_fc_quarterly` con índice `YYYYQn`)
    a trayectoria mensual dinámica (`YYYY-MM`) con:
    - Estacionalidad empírica mensual en los 5 bloques del IPC.
    - Reconciliación EXACTA contra cada trimestre del DSGE (compuesta en tasas IPC,
      promedio exacto en niveles/tasas y suma exacta en flujos de reservas).
    - Preservación opcional de meses ya observados u *overrides* en el trimestre parcial.
    """
    if df_fc_quarterly is None or df_fc_quarterly.empty or df_monthly_hist is None or df_monthly_hist.empty:
        return pd.DataFrame()

    df_m = df_monthly_hist.sort_values("fecha").reset_index(drop=True).copy()
    seasonality = estimate_monthly_seasonality(df_m, cols=IPC_MONTHLY_COLS)

    fut_quarters = [str(q) for q in df_fc_quarterly.index.tolist()]
    if last_complete_quarter is None:
        last_complete_quarter = str(pd.Period(fut_quarters[0], freq="Q") - 1)

    anchor_sub = df_m[df_m["trimestre"].astype(str) <= str(last_complete_quarter)]
    if anchor_sub.empty:
        anchor_sub = df_m

    def _anchor(col: str, fallback: Optional[str] = None, default: float = 0.0) -> float:
        for c in (col, fallback):
            if c and c in anchor_sub.columns:
                s = pd.to_numeric(anchor_sub[c], errors="coerce").dropna()
                if not s.empty:
                    return float(s.iloc[-1])
        return default

    months_all: List[str] = []
    quarters_all: List[str] = []
    for fq in fut_quarters:
        ms = _months_for_quarter(fq)
        months_all.extend(ms)
        quarters_all.extend([fq] * 3)

    n_m = len(months_all)
    out = pd.DataFrame({"fecha": months_all, "trimestre": quarters_all})

    # 1) Los 5 bloques del IPC con tendencia suavizada + estacionalidad + reconciliación compuesta exacta
    for q_col, m_col in IPC_Q_TO_M_MAP.items():
        if q_col not in df_fc_quarterly.columns:
            continue
        q_vals = pd.to_numeric(df_fc_quarterly[q_col], errors="coerce").to_numpy(dtype=float)
        # Base mensual suavizada de tasa mensual equivalente
        q_eq_m = ((np.maximum(1.0 + q_vals / 100.0, 0.05)) ** (1.0 / 12.0) - 1.0) * 100.0
        base_smooth = _smooth_quarterly_levels_to_monthly(_anchor(m_col, "ipc_m", 2.0), q_eq_m)
        m_series = np.zeros(n_m, dtype=float)
        for q_i, fq in enumerate(fut_quarters):
            sl = slice(3 * q_i, 3 * q_i + 3)
            ms_q = months_all[sl]
            seas_vec = np.array([seasonality[m_col][int(ym.split("-")[1])] for ym in ms_q], dtype=float)
            raw_3 = base_smooth[sl] + seas_vec
            m_series[sl] = _reconcile_monthly_rates_exact(raw_3, float(q_vals[q_i]))
        out[m_col] = np.round(m_series, 3)

    # 2) Niveles y tasas (promedio trimestral exacto)
    level_specs = [
        ("tcr", "tcr", None, 103.0, 40.0),
        ("brecha_ccl", "brecha_ccl", None, 6.0, 0.0),
        ("tasa_bcra", "tasa_badlar", "tasa_bcra", 23.0, 0.0),
        ("embi", "embi", None, 550.0, 50.0),
        ("salario_real", "salario_real_yoy", None, 0.0, -50.0),
        ("pib_total", "pib_nowcast_m", None, 0.0, -30.0),
        ("pib_industria", "pib_ind_nowcast_m", None, 0.0, -35.0),
    ]
    for q_col, m_col, fb_col, def_v, min_v in level_specs:
        if q_col not in df_fc_quarterly.columns:
            continue
        q_vals = pd.to_numeric(df_fc_quarterly[q_col], errors="coerce").to_numpy(dtype=float)
        raw_m = _smooth_quarterly_levels_to_monthly(_anchor(m_col, fb_col, def_v), q_vals)
        # Reconciliación aditiva exacta para que el promedio de los 3 meses iguale el trimestre DSGE
        for q_i in range(len(fut_quarters)):
            sl = slice(3 * q_i, 3 * q_i + 3)
            diff = float(q_vals[q_i]) - float(np.mean(raw_m[sl]))
            raw_m[sl] = np.maximum(raw_m[sl] + diff, min_v)
        out[m_col] = np.round(raw_m, 3)

    # 3) Flujo de reservas (suma exacta de los 3 meses = flujo trimestral DSGE)
    if "reservas_netas_var" in df_fc_quarterly.columns:
        res_q = pd.to_numeric(df_fc_quarterly["reservas_netas_var"], errors="coerce").to_numpy(dtype=float)
        out["reservas_netas_var_m"] = np.round(np.repeat(res_q / 3.0, 3), 3)

    # 4) TC Oficial implícito mensual coherente con TCR, IPC mensual y pi* (0.23%/m)
    if "tcr" in out.columns and "ipc_m" in out.columns:
        tc_prev = _anchor("tc_oficial", default=1515.0)
        tcr_prev = _anchor("tcr", default=103.0)
        tc_path = np.zeros(n_m, dtype=float)
        for i in range(n_m):
            tcr_i = float(out.loc[i, "tcr"])
            pi_i = float(out.loc[i, "ipc_m"])
            tc_i = tc_prev * (tcr_i / max(tcr_prev, 1.0)) * ((1.0 + pi_i / 100.0) / 1.0023)
            tc_path[i] = tc_i
            tc_prev = tc_i
            tcr_prev = tcr_i
        out["tc_oficial_imp"] = np.round(tc_path, 2)

    # 5) Etiquetar origen y marcar meses observados / overrides si existen
    obs_idx = df_m.set_index("fecha")
    orig_col = []
    for i, ym in enumerate(months_all):
        if overrides and ym in overrides:
            orig_col.append("Override (Tiempo Real)")
            for k, v in overrides[ym].items():
                if k in out.columns and np.isfinite(v):
                    out.loc[i, k] = float(v)
                elif k == "tc_oficial" and "tc_oficial_imp" in out.columns and np.isfinite(v):
                    out.loc[i, "tc_oficial_imp"] = float(v)
        elif ym in obs_idx.index:
            orig_col.append("Observado (Base)")
            for col in ("ipc_m", "ipc_nucleo_m", "ipc_bienes_m", "ipc_servicios_m", "ipc_regulados_m", "tcr", "brecha_ccl", "embi", "tasa_badlar"):
                if col in out.columns and col in obs_idx.columns and pd.notna(obs_idx.loc[ym, col]):
                    out.loc[i, col] = round(float(obs_idx.loc[ym, col]), 3)
            if "tc_oficial" in obs_idx.columns and "tc_oficial_imp" in out.columns and pd.notna(obs_idx.loc[ym, "tc_oficial"]):
                out.loc[i, "tc_oficial_imp"] = round(float(obs_idx.loc[ym, "tc_oficial"]), 2)
        else:
            orig_col.append("TANK_3S Dinámico Mensual")
    out.insert(2, "origen", orig_col)

    return out


def _chain_yoy_quarterly_series(
    quarters_all: List[str],
    yoy_map: Dict[str, float],
    base_levels: Dict[str, float],
) -> Dict[str, float]:
    """
    Reconstruye una serie de nivel trimestral encadenando exactamente año contra año:
        I_t = I_{t-4} * (1 + g_t_yoy / 100)
    respetando los niveles semilla de `base_levels` (ej. los 4 trimestres del año base 2004 = 100).
    """
    levels: Dict[str, float] = {str(k): float(v) for k, v in base_levels.items() if np.isfinite(v)}
    for q in quarters_all:
        if q in levels:
            continue
        p_prev4 = str(pd.Period(q, freq="Q") - 4)
        g_yoy = yoy_map.get(q, np.nan)
        if p_prev4 in levels and np.isfinite(g_yoy):
            levels[q] = levels[p_prev4] * (1.0 + float(g_yoy) / 100.0)
    return levels


def build_level_indices_dataframe(
    df_monthly_hist: pd.DataFrame,
    df_hist_quarterly: pd.DataFrame,
    df_fc_quarterly: pd.DataFrame,
    cutoff_quarter: str,
    bridge_meta: Optional[Dict[str, Any]] = None,
    start_display_quarter: str = "2020Q1",
) -> pd.DataFrame:
    """
    Construye una tabla trimestral de Índices de Nivel preservando las bases originales = 100
    (sin alterar ninguna serie de tasas):
      - `tcr_idx`              : ITCRM multilateral (Base dic-2015 = 100, directa).
      - `salario_real_idx`     : Salario Real (Base promedio 2004 = 100, encadenado YoY exacto).
      - `emae_idx`             : EMAE desestacionalizado (Base 2004 = 100, encadenado YoY vía puente OLS).
      - `pib_total_idx`        : PIB Total (Base 2004 = 100, encadenado YoY exacto desde 2005Q1).
      - `pib_agro_min_idx`     : VAB Agro/Energía/Minería (Base 2004 = 100, encadenado YoY exacto).
      - `pib_industria_idx`    : VAB Industria Manufacturera (Base 2004 = 100 desde nivel real INDEC + YoY exacto).
      - `pib_no_transable_idx` : VAB No Transable / Servicios (Base 2004 = 100, encadenado YoY exacto).

    Garantiza que toda variación interanual `(I_t / I_{t-4} - 1) * 100` coincida exactamente
    con la tasa `% i.a.` histórica y proyectada.
    """
    if df_fc_quarterly is None or df_fc_quarterly.empty or df_monthly_hist is None or df_monthly_hist.empty:
        return pd.DataFrame()

    df_m = df_monthly_hist.sort_values("fecha").copy()
    if "trimestre" not in df_m.columns:
        df_m["trimestre"] = pd.to_datetime(df_m["fecha"].astype(str) + "-01").dt.to_period("Q").astype(str)

    # 1) Agregación trimestral histórica completa desde 2004Q1
    q_m = df_m.groupby("trimestre", sort=True)
    hist_qs_full = sorted(q_m.groups.keys())
    cut_q = str(cutoff_quarter)
    hist_qs = [q for q in hist_qs_full if q <= cut_q]
    fc_qs = [str(q) for q in df_fc_quarterly.index.tolist() if str(q) > cut_q]
    all_qs = hist_qs + fc_qs

    # Mapas históricos desde dataset_maestro_ar (prevalece en 2020Q1..cutoff por reconciliación exacta)
    hq = df_hist_quarterly.copy() if df_hist_quarterly is not None else pd.DataFrame()
    if not hq.empty and "trimestre" in hq.columns:
        hq["trimestre"] = hq["trimestre"].astype(str)
        hq = hq.set_index("trimestre")

    # Helper para armar mapa YoY combinando Base_de_datos (2005..2019), dataset_maestro (2020..cut) y forecast (>cut)
    def _build_yoy_map(col_name: str, q_agg: str = "last") -> Dict[str, float]:
        ymap: Dict[str, float] = {}
        if col_name in df_m.columns:
            s_m = q_m[col_name].last() if q_agg == "last" else q_m[col_name].mean()
            for q_k, v in s_m.items():
                if str(q_k) <= cut_q and pd.notna(v):
                    ymap[str(q_k)] = float(v)
        if not hq.empty and col_name in hq.columns:
            for q_k, v in hq[col_name].items():
                if str(q_k) <= cut_q and pd.notna(v):
                    ymap[str(q_k)] = float(v)
        if col_name in df_fc_quarterly.columns:
            for q_k, v in df_fc_quarterly[col_name].items():
                if str(q_k) > cut_q and pd.notna(v):
                    ymap[str(q_k)] = float(v)
        return ymap

    # 2) TCR (Base dic-2015 = 100, directa en nivel)
    tcr_map: Dict[str, float] = {}
    if "tcr" in df_m.columns:
        for q_k, v in q_m["tcr"].mean().items():
            if str(q_k) <= cut_q and pd.notna(v):
                tcr_map[str(q_k)] = float(v)
    if not hq.empty and "tcr" in hq.columns:
        for q_k, v in hq["tcr"].items():
            if str(q_k) <= cut_q and pd.notna(v):
                tcr_map[str(q_k)] = float(v)
    if "tcr" in df_fc_quarterly.columns:
        for q_k, v in df_fc_quarterly["tcr"].items():
            if str(q_k) > cut_q and pd.notna(v):
                tcr_map[str(q_k)] = float(v)

    # 3) EMAE (Base oficial 2004 = 100 en histórico; proyectado vía YoY OLS desde pib_total)
    emae_base_map: Dict[str, float] = {}
    if "emae_desestac" in df_m.columns:
        for q_k, v in q_m["emae_desestac"].mean().items():
            if str(q_k) <= cut_q and pd.notna(v):
                emae_base_map[str(q_k)] = float(v)
    slope_emae = float((bridge_meta or {}).get("emae_bridge_slope", 0.9868))
    inter_emae = float((bridge_meta or {}).get("emae_bridge_intercept", 0.0323))
    pib_yoy_map = _build_yoy_map("pib_total")
    emae_yoy_fc: Dict[str, float] = {}
    for q_k in all_qs:
        if q_k not in emae_base_map and q_k in pib_yoy_map:
            g_p = pib_yoy_map[q_k]
            emae_yoy_fc[q_k] = (g_p - inter_emae) / slope_emae if abs(slope_emae) > 1e-6 else g_p
    emae_map = _chain_yoy_quarterly_series(all_qs, emae_yoy_fc, emae_base_map)

    # 4) Salario Real (Base promedio 2004 = 100 desde salario_real_idx histórico + YoY proyectado)
    sal_base_map: Dict[str, float] = {}
    if "salario_real_idx" in df_m.columns:
        s_sal_q = q_m["salario_real_idx"].mean()
        vals_2004 = [float(s_sal_q[q]) for q in ("2004Q1", "2004Q2", "2004Q3", "2004Q4") if q in s_sal_q.index and pd.notna(s_sal_q[q])]
        ref_2004_sal = float(np.mean(vals_2004)) if vals_2004 else float(s_sal_q.dropna().iloc[0])
        for q_k, v in s_sal_q.items():
            if str(q_k) <= cut_q and pd.notna(v) and ref_2004_sal > 0:
                sal_base_map[str(q_k)] = (float(v) / ref_2004_sal) * 100.0
    sal_yoy_map = _build_yoy_map("salario_real", q_agg="mean")
    sal_map = _chain_yoy_quarterly_series(all_qs, sal_yoy_map, sal_base_map)

    # 5) VAB Industria (Base promedio 2004 = 100 desde nivel real INDEC + encadenado YoY exacto)
    ind_base_map: Dict[str, float] = {}
    if "pib_industria" in df_m.columns:
        s_ind_raw = q_m["pib_industria"].last()
        med_ind = float(np.nanmedian(np.abs(s_ind_raw.to_numpy(dtype=float)))) if s_ind_raw.notna().any() else 0.0
        if med_ind > 200.0:
            vals_04_i = [float(s_ind_raw[q]) for q in ("2004Q1", "2004Q2", "2004Q3", "2004Q4") if q in s_ind_raw.index and pd.notna(s_ind_raw[q])]
            ref_04_i = float(np.mean(vals_04_i)) if vals_04_i else float(s_ind_raw.dropna().iloc[0])
            for q_k, v in s_ind_raw.items():
                if str(q_k) <= cut_q and pd.notna(v) and ref_04_i > 0:
                    ind_base_map[str(q_k)] = (float(v) / ref_04_i) * 100.0
    if not ind_base_map:
        ind_base_map = {q: 100.0 for q in ("2004Q1", "2004Q2", "2004Q3", "2004Q4")}
    ind_yoy_map = _build_yoy_map("pib_industria")
    # En ind_yoy_map, si Base_de_datos tenía niveles (>200), eliminarlos para que solo entren YoY en encadenamiento
    ind_yoy_clean = {q_k: v for q_k, v in ind_yoy_map.items() if abs(v) <= 200.0}
    ind_map = _chain_yoy_quarterly_series(all_qs, ind_yoy_clean, ind_base_map)

    # 6) PIB Total, VAB Agro/Minería y VAB No Transable (Base 2004 = 100, encadenado YoY exacto desde 2005Q1)
    base_2004_pib = {
        q: float(emae_base_map.get(q, 100.0)) for q in ("2004Q1", "2004Q2", "2004Q3", "2004Q4")
    }
    mean_04_p = float(np.mean(list(base_2004_pib.values())))
    if mean_04_p > 0:
        base_2004_pib = {q: v * 100.0 / mean_04_p for q, v in base_2004_pib.items()}
    base_2004_flat = {q: 100.0 for q in ("2004Q1", "2004Q2", "2004Q3", "2004Q4")}

    pib_map = _chain_yoy_quarterly_series(all_qs, pib_yoy_map, base_2004_pib)
    agro_map = _chain_yoy_quarterly_series(all_qs, _build_yoy_map("pib_agro_min"), base_2004_flat)
    nt_map = _chain_yoy_quarterly_series(all_qs, _build_yoy_map("pib_no_transable"), base_2004_flat)

    # Armar DataFrame final desde start_display_quarter
    disp_qs = [q for q in all_qs if q >= str(start_display_quarter)]
    rows = []
    for q in disp_qs:
        rows.append({
            "trimestre": q,
            "origen": "Observado" if q <= cut_q else "Proyectado",
            "tcr_idx": round(tcr_map.get(q, np.nan), 2),
            "salario_real_idx": round(sal_map.get(q, np.nan), 2),
            "emae_idx": round(emae_map.get(q, np.nan), 2),
            "pib_total_idx": round(pib_map.get(q, np.nan), 2),
            "pib_agro_min_idx": round(agro_map.get(q, np.nan), 2),
            "pib_industria_idx": round(ind_map.get(q, np.nan), 2),
            "pib_no_transable_idx": round(nt_map.get(q, np.nan), 2),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Backtest Mensual Rodante (t | t-h, Zero Look-Ahead) y Laboratorio a 1 Mes
# ---------------------------------------------------------------------------

MONTHLY_TRACKABLE_COLS: List[str] = [
    "ipc_m",
    "ipc_nucleo_m",
    "ipc_bienes_m",
    "ipc_servicios_m",
    "ipc_regulados_m",
    "ipc_yoy",
    "emae_yoy",
    "pib_nowcast_m",
    "ipi_yoy",
    "pib_ind_nowcast_m",
    "brecha_ccl",
    "tasa_badlar",
    "embi",
    "tc_oficial",
    "tcr",
]

SINGLE_MONTH_SHOCK_COLS: List[str] = [
    "tc_oficial",
    "embi",
    "brecha_ccl",
    "tasa_badlar",
    "ipc_regulados_m",
]


def _shift_ym(ym: str, delta_months: int) -> str:
    """Desplaza una etiqueta 'YYYY-MM' en delta_months (positivo o negativo)."""
    p = pd.Period(str(ym), freq="M")
    return str(p + int(delta_months))


def _compute_err_metrics(
    obs: pd.Series,
    pred: pd.Series,
) -> Dict[str, float]:
    df_p = pd.DataFrame({"o": pd.to_numeric(obs, errors="coerce"), "p": pd.to_numeric(pred, errors="coerce")}).dropna()
    n = len(df_p)
    if n == 0:
        return {"n": 0, "mae": np.nan, "rmse": np.nan, "bias": np.nan, "hit_rate": np.nan}
    err = df_p["o"] - df_p["p"]
    mae = float(err.abs().mean())
    rmse = float(np.sqrt((err ** 2).mean()))
    bias = float(err.mean())
    if n >= 2:
        do = df_p["o"].diff().dropna()
        dp = df_p["p"].diff().dropna()
        hit = float((np.sign(do) == np.sign(dp)).mean() * 100.0) if len(do) > 0 else np.nan
    else:
        hit = np.nan
    return {
        "n": int(n),
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "bias": round(bias, 3),
        "hit_rate": round(hit, 1) if np.isfinite(hit) else np.nan,
    }


def run_rolling_monthly_backtest(
    df_monthly_hist: pd.DataFrame,
    horizon_months: int = 1,
    n_eval_months: int = 24,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Evalúa en pseudo out-of-sample (Zero Look-Ahead) qué predecía `run_monthly_nowcast`
    para cada mes `t` utilizando únicamente información disponible hasta `t - h`.

    Retorna:
      - `df_eval`: DataFrame por mes `t` con columnas `{col}_obs`, `{col}_pred`, `{col}_err`
                   además de `rem_ipc_exp` y `rem_err` (para comparar Modelo vs. REM).
      - `df_metrics`: Resumen por variable (`mae`, `rmse`, `bias`, `hit_rate`, `n`).
      - `rem_metrics`: Métricas del REM BCRA sobre la misma submuestra común de `ipc_m`.
      - `horizon_months`: Horizonte `h` evaluado.
    """
    if df_monthly_hist is None or df_monthly_hist.empty:
        return {"df_eval": pd.DataFrame(), "df_metrics": pd.DataFrame(), "rem_metrics": {}, "horizon_months": int(horizon_months)}

    df = df_monthly_hist.sort_values("fecha").reset_index(drop=True).copy()
    h = max(1, int(horizon_months))
    # Necesitamos al menos 18 meses previos para estimar estacionalidad/Kalman estable
    min_cut_idx = 18
    total_n = len(df)
    if total_n <= min_cut_idx + h:
        return {"df_eval": pd.DataFrame(), "df_metrics": pd.DataFrame(), "rem_metrics": {}, "horizon_months": h}

    start_target_idx = max(min_cut_idx + h, total_n - max(int(n_eval_months), 3))
    eval_cols = [c for c in MONTHLY_TRACKABLE_COLS if c in df.columns]

    rows: List[Dict[str, Any]] = []
    for t_idx in range(start_target_idx, total_n):
        target_ym = str(df.loc[t_idx, "fecha"])
        cut_idx = t_idx - h
        cutoff_ym = str(df.loc[cut_idx, "fecha"])
        df_cut = df.iloc[: cut_idx + 1].copy()

        nc = run_monthly_nowcast(df_cut, overrides=None, horizon_months=h, bridge_meta=bridge_meta)
        df_nc = nc.get("df_monthly", pd.DataFrame())
        if df_nc.empty or target_ym not in df_nc["fecha"].astype(str).values:
            continue
        pred_row = df_nc[df_nc["fecha"].astype(str) == target_ym].iloc[0]
        obs_row = df.iloc[t_idx]

        r_out: Dict[str, Any] = {"fecha": target_ym, "cutoff_pred": cutoff_ym}
        for col in eval_cols:
            o_val = pd.to_numeric(obs_row.get(col, np.nan), errors="coerce")
            p_val = pd.to_numeric(pred_row.get(col, np.nan), errors="coerce")
            r_out[f"{col}_obs"] = float(o_val) if np.isfinite(o_val) else np.nan
            r_out[f"{col}_pred"] = float(p_val) if np.isfinite(p_val) else np.nan
            r_out[f"{col}_err"] = (float(o_val) - float(p_val)) if (np.isfinite(o_val) and np.isfinite(p_val)) else np.nan

        rem_val = pd.to_numeric(obs_row.get("rem_ipc_exp", np.nan), errors="coerce")
        r_out["rem_ipc_exp"] = float(rem_val) if np.isfinite(rem_val) else np.nan
        if np.isfinite(rem_val) and np.isfinite(r_out.get("ipc_m_obs", np.nan)):
            r_out["rem_err"] = float(r_out["ipc_m_obs"]) - float(rem_val)
        else:
            r_out["rem_err"] = np.nan

        rows.append(r_out)

    df_eval = pd.DataFrame(rows)
    if df_eval.empty:
        return {"df_eval": df_eval, "df_metrics": pd.DataFrame(), "rem_metrics": {}, "horizon_months": h}

    metric_rows = []
    for col in eval_cols:
        m = _compute_err_metrics(df_eval[f"{col}_obs"], df_eval[f"{col}_pred"])
        if m["n"] > 0:
            metric_rows.append({"variable": col, **m})
    df_metrics = pd.DataFrame(metric_rows)

    # Métricas comparables del REM sobre meses donde coinciden Observado, Modelo y REM
    rem_metrics: Dict[str, Any] = {}
    if "ipc_m_obs" in df_eval.columns and "rem_ipc_exp" in df_eval.columns:
        common = df_eval.dropna(subset=["ipc_m_obs", "ipc_m_pred", "rem_ipc_exp"])
        if not common.empty:
            rem_metrics = {
                "modelo": _compute_err_metrics(common["ipc_m_obs"], common["ipc_m_pred"]),
                "rem": _compute_err_metrics(common["ipc_m_obs"], common["rem_ipc_exp"]),
            }

    return {
        "df_eval": df_eval,
        "df_metrics": df_metrics,
        "rem_metrics": rem_metrics,
        "horizon_months": h,
    }


def run_single_month_lab(
    df_monthly_hist: pd.DataFrame,
    target_ym: str,
    overrides: Optional[Dict[str, Dict[str, float]]] = None,
    lag_back: int = 2,
    lag_fwd: int = 3,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Laboratorio de estimación/nowcast a 1 mes sobre cualquier mes histórico o futuro próximo.
    - Si `target_ym` ya está en la base histórica, trunca estrictamente en `target_ym - 1`
      (Zero Look-Ahead) para evaluar qué decía el modelo antes de conocer el dato real.
    - Permite inyectar overrides/shocks en la ventana de rezagos `[target_ym - lag_back, target_ym + lag_fwd]`
      (default 6 meses: `t-2` a `t+3`) para analizar efectos contemporáneos y rezagados.
    """
    if df_monthly_hist is None or df_monthly_hist.empty:
        return {}

    df = df_monthly_hist.sort_values("fecha").reset_index(drop=True).copy()
    all_yms = df["fecha"].astype(str).tolist()
    last_obs_ym = all_yms[-1]
    target_ym = str(target_ym)

    is_historical = target_ym <= last_obs_ym
    if is_historical:
        cutoff_ym = _shift_ym(target_ym, -1)
        if cutoff_ym not in all_yms:
            # Fallback al último mes <= cutoff_ym
            cands = [ym for ym in all_yms if ym <= cutoff_ym]
            cutoff_ym = cands[-1] if cands else all_yms[0]
    else:
        cutoff_ym = last_obs_ym

    p_cut = pd.Period(cutoff_ym, freq="M")
    p_end = pd.Period(target_ym, freq="M") + max(int(lag_fwd), 1)
    h_needed = max(int((p_end - p_cut).n), 4)

    win_start = _shift_ym(target_ym, -max(int(lag_back), 0))
    win_end = _shift_ym(target_ym, max(int(lag_fwd), 0))
    window_months = [str(pd.Period(win_start, freq="M") + i) for i in range((pd.Period(win_end, freq="M") - pd.Period(win_start, freq="M")).n + 1)]

    df_cut = df[df["fecha"].astype(str) <= cutoff_ym].copy()

    # Baseline sin shocks
    nc_base = run_monthly_nowcast(df_cut, overrides=None, horizon_months=h_needed, bridge_meta=bridge_meta)
    df_base = nc_base.get("df_monthly", pd.DataFrame())

    # Contrafáctico con shocks/overrides en la ventana (t-2 .. t+3)
    overrides_clean: Dict[str, Dict[str, float]] = {}
    if overrides:
        for ym, d_vals in overrides.items():
            if isinstance(d_vals, dict):
                clean_d = {str(k): float(v) for k, v in d_vals.items() if v is not None and np.isfinite(float(v))}
                if clean_d:
                    overrides_clean[str(ym)] = clean_d

    nc_shock = run_monthly_nowcast(df_cut, overrides=overrides_clean if overrides_clean else None, horizon_months=h_needed, bridge_meta=bridge_meta)
    df_shock = nc_shock.get("df_monthly", pd.DataFrame())

    # Subconjunto real observado en la ventana (solo para comparación visual, nunca entra al modelo)
    df_real_win = df[df["fecha"].astype(str).isin(window_months)].copy()

    # Construir tabla comparativa sobre la ventana de rezagos
    cmp_rows = []
    for ym in window_months:
        b_row = df_base[df_base["fecha"].astype(str) == ym]
        s_row = df_shock[df_shock["fecha"].astype(str) == ym]
        r_row = df_real_win[df_real_win["fecha"].astype(str) == ym]
        row_d: Dict[str, Any] = {
            "fecha": ym,
            "es_objetivo": "🎯 TARGET" if ym == target_ym else ("rezago" if ym < target_ym else "adelante"),
        }
        for col in ("ipc_m", "ipc_nucleo_m", "emae_yoy", "tc_oficial", "embi", "brecha_ccl", "tasa_badlar"):
            row_d[f"{col}_real"] = float(r_row[col].iloc[0]) if (not r_row.empty and col in r_row.columns and pd.notna(r_row[col].iloc[0])) else np.nan
            row_d[f"{col}_base"] = float(b_row[col].iloc[0]) if (not b_row.empty and col in b_row.columns and pd.notna(b_row[col].iloc[0])) else np.nan
            row_d[f"{col}_shock"] = float(s_row[col].iloc[0]) if (not s_row.empty and col in s_row.columns and pd.notna(s_row[col].iloc[0])) else np.nan
        row_d["rem_ipc_exp"] = float(r_row["rem_ipc_exp"].iloc[0]) if (not r_row.empty and "rem_ipc_exp" in r_row.columns and pd.notna(r_row["rem_ipc_exp"].iloc[0])) else np.nan
        cmp_rows.append(row_d)

    # Desglose explicativo del IPC para el mes objetivo (Kalman + Estacionalidad + Pass-Through)
    base_dec_m = (nc_base.get("ipc_decomp") or {}).get(target_ym, {})
    shk_dec_m = (nc_shock.get("ipc_decomp") or {}).get(target_ym, {})
    r_tgt_df = df[df["fecha"].astype(str) == target_ym]
    block_labels = [
        ("ipc_bienes_m", "Bienes"),
        ("ipc_servicios_m", "Servicios"),
        ("ipc_nucleo_m", "Núcleo (0,55·raw + 0,45·B/S)"),
        ("ipc_regulados_m", "Regulados"),
        ("ipc_m", "IPC Total (0,80·Núc + 0,20·Reg)"),
    ]
    decomp_rows = []
    for bk, blbl in block_labels:
        bd = base_dec_m.get(bk, {})
        sd = shk_dec_m.get(bk, {})
        real_v = float(r_tgt_df[bk].iloc[0]) if (not r_tgt_df.empty and bk in r_tgt_df.columns and pd.notna(r_tgt_df[bk].iloc[0])) else np.nan
        base_p = float(bd.get("pred", np.nan)) if bd else np.nan
        shk_p = float(sd.get("pred", np.nan)) if sd else np.nan
        decomp_rows.append({
            "Bloque": blbl,
            "Nivel_Kalman_%": round(float(bd["lvl"]), 2) if (bd and np.isfinite(bd.get("lvl", np.nan))) else np.nan,
            "Estacionalidad_pp": round(float(bd["seas"]), 2) if (bd and np.isfinite(bd.get("seas", np.nan))) else np.nan,
            "PassThrough_Base_pp": round(float(bd["pt"]), 2) if (bd and np.isfinite(bd.get("pt", np.nan))) else np.nan,
            "Pred_Base_%": round(base_p, 2) if np.isfinite(base_p) else np.nan,
            "PassThrough_Shock_pp": round(float(sd["pt"]), 2) if (sd and np.isfinite(sd.get("pt", np.nan))) else np.nan,
            "Con_Shocks_%": round(shk_p, 2) if np.isfinite(shk_p) else np.nan,
            "Real_%": round(real_v, 2) if np.isfinite(real_v) else np.nan,
            "Error_Base_pp": round(real_v - base_p, 2) if (np.isfinite(real_v) and np.isfinite(base_p)) else np.nan,
        })

    return {
        "target_ym": target_ym,
        "cutoff_ym": cutoff_ym,
        "is_historical": is_historical,
        "window_months": window_months,
        "df_base": df_base,
        "df_shock": df_shock,
        "df_real_window": df_real_win,
        "df_compare": pd.DataFrame(cmp_rows),
        "df_target_decomp": pd.DataFrame(decomp_rows),
        "target_meta": base_dec_m.get("_meta", {}),
        "has_overrides": bool(overrides_clean),
    }


def run_ridge_ipc_nowcast(
    df_monthly: pd.DataFrame,
    n_eval_months: int = 24,
    alpha: float = 2.0,
    decay: float = 0.95,
    min_train: int = 48,
    announced_regulados_m: Optional[float] = None,
    bridge_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Nowcast / Pronóstico mensual de IPC con regresión Ridge ponderada exponencialmente
    (puro NumPy, cero dependencias externas, ventana expansiva sin look-ahead).

    Usa señales diarias/mensuales observables en tiempo real (`tc_oficial`, `tc_ccl`, `brecha_ccl`)
    más drivers rezagados (`M2 real`, `tasa real BADLAR`, brechas Núcleo/Regulados vs Total) y
    estacionalidad senoidal. Si `announced_regulados_m` se informa para el último mes en curso,
    ajusta el resultado incorporando el peso de Regulados (20% de la canasta IPC).
    """
    if df_monthly is None or df_monthly.empty or "ipc_m" not in df_monthly.columns:
        return {"valid": False, "df_eval": pd.DataFrame(), "df_metrics": pd.DataFrame(), "latest": {}}

    d = df_monthly.copy().sort_values("fecha").reset_index(drop=True)
    d["month"] = pd.to_datetime(d["fecha"], format="%Y-%m", errors="coerce").dt.month.astype(float)
    d["d_tc_of"] = d["tc_oficial"].pct_change(fill_method=None) * 100.0 if "tc_oficial" in d.columns else 0.0
    d["d_tc_ccl"] = d["tc_ccl"].pct_change(fill_method=None) * 100.0 if "tc_ccl" in d.columns else 0.0
    d["d_m2"] = d["m2_privado"].pct_change(fill_method=None) * 100.0 if "m2_privado" in d.columns else np.nan
    d["d_m2_real"] = d["d_m2"] - d["ipc_m"]
    # Fallback limpio si el último M2 publicado tiene 1 mes de rezago
    d["d_m2_real_fill"] = d["d_m2_real"].ffill()
    if "brecha_ccl" in d.columns:
        b_raw = d["brecha_ccl"].astype(float)
        d["brecha_pct"] = b_raw * 100.0 if (b_raw.dropna().abs().median() < 2.0 if b_raw.notna().any() else True) else b_raw
    else:
        d["brecha_pct"] = 0.0
    if "tasa_badlar" in d.columns:
        d["tasa_m"] = ((1.0 + d["tasa_badlar"].clip(lower=0.0) / 100.0) ** (1.0 / 12.0) - 1.0) * 100.0
    else:
        d["tasa_m"] = 0.0

    feat_names = [
        "ΔIPC (t-1)",
        "Núcleo − IPC (t-1)",
        "Regulados − IPC (t-1)",
        "ΔTC Oficial (t)",
        "ΔTC Oficial (t-1)",
        "ΔTC Oficial (t-2)",
        "ΔCCL (t)",
        "ΔCCL (t-1)",
        "Brecha CCL % (t)",
        "ΔM2 Real (t-1)",
        "Tasa Real BADLAR (t-1)",
        "Estacionalidad sin",
        "Estacionalidad cos",
    ]

    def _feat_vec(j: int) -> np.ndarray:
        m = float(d.loc[j, "month"])
        return np.array([
            float(d.loc[j - 1, "ipc_m"] - d.loc[j - 2, "ipc_m"]),
            float(d.loc[j - 1, "ipc_nucleo_m"] - d.loc[j - 1, "ipc_m"]) if "ipc_nucleo_m" in d.columns else 0.0,
            float(d.loc[j - 1, "ipc_regulados_m"] - d.loc[j - 1, "ipc_m"]) if "ipc_regulados_m" in d.columns else 0.0,
            float(d.loc[j, "d_tc_of"]),
            float(d.loc[j - 1, "d_tc_of"]),
            float(d.loc[j - 2, "d_tc_of"]),
            float(d.loc[j, "d_tc_ccl"]),
            float(d.loc[j - 1, "d_tc_ccl"]),
            float(d.loc[j, "brecha_pct"]),
            float(d.loc[j - 1, "d_m2_real_fill"]) if pd.notna(d.loc[j - 1, "d_m2_real_fill"]) else 0.0,
            float(d.loc[j - 1, "tasa_m"] - d.loc[j - 1, "ipc_m"]),
            float(np.sin(2.0 * np.pi * m / 12.0)),
            float(np.cos(2.0 * np.pi * m / 12.0)),
        ], dtype=float)

    def _fit_ridge(X_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray):
        n_m = len(y_tr)
        w = decay ** np.arange(n_m - 1, -1, -1)
        w = w / np.sum(w)
        mu_x = np.sum(X_tr * w[:, None], axis=0)
        sd_x = np.sqrt(np.sum(((X_tr - mu_x) ** 2) * w[:, None], axis=0))
        sd_x = np.where(sd_x > 1e-6, sd_x, 1.0)
        mu_y = float(np.sum(y_tr * w))
        Xs = (X_tr - mu_x) / sd_x
        xs = (x_te - mu_x) / sd_x
        sw = np.sqrt(w)[:, None]
        Xw = Xs * sw
        yw = (y_tr - mu_y) * np.sqrt(w)
        beta = np.linalg.solve(Xw.T @ Xw + np.eye(X_tr.shape[1]) * float(alpha), Xw.T @ yw)
        contribs = xs * beta
        return mu_y + float(np.sum(contribs)), contribs, mu_y

    # Correr el backtest rolling actual para comparar sobre la misma ventana
    bt_cur = run_rolling_monthly_backtest(
        df_monthly_hist=df_monthly,
        horizon_months=1,
        n_eval_months=n_eval_months,
        bridge_meta=bridge_meta,
    )
    df_ev_cur = bt_cur.get("df_eval", pd.DataFrame())
    cur_map = (
        dict(zip(df_ev_cur["fecha"].astype(str), df_ev_cur["ipc_m_pred"].astype(float)))
        if (not df_ev_cur.empty and "ipc_m_pred" in df_ev_cur.columns)
        else {}
    )

    real_idx = d.index[d["ipc_m"].notna()].tolist()
    if not real_idx:
        return {"valid": False, "df_eval": pd.DataFrame(), "df_metrics": pd.DataFrame(), "latest": {}}
    last_real_i = real_idx[-1]
    eval_indices = [i for i in real_idx[-int(n_eval_months) :] if i >= 6]
    # Sumar el mes en curso / siguiente si tiene fila parcial (ej. 2026-12)
    target_indices = list(eval_indices)
    if last_real_i + 1 < len(d):
        target_indices.append(last_real_i + 1)

    rows = []
    latest_contribs = pd.DataFrame()
    latest_meta: Dict[str, Any] = {}

    for idx_t in target_indices:
        f_tgt = str(d.loc[idx_t, "fecha"])
        X_all, y_all = [], []
        for j in range(6, idx_t):
            x_j = _feat_vec(j)
            y_j = d.loc[j, "ipc_m"]
            y_p = d.loc[j - 1, "ipc_m"]
            if np.isfinite(y_j) and np.isfinite(y_p) and np.all(np.isfinite(x_j)):
                X_all.append(x_j)
                y_all.append(float(y_j - y_p))
        if len(y_all) < min_train:
            continue
        x_t = _feat_vec(idx_t)
        if not np.all(np.isfinite(x_t)):
            continue
        y_prev_t = float(d.loc[idx_t - 1, "ipc_m"]) if pd.notna(d.loc[idx_t - 1, "ipc_m"]) else np.nan
        if not np.isfinite(y_prev_t):
            continue
        d_pred, contribs, mu_dy = _fit_ridge(np.array(X_all), np.array(y_all), x_t)
        ridge_pred = float(np.clip(y_prev_t + d_pred, -5.0, 40.0))

        cur_pred = cur_map.get(f_tgt, np.nan)
        rem_val = float(d.loc[idx_t, "rem_ipc_exp"]) if ("rem_ipc_exp" in d.columns and pd.notna(d.loc[idx_t, "rem_ipc_exp"])) else np.nan
        obs_val = float(d.loc[idx_t, "ipc_m"]) if pd.notna(d.loc[idx_t, "ipc_m"]) else np.nan

        blend_own = (0.50 * cur_pred + 0.50 * ridge_pred) if np.isfinite(cur_pred) else ridge_pred
        blend_rem = (0.65 * rem_val + 0.35 * ridge_pred) if np.isfinite(rem_val) else ridge_pred

        rows.append({
            "fecha": f_tgt,
            "ipc_m_obs": obs_val,
            "ipc_m_prev": y_prev_t,
            "kalman_pred": cur_pred,
            "ridge_pred": ridge_pred,
            "blend_propio": blend_own,
            "rem_ipc_exp": rem_val,
            "blend_rem_ridge": blend_rem,
        })
        if idx_t == target_indices[-1]:
            # Ajuste opcional por tarifa / regulado anunciado en el mes en curso
            reg_adj_pp = 0.0
            if announced_regulados_m is not None and pd.isna(obs_val):
                reg_prev = float(d.loc[idx_t - 1, "ipc_regulados_m"]) if ("ipc_regulados_m" in d.columns and pd.notna(d.loc[idx_t - 1, "ipc_regulados_m"])) else y_prev_t
                reg_adj_pp = 0.20 * (float(announced_regulados_m) - reg_prev)
            latest_contribs = pd.DataFrame({
                "Driver": feat_names,
                "Valor_Mes": np.round(x_t, 2),
                "Aporte_pp": np.round(contribs, 3),
            }).sort_values("Aporte_pp", key=np.abs, ascending=False).reset_index(drop=True)
            latest_meta = {
                "fecha": f_tgt,
                "is_nowcast": bool(pd.isna(obs_val)),
                "ipc_prev": y_prev_t,
                "intercept_dy": mu_dy,
                "kalman_pred": cur_pred,
                "ridge_pred": ridge_pred,
                "ridge_pred_reg_adj": float(np.clip(ridge_pred + reg_adj_pp, -5.0, 40.0)),
                "blend_propio": blend_own,
                "blend_propio_reg_adj": float(np.clip(blend_own + reg_adj_pp, -5.0, 40.0)),
                "rem_ipc_exp": rem_val,
                "blend_rem_ridge": blend_rem,
                "reg_adj_pp": reg_adj_pp,
            }

    df_res = pd.DataFrame(rows)
    df_hist_ev = df_res.dropna(subset=["ipc_m_obs"]).copy()
    metric_rows = []
    for col, lbl in [
        ("kalman_pred", "1) Motor Actual (Kalman+Seas+PT)"),
        ("ridge_pred", "2) Ridge Nowcast (FX+CCL+M2+Tasa)"),
        ("blend_propio", "3) Blend Propio 50/50 (sin REM)"),
        ("rem_ipc_exp", "4) REM BCRA (Consenso Mercado)"),
        ("blend_rem_ridge", "5) Blend Óptimo 65% REM + 35% Ridge"),
    ]:
        sub = df_hist_ev.dropna(subset=[col])
        if sub.empty:
            continue
        err = sub[col] - sub["ipc_m_obs"]
        hit = float(np.mean(np.sign(sub[col] - sub["ipc_m_prev"]) == np.sign(sub["ipc_m_obs"] - sub["ipc_m_prev"])) * 100.0)
        metric_rows.append({
            "Modelo": lbl,
            "n": int(len(sub)),
            "MAE_pp": round(float(np.mean(np.abs(err))), 3),
            "RMSE_pp": round(float(np.sqrt(np.mean(err ** 2))), 3),
            "Sesgo_pp": round(float(np.mean(err)), 3),
            "Acierto_Dir_%": round(hit, 1),
        })

    return {
        "valid": True,
        "df_eval": df_res,
        "df_metrics": pd.DataFrame(metric_rows),
        "latest": latest_meta,
        "latest_contribs": latest_contribs,
    }
