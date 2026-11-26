r"""
Escuela 3C (M3-3S): TANK-3S — Two-Agent New Keynesian 3 Sectores (Servicios + Industria + Primario)
Desdobla la actividad en tres bloques productivos con curvas propias y Phillips sectoriales diferenciadas:
  1. Sector No Transable Puro / Servicios y Construcción (y_serv, 63% VAB):
     gobernado por salario real HtM, tasa real ex-ante hump-shaped, política fiscal y hoja de balance.
  2. Sector Transable Industrial / Manufacturero (y_ind, 15% VAB):
     compite con importaciones; altamente sensible al nivel rezagado del TCR real (sustitución importadora),
     derrame de demanda doméstica (y_serv) y financiamiento de capital de trabajo (r_real).
  3. Sector Transable Primario Agro / Energía / Minería (y_prim, 22% VAB):
     tomador de precios internacionales, gobernado por TdI, TCR rezagado y oferta sectorial (eps_agro).

Además desdobla la inflación en Curva de Phillips No Transable (pi_nt, mayor rigidez e indexación salarial,
bajo pass-through directo) y Curva de Phillips Transable (pi_t, menor rigidez y alto pass-through cambiario),
agregadas en la inflación total (pi).
"""

from typing import Dict, Tuple
import numpy as np
from core.base_model import BaseDSGEModel

TANK_3S_STATES = [
    "y_serv", "w_real", "brecha", "pi", "q_gap",
    "res_var", "i_nom", "r_real", "embi", "fisc", "tot_ext",
    "y_prim", "g_pot", "y_ind", "pi_nt", "pi_t", "pi_core", "pi_reg",
    "d_pib", "rin_stock", "e_dot",
]
TANK_3S_STATE_LABELS = {
    "y_serv": "Brecha Producto Servicios / No Transable Puro (63% VAB, %)",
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
}
TANK_3S_OBS = [
    "pib_total", "salario_real", "brecha_ccl", "ipc_total", "tcr",
    "reservas_netas_var", "tasa_bcra", "embi", "fisc_primario", "tot",
    "pib_agro_min", "pib_no_transable", "pib_industria", "ipc_nucleo", "ipc_regulados",
    "ipc_bienes", "ipc_servicios", "rin_stock_bn", "deuda_pib", "dep_tc",
]
TANK_3S_SHOCKS = [
    "eps_y", "eps_w", "eps_b", "eps_pi", "eps_q",
    "eps_res", "eps_i", "eps_embi", "eps_fisc", "eps_tot", "eps_agro", "eps_ind", "eps_reg",
    "eps_d",
]
TANK_3S_SHOCK_LABELS = {
    "eps_y": "Shock Demanda Interna Servicios / No Transable (%)",
    "eps_w": "Shock Salarial Paritario / Costo Laboral (%)",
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
}


