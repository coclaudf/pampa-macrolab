r"""
Escuela 6 (M6): TANK-BM-LAB — DSGE Bimonetario con Crédito y Mercado de Trabajo Dual
Extiende la arquitectura de 3 sectores (Servicios + Industria + Primario, 5 bloques IPC y
cierre Stock-Flujo Deuda/RIN) sin modificar los modelos existentes (`TANK_3S`, `TANK_MS`, `TANK_AR`).

Aporta dos bloques estructurales acoplados de forma parsimoniosa (ver `docs/SPEC_M6_TANK_BM_LAB.md`):
  1. Bloque Bimonetario y de Crédito (Cartera Pesos vs. Dólares):
     - Demanda real de pesos (`m2_real`, remonetización vs. huida del peso / velocidad de circulación),
       que alivia presión cambiaria en la UIP, comprime brecha y modera inflación núcleo.
     - Crédito privado real en pesos (`cred_ars`, nexo Tesoro-Bancos / crowding-out) y en dólares
       (`cred_usd`), actuando como acelerador financiero hacia Servicios, Industria y Primario.
     - Depósitos privados en dólares (`dep_usd`), separando dolarización dentro del sistema bancario
       (confianza doméstica y fondeo USD) de la fuga externa (FAE).
  2. Bloque de Mercado de Trabajo Dual (Formal vs. Informal / Cuentapropismo):
     - Empleo asalariado privado registrado SIPA (`emp_priv`, censal mensual) y empleo independiente
       Monotributo SIPA (`emp_mono`, absorción contracíclica ante destrucción de empleo formal).
     - Tasa de desocupación abierta EPH (`u_rate`, serie de cantidades sin sesgo de captación de ingresos).
     - Salario real informal (`w_inf`) tratado como ESTADO LATENTE ESTRUCTURAL (flexible y ligado a
       `y_serv`, `u_rate` y `q_gap`) para evitar contaminar el Filtro de Kalman con el rezago de 5 meses
       y el quiebre metodológico sin empalme del índice privado no registrado del INDEC.
     - Masa salarial real formal+informal acoplada al consumo Hand-to-Mouth (TANK) y holgura laboral
       acoplada a la Curva de Phillips de Servicios No Transables (`pi_nt`).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_BM_LAB_STATES = [
    "y_serv", "w_real", "brecha", "pi", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
    "y_prim", "g_pot", "y_ind", "pi_nt", "pi_t", "pi_core", "pi_reg",
    "d_pib", "rin_stock", "e_dot",
    # Bloque Bimonetario y Crédito (21..24)
    "m2_real", "cred_ars", "dep_usd", "cred_usd",
    # Bloque Mercado de Trabajo Dual (25..28)
    "emp_priv", "emp_mono", "u_rate", "w_inf",
]

TANK_BM_LAB_STATE_LABELS = {
    "y_serv": "Brecha Producto Servicios / No Transable Puro (63% VAB, %)",
    "w_real": "Brecha de Salario Real Formal RIPTE con Histéresis (%)",
    "brecha": "Brecha Financiera CCL vs Oficial (pp)",
    "pi": "Brecha Inflación Total (%)",
    "q_gap": "Brecha TCR Oficial (%)",
    "res_var": "Flujo de Reservas Netas RIN (USD MM)",
    "i_nom": "Brecha Tasa BCRA (% TNA)",
    "r_real": "Brecha Tasa Real Ex-Ante (%)",
    "embi": "Brecha Prima EMBI (100 pb)",
    "fisc": "Impulso Fiscal Primario (% PIB)",
    "tot_ext": "Brecha Términos de Intercambio (%)",
    "y_prim": "Brecha Producto Primario Agro/Energía/Minería (22% VAB, %)",
    "g_pot": "Tendencia Potencial Endógena (Histéresis %)",
    "y_ind": "Brecha Producto Industrial / Manufacturero (15% VAB, %)",
    "pi_nt": "Inflación Núcleo No Transable / Servicios (%)",
    "pi_t": "Inflación Núcleo Transable / Bienes (%)",
    "pi_core": "Inflación Núcleo Total (%)",
    "pi_reg": "Inflación Tarifas y Regulados (%)",
    "d_pib": "Brecha Deuda Pública Bruta / PIB (pp PIB)",
    "rin_stock": "Brecha Stock Reservas Netas RIN (USD MM)",
    "e_dot": "Brecha Depreciación Nominal Oficial (% anual.)",
    "m2_real": "Brecha Demanda Real de Pesos M2 Privado (% i.a.)",
    "cred_ars": "Brecha Crédito Privado Real en Pesos (% i.a.)",
    "dep_usd": "Brecha Depósitos Privados en Dólares (% i.a.)",
    "cred_usd": "Brecha Crédito Privado en Dólares (% i.a.)",
    "emp_priv": "Brecha Empleo Asalariado Privado SIPA (% i.a.)",
    "emp_mono": "Brecha Empleo Independiente Monotributo SIPA (% i.a.)",
    "u_rate": "Brecha Tasa de Desempleo EPH vs NAIRU (pp)",
    "w_inf": "Brecha Salario Real Informal Latente (%)",
}

TANK_BM_LAB_OBS = [
    "pib_total", "salario_real", "brecha_ccl", "ipc_total", "tcr",
    "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
    "pib_agro_min", "pib_no_transable", "pib_industria", "ipc_nucleo", "ipc_regulados",
    "ipc_bienes", "ipc_servicios", "rin_stock_bn", "deuda_pib", "dep_tc",
    "m2_real_var",
    "cred_ars_real_var", "dep_usd_var", "cred_usd_var",
    "emp_priv_var", "emp_mono_var", "tasa_desempleo",
]

TANK_BM_LAB_SHOCKS = [
    "eps_y", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot",
    "eps_agro", "eps_ind", "eps_reg", "eps_d",
    "eps_m", "eps_cred_ars", "eps_dep_usd", "eps_cred_usd",
    "eps_n", "eps_mono", "eps_u",
]

TANK_BM_LAB_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Interna Servicios / No Transable (%)",
    "eps_w": "Shock Salarial Paritario Formal (%)",
    "eps_b": "Shock Brecha Cambiaria CCL (pp)",
    "eps_pi": "Shock Costos / Puja Inflacionaria Núcleo (pp)",
    "eps_q": "Shock Cambiario / Devaluación Oficial (%)",
    "eps_res": "Shock Cuenta Financiera / Reservas (USD MM)",
    "eps_i": "Shock Tasa Política Monetaria BCRA (pp)",
    "eps_embi": "Shock Prima Riesgo Soberano EMBI (100 pb)",
    "eps_fisc": "Shock Impulso Fiscal Primario (% PIB)",
    "eps_tot": "Shock Términos de Intercambio (%)",
    "eps_agro": "Shock Oferta Agro / Energía / Minería (%)",
    "eps_ind": "Shock Oferta / Competitividad Industrial (%)",
    "eps_reg": "Shock Tarifas y Precios Regulados (% i.a.)",
    "eps_d": "Shock de Deuda / Valuación Soberana (% PIB)",
    "eps_m": "Shock Demanda de Pesos / Remonetización (M2, %)",
    "eps_cred_ars": "Shock Oferta/Demanda de Crédito en Pesos (%)",
    "eps_dep_usd": "Shock Confianza Cartera Depósitos USD (%)",
    "eps_cred_usd": "Shock Financiamiento Productivo USD (%)",
    "eps_n": "Shock Demanda Empleo Asalariado Formal SIPA (%)",
    "eps_mono": "Shock Empleo Independiente Monotributo (%)",
    "eps_u": "Shock Participación / Desempleo EPH (pp)",
}


class TANKBimonetaryLaborModel(BaseDSGEModel):
    def __init__(self):
        super().__init__(
            code="TANK_BM_LAB",
            school_id="M6_TANK_BM_LAB",
            short_name="6. TANK-BM-LAB (Bimonetario + Crédito + Laboral Dual)",
            name="M6: TANK-BM-LAB (3 Sectores + Demanda de Pesos/Crédito/USD + Empleo SIPA/EPH Dual)",
            description=(
                "Modelo de escalamiento M6 sobre arquitectura de 3 sectores: incorpora bloque bimonetario "
                "(M2 real, crédito privado en $ y US$, depósitos en US$) y mercado laboral dual "
                "(empleo asalariado SIPA, monotributo, desempleo EPH y salario informal latente) "
                "sin alterar TANK-3S."
            ),
            color="#0d9488",
            state_names=TANK_BM_LAB_STATES,
            state_labels=TANK_BM_LAB_STATE_LABELS,
            obs_names=TANK_BM_LAB_OBS,
            shock_names=TANK_BM_LAB_SHOCKS,
            shock_labels=TANK_BM_LAB_SHOCK_LABELS,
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
        # Participaciones sectoriales VAB (Servicios + Industria + Primario = 1)
        # ----------------------------------------------------------------------
        omega_prim = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.35))
        omega_ind = float(np.clip(p.get("omega_ind", 0.15), 0.08, 0.25))
        omega_serv = float(max(1.0 - omega_prim - omega_ind, 0.40))
        w_sum = omega_serv + omega_ind + omega_prim
        omega_serv /= w_sum
        omega_ind /= w_sum
        omega_prim /= w_sum
        w_urb_sum = max(omega_serv + omega_ind, 1e-6)
        w_serv_urb = omega_serv / w_urb_sum
        w_ind_urb = omega_ind / w_urb_sum

        omega_cpi_t = float(np.clip(p.get("omega_cpi_t", 0.45), 0.30, 0.60))
        omega_cpi_nt = 1.0 - omega_cpi_t

        # ----------------------------------------------------------------------
        # Parámetros microfundamentados Calvo (1983) - Galí & Gertler (1999)
        # ----------------------------------------------------------------------
        theta_calvo = float(np.clip(p.get("theta_calvo", 0.45), 0.30, 0.65))
        omega_index = float(np.clip(p.get("omega_index", 0.55), 0.40, 0.75))
        beta_disc = float(np.clip(p.get("beta_disc", 0.98), 0.90, 0.99))

        den_cg = theta_calvo + omega_index * (1.0 - theta_calvo * (1.0 - beta_disc))
        gamma_b_raw = omega_index / den_cg
        gamma_f_raw = (beta_disc * theta_calvo) / den_cg
        kappa_mc = ((1.0 - theta_calvo) * (1.0 - omega_index) * (1.0 - beta_disc * theta_calvo)) / den_cg

        gamma_b = float(np.clip(0.44 + 0.48 * (gamma_b_raw - 0.45) + 0.06 * (p.get("beta_lag", 0.52) - 0.52), 0.43, 0.70))
        gamma_f = float(np.clip(0.24 * gamma_f_raw * (p.get("beta_lead", 0.42) / 0.42), 0.04, 0.22))

        alpha_imp = float(p.get("alpha_imp", 0.40))
        alpha_w = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        gamma_costo = float(np.clip(0.65 * p.get("kappa_q", 0.26), 0.10, 0.65))

        kappa_y = float(np.clip(0.11 * p.get("kappa_y", 0.22), 0.018, 0.060))
        kappa_w = 0.04 * kappa_mc * alpha_w
        kappa_e = kappa_mc * alpha_imp + gamma_costo

        # ----------------------------------------------------------------------
        # Parámetros núcleo TANK, BoP, Industria y Política Monetaria
        # ----------------------------------------------------------------------
        lam = float(np.clip(p.get("lambda_htm", 0.45), 0.35, 0.55))
        rho_w = float(np.clip(0.74 * p.get("rho_w", 0.70), 0.38, 0.56))
        phi_e = float(np.clip(p.get("theta_w_q", 0.45), 0.30, 0.65))
        phi_y = float(np.clip(p.get("gamma_w_y", 0.20), 0.04, 0.28))
        rho_b = float(np.clip(p.get("rho_b", 0.62), 0.30, 0.68))
        beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
        ccl_scale = beta_ccl / 0.75

        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp
        theta_x = float(np.clip(p.get("eta_x_q", 0.14), 0.04, 0.28))
        eta_ind_q = float(np.clip(0.55 * p.get("eta_ind_q", 0.38), 0.10, 0.30))
        chi_j = 0.45 * float(np.clip(p.get("chi_costo", p.get("chi_j_bop", 0.048)), 0.020, 0.100))
        theta_qf = float(np.clip(p.get("theta_qf", 0.10), 0.02, 0.25))
        aq_drag = float(np.clip(1.6 * p["alpha_q"], -0.15, 0.15))

        rho_i_eff = float(np.clip(0.66 + 0.11 * p["rho_i"], 0.68, 0.76))
        phi_pi_eff = float(np.clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.06))
        rho_embi_eff = float(np.clip(0.85 * p["rho_embi"], 0.25, 0.66))
        rho_fisc_eff = float(np.clip(0.90 * p["rho_fisc"], 0.20, 0.66))
        rho_ext_eff = float(np.clip(1.08 * p["rho_ext"], 0.25, 0.82))

        # ----------------------------------------------------------------------
        # Parámetros Bloque 7 (M6: Bimonetarismo + Crédito + Laboral Dual)
        # ----------------------------------------------------------------------
        rho_m = float(np.clip(p.get("rho_m", 0.68), 0.20, 0.84))
        eta_q_m = float(np.clip(p.get("eta_q_m", 0.06), 0.0, 0.25))
        kappa_m_pi = float(np.clip(p.get("kappa_m_pi", 0.04), 0.0, 0.18))
        eta_cred_y = float(np.clip(p.get("eta_cred_y", 0.012), 0.0, 0.08))
        eta_cred_r = float(np.clip(p.get("eta_cred_r", 0.45), 0.05, 1.50))
        eta_dep_embi = float(np.clip(p.get("eta_dep_embi", 1.60), 0.20, 5.00))
        rho_n = float(np.clip(p.get("rho_n", 0.68), 0.25, 0.84))
        eta_n_y = float(np.clip(p.get("eta_n_y", 0.24), 0.05, 0.65))
        eta_mono_n = float(np.clip(p.get("eta_mono_n", 0.32), 0.0, 0.85))
        eta_u_n = float(np.clip(p.get("eta_u_n", 0.22), 0.05, 0.60))
        kappa_u_pi = float(np.clip(p.get("kappa_u_pi", 0.09), 0.0, 0.35))

        # ----------------------------------------------------------------------
        # Ec 0: Curva IS Servicios / No Transable Puro (y_serv, 63% VAB)
        # Acoplada a masa salarial formal+informal (TANK) y crédito real en pesos.
        # ----------------------------------------------------------------------
        ay_lead_t = float(np.clip(0.70 * (1.0 - lam) * p["alpha_y_lead"], 0.06, 0.18))
        ay_lag_t = float(np.clip(0.70 * p["alpha_y_lag"] + 0.12 * lam, 0.32, 0.56))
        hump_share = float(np.clip(p.get("hump_lag_share", 0.45), 0.0, 0.85))
        w_is_coef = 0.44 * lam * (alpha_w / 0.28)
        r_is_coef = 0.45 * float(np.clip(p["alpha_r"], 0.08, 0.35))

        G[0, 0] = 1.0
        F[0, 0] = -ay_lead_t
        H[0, 0] = -ay_lag_t
        G[0, 1] = -(1.0 - hump_share) * w_is_coef
        H[0, 1] = -hump_share * w_is_coef
        G[0, 25] = -0.05 * lam   # masa salarial formal (cantidades SIPA)
        G[0, 28] = -0.02 * lam   # ingreso real informal latente (HtM)
        G[0, 22] = -0.55 * eta_cred_y  # acelerador crédito privado en pesos
        H[0, 22] = -0.45 * eta_cred_y
        G[0, 13] = -0.20
        G[0, 7] = (1.0 - hump_share) * r_is_coef
        H[0, 7] = hump_share * r_is_coef
        G[0, 2] = 0.01 * (1.0 - lam)
        G[0, 4] = -aq_drag
        H[0, 4] = 0.70 * aq_drag
        G[0, 9] = -(1.0 + 0.45 * lam) * float(np.clip(p["alpha_fisc"], 0.12, 0.40))
        G[0, 17] = 0.025
        M[0, 0] = -1.0
        M[0, 3] = 0.06

        # ----------------------------------------------------------------------
        # Ec 1: Salario Real Formal (w_real, RIPTE) con Histéresis y Holgura EPH
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -rho_w
        G[1, 4] = phi_e
        H[1, 4] = -0.28 * phi_e
        G[1, 0] = -0.42 * phi_y * omega_serv
        G[1, 13] = -0.42 * phi_y * omega_ind
        G[1, 11] = -0.42 * phi_y * omega_prim
        G[1, 27] = 0.16   # holgura laboral (mayor desempleo modera paritarias formales)
        G[1, 7] = 0.32
        G[1, 3], H[1, 3] = 0.04, -0.04
        M[1, 1] = -1.0
        M[1, 3] = 0.14
        M[1, 12] = 0.06

        # ----------------------------------------------------------------------
        # Ec 2: Brecha Financiera CCL vs Oficial (con alivio por remonetización M2)
        # ----------------------------------------------------------------------
        kappa_fae = float(np.clip(p.get("fae_open_regime", 0.0), 0.0, 1.0))
        G[2, 2] = 1.0
        H[2, 2] = -0.78 * rho_b
        F[2, 2] = -0.10
        G[2, 7] = 0.52 * ccl_scale
        G[2, 8] = -0.65 * ccl_scale
        G[2, 4] = 0.14 * ccl_scale * (1.0 - 0.85 * kappa_fae)
        G[2, 9] = -0.18 * ccl_scale
        M[2, 2] = -1.0

        # ----------------------------------------------------------------------
        # Ec 3: Identidad Inflación Total CPI (pi = 0.80*pi_core + 0.20*pi_reg)
        # ----------------------------------------------------------------------
        omega_reg = 0.20
        G[3, 3] = 1.0
        G[3, 16] = -(1.0 - omega_reg)
        G[3, 17] = -omega_reg

        # ----------------------------------------------------------------------
        # Ec 4: UIP Oficial Administrada + Canal Bimonetario (Demanda de Pesos M2)
        # ----------------------------------------------------------------------
        kappa_fae = float(np.clip(p.get("fae_open_regime", 0.0), 0.0, 1.0))
        eta_q_embi = float(np.clip(p.get("eta_q_embi", 0.40), 0.0, 1.00))
        eta_q_r = float(np.clip(p.get("eta_q_r", 0.02), 0.0, 0.25))
        eta_q_rin = float(np.clip(p.get("eta_q_rin", 0.02), 0.0, 0.20))

        gq_eff = float(np.clip(0.38 * p["gamma_q_lead"], 0.19, 0.25))
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        rho_q_eff = 0.842 - 0.082 * kappa_fae
        G[4, 4] = 1.0
        F[4, 4] = -rho_q_eff * gq_eff
        H[4, 4] = -rho_q_eff * (1.0 - gq_eff)
        G[4, 7] = 0.08 * grd + kappa_fae * eta_q_r
        G[4, 8] = -(0.32 * grd + kappa_fae * eta_q_embi)
        G[4, 2] = -0.004
        G[4, 19] = 0.010 + kappa_fae * eta_q_rin
        G[4, 21] = eta_q_m  # remonetización (m2_real > 0) aprecia/estabiliza TCR; huida del peso deprecia
        M[4, 4] = -1.0

        # ----------------------------------------------------------------------
        # Ec 5: Sector Externo, Balanza Comercial y Cierre BoP + Depósitos USD
        # ----------------------------------------------------------------------
        eta_fae_embi = float(np.clip(p.get("eta_fae_embi", 0.80), 0.0, 1.20))
        eta_fae_r = float(np.clip(p.get("eta_fae_r", 0.035), 0.0, 0.15))
        bop_trade_scale = 1.0 - 0.50 * kappa_fae

        G[5, 5] = 1.0
        H[5, 5] = -0.32
        G[5, 0] = bop_trade_scale * s_m_bop * omega_serv
        G[5, 13] = bop_trade_scale * s_m_bop * omega_ind * 1.15
        G[5, 11] = bop_trade_scale * (s_m_bop * omega_prim - 0.12)
        G[5, 4] = bop_trade_scale * chi_j
        H[5, 4] = -bop_trade_scale * (chi_j + theta_x)
        G[5, 1] = bop_trade_scale * 0.04
        G[5, 7] = -kappa_fae * eta_fae_r
        G[5, 10] = -bop_trade_scale * 0.18
        G[5, 8] = 0.12 + kappa_fae * eta_fae_embi
        G[5, 9] = 0.42
        G[5, 23] = -0.025  # ingreso de depósitos USD fortalece liquidez y cuenta financiera
        M[5, 5] = -1.0

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA
        # ----------------------------------------------------------------------
        phi_y_eff = 0.008 * float(np.clip(p["phi_y"], 0.02, 0.60))
        G[6, 6], H[6, 6] = 1.0, -rho_i_eff
        F[6, 3] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[6, 0] = -(1.0 - rho_i_eff) * phi_y_eff * omega_serv
        G[6, 13] = -(1.0 - rho_i_eff) * phi_y_eff * omega_ind
        G[6, 11] = -(1.0 - rho_i_eff) * phi_y_eff * omega_prim
        G[6, 4] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[6, 6] = -1.0

        # ----------------------------------------------------------------------
        # Ec 7: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 8: Prima de Riesgo Soberano EMBI (Stock-Flujo Deuda/PIB + RIN)
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_embi_eff
        G[8, 9] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))
        G[8, 10] = p["eta_ext_embi"]
        G[8, 5] = 0.015
        G[8, 18] = -0.012
        G[8, 19] = 0.018
        M[8, 7] = -1.0

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        tau_a = 0.001 * p["tau_auto"]
        G[9, 9], H[9, 9] = 1.0, -rho_fisc_eff
        G[9, 0] = tau_a * omega_serv
        G[9, 13] = tau_a * omega_ind
        G[9, 11] = tau_a * omega_prim
        H[9, 6] = -0.0025 * theta_qf
        H[9, 3] = 0.0025 * theta_qf
        M[9, 8] = -1.0

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_ext_eff
        M[10, 9] = -1.0

        # ----------------------------------------------------------------------
        # Ec 11: Sector Transable Primario Agro / Energía / Minería (y_prim, 22% VAB)
        # ----------------------------------------------------------------------
        rho_prim = 0.65
        theta_tot_prim = float(np.clip(p.get("theta_tot_prim", 0.35), 0.10, 0.65))
        G[11, 11] = 1.0
        H[11, 11] = -rho_prim
        G[11, 10] = -theta_tot_prim
        H[11, 4] = -0.14
        G[11, 24] = -0.005  # prefinanciación exportaciones en USD (escalado a varianza % i.a.)
        M[11, 10] = -1.0

        # ----------------------------------------------------------------------
        # Ec 12: Tendencia Potencial Endógena / Histéresis (g_pot)
        # ----------------------------------------------------------------------
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5
        rho_g = float(np.clip(p.get("rho_g_pot", 0.86), 0.55, 0.89))
        eta_scar = float(np.clip(p.get("eta_scarring", 0.25), 0.0, 0.45))
        G[12, 12] = 1.0
        if endog_on:
            H[12, 12] = -rho_g
            H[12, 0] = -eta_scar * w_serv_urb
            H[12, 13] = -eta_scar * w_ind_urb
            M[12, 0] = -0.25 * eta_scar
        else:
            H[12, 12] = -0.50

        # ----------------------------------------------------------------------
        # Ec 13: Industria Manufacturera (y_ind, 15% VAB) + Canal Crédito ARS/USD
        # ----------------------------------------------------------------------
        rho_ind = 0.52
        G[13, 13] = 1.0
        H[13, 13] = -rho_ind
        G[13, 0] = -0.28
        G[13, 1] = -0.14 * lam * (alpha_w / 0.28)
        H[13, 1] = 0.06
        G[13, 7] = 0.55 * r_is_coef
        G[13, 8] = 0.08
        G[13, 2] = 0.015
        H[13, 17] = 0.035
        G[13, 4] = -0.50 * aq_drag
        H[13, 4] = -eta_ind_q
        G[13, 22] = -0.75 * eta_cred_y  # capital de trabajo bancario en pesos
        H[13, 22] = -0.50 * eta_cred_y
        G[13, 24] = -0.007              # financiamiento comercial en USD (escalado a varianza % i.a.)
        M[13, 11] = -1.0
        M[13, 3] = 0.06

        # ----------------------------------------------------------------------
        # Ec 14: Curva de Phillips No Transable / Servicios (pi_nt)
        # Incorpora holgura laboral (u_rate) y velocidad/demanda de pesos (m2_real).
        # ----------------------------------------------------------------------
        gamma_b_nt = float(np.clip(1.06 * gamma_b, 0.45, 0.74))
        gamma_f_nt = float(np.clip(0.90 * gamma_f, 0.04, 0.22))
        kb_scale = float(np.clip(p.get("kappa_b", 0.18) / 0.18, 0.2, 2.5))
        kappa_e_nt = 0.42 * kappa_e

        G[14, 14] = 1.0
        F[14, 14] = -gamma_f_nt
        H[14, 14] = -gamma_b_nt
        G[14, 0] = -1.15 * kappa_y
        G[14, 1] = -1.85 * kappa_w - 0.015 * alpha_w
        H[14, 1] = 0.08 * alpha_w
        G[14, 4] = -1.00 * kappa_e_nt
        H[14, 4] = 0.35 * kappa_e_nt
        G[14, 2] = -0.008 * kb_scale
        H[14, 17] = -0.09
        G[14, 21] = 0.70 * kappa_m_pi   # mayor demanda de pesos modera inflación servicios
        G[14, 27] = kappa_u_pi          # mayor desempleo EPH enfría inflación servicios
        M[14, 3] = -1.0

        # ----------------------------------------------------------------------
        # Ec 15: Curva de Phillips Núcleo Transable / Bienes (pi_t)
        # ----------------------------------------------------------------------
        gamma_b_t = float(np.clip(0.88 * gamma_b, 0.36, 0.64))
        gamma_f_t = float(np.clip(1.12 * gamma_f, 0.05, 0.25))
        kappa_e_t = 1.70 * kappa_e

        G[15, 15] = 1.0
        F[15, 15] = -gamma_f_t
        H[15, 15] = -gamma_b_t
        G[15, 13] = -0.85 * kappa_y
        G[15, 11] = -0.45 * kappa_y
        G[15, 1] = -0.60 * kappa_w
        H[15, 1] = 0.05 * alpha_w
        G[15, 4] = -1.00 * kappa_e_t
        H[15, 4] = 0.35 * kappa_e_t
        G[15, 2] = -0.022 * kb_scale
        H[15, 17] = -0.04
        G[15, 21] = 1.15 * kappa_m_pi   # remonetización / velocidad sobre bienes transables
        M[15, 3] = -1.0

        # ----------------------------------------------------------------------
        # Ec 16: Identidad Inflación Núcleo Total
        # ----------------------------------------------------------------------
        G[16, 16] = 1.0
        G[16, 14] = -omega_cpi_nt
        G[16, 15] = -omega_cpi_t

        # ----------------------------------------------------------------------
        # Ec 17: Tarifas y Precios Regulados
        # ----------------------------------------------------------------------
        G[17, 17] = 1.0
        H[17, 17] = -0.58
        H[17, 3] = -0.22
        G[17, 4] = -0.18 * kappa_e
        M[17, 12] = -1.0
        M[17, 3] = -0.20

        # ----------------------------------------------------------------------
        # Ec 18: Deuda Pública Bruta / PIB
        # ----------------------------------------------------------------------
        G[18, 18] = 1.0
        H[18, 18] = -0.78
        G[18, 9] = -0.95
        G[18, 4] = -0.35
        G[18, 7] = -0.12
        G[18, 0] = 0.30 * omega_serv
        G[18, 13] = 0.30 * omega_ind
        G[18, 11] = 0.30 * omega_prim
        M[18, 13] = -1.0

        # ----------------------------------------------------------------------
        # Ec 19: Stock-Flujo RIN
        # ----------------------------------------------------------------------
        G[19, 19] = 1.0
        H[19, 19] = -0.78
        G[19, 5] = -0.35

        # ----------------------------------------------------------------------
        # Ec 20: Depreciación Nominal Oficial (e_dot) + Pass-Through Directo
        # ----------------------------------------------------------------------
        G[20, 20] = 1.0
        H[20, 20] = -0.45
        M[20, 4] = -1.0

        kq_scale = float(np.clip(p.get("kappa_q", 0.26) / 0.26, 0.3, 2.0))
        G[14, 20] = -0.08 * kq_scale
        G[15, 20] = -0.26 * kq_scale

        # ======================================================================
        # BLOQUE BIMONETARIO Y CRÉDITO (Ecuaciones 21..24)
        # ======================================================================

        # Ec 21: Demanda Real de Pesos (M2 Privado Real, % i.a.)
        G[21, 21] = 1.0
        H[21, 21] = -rho_m
        G[21, 0] = -0.30 * omega_serv
        G[21, 13] = -0.30 * omega_ind
        G[21, 11] = -0.30 * omega_prim
        G[21, 7] = -0.25  # mayor tasa real incentiva tenencia de pesos / carry (3/3 stress tests OK en cepo y sin cepo)
        G[21, 8] = 0.65   # mayor EMBI gatilla huida del peso
        G[21, 20] = 0.12  # mayor depreciación nominal reduce demanda real de pesos
        M[21, 14] = -1.0  # eps_m

        # Ec 22: Crédito Privado Real en Pesos (nexo Tesoro-Bancos / crowding-out)
        G[22, 22] = 1.0
        H[22, 22] = -0.60
        G[22, 0] = -0.42 * w_serv_urb
        G[22, 13] = -0.42 * w_ind_urb
        G[22, 21] = -0.35       # fondeo bancario en pesos (M2)
        G[22, 7] = eta_cred_r   # tasa real frena crédito privado
        G[22, 8] = 0.80         # riesgo país encarece fondeo y contrae crédito
        G[22, 9] = 0.25         # déficit fiscal (fisc > 0) desplaza crédito privado (crowding-out)
        M[22, 15] = -1.0        # eps_cred_ars

        # Ec 23: Depósitos Privados en Dólares (confianza doméstica vs. fuga)
        G[23, 23] = 1.0
        H[23, 23] = -0.62
        G[23, 8] = eta_dep_embi  # suba de EMBI dispara retiro de argendólares
        G[23, 2] = 0.10          # tensión de brecha CCL erosiona confianza bancaria USD
        G[23, 5] = -0.30         # entradas de reservas refuerzan depósitos USD
        M[23, 16] = -1.0         # eps_dep_usd

        # Ec 24: Crédito Privado en Dólares (capacidad prestable USD + exportadores)
        G[24, 24] = 1.0
        H[24, 24] = -0.62
        G[24, 23] = -0.42  # fondeo directo desde depósitos privados USD
        G[24, 11] = -0.22  # demanda exportadora primaria
        G[24, 13] = -0.14  # demanda comercio exterior industrial
        G[24, 8] = 0.50    # riesgo soberano restringe líneas comerciales USD
        M[24, 17] = -1.0   # eps_cred_usd

        # ======================================================================
        # BLOQUE MERCADO DE TRABAJO DUAL (Ecuaciones 25..28)
        # ======================================================================

        # Ec 25: Empleo Asalariado Privado Registrado SIPA (% i.a.)
        G[25, 25] = 1.0
        H[25, 25] = -rho_n
        G[25, 0] = -eta_n_y * w_serv_urb
        G[25, 13] = -eta_n_y * w_ind_urb
        H[25, 1] = 0.04     # costo salarial real formal rezagado modera contratación
        G[25, 22] = -0.015  # acceso a crédito en pesos sostiene nóminas formales
        M[25, 18] = -1.0    # eps_n

        # Ec 26: Empleo Independiente Monotributo SIPA (% i.a.)
        # Absorbe contracíclicamente parte de la pérdida de empleo asalariado formal.
        G[26, 26] = 1.0
        H[26, 26] = -0.65
        G[26, 25] = eta_mono_n  # desplazamiento formal -> cuentapropismo
        G[26, 0] = -0.14        # demanda de servicios independientes
        M[26, 19] = -1.0        # eps_mono

        # Ec 27: Tasa de Desocupación Abierta EPH (desvío vs NAIRU en pp)
        G[27, 27] = 1.0
        H[27, 27] = -0.62
        G[27, 25] = eta_u_n          # Okun formal: +empleo SIPA -> -desempleo
        G[27, 26] = 0.08             # amortiguación parcial vía monotributo
        G[27, 0] = 0.07 * w_serv_urb
        G[27, 13] = 0.07 * w_ind_urb
        M[27, 20] = -1.0             # eps_u

        # Ec 28: Salario Real Informal (ESTADO LATENTE ESTRUCTURAL — flexible)
        G[28, 28] = 1.0
        H[28, 28] = -0.35
        G[28, 0] = -0.40   # altamente procíclico a actividad de servicios/no transables
        G[28, 27] = 0.25   # cae rápido cuando sube el desempleo
        G[28, 4] = 0.32    # licuación inmediata ante salto cambiario real
        G[28, 1] = -0.25   # arrastre parcial desde paritarias formales

        sig_m_eff = max(float(p.get("sig_m", 1.25)) * 8.0, 12.0)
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
            p.get("sig_agro", 2.8) ** 2,
            p.get("sig_ind", 2.2) ** 2,
            p.get("sig_reg", 2.2) ** 2,
            p.get("sig_d", 3.5) ** 2,
            sig_m_eff ** 2,
            p.get("sig_cred_ars", 16.0) ** 2,
            p.get("sig_dep_usd", 14.0) ** 2,
            p.get("sig_cred_usd", 18.0) ** 2,
            p.get("sig_n", 1.1) ** 2,
            p.get("sig_mono", 2.2) ** 2,
            p.get("sig_u", 0.75) ** 2,
        ])
        return F, G, H, M, Sigma_eps

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        Z = np.zeros((self.n_obs, self.n_states))
        D = np.zeros(self.n_obs)

        omega_prim = float(np.clip(p.get("omega_prim", 0.22), 0.10, 0.35))
        omega_ind = float(np.clip(p.get("omega_ind", 0.15), 0.08, 0.25))
        omega_serv = float(max(1.0 - omega_prim - omega_ind, 0.40))
        w_sum = omega_serv + omega_ind + omega_prim
        omega_serv /= w_sum
        omega_ind /= w_sum
        omega_prim /= w_sum
        w_non_prim = max(omega_serv + omega_ind, 1e-6)

        phi_y_ia = float(p.get("phi_y_ia", 1.0))
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5

        # 0: pib_total
        D[0] = float(steady_state["pib_pot_growth"])
        Z[0, 0] = phi_y_ia * omega_serv
        Z[0, 13] = phi_y_ia * omega_ind
        Z[0, 11] = phi_y_ia * omega_prim
        if endog_on:
            Z[0, 12] = 1.0
        # 1: salario_real (RIPTE formal)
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
        r_neutral_badlar = max(float(steady_state["r_neutral"]) - 3.0, 1.5)
        D[6], Z[6, 6] = r_neutral_badlar + float(steady_state["pi_meta"]), 1.0
        # 7: embi
        D[7], Z[7, 8] = float(steady_state["embi_eq"]), 100.0
        # 8: fisc_primario
        D[8], Z[8, 9] = float(steady_state["superavit_eq"]), -1.0
        # 9: tot
        D[9], Z[9, 10] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0
        # 10: pib_agro_min
        D[10], Z[10, 11] = float(steady_state.get("pib_prim_pot", 3.6)), phi_y_ia
        if endog_on:
            Z[10, 12] = 1.0
        # 11: pib_no_transable
        D[11] = float(steady_state.get("pib_dom_pot", 1.8))
        Z[11, 0] = phi_y_ia * (omega_serv / w_non_prim)
        Z[11, 13] = phi_y_ia * (omega_ind / w_non_prim)
        if endog_on:
            Z[11, 12] = 1.0
        # 12: pib_industria
        D[12] = float(steady_state.get("pib_ind_pot", steady_state.get("pib_dom_pot", 1.8)))
        Z[12, 13] = phi_y_ia
        if endog_on:
            Z[12, 12] = 1.0
        # 13: ipc_nucleo
        D[13], Z[13, 16] = float(steady_state["pi_meta"]), 1.0
        # 14: ipc_regulados
        D[14], Z[14, 17] = float(steady_state.get("pi_reg_eq", steady_state["pi_meta"])), 1.0
        # 15: ipc_bienes
        D[15], Z[15, 15] = float(steady_state.get("pi_bienes_eq", steady_state["pi_meta"])), 1.0
        # 16: ipc_servicios
        D[16], Z[16, 14] = float(steady_state.get("pi_servicios_eq", steady_state["pi_meta"])), 1.0
        # 17: rin_stock_bn
        D[17], Z[17, 19] = float(steady_state.get("rin_stock_eq", 8.0)), 1.0
        # 18: deuda_pib
        D[18], Z[18, 18] = float(steady_state.get("deuda_pib_eq", 70.0)), 1.0
        # 19: dep_tc
        D[19], Z[19, 20] = float(steady_state["pi_meta"]), 1.0
        # 20: m2_real_var (nativa en M6!)
        D[20], Z[20, 21] = float(steady_state.get("m2_real_eq", 4.0)), 1.0
        # 21..26: Observables nativas extendidas de M6 (Bimonetario + Laboral Dual)
        D[21], Z[21, 22] = float(steady_state.get("cred_ars_real_eq", 6.0)), 1.0
        D[22], Z[22, 23] = float(steady_state.get("dep_usd_eq", 4.0)), 1.0
        D[23], Z[23, 24] = float(steady_state.get("cred_usd_eq", 5.0)), 1.0
        D[24], Z[24, 25] = float(steady_state.get("emp_priv_eq", 1.2)), 1.0
        D[25], Z[25, 26] = float(steady_state.get("emp_mono_eq", 2.5)), 1.0
        D[26], Z[26, 27] = float(steady_state.get("nairu_eq", 7.5)), 1.0

        return Z, D


M6TANKBimonetaryLaborModel = TANKBimonetaryLaborModel
