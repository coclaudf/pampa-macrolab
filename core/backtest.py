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

from data.dataset_loader import NUMERIC_OBS_COLUMNS
from .base_model import BaseDSGEModel
from .catalog import DEFAULT_PARAMS, KEY_OUTPUT_SPECS, STEADY_STATE_DEFAULTS


# Instrumentos exógenos y de política tarifaria/fiscal/externa usados para condicionar la
# simulación retrospectiva en t sin incluir ninguna de las 6 variables macro clave evaluadas
# ni distorsionar la tasa real ex-ante con la tasa nominal pura en trimestres de alta inflación.
CONDITIONING_INSTRUMENTS: Tuple[str, ...] = ("tot", "fisc_primario", "embi", "ipc_regulados")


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
            "bias_prop": np.nan,
            "var_prop": np.nan,
            "cov_prop": np.nan,
            "corr": np.nan,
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

    return {
        "rmse": rmse,
        "nrmse": nrmse,
        "theil_u": float(np.clip(theil_u, 0.0, 1.0)),
        "bias_prop": bias_prop,
        "var_prop": var_prop,
        "cov_prop": cov_prop,
        "corr": corr,
    }


def classify_backtest_semaphore(theil_u: float, nrmse: float) -> str:
    """Clasifica el ajuste histórico en semáforo según U de Theil y RMSE normalizado."""
    if not np.isfinite(theil_u):
        return "🔴 Débil"
    if (theil_u <= 0.345 and nrmse <= 0.95) or (theil_u <= 0.24) or (nrmse <= 0.74):
        return "🟢 Sólido"
    if theil_u <= 0.48 or nrmse <= 1.08:
        return "🟡 Aceptable"
    return "🔴 Débil"


