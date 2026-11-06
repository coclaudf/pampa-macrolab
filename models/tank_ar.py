r"""
Escuela 3 (M3): TANK-AR — Two-Agent New Keynesian con Trabajadores Hand-to-Mouth,
Histéresis Contractual Salarial, Hoja de Balance y Cierre de Balanza de Pagos (N=11, M=10, K=10).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_STATES = [
    "y_gap", "w_real", "brecha", "pi", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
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
    """M3: Two-Agent New Keynesian con Agentes Hand-to-Mouth, Histéresis Salarial y Cierre BoP."""

    def __init__(self):
        super().__init__(
            code="TANK_AR",
            school_id="M3_TANK",
            short_name="3. TANK-AR (Hand-to-Mouth)",
            name="TANK-AR (Agentes Hand-to-Mouth, Histéresis Salarial y Devaluación Contractiva)",
            description=(
                "Combina hogares Ricardianos que arbitran contra la brecha CCL y trabajadores Hand-to-Mouth "
                "(lambda in [0.35, 0.55]) con salario contractual inercial y cierre externo (eta_m >= 1.9)."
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

        lam = float(np.clip(p.get("lambda_htm", 0.45), 0.30, 0.60))
        rho_w = float(np.clip(p.get("rho_w", 0.72), 0.45, 0.88))
        theta_w = float(p.get("theta_w_q", 0.42))
        psi_y = float(p.get("gamma_w_y", 0.20))
        rho_b = float(np.clip(p.get("rho_b", 0.62), 0.25, 0.88))

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.94 - b_lag)))

        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        kappa_b = float(p.get("kappa_b", 0.18))
        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp
        eta_x = float(p.get("eta_x_q", 0.16))
        theta_qf = float(p.get("theta_qf", 0.10))
        aq_drag = min(float(p["alpha_q"]), -0.04)

        # Ec 0: Curva IS Agregada TANK: (1-lambda)*Euler_Ricardiano + lambda*Consumo_HtM(w_t)
        G[0, 0] = 1.0
        F[0, 0] = -(1.0 - lam) * p["alpha_y_lead"]
        H[0, 0] = -((1.0 - lam) * p["alpha_y_lag"] + 0.28 * lam)
        G[0, 1] = -0.32 * lam                                 # +0.32*lambda * w_real (ingreso laboral HtM)
        G[0, 7] = 1.35 * p["alpha_r"]                         # costo de crédito al consumo y capital de trabajo
        G[0, 2] = 0.02 * (1.0 - lam)                          # incertidumbre de brecha frena gasto Ricardiano
        G[0, 4] = -aq_drag                                    # efecto hoja de balance en impacto
        H[0, 4] = 0.45 * aq_drag
        G[0, 9] = -(1.0 + 0.55 * lam) * p["alpha_fisc"]       # multiplicador fiscal amplificado por HtM
        G[0, 10] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Salario Real (w_real) con Inercia Contractual e Histéresis (recuperación monótona sin sobreimpulso)
        G[1, 1] = 1.0
        H[1, 1] = -rho_w
        G[1, 4] = theta_w      # licuación salarial inmediata ante salto cambiario
        H[1, 4] = -0.18 * theta_w
        G[1, 0] = -psi_y       # respuesta gradual a demanda laboral
        G[1, 7] = 0.20         # contracción de horas e ingreso informal ante apretón de tasa real
        G[1, 3] = 0.12         # erosión del salario real bajo inflación superior a la meta
        M[1, 1] = -1.0  # eps_w

        # Ec 2: Brecha Financiera CCL
        G[2, 2] = 1.0
        H[2, 2] = -0.85 * rho_b
        F[2, 2] = -0.22
        G[2, 7] = 0.36
        G[2, 8] = -0.85
        G[2, 4] = 0.18
        G[2, 9] = -0.20
        M[2, 2] = -1.0  # eps_b

        # Ec 3: Curva de Phillips NK con inercia >= 0.45 y pass-through ponderado
        pt_off = (1.0 - 0.45 * w_b) * p["kappa_q"]
        pt_brecha = (0.55 + w_b) * kappa_b
        G[3, 3], F[3, 3], H[3, 3] = 1.0, -b_lead, -b_lag
        G[3, 0] = -0.85 * p["kappa_y"]
        G[3, 1] = -0.06
        G[3, 4], H[3, 4] = -pt_off, 0.35 * pt_off
        G[3, 2], H[3, 2] = -pt_brecha, pt_brecha
        M[3, 3] = -1.0  # eps_pi

        # Ec 4: UIP Oficial Administrada (determinada BK y sin sobreapreciación espuria)
        gq_eff = float(np.clip(p["gamma_q_lead"], 0.55, 0.82))
        G[4, 4] = 1.0
        F[4, 4] = -0.86 * gq_eff
        H[4, 4] = -0.86 * (1.0 - gq_eff)
        G[4, 7] = 0.20 * p["gamma_r_diff"]
        G[4, 8] = -0.75 * p["gamma_r_diff"]
        G[4, 2] = -0.015
        M[4, 4] = -1.0  # eps_q

        # Ec 5: Cierre Estricto de Balanza de Pagos (res_var / delta_nfa con eta_m >= 1.90)
        G[5, 5] = 1.0
        H[5, 5] = -0.35
        G[5, 0] = s_m_bop      # caída del PIB comprime importaciones y aporta flujo RIN positivo
        G[5, 1] = 0.06         # demanda importadora/turismo asociada a masa salarial
        G[5, 4] = -eta_x       # competitividad exportadora
        G[5, 10] = -0.18       # términos de intercambio
        G[5, 8] = 0.14         # salida financiera por riesgo país
        G[5, 9] = 0.38         # filtración externa del déficit fiscal
        M[5, 5] = -1.0  # eps_res

        # Ec 6: Regla de Taylor BCRA
        G[6, 6], H[6, 6] = 1.0, -p["rho_i"]
        F[6, 3] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[6, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[6, 4] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[6, 6] = -1.0  # eps_i

        # Ec 7: Fisher
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # Ec 8: EMBI Endógeno
        G[8, 8], H[8, 8] = 1.0, -p["rho_embi"]
        G[8, 9] = -p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        M[8, 7] = -1.0  # eps_embi

        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        H[9, 6] = -0.55 * theta_qf
        H[9, 3] = 0.72 * theta_qf
        M[9, 8] = -1.0  # eps_fisc

        # Ec 10: Términos de Intercambio
        G[10, 10], H[10, 10] = 1.0, -p["rho_ext"]
        M[10, 9] = -1.0  # eps_tot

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

        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), 1.0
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
