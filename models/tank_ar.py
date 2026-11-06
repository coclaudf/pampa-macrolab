"""
Escuela 3 (M3): TANK-AR — Two-Agent New Keynesian con Trabajadores Hand-to-Mouth,
Hoja de Balance y Devaluación Contractiva de Díaz-Alejandro / Krugman-Taylor (N=10, M=9, K=9).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_STATES = [
    "y_gap", "w_real", "brecha", "pi", "q_gap",
    "i_nom", "r_real", "embi", "fisc", "tot_ext",
]
TANK_STATE_LABELS = {
    "y_gap": "Brecha del Producto Agregado (%)",
    "w_real": "Brecha de Salario Real (%)",
    "brecha": "Brecha Financiera CCL vs Oficial (pp)",
    "pi": "Brecha Inflación Total (%)",
    "q_gap": "Brecha TCR Oficial (%)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
}
TANK_OBS = [
    "pib_total", "salario_real", "brecha_ccl", "ipc_total",
    "tcr", "tasa_bcra", "embi", "fisc_primario", "tot",
]
TANK_SHOCKS = [
    "eps_y", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_i", "eps_embi", "eps_fisc", "eps_tot",
]
TANK_SHOCK_LABELS = {
    "eps_y": "Shock Consumo Ricardiano / Inversión",
    "eps_w": "Shock Paritaria / Salario Real",
    "eps_b": "Shock Dolarización / Brecha CCL",
    "eps_pi": "Shock Oferta / Márgenes Precios",
    "eps_q": "Shock Cambiario Oficial UIP",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo Soberano EMBI",
    "eps_fisc": "Shock Transferencias / Fiscal",
    "eps_tot": "Shock Términos de Intercambio",
}


class TANKArgentinaModel(BaseDSGEModel):
    """M3: Two-Agent New Keynesian con Agentes Hand-to-Mouth e Ingreso Laboral Licuable."""

    def __init__(self):
        super().__init__(
            code="TANK_AR",
            school_id="M3_TANK",
            short_name="3. TANK-AR (Hand-to-Mouth)",
            name="TANK-AR (Agentes Hand-to-Mouth, Salario Real y Devaluación Contractiva)",
            description=(
                "Combina hogares Ricardianos que arbitran contra la brecha CCL y trabajadores Hand-to-Mouth "
                "(lambda in [0.35, 0.55]) cuyo consumo cae ante la licuación salarial de un salto cambiario."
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
        n, k = self.n_states, self.n_shocks
        F = np.zeros((n, n))
        G = np.zeros((n, n))
        H = np.zeros((n, n))
        M = np.zeros((n, k))

        lam = float(np.clip(p.get("lambda_htm", 0.45), 0.30, 0.60))
        theta_w = float(p.get("theta_w_q", 0.42))
        gamma_w = float(p.get("gamma_w_y", 0.24))

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.94 - b_lag)))

        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        kappa_b = float(p.get("kappa_b", 0.18))
        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.85)
        s_m_bop = 0.18 * elas_imp
        theta_qf = float(p.get("theta_qf", 0.10))

        # Ec 0: Curva IS Agregada TANK: (1-lambda)*Euler_Ricardiano + lambda*Consumo_HtM(w_t, y_{t-1})
        G[0, 0] = 1.0
        F[0, 0] = -(1.0 - lam) * p["alpha_y_lead"]
        H[0, 0] = -((1.0 - lam) * p["alpha_y_lag"] + 0.30 * lam)
        G[0, 1] = -0.65 * lam                                 # +0.65*lambda * w_real (canal ingreso laboral HtM)
        G[0, 6] = 1.35 * p["alpha_r"]                         # costo de crédito al consumo y capital de trabajo
        G[0, 2] = 0.025 * (1.0 - lam)                         # incertidumbre de brecha frena gasto Ricardiano
        G[0, 4] = -p["alpha_q"]                               # efecto hoja de balance en impacto
        H[0, 4] = 0.65 * min(float(p["alpha_q"]), 0.0)        # recomposición exportadora gradual (CCV 2004)
        G[0, 8] = -(1.0 + 0.55 * lam) * p["alpha_fisc"]       # multiplicador fiscal amplificado por HtM
        G[0, 9] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Salario Real / Masa Salarial (Díaz-Alejandro + contracción de horas por suba de tasa real)
        G[1, 1] = 1.0
        H[1, 1] = -0.68
        G[1, 4] = theta_w      # -theta_w * q_t (salto cambiario licúa salario real de corto plazo)
        H[1, 4] = -theta_w     # +theta_w * q_{t-1}
        G[1, 0] = -gamma_w     # +gamma_w * y_t
        G[1, 6] = 0.24         # enfriamiento crediticio contrae horas e ingreso laboral informal
        G[1, 3] = 0.08         # sorpresa inflacionaria erosiona poder adquisitivo
        H[1, 3] = -0.08
        M[1, 1] = -1.0  # eps_w

        # Ec 2: Brecha Financiera CCL (arbitraje de portafolio Ricardiano y presión fiscal/cuasifiscal)
        G[2, 2] = 1.0
        H[2, 2] = -0.62
        F[2, 2] = -0.20
        G[2, 6] = 0.45         # suba de tasa real en pesos comprime brecha
        G[2, 7] = -1.05        # suba de EMBI amplía brecha CCL
        G[2, 4] = 0.30         # sinceramiento cambiario oficial comprime brecha
        G[2, 8] = -0.20        # desequilibrio fiscal/cuasifiscal presiona dolarización
        M[2, 2] = -1.0  # eps_b

        # Ec 3: Curva de Phillips NK con inercia >= 0.45 y pass-through ponderado por oficial y brecha
        pt_off = (1.0 - 0.45 * w_b) * p["kappa_q"]
        pt_brecha = (0.55 + w_b) * kappa_b
        G[3, 3], F[3, 3], H[3, 3] = 1.0, -b_lead, -b_lag
        G[3, 0] = -0.85 * p["kappa_y"]
        G[3, 1] = -0.08        # presión de costos salariales
        G[3, 4], H[3, 4] = -pt_off, 0.45 * pt_off
        G[3, 2], H[3, 2] = -pt_brecha, pt_brecha
        M[3, 3] = -1.0  # eps_pi

        # Ec 4: UIP Oficial con presión de la brecha paralela
        gq_lead = min(p["gamma_q_lead"], 0.85)
        G[4, 4], F[4, 4], H[4, 4] = 1.0, -0.96 * gq_lead, -0.96 * (1.0 - gq_lead)
        G[4, 6] = p["gamma_r_diff"]
        G[4, 7] = -p["gamma_r_diff"]
        G[4, 2] = -0.05  # brecha elevada presiona expectativas de devaluación oficial
        M[4, 4] = -1.0   # eps_q

        # Ec 5: Regla de Taylor BCRA
        G[5, 5], H[5, 5] = 1.0, -p["rho_i"]
        F[5, 3] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[5, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[5, 4] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[5, 5] = -1.0  # eps_i

        # Ec 6: Fisher
        G[6, 6], G[6, 5], F[6, 3] = 1.0, -1.0, 1.0

        # Ec 7: EMBI Endógeno con sensibilidad al deterioro externo de BoP (elas_imp_y > 1.8)
        G[7, 7], H[7, 7] = 1.0, -p["rho_embi"]
        G[7, 8] = -p["eta_fisc_embi"]
        G[7, 9] = p["eta_ext_embi"]
        G[7, 0] = -0.14 * s_m_bop
        M[7, 6] = -1.0  # eps_embi

        # Ec 8: Restricción Fiscal + Cuasifiscal Consolidada (costo devengado i_{t-1} - pi_{t-1})
        G[8, 8], H[8, 8], G[8, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        H[8, 5] = -0.55 * theta_qf
        H[8, 3] = 0.55 * theta_qf
        M[8, 7] = -1.0  # eps_fisc

        # Ec 9: Términos de Intercambio
        G[9, 9], H[9, 9] = 1.0, -p["rho_ext"]
        M[9, 8] = -1.0  # eps_tot

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_w"] ** 2,
            p["sig_b"] ** 2,
            p["sig_pi"] ** 2,
            p["sig_q"] ** 2,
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
        # 5: tasa_bcra
        D[5], Z[5, 5] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 6: embi
        D[6], Z[6, 7] = float(steady_state["embi_eq"]), 100.0
        # 7: fisc_primario
        D[7], Z[7, 8] = float(steady_state["superavit_eq"]), -1.0
        # 8: tot
        D[8], Z[8, 9] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0

        return Z, D
