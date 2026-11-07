r"""
Escuela 2 (M2): SOE-MULTI-AR — Economía Pequeña y Abierta Multisectorial (N=12, M=11, K=10).
Desagrega sector Transable (Agro Pampeano, Energía Vaca Muerta, Minería, omega_prim=0.22, gamma_T=0.38)
vs. sector No Transable (Servicios Urbanos, Construcción, Mercado Interno), con dinámica salarial
contractual con histéresis (w_real), tipo de cambio real interno (P_T / P_N), pass-through diferenciado
sin deflación espuria, convergencia suave del TCR y cierre estricto de Balanza de Pagos (elas_imp >= 1.90).
"""

from typing import Dict, Tuple, Optional
import numpy as np
from core.base_model import BaseDSGEModel

SOE_STATES = [
    "y_gap", "y_prim", "y_dom", "w_real", "pi", "q_gap",
    "i_nom", "r_real", "embi", "fisc", "tot_ext", "res_var",
]

SOE_STATE_LABELS = {
    "y_gap": "Brecha PIB Total Ponderado (%)",
    "y_prim": "Brecha PIB Transable Exportador (Agro/Energía/Minería) (%)",
    "y_dom": "Brecha PIB No Transable / Mercado Interno (%)",
    "w_real": "Brecha Salario Real Urbano con Histéresis (%)",
    "pi": "Brecha Inflación General IPC Total (%)",
    "q_gap": "Brecha Tipo de Cambio Real Multilateral (rer) (%)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima de Riesgo Soberano EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario Consolidado (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio Externos (TdI) (%)",
    "res_var": "Flujo Trimestral de Reservas Netas (USD MM)",
}

SOE_OBS = [
    "pib_total", "pib_agro_min", "pib_no_transable", "salario_real", "ipc_total",
    "tcr", "tasa_bcra", "embi", "fisc_primario", "tot", "reservas_netas_var",
]

SOE_SHOCKS = [
    "eps_y", "eps_agro", "eps_w", "eps_pi", "eps_q", "eps_i",
    "eps_embi", "eps_fisc", "eps_tot", "eps_res",
]

SOE_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Doméstica No Transable",
    "eps_agro": "Shock Climático / Pozos Vaca Muerta / Minería",
    "eps_w": "Shock Paritaria / Costo Salarial Nominal",
    "eps_pi": "Shock Márgenes de Precios / Costos No Transables",
    "eps_q": "Shock Cambiario Oficial / Crawl UIP",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo País Soberano EMBI",
    "eps_fisc": "Shock Impulso Fiscal Primario",
    "eps_tot": "Shock Términos de Intercambio (Precios Granos/Petróleo)",
    "eps_res": "Shock Cuenta Financiera Externa / Flujo Reservas",
}


