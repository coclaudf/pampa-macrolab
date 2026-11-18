r"""
Escuela 3B (M3-MS): TANK-2S — Two-Agent New Keynesian Multisectorial (VAB Argentina)
Desdobla la actividad en Sector No Transable (78% VAB, gobernado por salario real HtM,
tasa real con rezagos hump-shaped y política fiscal) y Sector Transable Agro/Energía/Minería
(22% VAB, gobernado por TdI, TCR y oferta sectorial), preservando Calvo-Galí-Gertler,
histéresis salarial, Balanza de Pagos con Curva J y tendencia endógena opcional (g_pot).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_MS_STATES = [
    "y_dom", "w_real", "brecha", "pi", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
    "y_prim", "g_pot",
]
TANK_MS_STATE_LABELS = {
    "y_dom": "Brecha Producto No Transable (78% VAB, %)",
    "w_real": "Brecha de Salario Real con Histéresis (%)",
    "brecha": "Brecha Financiera CCL vs Oficial (pp)",
    "pi": "Brecha Inflación Total (%)",
    "q_gap": "Brecha TCR Oficial (%)",
    "res_var": "Flujo de Reservas Netas RIN (USD MM)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
    "y_prim": "Brecha Producto Transable Agro/Energía/Minería (22% VAB, %)",
    "g_pot": "Tendencia Potencial Endógena (Histéresis %)",
}
TANK_MS_OBS = [
    "pib_total", "salario_real", "brecha_ccl", "ipc_total", "tcr",
    "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
    "pib_agro_min", "pib_no_transable",
]
TANK_MS_SHOCKS = [
    "eps_y", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot", "eps_agro",
]
TANK_MS_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Interna No Transable (%)",
    "eps_w": "Shock Salarial Paritario / Costo Laboral (%)",
    "eps_b": "Shock Brecha Cambiaria CCL (pp)",
    "eps_pi": "Shock Costos / Puja Inflacionaria (pp)",
    "eps_q": "Shock Cambiario / Devaluación Oficial (%)",
    "eps_res": "Shock Cuenta Financiera / Reservas (USD MM)",
    "eps_i": "Shock Tasa Política Monetaria BCRA (pp)",
    "eps_embi": "Shock Prima Riesgo Soberano EMBI (100 pb)",
    "eps_fisc": "Shock Impulso Fiscal Primario (% PIB)",
    "eps_tot": "Shock Términos de Intercambio (%)",
    "eps_agro": "Shock Oferta Agro / Energía / Minería (%)",
}


class TANKMultisectorArgentinaModel(BaseDSGEModel):
    def __init__(self):
        super().__init__(
            code="TANK_MS",
            school_id="M3_TANK_MS",
            short_name="3B. TANK-2S (VAB Transable + No Transable)",
            name="TANK-2S Multisectorial (VAB No Transable HtM + Transable Agro/Energía/Minería)",
            description=(
                "Extiende TANK-AR desdoblando el PIB mediante los datos del VAB en No Transable (78%, "
                "atado a salarios reales Hand-to-Mouth, tasa real y fiscal) y Transable (22%, atado a TdI, TCR y oferta)."
            ),
            color="#0f766e",
            state_names=TANK_MS_STATES,
            state_labels=TANK_MS_STATE_LABELS,
            obs_names=TANK_MS_OBS,
            shock_names=TANK_MS_SHOCKS,
            shock_labels=TANK_MS_SHOCK_LABELS,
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

        # ----------------------------------------------------------------------
        # Parámetros microfundamentados Calvo (1983) - Galí & Gertler (1999)
        # ----------------------------------------------------------------------
        theta_calvo = float(np.clip(p.get("theta_calvo", 0.45), 0.30, 0.65))
        omega_index = float(np.clip(p.get("omega_index", 0.55), 0.40, 0.75))
        beta_disc = float(np.clip(p.get("beta_disc", 0.98), 0.90, 0.99))

        den_cg = theta_calvo + omega_index * (1.0 - theta_calvo * (1.0 - beta_disc))
        gamma_b_raw = omega_index / den_cg
        gamma_f_raw = (beta_disc * theta_calvo) / den_cg
        kappa_mc = ((1.0 - theta_calvo) * (1.0 - omega_index) * (1.0 - beta_disc * theta_calvo)) / den_cg

        gamma_b = float(np.clip(0.44 + 0.48 * (gamma_b_raw - 0.45) + 0.06 * (p.get("beta_lag", 0.52) - 0.52), 0.43, 0.70))
        gamma_f = float(np.clip(0.24 * gamma_f_raw * (p.get("beta_lead", 0.42) / 0.42), 0.04, 0.22))

        alpha_imp = float(p.get("alpha_imp", 0.40))
        alpha_w = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        gamma_costo = float(np.clip(0.65 * p.get("kappa_q", 0.26), 0.10, 0.65))

        kappa_y = float(np.clip(0.11 * p.get("kappa_y", 0.22), 0.018, 0.060))
        kappa_w = 0.04 * kappa_mc * alpha_w
        kappa_e = kappa_mc * alpha_imp + gamma_costo

        # ----------------------------------------------------------------------
        # Parámetros TANK, Multisectoriales, BoP y Política
        # ----------------------------------------------------------------------
        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.40))
        lam = float(np.clip(p.get("lambda_htm", 0.45), 0.35, 0.55))
        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.70), 0.38, 0.56))
        phi_e = float(np.clip(p.get("theta_w_q", 0.45), 0.30, 0.65))
        phi_y = float(np.clip(p.get("gamma_w_y", 0.20), 0.04, 0.28))
        rho_b = float(np.clip(p.get("rho_b", 0.62), 0.30, 0.68))
        beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
        ccl_scale = beta_ccl / 0.75

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp
        theta_x = float(np.clip(p.get("eta_x_q", 0.14), 0.04, 0.28))
        chi_j = 0.45 * float(np.clip(p.get("chi_costo", p.get("chi_j_bop", 0.048)), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))
        aq_drag = float(np.clip(1.6 * p["alpha_q"], -0.15, 0.15))

        rho_i_eff = float(np.clip(0.68 + 0.11 * p["rho_i"], 0.71, 0.775))
        phi_pi_eff = float(np.clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.06))
        rho_embi_eff = float(np.clip(0.85 * p["rho_embi"], 0.25, 0.66))
        rho_fisc_eff = float(np.clip(0.90 * p["rho_fisc"], 0.20, 0.66))
        rho_ext_eff = float(np.clip(1.08 * p["rho_ext"], 0.25, 0.82))

        # ----------------------------------------------------------------------
        # Ec 0: Curva IS No Transable (y_dom, 78% del VAB)
        # Gobernada por salario real HtM, tasa real (hump-shaped), fiscal y hoja de balance.
        # No recibe empuje directo de TdI ni del boom agro/minero.
        # ----------------------------------------------------------------------
        ay_lead_t = float(np.clip(0.70 * (1.0 - lam) * p["alpha_y_lead"], 0.06, 0.18))
        ay_lag_t = float(np.clip(0.88 * p["alpha_y_lag"] + 0.16 * lam, 0.40, 0.60))
        G[0, 0] = 1.0
        F[0, 0] = -ay_lead_t
        H[0, 0] = -ay_lag_t
        hump_share = float(np.clip(p.get("hump_lag_share", 0.45), 0.0, 0.85))
        w_is_coef = 0.24 * lam * (alpha_w / 0.28)
        r_is_coef = 0.72 * float(np.clip(p["alpha_r"], 0.08, 0.35))
        G[0, 1] = -(1.0 - hump_share) * w_is_coef
        H[0, 1] = -hump_share * w_is_coef
        G[0, 7] = (1.0 - hump_share) * r_is_coef
        H[0, 7] = hump_share * r_is_coef
        G[0, 2] = 0.01 * (1.0 - lam)
        G[0, 4] = -aq_drag
        H[0, 4] = 0.32 * aq_drag - 0.70 * theta_x  # t=0 hoja de balance (aq_drag); t-1 competitividad/sustitución importadora
        G[0, 9] = -(1.0 + 0.45 * lam) * float(np.clip(p["alpha_fisc"], 0.12, 0.40))
        M[0, 0] = -1.0  # eps_y (demanda interna no transable)

        # ----------------------------------------------------------------------
        # Ec 1: Salario Real (w_real) con Inercia Contractual e Histéresis
        # Responde a la demanda laboral agregada ((1-omega)*y_dom + omega*y_prim)
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -rho_w
        G[1, 4] = phi_e
        H[1, 4] = -0.24 * phi_e
        G[1, 0] = -0.45 * phi_y * (1.0 - omega)
        G[1, 11] = -0.45 * phi_y * omega
        G[1, 7] = 0.32
        G[1, 3], H[1, 3] = 0.04, -0.04
        M[1, 1] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ec 2: Brecha Financiera CCL vs Oficial
        # ----------------------------------------------------------------------
        G[2, 2] = 1.0
        H[2, 2] = -0.68 * rho_b
        F[2, 2] = -0.10
        G[2, 7] = 0.48 * ccl_scale
        G[2, 8] = -0.65 * ccl_scale
        G[2, 4] = 0.14 * ccl_scale
        G[2, 9] = -0.22 * ccl_scale
        M[2, 2] = -1.0  # eps_b

        # ----------------------------------------------------------------------
        # Ec 3: Curva de Phillips Híbrida Calvo - Galí & Gertler
        # ----------------------------------------------------------------------
        kb_scale = float(np.clip(p.get("kappa_b", 0.18) / 0.18, 0.2, 2.5))
        G[3, 3] = 1.0
        F[3, 3] = -gamma_f
        H[3, 3] = -gamma_b
        G[3, 0] = -kappa_y * (1.0 - omega)
        G[3, 11] = -kappa_y * omega
        G[3, 1] = -kappa_w
        H[3, 1] = 0.08 * alpha_w
        G[3, 4] = -1.00 * kappa_e
        H[3, 4] = 0.35 * kappa_e
        G[3, 2] = -0.014 * kb_scale
        M[3, 3] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 4: UIP Oficial Administrada
        # ----------------------------------------------------------------------
        gq_eff = float(np.clip(0.38 * p["gamma_q_lead"], 0.19, 0.25))
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        G[4, 4] = 1.0
        F[4, 4] = -0.842 * gq_eff
        H[4, 4] = -0.842 * (1.0 - gq_eff)
        G[4, 7] = 0.08 * grd
        G[4, 8] = -0.32 * grd
        G[4, 2] = -0.004
        M[4, 4] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 5: Sector Externo, Balanza Comercial y Cierre BoP con Curva J
        # ----------------------------------------------------------------------
        G[5, 5] = 1.0
        H[5, 5] = -0.32
        G[5, 0] = s_m_bop * (1.0 - omega)
        G[5, 11] = s_m_bop * omega - 0.12
        G[5, 4] = chi_j
        H[5, 4] = -(chi_j + theta_x)
        G[5, 1] = 0.04
        G[5, 10] = -0.18
        G[5, 8] = 0.12
        G[5, 9] = 0.42
        M[5, 5] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA
        # ----------------------------------------------------------------------
        G[6, 6], H[6, 6] = 1.0, -rho_i_eff
        F[6, 3] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[6, 0] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60))) * (1.0 - omega)
        G[6, 11] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60))) * omega
        G[6, 4] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[6, 6] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 7: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 8: Prima de Riesgo Soberano EMBI
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_embi_eff
        G[8, 9] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))
        G[8, 10] = p["eta_ext_embi"]
        G[8, 5] = 0.015
        M[8, 7] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        G[9, 9], H[9, 9] = 1.0, -rho_fisc_eff
        G[9, 0] = 0.001 * p["tau_auto"] * (1.0 - omega)
        G[9, 11] = 0.001 * p["tau_auto"] * omega
        H[9, 6] = -0.005 * theta_qf
        H[9, 3] = 0.005 * theta_qf
        M[9, 8] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_ext_eff
        M[10, 9] = -1.0  # eps_tot

        # ----------------------------------------------------------------------
        # Ec 11: Sector Transable Agro / Energía / Minería (y_prim, 22% VAB)
        # ----------------------------------------------------------------------
        rho_prim = 0.65
        theta_tot_prim = float(np.clip(p.get("theta_tot_prim", 0.35), 0.10, 0.65))
        G[11, 11] = 1.0
        H[11, 11] = -rho_prim
        G[11, 10] = -theta_tot_prim
        H[11, 4] = -0.12  # estímulo exportador rezagado del TCR real
        M[11, 10] = -1.0  # eps_agro

        # ----------------------------------------------------------------------
        # Ec 12: Tendencia Potencial Endógena / Histéresis (g_pot)
        # ----------------------------------------------------------------------
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5
        rho_g = float(np.clip(p.get("rho_g_pot", 0.86), 0.55, 0.89))
        eta_scar = float(np.clip(p.get("eta_scarring", 0.25), 0.0, 0.45))
        G[12, 12] = 1.0
        if endog_on:
            H[12, 12] = -rho_g
            H[12, 0] = -eta_scar
            M[12, 0] = -0.25 * eta_scar
        else:
            H[12, 12] = -0.50

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_w"] ** 2,
            p["sig_b"] ** 2,
            p["sig_pi"] ** 2,
            p["sig_q"] ** 2,
            p["sig_res"] ** 2,
            p["sig_i"] ** 2,
            p["sig_embi"] ** 2,
            p["sig_fisc"] ** 2,
            p["sig_tot"] ** 2,
            p.get("sig_agro", 2.8) ** 2,
        ])
        return F, G, H, M, Sigma_eps

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        Z = np.zeros((self.n_obs, self.n_states))
        D = np.zeros(self.n_obs)

        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.40))
        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5

        # 0: pib_total = pib_pot + phi_y_ia * ((1 - omega)*y_dom + omega*y_prim) + g_pot
        D[0] = float(steady_state["pib_pot_growth"])
        Z[0, 0] = phi_y_ia * (1.0 - omega)
        Z[0, 11] = phi_y_ia * omega
        if endog_on:
            Z[0, 12] = 1.0
        # 1: salario_real
        D[1], Z[1, 1] = float(steady_state["salario_real_eq"]), 1.0
        # 2: brecha_ccl
        D[2], Z[2, 2] = float(steady_state["brecha_eq"]), 1.0
        # 3: ipc_total
        D[3], Z[3, 3] = float(steady_state["pi_meta"]), 1.0
        # 4: tcr
        D[4], Z[4, 4] = float(steady_state["tcr_eq"]), float(steady_state["tcr_eq"]) / 100.0
        # 5: reservas_netas_var
        D[5], Z[5, 5] = float(steady_state["reservas_var_eq"]), 1.0
        # 6: tasa_bcra
        D[6], Z[6, 6] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 7: embi
        D[7], Z[7, 8] = float(steady_state["embi_eq"]), 100.0
        # 8: fisc_primario
        D[8], Z[8, 9] = float(steady_state["superavit_eq"]), -1.0
        # 9: tot
        D[9], Z[9, 10] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0
        # 10: pib_agro_min (VAB Transable)
        D[10], Z[10, 11] = float(steady_state.get("pib_prim_pot", 3.6)), phi_y_ia
        if endog_on:
            Z[10, 12] = 1.0
        # 11: pib_no_transable (VAB No Transable)
        D[11], Z[11, 0] = float(steady_state.get("pib_dom_pot", 1.8)), phi_y_ia
        if endog_on:
            Z[11, 12] = 1.0

        return Z, D


M3TANKMultisectorModel = TANKMultisectorArgentinaModel
