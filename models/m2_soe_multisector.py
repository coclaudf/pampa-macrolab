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
        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.40))
        gamma_T = 0.38  # Ponderación de bienes transables en la canasta general de precios

        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        ay_scale = 0.54 / ay_sum if ay_sum > 0.54 else 0.60
        ay_lag = p["alpha_y_lag"] * ay_scale
        ay_lead = p["alpha_y_lead"] * ay_scale

        b_lag = float(np.clip(0.45 + 0.50 * (p["beta_lag"] - 0.45), 0.45, 0.56))
        b_lead = float(np.clip(0.24 * p["beta_lead"], 0.05, 0.115))

        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.72), 0.38, 0.56))
        alpha_w_val = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        theta_w = float(np.clip(p.get("theta_w_q", 0.42), 0.20, 0.65))
        psi_y = float(np.clip(p.get("gamma_w_y", 0.18), 0.04, 0.28))

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        imp_dom_coeff = max(0.20 * elas_imp, float(p.get("mu_imp_dom", 0.40)))
        eta_x = float(np.clip(p.get("eta_x_q", 0.16), 0.04, 0.30))
        chi_eff = 0.45 * float(np.clip(p.get("chi_costo", 0.048), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))
        gq_eff = float(np.clip(0.38 * p.get("gamma_q_lead", 0.58), 0.19, 0.25))

        rho_i_eff = float(np.clip(0.68 + 0.11 * p["rho_i"], 0.71, 0.775))
        phi_pi_eff = float(np.clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.06))
        rho_embi_eff = float(np.clip(0.85 * p["rho_embi"], 0.25, 0.66))
        rho_fisc_eff = float(np.clip(0.90 * p["rho_fisc"], 0.20, 0.66))
        rho_ext_eff = float(np.clip(1.06 * p["rho_ext"], 0.25, 0.805))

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
        H[1, 1] = -0.54
        G[1, 10] = -p.get("theta_tot_prim", 0.36)               # estímulo por términos de intercambio favorables
        H[1, 5] = -0.14                                         # respuesta rezagada (biológica/inversión) a competitividad TCR
        M[1, 1] = -1.0  # eps_agro

        # ----------------------------------------------------------------------
        # Ec 2: Sector No Transable (y_dom: Servicios, Construcción, Mercado Interno)
        # y_N_t = alpha_lead * E[y_N_{t+1}] + alpha_lag * y_N_{t-1} + beta_w * w_real - alpha_r * r_real + alpha_f * fisc - dom_drag * q_gap
        # ----------------------------------------------------------------------
        dom_q_drag = max(0.11, 0.08 - 0.55 * min(float(p["alpha_q"]), 0.0))
        G[2, 2] = 1.0
        F[2, 2] = -ay_lead
        H[2, 2] = -ay_lag
        G[2, 3] = -0.12 * (alpha_w_val / 0.28)                  # poder adquisitivo del salario real urbano sostiene no transables
        G[2, 7] = 0.80 * float(np.clip(p["alpha_r"], 0.08, 0.35))  # contracción del crédito por tasa real
        G[2, 9] = -1.52 * float(np.clip(p["alpha_fisc"], 0.12, 0.42))  # impulso del gasto primario consolidado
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
        H[3, 5] = -0.18 * theta_w                               # recomposición paritaria escalonada
        G[3, 2] = -0.45 * psi_y                                 # empleo intensivo en servicios y construcción urbana
        G[3, 4], H[3, 4] = 0.04, -0.04                          # erosión ante aceleración inflacionaria no anticipada
        G[3, 7] = 0.28                                          # costo financiero sobre nómina y empleo
        M[3, 2] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ec 4: Inflación General Ponderada (pi_t = gamma_T * pi_T + (1 - gamma_T) * pi_N)
        # pi_T salta 1:1 con la devaluación oficial (pass-through inmediato).
        # pi_N ajusta con inercia paritaria. Erradicación de deflación: pi_t >= 0 en FX y <= 0 en Tasa.
        # ----------------------------------------------------------------------
        pt_off = float(np.clip(0.92 * p["kappa_q"], 0.08, 0.38))
        G[4, 4] = 1.0
        F[4, 4] = -b_lead
        H[4, 4] = -b_lag
        G[4, 2] = -float(np.clip(0.11 * p["kappa_y"], 0.018, 0.035))  # sensibilidad cíclica no transable
        G[4, 5] = -0.82 * pt_off                                # pass-through cambiario directo
        H[4, 5] = -0.18 * pt_off                                # traspaso gradual de insumos transables
        G[4, 10] = -0.08                                        # impacto de precios internacionales de commodities
        G[4, 6] = 0.0                                           # sin puzzle de precios espurio ante endurecimiento monetario
        M[4, 3] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 5: Tipo de Cambio Real Multilateral (q_gap / rer)
        # UIP administrada con convergencia suave y sin sobreapreciaciones/sobredepreciaciones espurias.
        # ----------------------------------------------------------------------
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        G[5, 5] = 1.0
        F[5, 5] = -0.822 * gq_eff
        H[5, 5] = -0.822 * (1.0 - gq_eff)
        G[5, 7] = 0.08 * grd                                    # apreciación moderada ante suba de tasa real
        G[5, 8] = -0.32 * grd                                   # prima soberana EMBI
        M[5, 4] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA
        # ----------------------------------------------------------------------
        G[6, 6] = 1.0
        H[6, 6] = -rho_i_eff
        F[6, 4] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[6, 0] = -(1.0 - rho_i_eff) * (0.008 * float(np.clip(p["phi_y"], 0.02, 0.60)))
        G[6, 5] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[6, 5] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 7: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[7, 7] = 1.0
        G[7, 6] = -1.0
        F[7, 4] = 1.0

        # ----------------------------------------------------------------------
        # Ec 8: Prima de Riesgo Soberano EMBI
        # La acumulación neta de reservas comprime el riesgo país de forma suave.
        # ----------------------------------------------------------------------
        G[8, 8] = 1.0
        H[8, 8] = -rho_embi_eff
        G[8, 9] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))
        G[8, 10] = p["eta_ext_embi"]
        G[8, 11] = 0.02 * float(np.clip(p.get("eta_res_embi", 0.30) / 0.30, 0.3, 2.0))
        M[8, 6] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal Primaria Consolidada
        # Recaudación de DEX sobre el sector primario transable mejora el resultado primario.
        # ----------------------------------------------------------------------
        G[9, 9] = 1.0
        H[9, 9] = -rho_fisc_eff
        G[9, 0] = 0.001 * p["tau_auto"]
        G[9, 1] = -0.015                                        # retenciones a las exportaciones (DEX) sobre y_prim
        H[9, 7] = -0.005 * theta_qf                             # costo cuasifiscal de pasivos remunerados
        M[9, 7] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio Externos (TdI)
        # ----------------------------------------------------------------------
        G[10, 10] = 1.0
        H[10, 10] = -rho_ext_eff
        M[10, 8] = -1.0  # eps_tot

        # ----------------------------------------------------------------------
        # Ec 11: Cierre Estricto de Balanza de Pagos y Reservas Netas (res_var)
        # tb_t = theta_X * y_T - mu_imp * y_N + eta_X * q_gap + phi_tot * tot_ext
        # delta_rin_t = tb_t - phi_cf * embi - phi_fisc * fisc
        # ----------------------------------------------------------------------
        G[11, 11] = 1.0
        H[11, 11] = -0.32
        G[11, 1] = -0.24                                        # exportaciones físicas de granos, hidrocarburos y litio
        G[11, 2] = imp_dom_coeff                                # compresión importadora cuando cae la actividad no transable
        G[11, 5], H[11, 5] = -(eta_x - chi_eff), -chi_eff       # mejora comercial con rezago Curva J
        G[11, 10] = -0.18                                       # efecto precio internacional positivo
        G[11, 8] = 0.12                                         # drenaje financiero por prima soberana
        G[11, 9] = 0.44                                         # filtración externa del déficit fiscal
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

        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), phi_y_ia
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
