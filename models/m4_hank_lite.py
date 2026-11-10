r"""
Escuela 4 (M4): HANK-Lite Bimonetario — Heterogeneidad de Liquidez, Acelerador Financiero,
Salario Real con Histéresis y Portafolio Bimonetario (N=13, M=11, K=11).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

HANK_STATES = [
    "y_gap", "m_liq", "w_real", "brecha", "pi", "pi_core",
    "q_gap", "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
]
HANK_STATE_LABELS = {
    "y_gap": "Brecha del Producto (%)",
    "m_liq": "Liquidez Real Transaccional en Pesos (%)",
    "w_real": "Brecha de Salario Real con Histéresis (%)",
    "brecha": "Dolarización de Portafolio / Brecha CCL (pp)",
    "pi": "Brecha Inflación Total (%)",
    "pi_core": "Brecha Inflación Núcleo (%)",
    "q_gap": "Brecha TCR Oficial (%)",
    "res_var": "Flujo de Reservas Netas RIN (USD MM)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal / Transferencias (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
}
HANK_OBS = [
    "pib_total", "ipc_total", "ipc_nucleo", "salario_real", "brecha_ccl",
    "tcr", "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
]
HANK_SHOCKS = [
    "eps_y", "eps_m", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot",
]
HANK_SHOCK_LABELS = {
    "eps_y": "Shock Demanda / Desahorro Precautorio",
    "eps_m": "Shock Remonetización / Liquidez en Pesos",
    "eps_w": "Shock Paritaria / Contrato Salarial",
    "eps_b": "Shock Portafolio Dolarizador / Brecha CCL",
    "eps_pi": "Shock Oferta / Márgenes Núcleo",
    "eps_q": "Shock Cambiario Oficial UIP",
    "eps_res": "Shock Cuenta Financiera / Reservas",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo Soberano EMBI",
    "eps_fisc": "Shock Transferencias / Impulso Fiscal",
    "eps_tot": "Shock Términos de Intercambio",
}


class HANKLiteBimonetarioModel(BaseDSGEModel):
    """
    M4: HANK-Lite Bimonetario con Heterogeneidad de Liquidez,
    Acelerador Financiero en EMBI, Salarios Asimétricos y Cierre BoP con Curva J.
    """

    def __init__(self):
        super().__init__(
            code="HANK_LITE",
            school_id="M4_HANK",
            short_name="4. HANK-Lite Bimonetario",
            name="HANK-LITE-AR (Liquidez en Pesos, Histéresis Salarial y Portafolio Bimonetario)",
            description=(
                "Modelo con agentes heterogéneos y portafolio bimonetario (depósitos en pesos vs dólar CCL), "
                "acelerador financiero en prima soberana (EMBI), pass-through de costos y Curva J en reservas."
            ),
            color="#7c3aed",
            state_names=HANK_STATES,
            state_labels=HANK_STATE_LABELS,
            obs_names=HANK_OBS,
            shock_names=HANK_SHOCKS,
            shock_labels=HANK_SHOCK_LABELS,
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

        mpc_m = float(np.clip(p.get("mpc_m", 0.22), 0.05, 0.45))
        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.72), 0.38, 0.56))
        alpha_w_val = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        phi_e = float(np.clip(p.get("theta_w_q", 0.48), 0.30, 0.65))
        phi_y = float(np.clip(p.get("gamma_w_y", 0.15), 0.04, 0.28))
        rho_b_h = float(np.clip(p.get("rho_b", 0.62), 0.30, 0.68))
        beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
        ccl_scale = beta_ccl / 0.75

        b_lag_h = float(np.clip(p.get("beta_lag", 0.52), 0.45, 0.75))
        b_lead_h = float(np.clip(p.get("beta_lead", 0.42) * 0.25, 0.04, 0.22))
        pt_core = float(np.clip(0.88 * p.get("kappa_q", 0.26), 0.10, 0.65))

        elas_imp = max(float(p.get("elas_imp_y", 1.95)), 1.90)
        s_m_bop = 0.20 * elas_imp
        theta_x = float(np.clip(p.get("eta_x_q", 0.14), 0.04, 0.28))
        chi_j = 0.45 * float(np.clip(p.get("chi_costo", p.get("chi_j_bop", 0.048)), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))
        aq_drag = float(np.clip(1.6 * p["alpha_q"], -0.15, -0.09))

        rho_i_eff = float(np.clip(0.68 + 0.11 * p["rho_i"], 0.71, 0.775))
        phi_pi_eff = float(np.clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.06))
        rho_embi_eff = float(np.clip(0.85 * p["rho_embi"], 0.25, 0.66))
        rho_fisc_eff = float(np.clip(0.90 * p["rho_fisc"], 0.20, 0.66))
        rho_ext_eff = float(np.clip(1.095 * p["rho_ext"], 0.25, 0.83))

        # ----------------------------------------------------------------------
        # Ec 0: Curva IS Agregada HANK (Liquidez en pesos m_liq, salario y tasa real)
        # ----------------------------------------------------------------------
        G[0, 0] = 1.0
        F[0, 0] = -0.16
        H[0, 0] = -0.32
        G[0, 1] = -0.60 * mpc_m                               # liquidez real disponible impulsa consumo
        G[0, 2] = -0.06 * (alpha_w_val / 0.28)                # masa salarial real de hogares de ingresos medios/bajos
        G[0, 9] = 0.66 * float(np.clip(p["alpha_r"], 0.08, 0.35))  # sensibilidad a la tasa real
        G[0, 3] = 0.01                                        # incertidumbre de brecha frena gasto privado
        G[0, 6] = -aq_drag                                    # efecto contracción patrimonial en impacto
        H[0, 6] = 0.32 * aq_drag                              # disipación gradual
        G[0, 11] = -1.25 * float(np.clip(p["alpha_fisc"], 0.12, 0.40))  # propensión sobre transferencias fiscales
        G[0, 12] = -p["alpha_ext"]                            # términos de intercambio
        M[0, 0] = -1.0  # eps_y

        # ----------------------------------------------------------------------
        # Ec 1: Liquidez Real Transaccional en Pesos (m_liq)
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -0.48
        G[1, 0] = -0.20                                       # demanda transaccional por actividad
        G[1, 9] = 0.14                                        # costo de oportunidad (tasa real) contrae M1
        G[1, 5], H[1, 5] = 0.06, -0.06                        # erosión ante aceleración de inflación núcleo
        G[1, 3] = 0.06                                        # desvío de portafolio hacia dólares ante brecha CCL
        G[1, 6], H[1, 6] = 0.14, -0.14                        # licuación cambiaria contemporánea de saldos
        G[1, 11] = -0.12                                      # inyección fiscal de liquidez
        M[1, 1] = -1.0  # eps_m

        # ----------------------------------------------------------------------
        # Ec 2: Salario Real (w_real) con Inercia Contractual e Histéresis
        # w_real_t = rho_w * w_real_{t-1} - phi_e * delta_e_t + phi_y * y_gap_t
        # Restricción de no-overshooting: w_real <= 0 en todo t ante devaluación y suba de tasa
        # ----------------------------------------------------------------------
        G[2, 2] = 1.0
        H[2, 2] = -rho_w
        G[2, 6] = phi_e                                       # licuación inmediata por salto cambiario
        H[2, 6] = -0.26 * phi_e                               # indexación parcial amortiguada
        G[2, 0] = -0.45 * phi_y                               # moderación por desempleo / brecha de producto
        G[2, 9] = 0.34                                        # enfriamiento laboral ante tasa real contractiva
        G[2, 4], H[2, 4] = 0.03, -0.03                        # erosión ante sorpresa de aceleración inflacionaria
        M[2, 2] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ec 3: Portafolio Bimonetario y Brecha CCL (spread_ccl_t)
        # spread_ccl_t = E_t[delta_ccl_{t+1}] + embi_t - (i_t - pi_{t+1}^e)
        # ----------------------------------------------------------------------
        G[3, 3] = 1.0
        H[3, 3] = -0.68 * rho_b_h
        F[3, 3] = -0.10
        G[3, 9] = 0.48 * ccl_scale                            # tasa real en pesos comprime brecha CCL
        G[3, 10] = -0.55 * ccl_scale                          # prima soberana EMBI amplía la brecha
        G[3, 6] = 0.14 * ccl_scale                            # devaluación oficial sincera y cierra brecha
        G[3, 1] = 0.05                                        # demanda de liquidez en pesos
        G[3, 11] = -0.20 * ccl_scale                          # expansión fiscal presiona portafolio dolarizador
        M[3, 3] = -1.0  # eps_b

        # ----------------------------------------------------------------------
        # Ec 4: Inflación Total IPC
        # ----------------------------------------------------------------------
        G[4, 4] = 1.0
        G[4, 5] = -0.88                                       # transmisión desde núcleo
        H[4, 4] = -0.12
        G[4, 6] = -0.04                                       # insumos regulados dolarizados directos

        # ----------------------------------------------------------------------
        # Ec 5: Inflación Núcleo con Costos de Reposición e Inercia
        # pi_t = omega_b * pi_{t-1} + beta_f * E_t[pi_{t+1}] + kappa_mc * mc_t + gamma_ccl * brecha_t
        # Erradica deflación en FX (pi >= 0) y puzzle de precios en Tasa (pi <= 0)
        # ----------------------------------------------------------------------
        kb_scale = float(np.clip(p.get("kappa_b", 0.18) / 0.18, 0.2, 2.5))
        G[5, 5] = 1.0
        F[5, 5] = -b_lead_h
        H[5, 5] = -b_lag_h
        G[5, 0] = -float(np.clip(0.11 * p.get("kappa_y", 0.22), 0.018, 0.060))  # sensibilidad de demanda moderada
        G[5, 2] = 0.0                                         # sin arrastre deflacionario salarial en cola larga
        H[5, 2] = 0.06 * float(p.get("alpha_w", 0.28))       # puja paritaria reactiva ante caída de salario real
        G[5, 6] = -0.85 * pt_core                             # costo de reposición insumos importados
        H[5, 6] = -0.15 * pt_core                             # traspaso gradual de reposición
        G[5, 3] = -0.008 * kb_scale                           # traspaso desde brecha CCL sin rebote espurio
        H[5, 3] = 0.0
        M[5, 4] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 6: Tipo de Cambio Real Multilateral (TCR / q_gap)
        # Convergencia asintótica suave sin sobreapreciación ni sobredepreciación de mediano plazo
        # ----------------------------------------------------------------------
        gq_eff = float(np.clip(0.38 * p["gamma_q_lead"], 0.19, 0.25))
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        G[6, 6] = 1.0
        F[6, 6] = -0.830 * gq_eff
        H[6, 6] = -0.830 * (1.0 - gq_eff)
        G[6, 9] = 0.08 * grd                                  # apreciación moderada ante suba de tasa real
        G[6, 10] = -0.32 * grd                                # tensión externa presiona devaluación
        G[6, 3] = -0.004                                      # arbitraje moderado
        M[6, 5] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 7: Balanza Comercial con Curva J y Flujo de Reservas Netas
        # tb_t = theta_x * rer_{t-1} - eta_m * y_gap_t - chi_j * delta_e_t
        # delta_rin_t = tb_t - flujo_fuga(spread_ccl)
        # ----------------------------------------------------------------------
        G[7, 7] = 1.0
        H[7, 7] = -0.32
        G[7, 0] = s_m_bop                                     # compresión importadora con elasticidad >= 1.90
        G[7, 6] = chi_j                                       # efecto adverso de corto plazo (Curva J en t=1)
        H[7, 6] = -(chi_j + theta_x)                          # respuesta comercial exportadora rezagada
        G[7, 3] = 0.04                                        # filtración por dolarización y brecha CCL
        G[7, 10] = 0.10                                       # salida financiera por riesgo soberano
        G[7, 11] = 0.42                                       # filtración externa del déficit fiscal
        G[7, 12] = -0.18                                      # términos de intercambio
        M[7, 6] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ec 8: Regla Monetaria de Tasa BCRA
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_i_eff
        F[8, 4] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[8, 0] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60)))
        G[8, 6] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[8, 7] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 9: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[9, 9], G[9, 8], F[9, 4] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 10: Prima de Riesgo Soberano EMBI (Canal de Acelerador Financiero)
        # embi_t = rho_embi * embi_{t-1} + psi_b * (fisc_t - res_var_t) - psi_rer * delta_rer_t
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_embi_eff
        G[10, 11] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))  # deterioro fiscal amplía EMBI
        G[10, 7] = 0.02                                       # acumulación de reservas comprime EMBI
        G[10, 6], H[10, 6] = 0.03, -0.03                      # descalce inicial de balance vs alivio competitivo
        G[10, 12] = p["eta_ext_embi"]                         # términos de intercambio favorables
        M[10, 8] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 11: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        G[11, 11], H[11, 11], G[11, 0] = 1.0, -rho_fisc_eff, 0.001 * p["tau_auto"]
        H[11, 8] = -0.005 * theta_qf
        H[11, 4] = 0.005 * theta_qf
        M[11, 9] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 12: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[12, 12], H[12, 12] = 1.0, -rho_ext_eff
        M[12, 10] = -1.0  # eps_tot

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_m"] ** 2,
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
        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), phi_y_ia
        # 1: ipc_total
        D[1], Z[1, 4] = float(steady_state["pi_meta"]), 1.0
        # 2: ipc_nucleo
        D[2], Z[2, 5] = float(steady_state["pi_meta"]), 1.0
        # 3: salario_real
        D[3], Z[3, 2] = float(steady_state["salario_real_eq"]), 1.0
        # 4: brecha_ccl
        D[4], Z[4, 3] = float(steady_state["brecha_eq"]), 1.0
        # 5: tcr
        D[5], Z[5, 6] = float(steady_state["tcr_eq"]), float(steady_state["tcr_eq"]) / 100.0
        # 6: reservas_netas_var
        D[6], Z[6, 7] = float(steady_state["reservas_var_eq"]), 1.0
        # 7: tasa_bcra
        D[7], Z[7, 8] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 8: embi
        D[8], Z[8, 10] = float(steady_state["embi_eq"]), 100.0
        # 9: fisc_primario
        D[9], Z[9, 11] = float(steady_state["superavit_eq"]), -1.0
        # 10: tot
        D[10], Z[10, 12] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0

        return Z, D


# Alias canónico formal
M4HANKLiteModel = HANKLiteBimonetarioModel
