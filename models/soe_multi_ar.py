"""
Escuela 2 (M2): SOE-MULTI-AR — Economía Pequeña y Abierta Multisectorial (N=11, M=10, K=9).
Desagrega PIB Primario Exportador (Agro/Energía Vaca Muerta/Minería, omega_prim=0.22) vs.
PIB Doméstico No Transable, con acumulación endógena de reservas netas y compresión de EMBI.
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

SOE_STATES = [
    "y_gap", "y_prim", "y_dom", "pi", "q_gap",
    "i_nom", "r_real", "embi", "fisc", "tot_ext", "res_var",
]
SOE_STATE_LABELS = {
    "y_gap": "Brecha PIB Total (%)",
    "y_prim": "Brecha PIB Primario Agro/Minería/Energía (%)",
    "y_dom": "Brecha PIB Doméstico / No Transable (%)",
    "pi": "Brecha Inflación Total (%)",
    "q_gap": "Brecha TCR Multilateral (%)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
    "res_var": "Brecha Acumulación Reservas Netas (USD MM)",
}
SOE_OBS = [
    "pib_total", "pib_agro_min", "pib_no_transable", "ipc_total",
    "tcr", "tasa_bcra", "embi", "fisc_primario", "tot", "reservas_netas_var",
]
SOE_SHOCKS = [
    "eps_y", "eps_agro", "eps_pi", "eps_q", "eps_i",
    "eps_embi", "eps_fisc", "eps_tot", "eps_res",
]
SOE_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Doméstica No Transable",
    "eps_agro": "Shock Climático / Energía Vaca Muerta",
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
                "Desagrega oferta exportadora primaria insensible a la tasa en pesos e impulsada por TdI y TCR, "
                "mercado interno sensible al crédito/fisco y acumulación endógena de reservas que reduce el EMBI."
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
        n, k = self.n_states, self.n_shocks
        F = np.zeros((n, n))
        G = np.zeros((n, n))
        H = np.zeros((n, n))
        M = np.zeros((n, k))

        omega = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.45))

        ay_sum = p["alpha_y_lag"] + p["alpha_y_lead"]
        ay_lag = p["alpha_y_lag"] * (0.95 / ay_sum) if ay_sum > 0.95 else p["alpha_y_lag"]
        ay_lead = p["alpha_y_lead"] * (0.95 / ay_sum) if ay_sum > 0.95 else p["alpha_y_lead"]

        b_lag = float(np.clip(p["beta_lag"], 0.45, 0.85))
        b_lead = float(np.clip(p["beta_lead"], 0.05, max(0.08, 0.96 - b_lag)))

        w_b = float(np.clip(p.get("omega_brecha_pt", 0.28), 0.05, 0.65))
        kappa_b = float(p.get("kappa_b", 0.18))
        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.85)
        imp_dom_coeff = max(0.18 * elas_imp, float(p.get("mu_imp_dom", 0.38)))
        theta_qf = float(p.get("theta_qf", 0.10))

        # Ec 0: Identidad PIB Total: y_gap = omega * y_prim + (1 - omega) * y_dom
        G[0, 0] = 1.0
        G[0, 1] = -omega
        G[0, 2] = -(1.0 - omega)

        # Ec 1: Oferta Primaria Exportadora (rezago biológico/extractivo al TCR y respuesta a TdI)
        G[1, 1] = 1.0
        H[1, 1] = -0.56
        G[1, 9] = -p.get("theta_tot_prim", 0.36)
        G[1, 4] = -0.04
        H[1, 4] = -0.14  # respuesta de cosecha/extracción con rezago al TCR competitivo
        M[1, 1] = -1.0   # eps_agro

        # Ec 2: Demanda Doméstica No Transable (contractiva de corto plazo ante salto cambiario — Díaz-Alejandro)
        dom_q_drag = max(0.16, 0.12 - 0.8 * min(float(p["alpha_q"]), 0.0))
        G[2, 2] = 1.0
        F[2, 2] = -ay_lead
        H[2, 2] = -ay_lag
        G[2, 6] = 1.20 * p["alpha_r"]      # -1.20*alpha_r * r_real
        G[2, 8] = -1.15 * p["alpha_fisc"]  # +1.15*alpha_fisc * fisc
        G[2, 4] = dom_q_drag               # contracción inmediata por costo reposición y licuación urbana
        G[2, 1] = -0.08                    # derrame moderado de renta primaria hacia servicios locales
        M[2, 0] = -1.0                     # eps_y

        # Ec 3: Curva de Phillips con inercia >= 0.45 y pass-through ponderado oficial + tensión cambiaria
        pt_off = (1.0 - 0.35 * w_b) * p["kappa_q"]
        pt_gap = 0.85 * w_b * kappa_b
        G[3, 3], F[3, 3], H[3, 3] = 1.0, -b_lead, -b_lag
        G[3, 2] = -p["kappa_y"]
        G[3, 4], H[3, 4] = -pt_off, 0.45 * pt_off
        G[3, 7], H[3, 7] = -pt_gap, 0.45 * pt_gap
        G[3, 9] = -0.05
        M[3, 2] = -1.0  # eps_pi

        # Ec 4: UIP con respaldo de acumulación de reservas comerciales
        gq_lead = min(p["gamma_q_lead"], 0.85)
        G[4, 4], F[4, 4], H[4, 4] = 1.0, -0.96 * gq_lead, -0.96 * (1.0 - gq_lead)
        G[4, 6] = p["gamma_r_diff"]
        G[4, 7] = -p["gamma_r_diff"]
        G[4, 10] = 0.12  # -0.12 * res_var (superávit externo estabiliza TCR)
        M[4, 3] = -1.0   # eps_q

        # Ec 5: Regla de Taylor BCRA
        G[5, 5], H[5, 5] = 1.0, -p["rho_i"]
        F[5, 3] = -(1.0 - p["rho_i"]) * p["phi_pi"]
        G[5, 0] = -(1.0 - p["rho_i"]) * p["phi_y"]
        G[5, 4] = -(1.0 - p["rho_i"]) * p["phi_q"]
        M[5, 4] = -1.0  # eps_i

        # Ec 6: Ecuación de Fisher
        G[6, 6], G[6, 5], F[6, 3] = 1.0, -1.0, 1.0

        # Ec 7: EMBI Endógeno reducido por acumulación de reservas (res_var) y superávit fiscal
        G[7, 7], H[7, 7] = 1.0, -p["rho_embi"]
        G[7, 8] = -p["eta_fisc_embi"]
        G[7, 9] = p["eta_ext_embi"]
        G[7, 10] = p.get("eta_res_embi", 0.30)  # -eta_res_embi * res_var
        M[7, 5] = -1.0  # eps_embi

        # Ec 8: Restricción Fiscal + Cuasifiscal con recaudación primaria y carga de pasivos BCRA
        G[8, 8], H[8, 8] = 1.0, -p["rho_fisc"]
        G[8, 0] = p["tau_auto"]
        G[8, 1] = 0.06
        H[8, 5] = -0.55 * theta_qf
        H[8, 3] = 0.55 * theta_qf
        M[8, 6] = -1.0  # eps_fisc

        # Ec 9: Términos de Intercambio
        G[9, 9], H[9, 9] = 1.0, -p["rho_ext"]
        M[9, 7] = -1.0  # eps_tot

        # Ec 10: Cierre Estricto de Balanza de Pagos (delta_nfa = res_var con elas_imp_y > 1.8)
        G[10, 10], H[10, 10] = 1.0, -0.35
        G[10, 1] = -0.28            # +0.28 * y_prim (exportaciones agro/energía/minería)
        G[10, 2] = imp_dom_coeff    # -s_M * elas_imp_y * y_dom (importaciones elásticas > 1.8)
        G[10, 4] = -0.06            # +0.06 * q_gap (ajuste comercial cambiario curva J de corto plazo)
        G[10, 9] = -0.18            # +0.18 * tot_ext (efecto precio exportador)
        G[10, 7] = 0.16             # -0.16 * embi (salida neta en cuenta financiera)
        G[10, 8] = 0.24             # -0.24 * fisc (drenaje directo por déficit gemelo)
        M[10, 8] = -1.0             # eps_res

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_agro"] ** 2,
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
        D[0] = float(steady_state["pib_pot_growth"])
        Z[0, 0] = 1.0
        # 1: pib_agro_min
        D[1] = float(steady_state["pib_prim_pot"])
        Z[1, 1] = 1.0
        # 2: pib_no_transable
        D[2] = float(steady_state["pib_dom_pot"])
        Z[2, 2] = 1.0
        # 3: ipc_total
        D[3] = float(steady_state["pi_meta"])
        Z[3, 3] = 1.0
        # 4: tcr
        D[4] = float(steady_state["tcr_eq"])
        Z[4, 4] = float(steady_state["tcr_eq"]) / 100.0
        # 5: tasa_bcra
        D[5] = float(steady_state["r_neutral"] + steady_state["pi_meta"])
        Z[5, 5] = 1.0
        # 6: embi
        D[6] = float(steady_state["embi_eq"])
        Z[6, 7] = 100.0
        # 7: fisc_primario
        D[7] = float(steady_state["superavit_eq"])
        Z[7, 8] = -1.0
        # 8: tot
        D[8] = float(steady_state["tot_eq"])
        Z[8, 9] = float(steady_state["tot_eq"]) / 100.0
        # 9: reservas_netas_var
        D[9] = float(steady_state["reservas_var_eq"])
        Z[9, 10] = 1.0

        return Z, D
