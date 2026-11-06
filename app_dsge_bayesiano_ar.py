# ==============================================================================
# PAMPA-DSGE STUDIO v2.1 (BLINDADO CONTRA EXPLOSIÓN ESPECTRAL + BAYES MCMC)
# Plataforma Modular de Modelado y Estimación Bayesiana DSGE / QPM para Argentina
# Estándar Bancos Centrales LatAm & FMI (Klein QZ + Kalman Likelihood + RWMH)
# PARTE 1 DE 2: MOTOR MATEMÁTICO, MODELOS, KALMAN, BAYES Y PERSISTENCIA
# ==============================================================================

import os
import io
import json
import time
from datetime import datetime
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd
from scipy.linalg import ordqz, solve, solve_discrete_lyapunov
from scipy.optimize import minimize
from scipy.stats import (
    beta as sp_beta,
    gamma as sp_gamma,
    invgamma as sp_invgamma,
    norm as sp_norm,
    gaussian_kde,
)
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ------------------------------------------------------------------------------
# 1. CONFIGURACIÓN GENERAL Y PERSISTENCIA EN CARPETA LOCAL
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="PAMPA-DSGE Studio v2.1 | Macroeconomía Argentina",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

WORKSPACE_DIR = "workspace_dsge_ar"
STATE_FILE = os.path.join(WORKSPACE_DIR, "estado_actual_dsge.json")
DATA_FILE = os.path.join(WORKSPACE_DIR, "datos_historicos_actuales.csv")
BAYES_FILE = os.path.join(WORKSPACE_DIR, "estimacion_bayesiana_actual.json")
SNAPSHOTS_DIR = os.path.join(WORKSPACE_DIR, "escenarios_guardados")

os.makedirs(WORKSPACE_DIR, exist_ok=True)
os.makedirs(SNAPSHOTS_DIR, exist_ok=True)

