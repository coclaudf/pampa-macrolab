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

        b_sum = p["beta_lag"] + p["beta_lead"]
        b_lag = p["beta_lag"] * (0.96 / b_sum) if b_sum > 0.96 else p["beta_lag"]
        b_lead = p["beta_lead"] * (0.96 / b_sum) if b_sum > 0.96 else p["beta_lead"]

        # Ec 0: Curva IS Intertemporal HANK (MPC elevada sobre m_liq y transferencias fiscales)
        G[0, 0] = 1.0
        F[0, 0] = -0.28
        H[0, 0] = -0.46
        G[0, 1] = -mpc_m                       # +mpc_m * m_liq (expansión de liquidez/crédito en pesos impulsa consumo)
        G[0, 7] = 0.85 * p["alpha_r"]          # efecto sustitución intertemporal amortiguado por restricción de liquidez
        G[0, 2] = 0.08                         # dolarización / brecha contrae consumo interno
        G[0, 5] = -p["alpha_q"]
        G[0, 9] = -1.45 * p["alpha_fisc"]      # MPC elevada sobre transferencias fiscales
        G[0, 10] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Dinámica de Liquidez Real en Pesos (m_liq): remonetización ante retorno real positivo y menor brecha
        G[1, 1] = 1.0
        H[1, 1] = -0.64
        G[1, 0] = -0.30                        # demanda transaccional de dinero
        G[1, 7] = -0.18                        # retorno real ex-ante positivo atrae saldos en pesos
        G[1, 4] = 0.10                         # alta inflación núcleo erosiona liquidez real
        G[1, 2] = 0.14                         # suba de brecha CCL drena liquidez en pesos hacia el dólar
        G[1, 9] = -0.18                        # inyección primaria por impulso fiscal
        M[1, 1] = -1.0  # eps_m

        # Ec 2: Portafolio Bimonetario / Brecha CCL
        G[2, 2] = 1.0
        H[2, 2] = -0.60
        F[2, 2] = -0.22
        G[2, 7] = 0.48                         # mayor tasa real en pesos comprime brecha
        G[2, 8] = -0.95                        # mayor EMBI impulsa dolarización de portafolio
        G[2, 1] = 0.14                         # remonetización reduce presión sobre CCL
        G[2, 5] = 0.30                         # unificación / suba del TCR oficial reduce brecha
        M[2, 2] = -1.0  # eps_b

        # Ec 4: Inflación Núcleo con Pass-Through Dual (Crawl Oficial + Variación de Brecha CCL)
        G[4, 4], F[4, 4], H[4, 4] = 1.0, -b_lead, -b_lag
        G[4, 0] = -p["kappa_y"]
        G[4, 5], H[4, 5] = -0.82 * p["kappa_q"], 0.42 * p["kappa_q"]
        G[4, 2], H[4, 2] = -kappa_b, kappa_b   # +kappa_b * (b_t - b_{t-1}): colapso de brecha compensa salto oficial
        M[4, 3] = -1.0  # eps_pi

        # Ec 3: Inflación General IPC Total agregando núcleo e inercia/tipo de cambio
        G[3, 3] = 1.0
        G[3, 4] = -0.84
        H[3, 3] = -0.16
        G[3, 5] = -0.05

        # Ec 5: UIP Oficial
        gq_lead = min(p["gamma_q_lead"], 0.85)
        G[5, 5], F[5, 5], H[5, 5] = 1.0, -0.96 * gq_lead, -0.96 * (1.0 - gq_lead)
        G[5, 7] = p["gamma_r_diff"]
        G[5, 8] = -p["gamma_r_diff"]
        G[5, 2] = -0.04
        M[5, 4] = -1.0  # eps_q

        # Ec 6: Regla Monetaria BCRA (responde a inflación esperada, brecha producto y TCR)
        G[6, 6], H[6, 6] = 1.0, -p["rho_i"]
        F[6, 3] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[6, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[6, 5] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[6, 5] = -1.0  # eps_i

        # Ec 7: Fisher
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # Ec 8: EMBI Endógeno
        G[8, 8], H[8, 8] = 1.0, -p["rho_embi"]
        G[8, 9] = -p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        M[8, 6] = -1.0  # eps_embi

        # Ec 9: Regla Fiscal
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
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
