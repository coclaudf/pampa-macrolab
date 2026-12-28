r"""
Motor de Backtesting y Validación Histórica Retrospectiva Condicionada (2020Q1–2026Q3)
para PAMPA-MacroLab v3.0.

Implementa `BacktestEngine`:
- Toma el dataset histórico maestro (`2020Q1` a `2026Q3`).
- Ejecuta una simulación histórica retrospectiva condicionada para cada una de las 5 escuelas
  (condicionando en factores externos e instrumentos de política sin filtrar las 6 variables
  objetivo en el período contemporáneo $t$, evitando sobreajuste trivial o fuga de información).
- Calcula para las 6 variables macroeconómicas clave (`KEY_OUTPUT_SPECS`):
  * RMSE (Root Mean Squared Error).
  * Coeficiente U de Theil en $[0, 1]$, desglosado exactamente en proporción de sesgo ($U^M$),
    proporción de varianza ($U^S$) y proporción de covarianza ($U^C$), verificando $U^M + U^S + U^C = 1$.
  * Correlación dinámica contemporánea ($r$) entre serie observada y simulada.
- Retorna un `DataFrame` estructurado con el ranking de precisión empírica de cada modelo,
  la tabla detallada por variable con semáforo de desempeño y las trayectorias simuladas.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from data.dataset_loader import NUMERIC_OBS_COLUMNS, next_quarters
from .base_model import BaseDSGEModel
from .catalog import DEFAULT_PARAMS, KEY_OUTPUT_SPECS, STEADY_STATE_DEFAULTS
from .scenarios import map_semantic_shocks_to_model


# Instrumentos exógenos y de política tarifaria/fiscal/externa usados para condicionar la
# simulación retrospectiva en t sin incluir ninguna de las 6 variables macro clave evaluadas
# ni distorsionar la tasa real ex-ante con la tasa nominal pura en trimestres de alta inflación.
CONDITIONING_INSTRUMENTS: Tuple[str, ...] = ("tot", "fisc_primario", "embi", "ipc_regulados")


DEFAULT_FX_BAND_POLICY: Dict[str, Any] = {
    "enabled": False,
    "tcn_cut": 1514.0,
    "band_upper_ars": 1680.0,
    "band_lower_ars": 1000.0,
    "upper_rule": "ipc_lag",          # "ipc_lag" (ajusta por inflación pasada π_{t-1}) | "fixed_crawl"
    "upper_crawl_m_pct": 1.0,
    "lower_crawl_m_pct": -1.0,
    "alert_margin_pct": 3.0,          # % debajo del techo donde inicia defensa preventiva con tasa
    "defense_order": ["rate", "fx_interv"],
    "enable_rate_defense": True,
    "rate_cap_tna": 55.0,
    "rate_aggressiveness": 1.6,       # pp de tasa por cada +1% de TCR sobre zona de alerta
    "enable_fx_interv": True,
    "gamma_interv_bn": 0.65,          # USD bn vendidos por cada +1% de TCR reprimido en techo
    "brecha_spillover": 0.45,         # pp de brecha CCL por cada +1% de TCR reprimido en techo
    "rin_floor_bn": -5.0,             # Piso de stock RIN netas donde se agota poder de fuego
    "endgame": "float",               # "float" (Soltar TC / overshooting) | "cepo" (Reimponer cepo)
}

FX_BAND_PRESETS: Dict[str, Dict[str, Any]] = {
    "Defensa Gradual (1° Tasa → 2° Venta RIN → Soltar TC)": {
        "defense_order": ["rate", "fx_interv"],
        "enable_rate_defense": True,
        "rate_cap_tna": 55.0,
        "enable_fx_interv": True,
        "gamma_interv_bn": 0.65,
        "rin_floor_bn": -5.0,
        "endgame": "float",
    },
    "Defensa Gradual con Cepo Final (1° Tasa → 2° Venta RIN → Cepo)": {
        "defense_order": ["rate", "fx_interv"],
        "enable_rate_defense": True,
        "rate_cap_tna": 55.0,
        "enable_fx_interv": True,
        "gamma_interv_bn": 0.65,
        "rin_floor_bn": -5.0,
        "endgame": "cepo",
    },
    "Defensa Férrea del Ancla (1° Venta RIN → 2° Tasa → Cepo)": {
        "defense_order": ["fx_interv", "rate"],
        "enable_rate_defense": True,
        "rate_cap_tna": 65.0,
        "enable_fx_interv": True,
        "gamma_interv_bn": 0.75,
        "rin_floor_bn": -8.0,
        "endgame": "cepo",
    },
    "Flotación Ortodoxa Rápida (1° Tasa → Sin Venta RIN → Soltar TC)": {
        "defense_order": ["rate", "fx_interv"],
        "enable_rate_defense": True,
        "rate_cap_tna": 50.0,
        "enable_fx_interv": False,
        "gamma_interv_bn": 0.65,
        "rin_floor_bn": -5.0,
        "endgame": "float",
    },
}

# Anclas históricas de TCN Oficial (ARS/USD, cierre de trimestre) para derivación nominal consistente
TCN_QUARTER_ANCHORS: Dict[str, float] = {
    "2017Q4": 18.6,
    "2018Q1": 20.1,
    "2018Q2": 28.9,
    "2018Q3": 41.2,
    "2018Q4": 37.7,
    "2019Q1": 43.3,
    "2019Q2": 42.5,
    "2019Q3": 57.6,
    "2019Q4": 59.9,
    "2023Q4": 808.5,
    "2024Q4": 1032.0,
    "2025Q1": 1074.0,
    "2025Q2": 1190.0,
    "2025Q3": 1350.0,
    "2025Q4": 1410.0,
    "2026Q1": 1445.0,
    "2026Q2": 1480.0,
    "2026Q3": 1514.0,
}


def derive_nominal_fx_path(
    df_ext: pd.DataFrame,
    tcr_cut: float,
    tcn_cut: float = 1514.0,
    pi_ext_q: float = 0.006,
) -> pd.Series:
    r"""
    Deriva la trayectoria de Tipo de Cambio Nominal Oficial (ARS/USD) consistente con la identidad
    del Tipo de Cambio Real (TCR) y la inflación doméstica proyectada:

        TCN_t = TCN_{t-1} * (TCR_t / TCR_{t-1}) * (1 + pi_q_t) / (1 + pi_ext_q)

    Funciona de manera idéntica tanto cuando el dólar es 100% endógeno (sin eps_e) como cuando
    el usuario impone una trayectoria condicional vía eps_e / eps_q.
    """
    tcn_vals = np.full(len(df_ext), np.nan, dtype=float)
    if len(df_ext) == 0 or "tcr" not in df_ext.columns or "ipc_total" not in df_ext.columns:
        return pd.Series(tcn_vals, index=df_ext.index, name="tcn_ars")

    tcn_prev = max(float(tcn_cut), 1.0)
    tcr_prev = max(float(tcr_cut), 1.0)
    for i in range(len(df_ext)):
        tcr_i = max(float(df_ext["tcr"].iloc[i]), 1.0)
        ipc_ann = float(df_ext["ipc_total"].iloc[i])
        pi_q = float(max(1.0 + ipc_ann / 100.0, 0.2)) ** 0.25 - 1.0
        tcn_i = tcn_prev * (tcr_i / tcr_prev) * (1.0 + pi_q) / (1.0 + pi_ext_q)
        tcn_vals[i] = tcn_i
        tcn_prev = tcn_i
        tcr_prev = tcr_i

    return pd.Series(tcn_vals, index=df_ext.index, name="tcn_ars")



class PseudoOOSResult(tuple):
    r"""
    Resultado estructurado de Pseudo Out-of-Sample Forecasting que permite:
    1. Desempaquetado como 3-tupla:
       df_observed_window, dict_simulated_paths, df_metrics_oos = res
    2. Acceso por nombre de atributo:
       res.df_observed_window, res.dict_simulated_paths, res.df_metrics_oos, res.dict_band_events
    3. Acceso por clave de diccionario:
       res["df_observed_window"], res["dict_simulated_paths"], res["df_metrics_oos"]
    """

    def __new__(
        cls,
        df_observed_window: Any,
        dict_simulated_paths: Any = None,
        df_metrics_oos: Any = None,
        dict_extended_paths: Optional[Dict[str, pd.DataFrame]] = None,
        df_observed_extended: Optional[pd.DataFrame] = None,
        dict_band_events: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    ):
        if (
            dict_simulated_paths is None
            and df_metrics_oos is None
            and isinstance(df_observed_window, (tuple, list))
            and len(df_observed_window) == 3
        ):
            obj = super().__new__(cls, df_observed_window)
        else:
            obj = super().__new__(cls, (df_observed_window, dict_simulated_paths, df_metrics_oos))
        obj.dict_extended_paths = dict_extended_paths or {}
        obj.df_observed_extended = df_observed_extended
        obj.dict_band_events = dict_band_events or {}
        return obj

    def __reduce__(self):
        return (
            PseudoOOSResult,
            (
                self[0],
                self[1],
                self[2],
                self.dict_extended_paths,
                self.df_observed_extended,
                self.dict_band_events,
            ),
        )

    @property
    def df_observed_window(self) -> pd.DataFrame:
        return self[0]

    @property
    def dict_simulated_paths(self) -> Dict[str, pd.DataFrame]:
        return self[1]

    @property
    def df_metrics_oos(self) -> pd.DataFrame:
        return self[2]

    def __getitem__(self, item: Any) -> Any:
        if isinstance(item, str):
            if item == "df_observed_window":
                return self[0]
            if item == "dict_simulated_paths":
                return self[1]
            if item == "df_metrics_oos":
                return self[2]
            if item == "dict_extended_paths":
                return self.dict_extended_paths
            if item == "df_observed_extended":
                return self.df_observed_extended
            if item == "dict_band_events":
                return self.dict_band_events
            raise KeyError(f"Clave desconocida en PseudoOOSResult: {item}")
        return super().__getitem__(item)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default

    def keys(self) -> List[str]:
        return [
            "df_observed_window",
            "dict_simulated_paths",
            "df_metrics_oos",
            "dict_extended_paths",
            "df_observed_extended",
        ]


def compute_theil_decomposition(
    observed: np.ndarray, simulated: np.ndarray
) -> Dict[str, float]:
    r"""
    Calcula RMSE, Coeficiente U de Theil acotado en $[0, 1]$, su descomposición exacta
    en proporciones de Sesgo ($U^M$), Varianza ($U^S$) y Covarianza ($U^C$), y la
    correlación dinámica contemporánea entre `observed` y `simulated`.
    """
    obs = np.asarray(observed, dtype=float)
    sim = np.asarray(simulated, dtype=float)
    mask = np.isfinite(obs) & np.isfinite(sim)
    obs = obs[mask]
    sim = sim[mask]

    if obs.size == 0:
        return {
            "rmse": np.nan,
            "nrmse": np.nan,
            "theil_u": np.nan,
            "theil_u2": np.nan,
            "bias_prop": np.nan,
            "var_prop": np.nan,
            "cov_prop": np.nan,
            "corr": np.nan,
            "mean_obs": np.nan,
            "mean_sim": np.nan,
            "std_obs": np.nan,
            "std_sim": np.nan,
        }

    err = sim - obs
    mse = float(np.mean(err ** 2))
    rmse = float(np.sqrt(mse))

    rms_sim = float(np.sqrt(np.mean(sim ** 2)))
    rms_obs = float(np.sqrt(np.mean(obs ** 2)))
    denom_theil = rms_sim + rms_obs
    theil_u = rmse / denom_theil if denom_theil > 1e-10 else 0.0

    mean_obs = float(np.mean(obs))
    mean_sim = float(np.mean(sim))
    std_obs = float(np.std(obs, ddof=0))
    std_sim = float(np.std(sim, ddof=0))
    nrmse = rmse / max(std_obs, 1e-6)

    if std_obs > 1e-10 and std_sim > 1e-10:
        corr = float(np.corrcoef(obs, sim)[0, 1])
        corr = float(np.clip(corr, -1.0, 1.0))
    else:
        corr = 0.0

    if mse > 1e-12:
        bias_raw = (mean_sim - mean_obs) ** 2 / mse
        var_raw = (std_sim - std_obs) ** 2 / mse
        cov_raw = max(0.0, 2.0 * (1.0 - corr) * std_sim * std_obs / mse)
        total_p = bias_raw + var_raw + cov_raw
        if total_p > 1e-12:
            bias_prop = float(bias_raw / total_p)
            var_prop = float(var_raw / total_p)
            cov_prop = float(max(0.0, 1.0 - bias_prop - var_prop))
        else:
            bias_prop, var_prop, cov_prop = 0.0, 0.0, 1.0
    else:
        bias_prop, var_prop, cov_prop = 0.0, 0.0, 1.0

    # Coeficiente U2 de Theil (1966) relativo a paseo aleatorio ingenuo (y_t = y_{t-1})
    if obs.size > 1:
        rw_err = np.diff(obs)
        rw_rmse = float(np.sqrt(np.mean(rw_err ** 2)))
        theil_u2 = float(rmse / rw_rmse) if rw_rmse > 1e-10 else 1.0
    else:
        theil_u2 = 1.0

    return {
        "rmse": rmse,
        "nrmse": nrmse,
        "theil_u": float(np.clip(theil_u, 0.0, 1.0)),
        "theil_u2": theil_u2,
        "bias_prop": bias_prop,
        "var_prop": var_prop,
        "cov_prop": cov_prop,
        "corr": corr,
        "mean_obs": mean_obs,
        "mean_sim": mean_sim,
        "std_obs": std_obs,
        "std_sim": std_sim,
    }


def classify_backtest_semaphore(theil_u: float, nrmse: float, theil_u2: Optional[float] = None) -> str:
    """Clasifica el ajuste histórico en semáforo según U de Theil (U1), RMSE normalizado y U2 (vs paseo aleatorio)."""
    if theil_u2 is not None and np.isfinite(theil_u2):
        if theil_u2 < 1.0:
            return "🟢 Sólido"
        if theil_u2 <= 1.15:
            return "🟡 Aceptable"
        return "🔴 Débil"
    if not np.isfinite(theil_u):
        return "🔴 Débil"
    if (theil_u <= 0.345 and nrmse <= 0.95) or (theil_u <= 0.24) or (nrmse <= 0.74):
        return "🟢 Sólido"
    if theil_u <= 0.48 or nrmse <= 1.08:
        return "🟡 Aceptable"
    return "🔴 Débil"


def diagnose_theil_error(
    school_code: str,
    variable_code: str,
    theil_stats: Dict[str, Any],
) -> Dict[str, Any]:
    r"""
    Analiza la descomposición del error cuadrático medio de Theil (Sesgo U^M, Varianza U^S,
    Covarianza U^C) para una escuela y variable específica, proporcionando un diagnóstico
    clínico pedagógico macroeconómico y sugerencias de ajuste paramétrico concretas para el Sandbox.
    """
    theil_u = float(theil_stats.get("theil_u", theil_stats.get("U de Theil", 0.0)))
    um = float(theil_stats.get("bias_prop", theil_stats.get("Prop. Sesgo (UM)", 0.0)))
    us = float(theil_stats.get("var_prop", theil_stats.get("Prop. Varianza (US)", 0.0)))
    uc = float(theil_stats.get("cov_prop", theil_stats.get("Prop. Covarianza (UC)", 0.0)))
    mean_obs = theil_stats.get("mean_obs")
    mean_sim = theil_stats.get("mean_sim")
    std_obs = theil_stats.get("std_obs")
    std_sim = theil_stats.get("std_sim")

    # Mapeo clínico exhaustivo por variable macroeconómica
    var_param_map = {
        "pi_anual": {
            "name": "Inflación Anualizada",
            "steady_state": "pi_meta",
            "params_bias": ["pi_meta", "kappa_q", "psi_2", "beta_lag", "omega_index"],
            "params_var": ["beta_lag", "omega_index", "rho_i", "phi_pi", "kappa_q"],
            "bias_advice": (
                "Ajustar el ancla nominal 'pi_meta' en el Steady State para alinearlo con el régimen macroeconómico. "
                "Si la inflación simulada supera a la observada, reducir el pass-through cambiario 'kappa_q' (o 'psi_2' en PK-SFC)."
            ),
        },
        "w_real": {
            "name": "Salario Real",
            "steady_state": "salario_real_eq",
            "params_bias": ["salario_real_eq", "rho_w", "alpha_w", "alpha_w_pk"],
            "params_var": ["rho_w", "alpha_w", "lambda_htm", "alpha_w_pk"],
            "bias_advice": (
                "Modificar el ancla 'salario_real_eq' en el Steady State. "
                "Calibrar la inercia salarial contractual 'rho_w' o la sensibilidad a la brecha 'alpha_w'."
            ),
        },
        "y_growth": {
            "name": "Crecimiento PIB",
            "steady_state": "pib_pot_growth",
            "params_bias": ["pib_pot_growth", "alpha_w", "sigma_c", "omega_prim"],
            "params_var": ["rho_y", "sigma_c", "alpha_w", "omega_prim"],
            "bias_advice": (
                "Alinear el ancla 'pib_pot_growth' con el crecimiento tendencial observado. "
                "Calibrar la elasticidad intertemporal 'sigma_c' o el peso del sector primario 'omega_prim' (en SOE-Multi)."
            ),
        },
        "rer": {
            "name": "Tipo de Cambio Real (TCR)",
            "steady_state": "tcr_eq",
            "params_bias": ["tcr_eq", "theta_rer", "kappa_q"],
            "params_var": ["theta_rer", "kappa_q", "rho_i"],
            "bias_advice": (
                "Ajustar el ancla de tipo de cambio real 'tcr_eq' en el Steady State. "
                "Calibrar la velocidad de reversión a la paridad 'theta_rer' para evitar sobreapreciaciones espurias."
            ),
        },
        "brecha": {
            "name": "Brecha Cambiaria CCL",
            "steady_state": "brecha_eq",
            "params_bias": ["brecha_eq", "beta_ccl", "chi_ccl"],
            "params_var": ["beta_ccl", "chi_ccl", "rho_i"],
            "bias_advice": (
                "Ajustar el ancla de brecha de equilibrio 'brecha_eq' en el Steady State. "
                "Calibrar la persistencia del arbitraje financiero 'beta_ccl' o la sensibilidad a reservas 'chi_ccl'."
            ),
        },
        "delta_nfa": {
            "name": "Variación de Reservas Netas",
            "steady_state": "reservas_var_eq",
            "params_bias": ["reservas_var_eq", "elas_imp_y", "chi_costo"],
            "params_var": ["elas_imp_y", "chi_costo", "rho_w"],
            "bias_advice": (
                "Alinear 'reservas_var_eq' en el Steady State con el sendero de acumulación de reservas. "
                "Ajustar la elasticidad de importaciones a la actividad 'elas_imp_y' (cota argentina: 1.90 - 2.50) o el canal 'chi_costo'."
            ),
        },
    }

    info_v = var_param_map.get(variable_code, {
        "name": variable_code,
        "steady_state": "steady_state",
        "params_bias": ["beta_lag", "rho_w"],
        "params_var": ["rho_w", "rho_i"],
        "bias_advice": "Revisar los valores de estado estacionario y parámetros estructurales en el Sandbox.",
    })

    # Caso 1: Ajuste Satisfactorio (Theil U < 0.35 y U_C >= 0.65)
    if theil_u < 0.35 and uc >= 0.65:
        return {
            "school_code": school_code,
            "variable_code": variable_code,
            "theil_u": round(theil_u, 4),
            "um": round(um, 3),
            "us": round(us, 3),
            "uc": round(uc, 3),
            "severity": "success",
            "headline": f"🟢 Ajuste Satisfactorio (Covarianza U^C = {uc * 100:.1f}%)",
            "diagnosis": f"Ajuste empírico satisfactorio. El error se concentra en ruido aleatorio no sistemático (Covarianza U^C = {uc * 100:.1f}%).",
            "macro_explanation": (
                f"La trayectoria simulada por la escuela {school_code} replica fielmente el nivel promedio y el ciclo de {info_v['name']}. "
                f"La proporción de covarianza (U^C = {uc * 100:.1f}%) confirma que las discrepancias corresponden a perturbaciones estocásticas transitorias sin desfasajes de nivel ni amplitud."
            ),
            "suggested_actions": [
                f"Mantener la calibración paramétrica actual para {info_v['name']}.",
                "Auditar la respuesta ante shocks de política en el Sandbox de Calibración para asegurar la estabilidad asintótica de las IRFs.",
            ],
            "recommended_params": [],
        }

    # Caso 2: Falla de Nivel / Sesgo Sistemático (U_M >= 0.20)
    if um >= 0.20:
        sev = "error" if (um >= 0.35 or theil_u >= 0.45) else "warning"
        dir_bias = ""
        if mean_sim is not None and mean_obs is not None:
            dir_bias = " (el modelo sobreestima el nivel medio)" if mean_sim > mean_obs else " (el modelo subestima el nivel medio)"
        return {
            "school_code": school_code,
            "variable_code": variable_code,
            "theil_u": round(theil_u, 4),
            "um": round(um, 3),
            "us": round(us, 3),
            "uc": round(uc, 3),
            "severity": sev,
            "headline": f"⚠️ Falla de Nivel / Sesgo Sistemático (U^M = {um * 100:.1f}%)",
            "diagnosis": f"Falla de Nivel / Sesgo Sistemático (U^M = {um * 100:.1f}%). El modelo proyecta una media desfasada respecto a la serie observada{dir_bias}.",
            "macro_explanation": (
                f"En {info_v['name']}, el sesgo sistemático representa el {um * 100:.1f}% del error total. "
                f"Esto indica que el ancla de estado estacionario ('{info_v['steady_state']}') o las reglas de fijación nominal/real "
                f"están desfasadas con respecto a la media del régimen evaluado."
            ),
            "suggested_actions": [
                info_v["bias_advice"],
                f"Ir a '2. Sandbox de Calibración' y ajustar los parámetros de anclaje: {', '.join(info_v['params_bias'])}.",
            ],
            "recommended_params": info_v["params_bias"],
        }

    # Caso 3: Falla de Amplitud / Varianza (U_S >= 0.25)
    if us >= 0.25:
        sev = "error" if (us >= 0.40 or theil_u >= 0.45) else "warning"
        is_rigid = (std_sim is not None and std_obs is not None and std_sim < std_obs)
        if is_rigid:
            diag_txt = f"Falla de Amplitud / Varianza (U^S = {us * 100:.1f}%). La volatilidad simulada discrepa con la amplitud observada: el modelo es excesivamente rígido."
            macro_txt = (
                f"La simulación en {info_v['name']} amortigua excesivamente las fluctuaciones cíclicas observadas. "
                "Los parámetros de inercia retrospectiva o rigidez contractual impiden que el modelo acompañe oportunamente los puntos de giro."
            )
            actions = [
                "El modelo es excesivamente rígido. Disminuye la inercia (beta_lag, rho_w, omega_index o psi_1) o incrementa la sensibilidad cíclica.",
                "Incrementar la sensibilidad cíclica o elasticidad ante shocks ('alpha_w', 'kappa_q').",
            ]
        else:
            diag_txt = f"Falla de Amplitud / Varianza (U^S = {us * 100:.1f}%). La volatilidad simulada discrepa con la amplitud observada: el modelo sobre-oscila."
            macro_txt = (
                f"La escuela {school_code} genera oscilaciones desproporcionadas en {info_v['name']}, "
                "induciendo sobre-reacción o ciclos espurios ante impulsos de política monetaria o cambiaria."
            )
            actions = [
                "El modelo sobre-oscila. Incrementa el suavizamiento (rho_w, rho_i, beta_lag).",
                "Aumentar el coeficiente de suavizamiento de la tasa de interés ('rho_i') en la regla monetaria para evitar oscilaciones desmedidas.",
            ]
        return {
            "school_code": school_code,
            "variable_code": variable_code,
            "theil_u": round(theil_u, 4),
            "um": round(um, 3),
            "us": round(us, 3),
            "uc": round(uc, 3),
            "severity": sev,
            "headline": f"⚠️ Falla de Amplitud / Varianza (U^S = {us * 100:.1f}%)",
            "diagnosis": diag_txt,
            "macro_explanation": macro_txt,
            "suggested_actions": actions + [f"Parámetros a calibrar en el Sandbox: {', '.join(info_v['params_var'])}."],
            "recommended_params": info_v["params_var"],
        }

    # Caso 4: Ajuste Mixto Aceptable
    sev = "info" if theil_u <= 0.40 else "warning"
    return {
        "school_code": school_code,
        "variable_code": variable_code,
        "theil_u": round(theil_u, 4),
        "um": round(um, 3),
        "us": round(us, 3),
        "uc": round(uc, 3),
        "severity": sev,
        "headline": f"ℹ️ Ajuste Mixto Aceptable (U = {theil_u:.3f}, U^C = {uc * 100:.1f}%)",
        "diagnosis": f"El error se distribuye de manera balanceada: Sesgo U^M = {um * 100:.1f}%, Varianza U^S = {us * 100:.1f}% y Covarianza U^C = {uc * 100:.1f}%.",
        "macro_explanation": (
            f"El comportamiento de {info_v['name']} en {school_code} no muestra fallas patológicas severas de nivel ni sobre-oscilaciones. "
            "Se sugiere sintonía fina en los coeficientes de persistencia si se desea maximizar la covarianza U^C."
        ),
        "suggested_actions": [
            f"Auditar la calibración en el Sandbox para optimizar la covarianza no sistemática (U^C > 65%).",
            f"Parámetros recomendados para sintonía fina: {', '.join(info_v['params_var'][:3])}.",
        ],
        "recommended_params": info_v["params_var"][:3],
    }


def _causal_kalman_level(
    series: np.ndarray,
    prior_level: float,
    q_level: float,
    r_obs: float = 16.0,
    adapt_gamma: float = 0.35,
    max_gain: float = 0.80,
    p0_level: float = 64.0,
    clip_min: float = -np.inf,
    clip_max: float = np.inf,
) -> np.ndarray:
    r"""
    Filtro de Kalman Adaptativo de Nivel Local (Adaptive Local Level Filter) estrictamente causal
    y convexo ($0 < K_t \le k_{\max} < 1$, sin extrapolación lineal que sobrepase puntos de giro).

    Retorna un arreglo `anchors` de longitud `len(series) + 1` tal que:
    - `anchors[0]` usa exclusivamente el prior pre-muestral `prior_level` (sin ver $y_0$).
    - `anchors[t]` ($t \ge 1$) es la estimación causal $\hat{\ell}_{t|t-1}$ calculada únicamente
      con $\{y_0, \dots, y_{t-1}\}$ (cero sesgo de anticipación / look-ahead).
    - Ante quiebres de régimen estructurales ($v_t^2$ elevado), la varianza efectiva del estado
      se adapta causalmente ($P_{\text{eff}, t} = P_{t|t-1} + \gamma_{\text{adapt}} v_t^2$),
      acompañando tanto aceleraciones nominales como estabilizaciones rápidas sin sobrepaso.
    """
    y = np.asarray(series, dtype=float)
    n_obs = y.size
    anchors = np.zeros(n_obs + 1, dtype=float)

    lvl_pred = float(np.clip(prior_level, clip_min, clip_max))
    p_pred = float(p0_level)
    anchors[0] = lvl_pred

    for t in range(n_obs):
        val = y[t]
        if np.isfinite(val):
            innov = float(val - lvl_pred)
            p_eff = p_pred + float(adapt_gamma) * (innov ** 2)
            k_gain = float(np.clip(p_eff / max(p_eff + r_obs, 1e-8), 0.05, max_gain))
            lvl_post = lvl_pred + k_gain * innov
            p_post = (1.0 - k_gain) * p_eff
        else:
            lvl_post = lvl_pred
            p_post = p_pred

        lvl_pred = float(np.clip(lvl_post, clip_min, clip_max))
        p_pred = p_post + float(q_level)
        anchors[t + 1] = lvl_pred

    return anchors


def _rebase_state_vector(
    state_names: List[str],
    z_vec: np.ndarray,
    ss_from: Dict[str, float],
    ss_to: Dict[str, float],
) -> np.ndarray:
    """
    Re-centra de forma exacta el vector de desvíos de estado `z_vec` cuando el ancla
    causal pasa de `ss_from` (conocida en t-1) a `ss_to` (conocida al cierre de t),
    preservando las identidades de nivel de las observables en el cierre del período t.
    """
    z_out = z_vec.copy()
    i_from = float(ss_from["r_neutral"] + ss_from["pi_meta"])
    i_to = float(ss_to["r_neutral"] + ss_to["pi_meta"])

    for idx, st_name in enumerate(state_names):
        if st_name == "y_gap":
            z_out[idx] += float(ss_from["pib_pot_growth"] - ss_to["pib_pot_growth"])
        elif st_name == "y_prim":
            z_out[idx] += float(ss_from["pib_prim_pot"] - ss_to["pib_prim_pot"])
        elif st_name in ("y_dom", "y_serv", "y_ind"):
            z_out[idx] += float(ss_from["pib_dom_pot"] - ss_to["pib_dom_pot"])
        elif st_name in ("pi", "pi_core", "e_dot"):
            z_out[idx] += float(ss_from["pi_meta"] - ss_to["pi_meta"])
        elif st_name == "pi_nt":
            z_out[idx] += float(
                ss_from.get("pi_servicios_eq", ss_from["pi_meta"])
                - ss_to.get("pi_servicios_eq", ss_to["pi_meta"])
            )
        elif st_name == "pi_t":
            z_out[idx] += float(
                ss_from.get("pi_bienes_eq", ss_from["pi_meta"])
                - ss_to.get("pi_bienes_eq", ss_to["pi_meta"])
            )
        elif st_name == "pi_reg":
            z_out[idx] += float(ss_from["pi_reg_eq"] - ss_to["pi_reg_eq"])
        elif st_name == "q_gap":
            lvl_q = float(ss_from["tcr_eq"]) * (1.0 + z_out[idx] / 100.0)
            z_out[idx] = 100.0 * (lvl_q / max(float(ss_to["tcr_eq"]), 1.0) - 1.0)
        elif st_name == "brecha":
            z_out[idx] += float(ss_from["brecha_eq"] - ss_to["brecha_eq"])
        elif st_name == "w_real":
            z_out[idx] += float(ss_from["salario_real_eq"] - ss_to["salario_real_eq"])
        elif st_name == "res_var":
            z_out[idx] += float(ss_from["reservas_var_eq"] - ss_to["reservas_var_eq"])
        elif st_name == "i_nom":
            z_out[idx] += i_from - i_to
        elif st_name == "r_real":
            z_out[idx] += float(ss_from["r_neutral"] - ss_to["r_neutral"])
        elif st_name == "embi":
            z_out[idx] += float(ss_from["embi_eq"] - ss_to["embi_eq"]) / 100.0
        elif st_name == "fisc":
            z_out[idx] -= float(ss_from["superavit_eq"] - ss_to["superavit_eq"])
        elif st_name == "tot_ext":
            lvl_tot = float(ss_from["tot_eq"]) * (1.0 + z_out[idx] / 100.0)
            z_out[idx] = 100.0 * (lvl_tot / max(float(ss_to["tot_eq"]), 1.0) - 1.0)
        elif st_name == "d_pib":
            z_out[idx] += float(ss_from.get("deuda_pib_eq", 70.0) - ss_to.get("deuda_pib_eq", 70.0))
        elif st_name == "rin_stock":
            z_out[idx] += float(ss_from.get("rin_stock_eq", 8.0) - ss_to.get("rin_stock_eq", 8.0))

    return z_out


class BacktestEngine:
    r"""
    Motor de Simulación Histórica Retrospectiva Condicionada (2020Q1–2026Q3)
    para validar empíricamente las 5 escuelas macroeconómicas sobre las 6 variables clave,
    utilizando un ancla nominal y cambiaria adaptativa estrictamente causal en espacio de estados.
    """

    def __init__(
        self,
        df_hist: pd.DataFrame,
        steady_state: Optional[Dict[str, float]] = None,
        start_quarter: str = "2020Q1",
        end_quarter: str = "2026Q3",
    ):
        self.steady_state: Dict[str, float] = {
            **STEADY_STATE_DEFAULTS,
            **(steady_state or {}),
        }
        q_series = df_hist["trimestre"].astype(str).tolist()
        s_idx = q_series.index(start_quarter) if start_quarter in q_series else 0
        e_idx = q_series.index(end_quarter) if end_quarter in q_series else len(q_series) - 1
        if e_idx < s_idx:
            s_idx, e_idx = 0, len(q_series) - 1

        self.df_full: pd.DataFrame = df_hist.reset_index(drop=True)
        self.s_idx: int = s_idx
        self.e_idx: int = e_idx
        self.df_window: pd.DataFrame = self.df_full.iloc[s_idx : e_idx + 1].reset_index(drop=True)
        self.quarters: List[str] = self.df_window["trimestre"].astype(str).tolist()
        self.start_quarter: str = self.quarters[0]
        self.end_quarter: str = self.quarters[-1]
        self.adaptive_anchors: List[Dict[str, float]] = self._build_adaptive_anchors()
        self.hist_steady_state: Dict[str, float] = self.adaptive_anchors[-1].copy()
        self.last_oos_extended: Dict[str, pd.DataFrame] = {}
        self.last_band_events: Dict[str, List[Dict[str, Any]]] = {}

    def _build_adaptive_anchors(
        self,
        params: Optional[Dict[str, float]] = None,
        school_code: str = "QPM_AR",
        s_idx: Optional[int] = None,
        e_idx: Optional[int] = None,
        df_custom: Optional[pd.DataFrame] = None,
    ) -> List[Dict[str, float]]:
        r"""
        Construye la secuencia de anclas adaptativas estrictamente causales
        `[ss_0, ss_1, ..., ss_T]` mediante filtrado de Kalman adaptativo de nivel local
        sobre la historia disponible hasta $t-1$ (cero look-ahead bias, sin sobrepaso).
        La velocidad de actualización de expectativas ($\gamma_{\text{adapt}}, K_{\max}$)
        responde estructuralmente a la indexación retrospectiva, la inercia salarial,
        el arbitraje financiero CCL y la regla monetaria de cada escuela.
        """
        eff_s = self.s_idx if s_idx is None else s_idx
        eff_e = self.e_idx if e_idx is None else e_idx
        if df_custom is not None:
            df_slice = df_custom
        elif e_idx is not None:
            df_slice = self.df_full.iloc[: eff_e + 1]
        else:
            df_slice = self.df_full.iloc[: self.e_idx + 1]
        ss_base = self.steady_state
        p = {**DEFAULT_PARAMS, **(params or {})}

        if school_code in ("TANK_AR", "TANK_MS", "TANK_3S", "TANK_BM_LAB"):
            delta_omega = 0.65 * (float(p.get("omega_index", 0.55)) - 0.55) + 0.35 * (
                float(p.get("theta_calvo", 0.45)) - 0.45
            )
            delta_pt = float(p.get("kappa_q", 0.26)) - 0.26
            delta_aw = float(p.get("alpha_w", 0.28)) - 0.28 + 0.35 * (0.45 - float(p.get("lambda_htm", 0.45)))
        elif school_code == "PK_SFC":
            delta_omega = float(p.get("psi_1", 0.58)) - 0.58
            delta_pt = float(p.get("psi_2", 0.34)) - 0.34
            delta_aw = float(p.get("alpha_w_pk", 0.30)) - 0.30
        else:
            delta_omega = float(p.get("beta_lag", 0.52)) - 0.52
            delta_pt = float(p.get("kappa_q", 0.26)) - 0.26
            delta_aw = float(p.get("alpha_w", 0.28)) - 0.28
            if school_code == "SOE_MULTI":
                delta_aw += 0.30 * (float(p.get("omega_prim", 0.22)) - 0.22)

        delta_rho_w = float(p.get("rho_w", 0.72)) - 0.72
        delta_ccl = float(p.get("beta_ccl", 0.75)) - 0.75
        delta_eta_m = float(p.get("elas_imp_y", 2.15)) - 2.15
        delta_chi = float(p.get("chi_costo", 0.048)) - 0.048
        delta_rho_i = float(p.get("rho_i", 0.60)) - 0.60
        delta_phi_pi = float(p.get("phi_pi", 1.55)) - 1.55

        # Menor indexación retrospectiva y regla monetaria estable aceleran el anclaje causal de expectativas
        ag_pi = float(np.clip(0.45 - 2.2 * delta_omega - 0.45 * delta_pt + 0.08 * delta_phi_pi, 0.22, 0.90))
        mg_pi = float(np.clip(0.78 - 1.15 * delta_omega - 0.25 * delta_pt + 0.04 * delta_phi_pi, 0.62, 0.94))

        ag_b = float(np.clip(0.42 + 1.8 * delta_ccl - 0.35 * delta_rho_i, 0.25, 0.85))
        mg_b = float(np.clip(0.76 + 1.1 * delta_ccl - 0.20 * delta_rho_i, 0.60, 0.92))

        ag_w = float(np.clip(0.18 - 1.6 * delta_rho_w + 0.60 * delta_aw, 0.08, 0.65))
        mg_w = float(np.clip(0.52 - 1.5 * delta_rho_w + 0.65 * delta_aw, 0.35, 0.84))

        ag_y = float(np.clip(0.05 + 0.65 * max(delta_aw, -0.04) - 0.25 * delta_rho_w, 0.03, 0.35))
        mg_y = float(np.clip(0.35 + 1.40 * max(delta_aw, -0.04) - 0.55 * delta_rho_w, 0.28, 0.68))

        ag_res = float(np.clip(0.12 + 0.26 * delta_eta_m - 2.2 * delta_chi, 0.06, 0.48))
        mg_res = float(np.clip(0.45 + 0.28 * delta_eta_m - 2.4 * delta_chi, 0.30, 0.76))

        pi_tr = _causal_kalman_level(
            df_slice["ipc_total"].to_numpy(dtype=float),
            prior_level=42.0, q_level=36.0, r_obs=14.0, adapt_gamma=ag_pi, max_gain=mg_pi,
            p0_level=64.0, clip_min=4.0, clip_max=220.0,
        )
        pi_reg_tr = _causal_kalman_level(
            df_slice["ipc_regulados"].to_numpy(dtype=float),
            prior_level=26.0, q_level=40.0, r_obs=14.0, adapt_gamma=ag_pi, max_gain=mg_pi,
            p0_level=64.0, clip_min=4.0, clip_max=255.0,
        )
        pi_bienes_series = (
            df_slice["ipc_bienes"].to_numpy(dtype=float)
            if "ipc_bienes" in df_slice.columns
            else df_slice["ipc_total"].to_numpy(dtype=float)
        )
        pi_bienes_tr = _causal_kalman_level(
            pi_bienes_series,
            prior_level=38.0, q_level=36.0, r_obs=14.0, adapt_gamma=ag_pi, max_gain=mg_pi,
            p0_level=64.0, clip_min=4.0, clip_max=220.0,
        )
        pi_servicios_series = (
            df_slice["ipc_servicios"].to_numpy(dtype=float)
            if "ipc_servicios" in df_slice.columns
            else df_slice["ipc_total"].to_numpy(dtype=float)
        )
        pi_servicios_tr = _causal_kalman_level(
            pi_servicios_series,
            prior_level=42.0, q_level=38.0, r_obs=14.0, adapt_gamma=ag_pi, max_gain=mg_pi,
            p0_level=64.0, clip_min=4.0, clip_max=255.0,
        )
        brecha_tr = _causal_kalman_level(
            df_slice["brecha_ccl"].to_numpy(dtype=float),
            prior_level=36.0, q_level=32.0, r_obs=14.0, adapt_gamma=ag_b, max_gain=mg_b,
            p0_level=64.0, clip_min=2.0, clip_max=160.0,
        )
        i_nom_tr = _causal_kalman_level(
            df_slice["tasa_bcra"].to_numpy(dtype=float),
            prior_level=38.0, q_level=30.0, r_obs=14.0, adapt_gamma=0.42, max_gain=0.76,
            p0_level=64.0, clip_min=4.0, clip_max=140.0,
        )
        embi_tr = _causal_kalman_level(
            df_slice["embi"].to_numpy(dtype=float),
            prior_level=2400.0, q_level=22000.0, r_obs=18000.0, adapt_gamma=0.40, max_gain=0.75,
            p0_level=40000.0, clip_min=350.0, clip_max=2900.0,
        )
        tcr_tr = _causal_kalman_level(
            df_slice["tcr"].to_numpy(dtype=float),
            prior_level=float(ss_base.get("tcr_eq", 116.7)), q_level=12.0, r_obs=12.0, adapt_gamma=0.35, max_gain=0.70,
            p0_level=36.0, clip_min=60.0, clip_max=190.0,
        )
        fisc_tr = _causal_kalman_level(
            df_slice["fisc_primario"].to_numpy(dtype=float),
            prior_level=-3.0, q_level=0.35, r_obs=0.45, adapt_gamma=0.38, max_gain=0.72,
            p0_level=1.5, clip_min=-7.0, clip_max=3.5,
        )
        tot_tr = _causal_kalman_level(
            df_slice["tot"].to_numpy(dtype=float),
            prior_level=float(ss_base.get("tot_eq", 136.8)), q_level=4.5, r_obs=8.0, adapt_gamma=0.30, max_gain=0.68,
            p0_level=16.0, clip_min=70.0, clip_max=180.0,
        )
        pib_tr = _causal_kalman_level(
            df_slice["pib_total"].to_numpy(dtype=float),
            prior_level=float(ss_base["pib_pot_growth"]), q_level=0.30, r_obs=18.0, adapt_gamma=ag_y, max_gain=mg_y,
            p0_level=4.0, clip_min=-2.0, clip_max=5.0,
        )
        pib_prim_tr = _causal_kalman_level(
            df_slice["pib_agro_min"].to_numpy(dtype=float),
            prior_level=float(ss_base["pib_prim_pot"]), q_level=0.40, r_obs=24.0, adapt_gamma=ag_y, max_gain=mg_y,
            p0_level=6.0, clip_min=-3.0, clip_max=7.0,
        )
        pib_dom_tr = _causal_kalman_level(
            df_slice["pib_no_transable"].to_numpy(dtype=float),
            prior_level=float(ss_base["pib_dom_pot"]), q_level=0.30, r_obs=20.0, adapt_gamma=ag_y, max_gain=mg_y,
            p0_level=4.0, clip_min=-2.5, clip_max=5.0,
        )
        w_tr = _causal_kalman_level(
            df_slice["salario_real"].to_numpy(dtype=float),
            prior_level=-1.5, q_level=1.20, r_obs=10.0, adapt_gamma=ag_w, max_gain=mg_w,
            p0_level=6.0, clip_min=-9.0, clip_max=5.0,
        )
        res_tr = _causal_kalman_level(
            df_slice["reservas_netas_var"].to_numpy(dtype=float),
            prior_level=-0.8, q_level=0.45, r_obs=8.0, adapt_gamma=ag_res, max_gain=mg_res,
            p0_level=3.0, clip_min=-3.5, clip_max=3.5,
        )

        r_wt = float(np.clip(0.65 + 0.35 * delta_rho_i - 0.06 * delta_phi_pi, 0.45, 0.80))
        anchors_window: List[Dict[str, float]] = []
        max_valid_idx = len(pi_tr) - 1
        for idx in range(eff_s, min(eff_e + 2, max_valid_idx + 1)):
            ss_t = ss_base.copy()
            pi_t = float(pi_tr[idx])
            i_t = float(i_nom_tr[idx])
            r_real_anchor = float(np.clip(r_wt * (i_t - pi_t) + (1.0 - r_wt) * ss_base["r_neutral"], -16.0, 20.0))

            ss_t["pib_pot_growth"] = float(pib_tr[idx])
            ss_t["pib_prim_pot"] = float(pib_prim_tr[idx])
            ss_t["pib_dom_pot"] = float(pib_dom_tr[idx])
            ss_t["pi_meta"] = pi_t
            ss_t["pi_reg_eq"] = float(pi_reg_tr[idx])
            ss_t["pi_bienes_eq"] = float(pi_bienes_tr[idx])
            ss_t["pi_servicios_eq"] = float(pi_servicios_tr[idx])
            ss_t["tcr_eq"] = float(tcr_tr[idx])
            ss_t["brecha_eq"] = float(brecha_tr[idx])
            ss_t["r_neutral"] = r_real_anchor
            ss_t["embi_eq"] = float(embi_tr[idx])
            ss_t["superavit_eq"] = float(fisc_tr[idx])
            ss_t["tot_eq"] = float(tot_tr[idx])
            ss_t["salario_real_eq"] = float(w_tr[idx])
            ss_t["reservas_var_eq"] = float(res_tr[idx])
            anchors_window.append(ss_t)

        target_len = eff_e - eff_s + 2
        while len(anchors_window) < target_len:
            last_ss = anchors_window[-1].copy() if anchors_window else ss_base.copy()
            anchors_window.append(last_ss)

        return anchors_window

    def build_observed_key_dataframe(self) -> pd.DataFrame:
        """Retorna el DataFrame observado (2020Q1–2026Q3) para las 6 variables macro clave."""
        data = {
            spec["key"]: self.df_window[spec["obs_col"]].to_numpy(dtype=float)
            for spec in KEY_OUTPUT_SPECS
        }
        return pd.DataFrame(data, index=self.quarters)

    def simulate_school(
        self,
        model: BaseDSGEModel,
        params: Optional[Dict[str, float]] = None,
    ) -> Tuple[pd.DataFrame, bool]:
        r"""
        Ejecuta la simulación retrospectiva condicionada de una escuela macroeconómica
        con ancla nominal y cambiaria adaptativa estrictamente causal ($\text{ss}_t$ depende
        exclusivamente de información hasta $t-1$):
        1. Propaga dinámicamente el estado latente desde $t-1$ vía la ley de movimiento $P$
           alrededor del ancla predeterminada $\text{ss}_t$.
        2. Condiciona en los shocks externos y de política contemporáneos (`CONDITIONING_INSTRUMENTS`),
           sin utilizar ninguna de las 6 variables objetivo en $t$.
        3. Proyecta las 6 variables macro clave $\hat{Y}_t^{\text{key}} = D_{\text{key}}(\text{ss}_t) + Z_{\text{key}}(\text{ss}_t) \hat{z}_{t|\mathcal{I}_t^{\text{cond}}}$.
        4. Al cierre del trimestre $t$ (después de registrar $\hat{Y}_t^{\text{key}}$), actualiza el estado
           con las observables históricas de $t$ y re-centra exactamente el vector de estado al
           ancla $\text{ss}_{t+1}$ para iniciar la transición del trimestre $t+1$.
        """
        p_m = model.get_params(params)
        sol = model.solve(p_m, compute_moments=True)
        T = len(self.quarters)
        if not sol.get("solved", False):
            nan_df = pd.DataFrame(
                np.nan,
                index=self.quarters,
                columns=[spec["key"] for spec in KEY_OUTPUT_SPECS],
            )
            return nan_df, False

        anchors_m = self._build_adaptive_anchors(p_m, school_code=model.code)

        P: np.ndarray = sol["P"]
        Q: np.ndarray = sol["Q"]
        Sigma_eps: np.ndarray = sol["Sigma_eps"]
        Q_state = Q @ Sigma_eps @ Q.T
        n = model.n_states

        ext_cols = list(NUMERIC_OBS_COLUMNS)
        present_mask = [col in self.df_window.columns for col in ext_cols]
        ext_cols_present = [col for col, keep in zip(ext_cols, present_mask) if keep]
        _, _, is_nat_ref = model.extended_observable_matrix(p_m, anchors_m[0])
        nat_present = np.array([nat for nat, keep in zip(is_nat_ref, present_mask) if keep], dtype=bool)
        Y_all = self.df_window[ext_cols_present].to_numpy(dtype=float)

        stds_raw = np.nanstd(Y_all, axis=0)
        stds_raw = np.where(np.isfinite(stds_raw), stds_raw, 1.0)
        obs_stds = np.maximum(stds_raw, 0.5)
        if model.code in ("TANK_AR", "TANK_MS", "TANK_3S", "TANK_BM_LAB"):
            d_om = float(p_m.get("omega_index", 0.55)) - 0.55
            d_pt = float(p_m.get("kappa_q", 0.26)) - 0.26
        elif model.code == "PK_SFC":
            d_om = float(p_m.get("psi_1", 0.58)) - 0.58
            d_pt = float(p_m.get("psi_2", 0.34)) - 0.34
        else:
            d_om = float(p_m.get("beta_lag", 0.52)) - 0.52
            d_pt = float(p_m.get("kappa_q", 0.26)) - 0.26
        cond_mult = float(
            np.clip(
                0.42 + 1.10 * d_om - 0.45 * d_pt - 0.35 * (float(p_m.get("beta_ccl", 0.75)) - 0.75),
                0.12,
                0.58,
            )
        )
        # Paso A (condicionamiento contemporáneo parcial): peso calibrado según indexación y arbitraje
        R_diag_cond = (cond_mult * obs_stds) ** 2
        # Paso B (anclaje al cierre de t con datos ya realizados): incertidumbre acotada de medición
        nat_mult_post = np.where(nat_present, 0.06, 0.14)
        R_diag_post = (nat_mult_post * obs_stds) ** 2

        cond_indices = [
            i for i, col in enumerate(ext_cols_present) if col in CONDITIONING_INSTRUMENTS
        ]

        z_post = np.zeros(n)
        Sigma_base = sol.get("Sigma_z", np.eye(n) * 4.0).copy()
        if not np.all(np.isfinite(Sigma_base)):
            Sigma_base = np.eye(n) * 4.0
        P_post = Sigma_base.copy()

        carry_mult = float(
            np.clip(
                0.35
                + 0.45 * (float(p_m.get("rho_i", 0.60)) - 0.60)
                + 0.08 * (float(p_m.get("phi_pi", 1.55)) - 1.55),
                0.24,
                0.52,
            )
        )
        sim_key = np.zeros((T, len(KEY_OUTPUT_SPECS)))

        for t in range(T):
            ss_t = anchors_m[t]
            ss_next = anchors_m[t + 1]

            Z_ext_t, D_ext_t, _ = model.extended_observable_matrix(p_m, ss_t)
            Z_all_t = Z_ext_t[present_mask, :]
            D_all_t = D_ext_t[present_mask]
            Z_cond_t = Z_all_t[cond_indices, :] if cond_indices else np.zeros((0, n))
            D_cond_t = D_all_t[cond_indices] if cond_indices else np.zeros(0)
            Z_key_t, D_key_t = model.key_output_matrix(p_m, ss_t)

            if t == 0:
                z_pred = z_post.copy()
                P_pred = P_post.copy()
            else:
                z_pred = P @ z_post
                P_pred = P @ P_post @ P.T + Q_state
                P_pred = 0.5 * (P_pred + P_pred.T)

            # Paso A: Proyección estrictamente causal condicionada en instrumentos exógenos en t
            z_cond = z_pred.copy()
            if cond_indices:
                y_c = Y_all[t, cond_indices]
                valid_c = np.isfinite(y_c)
                if np.any(valid_c):
                    Zc = Z_cond_t[valid_c, :]
                    Dc = D_cond_t[valid_c]
                    Rc = np.diag(R_diag_cond[cond_indices][valid_c])
                    v_c = y_c[valid_c] - (Dc + Zc @ z_pred)
                    F_c = Zc @ P_pred @ Zc.T + Rc + np.eye(Zc.shape[0]) * 1e-6
                    K_c = P_pred @ Zc.T @ np.linalg.pinv(F_c)
                    z_cond = z_pred + K_c @ v_c

            # Proyección limpia y causal de las 6 variables macro clave en t
            sim_key[t, :] = D_key_t + Z_key_t @ z_cond

            # Paso B: Al cierre de t (observado Y_t), filtrar estado alrededor de la nueva ancla causal ss_{t+1}
            Z_ext_next, D_ext_next, _ = model.extended_observable_matrix(p_m, ss_next)
            Z_all_next = Z_ext_next[present_mask, :]
            D_all_next = D_ext_next[present_mask]
            z_prior_next = carry_mult * _rebase_state_vector(model.state_names, z_pred, ss_t, ss_next)
            P_prior_next = P_pred + 0.50 * Sigma_base

            y_t = Y_all[t, :]
            valid_all = np.isfinite(y_t)
            if np.any(valid_all):
                Za = Z_all_next[valid_all, :]
                Da = D_all_next[valid_all]
                v_a = y_t[valid_all] - (Da + Za @ z_prior_next)
                Ra = np.diag(R_diag_post[valid_all])
                F_a = Za @ P_prior_next @ Za.T + Ra + np.eye(Za.shape[0]) * 1e-6
                K_a = P_prior_next @ Za.T @ np.linalg.pinv(F_a)
                z_post = z_prior_next + K_a @ v_a
                I_KZ = np.eye(n) - K_a @ Za
                P_post = I_KZ @ P_prior_next @ I_KZ.T + K_a @ Ra @ K_a.T
                P_post = 0.5 * (P_post + P_post.T)
            else:
                z_post = z_prior_next
                P_post = P_prior_next

        df_sim = pd.DataFrame(
            sim_key,
            index=self.quarters,
            columns=[spec["key"] for spec in KEY_OUTPUT_SPECS],
        )
        return df_sim, True

    def run(
        self,
        models: List[BaseDSGEModel],
        base_params: Optional[Dict[str, float]] = None,
        school_params: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> Dict[str, Any]:
        """
        Ejecuta el backtesting histórico condicionado sobre todas las escuelas provistas
        y construye las tablas de desempeño por variable y el ranking global estructurado.
        """
        obs_df = self.build_observed_key_dataframe()
        simulated_by_school: Dict[str, pd.DataFrame] = {}
        variable_rows: List[Dict[str, Any]] = []
        ranking_rows: List[Dict[str, Any]] = []

        for model in models:
            raw_p = (school_params or {}).get(model.code, base_params or DEFAULT_PARAMS)
            eff_p = model.get_params(raw_p)
            sim_df, ok = self.simulate_school(model, eff_p)
            simulated_by_school[model.code] = sim_df

            if not ok:
                continue

            u_vals, nrmse_vals, um_vals, us_vals, uc_vals, corr_vals = [], [], [], [], [], []

            for spec in KEY_OUTPUT_SPECS:
                k_code = spec["key"]
                m_stats = compute_theil_decomposition(
                    obs_df[k_code].to_numpy(dtype=float),
                    sim_df[k_code].to_numpy(dtype=float),
                )
                sem = classify_backtest_semaphore(m_stats["theil_u"], m_stats["nrmse"])

                u_vals.append(m_stats["theil_u"])
                nrmse_vals.append(m_stats["nrmse"])
                um_vals.append(m_stats["bias_prop"])
                us_vals.append(m_stats["var_prop"])
                uc_vals.append(m_stats["cov_prop"])
                corr_vals.append(m_stats["corr"])

                variable_rows.append({
                    "model_code": model.code,
                    "Escuela Económica": model.short_name,
                    "key": k_code,
                    "Variable Clave": spec["label"],
                    "Semáforo": sem,
                    "RMSE": round(m_stats["rmse"], 3),
                    "RMSE / σ_obs": round(m_stats["nrmse"], 3),
                    "U de Theil": round(m_stats["theil_u"], 4),
                    "Prop. Sesgo (UM)": round(m_stats["bias_prop"], 3),
                    "Prop. Varianza (US)": round(m_stats["var_prop"], 3),
                    "Prop. Covarianza (UC)": round(m_stats["cov_prop"], 3),
                    "Correlación Dinámica": round(m_stats["corr"], 3),
                    "mean_obs": round(m_stats["mean_obs"], 3),
                    "mean_sim": round(m_stats["mean_sim"], 3),
                    "std_obs": round(m_stats["std_obs"], 3),
                    "std_sim": round(m_stats["std_sim"], 3),
                })

            finite_u = [v for v in u_vals if np.isfinite(v)]
            mean_u = float(np.mean(finite_u)) if finite_u else 1.0
            finite_nrmse = [v for v in nrmse_vals if np.isfinite(v)]
            mean_nrmse = float(np.mean(finite_nrmse)) if finite_nrmse else 1.0
            finite_um = [v for v in um_vals if np.isfinite(v)]
            mean_um = float(np.mean(finite_um)) if finite_um else 0.0
            finite_us = [v for v in us_vals if np.isfinite(v)]
            mean_us = float(np.mean(finite_us)) if finite_us else 0.0
            mean_uc = float(max(0.0, 1.0 - mean_um - mean_us))
            finite_corr = [v for v in corr_vals if np.isfinite(v)]
            mean_corr = float(np.mean(finite_corr)) if finite_corr else 0.0
            sem_global = classify_backtest_semaphore(mean_u, mean_nrmse)

            # Índice sintético de precisión empírica [0, 100]: menor U de Theil y mayor correlación
            precision_score = float(
                np.clip(100.0 * (0.65 * (1.0 - mean_u) + 0.35 * max(0.0, mean_corr)), 0.0, 100.0)
            )

            ranking_rows.append({
                "model_code": model.code,
                "Escuela Económica": model.short_name,
                "Semáforo": sem_global,
                "U de Theil Medio": round(mean_u, 4),
                "RMSE Normalizado Medio": round(mean_nrmse, 3),
                "Prop. Sesgo (UM)": round(mean_um, 3),
                "Prop. Varianza (US)": round(mean_us, 3),
                "Prop. Covarianza (UC)": round(mean_uc, 3),
                "Correlación Dinámica Media": round(mean_corr, 3),
                "Índice Precisión (0-100)": round(precision_score, 1),
            })

        df_metrics = pd.DataFrame(variable_rows)
        df_ranking = pd.DataFrame(ranking_rows)
        if not df_ranking.empty:
            df_ranking = (
                df_ranking.sort_values(
                    by=["U de Theil Medio", "RMSE Normalizado Medio"],
                    ascending=[True, True],
                )
                .reset_index(drop=True)
            )
            df_ranking.insert(0, "Ranking", [f"#{i + 1}" for i in range(len(df_ranking))])

        return {
            "start_quarter": self.start_quarter,
            "end_quarter": self.end_quarter,
            "quarters": self.quarters,
            "observed_df": obs_df,
            "simulated_by_school": simulated_by_school,
            "df_metrics": df_metrics,
            "df_ranking": df_ranking,
        }

    def rank_models(
        self,
        models: List[BaseDSGEModel],
        base_params: Optional[Dict[str, float]] = None,
        school_params: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> pd.DataFrame:
        """Atajo directo que retorna el DataFrame estructurado con el ranking empírico."""
        return self.run(models, base_params=base_params, school_params=school_params)["df_ranking"]

    def simulate_pseudo_out_of_sample(
        self,
        model: BaseDSGEModel,
        memory_start: str = "2024Q1",
        cutoff_quarter: str = "2025Q2",
        horizon: int = 4,
        params: Optional[Dict[str, float]] = None,
        custom_shocks: Optional[Dict[int, Dict[str, float]]] = None,
        target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
        adaptive_anchors: bool = False,
        credibility_weight: float = 1.0,
        fx_band_policy: Optional[Dict[str, Any]] = None,
    ) -> Tuple[pd.DataFrame, bool]:
        r"""
        Ejecuta la proyección pseudo fuera de muestra (Pseudo Real-Time Out-of-Sample)
        para una escuela macroeconómica:
        1. Ventana de Inicialización/Memoria: utiliza observaciones desde `memory_start`
           hasta `cutoff_quarter` para condicionar los estados iniciales latentes y el ancla
           adaptativa con cero sesgo de anticipación (look-ahead bias = 0).
        2. Ventana Ciega (Out-of-Sample): desde `cutoff_quarter + 1` hasta `min(cutoff_quarter + horizon, "2026Q3")`,
           el modelo no observa variables contemporáneas; proyecta autónomamente el espacio de
           estados ($z_h = P z_{h-1} + Q \varepsilon_h$) incorporando opcionalmente shocks de política y exógenos.
        """
        all_q = self.df_full["trimestre"].astype(str).tolist()
        clean_mem = memory_start.strip().split()[0]
        clean_cut = cutoff_quarter.strip().split()[0]

        m_idx = all_q.index(clean_mem) if clean_mem in all_q else 0
        c_idx = all_q.index(clean_cut) if clean_cut in all_q else len(all_q) - 1
        m_idx = max(0, min(m_idx, len(all_q) - 1))
        c_idx = max(m_idx, min(c_idx, len(all_q) - 1))

        oos_quarters = next_quarters(clean_cut, int(horizon))

        p_m = model.get_params(params)
        sol = model.solve(p_m, compute_moments=True)

        if not sol.get("solved", False) or len(oos_quarters) == 0:
            nan_df = pd.DataFrame(
                np.nan,
                index=oos_quarters,
                columns=[spec["key"] for spec in KEY_OUTPUT_SPECS],
            )
            return nan_df, False

        anchors_slice = self._build_adaptive_anchors(
            params=p_m,
            school_code=model.code,
            s_idx=m_idx,
            e_idx=c_idx,
        )
        ss_cutoff = anchors_slice[-1]

        P: np.ndarray = sol["P"]
        Q: np.ndarray = sol["Q"]
        Sigma_eps: np.ndarray = sol["Sigma_eps"]
        Q_state = Q @ Sigma_eps @ Q.T
        n = model.n_states

        ext_cols = list(NUMERIC_OBS_COLUMNS)
        present_mask = [col in self.df_full.columns for col in ext_cols]
        ext_cols_present = [col for col, keep in zip(ext_cols, present_mask) if keep]
        _, _, is_nat_ref = model.extended_observable_matrix(p_m, anchors_slice[0])
        nat_present = np.array([nat for nat, keep in zip(is_nat_ref, present_mask) if keep], dtype=bool)
        Y_all = self.df_full[ext_cols_present].to_numpy(dtype=float)

        # Cero sesgo de anticipación: las desviaciones típicas de observación se computan estrictamente hasta el corte
        stds_raw = np.nanstd(Y_all[: c_idx + 1], axis=0)
        stds_raw = np.where(np.isfinite(stds_raw), stds_raw, 1.0)
        obs_stds = np.maximum(stds_raw, 0.5)
        nat_mult_post = np.where(nat_present, 0.06, 0.14)
        R_diag_post = (nat_mult_post * obs_stds) ** 2

        z_post = np.zeros(n)
        Sigma_base = sol.get("Sigma_z", np.eye(n) * 4.0).copy()
        if not np.all(np.isfinite(Sigma_base)):
            Sigma_base = np.eye(n) * 4.0
        P_post = Sigma_base.copy()

        carry_mult = float(
            np.clip(
                0.35
                + 0.45 * (float(p_m.get("rho_i", 0.60)) - 0.60)
                + 0.08 * (float(p_m.get("phi_pi", 1.55)) - 1.55),
                0.24,
                0.52,
            )
        )

        for idx, t in enumerate(range(m_idx, c_idx + 1)):
            ss_t = anchors_slice[idx]
            ss_next = anchors_slice[idx + 1]

            if idx == 0:
                z_pred = z_post.copy()
                P_pred = P_post.copy()
            else:
                z_pred = P @ z_post
                P_pred = P @ P_post @ P.T + Q_state
                P_pred = 0.5 * (P_pred + P_pred.T)

            Z_ext_next, D_ext_next, _ = model.extended_observable_matrix(p_m, ss_next)
            Z_all_next = Z_ext_next[present_mask, :]
            D_all_next = D_ext_next[present_mask]
            z_prior_next = carry_mult * _rebase_state_vector(model.state_names, z_pred, ss_t, ss_next)
            P_prior_next = P_pred + 0.50 * Sigma_base

            y_t = Y_all[t, :]
            valid_all = np.isfinite(y_t)
            if np.any(valid_all):
                Za = Z_all_next[valid_all, :]
                Da = D_all_next[valid_all]
                v_a = y_t[valid_all] - (Da + Za @ z_prior_next)
                Ra = np.diag(R_diag_post[valid_all])
                F_a = Za @ P_prior_next @ Za.T + Ra + np.eye(Za.shape[0]) * 1e-6
                K_a = P_prior_next @ Za.T @ np.linalg.pinv(F_a)
                z_post = z_prior_next + K_a @ v_a
                I_KZ = np.eye(n) - K_a @ Za
                P_post = I_KZ @ P_prior_next @ I_KZ.T + K_a @ Ra @ K_a.T
                P_post = 0.5 * (P_post + P_post.T)
            else:
                z_post = z_prior_next
                P_post = P_prior_next

        z_curr = z_post.copy()
        H_oos = len(oos_quarters)
        sim_oos = np.zeros((H_oos, len(KEY_OUTPUT_SPECS)))
        ext_oos = np.zeros((H_oos, len(NUMERIC_OBS_COLUMNS)))
        dynamic_ss = dict(ss_cutoff)
        adaptive_delta: Dict[str, float] = {"pi_meta": 0.0, "pi_bienes_eq": 0.0, "pi_servicios_eq": 0.0}
        _idx_embi_ext = NUMERIC_OBS_COLUMNS.index("embi") if "embi" in NUMERIC_OBS_COLUMNS else -1
        _idx_dep_ext = NUMERIC_OBS_COLUMNS.index("dep_tc") if "dep_tc" in NUMERIC_OBS_COLUMNS else -1
        _fae_kappa = float(np.clip(p_m.get("fae_open_regime", 0.0), 0.0, 1.0)) if model.code in ("TANK_3S", "TANK_BM_LAB") else 0.0
        _fae_eta_q = float(np.clip(p_m.get("eta_fae_q", 0.11), 0.0, 0.30))
        _idx_q_state = model.state_names.index("q_gap") if "q_gap" in model.state_names else -1
        _idx_res_shock = model.shock_names.index("eps_res") if "eps_res" in model.shock_names else -1

        # ------------------------------------------------------------------
        # Motor opcional: Bandas Cambiarias + Escalera de Reacción de Política
        # (100% inactivo cuando fx_band_policy es None o enabled=False)
        # ------------------------------------------------------------------
        _bp = {**DEFAULT_FX_BAND_POLICY, **(fx_band_policy or {})}
        _bp_on = bool(_bp.get("enabled", False))
        _band_events: List[Dict[str, Any]] = []
        _band_broken = False
        _cepo_active = False
        _P_curr, _Q_curr = P, Q
        _P_cepo, _Q_cepo = None, None
        _tcr_max_curr = np.nan
        _band_upper_ars = float(_bp.get("band_upper_ars", 1680.0))
        _band_lower_ars = float(_bp.get("band_lower_ars", 1000.0))
        _pi_prev_ann = float(self.df_full.loc[c_idx, "ipc_total"]) if ("ipc_total" in self.df_full.columns and pd.notna(self.df_full.loc[c_idx, "ipc_total"])) else float(ss_cutoff.get("pi_meta", 20.0))

        _idx_tcr_ext = NUMERIC_OBS_COLUMNS.index("tcr") if "tcr" in NUMERIC_OBS_COLUMNS else -1
        _idx_i_ext = NUMERIC_OBS_COLUMNS.index("tasa_bcra") if "tasa_bcra" in NUMERIC_OBS_COLUMNS else -1
        _idx_rin_ext = NUMERIC_OBS_COLUMNS.index("rin_stock_bn") if "rin_stock_bn" in NUMERIC_OBS_COLUMNS else -1
        _idx_br_ext = NUMERIC_OBS_COLUMNS.index("brecha_ccl") if "brecha_ccl" in NUMERIC_OBS_COLUMNS else -1
        _idx_pi_ext = NUMERIC_OBS_COLUMNS.index("ipc_total") if "ipc_total" in NUMERIC_OBS_COLUMNS else -1
        _idx_q_shock = model.shock_names.index("eps_q") if "eps_q" in model.shock_names else -1
        _idx_i_shock = model.shock_names.index("eps_i") if "eps_i" in model.shock_names else -1
        _idx_b_shock = model.shock_names.index("eps_b") if "eps_b" in model.shock_names else -1

        if _bp_on:
            _tcr_cut_val = float(self.df_full.loc[c_idx, "tcr"]) if ("tcr" in self.df_full.columns and pd.notna(self.df_full.loc[c_idx, "tcr"])) else float(ss_cutoff.get("tcr_eq", 105.0))
            _tcn_cut_val = max(float(_bp.get("tcn_cut", 1514.0)), 1.0)
            _tcr_max_curr = _tcr_cut_val * (_band_upper_ars / _tcn_cut_val)

        for step in range(H_oos):
            eps_step = np.zeros(model.n_shocks)
            if custom_shocks and step in custom_shocks:
                eps_step = map_semantic_shocks_to_model(custom_shocks[step], model.shock_names)

            # Canal FAE asimétrico por atraso cambiario (TANK_3S, régimen sin cepo; se apaga si se reimpone cepo):
            if _fae_kappa > 0.0 and not _cepo_active and _fae_eta_q > 0.0 and _idx_q_state >= 0 and _idx_res_shock >= 0:
                _q_prev = float(z_curr[_idx_q_state])
                if _q_prev < 0.0:
                    eps_step[_idx_res_shock] += _fae_kappa * _fae_eta_q * _q_prev

            # Anclas del paso (necesarias antes de evaluar observables sombra en el motor de bandas)
            if target_steady_states and step in target_steady_states:
                ss_step = {**dynamic_ss, **target_steady_states[step]}
                if adaptive_anchors:
                    for _ak, _dv in adaptive_delta.items():
                        if _ak in ss_step and abs(_dv) > 1e-9:
                            ss_step[_ak] = float(np.clip(float(ss_step[_ak]) + _dv, 5.0, 300.0))
            else:
                ss_step = dict(dynamic_ss)

            Z_key_step, D_key_step = model.key_output_matrix(p_m, ss_step)
            Z_ext_step, D_ext_step, _ = model.extended_observable_matrix(p_m, ss_step)

            if _bp_on and _idx_tcr_ext >= 0:
                # 1) Calcular estado y observables sombra (incluyendo presión endógena y eventual shock eps_e/eps_q)
                z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                y_sh = D_ext_step + Z_ext_step @ z_sh
                tcr_sh = float(y_sh[_idx_tcr_ext])
                tcr_shadow_init = tcr_sh
                pi_sh_ann = float(y_sh[_idx_pi_ext]) if _idx_pi_ext >= 0 else _pi_prev_ann
                pi_sh_q = float(max(1.0 + pi_sh_ann / 100.0, 0.2)) ** 0.25 - 1.0

                # 2) Evolución explícita de la banda superior (ARS -> TCR)
                if str(_bp.get("upper_rule", "ipc_lag")) == "fixed_crawl":
                    band_g_q = (1.0 + float(_bp.get("upper_crawl_m_pct", 1.0)) / 100.0) ** 3 - 1.0
                else:
                    band_g_q = float(max(1.0 + _pi_prev_ann / 100.0, 0.2)) ** 0.25 - 1.0
                _band_upper_ars *= (1.0 + band_g_q)
                _band_lower_ars *= (1.0 + float(_bp.get("lower_crawl_m_pct", -1.0)) / 100.0) ** 3
                _tcr_max_curr = _tcr_max_curr * ((1.0 + band_g_q) * 1.006) / max(1.0 + pi_sh_q, 0.2)
                tcr_alert = _tcr_max_curr * (1.0 - float(_bp.get("alert_margin_pct", 3.0)) / 100.0)

                # Ganancias contemporáneas exactas (Z_ext @ Q) para calibrar cada defensa
                g_q_tcr = float(Z_ext_step[_idx_tcr_ext, :] @ _Q_curr[:, _idx_q_shock]) if _idx_q_shock >= 0 else 1.0
                g_i_tna = float(Z_ext_step[_idx_i_ext, :] @ _Q_curr[:, _idx_i_shock]) if (_idx_i_ext >= 0 and _idx_i_shock >= 0) else 1.0
                g_b_br = float(Z_ext_step[_idx_br_ext, :] @ _Q_curr[:, _idx_b_shock]) if (_idx_br_ext >= 0 and _idx_b_shock >= 0) else 1.0
                g_q_tcr = g_q_tcr if abs(g_q_tcr) > 1e-4 else 1.0
                g_i_tna = g_i_tna if abs(g_i_tna) > 1e-4 else 1.0
                g_b_br = g_b_br if abs(g_b_br) > 1e-4 else 1.0

                actions: List[str] = []
                rate_added = 0.0
                rin_sold = 0.0
                brecha_added = 0.0
                trigger_endgame = False

                if _cepo_active:
                    # Régimen de cepo ya activo: oficial topeado en techo, presión excedente -> brecha CCL
                    if tcr_sh > _tcr_max_curr and _idx_q_shock >= 0:
                        exc_pct = (tcr_sh / _tcr_max_curr - 1.0) * 100.0
                        eps_step[_idx_q_shock] -= (tcr_sh - _tcr_max_curr) / g_q_tcr
                        if _idx_b_shock >= 0:
                            d_br = 1.60 * exc_pct
                            eps_step[_idx_b_shock] += d_br / g_b_br
                            brecha_added += d_br
                        z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                        y_sh = D_ext_step + Z_ext_step @ z_sh
                        tcr_sh = float(y_sh[_idx_tcr_ext])
                        actions.append(f"Cepo activo: TCR topeado en {_tcr_max_curr:.1f} → Brecha +{brecha_added:.1f} pp")
                    else:
                        actions.append("Cepo activo (dentro de techo)")
                elif not _band_broken:
                    order_list = list(_bp.get("defense_order") or ["rate", "fx_interv"])
                    rate_cap = float(_bp.get("rate_cap_tna", 55.0))
                    rate_agg = float(_bp.get("rate_aggressiveness", 1.6))
                    gamma_iv = float(_bp.get("gamma_interv_bn", 0.65))
                    br_spill = float(_bp.get("brecha_spillover", 0.45))
                    rin_floor = float(_bp.get("rin_floor_bn", -5.0))

                    for def_step in order_list:
                        if def_step == "rate" and bool(_bp.get("enable_rate_defense", True)):
                            if tcr_sh > tcr_alert and _idx_i_ext >= 0 and _idx_i_shock >= 0:
                                i_cur = float(y_sh[_idx_i_ext])
                                if i_cur < rate_cap:
                                    exc_al_pct = (tcr_sh / tcr_alert - 1.0) * 100.0
                                    di = min(rate_agg * exc_al_pct, rate_cap - i_cur)
                                    if di > 0.05:
                                        eps_step[_idx_i_shock] += di / g_i_tna
                                        rate_added += di
                                        z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                                        y_sh = D_ext_step + Z_ext_step @ z_sh
                                        tcr_sh = float(y_sh[_idx_tcr_ext])
                                        actions.append(f"Tasa +{di:.1f} pp (hasta {float(y_sh[_idx_i_ext]):.1f}% TNA)")
                        elif def_step == "fx_interv" and bool(_bp.get("enable_fx_interv", True)):
                            if tcr_sh > _tcr_max_curr and _idx_q_shock >= 0:
                                rin_cur = float(y_sh[_idx_rin_ext]) if _idx_rin_ext >= 0 else 10.0
                                if rin_cur > rin_floor:
                                    exc_roof_pct = (tcr_sh / _tcr_max_curr - 1.0) * 100.0
                                    d_res = -gamma_iv * exc_roof_pct
                                    d_br = br_spill * exc_roof_pct
                                    eps_step[_idx_q_shock] -= (tcr_sh - _tcr_max_curr) / g_q_tcr
                                    if _idx_res_shock >= 0:
                                        eps_step[_idx_res_shock] += d_res
                                    if _idx_b_shock >= 0:
                                        eps_step[_idx_b_shock] += d_br / g_b_br
                                    rin_sold += abs(d_res)
                                    brecha_added += d_br
                                    z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                                    y_sh = D_ext_step + Z_ext_step @ z_sh
                                    tcr_sh = float(y_sh[_idx_tcr_ext])
                                    rin_after = float(y_sh[_idx_rin_ext]) if _idx_rin_ext >= 0 else rin_cur
                                    actions.append(f"Venta RIN -{abs(d_res):.2f} bn en techo {_tcr_max_curr:.1f} (Brecha +{d_br:.1f} pp)")
                                    if rin_after <= rin_floor:
                                        trigger_endgame = True
                                else:
                                    trigger_endgame = True

                    # Si tras los escalones defensivos aún perfora el techo sin defensa FX habilitada o sin munición:
                    if not trigger_endgame and tcr_sh > _tcr_max_curr and not bool(_bp.get("enable_fx_interv", True)):
                        if str(_bp.get("endgame", "float")) == "cepo":
                            trigger_endgame = True
                        else:
                            _band_broken = True
                            actions.append("Flotación libre sobre techo (sin intervención FX)")

                    if trigger_endgame:
                        endgame_mode = str(_bp.get("endgame", "float"))
                        if endgame_mode == "cepo":
                            _cepo_active = True
                            # Resolver matrices en modo cepo (fae_open_regime = 0.0) para pasos siguientes
                            if model.code in ("TANK_3S", "TANK_BM_LAB") and _P_cepo is None:
                                _p_cepo = {**p_m, "fae_open_regime": 0.0}
                                _sol_cepo = model.solve(_p_cepo, compute_moments=False)
                                if _sol_cepo.get("solved", False):
                                    _P_cepo, _Q_cepo = _sol_cepo["P"], _sol_cepo["Q"]
                            if tcr_sh > _tcr_max_curr and _idx_q_shock >= 0:
                                exc_pct = (tcr_sh / _tcr_max_curr - 1.0) * 100.0
                                eps_step[_idx_q_shock] -= (tcr_sh - _tcr_max_curr) / g_q_tcr
                                if _idx_b_shock >= 0:
                                    d_br = 1.60 * exc_pct
                                    eps_step[_idx_b_shock] += d_br / g_b_br
                                    brecha_added += d_br
                                z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                                y_sh = D_ext_step + Z_ext_step @ z_sh
                                tcr_sh = float(y_sh[_idx_tcr_ext])
                            actions.append(f"🔒 REIMPOSICIÓN CEPO (RIN ≤ {rin_floor:.1f} bn): FAE apagado, presión → Brecha")
                        else:
                            _band_broken = True
                            # Si en este mismo paso se había reprimido el TCR justo antes de quebrar, soltarlo
                            if rin_sold > 0.0 and tcr_shadow_init > _tcr_max_curr and _idx_q_shock >= 0:
                                exc_rem = tcr_shadow_init - _tcr_max_curr
                                eps_step[_idx_q_shock] += 0.50 * exc_rem / g_q_tcr
                                z_sh = _P_curr @ z_curr + _Q_curr @ eps_step
                                y_sh = D_ext_step + Z_ext_step @ z_sh
                                tcr_sh = float(y_sh[_idx_tcr_ext])
                            actions.append(f"🔴 QUIEBRE BANDA (RIN ≤ {rin_floor:.1f} bn): Soltar TC / Overshooting")
                else:
                    actions.append("Flotación libre (banda abandonada)")

                z_curr = _P_curr @ z_curr + _Q_curr @ eps_step
                step_out = D_key_step + Z_key_step @ z_curr
                ext_step_vals = D_ext_step + Z_ext_step @ z_curr

                _band_events.append({
                    "trimestre": oos_quarters[step],
                    "band_upper_ars": round(_band_upper_ars, 0),
                    "tcr_max": round(_tcr_max_curr, 1),
                    "tcr_shadow": round(tcr_shadow_init, 1),
                    "tcr_eff": round(float(ext_step_vals[_idx_tcr_ext]), 1),
                    "rate_added_pp": round(rate_added, 2),
                    "rin_sold_bn": round(rin_sold, 2),
                    "brecha_added_pp": round(brecha_added, 2),
                    "rin_stock_bn": round(float(ext_step_vals[_idx_rin_ext]), 2) if _idx_rin_ext >= 0 else np.nan,
                    "regime": "Cepo" if _cepo_active else ("Flotación" if _band_broken else "Banda"),
                    "accion": " · ".join(actions) if actions else "Dentro de banda (sin intervención)",
                })

                # Si se activó cepo en este paso, cambiar matrices a régimen cerrado para los pasos siguientes
                if _cepo_active and _P_cepo is not None:
                    _P_curr, _Q_curr = _P_cepo, _Q_cepo

                _pi_prev_ann = float(ext_step_vals[_idx_pi_ext]) if _idx_pi_ext >= 0 else _pi_prev_ann
                sim_oos[step, :] = step_out
                ext_oos[step, :] = ext_step_vals
            else:
                z_curr = _P_curr @ z_curr + _Q_curr @ eps_step
                step_out = D_key_step + Z_key_step @ z_curr
                sim_oos[step, :] = step_out
                ext_oos[step, :] = D_ext_step + Z_ext_step @ z_curr

            # Aprendizaje adaptativo de expectativas (Credibilidad FMI + Gatillo de Cambio de Régimen 2016-2019):
            # Si la credibilidad es imperfecta (credibility_weight < 1.0):
            # 1) Sorpresa inflacionaria (innov_pi) desancla gradualmente las expectativas.
            # 2) Gatillo cambiario-financiero (evidencia 2018-2019): si EMBI > 600 pb o brecha > 12 pp
            #    con depreciación nominal superior al ancla, las expectativas se desanclan de forma asimétrica
            #    (más rápido en pi_bienes_eq que en pi_servicios_eq), manteniendo tcr_eq intacto.
            if adaptive_anchors and step + 1 < H_oos:
                cred_gap = float(np.clip(1.0 - float(credibility_weight), 0.0, 1.0))
                sim_pi_step = float(step_out[1])  # índice 1 es pi_anual
                target_pi = float(ss_step.get("pi_meta", 12.0))
                innov_pi = sim_pi_step - target_pi
                k_gain = float(np.clip(0.35 * cred_gap, 0.0, 0.75))
                shift_pi_base = k_gain * innov_pi

                # Gatillo cambiario-financiero calibrado con quiebre 2018Q2-2019Q4
                embi_step = float(ext_oos[step, _idx_embi_ext]) if _idx_embi_ext >= 0 else 500.0
                dep_step = float(ext_oos[step, _idx_dep_ext]) if _idx_dep_ext >= 0 else target_pi
                brecha_step = float(step_out[4])  # índice 4 es brecha
                excess_dep = max(0.0, dep_step - target_pi)
                excess_br = max(0.0, brecha_step - 12.0)
                if embi_step > 600.0:
                    stress_fac = float(np.clip((embi_step - 600.0) / 400.0, 0.0, 1.0))
                elif excess_br > 0.0:
                    stress_fac = 0.5
                else:
                    stress_fac = 0.0

                k_reg = float(np.clip(0.55 * cred_gap, 0.0, 0.55))
                push_b = k_reg * stress_fac * (0.28 * excess_dep + 0.30 * excess_br)
                push_s = k_reg * stress_fac * (0.11 * excess_dep + 0.12 * excess_br)
                push_pi = 0.45 * push_b + 0.55 * push_s

                d_pi = shift_pi_base + push_pi
                d_b = shift_pi_base + push_b
                d_s = 0.45 * shift_pi_base + push_s

                adaptive_delta["pi_meta"] = float(np.clip(adaptive_delta["pi_meta"] + d_pi, -40.0, 80.0))
                adaptive_delta["pi_bienes_eq"] = float(np.clip(adaptive_delta["pi_bienes_eq"] + d_b, -40.0, 95.0))
                adaptive_delta["pi_servicios_eq"] = float(np.clip(adaptive_delta["pi_servicios_eq"] + d_s, -40.0, 70.0))

                dynamic_ss["pi_meta"] = float(np.clip(target_pi + d_pi, 5.0, 300.0))
                if "pi_bienes_eq" in dynamic_ss:
                    dynamic_ss["pi_bienes_eq"] = float(np.clip(float(ss_step.get("pi_bienes_eq", target_pi)) + d_b, 5.0, 300.0))
                if "pi_servicios_eq" in dynamic_ss:
                    dynamic_ss["pi_servicios_eq"] = float(np.clip(float(ss_step.get("pi_servicios_eq", target_pi)) + d_s, 5.0, 300.0))

        df_ext_out = pd.DataFrame(
            ext_oos,
            index=oos_quarters,
            columns=list(NUMERIC_OBS_COLUMNS),
        )
        _tcr_cut_ref = (
            float(self.df_full.loc[c_idx, "tcr"])
            if ("tcr" in self.df_full.columns and pd.notna(self.df_full.loc[c_idx, "tcr"]))
            else float(ss_cutoff.get("tcr_eq", 105.0))
        )
        if _bp and "tcn_cut" in _bp and _bp["tcn_cut"] is not None:
            _tcn_cut_ref = float(_bp["tcn_cut"])
        else:
            _tcn_cut_ref = float(TCN_QUARTER_ANCHORS.get(clean_cut, 1514.0))
        df_ext_out["tcn_ars"] = derive_nominal_fx_path(df_ext_out, tcr_cut=_tcr_cut_ref, tcn_cut=_tcn_cut_ref)
        for _ev_i, _ev_row in enumerate(_band_events):
            if _ev_i < len(df_ext_out):
                _ev_row["tcn_eff"] = round(float(df_ext_out["tcn_ars"].iloc[_ev_i]), 0)

        self.last_oos_extended[model.code] = df_ext_out
        self.last_band_events[model.code] = _band_events
        df_sim_oos = pd.DataFrame(
            sim_oos,
            index=oos_quarters,
            columns=[spec["key"] for spec in KEY_OUTPUT_SPECS],
        )
        return df_sim_oos, True

    def run_pseudo_out_of_sample(
        self,
        models_list: List[BaseDSGEModel],
        memory_start: str = "2024Q1",
        cutoff_quarter: str = "2025Q2",
        horizon: int = 4,
        base_params: Optional[Dict[str, float]] = None,
        school_params: Optional[Dict[str, Dict[str, float]]] = None,
        custom_shocks: Optional[Dict[int, Dict[str, float]]] = None,
        target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
        adaptive_anchors: bool = False,
        credibility_weight: float = 1.0,
        fx_band_policy: Optional[Dict[str, Any]] = None,
    ) -> PseudoOOSResult:
        r"""
        Ejecuta el torneo interactivo de Pseudo Out-of-Sample Forecasting sobre todas las escuelas
        provistas, evaluando precisión ciega (RMSE OOS, U de Theil, Sign Hit Rate) contra los
        datos observados reales en el horizonte fuera de muestra.
        """
        all_q = self.df_full["trimestre"].astype(str).tolist()
        clean_mem = memory_start.strip().split()[0]
        clean_cut = cutoff_quarter.strip().split()[0]

        m_idx = all_q.index(clean_mem) if clean_mem in all_q else 0
        c_idx = all_q.index(clean_cut) if clean_cut in all_q else len(all_q) - 1
        m_idx = max(0, min(m_idx, len(all_q) - 1))
        c_idx = max(m_idx, min(c_idx, len(all_q) - 1))

        oos_quarters = next_quarters(clean_cut, int(horizon))
        oos_eval_quarters = [q for q in oos_quarters if q in all_q]
        window_quarters = all_q[m_idx : c_idx + 1] + [q for q in oos_eval_quarters if q not in all_q[m_idx : c_idx + 1]]
        win_indices = [all_q.index(q) for q in window_quarters]

        df_observed_window = pd.DataFrame(
            {
                spec["key"]: self.df_full.loc[win_indices, spec["obs_col"]].to_numpy(dtype=float)
                for spec in KEY_OUTPUT_SPECS
            },
            index=window_quarters,
        )
        df_observed_extended = pd.DataFrame(
            {
                col: self.df_full.loc[win_indices, col].to_numpy(dtype=float)
                if col in self.df_full.columns
                else np.full(len(win_indices), np.nan)
                for col in NUMERIC_OBS_COLUMNS
            },
            index=window_quarters,
        )

        dict_simulated_paths: Dict[str, pd.DataFrame] = {}
        dict_extended_paths: Dict[str, pd.DataFrame] = {}
        dict_band_events: Dict[str, List[Dict[str, Any]]] = {}
        ranking_rows: List[Dict[str, Any]] = []
        H_eval = len(oos_eval_quarters)

        for model in models_list:
            raw_p = (school_params or {}).get(model.code, base_params or DEFAULT_PARAMS)
            eff_p = model.get_params(raw_p)

            sim_oos, ok = self.simulate_pseudo_out_of_sample(
                model=model,
                memory_start=clean_mem,
                cutoff_quarter=clean_cut,
                horizon=horizon,
                params=eff_p,
                custom_shocks=custom_shocks,
                target_steady_states=target_steady_states,
                adaptive_anchors=adaptive_anchors,
                credibility_weight=credibility_weight,
                fx_band_policy=fx_band_policy,
            )
            dict_simulated_paths[model.code] = sim_oos
            if model.code in self.last_oos_extended:
                dict_extended_paths[model.code] = self.last_oos_extended[model.code].copy()
                if model.short_name != model.code:
                    dict_extended_paths[model.short_name] = self.last_oos_extended[model.code].copy()
            if model.code in self.last_band_events:
                dict_band_events[model.code] = list(self.last_band_events[model.code])
                if model.short_name != model.code:
                    dict_band_events[model.short_name] = list(self.last_band_events[model.code])
            if model.short_name != model.code:
                dict_simulated_paths[model.short_name] = sim_oos

            if not ok or H_eval == 0:
                continue

            theils_u1, theils_u2, nrmses, hits = [], [], [], []
            rmses_by_key: Dict[str, float] = {}
            eval_indices = [all_q.index(q) for q in oos_eval_quarters]

            for spec in KEY_OUTPUT_SPECS:
                k_code = spec["key"]
                obs_col = spec["obs_col"]
                y_obs = self.df_full.loc[eval_indices, obs_col].to_numpy(dtype=float)
                y_sim = sim_oos.loc[oos_eval_quarters, k_code].to_numpy(dtype=float)
                y_cutoff_raw = self.df_full.loc[c_idx, obs_col]
                y_cutoff = float(y_cutoff_raw) if pd.notna(y_cutoff_raw) else np.nan

                d_obs = np.empty(H_eval)
                d_sim = np.empty(H_eval)
                d_obs[0] = (y_obs[0] - y_cutoff) if np.isfinite(y_cutoff) else np.nan
                d_sim[0] = (y_sim[0] - y_cutoff) if np.isfinite(y_cutoff) else 0.0
                if H_eval > 1:
                    d_obs[1:] = np.diff(y_obs)
                    d_sim[1:] = np.diff(y_sim)

                valid_diff = np.isfinite(d_obs) & np.isfinite(d_sim)
                if np.any(valid_diff):
                    hit_k = float(
                        np.mean(
                            (d_obs[valid_diff] * d_sim[valid_diff] > 0)
                            | ((np.abs(d_obs[valid_diff]) < 1e-4) & (np.abs(d_sim[valid_diff]) < 1e-4))
                        )
                    )
                else:
                    hit_k = 0.5
                hits.append(hit_k)

                stats = compute_theil_decomposition(y_obs, y_sim)
                theils_u1.append(stats["theil_u"])
                theils_u2.append(stats.get("theil_u2", 1.0))
                nrmses.append(stats["nrmse"])
                rmses_by_key[k_code] = stats["rmse"]

            finite_u1 = [v for v in theils_u1 if np.isfinite(v)]
            mean_theil_u1 = float(np.mean(finite_u1)) if finite_u1 else 1.0
            finite_u2 = [v for v in theils_u2 if np.isfinite(v)]
            mean_theil_u2 = float(np.mean(finite_u2)) if finite_u2 else 1.0
            finite_nrm = [v for v in nrmses if np.isfinite(v)]
            mean_nrmse = float(np.mean(finite_nrm)) if finite_nrm else 1.0
            sem = classify_backtest_semaphore(mean_theil_u1, mean_nrmse, theil_u2=mean_theil_u2)
            finite_hits = [v for v in hits if np.isfinite(v)]
            hit_pct = float(np.mean(finite_hits)) * 100.0 if finite_hits else 50.0
            finite_rmses = [v for v in rmses_by_key.values() if np.isfinite(v)]
            global_rmse = float(np.mean(finite_rmses)) if finite_rmses else np.nan

            ranking_rows.append({
                "model_code": model.code,
                "Escuela Económica": model.short_name,
                "Semáforo": sem,
                "U de Theil OOS": round(mean_theil_u1, 4),
                "Theil U1 (Calidad Pronóstico)": round(mean_theil_u1, 4),
                "Theil U2 (vs Random Walk)": round(mean_theil_u2, 4),
                "RMSE Global OOS": round(global_rmse, 2),
                "RMSE Normalizado OOS": round(mean_nrmse, 3),
                "Acierto Dirección (%)": round(hit_pct, 1),
                "RMSE Inflación (% i.a.)": round(rmses_by_key.get("pi_anual", np.nan), 2),
                "RMSE Salario Real (%)": round(rmses_by_key.get("w_real", np.nan), 2),
                "RMSE PIB (% i.a.)": round(rmses_by_key.get("y_growth", np.nan), 2),
                "RMSE Reservas (MM USD)": round(rmses_by_key.get("delta_nfa", np.nan), 2),
                "RMSE Brecha CCL (%)": round(rmses_by_key.get("brecha", np.nan), 2),
                "RMSE TCR Real": round(rmses_by_key.get("rer", np.nan), 2),
            })

        df_metrics_oos = pd.DataFrame(ranking_rows)
        if not df_metrics_oos.empty:
            df_metrics_oos = (
                df_metrics_oos.sort_values(
                    by=["U de Theil OOS", "RMSE Normalizado OOS"],
                    ascending=[True, True],
                )
                .reset_index(drop=True)
            )
            df_metrics_oos.insert(0, "Ranking", [f"#{i + 1}" for i in range(len(df_metrics_oos))])

        return PseudoOOSResult(
            df_observed_window,
            dict_simulated_paths,
            df_metrics_oos,
            dict_extended_paths=dict_extended_paths,
            df_observed_extended=df_observed_extended,
            dict_band_events=dict_band_events,
        )

    def diagnose_theil_error(
        self,
        school_code: str,
        variable_code: str,
        theil_stats: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Método de conveniencia para diagnosticar el error de Theil invocando
        la función clínica de nivel de módulo `diagnose_theil_error`.
        """
        return diagnose_theil_error(school_code, variable_code, theil_stats)