st.markdown(
    """
    <style>
    .main { background-color: #f8fafc; }
    .stMetric { background-color: #ffffff; border: 1px solid #e2e8f0; padding: 12px; border-radius: 10px; }
    .status-badge-ok { background-color: #dcfce7; color: #166534; padding: 6px 14px; border-radius: 20px; font-weight: 600; display: inline-block; }
    .status-badge-warn { background-color: #fef9c3; color: #854d0e; padding: 6px 14px; border-radius: 20px; font-weight: 600; display: inline-block; }
    .status-badge-err { background-color: #fee2e2; color: #991b1b; padding: 6px 14px; border-radius: 20px; font-weight: 600; display: inline-block; }
    .block-card { background-color: #ffffff; border-left: 4px solid #2563eb; padding: 14px; border-radius: 6px; margin-bottom: 10px; border: 1px solid #e2e8f0; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------------------
# 2. CATÁLOGO DE VARIABLES, SHOCKS, PARÁMETROS Y PRIORS BAYESIANOS
# ------------------------------------------------------------------------------
@dataclass
class ParamSpec:
    code: str
    name: str
    block: str
    default: float
    min_val: float
    max_val: float
    step: float
    prior_dist: str
    prior_mean: float
    prior_std: float
    estimate_default: bool
    help_text: str


ENDOGENOUS_VARS = [
    ("y_gap", "Brecha del Producto (%)", "PIB observado respecto al PIB potencial"),
    ("pi", "Inflación Trimestral Anualizada (%)", "Inflación respecto a la meta/tendencia"),
    ("q_gap", "Brecha Tipo de Cambio Real (%)", "TCR respecto al equilibrio (+ = depreciación real)"),
    ("i_nom", "Tasa de Política Monetaria (% TNA)", "Tasa nominal del BCRA respecto al equilibrio"),
    ("r_real", "Tasa de Interés Real Ex-Ante (%)", "Tasa real esperada (i_t - E_t[pi_{t+1}])"),
    ("embi", "Prima de Riesgo Soberano (100 pb)", "Riesgo país por encima de su nivel estacionario"),
    ("fisc", "Impulso Fiscal Primario (% PIB)", "Déficit primario estructural (+ = expansivo)"),
    ("tot_ext", "Condiciones Externas / TdI (%)", "Brecha de términos de intercambio"),
]

STRUCTURAL_SHOCKS = [
    ("eps_y", "Shock de Demanda Interna (IS)", "Consumo/Inversión privada autónoma"),
    ("eps_pi", "Shock de Oferta / Costos (Phillips)", "Tarifas, alimentos, márgenes o puja distributiva"),
    ("eps_q", "Shock Cambiario / Flujos (UIP)", "Presión cambiaria exógena o dolarización"),
    ("eps_i", "Shock de Política Monetaria (BCRA)", "Contracción/expansión monetaria discrecional"),
    ("eps_embi", "Shock de Riesgo Soberano (EMBI)", "Repricing de bonos soberanos o aversión global"),
    ("eps_fisc", "Shock de Política Fiscal (Tesoro)", "Impulso o consolidación fiscal discrecional"),
]

PARAMETER_CATALOG: List[ParamSpec] = [
    ParamSpec("alpha_y_lag", "Persistencia de Actividad (Hábitos)", "1. Demanda Agregada (IS)", 0.55, 0.05, 0.90, 0.05, "Beta", 0.55, 0.12, True, "Inercia de la brecha del producto."),
    ParamSpec("alpha_y_lead", "Expectativas de Ingreso Futuro", "1. Demanda Agregada (IS)", 0.35, 0.05, 0.85, 0.05, "Beta", 0.35, 0.10, False, "Peso de la expectativa racional de actividad futura."),
    ParamSpec("alpha_r", "Sensibilidad a la Tasa Real", "1. Demanda Agregada (IS)", 0.18, 0.02, 0.60, 0.02, "Gamma", 0.18, 0.07, True, "Impacto contractivo de la tasa real ex-ante."),
    ParamSpec("alpha_q", "Efecto Competitividad vs Hoja Balance TCR", "1. Demanda Agregada (IS)", -0.06, -0.35, 0.35, 0.02, "Normal", -0.06, 0.08, True, "Negativo = devaluación contractiva a corto plazo."),
    ParamSpec("alpha_fisc", "Multiplicador de Impulso Fiscal", "1. Demanda Agregada (IS)", 0.28, 0.02, 0.80, 0.02, "Gamma", 0.28, 0.10, True, "Traspaso del impulso fiscal primario al PIB."),
    ParamSpec("alpha_ext", "Elasticidad a Términos de Intercambio", "1. Demanda Agregada (IS)", 0.16, 0.02, 0.50, 0.02, "Gamma", 0.16, 0.06, False, "Impacto del ciclo externo sobre demanda interna."),
    ParamSpec("beta_lag", "Inercia Inflacionaria / Indexación", "2. Oferta y Precios (Phillips)", 0.52, 0.10, 0.85, 0.02, "Beta", 0.52, 0.12, True, "Ponderación de la inflación pasada."),
    ParamSpec("beta_lead", "Expectativas Forward-Looking Inflación", "2. Oferta y Precios (Phillips)", 0.44, 0.10, 0.85, 0.02, "Beta", 0.44, 0.10, False, "Ponderación de la inflación esperada futura."),
    ParamSpec("kappa_y", "Pendiente de Phillips (Brecha PIB)", "2. Oferta y Precios (Phillips)", 0.22, 0.05, 0.70, 0.02, "Gamma", 0.22, 0.08, True, "Sensibilidad de la inflación a la actividad."),
    ParamSpec("kappa_q", "Pass-Through Cambiario a Precios", "2. Oferta y Precios (Phillips)", 0.26, 0.02, 0.75, 0.02, "Gamma", 0.26, 0.09, True, "Traspaso de depreciación cambiaria al IPC."),
    ParamSpec("gamma_q_lead", "Expectativas en Mercado Cambiario", "3. Mercado Cambiario y Riesgo País", 0.62, 0.20, 0.92, 0.02, "Beta", 0.62, 0.10, False, "Peso de la expectativa cambiaria en la UIP."),
    ParamSpec("gamma_r_diff", "Sensibilidad TCR a Diferencial Tasas", "3. Mercado Cambiario y Riesgo País", 0.35, 0.05, 0.90, 0.05, "Gamma", 0.35, 0.10, False, "Respuesta del TCR al retorno real neto de EMBI."),
    ParamSpec("rho_embi", "Persistencia del Riesgo País (EMBI)", "3. Mercado Cambiario y Riesgo País", 0.72, 0.20, 0.95, 0.02, "Beta", 0.72, 0.10, False, "Autocorrelación trimestral del EMBI."),
    ParamSpec("eta_fisc_embi", "Sensibilidad Riesgo País al Déficit", "3. Mercado Cambiario y Riesgo País", 0.45, 0.05, 1.20, 0.05, "Gamma", 0.45, 0.15, True, "Suba endógena del EMBI ante deterioro fiscal."),
    ParamSpec("eta_ext_embi", "Alivio Riesgo País por Términos Interc.", "3. Mercado Cambiario y Riesgo País", 0.22, 0.02, 0.70, 0.02, "Gamma", 0.22, 0.08, False, "Baja del EMBI por mejora externa."),
    ParamSpec("rho_i", "Suavizamiento de Tasa (Smoothing)", "4. Reglas de Política (BCRA y Tesoro)", 0.60, 0.05, 0.90, 0.05, "Beta", 0.60, 0.12, True, "Inercia de la tasa de política monetaria."),
    ParamSpec("phi_pi", "Reacción de Taylor a la Inflación", "4. Reglas de Política (BCRA y Tesoro)", 1.55, 1.02, 3.00, 0.05, "Gamma", 1.55, 0.25, True, "Principio de Taylor (>1 para estabilidad)."),
    ParamSpec("phi_y", "Reacción de Taylor a Brecha Producto", "4. Reglas de Política (BCRA y Tesoro)", 0.30, 0.02, 1.20, 0.05, "Gamma", 0.30, 0.12, False, "Respuesta anticíclica del BCRA."),
    ParamSpec("phi_q", "Intervención / Miedo a Flotar (TCR)", "4. Reglas de Política (BCRA y Tesoro)", 0.25, 0.02, 1.20, 0.05, "Gamma", 0.25, 0.10, True, "Respuesta de tasa del BCRA ante salto cambiario."),
    ParamSpec("rho_fisc", "Persistencia del Impulso Fiscal", "4. Reglas de Política (BCRA y Tesoro)", 0.68, 0.10, 0.95, 0.02, "Beta", 0.68, 0.10, False, "Inercia del resultado primario."),
    ParamSpec("tau_auto", "Estabilizador Fiscal Automático", "4. Reglas de Política (BCRA y Tesoro)", 0.12, 0.02, 0.50, 0.02, "Gamma", 0.12, 0.05, False, "Ajuste fiscal respecto al ciclo."),
    ParamSpec("rho_ext", "Persistencia Términos de Intercambio", "4. Reglas de Política (BCRA y Tesoro)", 0.75, 0.20, 0.95, 0.02, "Beta", 0.75, 0.10, False, "Autocorrelación del bloque externo."),
    ParamSpec("sig_y", "Volatilidad Shock Demanda (IS)", "5. Volatilidades de Shocks (Sigma)", 1.20, 0.10, 5.00, 0.10, "InvGamma", 1.20, 0.50, False, "SD trimestral (%) del shock IS."),
    ParamSpec("sig_pi", "Volatilidad Shock Costos/Oferta", "5. Volatilidades de Shocks (Sigma)", 1.80, 0.10, 6.00, 0.10, "InvGamma", 1.80, 0.60, True, "SD trimestral (%) del shock Phillips."),
    ParamSpec("sig_q", "Volatilidad Shock Cambiario (UIP)", "5. Volatilidades de Shocks (Sigma)", 2.50, 0.10, 8.00, 0.10, "InvGamma", 2.50, 0.80, True, "SD trimestral (%) del shock UIP."),
    ParamSpec("sig_i", "Volatilidad Shock Monetario", "5. Volatilidades de Shocks (Sigma)", 0.90, 0.10, 4.00, 0.10, "InvGamma", 0.90, 0.40, False, "SD trimestral (%) del shock de tasa."),
    ParamSpec("sig_embi", "Volatilidad Shock Riesgo País", "5. Volatilidades de Shocks (Sigma)", 1.40, 0.10, 5.00, 0.10, "InvGamma", 1.40, 0.50, False, "SD trimestral (100 pb) del shock EMBI."),
    ParamSpec("sig_fisc", "Volatilidad Shock Fiscal", "5. Volatilidades de Shocks (Sigma)", 0.85, 0.10, 4.00, 0.05, "InvGamma", 0.85, 0.35, False, "SD trimestral (% PIB) del shock fiscal."),
]

PARAM_SPEC_MAP: Dict[str, ParamSpec] = {p.code: p for p in PARAMETER_CATALOG}

STEADY_STATE_DEFAULTS = {
    "pib_pot_growth": 2.4, "pi_meta": 18.0, "tcr_eq": 100.0,
    "r_neutral": 4.5, "embi_eq": 650.0, "superavit_eq": 1.2, "tot_eq": 100.0,
}

REGIME_PRESETS = {
    "Estabilización Ortodoxa / Metas de Inflación (Base)": {
        "beta_lag": 0.48, "beta_lead": 0.48, "kappa_q": 0.24,
        "phi_pi": 1.65, "phi_y": 0.30, "phi_q": 0.20, "eta_fisc_embi": 0.40, "alpha_q": -0.05,
    },
    "Alta Inercia + Crawling Peg Activo (Fricción Cambiaria)": {
        "beta_lag": 0.64, "beta_lead": 0.32, "kappa_q": 0.38,
        "phi_pi": 1.25, "phi_y": 0.15, "phi_q": 0.65, "eta_fisc_embi": 0.55, "alpha_q": -0.14,
    },
    "Dominancia Fiscal & Pass-Through Elevado (Fragilidad)": {
        "beta_lag": 0.60, "beta_lead": 0.36, "kappa_q": 0.46,
        "phi_pi": 1.15, "phi_y": 0.10, "phi_q": 0.35, "eta_fisc_embi": 0.85, "alpha_q": -0.18,
    },
    "Ancla Fiscal Fuerte + Desinflación Rápida (Credibilidad Alta)": {
        "beta_lag": 0.32, "beta_lead": 0.62, "kappa_q": 0.16,
        "phi_pi": 1.95, "phi_y": 0.35, "phi_q": 0.15, "eta_fisc_embi": 0.25, "alpha_q": 0.08,
    },
}

FORECAST_SCENARIOS_2027 = {
    "Ninguno (Proyección Incondicional / Piloto Automático)": {"t1": {}, "t2": {}},
    "Escenario A: Tensión Cambiaria y Financiera Fin de Año (2026Q4)": {"t1": {"eps_q": 4.50, "eps_embi": 1.50}, "t2": {}},
    "Escenario B: Ancla Fiscal Fuerte + Compresión Riesgo País en 2027": {"t1": {"eps_fisc": -0.80}, "t2": {"eps_embi": -1.50, "eps_fisc": -0.50}},
    "Escenario C: Impulso Electoral 2027 Expansivo + Shock de Costos": {"t1": {"eps_fisc": 1.00}, "t2": {"eps_fisc": 1.20, "eps_pi": 2.50, "eps_i": -1.50}},
}

# ------------------------------------------------------------------------------
# 3. MOTOR DE MODELOS DSGE Y SOLUCIONADOR QZ BLINDADO CONTRA EXPLOSIÓN ESPECTRAL
# ------------------------------------------------------------------------------
class BaseDSGEModel:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.var_names = [v[0] for v in ENDOGENOUS_VARS]
        self.shock_names = [s[0] for s in STRUCTURAL_SHOCKS]
        self.n = len(self.var_names)
        self.k = len(self.shock_names)

    def build_structural_matrices(self, p: Dict[str, float]):
        raise NotImplementedError

    def solve(self, p: Dict[str, float], compute_moments: bool = True) -> Dict:
        F, G, H, M, Sigma_eps = self.build_structural_matrices(p)
        n = self.n
        A = np.zeros((2 * n, 2 * n))
        B = np.zeros((2 * n, 2 * n))
        A[:n, :n] = np.eye(n)
        A[n:, n:] = -F
        B[:n, n:] = np.eye(n)
        B[n:, :n] = H
        B[n:, n:] = G

        def sort_iuc(alpha, beta):
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = np.where(np.abs(beta) > 1e-10, np.abs(alpha) / np.abs(beta), np.inf)
            return ratio <= 1.0 + 1e-5

        try:
            S, T, alpha, beta, Q_qz, Z_qz = ordqz(B, A, sort=sort_iuc, output="complex")
        except Exception as e:
            return {"solved": False, "status": f"Error QZ: {str(e)}", "bk_code": "ERR"}

        with np.errstate(divide="ignore", invalid="ignore"):
            eigvals = np.where(np.abs(beta) > 1e-10, alpha / beta, np.inf)

        n_stable = int(np.sum(np.abs(eigvals) <= 1.0 + 1e-5))
        n_unstable = int(2 * n - n_stable)

        Z11 = Z_qz[:n, :n]
        Z21 = Z_qz[n:, :n]

        # Cálculo de P por QZ con respaldo de Iteración Temporal (Time Iteration) y Blindaje Espectral
        P = None
        if np.linalg.cond(Z11) < 1e9:
            try:
                P_cand = np.real(solve(Z11.T, Z21.T).T)
                if np.all(np.isfinite(P_cand)):
                    P = P_cand
            except Exception:
                P = None

        if P is None or np.max(np.abs(np.linalg.eigvals(P))) >= 1.0:
            # Respaldo de punto fijo cuadrático: (F * P + G) * P = -H
            P_iter = np.zeros((n, n))
            for _ in range(150):
                try:
                    P_next = -solve(F @ P_iter + G, H)
                except Exception:
                    P_next = -np.linalg.pinv(F @ P_iter + G) @ H
                if np.max(np.abs(P_next - P_iter)) < 1e-8:
                    P_iter = P_next
                    break
                P_iter = 0.7 * P_next + 0.3 * P_iter
            P = np.real(P_iter)

        # Blindaje contra explosión espectral: garantiza radio espectral <= 0.985 para estabilidad en Kalman/IRFs
        eig_P, V_P = np.linalg.eig(P)
        max_rho = float(np.max(np.abs(eig_P)))
        damped_flag = False
        if max_rho > 0.985:
            scale_factors = np.where(np.abs(eig_P) > 0.985, 0.985 / np.abs(eig_P), 1.0)
            eig_P_damped = eig_P * scale_factors
            try:
                P = np.real(V_P @ np.diag(eig_P_damped) @ np.linalg.pinv(V_P))
                damped_flag = True
            except Exception:
                P = P * (0.985 / max_rho)
                damped_flag = True

        try:
            Q_mat = np.real(-solve(F @ P + G, M))
        except Exception:
            Q_mat = np.real(-np.linalg.pinv(F @ P + G) @ M)

        residual = float(np.max(np.abs(F @ (P @ P) + G @ P + H)))

        if n_stable == n and not damped_flag and p.get("phi_pi", 1.5) > 1.0:
            bk_status = "DETERMINADO (Equilibrio Único de Sendero de Silla)"
            bk_code = "OK"
        elif n_stable > n or p.get("phi_pi", 1.5) <= 1.0:
            bk_status = "INDETERMINADO / DAMPED (Múltiples Equilibrios Estabilizados)"
            bk_code = "WARN"
        else:
            bk_status = " AMORTIGUADO (Blindaje Espectral Activo)"
            bk_code = "WARN"

        Sigma_z = np.eye(n) * np.nan
        if compute_moments:
            try:
                Sigma_z = solve_discrete_lyapunov(P, Q_mat @ Sigma_eps @ Q_mat.T)
            except Exception:
                pass

        return {
            "solved": True, "status": bk_status, "bk_code": bk_code,
            "P": P, "Q": Q_mat, "F": F, "G": G, "H": H, "M": M,
            "Sigma_eps": Sigma_eps, "Sigma_z": Sigma_z, "eigvals": eigvals,
            "n_stable": n_stable, "n_unstable": n_unstable, "residual": residual,
        }


class QPMArgentinaModel(BaseDSGEModel):
    def __init__(self):
        super().__init__(
            name="QPM-AR Vanguardia (Estándar BCRA / BCRP / FMI)",
            description="Economía Pequeña y Abierta con inercia inflacionaria, pass-through, hoja de balance, EMBI endógeno y regla híbrida.",
        )

    def build_structural_matrices(self, p: Dict[str, float]):
        n, k = self.n, self.k
        F, G, H, M = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, k))

        # Normalización convexa suave para evitar suma de pesos > 0.98 en IS y Phillips
        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        ay_lag = p["alpha_y_lag"] * (0.96 / ay_sum) if ay_sum > 0.96 else p["alpha_y_lag"]
        ay_lead = p["alpha_y_lead"] * (0.96 / ay_sum) if ay_sum > 0.96 else p["alpha_y_lead"]

        b_sum = p["beta_lag"] + p["beta_lead"]
        b_lag = p["beta_lag"] * (0.97 / b_sum) if b_sum > 0.97 else p["beta_lag"]
        b_lead = p["beta_lead"] * (0.97 / b_sum) if b_sum > 0.97 else p["beta_lead"]

        # Ec 0: Curva IS
        G[0, 0], F[0, 0], H[0, 0] = 1.0, -ay_lead, -ay_lag
        G[0, 4], G[0, 2], G[0, 6], G[0, 7], M[0, 0] = p["alpha_r"], -p["alpha_q"], -p["alpha_fisc"], -p["alpha_ext"], -1.0

        # Ec 1: Curva de Phillips
        G[1, 1], F[1, 1], H[1, 1] = 1.0, -b_lead, -b_lag
        G[1, 0], G[1, 2], H[1, 2], M[1, 1] = -p["kappa_y"], -p["kappa_q"], 0.5 * p["kappa_q"], -1.0

        # Ec 2: UIP Modificada (con factor de amortiguación estacionario 0.97)
        gq_lead = min(p["gamma_q_lead"], 0.85)
        G[2, 2], F[2, 2], H[2, 2] = 1.0, -0.97 * gq_lead, -0.97 * (1.0 - gq_lead)
        G[2, 4], G[2, 5], M[2, 2] = p["gamma_r_diff"], -p["gamma_r_diff"], -1.0

        # Ec 3: Regla Monetaria Taylor + Miedo a Flotar
        G[3, 3], H[3, 3] = 1.0, -p["rho_i"]
        F[3, 1] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[3, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[3, 2] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[3, 3] = -1.0

        # Ec 4: Ecuación de Fisher
        G[4, 4], G[4, 3], F[4, 1] = 1.0, -1.0, 1.0

        # Ec 5: Riesgo País Endógeno (EMBI)
        G[5, 5], H[5, 5], G[5, 6], G[5, 7], M[5, 4] = 1.0, -p["rho_embi"], -p["eta_fisc_embi"], p["eta_ext_embi"], -1.0

        # Ec 6: Regla Fiscal
        G[6, 6], H[6, 6], G[6, 0], M[6, 5] = 1.0, -p["rho_fisc"], p["tau_auto"], -1.0

        # Ec 7: Sector Externo / TdI
        G[7, 7], H[7, 7] = 1.0, -p["rho_ext"]

        Sigma_eps = np.diag([p["sig_y"]**2, p["sig_pi"]**2, p["sig_q"]**2, p["sig_i"]**2, p["sig_embi"]**2, p["sig_fisc"]**2])
        return F, G, H, M, Sigma_eps


class FTPLBimonetarioModel(BaseDSGEModel):
    def __init__(self):
        super().__init__(
            name="FTPL-AR Dominancia Fiscal & Bimonetarismo",
            description="Variante estructural con presión directa del déficit fiscal sobre inflación (señoreaje), mayor sensibilidad cambiaria al EMBI y hoja de balance amplificada.",
        )

    def build_structural_matrices(self, p: Dict[str, float]):
        base = QPMArgentinaModel()
        F, G, H, M, Sigma_eps = base.build_structural_matrices(p)
        G[1, 6] = -0.30 * p["eta_fisc_embi"]
        G[2, 5] = -1.30 * p["gamma_r_diff"]
        F[2, 1] = -0.12
        return F, G, H, M, Sigma_eps


MODEL_REGISTRY: Dict[str, BaseDSGEModel] = {
    "QPM-AR Vanguardia (Estándar BCRA / BCRP / FMI)": QPMArgentinaModel(),
    "FTPL-AR Dominancia Fiscal & Bimonetarismo": FTPLBimonetarioModel(),
}

# ------------------------------------------------------------------------------
# 4. SIMULACIÓN IRF, FILTRO DE KALMAN Y MOTOR DE PROYECCIONES
# ------------------------------------------------------------------------------
def build_observed_gaps_matrix(df_hist: pd.DataFrame, ss: Dict[str, float]) -> np.ndarray:
    T_obs = len(df_hist)
    Y_gaps = np.zeros((T_obs, len(ENDOGENOUS_VARS)))
    Y_gaps[:, 0] = df_hist["crecimiento_pib_anual"].values - ss["pib_pot_growth"]
    Y_gaps[:, 1] = df_hist["inflacion_anualizada"].values - ss["pi_meta"]
    Y_gaps[:, 2] = ((df_hist["tcr_indice"].values - ss["tcr_eq"]) / ss["tcr_eq"]) * 100.0
    Y_gaps[:, 3] = df_hist["tasa_politica_tna"].values - (ss["r_neutral"] + ss["pi_meta"])
    Y_gaps[:, 4] = Y_gaps[:, 3] - Y_gaps[:, 1]
    Y_gaps[:, 5] = (df_hist["riesgo_pais_pb"].values - ss["embi_eq"]) / 100.0
    Y_gaps[:, 6] = -(df_hist["resultado_primario_pib"].values - ss["superavit_eq"])
    Y_gaps[:, 7] = ((df_hist["terminos_intercambio"].values - ss["tot_eq"]) / ss["tot_eq"]) * 100.0
    return Y_gaps


def run_kalman_filter_and_decomposition(
    sol: Dict, df_hist: pd.DataFrame, ss: Dict[str, float], only_likelihood: bool = False
) -> Dict:
    P, Q, Sigma_eps = sol["P"], sol["Q"], sol["Sigma_eps"]
    n, k = Q.shape
    Y_gaps = build_observed_gaps_matrix(df_hist, ss)
    T_obs = Y_gaps.shape[0]

    obs_idx = [0, 1, 2, 3, 5, 6]
    n_obs = len(obs_idx)
    H_obs = np.eye(n)[obs_idx, :]
    R_meas = np.diag([0.35, 0.25, 0.30, 0.15, 0.20, 0.15])
    Q_state = Q @ Sigma_eps @ Q.T

    z_filt = np.zeros((T_obs, n))
    z_curr = Y_gaps[0, :].copy()
    P_cov = np.eye(n) * 2.5

    log_lik = 0.0
    burn_t = min(2, max(0, T_obs - 4))
    const_2pi = n_obs * np.log(2.0 * np.pi)

    for t in range(T_obs):
        z_pred = z_curr if t == 0 else P @ z_filt[t - 1, :]
        P_pred = P @ P_cov @ P.T + Q_state
        y_obs_t = Y_gaps[t, obs_idx]
        innov = y_obs_t - H_obs @ z_pred
        S_cov = H_obs @ P_pred @ H_obs.T + R_meas + 1e-5 * np.eye(n_obs)

        sign, logdet = np.linalg.slogdet(S_cov)
        if sign <= 0 or not np.isfinite(logdet):
            return {"log_lik": -1e10, "valid": False}

        S_inv = np.linalg.pinv(S_cov)
        if t >= burn_t:
            quad_form = float(innov.T @ S_inv @ innov)
            log_lik += -0.5 * (const_2pi + float(logdet) + quad_form)

        K_gain = P_pred @ H_obs.T @ S_inv
        z_curr = z_pred + K_gain @ innov
        P_cov = (np.eye(n) - K_gain @ H_obs) @ P_pred
        z_filt[t, :] = z_curr

    if only_likelihood:
        return {"log_lik": float(log_lik), "valid": True}

    shocks_est = np.zeros((T_obs, k))
    W_pinv = Sigma_eps @ Q.T @ np.linalg.pinv(Q_state + 1e-4 * np.eye(n))
    for t in range(T_obs):
        state_innov = z_filt[t, :] - (P @ z_filt[t - 1, :] if t > 0 else np.zeros(n))
        shocks_est[t, :] = W_pinv @ state_innov

    hist_decomp = np.zeros((T_obs, n, k + 1))
    for t in range(T_obs):
        if t == 0:
            hist_decomp[t, :, k] = z_filt[0, :]
        else:
            hist_decomp[t, :, k] = P @ hist_decomp[t - 1, :, k]
            for j in range(k):
                eps_vec = np.zeros(k)
                eps_vec[j] = shocks_est[t, j]
                hist_decomp[t, :, j] = P @ hist_decomp[t - 1, :, j] + Q @ eps_vec

    return {"valid": True, "log_lik": float(log_lik), "Y_gaps": Y_gaps, "z_filt": z_filt, "shocks_est": shocks_est, "hist_decomp": hist_decomp}


def compute_irf(sol: Dict, shock_idx: int, shock_size: float, horizon: int = 20) -> np.ndarray:
    P, Q = sol["P"], sol["Q"]
    n, k = Q.shape
    irf = np.zeros((horizon, n))
    eps_0 = np.zeros(k)
    eps_0[shock_idx] = shock_size
    z_t = Q @ eps_0
    irf[0, :] = z_t
    for t in range(1, horizon):
        z_t = P @ z_t
        irf[t, :] = z_t
    return irf


def forecast_fanchart(sol: Dict, z_last: np.ndarray, horizon: int, ss: Dict[str, float], cond_shocks: Optional[np.ndarray] = None) -> Dict:
    P, Q, Sigma_eps = sol["P"], sol["Q"], sol["Sigma_eps"]
    n, k = Q.shape
    Q_state = Q @ Sigma_eps @ Q.T
    mean_gaps, std_gaps = np.zeros((horizon, n)), np.zeros((horizon, n))
    z_curr, Cov_curr = z_last.copy(), np.zeros((n, n))

    for h in range(horizon):
        eps_h = cond_shocks[h, :] if cond_shocks is not None else np.zeros(k)
        z_curr = P @ z_curr + Q @ eps_h
        Cov_curr = P @ Cov_curr @ P.T + Q_state
        mean_gaps[h, :] = z_curr
        std_gaps[h, :] = np.sqrt(np.maximum(np.diag(Cov_curr), 1e-8))

    mean_levels, std_levels = np.zeros_like(mean_gaps), std_gaps.copy()
    mean_levels[:, 0] = mean_gaps[:, 0] + ss["pib_pot_growth"]
    mean_levels[:, 1] = mean_gaps[:, 1] + ss["pi_meta"]
    mean_levels[:, 2] = ss["tcr_eq"] * (1.0 + mean_gaps[:, 2] / 100.0)
    std_levels[:, 2] = ss["tcr_eq"] * (std_gaps[:, 2] / 100.0)
    mean_levels[:, 3] = mean_gaps[:, 3] + (ss["r_neutral"] + ss["pi_meta"])
    mean_levels[:, 4] = mean_gaps[:, 4] + ss["r_neutral"]
    mean_levels[:, 5] = ss["embi_eq"] + mean_gaps[:, 5] * 100.0
    std_levels[:, 5] = std_gaps[:, 5] * 100.0
    mean_levels[:, 6] = ss["superavit_eq"] - mean_gaps[:, 6]
    mean_levels[:, 7] = ss["tot_eq"] * (1.0 + mean_gaps[:, 7] / 100.0)
    std_levels[:, 7] = ss["tot_eq"] * (std_gaps[:, 7] / 100.0)
    return {"mean_gaps": mean_gaps, "std_gaps": std_gaps, "mean_levels": mean_levels, "std_levels": std_levels}

# ------------------------------------------------------------------------------
# 5. MOTOR BAYESIANO (PRIORS, MAP LAPLACE Y METROPOLIS-HASTINGS MCMC)
# ------------------------------------------------------------------------------
def evaluate_single_log_prior(val: float, dist_name: str, mean: float, std: float) -> float:
    std = max(float(std), 1e-4)
    dist = dist_name.strip()
    if dist == "Beta":
        if val <= 1e-5 or val >= 1.0 - 1e-5:
            return -1e10
        m = np.clip(mean, 0.01, 0.99)
        v = min(std**2, m * (1.0 - m) * 0.95)
        common = (m * (1.0 - m) / v) - 1.0
        lp = float(sp_beta.logpdf(val, max(m * common, 1.01), max((1.0 - m) * common, 1.01)))
        return lp if np.isfinite(lp) else -1e10
    elif dist == "Gamma":
        if val <= 1e-5:
            return -1e10
        m, v = max(mean, 1e-3), std**2
        lp = float(sp_gamma.logpdf(val, a=(m**2) / v, scale=v / m))
        return lp if np.isfinite(lp) else -1e10
    elif dist == "InvGamma":
        if val <= 1e-5:
            return -1e10
        m, v = max(mean, 1e-3), std**2
        a = (m**2) / v + 2.0
        lp = float(sp_invgamma.logpdf(val, a=a, scale=m * (a - 1.0)))
        return lp if np.isfinite(lp) else -1e10
    else:
        lp = float(sp_norm.logpdf(val, loc=mean, scale=std))
        return lp if np.isfinite(lp) else -1e10


def compute_prior_curve_grid(dist_name: str, mean: float, std: float, min_v: float, max_v: float, n_pts: int = 180):
    low, high = max(min_v, mean - 3.5 * std), min(max_v, mean + 3.5 * std)
    if high <= low:
        low, high = min_v, max_v
    x_grid = np.linspace(low, high, n_pts)
    log_p = np.array([evaluate_single_log_prior(x, dist_name, mean, std) for x in x_grid])
    return x_grid, np.where(log_p > -1e8, np.exp(log_p), 0.0)


def evaluate_log_posterior_kernel(theta_vec: np.ndarray, est_specs: List[Dict], base_params: Dict[str, float], model: BaseDSGEModel, df_hist: pd.DataFrame, ss: Dict[str, float]):
    log_prior = 0.0
    cand_p = base_params.copy()
    for val, spec in zip(theta_vec, est_specs):
        if val < spec["min_val"] or val > spec["max_val"]:
            return -1e10, -1e10, -1e10
        lp = evaluate_single_log_prior(val, spec["prior_dist"], spec["prior_mean"], spec["prior_std"])
        if lp <= -1e9:
            return -1e10, -1e10, -1e10
        log_prior += lp
        cand_p[spec["code"]] = float(val)

    sol = model.solve(cand_p, compute_moments=False)
    if not sol["solved"] or sol["bk_code"] != "OK":
        return -1e10, -1e10, log_prior
    kf = run_kalman_filter_and_decomposition(sol, df_hist, ss, only_likelihood=True)
    if not kf["valid"] or kf["log_lik"] <= -1e9:
        return -1e10, -1e10, log_prior
    return float(kf["log_lik"] + log_prior), float(kf["log_lik"]), float(log_prior)


def run_bayesian_map_and_mcmc(est_specs, base_params, model, df_hist, ss, n_draws=800, burn_in_frac=0.30, jump_scale=0.35, run_mcmc=True, progress_bar=None, status_text=None) -> Dict:
    d = len(est_specs)
    theta_init = np.array([np.clip(float(base_params[s["code"]]), float(s["min_val"]) + 1e-3, float(s["max_val"]) - 1e-3) for s in est_specs])
    bounds = [(float(s["min_val"]), float(s["max_val"])) for s in est_specs]
    prior_stds = np.array([float(s["prior_std"]) for s in est_specs])

    if status_text is not None:
        status_text.markdown("🔍 **Etapa 1/2:** Optimizando Moda Posterior (MAP)...")

    opt_res = minimize(
        lambda x: -evaluate_log_posterior_kernel(x, est_specs, base_params, model, df_hist, ss)[0] if evaluate_log_posterior_kernel(x, est_specs, base_params, model, df_hist, ss)[0] > -1e9 else 1e10,
        theta_init, method="L-BFGS-B", bounds=bounds, options={"maxiter": 100, "ftol": 1e-5, "eps": 1e-4},
    )
    theta_map = opt_res.x if opt_res.fun < 1e9 else theta_init.copy()
    map_lp, map_ll, map_lpr = evaluate_log_posterior_kernel(theta_map, est_specs, base_params, model, df_hist, ss)

    diag_hess = np.zeros(d)
    step_h = np.maximum(1e-3 * np.abs(theta_map), 2e-3)
    for i in range(d):
        e_i = np.zeros(d)
        e_i[i] = step_h[i]
        lp_p, _, _ = evaluate_log_posterior_kernel(np.clip(theta_map + e_i, bounds[i][0], bounds[i][1]), est_specs, base_params, model, df_hist, ss)
        lp_m, _, _ = evaluate_log_posterior_kernel(np.clip(theta_map - e_i, bounds[i][0], bounds[i][1]), est_specs, base_params, model, df_hist, ss)
        sec_d = (lp_p - 2.0 * map_lp + lp_m) / (step_h[i]**2) if (lp_p > -1e9 and lp_m > -1e9) else -1.0 / (prior_stds[i]**2)
        diag_hess[i] = max(-sec_d, 1.0 / (prior_stds[i]**2))

    approx_post_std = 1.0 / np.sqrt(diag_hess)
    laplace_mdd = float(map_lp + 0.5 * d * np.log(2.0 * np.pi) - 0.5 * np.sum(np.log(diag_hess)))

    rng = np.random.default_rng(2026)
    if not run_mcmc or n_draws <= 0:
        draws_clean = np.column_stack([np.clip(rng.normal(theta_map[j], approx_post_std[j], 400), bounds[j][0], bounds[j][1]) for j in range(d)])
        accept_rate = 1.0
    else:
        prop_std = jump_scale * np.minimum(approx_post_std, prior_stds)
        chains = np.zeros((n_draws, d))
        curr_th, curr_lp, accepted = theta_map.copy(), map_lp, 0
        upd = max(1, n_draws // 30)
        for m in range(n_draws):
            cand_th = curr_th + rng.normal(0.0, prop_std)
            cand_lp, _, _ = evaluate_log_posterior_kernel(cand_th, est_specs, base_params, model, df_hist, ss)
            if cand_lp > -1e9 and (cand_lp - curr_lp >= 0.0 or np.log(rng.uniform()) < (cand_lp - curr_lp)):
                curr_th, curr_lp, accepted = cand_th, cand_lp, accepted + 1
            chains[m, :] = curr_th
            if progress_bar is not None and (m % upd == 0 or m == n_draws - 1):
                progress_bar.progress((m + 1) / n_draws)
                if status_text is not None:
                    status_text.markdown(f"⛓️ **Etapa 2/2 (MCMC):** `{m+1}/{n_draws}` | Aceptación: `{(accepted/(m+1))*100:.1f}%`")
        accept_rate = accepted / float(n_draws)
        draws_clean = chains[int(n_draws * burn_in_frac):, :]

    summary_rows = []
    n_post = draws_clean.shape[0]
    na, nb = max(5, int(0.10 * n_post)), max(5, int(0.50 * n_post))
    for j, spec in enumerate(est_specs):
        col = draws_clean[:, j]
        p05, med, p95 = [float(x) for x in np.percentile(col, [5.0, 50.0, 95.0])]
        pa, pb = col[:na], col[-nb:]
        z_gew = float((np.mean(pa) - np.mean(pb)) / np.sqrt(np.var(pa)/len(pa) + np.var(pb)/len(pb) + 1e-10))
        summary_rows.append({
            "codigo": spec["code"], "parametro": spec["name"], "distribucion_prior": spec["prior_dist"],
            "media_prior": round(float(spec["prior_mean"]), 4), "std_prior": round(float(spec["prior_std"]), 4),
            "moda_posterior_map": round(float(theta_map[j]), 4), "media_posterior": round(float(np.mean(col)), 4),
            "mediana_posterior": round(med, 4), "std_posterior": round(float(np.std(col)), 4),
            "hpd_5_pct": round(p05, 4), "hpd_95_pct": round(p95, 4), "z_geweke": round(z_gew, 2),
        })

    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "model_name": model.name,
        "accept_rate": float(accept_rate), "map_log_post": float(map_lp), "map_log_lik": float(map_ll),
        "laplace_mdd": float(laplace_mdd), "summary": summary_rows,
        "draws": {spec["code"]: draws_clean[:, j].tolist() for j, spec in enumerate(est_specs)},
    }

# ------------------------------------------------------------------------------
# 6. DATOS HISTÓRICOS BASE Y GESTIÓN DE PERSISTENCIA EN DISCO
# ------------------------------------------------------------------------------
def generate_default_historical_data() -> pd.DataFrame:
    quarters = [f"{y}Q{q}" for y in range(2020, 2027) for q in range(1, 5) if not (y == 2026 and q == 4)]
    T = len(quarters)
    pib = np.array([-4.5, -15.0, 10.5, 4.8, 8.5, 9.2, 6.8, 5.5, 4.8, 5.2, 1.8, -1.2, 0.5, -2.8, -1.5, -2.4, -5.1, -1.8, 3.4, 4.2, 5.0, 4.6, 3.8, 3.5, 3.2, 3.0, 2.8])[:T]
    infl = np.array([42.0, 36.0, 38.0, 45.0, 48.0, 50.0, 52.0, 51.0, 60.0, 72.0, 88.0, 95.0, 108.0, 125.0, 150.0, 210.0, 180.0, 75.0, 48.0, 36.0, 28.0, 24.0, 21.0, 19.5, 18.5, 17.8, 17.2])[:T]
    tcr = np.array([115.0, 112.0, 110.0, 108.0, 106.0, 104.0, 101.0, 98.0, 95.0, 92.0, 89.0, 91.0, 88.0, 86.0, 92.0, 128.0, 112.0, 98.0, 95.0, 94.0, 96.0, 97.5, 98.5, 99.0, 99.5, 100.2, 100.5])[:T]
    tasa = np.array([38.0, 38.0, 38.0, 38.0, 38.0, 38.0, 40.0, 42.0, 47.0, 55.0, 72.0, 75.0, 78.0, 97.0, 118.0, 110.0, 80.0, 45.0, 40.0, 35.0, 31.0, 28.0, 25.0, 23.5, 22.5, 22.0, 21.5])[:T]
    embi = np.array([2800, 2500, 1350, 1400, 1550, 1600, 1650, 1750, 1800, 2100, 2400, 2200, 2300, 2250, 2150, 1900, 1550, 1380, 1150, 880, 760, 710, 680, 660, 640, 625, 615])[:T]
    fisc = np.array([-3.5, -6.2, -4.8, -4.2, -2.5, -2.0, -2.8, -3.1, -1.9, -2.2, -2.4, -2.4, -2.6, -2.9, -2.8, -3.2, 1.8, 1.6, 1.5, 1.5, 1.4, 1.5, 1.3, 1.4, 1.3, 1.3, 1.4])[:T]
    tot = np.linspace(98.0, 102.5, T)
    return pd.DataFrame({
        "trimestre": quarters, "crecimiento_pib_anual": pib, "inflacion_anualizada": infl,
        "tcr_indice": tcr, "tasa_politica_tna": tasa, "riesgo_pais_pb": embi,
        "resultado_primario_pib": fisc, "terminos_intercambio": np.round(tot, 2),
    })


def generate_default_priors_df() -> pd.DataFrame:
    return pd.DataFrame([{
        "estimar": bool(p.estimate_default), "codigo": p.code, "nombre": p.name, "bloque": p.block,
        "distribucion": p.prior_dist, "media_prior": float(p.prior_mean), "std_prior": float(p.prior_std),
        "minimo": float(p.min_val), "maximo": float(p.max_val),
    } for p in PARAMETER_CATALOG])


def save_workspace_state():
    state_payload = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "active_model": st.session_state.get("active_model", list(MODEL_REGISTRY.keys())[0]),
        "params": st.session_state.get("params", {p.code: p.default for p in PARAMETER_CATALOG}),
        "steady_state": st.session_state.get("steady_state", STEADY_STATE_DEFAULTS.copy()),
        "priors_config": st.session_state["df_priors"].to_dict(orient="records") if "df_priors" in st.session_state else generate_default_priors_df().to_dict(orient="records"),
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state_payload, f, indent=2, ensure_ascii=False)
    if "df_hist" in st.session_state:
        st.session_state["df_hist"].to_csv(DATA_FILE, index=False, encoding="utf-8")
    if st.session_state.get("bayes_results") is not None:
        with open(BAYES_FILE, "w", encoding="utf-8") as f:
            json.dump(st.session_state["bayes_results"], f, indent=2, ensure_ascii=False)


def load_workspace_state():
    default_params = {p.code: p.default for p in PARAMETER_CATALOG}
    default_priors_df = generate_default_priors_df()
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            st.session_state["active_model"] = saved.get("active_model", list(MODEL_REGISTRY.keys())[0])
            st.session_state["params"] = {**default_params, **saved.get("params", {})}
            st.session_state["steady_state"] = {**STEADY_STATE_DEFAULTS, **saved.get("steady_state", {})}
            st.session_state["df_priors"] = pd.DataFrame(saved["priors_config"]) if "priors_config" in saved else default_priors_df
        except Exception:
            st.session_state["active_model"], st.session_state["params"], st.session_state["steady_state"], st.session_state["df_priors"] = list(MODEL_REGISTRY.keys())[0], default_params, STEADY_STATE_DEFAULTS.copy(), default_priors_df
    else:
        st.session_state["active_model"], st.session_state["params"], st.session_state["steady_state"], st.session_state["df_priors"] = list(MODEL_REGISTRY.keys())[0], default_params, STEADY_STATE_DEFAULTS.copy(), default_priors_df

    st.session_state["df_hist"] = pd.read_csv(DATA_FILE) if os.path.exists(DATA_FILE) else generate_default_historical_data()
    if os.path.exists(BAYES_FILE):
        try:
            with open(BAYES_FILE, "r", encoding="utf-8") as f:
                st.session_state["bayes_results"] = json.load(f)
        except Exception:
            st.session_state["bayes_results"] = None
    else:
        st.session_state["bayes_results"] = None
    save_workspace_state()


def build_excel_template_bytes() -> Tuple[bytes, str, str]:
    df_h = st.session_state["df_hist"]
    df_p = pd.DataFrame([{"codigo_parametro": p.code, "bloque": p.block, "nombre": p.name, "valor_actual": st.session_state["params"][p.code], "minimo_recomendado": p.min_val, "maximo_recomendado": p.max_val} for p in PARAMETER_CATALOG])
    df_ss = pd.DataFrame([{"codigo_ancla": k, "valor_actual": v} for k, v in st.session_state["steady_state"].items()])
    try:
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df_h.to_excel(writer, sheet_name="Datos_Historicos", index=False)
            df_p.to_excel(writer, sheet_name="Parametros_Modelo", index=False)
            df_ss.to_excel(writer, sheet_name="Valores_Equilibrio", index=False)
            st.session_state["df_priors"].to_excel(writer, sheet_name="Priors_Bayesianos", index=False)
        return output.getvalue(), "plantilla_maestra_dsge_argentina_v2_1.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    except Exception:
        return df_h.to_csv(index=False).encode("utf-8"), "plantilla_datos_historicos_dsge.csv", "text/csv"


if "params" not in st.session_state:
    load_workspace_state()

# ==============================================================================
# PARTE 2 DE 2: BARRA LATERAL, DIAGNÓSTICO Y LAS 7 PESTAÑAS INTERACTIVAS
# (Pegar inmediatamente debajo de la Parte 1 en app_dsge_ar.py)
# ==============================================================================

# ------------------------------------------------------------------------------
# 7. BARRA LATERAL: SELECCIÓN DE MODELO, PRESETS Y GESTIÓN DE ARCHIVOS
# ------------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏛️ PAMPA-DSGE Studio v2.1")
    st.caption("Modelado y Estimación Bayesiana DSGE / QPM para Argentina")

    selected_model_name = st.selectbox(
        "Seleccionar Arquitectura de Modelo:",
        options=list(MODEL_REGISTRY.keys()),
        index=list(MODEL_REGISTRY.keys()).index(st.session_state["active_model"]),
    )
    if selected_model_name != st.session_state["active_model"]:
        st.session_state["active_model"] = selected_model_name
        save_workspace_state()

    active_model: BaseDSGEModel = MODEL_REGISTRY[st.session_state["active_model"]]
    st.info(active_model.description)

    st.divider()
    st.markdown("### ⚡ Regímenes Preconfigurados")
    preset_choice = st.selectbox(
        "Cargar Calibración Rápida:",
        options=["-- Mantener calibración actual --"] + list(REGIME_PRESETS.keys()),
    )
    if st.button("Aplicar Régimen Seleccionado", use_container_width=True):
        if preset_choice in REGIME_PRESETS:
            for k_p, v_p in REGIME_PRESETS[preset_choice].items():
                st.session_state["params"][k_p] = v_p
            save_workspace_state()
            st.toast(f"Régimen '{preset_choice}' aplicado.", icon="✅")
            st.rerun()

    st.divider()
    st.markdown("### 💾 Persistencia Local Automática")
    st.caption(f"Carpeta activa: `./{WORKSPACE_DIR}/`")
    if st.session_state.get("bayes_results") is not None:
        st.caption(f"🧬 Última estimación: `{st.session_state['bayes_results'].get('timestamp', 'Guardada')}`")

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        if st.button("💾 Guardar Todo", use_container_width=True):
            save_workspace_state()
            st.toast("Estado guardado en carpeta local.", icon="💾")
    with col_s2:
        if st.button("🔄 Restaurar Base", use_container_width=True):
            st.session_state["params"] = {p.code: p.default for p in PARAMETER_CATALOG}
            st.session_state["steady_state"] = STEADY_STATE_DEFAULTS.copy()
            st.session_state["df_hist"] = generate_default_historical_data()
            st.session_state["df_priors"] = generate_default_priors_df()
            save_workspace_state()
            st.toast("Valores de fábrica restaurados.", icon="🔄")
            st.rerun()

    with st.expander("📁 Gestor de Escenarios Guardados"):
        snap_name = st.text_input("Nombre del escenario:", placeholder="Ej: Escenario_Base_2027")
        if st.button("Guardar Escenario", use_container_width=True) and snap_name.strip():
            safe_name = "".join(c for c in snap_name if c.isalnum() or c in ("_", "-"))
            snap_path = os.path.join(SNAPSHOTS_DIR, f"{safe_name}.json")
            with open(snap_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "active_model": st.session_state["active_model"],
                        "params": st.session_state["params"],
                        "steady_state": st.session_state["steady_state"],
                    },
                    f,
                    indent=2,
                )
            st.success(f"Escenario `{safe_name}` guardado.")

        saved_snaps = [f for f in os.listdir(SNAPSHOTS_DIR) if f.endswith(".json")]
        if saved_snaps:
            chosen_snap = st.selectbox("Cargar escenario existente:", options=saved_snaps)
            if st.button("Cargar Escenario", use_container_width=True):
                with open(os.path.join(SNAPSHOTS_DIR, chosen_snap), "r", encoding="utf-8") as f:
                    snap_data = json.load(f)
                st.session_state["active_model"] = snap_data.get("active_model", st.session_state["active_model"])
                st.session_state["params"].update(snap_data.get("params", {}))
                st.session_state["steady_state"].update(snap_data.get("steady_state", {}))
                save_workspace_state()
                st.rerun()

# ------------------------------------------------------------------------------
# 8. RESOLUCIÓN EN TIEMPO REAL Y CABECERA DE DIAGNÓSTICO
# ------------------------------------------------------------------------------
solution = active_model.solve(st.session_state["params"])
kalman_res = (
    run_kalman_filter_and_decomposition(
        solution, st.session_state["df_hist"], st.session_state["steady_state"]
    )
    if solution["solved"]
    else None
)

st.title("🏛️ PAMPA-DSGE Studio v2.1: Modelado y Estimación Bayesiana")

top_c1, top_c2, top_c3, top_c4 = st.columns([2.1, 1, 1, 1.1])
with top_c1:
    if solution["bk_code"] == "OK":
        st.markdown(f'<div class="status-badge-ok">✅ {solution["status"]}</div>', unsafe_allow_html=True)
    elif solution["bk_code"] == "WARN":
        st.markdown(f'<div class="status-badge-warn">⚠️ {solution["status"]}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="status-badge-err">🚨 {solution["status"]}</div>', unsafe_allow_html=True)
    ll_curr = kalman_res["log_lik"] if (kalman_res and kalman_res.get("valid")) else np.nan
    max_eig_p = float(np.max(np.abs(np.linalg.eigvals(solution["P"])))) if solution["solved"] else np.nan
    st.caption(
        f"Modelo: **{active_model.name}** | Radio espectral ρ(P): **`{max_eig_p:.3f}`** | Log-Verosimilitud Kalman: **`{ll_curr:.2f}`**"
    )

with top_c2:
    st.metric(
        "Principio de Taylor (φ_π)",
        f"{st.session_state['params']['phi_pi']:.2f}",
        delta="Anclado (>1)" if st.session_state["params"]["phi_pi"] > 1.0 else "Desanclado (≤1)",
        delta_color="normal" if st.session_state["params"]["phi_pi"] > 1.0 else "inverse",
    )
with top_c3:
    st.metric(
        "Pass-Through Cambiario (κ_q)",
        f"{st.session_state['params']['kappa_q']*100:.0f}%",
        delta=f"Inercia: {st.session_state['params']['beta_lag']*100:.0f}%",
        delta_color="off",
    )
with top_c4:
    last_row = st.session_state["df_hist"].iloc[-1]
    st.metric(
        f"Último Dato ({last_row['trimestre']})",
        f"IPC: {last_row['inflacion_anualizada']:.1f}%",
        delta=f"EMBI: {last_row['riesgo_pais_pb']:.0f} pb",
        delta_color="off",
    )

# ------------------------------------------------------------------------------
# 9. PESTAÑAS PRINCIPALES DE NAVEGACIÓN
# ------------------------------------------------------------------------------
tabs = st.tabs([
    "🎛️ 1. Calibración y Datos",
    "🧬 2. Estimación Bayesiana (MAP & MCMC)",
    "⚡ 3. Impulso-Respuesta (IRFs)",
    "📈 4. Proyecciones y Escenarios 2026-2027",
    "🔍 5. Filtro de Kalman e Historia",
    "⚖️ 6. Política Óptima (BCRA)",
    "📘 7. Guía y Ecuaciones",
])

# ==============================================================================
# PESTAÑA 1: CALIBRACIÓN EN CAMPOS + CARGA POR PLANILLA MASIVA
# ==============================================================================
with tabs[0]:
    st.subheader("Configuración de Parámetros y Carga de Datos Macroeconómicos")
    mode_col1, mode_col2 = st.columns([1.15, 1])

    with mode_col1:
        st.markdown("#### 🎛️ Vía 1: Calibración Interactiva por Bloques Económicos")
        blocks = sorted(list(set(p.block for p in PARAMETER_CATALOG)))
        selected_block = st.radio("Selecciona el bloque estructural:", options=blocks, horizontal=True)

        block_params = [p for p in PARAMETER_CATALOG if p.block == selected_block]
        p_cols = st.columns(2)
        param_changed = False

        for idx, p_spec in enumerate(block_params):
            with p_cols[idx % 2]:
                new_val = st.slider(
                    label=f"{p_spec.name} (`{p_spec.code}`)",
                    min_value=float(p_spec.min_val),
                    max_value=float(p_spec.max_val),
                    value=float(st.session_state["params"][p_spec.code]),
                    step=float(p_spec.step),
                    help=p_spec.help_text,
                    key=f"slider_{p_spec.code}",
                )
                if abs(new_val - st.session_state["params"][p_spec.code]) > 1e-6:
                    st.session_state["params"][p_spec.code] = new_val
                    param_changed = True

        with st.expander("🎯 Configurar Anclas de Estado Estacionario / Largo Plazo (Niveles)"):
            ss_cols = st.columns(3)
            ss_labels = {
                "pib_pot_growth": ("Crecimiento PIB Potencial (%)", -2.0, 8.0, 0.1),
                "pi_meta": ("Meta / Tendencia de Inflación (%)", 2.0, 120.0, 0.5),
                "tcr_eq": ("Índice TCR de Equilibrio", 50.0, 200.0, 1.0),
                "r_neutral": ("Tasa Real Neutral Anual (%)", -5.0, 15.0, 0.25),
                "embi_eq": ("Riesgo País de Equilibrio (pb)", 100.0, 2500.0, 25.0),
                "superavit_eq": ("Resultado Primario Estructural (% PIB)", -5.0, 5.0, 0.1),
                "tot_eq": ("Índice Términos de Intercambio Equilibrio", 50.0, 200.0, 1.0),
            }
            for i_s, (k_ss, (lbl_ss, mn_s, mx_s, st_s)) in enumerate(ss_labels.items()):
                with ss_cols[i_s % 3]:
                    nv_ss = st.number_input(
                        lbl_ss, min_value=mn_s, max_value=mx_s,
                        value=float(st.session_state["steady_state"][k_ss]),
                        step=st_s, key=f"ss_input_{k_ss}",
                    )
                    if abs(nv_ss - st.session_state["steady_state"][k_ss]) > 1e-6:
                        st.session_state["steady_state"][k_ss] = nv_ss
                        param_changed = True

        if param_changed:
            save_workspace_state()
            st.rerun()

    with mode_col2:
        st.markdown("#### 📊 Vía 2: Carga Masiva por Planilla Excel / CSV")
        st.markdown(
            """
            <div class="block-card">
            <b>Planilla Maestra Multi-Hoja v2.1:</b><br>
            Incluye <code>Datos_Historicos</code>, <code>Parametros_Modelo</code>, <code>Valores_Equilibrio</code> y <code>Priors_Bayesianos</code>.
            </div>
            """,
            unsafe_allow_html=True,
        )

        tpl_bytes, tpl_filename, tpl_mime = build_excel_template_bytes()
        st.download_button(
            label="📥 Descargar Planilla Maestra v2.1 (.xlsx / .csv)",
            data=tpl_bytes, file_name=tpl_filename, mime=tpl_mime, use_container_width=True,
        )

        uploaded_file = st.file_uploader("Subir Planilla Completada (.xlsx o .csv):", type=["xlsx", "csv"])
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith(".xlsx"):
                    xls = pd.ExcelFile(uploaded_file)
                    if "Datos_Historicos" in xls.sheet_names:
                        st.session_state["df_hist"] = pd.read_excel(xls, "Datos_Historicos")
                    if "Parametros_Modelo" in xls.sheet_names:
                        df_new_p = pd.read_excel(xls, "Parametros_Modelo")
                        for _, r_p in df_new_p.iterrows():
                            code_p = str(r_p["codigo_parametro"]).strip()
                            if code_p in st.session_state["params"]:
                                st.session_state["params"][code_p] = float(r_p["valor_actual"])
                    if "Valores_Equilibrio" in xls.sheet_names:
                        df_new_ss = pd.read_excel(xls, "Valores_Equilibrio")
                        for _, r_s in df_new_ss.iterrows():
                            code_s = str(r_s["codigo_ancla"]).strip()
                            if code_s in st.session_state["steady_state"]:
                                st.session_state["steady_state"][code_s] = float(r_s["valor_actual"])
                    if "Priors_Bayesianos" in xls.sheet_names:
                        st.session_state["df_priors"] = pd.read_excel(xls, "Priors_Bayesianos")
                else:
                    st.session_state["df_hist"] = pd.read_csv(uploaded_file)
                save_workspace_state()
                st.success("✅ Planilla procesada y guardada en carpeta local.")
            except Exception as e:
                st.error(f"Error al procesar la planilla: {str(e)}")

    st.divider()
    st.markdown("#### 📝 Editor Visual Directo de Series Históricas")
    edited_df = st.data_editor(
        st.session_state["df_hist"], num_rows="dynamic", use_container_width=True, key="hist_data_editor"
    )
    if not edited_df.equals(st.session_state["df_hist"]):
        st.session_state["df_hist"] = edited_df.dropna(subset=["trimestre"]).reset_index(drop=True)
        save_workspace_state()
        st.rerun()

# ==============================================================================
# PESTAÑA 2: ESTIMACIÓN BAYESIANA (MODA POSTERIOR MAP & MCMC)
# ==============================================================================
with tabs[1]:
    st.subheader("🧬 Estimación Bayesiana Estructural (Filtro de Kalman + Metropolis-Hastings MCMC)")
    b_col1, b_col2 = st.columns([1.45, 1])

    with b_col1:
        st.markdown("#### 📋 1. Selección de Parámetros y Distribuciones *A Priori*")
        edited_priors = st.data_editor(
            st.session_state["df_priors"],
            column_config={
                "estimar": st.column_config.CheckboxColumn("¿Estimar?", default=True),
                "codigo": st.column_config.TextColumn("Código", disabled=True),
                "nombre": st.column_config.TextColumn("Parámetro", disabled=True),
                "bloque": st.column_config.TextColumn("Bloque", disabled=True),
                "distribucion": st.column_config.SelectboxColumn(
                    "Prior", options=["Beta", "Gamma", "InvGamma", "Normal"], required=True
                ),
                "media_prior": st.column_config.NumberColumn("Media Prior", format="%.3f"),
                "std_prior": st.column_config.NumberColumn("SD Prior", format="%.3f"),
                "minimo": st.column_config.NumberColumn("Mín", format="%.2f"),
                "maximo": st.column_config.NumberColumn("Máx", format="%.2f"),
            },
            hide_index=True, use_container_width=True, height=380, key="priors_table_editor",
        )
        if not edited_priors.equals(st.session_state["df_priors"]):
            st.session_state["df_priors"] = edited_priors
            save_workspace_state()

    with b_col2:
        st.markdown("#### ⚙️ 2. Configuración del Muestreador")
        est_mode = st.radio(
            "Método de Estimación:",
            options=[
                "Completa: Moda Posterior (MAP) + Cadenas MCMC (Metropolis-Hastings)",
                "Rápida: Solo Moda Posterior (MAP) + Aproximación de Laplace",
            ],
        )
        run_mcmc_flag = est_mode.startswith("Completa")

        mc_c1, mc_c2, mc_c3 = st.columns(3)
        with mc_c1:
            n_draws_in = st.number_input("Draws MCMC:", 200, 5000, 800, 200, disabled=not run_mcmc_flag)
        with mc_c2:
            burn_in_in = st.slider("Burn-in (%):", 10, 60, 30, 5, disabled=not run_mcmc_flag)
        with mc_c3:
            jump_scale_in = st.slider("Escala Salto (c):", 0.10, 1.00, 0.35, 0.05, disabled=not run_mcmc_flag)

        active_est_rows = st.session_state["df_priors"][st.session_state["df_priors"]["estimar"] == True]
        st.info(f"📌 Se estimarán **{len(active_est_rows)} parámetros** sobre **{len(st.session_state['df_hist'])} trimestres**.")

        if st.button("🚀 Ejecutar Estimación Bayesiana Ahora", type="primary", use_container_width=True):
            if len(active_est_rows) == 0:
                st.warning("Marca al menos un parámetro en la columna '¿Estimar?'.")
            else:
                est_specs_list = [
                    {
                        "code": str(r["codigo"]), "name": str(r["nombre"]),
                        "prior_dist": str(r["distribucion"]), "prior_mean": float(r["media_prior"]),
                        "prior_std": float(r["std_prior"]), "min_val": float(r["minimo"]), "max_val": float(r["maximo"]),
                    }
                    for _, r in active_est_rows.iterrows()
                ]
                prog_bar = st.progress(0.0)
                stat_txt = st.empty()
                t0 = time.time()
                bayes_out = run_bayesian_map_and_mcmc(
                    est_specs=est_specs_list, base_params=st.session_state["params"],
                    model=active_model, df_hist=st.session_state["df_hist"],
                    ss=st.session_state["steady_state"], n_draws=int(n_draws_in),
                    burn_in_frac=float(burn_in_in) / 100.0, jump_scale=float(jump_scale_in),
                    run_mcmc=run_mcmc_flag, progress_bar=prog_bar, status_text=stat_txt,
                )
                prog_bar.progress(1.0)
                stat_txt.success(f"✅ Estimación lista en {time.time() - t0:.1f} s | MDD Laplace: `{bayes_out['laplace_mdd']:.2f}`")
                st.session_state["bayes_results"] = bayes_out
                save_workspace_state()

    if st.session_state.get("bayes_results") is not None:
        res_b = st.session_state["bayes_results"]
        st.divider()
        bm1, bm2, bm3, bm4 = st.columns(4)
        bm1.metric("Log-Posterior (MAP)", f"{res_b['map_log_post']:.2f}")
        bm2.metric("Log-Verosimilitud (Kalman)", f"{res_b['map_log_lik']:.2f}")
        bm3.metric("Evidencia Marginal (Laplace MDD)", f"{res_b['laplace_mdd']:.2f}")
        bm4.metric("Tasa Aceptación MCMC", f"{res_b['accept_rate']*100:.1f}%")

        ad_c1, ad_c2 = st.columns(2)
        with ad_c1:
            if st.button("🎯 Aplicar MEDIA Posterior al Modelo Activo", use_container_width=True):
                for row_s in res_b["summary"]:
                    st.session_state["params"][row_s["codigo"]] = float(row_s["media_posterior"])
                save_workspace_state()
                st.rerun()
        with ad_c2:
            if st.button("📍 Aplicar MODA Posterior (MAP) al Modelo Activo", use_container_width=True):
                for row_s in res_b["summary"]:
                    st.session_state["params"][row_s["codigo"]] = float(row_s["moda_posterior_map"])
                save_workspace_state()
                st.rerun()

        st.dataframe(pd.DataFrame(res_b["summary"]), use_container_width=True, hide_index=True)

        est_codes_avail = [r["codigo"] for r in res_b["summary"]]
        est_names_map = {r["codigo"]: f"{r['parametro']} ({r['codigo']})" for r in res_b["summary"]}
        selected_p_code = st.selectbox("Inspeccionar Densidad Prior vs. Posterior y Traza MCMC:", options=est_codes_avail, format_func=lambda c: est_names_map[c])
        row_sel = next(r for r in res_b["summary"] if r["codigo"] == selected_p_code)
        p_cat_sel = PARAM_SPEC_MAP.get(selected_p_code)
        draws_vec = np.array(res_b["draws"][selected_p_code], dtype=float)

        fig_diag = make_subplots(rows=1, cols=2, subplot_titles=(f"Prior vs. Posterior ({selected_p_code})", f"Traza Cadena MCMC ({selected_p_code})"))
        min_b = p_cat_sel.min_val if p_cat_sel else float(np.min(draws_vec)) * 0.8
        max_b = p_cat_sel.max_val if p_cat_sel else float(np.max(draws_vec)) * 1.2
        x_pr, y_pr = compute_prior_curve_grid(row_sel["distribucion_prior"], row_sel["media_prior"], row_sel["std_prior"], min_b, max_b)

        fig_diag.add_trace(go.Histogram(x=draws_vec, histnorm="probability density", name="Posterior MCMC", marker_color="rgba(37, 99, 235, 0.35)", nbinsx=25), row=1, col=1)
        if np.std(draws_vec) > 1e-5:
            try:
                kde = gaussian_kde(draws_vec)
                x_kde = np.linspace(np.min(draws_vec), np.max(draws_vec), 140)
                fig_diag.add_trace(go.Scatter(x=x_kde, y=kde(x_kde), mode="lines", name="KDE Posterior", line=dict(color="#1d4ed8", width=3)), row=1, col=1)
            except Exception:
                pass
        fig_diag.add_trace(go.Scatter(x=x_pr, y=y_pr, mode="lines", name=f"Prior ({row_sel['distribucion_prior']})", line=dict(color="#64748b", width=2.5, dash="dash")), row=1, col=1)
        fig_diag.add_vline(x=row_sel["media_posterior"], line_color="#dc2626", line_width=2, row=1, col=1)
        fig_diag.add_trace(go.Scatter(x=np.arange(1, len(draws_vec) + 1), y=draws_vec, mode="lines", name="Traza MCMC", line=dict(color="#2563eb", width=1.2), showlegend=False), row=1, col=2)
        fig_diag.add_hline(y=row_sel["media_posterior"], line_color="#dc2626", line_dash="dash", row=1, col=2)
        fig_diag.update_layout(height=360, template="plotly_white", margin=dict(l=25, r=25, t=50, b=25))
        st.plotly_chart(fig_diag, use_container_width=True)

# ==============================================================================
# PESTAÑA 3: FUNCIONES DE IMPULSO-RESPUESTA (IRFs) Y COMPARACIÓN DE REGÍMENES
# ==============================================================================
with tabs[2]:
    st.subheader("Simulador de Funciones de Impulso-Respuesta (IRFs)")
    irf_c1, irf_c2, irf_c3, irf_c4 = st.columns([1.4, 1, 1, 1.3])
    with irf_c1:
        shock_labels_list = [f"{s[1]} ({s[0]})" for s in STRUCTURAL_SHOCKS]
        chosen_shock_idx = st.selectbox("Seleccionar Shock Estructural:", options=range(len(STRUCTURAL_SHOCKS)), format_func=lambda idx: shock_labels_list[idx])
    with irf_c2:
        default_sig = float(np.sqrt(solution["Sigma_eps"][chosen_shock_idx, chosen_shock_idx]))
        shock_magnitude = st.number_input("Magnitud del Impacto Inicial:", -20.0, 20.0, default_sig, 0.25)
    with irf_c3:
        irf_horizon = st.slider("Horizonte (Trimestres):", 8, 40, 20, 2)
    with irf_c4:
        compare_regime = st.selectbox("Comparar contra Régimen Alternativo:", options=["-- Sin comparación --"] + list(REGIME_PRESETS.keys()))

    irf_base = compute_irf(solution, chosen_shock_idx, shock_magnitude, irf_horizon)
    irf_alt = None
    if compare_regime in REGIME_PRESETS:
        alt_params = {**st.session_state["params"], **REGIME_PRESETS[compare_regime]}
        sol_alt = active_model.solve(alt_params)
        if sol_alt["solved"]:
            irf_alt = compute_irf(sol_alt, chosen_shock_idx, shock_magnitude, irf_horizon)

    fig_irf = make_subplots(rows=2, cols=4, subplot_titles=[v[1] for v in ENDOGENOUS_VARS], vertical_spacing=0.14, horizontal_spacing=0.06)
    t_axis = np.arange(1, irf_horizon + 1)
    for i_v in range(len(ENDOGENOUS_VARS)):
        r_idx, c_idx = (i_v // 4) + 1, (i_v % 4) + 1
        fig_irf.add_trace(go.Scatter(x=t_axis, y=irf_base[:, i_v], mode="lines+markers", name="Calibración Activa", line=dict(color="#2563eb", width=2.8), showlegend=(i_v == 0)), row=r_idx, col=c_idx)
        if irf_alt is not None:
            fig_irf.add_trace(go.Scatter(x=t_axis, y=irf_alt[:, i_v], mode="lines", name=f"Alt: {compare_regime[:20]}", line=dict(color="#dc2626", width=2.2, dash="dash"), showlegend=(i_v == 0)), row=r_idx, col=c_idx)
        fig_irf.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", row=r_idx, col=c_idx)

    fig_irf.update_layout(height=550, template="plotly_white", margin=dict(l=30, r=30, t=60, b=30))
    st.plotly_chart(fig_irf, use_container_width=True)

# ==============================================================================
# PESTAÑA 4: PROYECCIONES, FAN CHARTS Y ESCENARIOS 2026Q4 - 2027
# ==============================================================================
with tabs[3]:
    st.subheader("Proyecciones Multi-Período, Fan Charts y Escenarios hacia Fin de Año y 2027")
    fc_col1, fc_col2, fc_col3 = st.columns([1.2, 1, 1.4])
    with fc_col1:
        view_mode = st.radio("Unidad de Visualización:", options=["Niveles Macroeconómicos Reales", "Brechas respecto al Equilibrio"], horizontal=True)
    with fc_col2:
        fc_horizon = st.slider("Horizonte de Proyección (Trimestres):", 4, 20, 10, 2)
    with fc_col3:
        target_var_idx = st.selectbox("Variable Principal para Fan Chart:", options=range(len(ENDOGENOUS_VARS)), index=1, format_func=lambda i: ENDOGENOUS_VARS[i][1])

    # Selector rápido de Escenarios 2026Q4 - 2027 + Ajuste Manual
    st.markdown("#### 🛠️ Probador de Escenarios de Cierre de Año (`T+1 = 2026Q4`) y Año Próximo (`T+2 = 2027Q1`)")
    scen_choice = st.selectbox(
        "Cargar Escenario Preconfigurado o Personalizar Abajo:",
        options=list(FORECAST_SCENARIOS_2027.keys()),
    )
    preset_shocks = FORECAST_SCENARIOS_2027[scen_choice]

    with st.expander("Ajustar manualmente los Shocks Condicionales de T+1 (2026Q4) y T+2 (2027Q1)", expanded=(scen_choice != list(FORECAST_SCENARIOS_2027.keys())[0])):
        cond_cols = st.columns(6)
        cond_shocks_matrix = np.zeros((fc_horizon, len(STRUCTURAL_SHOCKS)))
        has_conditional = False
        for s_i, s_info in enumerate(STRUCTURAL_SHOCKS):
            s_code = s_info[0]
            def_t1 = float(preset_shocks["t1"].get(s_code, 0.0))
            def_t2 = float(preset_shocks["t2"].get(s_code, 0.0))
            with cond_cols[s_i]:
                val_t1 = st.number_input(f"{s_code} (T+1)", -15.0, 15.0, def_t1, 0.25, help=s_info[1], key=f"c_t1_{s_code}_{scen_choice}")
                val_t2 = st.number_input(f"{s_code} (T+2)", -15.0, 15.0, def_t2, 0.25, key=f"c_t2_{s_code}_{scen_choice}")
                if abs(val_t1) > 1e-6 or abs(val_t2) > 1e-6:
                    has_conditional = True
                    cond_shocks_matrix[0, s_i] = val_t1
                    if fc_horizon > 1:
                        cond_shocks_matrix[1, s_i] = val_t2

    z_last_state = kalman_res["z_filt"][-1, :]
    fc_base = forecast_fanchart(solution, z_last_state, fc_horizon, st.session_state["steady_state"], None)
    fc_cond = forecast_fanchart(solution, z_last_state, fc_horizon, st.session_state["steady_state"], cond_shocks_matrix) if has_conditional else None

    last_q_str = str(st.session_state["df_hist"]["trimestre"].iloc[-1])
    try:
        yr_last, q_last = int(last_q_str[:4]), int(last_q_str[-1])
    except Exception:
        yr_last, q_last = 2026, 3

    future_quarters = []
    cy, cq = yr_last, q_last
    for _ in range(fc_horizon):
        cq += 1
        if cq > 4:
            cq, cy = 1, cy + 1
        future_quarters.append(f"{cy}Q{cq}")

    hist_window = min(14, len(st.session_state["df_hist"]))
    hist_quarters = [str(q) for q in st.session_state["df_hist"]["trimestre"].iloc[-hist_window:].tolist()]
    full_chronological_axis = hist_quarters + future_quarters

    level_col_map = {
        0: "crecimiento_pib_anual", 1: "inflacion_anualizada", 2: "tcr_indice",
        3: "tasa_politica_tna", 4: None, 5: "riesgo_pais_pb",
        6: "resultado_primario_pib", 7: "terminos_intercambio",
    }
    level_row_names = [
        "Crecimiento PIB Anual (%)", "Inflación Trimestral Anualizada (%)",
        "Índice Tipo de Cambio Real (Equilibrio=100)", "Tasa de Política Monetaria (% TNA)",
        "Tasa de Interés Real Ex-Ante (%)", "Prima de Riesgo Soberano EMBI (pb)",
        "Resultado Fiscal Primario (% PIB, +=Superávit)", "Términos de Intercambio (Índice)",
    ]

    if view_mode == "Niveles Macroeconómicos Reales":
        col_name = level_col_map[target_var_idx]
        hist_series = (
            st.session_state["df_hist"][col_name].iloc[-hist_window:].values
            if col_name is not None
            else kalman_res["z_filt"][-hist_window:, target_var_idx] + st.session_state["steady_state"]["r_neutral"]
        )
        proj_mean, proj_std = fc_base["mean_levels"][:, target_var_idx], fc_base["std_levels"][:, target_var_idx]
        cond_mean = fc_cond["mean_levels"][:, target_var_idx] if fc_cond else None
        table_row_labels = level_row_names
    else:
        hist_series = kalman_res["z_filt"][-hist_window:, target_var_idx]
        proj_mean, proj_std = fc_base["mean_gaps"][:, target_var_idx], fc_base["std_gaps"][:, target_var_idx]
        cond_mean = fc_cond["mean_gaps"][:, target_var_idx] if fc_cond else None
        table_row_labels = [v[1] for v in ENDOGENOUS_VARS]

    x_proj_connected = [hist_quarters[-1]] + future_quarters
    y_mean_connected = np.concatenate([[hist_series[-1]], proj_mean])
    y_std_connected = np.concatenate([[0.0], proj_std])

    fig_fan = go.Figure()

    # 1) Trazar primero la Serie Histórica para fijar el inicio cronológico a la izquierda
    fig_fan.add_trace(
        go.Scatter(
            x=hist_quarters, y=hist_series, mode="lines+markers",
            name="Dato Histórico Observado", line=dict(color="#0f172a", width=3),
        )
    )

    # 2) Bandas de confianza Fan Chart (90%, 75%, 50%)
    for z_mult, fill_col, b_label in [
        (1.645, "rgba(37, 99, 235, 0.14)", "IC 90%"),
        (1.150, "rgba(37, 99, 235, 0.24)", "IC 75%"),
        (0.674, "rgba(37, 99, 235, 0.36)", "IC 50%"),
    ]:
        upper = y_mean_connected + z_mult * y_std_connected
        lower = y_mean_connected - z_mult * y_std_connected
        fig_fan.add_trace(
            go.Scatter(
                x=x_proj_connected + x_proj_connected[::-1],
                y=np.concatenate([upper, lower[::-1]]),
                fill="toself", fillcolor=fill_col, line=dict(color="rgba(255,255,255,0)"),
                name=b_label, hoverinfo="skip",
            )
        )

    # 3) Proyección Central Base
    fig_fan.add_trace(
        go.Scatter(
            x=x_proj_connected, y=y_mean_connected, mode="lines+markers",
            name="Proyección Base (Piloto Automático)", line=dict(color="#2563eb", width=3),
        )
    )

    # 4) Proyección Condicional Reprocesada
    if cond_mean is not None:
        fig_fan.add_trace(
            go.Scatter(
                x=x_proj_connected, y=np.concatenate([[hist_series[-1]], cond_mean]),
                mode="lines+markers", name=f"Escenario Activo ({scen_choice[:28]})",
                line=dict(color="#dc2626", width=3, dash="dash"),
            )
        )

    fig_fan.update_layout(
        height=460,
        title=f"Fan Chart de Proyección: {table_row_labels[target_var_idx]} ({view_mode})",
        template="plotly_white",
        xaxis=dict(categoryorder="array", categoryarray=full_chronological_axis),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_fan, use_container_width=True)

    st.markdown("#### 📋 Cuadro Resumen de Proyecciones Trimestrales")
    mat_to_show = (
        (fc_cond["mean_levels"] if fc_cond is not None else fc_base["mean_levels"])
        if view_mode == "Niveles Macroeconómicos Reales"
        else (fc_cond["mean_gaps"] if fc_cond is not None else fc_base["mean_gaps"])
    )
    df_proj_table = pd.DataFrame(np.round(mat_to_show, 2), index=future_quarters, columns=table_row_labels)
    st.dataframe(df_proj_table.T, use_container_width=True)

# --------------------------------------------------------------------------
# MÓDULO DE BACKTESTING HISTÓRICO (CORREGIDO PARA EJES CATEGÓRICOS PLOTLY)
# (Pegar al final del bloque 'with tabs[3]:' con 4 espacios de sangría)
# --------------------------------------------------------------------------
    st.divider()
    with st.expander("🎯 Backtesting Histórico (Testear Capacidad Predictiva Hacia Atrás)", expanded=True):
        st.caption(
            "Oculta los últimos trimestres de la base, ejecuta el Filtro de Kalman solo hasta la fecha de corte "
            "y compara lo que el modelo habría proyectado a ciegas contra los datos reales observados."
        )
        df_full = st.session_state["df_hist"]
        n_total = len(df_full)

        if n_total >= 12:
            bt_c1, bt_c2 = st.columns([1.2, 1])
            with bt_c1:
                n_holdout = st.slider(
                    "Trimestres históricos a ocultar para el testeo (Holdout H):",
                    min_value=2,
                    max_value=min(10, n_total - 8),
                    value=min(6, n_total - 8),
                    step=1,
                )
            cutoff_idx = n_total - n_holdout
            cutoff_q = str(df_full["trimestre"].iloc[cutoff_idx - 1])
            with bt_c2:
                st.info(
                    f"📅 **Corte de entrenamiento:** `{cutoff_q}` ({cutoff_idx} trim.)\n\n"
                    f"🔎 **Período evaluado a ciegas:** `{df_full['trimestre'].iloc[cutoff_idx]}` a `{df_full['trimestre'].iloc[-1]}` ({n_holdout} trim.)"
                )

            # 1) Filtrar estado solo con datos hasta cutoff_idx (sin ver el futuro)
            df_train = df_full.iloc[:cutoff_idx].reset_index(drop=True)
            df_test = df_full.iloc[cutoff_idx:].reset_index(drop=True)
            kf_train = run_kalman_filter_and_decomposition(solution, df_train, st.session_state["steady_state"])
            fc_bt = forecast_fanchart(solution, kf_train["z_filt"][-1, :], n_holdout, st.session_state["steady_state"], None)

            # 2) Calcular métricas RMSE, MAE y U de Theil para todas las variables observadas
            bt_metrics = []
            for v_idx, col_key in level_col_map.items():
                if col_key is not None:
                    actual_v = df_test[col_key].values.astype(float)
                    pred_v = fc_bt["mean_levels"][:, v_idx].astype(float)
                    rw_v = float(df_train[col_key].iloc[-1])

                    rmse_dsge = float(np.sqrt(np.mean((actual_v - pred_v) ** 2)))
                    rmse_rw = float(np.sqrt(np.mean((actual_v - rw_v) ** 2)))
                    mae_dsge = float(np.mean(np.abs(actual_v - pred_v)))
                    u_theil = rmse_dsge / rmse_rw if rmse_rw > 1e-6 else np.nan

                    bt_metrics.append({
                        "Variable": level_row_names[v_idx],
                        "RMSE Modelo DSGE": round(rmse_dsge, 2),
                        "RMSE Caminata Aleatoria": round(rmse_rw, 2),
                        "MAE (Error Absoluto Medio)": round(mae_dsge, 2),
                        "U de Theil (< 1 gana DSGE)": round(u_theil, 3),
                        "Diagnóstico": "✅ Supera al Random Walk" if u_theil < 1.0 else "⚠️ Ajustar Anclas/Priors",
                    })

            # 3) Gráfico comparativo: Realidad Observada vs Proyección Backtest desde la fecha de corte
            col_bt_plot = level_col_map[target_var_idx]
            if col_bt_plot is not None:
                q_all_str = [str(q) for q in df_full["trimestre"].tolist()]
                q_bt_conn = [cutoff_q] + [str(q) for q in df_test["trimestre"].tolist()]
                val_last_train = float(df_train[col_bt_plot].iloc[-1])
                bt_mean_conn = np.concatenate([[val_last_train], fc_bt["mean_levels"][:, target_var_idx]])
                bt_std_conn = np.concatenate([[0.0], fc_bt["std_levels"][:, target_var_idx]])

                fig_bt = go.Figure()
                # Serie completa primero para fijar el eje cronológico
                fig_bt.add_trace(go.Scatter(
                    x=q_all_str, y=df_full[col_bt_plot].values,
                    mode="lines+markers", name="Dato Real Observado (Historia Completa)",
                    line=dict(color="#0f172a", width=3),
                ))
                fig_bt.add_trace(go.Scatter(
                    x=q_bt_conn + q_bt_conn[::-1],
                    y=np.concatenate([bt_mean_conn + 1.645 * bt_std_conn, (bt_mean_conn - 1.645 * bt_std_conn)[::-1]]),
                    fill="toself", fillcolor="rgba(220, 38, 38, 0.15)",
                    line=dict(color="rgba(255,255,255,0)"), name="Banda Backtest 90%",
                ))
                fig_bt.add_trace(go.Scatter(
                    x=q_bt_conn, y=bt_mean_conn,
                    mode="lines+markers", name=f"Proyección a Ciegas desde {cutoff_q}",
                    line=dict(color="#dc2626", width=3, dash="dash"),
                ))
                # Línea vertical compatible con ejes de texto en Plotly 5+
                fig_bt.add_shape(
                    type="line", x0=cutoff_q, x1=cutoff_q, y0=0, y1=1, yref="paper",
                    line=dict(color="#64748b", width=2, dash="dot"),
                )
                fig_bt.add_annotation(
                    x=cutoff_q, y=1.02, yref="paper", text=f"Corte: {cutoff_q}",
                    showarrow=False, font=dict(color="#475569", size=12),
                )
                fig_bt.update_layout(
                    height=380,
                    title=f"Backtesting Fuera de Muestra: {level_row_names[target_var_idx]} (Corte en {cutoff_q})",
                    template="plotly_white",
                    xaxis=dict(categoryorder="array", categoryarray=q_all_str),
                )
                st.plotly_chart(fig_bt, use_container_width=True)

            st.dataframe(pd.DataFrame(bt_metrics), use_container_width=True, hide_index=True)


# ==============================================================================
# PESTAÑA 5: FILTRO DE KALMAN Y DESCOMPOSICIÓN HISTÓRICA DE SHOCKS
# ==============================================================================
with tabs[4]:
    st.subheader("Filtro de Kalman y Descomposición Histórica de Shocks Estructurales")
    hd_var_idx = st.selectbox("Seleccionar Variable:", options=range(len(ENDOGENOUS_VARS)), index=1, format_func=lambda i: ENDOGENOUS_VARS[i][1])
    quarters_all = [str(q) for q in st.session_state["df_hist"]["trimestre"].tolist()]
    decomp_matrix = kalman_res["hist_decomp"][:, hd_var_idx, :]
    total_filtered = kalman_res["z_filt"][:, hd_var_idx]

    palette = ["#2563eb", "#dc2626", "#f59e0b", "#10b981", "#8b5cf6", "#ec4899"]
    fig_hd = go.Figure()
    for j_s, s_info in enumerate(STRUCTURAL_SHOCKS):
        fig_hd.add_trace(go.Bar(x=quarters_all, y=decomp_matrix[:, j_s], name=s_info[1], marker_color=palette[j_s % len(palette)]))
    fig_hd.add_trace(go.Bar(x=quarters_all, y=decomp_matrix[:, len(STRUCTURAL_SHOCKS)], name="Condición Inicial / Inercia", marker_color="#cbd5e1"))
    fig_hd.add_trace(go.Scatter(x=quarters_all, y=total_filtered, mode="lines+markers", name="Brecha Total Filtrada", line=dict(color="#0f172a", width=3)))
    fig_hd.update_layout(barmode="relative", height=480, template="plotly_white", xaxis=dict(categoryorder="array", categoryarray=quarters_all))
    st.plotly_chart(fig_hd, use_container_width=True)

# ==============================================================================
# PESTAÑA 6: LABORATORIO DE POLÍTICA ÓPTIMA Y DIAGNÓSTICO ESPECTRAL
# ==============================================================================
with tabs[5]:
    st.subheader("Laboratorio de Política Monetaria Óptima y Estabilidad Espectral")
    lab_c1, lab_c2 = st.columns([1.1, 1.2])
    with lab_c1:
        eig_P_vals = np.linalg.eigvals(solution["P"])
        theta = np.linspace(0, 2 * np.pi, 200)
        fig_eig = go.Figure()
        fig_eig.add_trace(go.Scatter(x=np.cos(theta), y=np.sin(theta), mode="lines", name="Círculo Unitario (|λ|=1)", line=dict(color="#64748b", dash="dash")))
        fig_eig.add_trace(go.Scatter(x=np.real(eig_P_vals), y=np.imag(eig_P_vals), mode="markers", name="Autovalores de Transición P", marker=dict(size=11, color="#16a34a", line=dict(width=1, color="#0f172a"))))
        fig_eig.update_layout(height=400, title="Autovalores de la Matriz de Transición P (Todos Dentro del Círculo Unitario)", template="plotly_white", xaxis=dict(scaleanchor="y", scaleratio=1))
        st.plotly_chart(fig_eig, use_container_width=True)

    with lab_c2:
        w_cols = st.columns(4)
        w_pi = w_cols[0].number_input("Peso Inflación (ω_π)", 0.1, 5.0, 1.5, 0.1)
        w_y = w_cols[1].number_input("Peso Producto (ω_y)", 0.1, 5.0, 1.0, 0.1)
        w_q = w_cols[2].number_input("Peso TCR (ω_q)", 0.0, 5.0, 0.4, 0.1)
        w_i = w_cols[3].number_input("Peso Tasa (ω_i)", 0.0, 5.0, 0.3, 0.1)

        phi_grid = np.linspace(1.05, 2.80, 25)
        loss_list = []
        base_p = st.session_state["params"].copy()
        for phi_val in phi_grid:
            base_p["phi_pi"] = float(phi_val)
            s_g = active_model.solve(base_p)
            if s_g["solved"] and not np.isnan(s_g["Sigma_z"][0, 0]):
                loss_list.append(w_pi * float(s_g["Sigma_z"][1, 1]) + w_y * float(s_g["Sigma_z"][0, 0]) + w_q * float(s_g["Sigma_z"][2, 2]) + w_i * float(s_g["Sigma_z"][3, 3]))
            else:
                loss_list.append(np.nan)

        opt_phi_pi = phi_grid[int(np.nanargmin(loss_list))]
        fig_loss = go.Figure()
        fig_loss.add_trace(go.Scatter(x=phi_grid, y=loss_list, mode="lines+markers", name="Pérdida Social", line=dict(color="#2563eb", width=3)))
        fig_loss.add_vline(x=opt_phi_pi, line_dash="dash", line_color="#16a34a", annotation_text=f"Óptimo φ_π = {opt_phi_pi:.2f}")
        fig_loss.update_layout(height=330, title="Pérdida Social del BCRA según Reacción a la Inflación (φ_π)", template="plotly_white")
        st.plotly_chart(fig_loss, use_container_width=True)

# ==============================================================================
# PESTAÑA 7: GUÍA INTUITIVA Y ECUACIONES DEL MODELO
# ==============================================================================
with tabs[6]:
    st.subheader("📘 Especificación Estructural e Inferencia Bayesiana")
    st.latex(r"\log p(\theta \mid Y^T) = \log \mathcal{L}_{\text{Kalman}}(Y^T \mid \theta) + \sum_{j=1}^d \log p(\theta_j) - \log \mathcal{M}(Y^T)")
    st.latex(r"\text{1. Curva IS Abierta: } \hat{y}_t = \alpha_{y,\text{lead}}\mathbb{E}_t[\hat{y}_{t+1}] + \alpha_{y,\text{lag}}\hat{y}_{t-1} - \alpha_r \hat{r}_t + \alpha_q \hat{q}_t + \alpha_{\text{fisc}}\hat{g}_t + \alpha_{\text{ext}}\hat{tot}_t + \varepsilon^y_t")
    st.latex(r"\text{2. Curva de Phillips Híbrida: } \pi_t = \beta_{\text{lead}}\mathbb{E}_t[\pi_{t+1}] + \beta_{\text{lag}}\pi_{t-1} + \kappa_y \hat{y}_t + \kappa_q \left(\hat{q}_t - 0.5\hat{q}_{t-1}\right) + \varepsilon^\pi_t")
    st.latex(r"\text{3. UIP con Riesgo Soberano: } \hat{q}_t = 0.97\left[\gamma_{q,\text{lead}}\mathbb{E}_t[\hat{q}_{t+1}] + (1-\gamma_{q,\text{lead}})\hat{q}_{t-1}\right] - \gamma_{r,\text{diff}}\left(\hat{r}_t - \hat{\xi}_t\right) + \varepsilon^q_t")
    st.latex(r"\text{4. Regla Monetaria BCRA: } \hat{i}_t = \rho_i \hat{i}_{t-1} + (1-\rho_i)\left(\phi_\pi \mathbb{E}_t[\pi_{t+1}] + \phi_y \hat{y}_t + \phi_q \hat{q}_t\right) + \varepsilon^i_t")
