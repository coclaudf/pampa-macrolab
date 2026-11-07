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

        mpc_m = float(p.get("mpc_m", 0.22))
        rho_w = float(np.clip(p.get("rho_w", 0.72), 0.45, 0.88))
        phi_e = float(np.clip(p.get("theta_w_q", 0.48), 0.30, 0.65))
        phi_y = float(p.get("gamma_w_y", 0.15))

        elas_imp = max(float(p.get("elas_imp_y", 1.95)), 1.90)
        s_m_bop = 0.20 * elas_imp
        theta_x = float(p.get("eta_x_q", 0.14))
        chi_j = float(p.get("chi_j_bop", 0.070))
        theta_qf = float(p.get("theta_qf", 0.10))
        aq_drag = min(float(p["alpha_q"]), -0.05)

        # ----------------------------------------------------------------------
        # Ec 0: Curva IS Agregada HANK (Liquidez en pesos m_liq, salario y tasa real)
        # ----------------------------------------------------------------------
        G[0, 0] = 1.0
        F[0, 0] = -0.28
        H[0, 0] = -0.44
        G[0, 1] = -mpc_m                                      # liquidez real disponible impulsa consumo
        G[0, 2] = -0.08                                       # masa salarial real de hogares de ingresos medios/bajos
        G[0, 9] = 1.25 * p["alpha_r"]                         # sensibilidad a la tasa real
        G[0, 3] = 0.02                                        # incertidumbre de brecha frena gasto privado
        G[0, 6] = -aq_drag                                    # efecto contracción patrimonial en impacto
        H[0, 6] = 0.45 * aq_drag                              # disipación gradual
        G[0, 11] = -1.40 * p["alpha_fisc"]                    # propensión sobre transferencias fiscales
        G[0, 12] = -p["alpha_ext"]                            # términos de intercambio
        M[0, 0] = -1.0  # eps_y

        # ----------------------------------------------------------------------
        # Ec 1: Liquidez Real Transaccional en Pesos (m_liq)
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -0.58
        G[1, 0] = -0.26                                       # demanda transaccional por actividad
        G[1, 9] = 0.14                                        # costo de oportunidad (tasa real) contrae M1
        G[1, 5], H[1, 5] = 0.12, -0.10                        # remonetización endógena cuando desacelera la inflación núcleo
        G[1, 3] = 0.10                                        # desvío de portafolio hacia dólares ante brecha CCL
        G[1, 6], H[1, 6] = 0.22, -0.22                        # licuación cambiaria contemporánea de saldos
        G[1, 11] = -0.18                                      # inyección fiscal de liquidez
        H[1, 8] = -0.28 * theta_qf
        M[1, 1] = -1.0  # eps_m

        # ----------------------------------------------------------------------
        # Ec 2: Salario Real (w_real) con Inercia Contractual e Histéresis
        # w_real_t = rho_w * w_real_{t-1} - phi_e * delta_e_t + phi_y * y_gap_t
        # Restricción de no-overshooting: w_real <= 0 en todo t ante devaluación
        # ----------------------------------------------------------------------
        G[2, 2] = 1.0
        H[2, 2] = -rho_w
        G[2, 6] = phi_e                                       # licuación inmediata por salto cambiario
        H[2, 6] = -0.18 * phi_e                               # indexación parcial amortiguada
        G[2, 0] = -phi_y                                      # moderación por desempleo / brecha de producto
        G[2, 4], H[2, 4] = 0.08, -0.05                        # erosión ante sorpresa de aceleración inflacionaria
        M[2, 2] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ec 3: Portafolio Bimonetario y Brecha CCL (spread_ccl_t)
        # spread_ccl_t = E_t[delta_ccl_{t+1}] + embi_t - (i_t - pi_{t+1}^e)
        # ----------------------------------------------------------------------
        G[3, 3] = 1.0
        H[3, 3] = -0.60
        F[3, 3] = -0.15
        G[3, 9] = 0.35                                        # tasa real en pesos modera fuga al dólar
        G[3, 10] = -0.45                                      # prima soberana EMBI amplía la brecha
        G[3, 6] = 0.20                                        # devaluación oficial sincera y cierra brecha
        G[3, 1] = 0.10                                        # demanda de liquidez en pesos
        M[3, 3] = -1.0  # eps_b

        # ----------------------------------------------------------------------
        # Ec 4: Inflación Total IPC
        # ----------------------------------------------------------------------
        G[4, 4] = 1.0
        G[4, 5] = -0.85                                       # transmisión desde núcleo
        H[4, 4] = -0.15
        G[4, 6] = -0.05                                       # insumos regulados dolarizados directos

        # ----------------------------------------------------------------------
        # Ec 5: Inflación Núcleo con Costos Financieros y de Reposición
        # pi_t = omega_b * pi_{t-1} + (1-omega_b)*beta * E_t[pi_{t+1}] + kappa_mc * mc_t + gamma_ccl * delta_ccl
        # mc_t = alpha_w * w_real + alpha_imp * delta_e + alpha_fin * (i_t - pi_t)
        # Erradica deflación: costos importados e inercia dominan la brecha recesiva
        # ----------------------------------------------------------------------
        G[5, 5] = 1.0
        F[5, 5] = -0.42
        H[5, 5] = -0.50
        G[5, 0] = -0.05                                       # sensibilidad de demanda moderada
        G[5, 2] = -0.04                                       # costo salarial
        G[5, 6] = -0.22                                       # costo de reposición insumos importados
        H[5, 6] = 0.0                                         # sin drag deflacionario espurio rezagado
        G[5, 8] = -0.015                                      # costo financiero moderado de capital de trabajo
        G[5, 3] = -0.08                                       # traspaso desde brecha CCL
        H[5, 3] = 0.08
        M[5, 4] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 6: Tipo de Cambio Real Multilateral (TCR / q_gap)
        # Convergencia asintótica suave sin sobreapreciación espuria sostenida
        # ----------------------------------------------------------------------
        G[6, 6] = 1.0
        H[6, 6] = -0.65
        F[6, 6] = -0.10
        G[6, 9] = 0.02                                        # respuesta balanceada a tasa real
        G[6, 10] = -0.20                                      # tensión externa presiona devaluación
        G[6, 3] = -0.015                                      # arbitraje moderado
        M[6, 5] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 7: Balanza Comercial con Curva J y Flujo de Reservas Netas
        # tb_t = theta_x * rer_{t-1} - eta_m * y_gap_t - chi_j * delta_e_t
        # delta_rin_t = tb_t - flujo_fuga(spread_ccl)
        # ----------------------------------------------------------------------
        G[7, 7] = 1.0
        H[7, 7] = -0.35
        G[7, 0] = s_m_bop                                     # compresión importadora con elasticidad >= 1.90
        G[7, 6] = chi_j                                       # efecto adverso de corto plazo (Curva J en t=1)
        H[7, 6] = -(chi_j + theta_x)                          # respuesta comercial exportadora rezagada
        G[7, 3] = 0.08                                        # filtración por dolarización y brecha CCL
        G[7, 10] = 0.10                                       # salida financiera por riesgo soberano
        G[7, 11] = 0.25                                       # filtración externa del déficit fiscal
        G[7, 12] = -0.18                                      # términos de intercambio
        M[7, 6] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ec 8: Regla Monetaria de Tasa BCRA
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -p["rho_i"]
        F[8, 4] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[8, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[8, 6] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[8, 7] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 9: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[9, 9], G[9, 8], F[9, 4] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 10: Prima de Riesgo Soberano EMBI (Canal de Acelerador Financiero)
        # embi_t = rho_embi * embi_{t-1} + psi_b * (fisc_t - res_var_t) - psi_rer * delta_rer_t
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -0.68
        G[10, 11] = -0.35                                     # deterioro fiscal amplía EMBI
        G[10, 7] = 0.18                                       # acumulación de reservas comprime EMBI
        G[10, 6], H[10, 6] = 0.08, -0.08                      # descalce inicial de balance vs alivio competitivo
        G[10, 12] = 0.20                                      # términos de intercambio favorables
        M[10, 8] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 11: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        G[11, 11], H[11, 11], G[11, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        H[11, 8] = -0.55 * theta_qf
        H[11, 4] = 0.55 * theta_qf
        M[11, 9] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 12: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[12, 12], H[12, 12] = 1.0, -p["rho_ext"]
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

        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), 1.0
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
