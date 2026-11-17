r"""
Escuela 3 (M3): TANK-AR — Two-Agent New Keynesian con Trabajadores Hand-to-Mouth,
Microfundamentos Calvo (1983) - Galí & Gertler (1999), Histéresis Contractual Salarial
y Balanza de Pagos con Curva J (N=11, M=10, K=10).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_STATES = [
    "y_gap", "w_real", "brecha", "pi", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext", "g_pot",
]
TANK_STATE_LABELS = {
    "y_gap": "Brecha del Producto Agregado (%)",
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
    "g_pot": "Tendencia Potencial Endógena (Histéresis %)",
}
TANK_OBS = [
    "pib_total", "salario_real", "brecha_ccl", "ipc_total", "tcr",
    "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
]
TANK_SHOCKS = [
    "eps_y", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot",
]
TANK_SHOCK_LABELS = {
    "eps_y": "Shock Consumo Ricardiano / Inversión",
    "eps_w": "Shock Paritaria / Salario Real",
    "eps_b": "Shock Dolarización / Brecha CCL",
    "eps_pi": "Shock Oferta / Márgenes Precios",
    "eps_q": "Shock Cambiario Oficial UIP",
    "eps_res": "Shock Cuenta Financiera / Reservas",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo Soberano EMBI",
    "eps_fisc": "Shock Transferencias / Fiscal",
    "eps_tot": "Shock Términos de Intercambio",
}


class TANKArgentinaModel(BaseDSGEModel):
    """
    M3: Two-Agent New Keynesian con Hogares Hand-to-Mouth (45%),
    Curva de Phillips Híbrida Calvo (1983) - Galí & Gertler (1999) con Insumos Importados,
    Histéresis Salarial y Sector Externo con Curva J.
    """

    def __init__(self):
        super().__init__(
            code="TANK_AR",
            school_id="M3_TANK",
            short_name="3. TANK-AR (Hand-to-Mouth)",
            name="TANK-AR (Agentes Hand-to-Mouth, Histéresis Salarial y Devaluación Contractiva)",
            description=(
                "Combina hogares Ricardianos que optimizan vía Euler y trabajadores Hand-to-Mouth (45%) "
                "con curva de Phillips Calvo-Galí-Gertler, costo de reposición importado y Curva J en reservas."
            ),
            color="#d97706",
            state_names=TANK_STATES,
            state_labels=TANK_STATE_LABELS,
            obs_names=TANK_OBS,
            shock_names=TANK_SHOCKS,
            shock_labels=TANK_SHOCK_LABELS,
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

        # Damping racional de expectativas para determinancia estricta Blanchard-Kahn (rho < 0.85)
        gamma_b = float(np.clip(0.44 + 0.48 * (gamma_b_raw - 0.45) + 0.06 * (p.get("beta_lag", 0.52) - 0.52), 0.43, 0.70))
        gamma_f = float(np.clip(0.24 * gamma_f_raw * (p.get("beta_lead", 0.42) / 0.42), 0.04, 0.22))

        # Costo marginal real en economía bimonetaria con insumos importados:
        # mc_t = alpha_w * w_real_t + alpha_imp * delta_e_t + alpha_y * y_gap_t
        alpha_imp = float(p.get("alpha_imp", 0.40))
        alpha_w = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        gamma_costo = float(np.clip(0.65 * p.get("kappa_q", 0.26), 0.10, 0.65))

        kappa_y = float(np.clip(0.11 * p.get("kappa_y", 0.22), 0.018, 0.060))
        kappa_w = 0.04 * kappa_mc * alpha_w
        kappa_e = kappa_mc * alpha_imp + gamma_costo

        # ----------------------------------------------------------------------
        # Parámetros TANK, Salarios, Balanza de Pagos y Política
        # ----------------------------------------------------------------------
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
        # Ec 0: Curva IS Agregada TANK: (1-lambda)*Euler_Ricardiano + lambda*Consumo_HtM(w_t)
        # y_gap_t = (1-lambda)*c_ric_t + lambda*c_h2m_t + g_t + tb_t
        # Al devaluar, la caída de w_real destruye c_h2m, contrayendo el PIB (Díaz-Alejandro)
        # ----------------------------------------------------------------------
        ay_lead_t = float(np.clip(0.70 * (1.0 - lam) * p["alpha_y_lead"], 0.06, 0.18))
        ay_lag_t = float(np.clip(0.88 * p["alpha_y_lag"] + 0.16 * lam, 0.40, 0.60))
        G[0, 0] = 1.0
        F[0, 0] = -ay_lead_t
        H[0, 0] = -ay_lag_t
        hump_share = float(np.clip(p.get("hump_lag_share", 0.45), 0.0, 0.85))
        w_is_coef = 0.20 * lam * (alpha_w / 0.28)
        r_is_coef = 0.68 * float(np.clip(p["alpha_r"], 0.08, 0.35))
        G[0, 1] = -(1.0 - hump_share) * w_is_coef               # ingreso laboral HtM contemporáneo
        H[0, 1] = -hump_share * w_is_coef                       # ingreso laboral HtM rezagado (t-1)
        G[0, 7] = (1.0 - hump_share) * r_is_coef                # costo de crédito contemporáneo
        H[0, 7] = hump_share * r_is_coef                        # rezago de tasa real (hump-shaped t-1)
        G[0, 2] = 0.01 * (1.0 - lam)                          # incertidumbre de brecha frena gasto Ricardiano
        G[0, 4] = -aq_drag                                    # efecto hoja de balance en impacto
        H[0, 4] = 0.32 * aq_drag
        G[0, 9] = -(1.0 + 0.45 * lam) * float(np.clip(p["alpha_fisc"], 0.12, 0.40))  # multiplicador fiscal HtM
        G[0, 10] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # ----------------------------------------------------------------------
        # Ec 1: Salario Real (w_real) con Inercia Contractual e Histéresis
        # w_real_t = rho_w * w_real_{t-1} - phi_e * delta_e_t + phi_y * y_gap_t
        # Caída en t=1..2 y recuperación estrictamente monótona hacia 0 (w_real <= 0)
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -rho_w
        G[1, 4] = phi_e                                       # licuación salarial inmediata ante salto cambiario
        H[1, 4] = -0.24 * phi_e                               # recomposición paritaria rezagada escalonada
        G[1, 0] = -0.45 * phi_y                               # respuesta gradual a demanda laboral
        G[1, 7] = 0.32                                        # contracción de horas e ingreso informal ante tasa real
        G[1, 3], H[1, 3] = 0.04, -0.04                        # erosión del salario real ante aceleración inflacionaria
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
        # Ec 3: Curva de Phillips Híbrida Calvo (1983) - Galí & Gertler (1999)
        # pi_t = gamma_b * pi_{t-1} + gamma_f * E_t[pi_{t+1}] + kappa_mc * mc_t + gamma_costo * delta_e_t
        # CONDICIÓN DE NO-DEFLACIÓN: costos de reposición importados e inercia superan a la brecha recesiva
        # pi_t >= 0 en FX convergiendo monótonamente hacia 0; pi_t <= 0 ante suba de tasa
        # ----------------------------------------------------------------------
        kb_scale = float(np.clip(p.get("kappa_b", 0.18) / 0.18, 0.2, 2.5))
        G[3, 3] = 1.0
        F[3, 3] = -gamma_f
        H[3, 3] = -gamma_b
        G[3, 0] = -kappa_y                                    # brecha del producto
        G[3, 1] = -kappa_w                                    # costos laborales salariales
        H[3, 1] = 0.08 * alpha_w                              # puja paritaria reactiva ante erosión del salario real
        G[3, 4] = -1.00 * kappa_e                             # pass-through oficial + insumos importados
        H[3, 4] = 0.35 * kappa_e                              # disipación monótona sin sobrepaso en t=2 ni signo inverso
        G[3, 2] = -0.014 * kb_scale                           # filtración de precios desde la brecha CCL
        H[3, 2] = 0.0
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
        # tb_t = theta_x * rer_{t-1} - eta_m * y_gap_t - chi_j * delta_e_t
        # delta_rin_t = tb_t + flujo_financiero_t
        # ----------------------------------------------------------------------
        G[5, 5] = 1.0
        H[5, 5] = -0.32
        G[5, 0] = s_m_bop                                     # compresión de importaciones con elasticidad >= 1.90
        G[5, 4] = chi_j                                       # efecto valuación adverso en impacto (Curva J)
        H[5, 4] = -(chi_j + theta_x)                          # respuesta comercial exportadora rezagada
        G[5, 1] = 0.04                                        # demanda importadora vinculada a masa salarial
        G[5, 10] = -0.18                                      # términos de intercambio
        G[5, 8] = 0.12                                        # drenaje por riesgo país
        G[5, 9] = 0.42                                        # filtración externa del déficit fiscal
        M[5, 5] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA
        # ----------------------------------------------------------------------
        G[6, 6], H[6, 6] = 1.0, -rho_i_eff
        F[6, 3] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[6, 0] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60)))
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
        G[8, 5] = 0.015                                       # acumulación de RIN comprime prima soberana
        M[8, 7] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -rho_fisc_eff, 0.001 * p["tau_auto"]
        H[9, 6] = -0.005 * theta_qf
        H[9, 3] = 0.005 * theta_qf
        M[9, 8] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_ext_eff
        M[10, 9] = -1.0  # eps_tot

        # ----------------------------------------------------------------------
        # Ec 11: Tendencia Potencial Endógena / Histéresis (Aguiar-Gopinath / Scarring)
        # g_pot_t = rho_g * g_pot_{t-1} + eta_scarring * y_gap_{t-1}
        # Cuando endog_trend_active <= 0.5 queda desacoplado (comportamiento estándar).
        # ----------------------------------------------------------------------
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5
        rho_g = float(np.clip(p.get("rho_g_pot", 0.86), 0.55, 0.89))
        eta_scar = float(np.clip(p.get("eta_scarring", 0.25), 0.0, 0.45))
        G[11, 11] = 1.0
        if endog_on:
            H[11, 11] = -rho_g
            H[11, 0] = -eta_scar
            M[11, 0] = -0.25 * eta_scar
        else:
            H[11, 11] = -0.50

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
        ])
        return F, G, H, M, Sigma_eps

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        Z = np.zeros((self.n_obs, self.n_states))
        D = np.zeros(self.n_obs)

        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5
        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), phi_y_ia
        if endog_on:
            Z[0, 11] = 1.0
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

        return Z, D


# Alias canónico formal
M3TANKModel = TANKArgentinaModel