class BacktestEngine:
    r"""
    Motor de Simulación Histórica Retrospectiva Condicionada (2020Q1–2026Q3)
    para validar empíricamente las 5 escuelas macroeconómicas sobre las 6 variables clave.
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

        self.df_window: pd.DataFrame = df_hist.iloc[s_idx : e_idx + 1].reset_index(drop=True)
        self.quarters: List[str] = self.df_window["trimestre"].astype(str).tolist()
        self.start_quarter: str = self.quarters[0]
        self.end_quarter: str = self.quarters[-1]
        self.hist_steady_state: Dict[str, float] = self._build_historical_anchor()

    def _build_historical_anchor(self) -> Dict[str, float]:
        """Combina la mediana histórica muestral (2020–2026) con el equilibrio estructural."""
        ss = self.steady_state.copy()
        df = self.df_window
        w_hist = 0.75
        med_pi = float(np.nanmedian(df["ipc_total"]))
        med_i = float(np.nanmedian(df["tasa_bcra"]))
        ss["pib_pot_growth"] = w_hist * float(np.nanmedian(df["pib_total"])) + (1.0 - w_hist) * ss["pib_pot_growth"]
        ss["pib_prim_pot"] = w_hist * float(np.nanmedian(df["pib_agro_min"])) + (1.0 - w_hist) * ss["pib_prim_pot"]
        ss["pib_dom_pot"] = w_hist * float(np.nanmedian(df["pib_no_transable"])) + (1.0 - w_hist) * ss["pib_dom_pot"]
        ss["pi_meta"] = w_hist * med_pi + (1.0 - w_hist) * ss["pi_meta"]
        ss["pi_reg_eq"] = w_hist * float(np.nanmedian(df["ipc_regulados"])) + (1.0 - w_hist) * ss["pi_reg_eq"]
        ss["tcr_eq"] = w_hist * float(np.nanmedian(df["tcr"])) + (1.0 - w_hist) * ss["tcr_eq"]
        ss["brecha_eq"] = w_hist * float(np.nanmedian(df["brecha_ccl"])) + (1.0 - w_hist) * ss["brecha_eq"]
        ss["r_neutral"] = w_hist * (med_i - med_pi) + (1.0 - w_hist) * ss["r_neutral"]
        ss["embi_eq"] = w_hist * float(np.nanmedian(df["embi"])) + (1.0 - w_hist) * ss["embi_eq"]
        ss["superavit_eq"] = w_hist * float(np.nanmedian(df["fisc_primario"])) + (1.0 - w_hist) * ss["superavit_eq"]
        ss["tot_eq"] = w_hist * float(np.nanmedian(df["tot"])) + (1.0 - w_hist) * ss["tot_eq"]
        ss["salario_real_eq"] = w_hist * float(np.nanmedian(df["salario_real"])) + (1.0 - w_hist) * ss["salario_real_eq"]
        ss["reservas_var_eq"] = w_hist * float(np.nanmedian(df["reservas_netas_var"])) + (1.0 - w_hist) * ss["reservas_var_eq"]
        return ss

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
        Ejecuta la simulación retrospectiva condicionada de una escuela macroeconómica:
        1. Propaga dinámicamente el estado latente desde $t-1$ vía la ley de movimiento $P$.
        2. Condiciona en los shocks externos y de política contemporáneos (`CONDITIONING_INSTRUMENTS`),
           sin utilizar ninguna de las 6 variables objetivo en $t$.
        3. Proyecta las 6 variables macro clave en niveles comparables $\hat{Y}_t^{\text{key}} = D_{\text{key}} + Z_{\text{key}} \hat{z}_{t|\mathcal{I}_t^{\text{cond}}}$.
        4. Al cierre del trimestre $t$ (después de registrar la predicción $\hat{Y}_t^{\text{key}}$),
           actualiza el estado latente con las observables históricas disponibles para anclar
           la condición inicial del trimestre $t+1$ sin deriva secular espuria.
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

        P: np.ndarray = sol["P"]
        Q: np.ndarray = sol["Q"]
        Sigma_eps: np.ndarray = sol["Sigma_eps"]
        Q_state = Q @ Sigma_eps @ Q.T
        n = model.n_states
        ss_bt = self.hist_steady_state

        Z_ext, D_ext, is_nat = model.extended_observable_matrix(p_m, ss_bt)
        ext_cols = list(NUMERIC_OBS_COLUMNS)
        present_mask = [col in self.df_window.columns for col in ext_cols]
        ext_cols_present = [col for col, keep in zip(ext_cols, present_mask) if keep]
        nat_present = np.array([nat for nat, keep in zip(is_nat, present_mask) if keep], dtype=bool)
        Z_all = Z_ext[present_mask, :]
        D_all = D_ext[present_mask]
        Y_all = self.df_window[ext_cols_present].to_numpy(dtype=float)

        obs_stds = np.maximum(np.nanstd(Y_all, axis=0), 0.5)
        nat_mult = np.where(nat_present, 0.18, 0.35)
        R_diag = (nat_mult * obs_stds) ** 2

        cond_indices = [
            i for i, col in enumerate(ext_cols_present) if col in CONDITIONING_INSTRUMENTS
        ]
        Z_cond = Z_all[cond_indices, :] if cond_indices else np.zeros((0, n))
        D_cond = D_all[cond_indices] if cond_indices else np.zeros(0)

        Z_key, D_key = model.key_output_matrix(p_m, ss_bt)

        z_post = np.zeros(n)
        P_post = sol.get("Sigma_z", np.eye(n) * 4.0).copy()
        if not np.all(np.isfinite(P_post)):
            P_post = np.eye(n) * 4.0

        sim_key = np.zeros((T, len(KEY_OUTPUT_SPECS)))

        for t in range(T):
            if t == 0:
                z_pred = z_post.copy()
                P_pred = P_post.copy()
            else:
                z_pred = P @ z_post
                P_pred = P @ P_post @ P.T + Q_state
                P_pred = 0.5 * (P_pred + P_pred.T)

            # Paso A: Proyección condicionada únicamente en instrumentos/entorno exógeno en t
            z_cond = z_pred.copy()
            if cond_indices:
                y_c = Y_all[t, cond_indices]
                valid_c = np.isfinite(y_c)
                if np.any(valid_c):
                    Zc = Z_cond[valid_c, :]
                    Dc = D_cond[valid_c]
                    Rc = np.diag(R_diag[cond_indices][valid_c])
                    v_c = y_c[valid_c] - (Dc + Zc @ z_pred)
                    F_c = Zc @ P_pred @ Zc.T + Rc + np.eye(Zc.shape[0]) * 1e-6
                    K_c = P_pred @ Zc.T @ np.linalg.inv(F_c)
                    z_cond = z_pred + K_c @ v_c

            # Proyección limpia de las 6 variables macro clave en t
            sim_key[t, :] = D_key + Z_key @ z_cond

            # Paso B: Actualización al cierre de t para anclar la condición inicial de t+1
            y_t = Y_all[t, :]
            valid_all = np.isfinite(y_t)
            if np.any(valid_all):
                Za = Z_all[valid_all, :]
                Da = D_all[valid_all]
                v_a = y_t[valid_all] - (Da + Za @ z_pred)
                F_base = Za @ P_pred @ Za.T + np.diag(R_diag[valid_all])
                d_std = np.sqrt(np.maximum(np.diag(F_base), 1e-6))
                scale_R = np.where(
                    np.abs(v_a) / d_std > 3.5,
                    np.minimum((np.abs(v_a) / (3.5 * d_std)) ** 2, 6.0),
                    1.0,
                )
                Ra = np.diag(R_diag[valid_all] * scale_R)
                F_a = Za @ P_pred @ Za.T + Ra + np.eye(Za.shape[0]) * 1e-6
                K_a = P_pred @ Za.T @ np.linalg.inv(F_a)
                z_post = z_pred + K_a @ v_a
                I_KZ = np.eye(n) - K_a @ Za
                P_post = I_KZ @ P_pred @ I_KZ.T + K_a @ Ra @ K_a.T
                P_post = 0.5 * (P_post + P_post.T)
            else:
                z_post = z_cond
                P_post = P_pred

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
                })

            mean_u = float(np.nanmean(u_vals))
            mean_nrmse = float(np.nanmean(nrmse_vals))
            mean_um = float(np.nanmean(um_vals))
            mean_us = float(np.nanmean(us_vals))
            mean_uc = float(max(0.0, 1.0 - mean_um - mean_us))
            mean_corr = float(np.nanmean(corr_vals))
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
