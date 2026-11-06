r"""
Escuela 4 (M4): HANK-LITE-AR — Heterogeneidad de Liquidez, Salario Real con Histéresis
y Portafolio Bimonetario en Espacio de Estados (inspirado en Auclert et al., 2021)
(N=13, M=11, K=11).

Incorpora:
- Saldos reales líquidos en pesos (`m_liq`) y dolarización de portafolio / brecha (`brecha`).
- Salario real (`w_real`) con inercia contractual e histéresis (`rho_w`), garantizando recuperación
  monótona y asintótica sin sobrepasar el nivel basal ante devaluaciones puras (`eps_q > 0`).
- UIP administrada sin sobreapreciación espuria de mediano plazo en `q_gap` (`rer`).
- Cierre estricto de Balanza de Pagos (`res_var` / `delta_nfa`) vinculado a la compresión
  de importaciones con elasticidad ingreso `eta_m >= 1.90`.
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
    """M4: HANK-Lite Bimonetario con Liquidez en Pesos, Histéresis Salarial y Cierre BoP."""

    def __init__(self):
        super().__init__(
            code="HANK_LITE",
            school_id="M4_HANK",
            short_name="4. HANK-Lite Bimonetario",
            name="HANK-LITE-AR (Liquidez en Pesos, Histéresis Salarial y Portafolio Bimonetario)",
            description=(
                "Aproximación en espacio de estados con saldos líquidos en pesos, histéresis salarial contractual, "
                "pass-through dual sensible a la brecha CCL y cierre externo con elasticidad importadora >= 1.9."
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
        kappa_b = float(p.get("kappa_b", 0.18))
        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        rho_w = float(np.clip(p.get("rho_w", 0.72), 0.45, 0.88))
        theta_w = float(p.get("theta_w_q", 0.42))
        psi_y = float(p.get("gamma_w_y", 0.20))
        rho_b = float(np.clip(p.get("rho_b", 0.62), 0.25, 0.88))

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp
        eta_x = float(p.get("eta_x_q", 0.16))
        theta_qf = float(p.get("theta_qf", 0.10))

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.94 - b_lag)))
        aq_drag = min(float(p["alpha_q"]), -0.05)

        # Ec 0: Curva IS Intertemporal HANK (MPC sobre m_liq, ingreso salarial y transferencias)
        G[0, 0] = 1.0
        F[0, 0] = -0.28
        H[0, 0] = -0.44
        G[0, 1] = -mpc_m                       # +mpc_m * m_liq (liquidez real impulsa consumo)
        G[0, 2] = -0.08                        # +0.08 * w_real (consumo de hogares restringidos)
        G[0, 9] = 1.25 * p["alpha_r"]          # apretón de tasa real enfría crédito y demanda
        G[0, 3] = 0.02                         # incertidumbre de brecha frena gasto privado
        G[0, 6] = -aq_drag                     # efecto hoja de balance contractivo en impacto
        H[0, 6] = 0.45 * aq_drag               # disipación gradual del freno cambiario
        G[0, 11] = -1.40 * p["alpha_fisc"]     # MPC elevada sobre transferencias fiscales
        G[0, 12] = -p["alpha_ext"]
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Liquidez Real Transaccional en Pesos (m_liq)
        G[1, 1] = 1.0
        H[1, 1] = -0.58
        G[1, 0] = -0.26
        G[1, 9] = 0.28                         # suba de tasa real contrae liquidez transaccional M1
        G[1, 5] = 0.12                         # inflación núcleo licúa saldos reales
        G[1, 3] = 0.10                         # suba de brecha drena demanda de pesos
        G[1, 6], H[1, 6] = 0.22, -0.22         # licuación cambiaria inmediata de saldos reales en pesos
        G[1, 11] = -0.18
        H[1, 8] = -0.28 * theta_qf
        M[1, 1] = -1.0  # eps_m

        # Ec 2: Salario Real (w_real) con Inercia Contractual e Histéresis (sin sobreimpulso post-devaluación)
        G[2, 2] = 1.0
        H[2, 2] = -rho_w
        G[2, 6] = theta_w                      # caída salarial ante salto del TCR
        H[2, 6] = -0.18 * theta_w              # indexación parcial amortiguada (< persistencia de q_gap)
        G[2, 0] = -psi_y                       # sensibilidad procíclica a demanda laboral
        G[2, 5] = 0.12                         # erosión del poder adquisitivo por inflación núcleo
        G[2, 9] = 0.14                         # enfriamiento de horas trabajadas por costo crediticio
        M[2, 2] = -1.0  # eps_w

        # Ec 3: Portafolio Bimonetario / Brecha CCL
        G[3, 3] = 1.0
        H[3, 3] = -0.85 * min(rho_b, 0.80)
        F[3, 3] = -0.24
        G[3, 9] = 0.32                         # tasa real en pesos comprime brecha
        G[3, 10] = -0.75                       # prima soberana EMBI amplía brecha
        G[3, 1] = 0.12                         # remonetización genuina modera CCL
        G[3, 6] = 0.16                         # sinceramiento oficial modera brecha sin sobreapreciar
        G[3, 11] = -0.18                       # expansión fiscal/cuasifiscal presiona dolarización
        M[3, 3] = -1.0  # eps_b

        # Ec 5: Inflación Núcleo con inercia >= 0.45 y Pass-Through Ponderado (variación de brecha y TCR)
        pt_off = (1.0 - 0.40 * w_b) * p["kappa_q"]
        pt_brecha = (0.60 + w_b) * kappa_b
        G[5, 5], F[5, 5], H[5, 5] = 1.0, -b_lead, -b_lag
        G[5, 0] = -p["kappa_y"]
        G[5, 6], H[5, 6] = -pt_off, 0.35 * pt_off
        G[5, 3], H[5, 3] = -pt_brecha, pt_brecha
        M[5, 4] = -1.0  # eps_pi

        # Ec 4: Inflación General IPC Total
        G[4, 4] = 1.0
        G[4, 5] = -0.84
        H[4, 4] = -0.16
        G[4, 6] = -0.06

        # Ec 6: UIP Oficial Administrada (determinada BK y sin sobreapreciación de mediano plazo)
        gq_eff = float(np.clip(p["gamma_q_lead"], 0.55, 0.82))
        G[6, 6] = 1.0
        F[6, 6] = -0.84 * gq_eff
        H[6, 6] = -0.84 * (1.0 - gq_eff)
        G[6, 9] = 0.22 * p["gamma_r_diff"]
        G[6, 10] = -0.70 * p["gamma_r_diff"]
        G[6, 3] = -0.015
        M[6, 5] = -1.0  # eps_q

        # Ec 7: Cierre Estricto de Balanza de Pagos (res_var / delta_nfa con elasticidad >= 1.90)
        G[7, 7] = 1.0
        H[7, 7] = -0.35
        G[7, 0] = s_m_bop                      # caída del PIB comprime importaciones y aporta RIN (> 0)
        G[7, 6] = -eta_x                       # mejora exportadora por competitividad cambiaria
        G[7, 12] = -0.18                       # términos de intercambio favorables
        G[7, 10] = 0.14                        # salida financiera por tensión soberana
        G[7, 11] = 0.38                        # filtración externa del déficit fiscal
        G[7, 3] = 0.03                         # goteo cambiario por brecha elevada
        M[7, 6] = -1.0  # eps_res

        # Ec 8: Regla Monetaria BCRA
        G[8, 8], H[8, 8] = 1.0, -p["rho_i"]
        F[8, 4] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[8, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[8, 6] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[8, 7] = -1.0  # eps_i

        # Ec 9: Ecuación de Fisher
        G[9, 9], G[9, 8], F[9, 4] = 1.0, -1.0, 1.0

        # Ec 10: EMBI Endógeno
        G[10, 10], H[10, 10] = 1.0, -p["rho_embi"]
        G[10, 11] = -p["eta_fisc_embi"]
        G[10, 12] = p["eta_ext_embi"]
        G[10, 7] = 0.02                        # acumulación de reservas comprime riesgo país
        M[10, 8] = -1.0  # eps_embi

        # Ec 11: Restricción Fiscal + Cuasifiscal Consolidada
        G[11, 11], H[11, 11], G[11, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        H[11, 8] = -0.55 * theta_qf
        H[11, 4] = 0.55 * theta_qf
        M[11, 9] = -1.0  # eps_fisc

        # Ec 12: Términos de Intercambio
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