def compute_kalman_anchor_path(
    df_hist: pd.DataFrame,
    steady_state: Dict[str, float],
    cutoff_quarter: str,
    horizon: int,
    params: Optional[Dict[str, float]] = None,
    school_code: str = "QPM_AR",
    analog_df: Optional[pd.DataFrame] = None,
    analog_start: Optional[str] = None,
    analog_end: Optional[str] = None,
    nominal_only_analog: bool = True,
    include_sectoral_cpi_anchors: bool = False,
) -> pd.DataFrame:
    r"""
    Estima el sendero econométrico de anclas adaptativas (Time-Varying Equilibrium)
    utilizando el Filtro Causal Adaptativo de Nivel Local de Kalman.
    - Si el horizonte abarca trimestres observados en `df_hist` y no se especificó un
      régimen análogo, extrae la trayectoria latente real.
    - Si se proyecta hacia el futuro (o se selecciona un período histórico análogo
      `[analog_start, analog_end]`, ej. `2018Q2–2019Q4`), extrapola una convergencia suave
      desde el nivel de corte hacia el régimen objetivo (por defecto aplicando el análogo
      solo a las anclas nominales `pi_meta`, `pi_bienes_eq` y `pi_servicios_eq` para
      preservar `tcr_eq` y no apagar el pass-through cambiario).
    """
    bt = BacktestEngine(
        df_hist=df_hist,
        steady_state=steady_state,
        start_quarter=str(df_hist["trimestre"].iloc[0]),
        end_quarter=str(df_hist["trimestre"].iloc[-1]),
    )
    quarters_hist = [str(q) for q in df_hist["trimestre"].tolist()]
    c_idx = quarters_hist.index(cutoff_quarter) if cutoff_quarter in quarters_hist else len(quarters_hist) - 1

    full_anchors = bt._build_adaptive_anchors(params=params, school_code=school_code, s_idx=0, e_idx=len(df_hist) - 1)
    sim_quarters = next_quarters(cutoff_quarter, horizon)

    has_analog = bool(analog_start and analog_end)
    anc_keys = [
        ("pi_meta", "Meta Inflación Anualizada (%)", float(steady_state.get("pi_meta", 14.0))),
    ]
    if has_analog or include_sectoral_cpi_anchors:
        anc_keys.extend([
            ("pi_bienes_eq", "Ancla Inflación Bienes (%)", float(steady_state.get("pi_bienes_eq", steady_state.get("pi_meta", 13.0)))),
            ("pi_servicios_eq", "Ancla Inflación Servicios (%)", float(steady_state.get("pi_servicios_eq", steady_state.get("pi_meta", 17.0)))),
        ])
    anc_keys.extend([
        ("brecha_eq", "Brecha CCL de Equilibrio (pp)", float(steady_state.get("brecha_eq", 5.0))),
        ("tcr_eq", "TCR de Equilibrio (Índice)", float(steady_state.get("tcr_eq", 116.7))),
        ("salario_real_eq", "Salario Real de Equilibrio (%)", float(steady_state.get("salario_real_eq", 2.0))),
        ("reservas_var_eq", "Flujo Reservas RIN (USD MM)", float(steady_state.get("reservas_var_eq", 1.2))),
    ])

    # Calcular targets del régimen análogo histórico si fue especificado
    analog_targets: Dict[str, float] = {}
    if has_analog:
        src_df = analog_df if (analog_df is not None and not analog_df.empty) else df_hist
        q_col = src_df["trimestre"].astype(str)
        sub_an = src_df[(q_col >= str(analog_start)) & (q_col <= str(analog_end))]
        if not sub_an.empty:
            obs_to_anc = {
                "ipc_total": "pi_meta",
                "ipc_bienes": "pi_bienes_eq",
                "ipc_servicios": "pi_servicios_eq",
            }
            if not nominal_only_analog:
                obs_to_anc.update({
                    "brecha_ccl": "brecha_eq",
                    "tcr": "tcr_eq",
                    "salario_real": "salario_real_eq",
                    "reservas_netas_var": "reservas_var_eq",
                })
            for obs_c, anc_c in obs_to_anc.items():
                if obs_c in sub_an.columns:
                    vals = pd.to_numeric(sub_an[obs_c], errors="coerce").dropna()
                    if not vals.empty:
                        analog_targets[anc_c] = float(vals.mean())

    data_dict = {"Variable": [f"{k[0]} — {k[1]}" for k in anc_keys]}
    last_known = full_anchors[min(c_idx, len(full_anchors) - 1)]

    for h_idx, q_name in enumerate(sim_quarters):
        step_vals = []
        if (not has_analog) and (q_name in quarters_hist):
            q_idx = quarters_hist.index(q_name)
            ss_q = full_anchors[min(q_idx, len(full_anchors) - 1)]
            for k_code, _, def_val in anc_keys:
                step_vals.append(round(float(ss_q.get(k_code, def_val)), 1))
            last_known = ss_q
        else:
            decay = (0.72 if has_analog else 0.82) ** (h_idx + 1)
            for k_code, _, def_val in anc_keys:
                start_val = float(last_known.get(k_code, def_val))
                if has_analog:
                    # En modo análogo nominal_only, las variables no incluidas en analog_targets quedan fijas en start_val
                    target_val = float(analog_targets.get(k_code, start_val))
                else:
                    target_val = float(steady_state.get(k_code, def_val))
                proj_val = target_val + decay * (start_val - target_val)
                step_vals.append(round(proj_val, 1))
        data_dict[q_name] = step_vals

    return pd.DataFrame(data_dict)


