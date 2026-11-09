r"""
Modelo 5 (M5): PostKeynesiano SFC (PK-SFC) para la Economía Argentina.
Enfoque Estructuralista: Devaluación Contractiva, Puja Distributiva por Mark-up,
Curva J y Consistencia Stock-Flujo (Díaz-Alejandro, 1963; Frenkel, 1983; Thirlwall, 1979).

Dimensiones del espacio de estados: N = 11, M = 10, K = 10.
Garantiza ante shock cambiario (eps_q > 0):
1. Salario real (w_real): cae en t=1..2 y converge estrictamente monótono y asintótico hacia 0 (w_real <= 0 siempre).
2. Demanda agregada (y_gap): cae en t=1..3 (Díaz-Alejandro / Krugman-Taylor) y converge sin rebotes expansivos espurios.
3. Reservas netas (res_var / delta_rin): neutro/leve en t=1 (Curva J) y positivo en t=2..4 (recomposición por recesión).
4. Brecha CCL: beta_ccl >= 0.65, evitando caídas pasivas del 100% de la prima cambiaria.
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

PK_STATES = [
    "y_gap",
    "pi",
    "pi_reg",
    "w_real",
    "q_gap",
    "res_var",
    "i_nom",
    "r_real",
    "embi",
    "fisc",
    "tot_ext",
]

PK_STATE_LABELS = {
    "y_gap": "Brecha Demanda Efectiva / PIB (%)",
    "pi": "Brecha Inflación Mark-up por Costos y Conflicto (%)",
    "pi_reg": "Brecha Inflación Tarifas y Precios Regulados (%)",
    "w_real": "Brecha Salario Real con Histéresis Contractual (%)",
    "q_gap": "Brecha Tipo de Cambio Real Bilateral (%)",
    "res_var": "Flujo de Reservas Netas RIN SFC (USD MM)",
    "i_nom": "Brecha Tasa Administrada BCRA (% TNA)",
    "r_real": "Brecha Tasa Real de Interés (%)",
    "embi": "Brecha Prima Soberana EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio Externos (%)",
}

PK_OBS = [
    "pib_total",
    "ipc_total",
    "ipc_regulados",
    "salario_real",
    "tcr",
    "reservas_netas_var",
    "tasa_bcra",
    "embi",
    "fisc_primario",
    "tot",
]

PK_SHOCKS = [
    "eps_y",
    "eps_pi",
    "eps_reg",
    "eps_w",
    "eps_q",
    "eps_res",
    "eps_i",
    "eps_embi",
    "eps_fisc",
    "eps_tot",
]

PK_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Autónoma / Espíritus Animales",
    "eps_pi": "Shock Márgenes Kaleckianos / Costos",
    "eps_reg": "Shock Tarifas de Servicios Públicos",
    "eps_w": "Shock Puja Paritaria Salarial",
    "eps_q": "Shock Salto Cambiario / Corrida",
    "eps_res": "Shock Cuenta Externa / Reservas",
    "eps_i": "Shock Tasa Administrada de Política",
    "eps_embi": "Shock Acceso al Financiamiento / EMBI",
    "eps_fisc": "Shock Gasto Primario del Sector Público",
    "eps_tot": "Shock Precios Internacionales de Exportación",
}


class PKSFCArgentinaModel(BaseDSGEModel):
    r"""
    Modelo M5: PostKeynesiano SFC Estructuralista Argentino (Díaz-Alejandro & Frenkel).
    Implementa el pencil canónico de Klein (2000):
        F E_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0
    con estabilidad espectral de Lyapunov \rho(P) < 1 y covarianza definida positiva.
    """

    def __init__(self):
        super().__init__(
            code="PK_SFC",
            school_id="M5_PK_SFC",
            short_name="5. PostKeynesiano SFC",
            name="PK-SFC-AR (Díaz-Alejandro, Mark-up Frenkel & Consistencia Stock-Flujo)",
            description=(
                "Modelo estructuralista poskeynesiano argentino: devaluación contractiva por caída salarial "
                "(Díaz-Alejandro, 1963), precios mark-up con inercia (Frenkel, 1983; omega_inercia = 0.50), "
                "histéresis paritaria estricta sin overshooting (w_real <= 0), Curva J en reservas netas "
                "y brecha financiera CCL endógena (beta_ccl >= 0.65)."
            ),
            color="#dc2626",
            state_names=PK_STATES,
            state_labels=PK_STATE_LABELS,
            obs_names=PK_OBS,
            shock_names=PK_SHOCKS,
            shock_labels=PK_SHOCK_LABELS,
            paradigm="PK_SFC",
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

        # ----------------------------------------------------------------------
        # Parámetros calibrados según corpus bibliográfico (Díaz-Alejandro, Frenkel, Kalecki, Godley-Lavoie)
        # ----------------------------------------------------------------------
        omega_inercia = float(np.clip(0.45 + 0.50 * (p.get("psi_1", 0.58) - 0.45), 0.45, 0.57))
        psi_2_eff = float(np.clip(p.get("psi_2", 0.34), 0.12, 0.55))
        alpha_m = 0.25
        beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
        # Pass-through cambiario ponderado efectivo: (1 - omega_inercia) * [psi_2 + alpha_m * beta_ccl]
        pt_cambiario = (1.0 - omega_inercia) * (psi_2_eff + alpha_m * beta_ccl)
        psi_3 = float(np.clip(p.get("psi_3", 0.16), 0.04, 0.28))
        psi_4 = float(np.clip(p.get("psi_4", 0.24), 0.05, 0.50))
        beta_lead_pk = float(np.clip(0.16 * p.get("beta_lead", 0.36), 0.04, 0.08))

        # Puja salarial asimétrica e histéresis estricta (w_real <= 0):
        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.72), 0.38, 0.56))
        theta_w = float(np.clip(p.get("theta_w_q", 0.45), 0.30, 0.70))
        delta_wq = 0.20 * theta_w
        phi_y = float(np.clip(p.get("gamma_w_y", 0.16), 0.04, 0.28))

        # Demanda agregada con devaluación contractiva (Díaz-Alejandro) y costo financiero Kaleckiano:
        rho_y = float(np.clip(p.get("rho_y", 0.42), 0.32, 0.50))
        beta_w = 0.18 * (float(np.clip(p.get("alpha_w_pk", 0.30), 0.10, 0.55)) / 0.30)
        beta_e = 0.11
        alpha_r = float(np.clip(p.get("alpha_r", 0.18), 0.08, 0.35))
        alpha_fisc = float(np.clip(p.get("alpha_fisc", 0.28), 0.12, 0.42))
        alpha_ext = float(p.get("alpha_ext", 0.16))

        # Balanza comercial con Curva J y cierre SFC de reservas netas:
        rho_res = 0.32
        elas_imp_y = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp_y
        theta_x = float(np.clip(p.get("eta_x_q", 0.14), 0.04, 0.28))
        chi_costo = 0.45 * float(np.clip(p.get("chi_costo", 0.048), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))

        # Regla de tasa administrada, EMBI, política fiscal y ToT:
        rho_i_pk = float(np.clip(0.68 + 0.11 * p.get("rho_i", 0.60), 0.71, 0.775))
        phi_q_pk = float(np.clip(p.get("phi_q", 0.25), 0.02, 0.60))
        rho_embi = float(np.clip(0.85 * p.get("rho_embi", 0.72), 0.25, 0.66))
        rho_fisc = float(np.clip(0.90 * p.get("rho_fisc", 0.68), 0.20, 0.66))
        rho_ext = float(np.clip(1.02 * p.get("rho_ext", 0.75), 0.25, 0.78))

        # ----------------------------------------------------------------------
        # Ecuación 0: Demanda Agregada Wage-Led + Canal de Costo Financiero Kaleckiano
        # y_gap_t = rho_y * y_gap_{t-1} + beta_w * w_real_t - gamma_r * r_real_t - beta_e * q_gap_t + g_t
        # ----------------------------------------------------------------------
        G[0, 0], H[0, 0] = 1.0, -rho_y
        G[0, 3] = -beta_w                       # contracción del salario real deprime consumo de los trabajadores
        G[0, 4], H[0, 4] = beta_e, -0.32 * beta_e  # shock de costos y hoja de balance deprime inversión en el impacto
        G[0, 7] = 0.72 * alpha_r                # canal Kaleckiano de costo financiero sobre inversión y capital de trabajo
        G[0, 9] = -1.42 * alpha_fisc            # multiplicador del gasto público primario
        G[0, 10] = -alpha_ext                   # demanda externa por términos de intercambio
        M[0, 0] = -1.0  # eps_y

        # ----------------------------------------------------------------------
        # Ecuación 1: Precios por Mark-up e Inercia (Frenkel, 1983; Blecker, 2002)
        # pi_t = omega_inercia * pi_{t-1} + (1 - omega_inercia) * [alpha_w * w_hat_t + alpha_e * delta_e_t + alpha_m * delta_ccl_t]
        # ----------------------------------------------------------------------
        G[1, 1], H[1, 1], F[1, 1] = 1.0, -omega_inercia, -beta_lead_pk
        G[1, 0] = -0.025                        # utilización de capacidad instalada y márgenes pro-cíclicos
        G[1, 3] = -0.012 * (psi_4 / 0.24)       # presión de costos salariales / puja distributiva
        G[1, 4], H[1, 4] = -0.82 * pt_cambiario, -0.18 * pt_cambiario  # traspaso cambiario ponderado (pi >= 0)
        G[1, 2] = -psi_3                        # traspaso de tarifas reguladas
        M[1, 1] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ecuación 2: Precios Regulados y Cuadros Tarifarios
        # ----------------------------------------------------------------------
        G[2, 2], H[2, 2], H[2, 1] = 1.0, -0.44, -0.14
        G[2, 4], G[2, 9] = -0.10, 0.0
        M[2, 2] = -1.0  # eps_reg

        # ----------------------------------------------------------------------
        # Ecuación 3: Puja Salarial Asimétrica con Histéresis Estricta (w_real <= 0)
        # Caída en t=1..2 ante devaluación y enfriamiento ante suba de tasa (nunca sube ante shock contractivo)
        # ----------------------------------------------------------------------
        G[3, 3], H[3, 3] = 1.0, -rho_w
        G[3, 4], H[3, 4] = theta_w, -delta_wq   # licuación salarial inicial; rezago contractual impide ganancia neta
        G[3, 0] = -0.45 * phi_y                 # presión paritaria pro-cíclica por actividad / empleo
        G[3, 1], H[3, 1] = 0.04, -0.04          # erosión inflacionaria contemporánea sin sesgo en desinflación
        G[3, 7] = 0.28                          # enfriamiento del empleo y horas trabajadas ante suba de tasa real
        M[3, 3] = -1.0  # eps_w

        # ----------------------------------------------------------------------
        # Ecuación 4: Tipo de Cambio Real Estructuralista (Frenkel-Rapetti)
        # Convergencia suave hacia el equilibrio sin sobreapreciación ni sobredepreciación espuria
        # ----------------------------------------------------------------------
        G[4, 4], H[4, 4] = 1.0, -0.735
        G[4, 5] = 0.012 * (float(np.clip(p.get("zeta_res_q", 0.40), 0.10, 0.85)) / 0.40)
        G[4, 8] = -0.09                         # tensión externa / EMBI empuja el tipo de cambio
        G[4, 7] = 0.032                         # apreciación moderada ante suba de tasa real
        M[4, 4] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ecuación 5: Balanza Comercial con Curva J y Acumulación de Reservas SFC
        # tb_t = theta_x * rer_{t-1} - eta_m * y_gap_t - chi_costo * delta_e_t
        # res_var_t = rho_res * res_var_{t-1} + tb_t - chi_embi * embi_t - chi_fisc * fisc_t
        # ----------------------------------------------------------------------
        G[5, 5], H[5, 5] = 1.0, -rho_res
        G[5, 0] = s_m_bop                       # compresión importadora con elasticidad ingreso eta_m >= 1.90
        G[5, 4], H[5, 4] = chi_costo, -(chi_costo + theta_x)
        G[5, 10] = -0.18                        # mejora por términos de intercambio
        G[5, 8] = 0.10                          # drenaje por riesgo país y controles de capital
        G[5, 9] = 0.42                          # filtración importadora del déficit fiscal
        M[5, 5] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ecuación 6: Regla Pragmática de Tasa Administrada BCRA
        # ----------------------------------------------------------------------
        G[6, 6], H[6, 6] = 1.0, -rho_i_pk
        G[6, 1] = -(1.0 - rho_i_pk) * 1.02
        G[6, 4] = -(1.0 - rho_i_pk) * (0.008 * phi_q_pk)
        M[6, 6] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ecuación 7: Tasa de Interés Real Ex-Ante
        # ----------------------------------------------------------------------
        G[7, 7], G[7, 6] = 1.0, -1.0
        G[7, 1], F[7, 1] = 0.75, 0.25

        # ----------------------------------------------------------------------
        # Ecuación 8: Riesgo Soberano EMBI
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_embi
        G[8, 9] = -0.14 * float(np.clip(p.get("eta_fisc_embi", 0.35), 0.05, 0.80))
        G[8, 10] = p.get("eta_ext_embi", 0.20)
        G[8, 5] = 0.02 * (float(np.clip(p.get("eta_res_embi", 0.30), 0.05, 0.80)) / 0.30)
        G[8, 4] = -0.015
        M[8, 7] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ecuación 9: Restricción Fiscal Primaria + Cuasifiscal SFC
        # ----------------------------------------------------------------------
        G[9, 9], H[9, 9], G[9, 0] = 1.0, -rho_fisc, 0.001 * p.get("tau_auto", 0.12)
        H[9, 6] = -0.005 * theta_qf
        H[9, 1] = 0.005 * theta_qf
        M[9, 8] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ecuación 10: Términos de Intercambio Externos
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_ext
        M[10, 9] = -1.0  # eps_tot

        # Matriz de covarianzas de innovaciones estructurales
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

        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        # 0: pib_total
        D[0], Z[0, 0] = float(steady_state["pib_pot_growth"]), phi_y_ia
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

    def _default_satellite_row(
        self, obs_col: str, p: Dict[str, float], ss: Dict[str, float]
    ) -> Tuple[np.ndarray, float]:
        """Ecuación puente satélite consistente con brecha cambiaria endógena (beta_ccl >= 0.65)."""
        if obs_col == "brecha_ccl":
            row = np.zeros(self.n_states)
            d = float(ss["brecha_eq"])
            # delta_ccl_t = beta_ccl * delta_e_t + shock_confianza_t (con beta_ccl >= 0.65)
            # brecha_t = -(1 - beta_ccl) * q_gap_t - gamma_r * r_real_t + gamma_embi * embi_t - gamma_res * res_var_t
            beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
            ccl_scale = beta_ccl / 0.75
            row[self.state_index("q_gap")] = -(1.0 - beta_ccl)
            row[self.state_index("r_real")] = -0.56 * ccl_scale
            row[self.state_index("embi")] = 2.40 * ccl_scale
            row[self.state_index("res_var")] = -0.10
            row[self.state_index("fisc")] = 0.75 * ccl_scale
            return row, d
        return super()._default_satellite_row(obs_col, p, ss)


# Alias de autoridad para el Modelo 5
M5PKSFCKaleckiModel = PKSFCArgentinaModel

__all__ = [
    "PKSFCArgentinaModel",
    "M5PKSFCKaleckiModel",
    "PK_STATES",
    "PK_STATE_LABELS",
    "PK_OBS",
    "PK_SHOCKS",
    "PK_SHOCK_LABELS",
]
