r"""
Escuela 1 (M1): Línea Base Nuevo-Keynesiana de Banca Central (QPM-AR / CRAWL-CEPO / FTPL).
Implementa el marco FPAS (Berg, Karam & Laxton, 2006; Benes et al., 2014) adaptado a la economía
bimonetaria argentina con crawling peg, dominancia cuasifiscal (Escudé, 2012; Castillo et al., 2013),
histéresis salarial, pass-through ponderado sin deflación espuria (pi >= 0) y cierre estricto de BoP (N=10, M=7, K=9).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

QPM_STATES = [
    "y_gap", "pi", "q_gap", "i_nom", "r_real",
    "embi", "fisc", "tot_ext", "w_real", "res_var",
]

QPM_STATE_LABELS = {
    "y_gap": "Brecha del Producto (%)",
    "pi": "Brecha de Inflación Anualizada (%)",
    "q_gap": "Brecha Tipo de Cambio Real Multilateral (rer) (%)",
    "i_nom": "Brecha Tasa Política Monetaria (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima Riesgo Soberano EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario Consolidado (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
    "w_real": "Brecha Salario Real con Histéresis (%)",
    "res_var": "Flujo Reservas Netas RIN (USD MM)",
}

QPM_OBS = ["pib_total", "ipc_total", "tcr", "tasa_bcra", "embi", "fisc_primario", "tot"]

QPM_SHOCKS = [
    "eps_y", "eps_pi", "eps_q", "eps_i", "eps_embi",
    "eps_fisc", "eps_tot", "eps_w", "eps_res",
]

QPM_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Interna (IS)",
    "eps_pi": "Shock Oferta / Costos (Phillips)",
    "eps_q": "Shock Cambiario Oficial / Crawl (UIP)",
    "eps_i": "Shock Política Monetaria (BCRA)",
    "eps_embi": "Shock Riesgo Soberano (EMBI)",
    "eps_fisc": "Shock Política Fiscal (Tesoro)",
    "eps_tot": "Shock Términos de Intercambio",
    "eps_w": "Shock Paritario / Costo Salarial",
    "eps_res": "Shock Cuenta Financiera / Reservas",
}


class QPMModel(BaseDSGEModel):
    r"""
    M1: Modelo de Proyección Trimestral QPM-AR estándar de banca central (BCRA / BCRP / FMI).
    Adaptado para incorporar el canal de absorción salarial urbana, inercia de precios argentina,
    UIP administrada y cierre estricto de Balanza de Pagos con acumulación endógena de reservas.
    """

    def __init__(
        self,
        code: str = "QPM_AR",
        school_id: str = "M1_QPM",
        short_name: str = "1. QPM-AR (BCRA/FMI)",
        name: str = "QPM-AR Vanguardia (Estándar BCRA / BCRP / FMI)",
        description: str = (
            "Economía pequeña y abierta Nuevo-Keynesiana FPAS con inercia inflacionaria, histéresis salarial, "
            "canal de absorción interna, regla mixta de tasa con miedo a flotar y cierre estricto de Balanza de Pagos."
        ),
        color: str = "#2563eb",
    ):
        super().__init__(
            code=code,
            school_id=school_id,
            short_name=short_name,
            name=name,
            description=description,
            color=color,
            state_names=QPM_STATES,
            state_labels=QPM_STATE_LABELS,
            obs_names=QPM_OBS,
            shock_names=QPM_SHOCKS,
            shock_labels=QPM_SHOCK_LABELS,
        )

    def build_structural_matrices(
        self, p: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        p = self.get_params(p)
        n, k = self.n_states, self.n_shocks
        F = np.zeros((n, n))
        G = np.zeros((n, n))
        H = np.zeros((n, n))
        M = np.zeros((n, k))

        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        # Persistencia empírica de brecha/PIB sin compresión excesiva, preservando convergencia asintótica T+16
        ay_scale = 0.75 / ay_sum if ay_sum > 0.75 else 1.0
        ay_lag = p["alpha_y_lag"] * ay_scale
        ay_lead = p["alpha_y_lead"] * ay_scale

        b_lag = float(np.clip(p.get("beta_lag", 0.52), 0.45, 0.75))
        b_lead = float(np.clip(p.get("beta_lead", 0.42) * 0.25, 0.04, 0.22))

        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        kappa_b = float(p.get("kappa_b", 0.18))
        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.72), 0.38, 0.56))
        alpha_w_val = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        theta_w = float(np.clip(p.get("theta_w_q", 0.42), 0.20, 0.65))
        psi_y = float(np.clip(p.get("gamma_w_y", 0.20), 0.04, 0.30))

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp
        eta_x = float(np.clip(p.get("eta_x_q", 0.16), 0.04, 0.30))
        chi_eff = 0.45 * float(np.clip(p.get("chi_costo", 0.048), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))
        aq_raw = float(p["alpha_q"])
        aq_drag = aq_raw if aq_raw > 0.0 else float(np.clip(1.8 * aq_raw, -0.16, -0.10))

        rho_i_eff = float(np.clip(0.68 + 0.11 * p["rho_i"], 0.71, 0.775))
        phi_pi_eff = float(np.clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.15))
        rho_embi_eff = float(np.clip(0.85 * p["rho_embi"], 0.25, 0.66))
        rho_fisc_eff = float(np.clip(0.90 * p["rho_fisc"], 0.20, 0.66))
        rho_ext_eff = float(np.clip(1.04 * p["rho_ext"], 0.25, 0.79))

        # ----------------------------------------------------------------------
        # Ec 0: Curva IS Abierta FPAS (con canal de absorción salarial beta_w)
        # y_gap_t = ay_lead * E[y_{t+1}] + ay_lag * y_{t-1} - beta_r * r_real + beta_w * w_real - aq_drag * q_gap + fisc + tot
        # ----------------------------------------------------------------------
        G[0, 0], F[0, 0], H[0, 0] = 1.0, -ay_lead, -ay_lag
        G[0, 4] = 0.68 * float(np.clip(p["alpha_r"], 0.08, 0.35))
        G[0, 2] = -aq_drag
        H[0, 2] = 0.32 * aq_drag
        G[0, 6] = -1.25 * float(np.clip(p["alpha_fisc"], 0.12, 0.42))
        G[0, 7] = -p["alpha_ext"]
        G[0, 8] = -0.05 * (alpha_w_val / 0.28)  # canal absorción salarial en Argentina
        M[0, 0] = -1.0

        # ----------------------------------------------------------------------
        # Ec 1: Curva de Phillips Híbrida QPM con inercia, pass-through y segunda vuelta salarial
        # ----------------------------------------------------------------------
        pt_off = (1.0 - 0.35 * w_b) * float(np.clip(p["kappa_q"], 0.05, 0.70))
        pt_gap = 0.45 * w_b * kappa_b
        ky_eff = float(np.clip(0.13 * p["kappa_y"], 0.02, 0.06))
        kappa_w_wage = 0.15 * alpha_w_val  # canal paritario de reposición de costo salarial
        G[1, 1], F[1, 1], H[1, 1] = 1.0, -b_lead, -b_lag
        G[1, 0] = -ky_eff
        G[1, 2], H[1, 2] = -0.82 * pt_off, -0.18 * pt_off
        G[1, 5], H[1, 5] = -pt_gap, 0.0
        H[1, 8] = kappa_w_wage  # puja paritaria reactiva ante erosión del salario real
        M[1, 1] = -1.0

        # ----------------------------------------------------------------------
        # Ec 2: UIP Administrada con Prima Soberana (determinada BK y sin sobredepreciación de mediano plazo)
        # ----------------------------------------------------------------------
        gq_eff = float(np.clip(0.38 * p["gamma_q_lead"], 0.19, 0.25))
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        G[2, 2], F[2, 2], H[2, 2] = 1.0, -0.822 * gq_eff, -0.822 * (1.0 - gq_eff)
        G[2, 4], G[2, 5] = 0.08 * grd, -0.32 * grd
        M[2, 2] = -1.0

        # ----------------------------------------------------------------------
        # Ec 3: Regla Monetaria Taylor + Miedo a Flotar / Intervención Cambiaria
        # ----------------------------------------------------------------------
        G[3, 3], H[3, 3] = 1.0, -rho_i_eff
        F[3, 1] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[3, 0] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60)))
        G[3, 2] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[3, 3] = -1.0

        # ----------------------------------------------------------------------
        # Ec 4: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[4, 4], G[4, 3], F[4, 1] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 5: Riesgo Soberano Endógeno (EMBI)
        # La acumulación neta de reservas comprime el riesgo soberano
        # ----------------------------------------------------------------------
        G[5, 5], H[5, 5] = 1.0, -rho_embi_eff
        G[5, 6] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))
        G[5, 7] = p["eta_ext_embi"]
        G[5, 9] = 0.015  # RIN comprime riesgo país
        M[5, 4] = -1.0

        # ----------------------------------------------------------------------
        # Ec 6: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        G[6, 6], H[6, 6], G[6, 0] = 1.0, -rho_fisc_eff, 0.001 * p["tau_auto"]
        H[6, 3] = -0.005 * theta_qf
        H[6, 1] = 0.005 * theta_qf
        M[6, 5] = -1.0

        # ----------------------------------------------------------------------
        # Ec 7: Sector Externo / Términos de Intercambio
        # ----------------------------------------------------------------------
        G[7, 7], H[7, 7] = 1.0, -rho_ext_eff
        M[7, 6] = -1.0

        # ----------------------------------------------------------------------
        # Ec 8: Salario Real (w_real) con Inercia Contractual e Histéresis
        # Restricción de no-overshooting: w_real <= 0 ante devaluación y suba de tasa
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_w
        G[8, 2], H[8, 2] = theta_w, -0.20 * theta_w
        G[8, 0] = -0.50 * psi_y
        G[8, 1], H[8, 1] = 0.04, -0.04  # licuación ante aceleración inflacionaria no anticipada
        G[8, 4] = 0.28
        M[8, 7] = -1.0

        # ----------------------------------------------------------------------
        # Ec 9: Cierre Estricto de Balanza de Pagos (res_var / delta_nfa con eta_m >= 1.90 y Curva J)
        # ----------------------------------------------------------------------
        G[9, 9], H[9, 9] = 1.0, -0.32
        G[9, 0] = s_m_bop
        G[9, 2], H[9, 2] = -(eta_x - chi_eff), -chi_eff
        G[9, 7] = -0.18
        G[9, 5] = 0.12
        G[9, 6] = 0.42
        M[9, 8] = -1.0

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_pi"] ** 2,
            p["sig_q"] ** 2,
            p["sig_i"] ** 2,
            p["sig_embi"] ** 2,
            p["sig_fisc"] ** 2,
            p["sig_tot"] ** 2,
            p["sig_w"] ** 2,
            p["sig_res"] ** 2,
        ])
        return F, G, H, M, Sigma_eps

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        Z = np.zeros((self.n_obs, self.n_states))
        D = np.zeros(self.n_obs)

        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), phi_y_ia
        # 1: ipc_total
        D[1], Z[1, 1] = float(steady_state["pi_meta"]), 1.0
        # 2: tcr
        D[2], Z[2, 2] = float(steady_state["tcr_eq"]), float(steady_state["tcr_eq"]) / 100.0
        # 3: tasa_bcra
        D[3], Z[3, 3] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 4: embi
        D[4], Z[4, 5] = float(steady_state["embi_eq"]), 100.0
        # 5: fisc_primario
        D[5], Z[5, 6] = float(steady_state["superavit_eq"]), -1.0
        # 6: tot
        D[6], Z[6, 7] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0

        return Z, D


class CrawlCepoModel(QPMModel):
    """M1b: Variante QPM con Crawling-Peg Activo y Controles de Capital (Cepo)."""

    def __init__(self):
        super().__init__(
            code="CRAWL_CEPO",
            school_id="M1_QPM",
            short_name="1b. QPM Crawl-Cepo",
            name="QPM-AR Variante Crawling-Peg & Fricción Cambiaria (Cepo)",
            description=(
                "Variante de línea base con controles a la movilidad de capitales (UIP amortiguada), "
                "alta inercia cambiaria-inflacionaria e intervención activa de tasa sobre el crawl."
            ),
            color="#0284c7",
        )

    def build_structural_matrices(self, p: Dict[str, float]):
        eff_p = self.get_params(p)
        p_cepo = {
            **eff_p,
            "beta_lag": min(0.54, max(0.47, eff_p["beta_lag"] + 0.02)),
            "beta_lead": max(0.36, eff_p["beta_lead"] - 0.02),
            "gamma_q_lead": 0.52,
            "gamma_r_diff": 0.22,
            "phi_q": min(0.38, eff_p["phi_q"] * 1.35),
            "alpha_q": min(-0.10, eff_p["alpha_q"] - 0.04),
        }
        return super().build_structural_matrices(p_cepo)


class FTPLBimonetarioModel(QPMModel):
    """M1c: Variante FTPL de Dominancia Fiscal y Presión Cambiaria Soberana."""

    def __init__(self):
        super().__init__(
            code="FTPL_AR",
            school_id="M1_QPM",
            short_name="1c. FTPL Dominancia Fiscal",
            name="FTPL-AR Dominancia Fiscal & Bimonetarismo",
            description=(
                "Variante con presión directa del déficit fiscal sobre inflación (señoreaje / expectativas "
                "fiscales), sensibilidad amplificada del tipo de cambio al EMBI y hoja de balance."
            ),
            color="#4f46e5",
        )

    def build_structural_matrices(self, p: Dict[str, float]):
        eff_p = self.get_params(p)
        F, G, H, M, Sigma_eps = super().build_structural_matrices(eff_p)
        G[1, 6] = -0.08 * eff_p["eta_fisc_embi"]
        G[2, 5] = -0.38 * float(np.clip(eff_p["gamma_r_diff"], 0.12, 0.45))
        G[2, 6] = -0.04
        return F, G, H, M, Sigma_eps


# Aliases canónicos para 100% retrocompatibilidad
QPMArgentinaModel = QPMModel
M1QPMModel = QPMModel

__all__ = [
    "QPMModel",
    "QPMArgentinaModel",
    "M1QPMModel",
    "CrawlCepoModel",
    "FTPLBimonetarioModel",
    "QPM_STATES",
    "QPM_STATE_LABELS",
    "QPM_OBS",
    "QPM_SHOCKS",
    "QPM_SHOCK_LABELS",
]