class TANK3SectorArgentinaModel(BaseDSGEModel):
    def __init__(self):
        super().__init__(
            code="TANK_3S",
            school_id="M3_TANK_3S",
            short_name="3C. TANK-3S (3 Sectores + 5 IPC + Stock-Flujo)",
            name="TANK-3S 3 Sectores (Servicios + Industria + Primario, 5 Bloques IPC y Cierre Stock-Flujo Deuda/RIN)",
            description=(
                "Extiende TANK-2S separando la Industria Manufacturera (15% VAB, sensible al TCR y sustitución importadora) "
                "de Servicios No Transables puros (63% VAB) y Sector Primario (22% VAB), con Curvas de Phillips observables "
                "para Bienes Transables, Servicios No Transables y Regulados, y cierre Stock-Flujo de Deuda/PIB y RIN."
            ),
            color="#7c3aed",
            state_names=TANK_3S_STATES,
            state_labels=TANK_3S_STATE_LABELS,
            obs_names=TANK_3S_OBS,
            shock_names=TANK_3S_SHOCKS,
            shock_labels=TANK_3S_SHOCK_LABELS,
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
        # Renormalizar por seguridad numérica
        w_sum = omega_serv + omega_ind + omega_prim
        omega_serv /= w_sum
        omega_ind /= w_sum
        omega_prim /= w_sum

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
        # Parámetros TANK, BoP, Industria y Política Monetaria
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
        # Ec 0: Curva IS Servicios / No Transable Puro (y_serv, 63% VAB)
        # Gobernada por salario real HtM, arrastre manufacturero (comercio/logística/B2B),
        # tasa real hump-shaped, fiscal y hoja de balance en t=0.
        # ----------------------------------------------------------------------
        ay_lead_t = float(np.clip(0.70 * (1.0 - lam) * p["alpha_y_lead"], 0.06, 0.18))
        ay_lag_t = float(np.clip(0.70 * p["alpha_y_lag"] + 0.12 * lam, 0.32, 0.56))
        hump_share = float(np.clip(p.get("hump_lag_share", 0.45), 0.0, 0.85))
        w_is_coef = 0.50 * lam * (alpha_w / 0.28)
        # Elasticidad tasa real calibrada a baja profundización crediticia argentina (~10% crédito/PIB)
        r_is_coef = 0.45 * float(np.clip(p["alpha_r"], 0.08, 0.35))

        G[0, 0] = 1.0
        F[0, 0] = -ay_lead_t
        H[0, 0] = -ay_lag_t
        G[0, 1] = -(1.0 - hump_share) * w_is_coef
        H[0, 1] = -hump_share * w_is_coef
        G[0, 13] = -0.20  # arrastre de industria sobre comercio mayorista, transporte y servicios B2B
        G[0, 7] = (1.0 - hump_share) * r_is_coef
        H[0, 7] = hump_share * r_is_coef
        G[0, 2] = 0.01 * (1.0 - lam)
        G[0, 4] = -aq_drag
        H[0, 4] = 0.70 * aq_drag  # efecto hoja de balance concentrado en el salto cambiario (Δq_t), no castigo perpetuo por TCR alto
        G[0, 9] = -(1.0 + 0.45 * lam) * float(np.clip(p["alpha_fisc"], 0.12, 0.40))
        G[0, 17] = 0.025  # arrastre moderado de tarifas reguladas sobre ingreso disponible real
        M[0, 0] = -1.0  # eps_y (demanda servicios / no transable puro)
        M[0, 3] = 0.06  # erosión de poder adquisitivo ante shock de costos/oferta eps_pi

        # ----------------------------------------------------------------------
        # Ec 1: Salario Real (w_real) con Inercia Contractual e Histéresis
        # Responde a la demanda laboral agregada de los 3 sectores.
        # ----------------------------------------------------------------------
        G[1, 1] = 1.0
        H[1, 1] = -rho_w
        G[1, 4] = phi_e
        H[1, 4] = -0.28 * phi_e
        G[1, 0] = -0.45 * phi_y * omega_serv
        G[1, 13] = -0.45 * phi_y * omega_ind
        G[1, 11] = -0.45 * phi_y * omega_prim
        G[1, 7] = 0.32
        G[1, 3], H[1, 3] = 0.04, -0.04
        M[1, 1] = -1.0  # eps_w
        M[1, 3] = 0.14  # erosión salarial real ante sorpresa inflacionaria de costos eps_pi
        M[1, 12] = 0.06  # erosión salarial real ante shock tarifario eps_reg

        # ----------------------------------------------------------------------
        # Ec 2: Brecha Financiera CCL vs Oficial
        # ----------------------------------------------------------------------
        G[2, 2] = 1.0
        H[2, 2] = -0.68 * rho_b
        F[2, 2] = -0.10
        G[2, 7] = 0.48 * ccl_scale
        G[2, 8] = -0.65 * ccl_scale
        G[2, 4] = 0.14 * ccl_scale
        G[2, 9] = -0.22 * ccl_scale
        M[2, 2] = -1.0  # eps_b

        # ----------------------------------------------------------------------
        # Ec 3: Identidad Inflación Total CPI (pi = 0.80*pi_core + 0.20*pi_reg)
        # ----------------------------------------------------------------------
        omega_reg = 0.20
        G[3, 3] = 1.0
        G[3, 16] = -(1.0 - omega_reg)
        G[3, 17] = -omega_reg

        # ----------------------------------------------------------------------
        # Ec 4: UIP Oficial Administrada (con feedback de liquidez de Stock RIN
        # y canal cambiario endógeno ampliado en régimen sin cepo: fae_open_regime = 1.0)
        # Evidencia empírica Argentina 2016Q1-2019Q3 + 2025Q2-2026Q3 (R² = 0.55):
        #   - Sin cepo, +100 pb de EMBI deprecian ~+2,3% el TCR (vs ~0 con cepo).
        #   - La tasa real y la caída de RIN ganan tracción directa sobre el TCR.
        # Con fae_open_regime = 0.0 (default) preserva 100% compatibilidad con backtest con cepo.
        # ----------------------------------------------------------------------
        kappa_fae = float(np.clip(p.get("fae_open_regime", 0.0), 0.0, 1.0))
        eta_q_embi = float(np.clip(p.get("eta_q_embi", 0.40), 0.0, 1.00))
        eta_q_r = float(np.clip(p.get("eta_q_r", 0.02), 0.0, 0.25))
        eta_q_rin = float(np.clip(p.get("eta_q_rin", 0.02), 0.0, 0.20))

        gq_eff = float(np.clip(0.38 * p["gamma_q_lead"], 0.19, 0.25))
        grd = float(np.clip(p["gamma_r_diff"], 0.12, 0.45))
        rho_q_eff = 0.842 - 0.082 * kappa_fae  # sin cepo revierte más rápido tras overshooting (evid. 2016-19/2025-26)
        G[4, 4] = 1.0
        F[4, 4] = -rho_q_eff * gq_eff
        H[4, 4] = -rho_q_eff * (1.0 - gq_eff)
        G[4, 7] = 0.08 * grd + kappa_fae * eta_q_r
        G[4, 8] = -(0.32 * grd + kappa_fae * eta_q_embi)
        G[4, 2] = -0.004
        G[4, 19] = 0.010 + kappa_fae * eta_q_rin  # mayor stock de RIN aprecia/estabiliza TCR real; caída de RIN presiona devaluación
        M[4, 4] = -1.0  # eps_q

        # ----------------------------------------------------------------------
        # Ec 5: Sector Externo, Balanza Comercial y Cierre BoP con Curva J + FAE SPNF
        # En régimen sin cepo (fae_open_regime = 1.0), incorpora atesoramiento / salidas
        # de capitales del SPNF (calibrado con BCRA bal040 en 2016-2019 y 2025-2026):
        #   - Reescalado del bloque comercial a magnitudes reales de BoP argentina (0.50x)
        #     para evitar superávits irreales ante overshooting cambiario (+30% TCR en corridas).
        #   - Sensibilidad a riesgo país (+embi -> drenaje FAE en G[5,8], default 0.80 bn/100 pb).
        #   - Canal de arbitraje / carry de tasa real (+r_real -> frena atesoramiento en G[5,7]).
        #   - Nota: el canal de atraso cambiario (eta_fae_q = 0.11) se aplica de forma ASIMÉTRICA
        #     en core/backtest.py (solo cuando q_gap_{t-1} < 0) para no fabricar entradas falsas
        #     de capitales durante overshooting devaluatorio (q_gap > 0).
        # Con fae_open_regime = 0.0 (default) preserva 100% compatibilidad con backtest con cepo (2020-2025Q1).
        # ----------------------------------------------------------------------
        eta_fae_embi = float(np.clip(p.get("eta_fae_embi", 0.80), 0.0, 1.20))
        eta_fae_r = float(np.clip(p.get("eta_fae_r", 0.035), 0.0, 0.15))
        bop_trade_scale = 1.0 - 0.50 * kappa_fae

        G[5, 5] = 1.0
        H[5, 5] = -0.32
        G[5, 0] = bop_trade_scale * s_m_bop * omega_serv
        G[5, 13] = bop_trade_scale * s_m_bop * omega_ind * 1.15  # industria más intensiva en insumos importados
        G[5, 11] = bop_trade_scale * (s_m_bop * omega_prim - 0.12)
        G[5, 4] = bop_trade_scale * chi_j
        H[5, 4] = -bop_trade_scale * (chi_j + theta_x)
        G[5, 1] = bop_trade_scale * 0.04
        G[5, 7] = -kappa_fae * eta_fae_r
        G[5, 10] = -bop_trade_scale * 0.18
        G[5, 8] = 0.12 + kappa_fae * eta_fae_embi
        G[5, 9] = 0.42
        M[5, 5] = -1.0  # eps_res

        # ----------------------------------------------------------------------
        # Ec 6: Regla de Taylor BCRA (responde al PIB agregado de los 3 sectores)
        # ----------------------------------------------------------------------
        phi_y_eff = 0.008 * float(np.clip(p["phi_y"], 0.02, 0.60))
        G[6, 6], H[6, 6] = 1.0, -rho_i_eff
        F[6, 3] = -(1.0 - rho_i_eff) * phi_pi_eff
        G[6, 0] = -(1.0 - rho_i_eff) * phi_y_eff * omega_serv
        G[6, 13] = -(1.0 - rho_i_eff) * phi_y_eff * omega_ind
        G[6, 11] = -(1.0 - rho_i_eff) * phi_y_eff * omega_prim
        G[6, 4] = -(1.0 - rho_i_eff) * (0.005 * float(np.clip(p["phi_q"], 0.02, 0.60)))
        M[6, 6] = -1.0  # eps_i

        # ----------------------------------------------------------------------
        # Ec 7: Ecuación de Fisher
        # ----------------------------------------------------------------------
        G[7, 7], G[7, 6], F[7, 3] = 1.0, -1.0, 1.0

        # ----------------------------------------------------------------------
        # Ec 8: Prima de Riesgo Soberano EMBI (con cierre Stock-Flujo Deuda/PIB y Stock RIN)
        # ----------------------------------------------------------------------
        G[8, 8], H[8, 8] = 1.0, -rho_embi_eff
        G[8, 9] = -0.14 * float(np.clip(p["eta_fisc_embi"], 0.05, 0.80))
        G[8, 10] = p["eta_ext_embi"]
        G[8, 5] = 0.015
        G[8, 18] = -0.012  # +10 pp Deuda/PIB -> +12 pb EMBI (canal de solvencia)
        G[8, 19] = 0.018   # +10 USD MM stock RIN -> -18 pb EMBI (canal de liquidez externa)
        M[8, 7] = -1.0  # eps_embi

        # ----------------------------------------------------------------------
        # Ec 9: Restricción Fiscal + Cuasifiscal Consolidada
        # ----------------------------------------------------------------------
        tau_a = 0.001 * p["tau_auto"]
        G[9, 9], H[9, 9] = 1.0, -rho_fisc_eff
        G[9, 0] = tau_a * omega_serv
        G[9, 13] = tau_a * omega_ind
        G[9, 11] = tau_a * omega_prim
        H[9, 6] = -0.0025 * theta_qf  # menor peso cuasifiscal tras desarme de LELIQ/Pases
        H[9, 3] = 0.0025 * theta_qf
        M[9, 8] = -1.0  # eps_fisc

        # ----------------------------------------------------------------------
        # Ec 10: Términos de Intercambio
        # ----------------------------------------------------------------------
        G[10, 10], H[10, 10] = 1.0, -rho_ext_eff
        M[10, 9] = -1.0  # eps_tot

        # ----------------------------------------------------------------------
        # Ec 11: Sector Transable Primario Agro / Energía / Minería (y_prim, 22% VAB)
        # ----------------------------------------------------------------------
        rho_prim = 0.65
        theta_tot_prim = float(np.clip(p.get("theta_tot_prim", 0.35), 0.10, 0.65))
        G[11, 11] = 1.0
        H[11, 11] = -rho_prim
        G[11, 10] = -theta_tot_prim
        H[11, 4] = -0.14  # estímulo exportador rezagado del TCR real
        M[11, 10] = -1.0  # eps_agro

        # ----------------------------------------------------------------------
        # Ec 12: Tendencia Potencial Endógena / Histéresis (g_pot)
        # ----------------------------------------------------------------------
        endog_on = float(p.get("endog_trend_active", 0.0)) > 0.5
        rho_g = float(np.clip(p.get("rho_g_pot", 0.86), 0.55, 0.89))
        eta_scar = float(np.clip(p.get("eta_scarring", 0.25), 0.0, 0.45))
        G[12, 12] = 1.0
        if endog_on:
            H[12, 12] = -rho_g
            H[12, 0] = -eta_scar * (omega_serv / (omega_serv + omega_ind))
            H[12, 13] = -eta_scar * (omega_ind / (omega_serv + omega_ind))
            M[12, 0] = -0.25 * eta_scar
        else:
            H[12, 12] = -0.50

        # ----------------------------------------------------------------------
        # Ec 13: Curva Sectorial Industria Manufacturera (y_ind, 15% VAB)
        # Competidora de importaciones: fuerte canal de competitividad rezagada (eta_ind_q),
        # derrame de demanda doméstica (y_serv), financiamiento de capital de trabajo (r_real, embi),
        # fricción de insumos importados (brecha), costos energéticos/tarifarios (pi_reg) y hoja de balance t=0.
        # ----------------------------------------------------------------------
        rho_ind = 0.52
        G[13, 13] = 1.0
        H[13, 13] = -rho_ind
        G[13, 0] = -0.28  # arrastre de demanda interna de servicios/mercado interno
        G[13, 1] = -0.14 * lam * (alpha_w / 0.28)  # demanda HtM de bienes industriales
        H[13, 1] = 0.06  # costo salarial real rezagado sobre competitividad industrial
        G[13, 7] = 0.55 * r_is_coef  # financiamiento de capital de trabajo
        G[13, 8] = 0.08  # +100 pb EMBI -> -0.08 pp industria (encarece crédito comercial e insumos)
        G[13, 2] = 0.015  # +10 pp brecha CCL -> -0.15 pp industria (fricción/incertidumbre insumos importados)
        H[13, 17] = 0.035  # +10 pp tarifas/energía regulada -> -0.35 pp industria (costos energéticos)
        G[13, 4] = -0.50 * aq_drag  # impacto hoja de balance en t=0
        H[13, 4] = -eta_ind_q  # sustitución importadora / competitividad real en t-1
        M[13, 11] = -1.0  # eps_ind
        M[13, 3] = 0.06  # compresión de márgenes/capital de trabajo ante shock de costos eps_pi

        # ----------------------------------------------------------------------
        # Ec 14: Curva de Phillips No Transable / Servicios (pi_nt)
        # Mayor rigidez / indexación salarial, menor pass-through cambiario directo.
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
        H[14, 17] = -0.09  # efecto de segunda vuelta reforzado de tarifas/energía sobre servicios núcleo
        M[14, 3] = -1.0  # eps_pi (simétrico para preservar escala unitaria en pi_core)

        # ----------------------------------------------------------------------
        # Ec 15: Curva de Phillips Núcleo Transable / Bienes (pi_t)
        # Menor rigidez, alto pass-through cambiario directo y sensibilidad a brecha CCL.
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
        H[15, 17] = -0.04  # efecto de segunda vuelta de energía/combustibles sobre bienes transables
        M[15, 3] = -1.0  # eps_pi

        # ----------------------------------------------------------------------
        # Ec 16: Identidad Inflación Núcleo Total (pi_core = (1-omega_cpi_t)*pi_nt + omega_cpi_t*pi_t)
        # ----------------------------------------------------------------------
        G[16, 16] = 1.0
        G[16, 14] = -omega_cpi_nt
        G[16, 15] = -omega_cpi_t

        # ----------------------------------------------------------------------
        # Ec 17: Bloque Tarifas y Precios Regulados (pi_reg, 20% canasta IPC INDEC)
        # Persistencia propia de ciclos tarifarios, indexación parcial a IPC pasado,
        # componente cambiario acotado (energía/combustibles) y shock dedicado eps_reg.
        # ----------------------------------------------------------------------
        G[17, 17] = 1.0
        H[17, 17] = -0.58
        H[17, 3] = -0.22
        G[17, 4] = -0.18 * kappa_e
        M[17, 12] = -1.0  # eps_reg (shock dedicado de tarifas/regulados)
        M[17, 3] = -0.20  # arrastre menor ante shock de costos generalizado eps_pi

        # ----------------------------------------------------------------------
        # Ec 18: Dinámica Stock-Flujo de Deuda Pública Bruta / PIB (d_pib, pp PIB)
        # d_t = 0.78*d_{t-1} + 0.95*fisc_t + 0.35*q_gap_t + 0.12*r_real_t - 0.30*y_agg_t + eps_d
        # Captura el efecto déficit primario, valuación FX (~55% deuda en USD), costo real y denominador PIB.
        # ----------------------------------------------------------------------
        G[18, 18] = 1.0
        H[18, 18] = -0.78
        G[18, 9] = -0.95
        G[18, 4] = -0.35
        G[18, 7] = -0.12
        G[18, 0] = 0.30 * omega_serv
        G[18, 13] = 0.30 * omega_ind
        G[18, 11] = 0.30 * omega_prim
        M[18, 13] = -1.0  # eps_d (shock de deuda / valuación soberana)

        # ----------------------------------------------------------------------
        # Ec 19: Acumulación Stock-Flujo de Reservas Internacionales Netas (rin_stock, USD MM)
        # rin_t = 0.78*rin_{t-1} + 0.35*res_var_t
        # ----------------------------------------------------------------------
        G[19, 19] = 1.0
        H[19, 19] = -0.78
        G[19, 5] = -0.35

        # ----------------------------------------------------------------------
        # Ec 20: Depreciación Nominal Oficial (e_dot, % anual.) y Pass-Through Directo
        # Separa el salto/ancla nominal del dólar oficial respecto del shock de costos (eps_pi).
        # ----------------------------------------------------------------------
        G[20, 20] = 1.0
        H[20, 20] = -0.45
        M[20, 4] = -1.0  # eps_q entra directo en depreciación nominal oficial

        # Pass-through nominal directo a Phillips NT (Ec 14) y T (Ec 15)
        kq_scale = float(np.clip(p.get("kappa_q", 0.26) / 0.26, 0.3, 2.0))
        G[14, 20] = -0.08 * kq_scale
        G[15, 20] = -0.26 * kq_scale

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

        # 0: pib_total = pib_pot + phi_y_ia * (omega_serv*y_serv + omega_ind*y_ind + omega_prim*y_prim) + g_pot
        D[0] = float(steady_state["pib_pot_growth"])
        Z[0, 0] = phi_y_ia * omega_serv
        Z[0, 13] = phi_y_ia * omega_ind
        Z[0, 11] = phi_y_ia * omega_prim
        if endog_on:
            Z[0, 12] = 1.0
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
        # 6: tasa_bcra (mapeada a BADLAR: ancla real neutral ~1.5% TNA en vez de 4.5%)
        r_neutral_badlar = max(float(steady_state["r_neutral"]) - 3.0, 1.5)
        D[6], Z[6, 6] = r_neutral_badlar + float(steady_state["pi_meta"]), 1.0
        # 7: embi
        D[7], Z[7, 8] = float(steady_state["embi_eq"]), 100.0
        # 8: fisc_primario
        D[8], Z[8, 9] = float(steady_state["superavit_eq"]), -1.0
        # 9: tot
        D[9], Z[9, 10] = float(steady_state["tot_eq"]), float(steady_state["tot_eq"]) / 100.0
        # 10: pib_agro_min (VAB Transable Primario 22%)
        D[10], Z[10, 11] = float(steady_state.get("pib_prim_pot", 3.6)), phi_y_ia
        if endog_on:
            Z[10, 12] = 1.0
        # 11: pib_no_transable (VAB No Primario 78% = Servicios 63% + Industria 15%)
        D[11] = float(steady_state.get("pib_dom_pot", 1.8))
        Z[11, 0] = phi_y_ia * (omega_serv / w_non_prim)
        Z[11, 13] = phi_y_ia * (omega_ind / w_non_prim)
        if endog_on:
            Z[11, 12] = 1.0
        # 12: pib_industria (VAB Industria Manufacturera 15%, observable directa desde Base_de_datos.csv)
        D[12] = float(steady_state.get("pib_ind_pot", steady_state.get("pib_dom_pot", 1.8)))
        Z[12, 13] = phi_y_ia
        if endog_on:
            Z[12, 12] = 1.0
        # 13: ipc_nucleo (observable directa mapeada a pi_core)
        D[13], Z[13, 16] = float(steady_state["pi_meta"]), 1.0
        # 14: ipc_regulados (observable directa mapeada a pi_reg)
        D[14], Z[14, 17] = float(steady_state.get("pi_reg_eq", steady_state["pi_meta"])), 1.0
        # 15: ipc_bienes (observable directa mapeada a pi_t — Curva de Phillips Transable)
        D[15], Z[15, 15] = float(steady_state.get("pi_bienes_eq", steady_state["pi_meta"])), 1.0
        # 16: ipc_servicios (observable directa mapeada a pi_nt — Curva de Phillips No Transable)
        D[16], Z[16, 14] = float(steady_state.get("pi_servicios_eq", steady_state["pi_meta"])), 1.0
        # 17: rin_stock_bn (observable directa mapeada a rin_stock — Stock RIN_Neta_Tesoro USD MM)
        D[17], Z[17, 19] = float(steady_state.get("rin_stock_eq", 8.0)), 1.0
        # 18: deuda_pib (observable directa mapeada a d_pib — Deuda Pública Bruta % PIB)
        D[18], Z[18, 18] = float(steady_state.get("deuda_pib_eq", 70.0)), 1.0
        # 19: dep_tc (depreciación nominal oficial anualizada mapeada a e_dot)
        D[19], Z[19, 20] = float(steady_state["pi_meta"]), 1.0

        return Z, D


M3TANK3SectorModel = TANK3SectorArgentinaModel