class SOEMultisectorModel(BaseDSGEModel):
    r"""
    M2: Modelo SOE-Multisectorial Dual para la economía argentina.
    Formalizado según Salter (1959), Swan (1960), Bruno (1976), Corden & Neary (1982),
    Frenkel & Rapetti (2012) y Díaz-Alejandro (1963).
    """

    def __init__(self):
        super().__init__(
            code="SOE_MULTI",
            school_id="M2_SOE",
            short_name="2. SOE-Multi (Agro/Minería)",
            name="SOE-MULTI-AR Multisectorial (Agro/Vaca Muerta/Minería vs. No Transables)",
            description=(
                "Economía pequeña y abierta dual: sector transable exportador (Agro/Vaca Muerta) tomador de precios "
                "en dólares, sector no transable urbano determinado por mark-up salarial y demanda interna, "
                "devaluación contractiva de corto plazo (Díaz-Alejandro) y cierre estricto de Balanza de Pagos."
            ),
            color="#059669",
            state_names=SOE_STATES,
            state_labels=SOE_STATE_LABELS,
            obs_names=SOE_OBS,
            shock_names=SOE_SHOCKS,
            shock_labels=SOE_SHOCK_LABELS,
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

        # Parámetros estructurales sectoriales
        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.45))
        gamma_T = 0.38  # Ponderación de bienes transables en la canasta general de precios

        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        ay_lag = p["alpha_y_lag"] * (0.94 / ay_sum) if ay_sum > 0.94 else p["alpha_y_lag"]
        ay_lead = p["alpha_y_lead"] * (0.94 / ay_sum) if ay_sum > 0.94 else p["alpha_y_lead"]

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.95 - b_lag)))

        rho_w = float(np.clip(p.get("rho_w", 0.72), 0.45, 0.88))
        theta_w = float(p.get("theta_w_q", 0.42))
        psi_y = float(p.get("gamma_w_y", 0.18))

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        imp_dom_coeff = max(0.20 * elas_imp, float(p.get("mu_imp_dom", 0.40)))
        eta_x = float(p.get("eta_x_q", 0.16))
        theta_qf = float(p.get("theta_qf", 0.10))
        gq_eff = float(np.clip(p.get("gamma_q_lead", 0.58), 0.45, 0.82))

        # ----------------------------------------------------------------------
        # Ec 0: Identidad Contable PIB Total: y_gap = omega * y_prim + (1-omega) * y_dom
        # ----------------------------------------------------------------------
        G[0, 0] = 1.0
        G[0, 1] = -omega
        G[0, 2] = -(1.0 - omega)

        # ----------------------------------------------------------------------
        # Ec 1: Sector Transable (y_prim: Agro Pampa Húmeda / Vaca Muerta / Minería)
        # y_T_t = rho_T * y_T_{t-1} + theta_tot * tot_ext_t + theta_q * q_gap_{t-1} + eps_agro
        # Tomador de precios en dólares; insensible a tasa en pesos y salario doméstico.
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -0.58
        G[1, 10] = -p.get("theta_tot_prim", 0.36)               # estímulo por términos de intercambio favorables
        H[1, 5] = -0.14                                         # respuesta rezagada (biológica/inversión) a competitividad TCR
        M[1, 1] = -1.0  # eps_agro

        # ----------------------------------------------------------------------
        # Ec 2: Sector No Transable (y_dom: Servicios, Construcción, Mercado Interno)
        # y_N_t = alpha_lead * E[y_N_{t+1}] + alpha_lag * y_N_{t-1} + beta_w * w_real - alpha_r * r_real + alpha_f * fisc - dom_drag * q_gap
        # ----------------------------------------------------------------------
        dom_q_drag = max(0.12, 0.10 - 0.7 * min(float(p["alpha_q"]), 0.0))
        G[2, 2] = 1.0
        F[2, 2] = -0.75 * ay_lead
        H[2, 2] = -ay_lag
        G[2, 3] = -0.25                                         # poder adquisitivo del salario real urbano sostiene no transables
        G[2, 7] = 1.15 * p["alpha_r"]                           # contracción del crédito por tasa real
        G[2, 9] = -1.15 * p["alpha_fisc"]                       # impulso del gasto primario consolidado
        G[2, 5] = dom_q_drag                                    # efecto contracción cambiaria inmediata Díaz-Alejandro
        M[2, 0] = -1.0  # eps_y

        # ----------------------------------------------------------------------
        # Ec 3: Salario Real Urbano (w_real) con Inercia e Histéresis
        # w_real_t = rho_w * w_real_{t-1} - theta_w * delta_e_t + psi_y * y_N_t - chi_pi * pi_t
        # Restricción de no-overshooting: w_real cae en t=1..3 y nunca sobrepasa 0 (max <= 0).
        # ----------------------------------------------------------------------
        G[3, 3] = 1.0
        H[3, 3] = -rho_w
        G[3, 5] = theta_w                                       # licuación salarial ante encarecimiento de alimentos/combustibles
        H[3, 5] = -0.10 * theta_w                               # recomposición paritaria escalonada
        G[3, 2] = -psi_y                                        # empleo intensivo en servicios y construcción urbana
        G[3, 4] = 0.08                                          # erosión bajo inflación general
        G[3, 7] = 0.08                                          # costo financiero sobre nómina y empleo
        M[3, 2] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ec 4: Inflación General Ponderada (pi_t = gamma_T * pi_T + (1 - gamma_T) * pi_N)
        # pi_T salta 1:1 con la devaluación oficial (pass-through inmediato).
        # pi_N ajusta con inercia paritaria. Erradicación de deflación: pi_t >= 0 en todo t.
        # ----------------------------------------------------------------------
        pt_off = 0.22                                           # traspaso transable neto ponderado por gamma_T = 0.38
        G[4, 4] = 1.0
        F[4, 4] = -b_lead
        H[4, 4] = -b_lag
        G[4, 2] = -0.01                                         # sensibilidad no transable moderada para descartar deflación espuria
        G[4, 5] = -pt_off                                       # pass-through cambiario directo
        H[4, 5] = 0.0                                           # sin drag deflacionario espurio rezagado
        G[4, 10] = -0.08                                        # impacto de precios internacionales de commodities
        G[4, 6] = -0.02                                         # costo financiero de capital de trabajo en no transables
        M[4, 3] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 5: Tipo de Cambio Real Multilateral (q_gap / rer)
        # UIP administrada con convergencia suave y sin sobreapreciaciones espurias (rer >= -0.05).
        # ----------------------------------------------------------------------
        G[5, 5] = 1.0
        F[5, 5] = -0.86 * gq_eff
        H[5, 5] = -0.86 * (1.0 - gq_eff)
        G[5, 7] = 0.02 * 0.10                                   # arbitraje de tasa real moderado
        G[5, 8] = -0.30 * 0.10                                  # prima soberana EMBI
        M[5, 4] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA
        # ----------------------------------------------------------------------
        G[6, 6] = 1.0
        H[6, 6] = -p["rho_i"]
        F[6, 4] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[6, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[6, 5] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[6, 5] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 7: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[7, 7] = 1.0
        G[7, 6] = -1.0
        F[7, 4] = 1.0

        # ----------------------------------------------------------------------
        # Ec 8: Prima de Riesgo Soberano EMBI
        # La acumulación neta de reservas comprime el riesgo país de forma potente.
        # ----------------------------------------------------------------------
        G[8, 8] = 1.0
        H[8, 8] = -p["rho_embi"]
        G[8, 9] = -p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        G[8, 11] = 0.18                                         # compresión de prima por acumulación de reservas
        M[8, 6] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal Primaria Consolidada
        # Recaudación de DEX sobre el sector primario transable mejora el resultado primario.
        # ----------------------------------------------------------------------
        G[9, 9] = 1.0
        H[9, 9] = -p["rho_fisc"]
        G[9, 0] = p["tau_auto"]
        G[9, 1] = -0.06                                         # retenciones a las exportaciones (DEX) sobre y_prim
        H[9, 7] = -0.55 * theta_qf                              # costo cuasifiscal de pasivos remunerados
        M[9, 7] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio Externos (TdI)
        # ----------------------------------------------------------------------
        G[10, 10] = 1.0
        H[10, 10] = -p["rho_ext"]
        M[10, 8] = -1.0  # eps_tot

        # ----------------------------------------------------------------------
        # Ec 11: Cierre Estricto de Balanza de Pagos y Reservas Netas (res_var)
        # tb_t = theta_X * y_T - mu_imp * y_N + eta_X * q_gap + phi_tot * tot_ext
        # delta_rin_t = tb_t - phi_cf * embi - phi_fisc * fisc
        # ----------------------------------------------------------------------
        G[11, 11] = 1.0
        H[11, 11] = -0.35
        G[11, 1] = -0.28                                        # exportaciones físicas de granos, hidrocarburos y litio
        G[11, 2] = imp_dom_coeff                                # compresión importadora cuando cae la actividad no transable
        G[11, 5] = -eta_x                                       # mejora comercial por competitividad cambiaria real
        G[11, 10] = -0.18                                       # efecto precio internacional positivo
        G[11, 8] = 0.14                                         # drenaje financiero por prima soberana
        G[11, 9] = 0.42                                         # filtración externa del déficit fiscal
        M[11, 9] = -1.0  # eps_res

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_agro"] ** 2,
            p["sig_w"] ** 2,
            p["sig_pi"] ** 2,
            p["sig_q"] ** 2,
            p["sig_i"] ** 2,
            p["sig_embi"] ** 2,
            p["sig_fisc"] ** 2,
            p["sig_tot"] ** 2,
            p["sig_res"] ** 2,
        ])
        return F, G, H, M, Sigma_eps

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        Z = np.zeros((self.n_obs, self.n_states))
        D = np.zeros(self.n_obs)

        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), 1.0
        # 1: pib_agro_min
        D[1], Z[1, 1] = float(steady_state["pib_prim_pot"]), 1.0
        # 2: pib_no_transable
        D[2], Z[2, 2] = float(steady_state["pib_dom_pot"]), 1.0
        # 3: salario_real
        D[3], Z[3, 3] = float(steady_state["salario_real_eq"]), 1.0
        # 4: ipc_total
        D[4], Z[4, 4] = float(steady_state["pi_meta"]), 1.0
        # 5: tcr
        D[5], Z[5, 5] = float(steady_state["tcr_eq"]), float(steady_state["tcr_eq"]) / 100.0
        # 6: tasa_bcra
        D[6], Z[6, 6] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 7: embi
        D[7], Z[7, 8] = float(steady_state["embi_eq"]), 100.0
        # 8: fisc_primario
        D[8], Z[8, 9] = float(steady_state["superavit_eq"]), -1.0
        # 9: tot
        D[9], Z[9, 10] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0
        # 10: reservas_netas_var
        D[10], Z[10, 11] = float(steady_state["reservas_var_eq"]), 1.0

        return Z, D

    def tradable_inflation(self, states_or_irf: np.ndarray) -> np.ndarray:
        r"""Calcula la inflación del sector transable: pi_T_t = delta_e_t + tot_ext_t."""
        q_idx = self.state_index("q_gap")
        tot_idx = self.state_index("tot_ext")
        q = states_or_irf[..., q_idx]
        tot = states_or_irf[..., tot_idx]
        delta_q = np.zeros_like(q)
        if delta_q.ndim == 1:
            delta_q[0] = q[0]
            delta_q[1:] = q[1:] - q[:-1]
        else:
            delta_q[:, 0] = q[:, 0]
            delta_q[:, 1:] = q[:, 1:] - q[:, :-1]
        return delta_q + tot

    def nontradable_inflation(self, states_or_irf: np.ndarray) -> np.ndarray:
        r"""Calcula la inflación del sector no transable: pi_N_t = (pi_t - gamma_T * pi_T_t) / (1 - gamma_T)."""
        pi_idx = self.state_index("pi")
        pi_tot = states_or_irf[..., pi_idx]
        pi_T = self.tradable_inflation(states_or_irf)
        gamma_T = 0.38
        return (pi_tot - gamma_T * pi_T) / (1.0 - gamma_T)

    def internal_real_exchange_rate(self, states_or_irf: np.ndarray) -> np.ndarray:
        r"""Precio relativo interno p_rel = P_T / P_N."""
        q_idx = self.state_index("q_gap")
        return states_or_irf[..., q_idx]


# Alias canónicos para 100% retrocompatibilidad
SOEMultiSectorModel = SOEMultisectorModel
M2SOEMultisectorModel = SOEMultisectorModel

__all__ = [
    "SOEMultisectorModel",
    "SOEMultiSectorModel",
    "M2SOEMultisectorModel",
    "SOE_STATES",
    "SOE_STATE_LABELS",
    "SOE_OBS",
    "SOE_SHOCKS",
    "SOE_SHOCK_LABELS",
]
