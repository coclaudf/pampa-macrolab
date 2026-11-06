"""
Escuela 4 (M4): HANK-LITE-AR — Heterogeneidad de Liquidez y Portafolio Bimonetario
en Espacio de Estados (inspirado en Auclert et al., 2021) (N=11, M=9, K=9).
Modela saldos reales líquidos en pesos (m_liq), dolarización de portafolio / brecha (brecha)
y pass-through a inflación núcleo dependiente de la variación de la brecha (kappa_b * Delta b_t).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

HANK_STATES = [
    "y_gap", "m_liq", "brecha", "pi", "pi_core",
    "q_gap", "i_nom", "r_real", "embi", "fisc", "tot_ext",
]
HANK_STATE_LABELS = {
    "y_gap": "Brecha del Producto (%)",
    "m_liq": "Liquidez Real Transaccional en Pesos (%)",
    "brecha": "Dolarización de Portafolio / Brecha CCL (pp)",
    "pi": "Brecha Inflación Total (%)",
    "pi_core": "Brecha Inflación Núcleo (%)",
    "q_gap": "Brecha TCR Oficial (%)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal / Transferencias (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
}
HANK_OBS = [
    "pib_total", "ipc_total", "ipc_nucleo", "brecha_ccl",
    "tcr", "tasa_bcra", "embi", "fisc_primario", "tot",
]
HANK_SHOCKS = [
    "eps_y", "eps_m", "eps_b", "eps_pi", "eps_q",
    "eps_i", "eps_embi", "eps_fisc", "eps_tot",
]
HANK_SHOCK_LABELS = {
    "eps_y": "Shock Demanda / Desahorro Precautorio",
    "eps_m": "Shock Remonetización / Liquidez en Pesos",
    "eps_b": "Shock Portafolio Dolarizador / Brecha CCL",
    "eps_pi": "Shock Oferta / Márgenes Núcleo",
    "eps_q": "Shock Cambiario Oficial UIP",
    "eps_i": "Shock Política Monetaria BCRA",
    "eps_embi": "Shock Riesgo Soberano EMBI",
    "eps_fisc": "Shock Transferencias / Impulso Fiscal",
    "eps_tot": "Shock Términos de Intercambio",
}


class HANKLiteBimonetarioModel(BaseDSGEModel):
    """M4: HANK-Lite Bimonetario con Liquidez en Pesos, MPC Elevada y Pass-Through Dual."""

    def __init__(self):
        super().__init__(
            code="HANK_LITE",
            school_id="M4_HANK",
            short_name="4. HANK-Lite Bimonetario",
            name="HANK-LITE-AR (Liquidez en Pesos, Portafolio Bimonetario y Pass-Through de Brecha)",
            description=(
                "Aproximación en espacio de estados con saldos líquidos en pesos, alta propensión marginal a "
                "consumir transferencias/liquidez y pass-through a inflación núcleo sensible a la brecha CCL."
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
        n, k = self.n_states, self.n_shocks
        F = np.zeros((n, n))
        G = np.zeros((n, n))
        H = np.zeros((n, n))
        M = np.zeros((n, k))

        mpc_m = float(p.get("mpc_m", 0.22))
        kappa_b = float(p.get("kappa_b", 0.18))
        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.85)
        s_m_bop = 0.18 * elas_imp
        theta_qf = float(p.get("theta_qf", 0.10))

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.94 - b_lag)))

        # Ec 0: Curva IS Intertemporal HANK (MPC elevada sobre m_liq y transferencias fiscales)
        G[0, 0] = 1.0
        F[0, 0] = -0.28
        H[0, 0] = -0.46
        G[0, 1] = -mpc_m                       # +mpc_m * m_liq (expansión de liquidez real impulsa consumo)
        G[0, 7] = 1.25 * p["alpha_r"]          # restricción crediticia + sustitución intertemporal
        G[0, 2] = 0.025                        # incertidumbre de brecha frena consumo interno
        G[0, 5] = -p["alpha_q"]                # efecto hoja de balance / licuación cambiaria directa
        H[0, 5] = 0.65 * min(float(p["alpha_q"]), 0.0)
        G[0, 9] = -1.45 * p["alpha_fisc"]      # MPC elevada sobre transferencias fiscales
        G[0, 10] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Dinámica de Liquidez Real Transaccional en Pesos (m_liq): apretón monetario y salto FX contraen m_liq
        G[1, 1] = 1.0
        H[1, 1] = -0.58
        G[1, 0] = -0.28                        # demanda transaccional de dinero
        G[1, 7] = 0.26                         # suba de tasa de política contrae liquidez transaccional y crédito
        G[1, 4] = 0.10                         # alta inflación núcleo erosiona liquidez real
        G[1, 2] = 0.12                         # suba de brecha CCL drena liquidez en pesos hacia el dólar
        G[1, 5], H[1, 5] = 0.22, -0.22         # salto cambiario licúa inmediatamente saldos reales en pesos
        G[1, 9] = -0.18                        # inyección primaria por impulso fiscal
        H[1, 6] = -0.30 * theta_qf             # emisión endógena rezagada por intereses de pasivos BCRA
        M[1, 1] = -1.0  # eps_m

        # Ec 2: Portafolio Bimonetario / Brecha CCL
        G[2, 2] = 1.0
        H[2, 2] = -0.60
        F[2, 2] = -0.22
        G[2, 7] = 0.48                         # mayor tasa real en pesos comprime brecha
        G[2, 8] = -0.90                        # mayor EMBI impulsa dolarización de portafolio
        G[2, 1] = 0.14                         # remonetización genuina reduce presión sobre CCL
        G[2, 5] = 0.28                         # sinceramiento del TCR oficial reduce brecha
        G[2, 9] = -0.16                        # expansión fiscal/cuasifiscal presiona brecha
        M[2, 2] = -1.0  # eps_b

        # Ec 4: Inflación Núcleo con inercia >= 0.45 y Pass-Through Ponderado (Oficial + Brecha CCL)
        pt_off = (1.0 - 0.42 * w_b) * p["kappa_q"]
        pt_brecha = (0.65 + w_b) * kappa_b
        G[4, 4], F[4, 4], H[4, 4] = 1.0, -b_lead, -b_lag
        G[4, 0] = -p["kappa_y"]
        G[4, 5], H[4, 5] = -pt_off, 0.45 * pt_off
        G[4, 2], H[4, 2] = -pt_brecha, pt_brecha
        M[4, 3] = -1.0  # eps_pi

        # Ec 3: Inflación General IPC Total agregando núcleo, inercia e incidencia transable
        G[3, 3] = 1.0
        G[3, 4] = -0.82
        H[3, 3] = -0.18
        G[3, 5] = -0.07

        # Ec 5: UIP Oficial
        gq_lead = min(p["gamma_q_lead"], 0.85)
        G[5, 5], F[5, 5], H[5, 5] = 1.0, -0.96 * gq_lead, -0.96 * (1.0 - gq_lead)
        G[5, 7] = p["gamma_r_diff"]
        G[5, 8] = -p["gamma_r_diff"]
        G[5, 2] = -0.04
        M[5, 4] = -1.0  # eps_q

        # Ec 6: Regla Monetaria BCRA
        G[6, 6], H[6, 6] = 1.0, -p["rho_i"]
        F[6, 3] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[6, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[6, 5] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[6, 5] = -1.0  # eps_i

        # Ec 7: Fisher
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # Ec 8: EMBI Endógeno sensible a déficit y drenaje importador BoP
        G[8, 8], H[8, 8] = 1.0, -p["rho_embi"]
        G[8, 9] = -p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        G[8, 0] = -0.12 * s_m_bop
        M[8, 6] = -1.0  # eps_embi

        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada (costo devengado i_{t-1} - pi_{t-1})
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        H[9, 6] = -0.55 * theta_qf
        H[9, 3] = 0.55 * theta_qf
        M[9, 7] = -1.0  # eps_fisc

        # Ec 10: Términos de Intercambio
        G[10, 10], H[10, 10] = 1.0, -p["rho_ext"]
        M[10, 8] = -1.0  # eps_tot

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_m"] ** 2,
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
        # 1: ipc_total
        D[1], Z[1, 3] = float(steady_state["pi_meta"]), 1.0
        # 2: ipc_nucleo
        D[2], Z[2, 4] = float(steady_state["pi_meta"]), 1.0
        # 3: brecha_ccl
        D[3], Z[3, 2] = float(steady_state["brecha_eq"]), 1.0
        # 4: tcr
        D[4], Z[4, 5] = float(steady_state["tcr_eq"]), float(steady_state["tcr_eq"]) / 100.0
        # 5: tasa_bcra
        D[5], Z[5, 6] = float(steady_state["r_neutral"] + steady_state["pi_meta"]), 1.0
        # 6: embi
        D[6], Z[6, 8] = float(steady_state["embi_eq"]), 100.0
        # 7: fisc_primario
        D[7], Z[7, 9] = float(steady_state["superavit_eq"]), -1.0
        # 8: tot
        D[8], Z[8, 10] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0

        return Z, D
