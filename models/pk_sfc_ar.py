"""
Escuela 5 (M5): PK-SFC-AR — Poskeynesiano / Estructuralista Latinoamericano de Puja
Distributiva y Restricción Externa Stop-and-Go (Kalecki / Pazos / Frenkel / Braun-Joy / Canitrot)
(N=11, M=10, K=10).
Expectativas predominantemente adaptativas (beta_lead <= 0.15), inflación por conflicto
distributivo y costos regulados/cambiarios, demanda interna Wage-Led y restricción externa.
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

PK_STATES = [
    "y_gap", "pi", "pi_reg", "w_real", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
]
PK_STATE_LABELS = {
    "y_gap": "Brecha Demanda Efectiva / PIB (%)",
    "pi": "Brecha Inflación por Conflicto y Costos (%)",
    "pi_reg": "Brecha Inflación Tarifas y Regulados (%)",
    "w_real": "Brecha Salario Real (%)",
    "q_gap": "Brecha Tipo de Cambio Real (%)",
    "res_var": "Flujo de Reservas Netas RIN (USD MM)",
    "i_nom": "Brecha Tasa Administrada BCRA (% TNA)",
    "r_real": "Brecha Tasa Real (%)",
    "embi": "Brecha Prima Soberana EMBI (100 pb)",
    "fisc": "Impulso Fiscal Kaldoriano (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
}
PK_OBS = [
    "pib_total", "ipc_total", "ipc_regulados", "salario_real", "tcr",
    "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
]
PK_SHOCKS = [
    "eps_y", "eps_pi", "eps_reg", "eps_w", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot",
]
PK_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Autónoma / Espíritus Animales",
    "eps_pi": "Shock Márgenes Kaleckianos / Puja",
    "eps_reg": "Shock Tarifazo / Precios Regulados",
    "eps_w": "Shock Paritarias / Reclamo Salarial",
    "eps_q": "Shock Devaluatorio / Corrida Cambiaria",
    "eps_res": "Shock Cuenta Externa / Reservas",
    "eps_i": "Shock Tasa Administrada BCRA",
    "eps_embi": "Shock Financiamiento Externo / EMBI",
    "eps_fisc": "Shock Gasto Público Primario",
    "eps_tot": "Shock Términos de Intercambio",
}


class PKSFCArgentinaModel(BaseDSGEModel):
    """M5: Poskeynesiano / Estructuralista con Puja Distributiva y Ciclo Stop-and-Go."""

    def __init__(self):
        super().__init__(
            code="PK_SFC",
            school_id="M5_PK_SFC",
            short_name="5. PostKeynesiano SFC",
            name="PK-SFC-AR (Puja Distributiva Kalecki-Frenkel & Stop-and-Go Externo)",
            description=(
                "Inflación estructuralista por inercia indexatoria, costos cambiarios, tarifas y brecha de "
                "aspiración salarial (beta_lead <= 0.15); demanda interna Wage-Led limitada por drenaje de reservas."
            ),
            color="#dc2626",
            state_names=PK_STATES,
            state_labels=PK_STATE_LABELS,
            obs_names=PK_OBS,
            shock_names=PK_SHOCKS,
            shock_labels=PK_SHOCK_LABELS,
        )

    def build_structural_matrices(
        self, p: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        n, k = self.n_states, self.n_shocks
        F = np.zeros((n, n))
        G = np.zeros((n, n))
        H = np.zeros((n, n))
        M = np.zeros((n, k))

        psi_1 = float(np.clip(p.get("psi_1", 0.62), 0.20, 0.82))
        psi_2 = float(p.get("psi_2", 0.34))
        psi_3 = float(p.get("psi_3", 0.18))
        psi_4 = float(p.get("psi_4", 0.24))
        alpha_w = float(p.get("alpha_w_pk", 0.30))
        zeta_res = float(p.get("zeta_res_q", 0.42))
        beta_lead_pk = min(0.10, float(p.get("beta_lead", 0.10)))  # estricto <= 0.15 según SPEC_TEORICA_AR.md

        # Normalizar suma psi_1 + beta_lead_pk + psi_3*0.25 para estabilidad secular
        if psi_1 + beta_lead_pk > 0.88:
            psi_1 = 0.88 - beta_lead_pk

        # Ec 0: Demanda Efectiva Wage-Led (Kalecki / Bhaduri-Marglin) + Impulso Fiscal
        G[0, 0] = 1.0
        H[0, 0] = -0.56
        F[0, 0] = -0.08
        G[0, 3] = -alpha_w                  # +alpha_w * w_real (expansión salarial impulsa consumo interno)
        G[0, 9] = -1.35 * p["alpha_fisc"]   # multiplicador fiscal keynesiano fuerte
        G[0, 7] = 0.06                      # baja sensibilidad de inversión/consumo a tasa de interés
        G[0, 4] = 0.14                      # -0.14 * q_gap (devaluación contractiva sobre consumo popular)
        G[0, 10] = -0.14
        M[0, 0] = -1.0  # eps_y

        # Ec 1: Inflación por Conflicto Distributivo y Costos:
        # pi_t = beta_pk E_t[pi_{t+1}] + psi_1 pi_{t-1} + psi_2 Delta e_t + psi_3 pi_reg_t + psi_4 (w_target_t - w_{t-1})
        # con w_target_t = 0.45 * y_gap_t (mayor empleo eleva aspiración salarial sindical)
        G[1, 1] = 1.0
        F[1, 1] = -beta_lead_pk
        H[1, 1] = -psi_1
        G[1, 4] = -psi_2                    # +psi_2 * q_t (costo cambiario directo)
        H[1, 4] = 0.40 * psi_2              # -0.40*psi_2 * q_{t-1}
        G[1, 2] = -psi_3                    # +psi_3 * pi_reg_t (incidencia tarifaria)
        G[1, 0] = -0.45 * psi_4             # +psi_4 * w_target(y_t)
        H[1, 3] = psi_4                     # -psi_4 * w_{t-1} (reclamo por pérdida salarial previa acelera inflación!)
        M[1, 1] = -1.0  # eps_pi

        # Ec 2: Inflación de Tarifas y Regulados (sensible a ajuste de subsidios fiscales y TCR)
        G[2, 2] = 1.0
        H[2, 2] = -0.52
        H[2, 1] = -0.24
        G[2, 4] = -0.18
        G[2, 9] = 0.32                      # consolidación fiscal (fisc < 0) sube tarifas (+0.32 * (-fisc))
        M[2, 2] = -1.0  # eps_reg

        # Ec 3: Salario Real Efectivo (paritarias escalonadas erosionadas por aceleración cambiaria/inflacionaria)
        G[3, 3] = 1.0
        H[3, 3] = -0.68
        G[3, 4], H[3, 4] = 0.38, -0.38      # -0.38 * Delta q_t
        G[3, 1], H[3, 1] = 0.14, -0.14      # -0.14 * Delta pi_t
        G[3, 0] = -p.get("gamma_w_y", 0.24)
        M[3, 3] = -1.0  # eps_w

        # Ec 4: Tipo de Cambio Real y Restricción Externa (Stop-and-Go: pérdida de reservas fuerza devaluación)
        G[4, 4] = 1.0
        H[4, 4] = -0.72
        F[4, 4] = -0.12
        G[4, 5] = zeta_res                  # -zeta_res * res_var (caída de reservas fuerza salto devaluatorio q_t > 0)
        G[4, 8] = -0.18                     # tensión soberana presiona el tipo de cambio
        G[4, 7] = 0.12
        M[4, 4] = -1.0  # eps_q

        # Ec 5: Flujo de Reservas Internacionales Netas SFC (expansión interna y salarial drena divisas)
        G[5, 5] = 1.0
        H[5, 5] = -0.38
        G[5, 0] = 0.30                      # -0.30 * y_gap (elasticidad ingreso de las importaciones)
        G[5, 3] = 0.16                      # -0.16 * w_real (consumo de transables/turismo drena divisas)
        G[5, 4] = -0.22                     # +0.22 * q_gap (mejora comercial por TCR alto)
        G[5, 10] = -0.18                    # +0.18 * tot_ext
        G[5, 8] = 0.08                      # suba del EMBI frena financiamiento externo
        M[5, 5] = -1.0  # eps_res

        # Ec 6: Regla Pragmática de Tasa Administrada BCRA (defensa externa y seguimiento parcial de inflación)
        G[6, 6], H[6, 6] = 1.0, -0.68
        G[6, 1] = -0.32 * 1.05
        G[6, 4] = -0.32 * 0.35
        G[6, 5] = 0.32 * 0.25               # caída de reservas lleva a suba defensiva de tasa
        M[6, 6] = -1.0  # eps_i

        # Ec 7: Tasa Real con expectativas adaptativas mixtas
        G[7, 7], G[7, 6] = 1.0, -1.0
        G[7, 1], F[7, 1] = 0.70, 0.30

        # Ec 8: Riesgo Soberano EMBI sensible a solvencia externa (reservas y TdI) y fiscal
        G[8, 8], H[8, 8] = 1.0, -p["rho_embi"]
        G[8, 9] = -0.80 * p["eta_fisc_embi"]
        G[8, 10] = p["eta_ext_embi"]
        G[8, 5] = p.get("eta_res_embi", 0.30)
        M[8, 7] = -1.0  # eps_embi

        # Ec 9: Regla Fiscal
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -p["rho_fisc"], p["tau_auto"]
        M[9, 8] = -1.0  # eps_fisc

        # Ec 10: Términos de Intercambio
        G[10, 10], H[10, 10] = 1.0, -p["rho_ext"]
        M[10, 9] = -1.0  # eps_tot

        Sigma_eps = np.diag([
            p["sig_y"] ** 2,
            p["sig_pi"] ** 2,
            p["sig_reg"] ** 2,
            p["sig_w"] ** 2,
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
        D[1], Z[1, 1] = float(steady_state["pi_meta"]), 1.0
        # 2: ipc_regulados
        D[2], Z[2, 2] = float(steady_state["pi_reg_eq"]), 1.0
        # 3: salario_real
        D[3], Z[3, 3] = float(steady_state["salario_real_eq"]), 1.0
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
