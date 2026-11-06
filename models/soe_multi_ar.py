r"""
Escuela 2 (M2): SOE-MULTI-AR — Economía Pequeña y Abierta Multisectorial (N=12, M=11, K=10).
Desagrega PIB Primario Exportador (Agro/Energía Vaca Muerta/Minería, omega_prim=0.22) vs.
PIB Doméstico No Transable, con salario real contractual con histéresis (`w_real`),
convergencia suave del TCR y cierre endógeno de reservas netas (`eta_m >= 1.90`).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

SOE_STATES = [
    "y_gap", "y_prim", "y_dom", "w_real", "pi", "q_gap",
    "i_nom", "r_real", "embi", "fisc", "tot_ext", "res_var",
]
SOE_STATE_LABELS = {
    "y_gap": "Brecha PIB Total (%)",
    "y_prim": "Brecha PIB Primario Agro/Minería/Energía (%)",
    "y_dom": "Brecha PIB Doméstico / No Transable (%)",
    "w_real": "Brecha Salario Real Urbano con Histéresis (%)",
    "pi": "Brecha Inflación Total (%)",
    "q_gap": "Brecha TCR Multilateral (%)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
    "res_var": "Flujo Acumulación Reservas Netas (USD MM)",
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
    "eps_agro": "Shock Climático / Energía Vaca Muerta",
    "eps_w": "Shock Paritaria / Salario Real",
    "eps_pi": "Shock Oferta / Márgenes Precios",
    "eps_q": "Shock Cambiario Financiero UIP",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo Soberano EMBI",
    "eps_fisc": "Shock Impulso Fiscal Primario",
    "eps_tot": "Shock Términos de Intercambio",
    "eps_res": "Shock Cuenta Financiera / Reservas",
}


class SOEMultiSectorModel(BaseDSGEModel):
    """M2: Economía Pequeña y Abierta Multisectorial (Agro/Energía/Minería vs. Mercado Interno)."""

    def __init__(self):
        super().__init__(
            code="SOE_MULTI",
            school_id="M2_SOE",
            short_name="2. SOE-Multi (Agro/Minería)",
            name="SOE-MULTI-AR Multisectorial (Agro/Vaca Muerta/Minería vs. No Transables)",
            description=(
                "Desagrega oferta exportadora primaria impulsada por TdI y TCR, mercado interno sensible "
                "al salario real con histéresis y acumulación endógena de reservas con elasticidad >= 1.9."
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

        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.45))

        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        ay_lag = p["alpha_y_lag"] * (0.94 / ay_sum) if ay_sum > 0.94 else p["alpha_y_lag"]
        ay_lead = p["alpha_y_lead"] * (0.94 / ay_sum) if ay_sum > 0.94 else p["alpha_y_lead"]

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.95 - b_lag)))

        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        kappa_b = float(p.get("kappa_b", 0.18))
        rho_w = float(np.clip(p.get("rho_w", 0.72), 0.45, 0.88))
        theta_w = float(p.get("theta_w_q", 0.42))
        psi_y = float(p.get("gamma_w_y", 0.20))

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        imp_dom_coeff = max(0.20 * elas_imp, float(p.get("mu_imp_dom", 0.40)))
        eta_x = float(p.get("eta_x_q", 0.16))
        theta_qf = float(p.get("theta_qf", 0.10))

        # Ec 0: Identidad PIB Total: y_gap = omega * y_prim + (1 - omega) * y_dom
        G[0, 0] = 1.0
        G[0, 1] = -omega
        G[0, 2] = -(1.0 - omega)

        # Ec 1: Oferta Primaria Exportadora (rezago biológico/extractivo moderado al TCR y respuesta a TdI)
        G[1, 1] = 1.0
        H[1, 1] = -0.54
        G[1, 10] = -p.get("theta_tot_prim", 0.36)
        G[1, 5] = -0.02
        H[1, 5] = -0.02
        M[1, 1] = -1.0   # eps_agro

        # Ec 2: Demanda Doméstica No Transable (sensible a salario real urbano y crédito)
        dom_q_drag = max(0.14, 0.10 - 0.7 * min(float(p["alpha_q"]), 0.0))
        G[2, 2] = 1.0
        F[2, 2] = -0.75 * ay_lead
        H[2, 2] = -ay_lag
        G[2, 3] = -0.22                    # +0.22 * w_real (poder adquisitivo urbano sostiene no transables)
        G[2, 7] = 1.20 * p["alpha_r"]      # -1.20*alpha_r * r_real
        G[2, 9] = -1.15 * p["alpha_fisc"]  # +1.15*alpha_fisc * fisc
        G[2, 5] = dom_q_drag               # contracción cambiaria de corto plazo (Díaz-Alejandro)
        G[2, 1] = 0.0
        M[2, 0] = -1.0                     # eps_y

        # Ec 3: Salario Real Urbano (w_real) con Inercia Contractual e Histéresis (recuperación monótona sin sobreimpulso)
        G[3, 3] = 1.0
        H[3, 3] = -rho_w
        G[3, 5] = theta_w                  # licuación por encarecimiento de alimentos/transables
        H[3, 5] = 0.0
        G[3, 2] = -0.25 * psi_y            # empleo intensivo en sector doméstico no transable
        G[3, 4] = 0.12                     # erosión inflacionaria sobre contratos nominales
        G[3, 7] = 0.12
        M[3, 2] = -1.0                     # eps_w

        # Ec 4: Curva de Phillips con inercia >= 0.45 y pass-through ponderado
        pt_off = (1.0 - 0.35 * w_b) * p["kappa_q"]
        pt_gap = 0.85 * w_b * kappa_b
        G[4, 4], F[4, 4], H[4, 4] = 1.0, -b_lead, -b_lag
        G[4, 2] = -p["kappa_y"]
        G[4, 5], H[4, 5] = -pt_off, 0.35 * pt_off
        G[4, 8], H[4, 8] = -pt_gap, 0.85 * pt_gap
        G[4, 10] = -0.04
        M[4, 3] = -1.0  # eps_pi

        # Ec 5: UIP Administrada (convergencia suave del TCR sin sobreapreciación espuria)
        gq_eff = float(np.clip(p["gamma_q_lead"], 0.55, 0.82))
        G[5, 5] = 1.0
        F[5, 5] = -0.86 * gq_eff
        H[5, 5] = -0.86 * (1.0 - gq_eff)
        G[5, 7] = 0.12 * p["gamma_r_diff"]
        G[5, 8] = -0.75 * p["gamma_r_diff"]
        M[5, 4] = -1.0   # eps_q

        # Ec 6: Regla de Taylor BCRA
        G[6, 6], H[6, 6] = 1.0, -p["rho_i"]
        F[6, 4] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[6, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[6, 5] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[6, 5] = -1.0  # eps_i

        # Ec 7: Ecuación de Fisher
        G[7, 7], G[7, 6], F[7, 4] = 1.0, -1.0, 1.0

        # Ec 8: EMBI Endógeno (sensible a déficit y términos de intercambio)
        G[8, 8], H[8, 8] = 1.0, -p["rho_embi"]
        G[8, 9] = -p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        M[8, 6] = -1.0  # eps_embi

        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        G[9, 9], H[9, 9] = 1.0, -p["rho_fisc"]
        G[9, 0] = p["tau_auto"]
        G[9, 1] = 0.06
        H[9, 6] = -0.55 * theta_qf
        H[9, 4] = 0.72 * theta_qf
        M[9, 7] = -1.0  # eps_fisc

        # Ec 10: Términos de Intercambio
        G[10, 10], H[10, 10] = 1.0, -p["rho_ext"]
        M[10, 8] = -1.0  # eps_tot

        # Ec 11: Cierre Estricto de Balanza de Pagos (delta_nfa = res_var con eta_m >= 1.90)
        G[11, 11], H[11, 11] = 1.0, -0.35
        G[11, 1] = -0.28            # +0.28 * y_prim (exportaciones agro/energía/minería)
        G[11, 2] = imp_dom_coeff    # -imp_dom_coeff * y_dom (compresión de importaciones cuando cae actividad)
        G[11, 5] = -eta_x           # +eta_x * q_gap (respuesta exportadora al TCR)
        G[11, 10] = -0.18           # +0.18 * tot_ext
        G[11, 8] = 0.14             # -0.14 * embi (salida neta en cuenta financiera)
        G[11, 9] = 0.42             # -0.42 * fisc (filtración externa del déficit gemelo)
        M[11, 9] = -1.0             # eps_res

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
