"""
Catálogo centralizado de parámetros estructurales, priors bayesianos, anclas de estado
estacionario y regímenes de calibración para las 5 escuelas de PAMPA-MacroLab v3.0.
"""

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class ParamSpec:
    code: str
    name: str
    block: str
    default: float
    min_val: float
    max_val: float
    step: float
    prior_dist: str
    prior_mean: float
    prior_std: float
    estimate_default: bool
    help_text: str


PARAMETER_CATALOG: List[ParamSpec] = [
    # Bloque 1: Demanda Agregada (IS)
    ParamSpec("alpha_y_lag", "Persistencia de Actividad (Hábitos)", "1. Demanda Agregada (IS)", 0.55, 0.05, 0.90, 0.05, "Beta", 0.55, 0.12, True, "Inercia trimestral de la brecha del producto."),
    ParamSpec("alpha_y_lead", "Expectativas de Ingreso Futuro", "1. Demanda Agregada (IS)", 0.35, 0.05, 0.85, 0.05, "Beta", 0.35, 0.10, False, "Peso forward-looking en la ecuación de Euler."),
    ParamSpec("alpha_r", "Sensibilidad a la Tasa Real", "1. Demanda Agregada (IS)", 0.18, 0.02, 0.60, 0.02, "Gamma", 0.18, 0.07, True, "Impacto contractivo de la tasa real ex-ante sobre actividad."),
    ParamSpec("alpha_q", "Efecto Competitividad vs Hoja Balance TCR", "1. Demanda Agregada (IS)", -0.06, -0.35, 0.35, 0.02, "Normal", -0.06, 0.08, True, "Negativo = devaluación contractiva de corto plazo."),
    ParamSpec("alpha_fisc", "Multiplicador de Impulso Fiscal", "1. Demanda Agregada (IS)", 0.28, 0.02, 0.80, 0.02, "Gamma", 0.28, 0.10, True, "Traspaso del impulso fiscal primario a la demanda interna."),
    ParamSpec("alpha_ext", "Elasticidad a Términos de Intercambio", "1. Demanda Agregada (IS)", 0.16, 0.02, 0.50, 0.02, "Gamma", 0.16, 0.06, False, "Impacto del ciclo externo sobre la demanda agregada."),

    # Bloque 2: Oferta y Precios (Phillips)
    ParamSpec("beta_lag", "Inercia Inflacionaria / Indexación", "2. Oferta y Precios (Phillips)", 0.52, 0.10, 0.85, 0.02, "Beta", 0.52, 0.12, True, "Ponderación de la inflación pasada en contratos."),
    ParamSpec("beta_lead", "Expectativas Forward-Looking Inflación", "2. Oferta y Precios (Phillips)", 0.44, 0.05, 0.85, 0.02, "Beta", 0.44, 0.10, False, "Ponderación racional forward-looking de precios."),
    ParamSpec("kappa_y", "Pendiente de Phillips (Brecha PIB)", "2. Oferta y Precios (Phillips)", 0.22, 0.05, 0.70, 0.02, "Gamma", 0.22, 0.08, True, "Sensibilidad de la inflación al ciclo de actividad."),
    ParamSpec("kappa_q", "Pass-Through Cambiario Oficial", "2. Oferta y Precios (Phillips)", 0.26, 0.02, 0.75, 0.02, "Gamma", 0.26, 0.09, True, "Traspaso de depreciación cambiaria oficial a precios."),

    # Bloque 3: Mercado Cambiario y Riesgo País
    ParamSpec("gamma_q_lead", "Expectativas en Mercado Cambiario", "3. Mercado Cambiario y Riesgo País", 0.62, 0.15, 0.92, 0.02, "Beta", 0.62, 0.10, False, "Peso forward-looking en la paridad descubierta UIP."),
    ParamSpec("gamma_r_diff", "Sensibilidad TCR a Diferencial Tasas", "3. Mercado Cambiario y Riesgo País", 0.35, 0.05, 0.90, 0.05, "Gamma", 0.35, 0.10, False, "Respuesta cambiaria al retorno en pesos neto de EMBI."),
    ParamSpec("rho_embi", "Persistencia del Riesgo País (EMBI)", "3. Mercado Cambiario y Riesgo País", 0.72, 0.20, 0.95, 0.02, "Beta", 0.72, 0.10, False, "Autocorrelación trimestral de la prima soberana."),
    ParamSpec("eta_fisc_embi", "Sensibilidad Riesgo País al Déficit", "3. Mercado Cambiario y Riesgo País", 0.45, 0.05, 1.20, 0.05, "Gamma", 0.45, 0.15, True, "Aumento endógeno del EMBI ante deterioro fiscal."),
    ParamSpec("eta_ext_embi", "Alivio Riesgo País por Términos Interc.", "3. Mercado Cambiario y Riesgo País", 0.22, 0.02, 0.70, 0.02, "Gamma", 0.22, 0.08, False, "Compresión del EMBI por mejora externa."),

    # Bloque 4: Reglas de Política (BCRA y Tesoro)
    ParamSpec("rho_i", "Suavizamiento de Tasa (Smoothing)", "4. Reglas de Política (BCRA y Tesoro)", 0.60, 0.05, 0.90, 0.05, "Beta", 0.60, 0.12, True, "Inercia de la tasa nominal del BCRA."),
    ParamSpec("phi_pi", "Reacción de Taylor a la Inflación", "4. Reglas de Política (BCRA y Tesoro)", 1.55, 1.02, 3.00, 0.05, "Gamma", 1.55, 0.25, True, "Principio de Taylor (>1 para determinancia NK)."),
    ParamSpec("phi_y", "Reacción de Taylor a Brecha Producto", "4. Reglas de Política (BCRA y Tesoro)", 0.30, 0.02, 1.20, 0.05, "Gamma", 0.30, 0.12, False, "Respuesta anticíclica de tasa de interés."),
    ParamSpec("phi_q", "Intervención / Miedo a Flotar (TCR)", "4. Reglas de Política (BCRA y Tesoro)", 0.25, 0.02, 1.20, 0.05, "Gamma", 0.25, 0.10, True, "Suba defensiva de tasa ante salto cambiario."),
    ParamSpec("rho_fisc", "Persistencia del Impulso Fiscal", "4. Reglas de Política (BCRA y Tesoro)", 0.68, 0.10, 0.95, 0.02, "Beta", 0.68, 0.10, False, "Inercia del resultado fiscal primario."),
    ParamSpec("tau_auto", "Estabilizador Fiscal Automático", "4. Reglas de Política (BCRA y Tesoro)", 0.12, 0.02, 0.50, 0.02, "Gamma", 0.12, 0.05, False, "Sensibilidad cíclica de la recaudación."),
    ParamSpec("rho_ext", "Persistencia Términos de Intercambio", "4. Reglas de Política (BCRA y Tesoro)", 0.75, 0.20, 0.95, 0.02, "Beta", 0.75, 0.10, False, "Autocorrelación del índice de términos de intercambio."),

    # Bloque 5: Heterogeneidad Sectorial, Financiera y Distributiva (Escuelas M2-M5)
    ParamSpec("omega_prim", "Ponderación PIB Primario (SOE-Multi)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.22, 0.10, 0.40, 0.01, "Beta", 0.22, 0.04, False, "Peso de Agro, Energía (Vaca Muerta) y Minería en el PIB total."),
    ParamSpec("theta_tot_prim", "Elasticidad Agro/Minería a TdI (SOE)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.36, 0.05, 0.80, 0.02, "Gamma", 0.36, 0.10, False, "Expansión primaria ante suba de términos de intercambio."),
    ParamSpec("mu_imp_dom", "Drenaje Importador Doméstico (SOE)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.28, 0.05, 0.70, 0.02, "Gamma", 0.28, 0.08, False, "Sensibilidad de importaciones/reservas a la demanda interna."),
    ParamSpec("eta_res_embi", "Compresión EMBI por Reservas (SOE/PK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.30, 0.05, 0.80, 0.02, "Gamma", 0.30, 0.10, False, "Baja del riesgo soberano por acumulación de RIN."),
    ParamSpec("lambda_htm", "Cuota Agentes Hand-to-Mouth (TANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.45, 0.35, 0.55, 0.01, "Beta", 0.45, 0.05, False, "Fracción de trabajadores sin acceso a suavización financiera."),
    ParamSpec("theta_w_q", "Licuación Salarial por Salto TCR (TANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.42, 0.10, 0.85, 0.02, "Gamma", 0.42, 0.12, False, "Caída del salario real de corto plazo ante salto devaluatorio."),
    ParamSpec("gamma_w_y", "Elasticidad Cíclica Salarial (TANK/PK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.24, 0.05, 0.60, 0.02, "Gamma", 0.24, 0.08, False, "Recuperación salarial inducida por menor desempleo."),
    ParamSpec("mpc_m", "MPC sobre Liquidez en Pesos (HANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.22, 0.05, 0.55, 0.02, "Gamma", 0.22, 0.07, False, "Propensión marginal a consumir saldos reales líquidos."),
    ParamSpec("kappa_b", "Pass-Through de Brecha CCL (HANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.18, 0.02, 0.55, 0.02, "Gamma", 0.18, 0.06, False, "Traspaso de la variación de la brecha cambiaria a inflación núcleo."),
    ParamSpec("psi_1", "Inercia Indexatoria Precios (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.62, 0.25, 0.85, 0.02, "Beta", 0.62, 0.10, False, "Indexación contractual retrospectiva poskeynesiana."),
    ParamSpec("psi_2", "Traspaso Costos Cambiarios (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.34, 0.05, 0.75, 0.02, "Gamma", 0.34, 0.10, False, "Impacto inflacionario del costo de insumos importados/exportables."),
    ParamSpec("psi_3", "Incidencia Tarifas Reguladas (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.18, 0.02, 0.45, 0.02, "Gamma", 0.18, 0.06, False, "Impacto de tarifas públicas sobre inflación general."),
    ParamSpec("psi_4", "Intensidad Puja Distributiva (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.24, 0.05, 0.65, 0.02, "Gamma", 0.24, 0.08, False, "Aceleración inflacionaria por brecha de aspiración salarial."),
    ParamSpec("alpha_w_pk", "Impulso Consumo Wage-Led (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.30, 0.05, 0.65, 0.02, "Gamma", 0.30, 0.08, False, "Efecto expansivo del salario real sobre el mercado interno."),
    ParamSpec("zeta_res_q", "Sensibilidad Cambiaria a RIN (Stop&Go)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.42, 0.10, 0.90, 0.02, "Gamma", 0.42, 0.12, False, "Devaluación correctiva endógena ante pérdida de reservas."),

    # Bloque 6: Volatilidades de Shocks (Sigma)
    ParamSpec("sig_y", "Volatilidad Shock Demanda (IS)", "6. Volatilidades de Shocks (Sigma)", 1.20, 0.10, 5.00, 0.10, "InvGamma", 1.20, 0.50, False, "SD trimestral (%) del shock IS."),
    ParamSpec("sig_pi", "Volatilidad Shock Costos/Oferta", "6. Volatilidades de Shocks (Sigma)", 1.80, 0.10, 6.00, 0.10, "InvGamma", 1.80, 0.60, True, "SD trimestral (%) del shock Phillips."),
    ParamSpec("sig_q", "Volatilidad Shock Cambiario (UIP)", "6. Volatilidades de Shocks (Sigma)", 2.50, 0.10, 8.00, 0.10, "InvGamma", 2.50, 0.80, True, "SD trimestral (%) del shock cambiario."),
    ParamSpec("sig_i", "Volatilidad Shock Monetario", "6. Volatilidades de Shocks (Sigma)", 0.90, 0.10, 4.00, 0.10, "InvGamma", 0.90, 0.40, False, "SD trimestral (%) del shock de tasa."),
    ParamSpec("sig_embi", "Volatilidad Shock Riesgo País", "6. Volatilidades de Shocks (Sigma)", 1.40, 0.10, 5.00, 0.10, "InvGamma", 1.40, 0.50, False, "SD trimestral (100 pb) del shock EMBI."),
    ParamSpec("sig_fisc", "Volatilidad Shock Fiscal", "6. Volatilidades de Shocks (Sigma)", 0.85, 0.10, 4.00, 0.05, "InvGamma", 0.85, 0.35, False, "SD trimestral (% PIB) del shock fiscal."),
    ParamSpec("sig_tot", "Volatilidad Shock Términos Interc.", "6. Volatilidades de Shocks (Sigma)", 1.60, 0.10, 6.00, 0.10, "InvGamma", 1.60, 0.55, False, "SD trimestral (%) del shock externo de TdI."),
    ParamSpec("sig_agro", "Volatilidad Shock Oferta Primaria", "6. Volatilidades de Shocks (Sigma)", 2.10, 0.10, 7.00, 0.10, "InvGamma", 2.10, 0.70, False, "SD trimestral (%) climático / energético Vaca Muerta."),
    ParamSpec("sig_res", "Volatilidad Shock Flujo Reservas", "6. Volatilidades de Shocks (Sigma)", 1.10, 0.10, 4.50, 0.10, "InvGamma", 1.10, 0.40, False, "SD trimestral (USD MM) de cuenta financiera/RIN."),
    ParamSpec("sig_w", "Volatilidad Shock Salarial Paritario", "6. Volatilidades de Shocks (Sigma)", 1.35, 0.10, 5.00, 0.10, "InvGamma", 1.35, 0.45, False, "SD trimestral (%) de negociación salarial."),
    ParamSpec("sig_b", "Volatilidad Shock Brecha Financiera", "6. Volatilidades de Shocks (Sigma)", 3.20, 0.20, 10.00, 0.20, "InvGamma", 3.20, 1.00, False, "SD trimestral (pp) de presión dolarizadora CCL."),
    ParamSpec("sig_m", "Volatilidad Shock Liquidez Pesos", "6. Volatilidades de Shocks (Sigma)", 1.25, 0.10, 5.00, 0.10, "InvGamma", 1.25, 0.45, False, "SD trimestral (%) de demanda de dinero."),
    ParamSpec("sig_reg", "Volatilidad Shock Tarifas Reguladas", "6. Volatilidades de Shocks (Sigma)", 2.20, 0.10, 8.00, 0.10, "InvGamma", 2.20, 0.75, False, "SD trimestral (%) de cuadros tarifarios."),
]

PARAM_SPEC_MAP: Dict[str, ParamSpec] = {p.code: p for p in PARAMETER_CATALOG}

DEFAULT_PARAMS: Dict[str, float] = {p.code: float(p.default) for p in PARAMETER_CATALOG}

STEADY_STATE_DEFAULTS: Dict[str, float] = {
    "pib_pot_growth": 2.6,
    "pib_prim_pot": 4.2,
    "pib_dom_pot": 2.15,
    "pi_meta": 12.0,
    "pi_reg_eq": 12.0,
    "tcr_eq": 100.0,
    "brecha_eq": 5.0,
    "r_neutral": 4.5,
    "embi_eq": 500.0,
    "superavit_eq": 1.4,
    "tot_eq": 102.0,
    "salario_real_eq": 2.0,
    "reservas_var_eq": 1.2,
}

REGIME_PRESETS: Dict[str, Dict[str, float]] = {
    "Estabilización Macro + Desinflación Gradual (Base 2026Q3)": {
        "beta_lag": 0.50, "beta_lead": 0.46, "kappa_q": 0.24, "kappa_b": 0.18,
        "phi_pi": 1.60, "phi_y": 0.30, "phi_q": 0.22, "eta_fisc_embi": 0.42, "alpha_q": -0.06,
    },
    "Alta Indexación + Fricción Cambiaria / Cepo": {
        "beta_lag": 0.64, "beta_lead": 0.32, "kappa_q": 0.36, "kappa_b": 0.28,
        "phi_pi": 1.25, "phi_y": 0.15, "phi_q": 0.60, "eta_fisc_embi": 0.58, "alpha_q": -0.14,
        "psi_1": 0.70, "psi_4": 0.30,
    },
    "Unificación Cambiaria + Credibilidad Monetaria Alta": {
        "beta_lag": 0.34, "beta_lead": 0.60, "kappa_q": 0.16, "kappa_b": 0.08,
        "phi_pi": 1.90, "phi_y": 0.35, "phi_q": 0.14, "eta_fisc_embi": 0.28, "alpha_q": 0.06,
        "theta_w_q": 0.28,
    },
    "Fragilidad Externa + Puja Distributiva Intensa": {
        "beta_lag": 0.60, "beta_lead": 0.34, "kappa_q": 0.44, "kappa_b": 0.30,
        "phi_pi": 1.18, "phi_y": 0.12, "phi_q": 0.38, "eta_fisc_embi": 0.80, "alpha_q": -0.18,
        "lambda_htm": 0.52, "psi_4": 0.36, "zeta_res_q": 0.58,
    },
}

COMMON_CORE_OBS: List[str] = [
    "pib_total",
    "ipc_total",
    "tcr",
    "tasa_bcra",
    "embi",
    "fisc_primario",
    "tot",
]
