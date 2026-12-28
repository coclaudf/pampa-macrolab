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
    ParamSpec("hump_lag_share", "Rezago Transmisión IS (Hump-Shaped)", "1. Demanda Agregada (IS)", 0.45, 0.0, 0.85, 0.05, "Beta", 0.45, 0.15, True, "Fracción del impacto de tasa real y salario real que pega con 1 trimestre de rezago (t-1). 0 = instantáneo; >0.45 = valle desplazado a t+1/t+2."),
    ParamSpec("rho_g_pot", "Persistencia Tendencia Endógena (g_pot)", "1. Demanda Agregada (IS)", 0.86, 0.55, 0.89, 0.02, "Beta", 0.86, 0.08, False, "Persistencia trimestral de la tendencia potencial endógena (requiere check 'Tendencia Endógena PIB' activo)."),
    ParamSpec("eta_scarring", "Histéresis / Scarring del PIB", "1. Demanda Agregada (IS)", 0.25, 0.05, 0.45, 0.05, "Gamma", 0.25, 0.10, False, "Arrastre de la brecha pasada (y_{t-1}) sobre la tendencia potencial g_pot (requiere check 'Tendencia Endógena PIB' activo)."),
    ParamSpec("phi_y_ia", "Sensibilidad Interanual PIB", "1. Demanda Agregada (IS)", 1.0, 0.50, 4.0, 0.10, "Gamma", 1.0, 0.25, False, "Factor de escala para proyectar la brecha de producto trimestral sobre el crecimiento interanual del PIB."),

    # Bloque 2: Oferta y Precios (Phillips)
    ParamSpec("beta_lag", "Inercia Inflacionaria (omega_b)", "2. Oferta y Precios (Phillips)", 0.52, 0.45, 0.85, 0.02, "Beta", 0.52, 0.10, True, "Ponderación retrospectiva de la inflación pasada en contratos (>= 0.45 en Argentina)."),
    ParamSpec("beta_lead", "Expectativas Forward-Looking Inflación", "2. Oferta y Precios (Phillips)", 0.42, 0.05, 0.52, 0.02, "Beta", 0.42, 0.09, False, "Ponderación racional forward-looking de precios."),
    ParamSpec("kappa_y", "Sensibilidad Brecha PIB (gamma_gap)", "2. Oferta y Precios (Phillips)", 0.22, 0.05, 0.70, 0.02, "Gamma", 0.22, 0.08, True, "Sensibilidad de la inflación al ciclo de actividad."),
    ParamSpec("kappa_q", "Pass-Through Cambiario Oficial (gamma_e)", "2. Oferta y Precios (Phillips)", 0.26, 0.02, 0.75, 0.02, "Gamma", 0.26, 0.09, True, "Traspaso de depreciación cambiaria oficial a precios."),
    ParamSpec("omega_brecha_pt", "Ponderación Brecha en Pass-Through", "2. Oferta y Precios (Phillips)", 0.28, 0.05, 0.65, 0.02, "Beta", 0.28, 0.08, False, "Peso relativo de la brecha cambiaria frente al oficial en formación de precios."),

    # Bloque 3: Mercado Cambiario, Balanza de Pagos y Riesgo País
    ParamSpec("gamma_q_lead", "Expectativas en Mercado Cambiario", "3. Mercado Cambiario y Riesgo País", 0.58, 0.15, 0.88, 0.02, "Beta", 0.58, 0.10, False, "Peso forward-looking en la paridad descubierta UIP administrada."),
    ParamSpec("gamma_r_diff", "Sensibilidad TCR a Diferencial Tasas", "3. Mercado Cambiario y Riesgo País", 0.30, 0.05, 0.85, 0.05, "Gamma", 0.30, 0.10, False, "Respuesta cambiaria al retorno en pesos neto de EMBI."),
    ParamSpec("elas_imp_y", "Elasticidad Ingreso Importaciones (eta_m)", "3. Mercado Cambiario y Riesgo País", 2.15, 1.90, 3.50, 0.05, "Gamma", 2.15, 0.30, False, "Elasticidad ingreso de importaciones en el cierre estricto de Balanza de Pagos (>= 1.9)."),
    ParamSpec("eta_x_q", "Sensibilidad Exportaciones al TCR (eta_x_q)", "3. Mercado Cambiario y Riesgo País", 0.16, 0.04, 0.50, 0.02, "Gamma", 0.16, 0.06, False, "Respuesta comercial exportadora ante mejoras de competitividad cambiaria real."),
    ParamSpec("rho_b", "Persistencia de Brecha Cambiaria (rho_b)", "3. Mercado Cambiario y Riesgo País", 0.62, 0.25, 0.88, 0.02, "Beta", 0.62, 0.09, False, "Inercia trimestral de la brecha financiera CCL."),
    ParamSpec("rho_embi", "Persistencia del Riesgo País (EMBI)", "3. Mercado Cambiario y Riesgo País", 0.72, 0.20, 0.95, 0.02, "Beta", 0.72, 0.10, False, "Autocorrelación trimestral de la prima soberana."),
    ParamSpec("eta_fisc_embi", "Sensibilidad Riesgo País al Déficit", "3. Mercado Cambiario y Riesgo País", 0.45, 0.05, 1.20, 0.05, "Gamma", 0.45, 0.15, True, "Aumento endógeno del EMBI ante deterioro fiscal."),
    ParamSpec("eta_ext_embi", "Alivio Riesgo País por Términos Interc.", "3. Mercado Cambiario y Riesgo País", 0.22, 0.02, 0.70, 0.02, "Gamma", 0.22, 0.08, False, "Compresión del EMBI por mejora externa."),
    ParamSpec("fae_open_regime", "Régimen Sin Cepo / Canal FAE SPNF (TANK-3S)", "3. Mercado Cambiario y Riesgo País", 0.0, 0.0, 1.0, 1.0, "Beta", 0.0, 0.25, False, "0 = régimen con cepo (2020-2025Q1, default); 1 = régimen sin cepo (2025Q2-2027) con atesoramiento/FAE endógeno en Ec. 5 de TANK-3S."),
    ParamSpec("eta_fae_embi", "Sensibilidad FAE al EMBI (USD bn / 100 pb)", "3. Mercado Cambiario y Riesgo País", 0.80, 0.0, 1.20, 0.05, "Gamma", 0.80, 0.15, False, "Drenaje adicional de reservas por atesoramiento SPNF ante +100 pb de EMBI en régimen sin cepo (calibrado BCRA bal040 2016-19 + 2025-26)."),
    ParamSpec("eta_fae_q", "Sensibilidad FAE a Atraso TCR (asim., USD bn / %)", "3. Mercado Cambiario y Riesgo País", 0.11, 0.0, 0.30, 0.01, "Gamma", 0.11, 0.04, False, "Drenaje asimétrico rezagado de reservas por atesoramiento SPNF solo cuando hay atraso cambiario (q_gap < 0) en régimen sin cepo (TANK-3S)."),
    ParamSpec("eta_fae_r", "Freno FAE / Carry por Tasa Real (USD bn / pp)", "3. Mercado Cambiario y Riesgo País", 0.035, 0.0, 0.15, 0.005, "Gamma", 0.035, 0.015, False, "Alivio de cuenta financiera (carry / menor atesoramiento) ante +1 pp de tasa real ex-ante en régimen sin cepo (TANK-3S)."),
    ParamSpec("eta_q_embi", "Sensibilidad TCR Endógeno al EMBI (Sin Cepo)", "3. Mercado Cambiario y Riesgo País", 0.40, 0.0, 1.00, 0.02, "Gamma", 0.40, 0.12, False, "Elasticidad adicional del TCR (Ec. 4 UIP) por cada +100 pb de EMBI en régimen sin cepo (calibrado 2016-19 + 2025-26: ~+2,2% acumulado por +100 pb)."),
    ParamSpec("eta_q_r", "Freno Cambiario por Tasa Real (Sin Cepo)", "3. Mercado Cambiario y Riesgo País", 0.02, 0.0, 0.25, 0.005, "Gamma", 0.02, 0.015, False, "Sensibilidad adicional del TCR (Ec. 4 UIP) a la tasa real en régimen sin cepo: refuerza la tracción de las subas de tasa ante una corrida."),
    ParamSpec("eta_q_rin", "Presión Cambiaria por Escasez de RIN (Sin Cepo)", "3. Mercado Cambiario y Riesgo País", 0.02, 0.0, 0.20, 0.005, "Gamma", 0.02, 0.01, False, "Presión adicional de depreciación real en Ec. 4 (UIP) cuando cae el stock de RIN en régimen sin cepo (TANK-3S)."),

    # Bloque 4: Reglas de Política (BCRA y Tesoro) y Restricción Cuasifiscal
    ParamSpec("rho_i", "Suavizamiento de Tasa (Smoothing)", "4. Reglas de Política (BCRA y Tesoro)", 0.60, 0.05, 0.90, 0.05, "Beta", 0.60, 0.12, True, "Inercia de la tasa nominal del BCRA."),
    ParamSpec("phi_pi", "Reacción de Taylor a la Inflación", "4. Reglas de Política (BCRA y Tesoro)", 1.55, 1.02, 3.00, 0.05, "Gamma", 1.55, 0.25, True, "Principio de Taylor (>1 para determinancia NK)."),
    ParamSpec("phi_y", "Reacción de Taylor a Brecha Producto", "4. Reglas de Política (BCRA y Tesoro)", 0.30, 0.02, 1.20, 0.05, "Gamma", 0.30, 0.12, False, "Respuesta anticíclica de tasa de interés."),
    ParamSpec("phi_q", "Intervención / Miedo a Flotar (TCR)", "4. Reglas de Política (BCRA y Tesoro)", 0.25, 0.02, 1.20, 0.05, "Gamma", 0.25, 0.10, True, "Suba defensiva de tasa ante salto cambiario."),
    ParamSpec("rho_fisc", "Persistencia del Impulso Fiscal", "4. Reglas de Política (BCRA y Tesoro)", 0.68, 0.10, 0.95, 0.02, "Beta", 0.68, 0.10, False, "Inercia del resultado fiscal primario."),
    ParamSpec("tau_auto", "Estabilizador Fiscal Automático", "4. Reglas de Política (BCRA y Tesoro)", 0.12, 0.02, 0.50, 0.02, "Gamma", 0.12, 0.05, False, "Sensibilidad cíclica de la recaudación."),
    ParamSpec("theta_qf", "Carga Cuasifiscal Tasa Real (BCRA)", "4. Reglas de Política (BCRA y Tesoro)", 0.10, 0.02, 0.35, 0.02, "Gamma", 0.10, 0.04, False, "Retroalimentación cuasifiscal del costo real de pasivos remunerados."),
    ParamSpec("rho_ext", "Persistencia Términos de Intercambio", "4. Reglas de Política (BCRA y Tesoro)", 0.75, 0.20, 0.95, 0.02, "Beta", 0.75, 0.10, False, "Autocorrelación del índice de términos de intercambio."),

    # Bloque 5: Heterogeneidad Sectorial, Salarial, Financiera y Distributiva (Escuelas M1-M5)
    ParamSpec("rho_w", "Persistencia e Histéresis Salarial (rho_w)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.72, 0.45, 0.88, 0.02, "Beta", 0.72, 0.08, True, "Inercia contractual e histéresis del salario real ante saltos cambiarios."),
    ParamSpec("omega_prim", "Ponderación PIB Primario (SOE-Multi)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.22, 0.10, 0.40, 0.01, "Beta", 0.22, 0.04, False, "Peso de Agro, Energía (Vaca Muerta) y Minería en el PIB total."),
    ParamSpec("theta_tot_prim", "Elasticidad Agro/Minería a TdI (SOE)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.36, 0.05, 0.80, 0.02, "Gamma", 0.36, 0.10, True, "Expansión primaria ante suba de términos de intercambio."),
    ParamSpec("mu_imp_dom", "Drenaje Importador Doméstico (SOE)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.40, 0.36, 0.70, 0.02, "Gamma", 0.40, 0.08, False, "Drenaje marginal de reservas por absorción doméstica (atado a elasticidad >= 1.9)."),
    ParamSpec("eta_res_embi", "Compresión EMBI por Reservas (SOE/PK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.30, 0.05, 0.80, 0.02, "Gamma", 0.30, 0.10, False, "Baja del riesgo soberano por acumulación de RIN."),
    ParamSpec("lambda_htm", "Cuota Agentes Hand-to-Mouth (TANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.45, 0.35, 0.55, 0.01, "Beta", 0.45, 0.05, True, "Fracción de trabajadores sin acceso a suavización financiera."),
    ParamSpec("theta_w_q", "Licuación Salarial por Salto TCR (theta_w)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.42, 0.15, 0.85, 0.02, "Gamma", 0.42, 0.12, True, "Caída del salario real de corto plazo ante salto devaluatorio."),
    ParamSpec("gamma_w_y", "Sensibilidad Salarial a Demanda (psi_y)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.20, 0.04, 0.55, 0.02, "Gamma", 0.20, 0.08, False, "Recuperación salarial inducida por expansión de actividad y empleo."),
    ParamSpec("mpc_m", "MPC sobre Liquidez en Pesos (HANK)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.22, 0.05, 0.55, 0.02, "Gamma", 0.22, 0.07, False, "Propensión marginal a consumir saldos reales líquidos."),
    ParamSpec("kappa_b", "Pass-Through de Brecha CCL (kappa_b)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.18, 0.02, 0.55, 0.02, "Gamma", 0.18, 0.06, True, "Traspaso de la variación de la brecha cambiaria a inflación."),
    ParamSpec("psi_1", "Inercia Indexatoria Precios PK (omega_b)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.58, 0.45, 0.78, 0.02, "Beta", 0.58, 0.08, False, "Indexación contractual retrospectiva poskeynesiana (>= 0.45)."),
    ParamSpec("psi_2", "Traspaso Costos Cambiarios PK (gamma_e)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.34, 0.05, 0.75, 0.02, "Gamma", 0.34, 0.10, False, "Impacto inflacionario del costo de insumos importados/exportables."),
    ParamSpec("psi_3", "Incidencia Tarifas Reguladas (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.16, 0.02, 0.45, 0.02, "Gamma", 0.16, 0.06, False, "Impacto de tarifas públicas sobre inflación general."),
    ParamSpec("psi_4", "Intensidad Puja Distributiva (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.24, 0.05, 0.65, 0.02, "Gamma", 0.24, 0.08, False, "Aceleración inflacionaria por brecha de aspiración salarial."),
    ParamSpec("alpha_w_pk", "Impulso Consumo Wage-Led (PK-SFC)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.30, 0.05, 0.65, 0.01, "Gamma", 0.30, 0.08, False, "Efecto expansivo del salario real sobre el mercado interno."),
    ParamSpec("alpha_w", "Elasticidad Producto al Salario Real (alpha_w)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.28, 0.15, 0.50, 0.01, "Beta", 0.28, 0.06, False, "Sensibilidad de la demanda agregada y costos marginales al salario real."),
    ParamSpec("theta_calvo", "Rigidez Trimestral Calvo (theta_calvo)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.45, 0.30, 0.65, 0.01, "Beta", 0.45, 0.06, False, "Probabilidad trimestral de no reoptimización de precios en TANK-AR."),
    ParamSpec("omega_index", "Indexación Retrospectiva Calvo (omega_index)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.55, 0.40, 0.75, 0.01, "Beta", 0.55, 0.07, False, "Grado de indexación a la inflación pasada en firmas Calvo (TANK-AR)."),
    ParamSpec("chi_costo", "Rezago de Curva J en Reservas (chi_costo)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.048, 0.020, 0.100, 0.002, "Gamma", 0.048, 0.015, False, "Efecto valuación adverso de corto plazo (Curva J) en Balanza de Pagos."),
    ParamSpec("beta_ccl", "Sensibilidad Dólar CCL al Oficial (beta_ccl)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.75, 0.50, 0.95, 0.01, "Beta", 0.75, 0.08, False, "Sensibilidad de transmisión del arbitraje bimonetario en la brecha CCL."),
    ParamSpec("zeta_res_q", "Sensibilidad Cambiaria a RIN (Stop&Go)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.40, 0.10, 0.85, 0.02, "Gamma", 0.40, 0.12, False, "Devaluación correctiva endógena ante pérdida de reservas."),
    ParamSpec("omega_ind", "Participación Industria Manufacturera (VAB)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.15, 0.08, 0.25, 0.01, "Beta", 0.15, 0.03, False, "Peso de la Industria Manufacturera en el VAB total (TANK-3S)."),
    ParamSpec("eta_ind_q", "Sensibilidad Industrial al TCR (Sust. Importadora)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.38, 0.10, 0.75, 0.02, "Gamma", 0.38, 0.10, True, "Respuesta de la producción industrial al TCR real rezagado / competencia importada (TANK-3S)."),
    ParamSpec("omega_cpi_t", "Peso Bienes Transables en IPC (TANK-3S)", "5. Canales de Escuelas (SOE / TANK / HANK / PK)", 0.45, 0.30, 0.60, 0.01, "Beta", 0.45, 0.05, False, "Ponderación de la Curva de Phillips Transable en la inflación total (TANK-3S)."),

    # Bloque 6: Volatilidades de Shocks (Sigma)
    ParamSpec("sig_y", "Volatilidad Shock Demanda (IS)", "6. Volatilidades de Shocks (Sigma)", 1.20, 0.10, 5.00, 0.10, "InvGamma", 1.20, 0.50, False, "SD trimestral (%) del shock IS."),
    ParamSpec("sig_pi", "Volatilidad Shock Costos/Oferta", "6. Volatilidades de Shocks (Sigma)", 1.80, 0.10, 6.00, 0.10, "InvGamma", 1.80, 0.60, True, "SD trimestral (%) del shock Phillips."),
    ParamSpec("sig_q", "Volatilidad Shock Cambiario (UIP)", "6. Volatilidades de Shocks (Sigma)", 2.50, 0.10, 8.00, 0.10, "InvGamma", 2.50, 0.80, True, "SD trimestral (%) del shock cambiario."),
    ParamSpec("sig_i", "Volatilidad Shock Monetario", "6. Volatilidades de Shocks (Sigma)", 0.90, 0.10, 4.00, 0.10, "InvGamma", 0.90, 0.40, False, "SD trimestral (%) del shock de tasa."),
    ParamSpec("sig_embi", "Volatilidad Shock Riesgo País", "6. Volatilidades de Shocks (Sigma)", 1.40, 0.10, 5.00, 0.10, "InvGamma", 1.40, 0.50, False, "SD trimestral (100 pb) del shock EMBI."),
    ParamSpec("sig_fisc", "Volatilidad Shock Fiscal", "6. Volatilidades de Shocks (Sigma)", 0.85, 0.10, 4.00, 0.05, "InvGamma", 0.85, 0.35, False, "SD trimestral (% PIB) del shock fiscal."),
    ParamSpec("sig_tot", "Volatilidad Shock Términos Interc.", "6. Volatilidades de Shocks (Sigma)", 1.60, 0.10, 6.00, 0.10, "InvGamma", 1.60, 0.55, False, "SD trimestral (%) del shock externo de TdI."),
    ParamSpec("sig_agro", "Volatilidad Shock Oferta Primaria", "6. Volatilidades de Shocks (Sigma)", 2.10, 0.10, 7.00, 0.10, "InvGamma", 2.10, 0.70, False, "SD trimestral (%) climático / energético Vaca Muerta."),
    ParamSpec("sig_ind", "Volatilidad Shock Oferta Industrial", "6. Volatilidades de Shocks (Sigma)", 2.20, 0.10, 6.00, 0.10, "InvGamma", 2.20, 0.65, False, "SD trimestral (%) de oferta / competitividad manufacturera (TANK-3S)."),
    ParamSpec("sig_res", "Volatilidad Shock Flujo Reservas", "6. Volatilidades de Shocks (Sigma)", 1.10, 0.10, 4.50, 0.10, "InvGamma", 1.10, 0.40, False, "SD trimestral (USD MM) de cuenta financiera/RIN."),
    ParamSpec("sig_w", "Volatilidad Shock Salarial Paritario", "6. Volatilidades de Shocks (Sigma)", 1.35, 0.10, 5.00, 0.10, "InvGamma", 1.35, 0.45, False, "SD trimestral (%) de negociación salarial."),
    ParamSpec("sig_b", "Volatilidad Shock Brecha Financiera", "6. Volatilidades de Shocks (Sigma)", 3.20, 0.20, 10.00, 0.20, "InvGamma", 3.20, 1.00, False, "SD trimestral (pp) de presión dolarizadora CCL."),
    ParamSpec("sig_m", "Volatilidad Shock Liquidez Pesos", "6. Volatilidades de Shocks (Sigma)", 1.25, 0.10, 5.00, 0.10, "InvGamma", 1.25, 0.45, False, "SD trimestral (%) de demanda de dinero."),
    ParamSpec("sig_reg", "Volatilidad Shock Tarifas Reguladas", "6. Volatilidades de Shocks (Sigma)", 2.20, 0.10, 8.00, 0.10, "InvGamma", 2.20, 0.75, False, "SD trimestral (%) de cuadros tarifarios."),
    ParamSpec("sig_d", "Volatilidad Shock Valuación Deuda/PIB", "6. Volatilidades de Shocks (Sigma)", 3.50, 0.20, 12.00, 0.10, "InvGamma", 3.50, 1.00, False, "SD trimestral (pp PIB) de shock de valuación/deuda pública (TANK-3S)."),

    # Bloque 7: Bimonetarismo, Crédito y Mercado de Trabajo Dual (M6: TANK_BM_LAB)
    ParamSpec("rho_m", "Persistencia Demanda Real de Pesos (M2)", "7. Bimonetarismo y Laboral Dual (M6)", 0.58, 0.20, 0.85, 0.02, "Beta", 0.58, 0.08, False, "Inercia trimestral de la variación real de M2 privado."),
    ParamSpec("eta_q_m", "Alivio Cambiario por Remonetización (M2→TCR)", "7. Bimonetarismo y Laboral Dual (M6)", 0.03, 0.00, 0.25, 0.01, "Gamma", 0.03, 0.02, False, "Compresión del TCR real ante mayor demanda de pesos (menor velocidad)."),
    ParamSpec("kappa_m_pi", "Desinflación por Remonetización (M2→IPC)", "7. Bimonetarismo y Laboral Dual (M6)", 0.04, 0.00, 0.18, 0.01, "Gamma", 0.04, 0.02, False, "Moderación inflacionaria directa por caída en velocidad de circulación."),
    ParamSpec("eta_cred_y", "Acelerador Financiero Crédito → Actividad", "7. Bimonetarismo y Laboral Dual (M6)", 0.004, 0.00, 0.05, 0.001, "Gamma", 0.004, 0.002, False, "Impulso del crédito privado real en pesos sobre servicios e industria (calibrado a baja profundidad crediticia ~10% PIB)."),
    ParamSpec("eta_cred_r", "Sensibilidad Crédito ARS a Tasa Real", "7. Bimonetarismo y Laboral Dual (M6)", 0.45, 0.05, 1.50, 0.05, "Gamma", 0.45, 0.15, False, "Contracción del crédito bancario en pesos ante suba de tasa real."),
    ParamSpec("eta_dep_embi", "Sensibilidad Depósitos USD al EMBI", "7. Bimonetarismo y Laboral Dual (M6)", 1.60, 0.20, 5.00, 0.10, "Gamma", 1.60, 0.45, False, "Salida de depósitos privados en USD ante +100 pb de riesgo país."),
    ParamSpec("rho_n", "Persistencia Empleo Formal SIPA (rho_n)", "7. Bimonetarismo y Laboral Dual (M6)", 0.60, 0.25, 0.85, 0.02, "Beta", 0.60, 0.08, False, "Rigidez contractual trimestral del empleo asalariado privado registrado."),
    ParamSpec("eta_n_y", "Elasticidad Empleo SIPA a Actividad Urbana", "7. Bimonetarismo y Laboral Dual (M6)", 0.24, 0.05, 0.65, 0.02, "Gamma", 0.24, 0.07, False, "Respuesta del empleo asalariado privado al ciclo de servicios e industria."),
    ParamSpec("eta_mono_n", "Desplazamiento Formal → Monotributo", "7. Bimonetarismo y Laboral Dual (M6)", 0.32, 0.00, 0.85, 0.02, "Gamma", 0.32, 0.10, False, "Absorción contracíclica hacia cuentapropismo cuando cae el empleo formal."),
    ParamSpec("eta_u_n", "Coeficiente de Okun Dual (Empleo → Desempleo)", "7. Bimonetarismo y Laboral Dual (M6)", 0.22, 0.05, 0.60, 0.02, "Gamma", 0.22, 0.06, False, "Caída de la tasa de desempleo EPH por +1 pp de empleo formal."),
    ParamSpec("kappa_u_pi", "Holgura Laboral en Phillips Servicios (u→pi_nt)", "7. Bimonetarismo y Laboral Dual (M6)", 0.09, 0.00, 0.35, 0.01, "Gamma", 0.09, 0.04, False, "Enfriamiento de inflación de servicios ante suba del desempleo EPH."),
    ParamSpec("sig_cred_ars", "Volatilidad Shock Crédito ARS", "7. Bimonetarismo y Laboral Dual (M6)", 16.00, 1.00, 40.0, 0.50, "InvGamma", 16.00, 4.00, False, "SD trimestral (% i.a.) del shock de crédito privado real en pesos."),
    ParamSpec("sig_dep_usd", "Volatilidad Shock Depósitos USD", "7. Bimonetarismo y Laboral Dual (M6)", 14.00, 1.00, 40.0, 0.50, "InvGamma", 14.00, 4.00, False, "SD trimestral (% i.a.) del shock de cartera en depósitos en dólares."),
    ParamSpec("sig_cred_usd", "Volatilidad Shock Crédito USD", "7. Bimonetarismo y Laboral Dual (M6)", 18.00, 1.00, 45.0, 0.50, "InvGamma", 18.00, 5.00, False, "SD trimestral (% i.a.) del shock de préstamos privados en dólares."),
    ParamSpec("sig_n", "Volatilidad Shock Empleo SIPA", "7. Bimonetarismo y Laboral Dual (M6)", 1.10, 0.10, 4.00, 0.10, "InvGamma", 1.10, 0.35, False, "SD trimestral (% i.a.) del shock de demanda de empleo formal."),
    ParamSpec("sig_mono", "Volatilidad Shock Monotributo SIPA", "7. Bimonetarismo y Laboral Dual (M6)", 2.20, 0.20, 8.00, 0.20, "InvGamma", 2.20, 0.70, False, "SD trimestral (% i.a.) del shock de empleo independiente."),
    ParamSpec("sig_u", "Volatilidad Shock Desempleo EPH", "7. Bimonetarismo y Laboral Dual (M6)", 0.75, 0.10, 3.00, 0.05, "InvGamma", 0.75, 0.25, False, "SD trimestral (pp) del shock de participación/desempleo EPH."),
]

PARAM_SPEC_MAP: Dict[str, ParamSpec] = {p.code: p for p in PARAMETER_CATALOG}

DEFAULT_PARAMS: Dict[str, float] = {p.code: float(p.default) for p in PARAMETER_CATALOG}

STEADY_STATE_DEFAULTS: Dict[str, float] = {
    "pib_pot_growth": 2.2,
    "pib_prim_pot": 3.6,
    "pib_dom_pot": 1.8,
    "pib_ind_pot": 0.35,
    "pi_meta": 14.0,
    "pi_reg_eq": 15.0,
    "pi_bienes_eq": 13.0,
    "pi_servicios_eq": 17.0,
    "tcr_eq": 116.7,
    "brecha_eq": 5.0,
    "r_neutral": 4.5,
    "embi_eq": 550.0,
    "superavit_eq": 1.35,
    "tot_eq": 136.8,
    "salario_real_eq": 2.0,
    "reservas_var_eq": 1.2,
    "rin_stock_eq": 8.0,
    "deuda_pib_eq": 70.0,
    "m2_real_eq": 4.0,
    "cred_ars_real_eq": 6.0,
    "cred_usd_eq": 5.0,
    "dep_usd_eq": 4.0,
    "emp_priv_eq": 1.2,
    "emp_mono_eq": 2.5,
    "nairu_eq": 7.5,
}

REGIME_PRESETS: Dict[str, Dict[str, float]] = {
    "Estabilización Macro + Desinflación Gradual (Base 2026Q3)": {
        "beta_lag": 0.50, "beta_lead": 0.44, "kappa_q": 0.24, "kappa_b": 0.18, "omega_brecha_pt": 0.28,
        "phi_pi": 1.60, "phi_y": 0.30, "phi_q": 0.22, "eta_fisc_embi": 0.42, "alpha_q": -0.06,
        "elas_imp_y": 2.15, "eta_x_q": 0.16, "rho_w": 0.72, "theta_qf": 0.10, "psi_1": 0.58,
    },
    "Alta Indexación + Fricción Cambiaria / Cepo": {
        "beta_lag": 0.53, "beta_lead": 0.40, "kappa_q": 0.28, "kappa_b": 0.22, "omega_brecha_pt": 0.36,
        "phi_pi": 1.56, "phi_y": 0.22, "phi_q": 0.28, "eta_fisc_embi": 0.48, "alpha_q": -0.12,
        "elas_imp_y": 2.35, "eta_x_q": 0.14, "rho_w": 0.76, "rho_b": 0.68, "theta_qf": 0.12, "psi_1": 0.68, "psi_4": 0.30,
    },
    "Unificación Cambiaria + Credibilidad Monetaria Alta": {
        "beta_lag": 0.45, "beta_lead": 0.48, "kappa_q": 0.16, "kappa_b": 0.08, "omega_brecha_pt": 0.12,
        "phi_pi": 1.90, "phi_y": 0.35, "phi_q": 0.14, "eta_fisc_embi": 0.28, "alpha_q": -0.04,
        "elas_imp_y": 1.95, "eta_x_q": 0.22, "rho_w": 0.66, "rho_b": 0.48, "theta_qf": 0.06, "theta_w_q": 0.32, "psi_1": 0.48,
    },
    "Fragilidad Externa + Puja Distributiva Intensa": {
        "beta_lag": 0.52, "beta_lead": 0.41, "kappa_q": 0.30, "kappa_b": 0.24, "omega_brecha_pt": 0.38,
        "phi_pi": 1.62, "phi_y": 0.20, "phi_q": 0.26, "eta_fisc_embi": 0.52, "alpha_q": -0.14,
        "elas_imp_y": 2.55, "eta_x_q": 0.12, "rho_w": 0.78, "rho_b": 0.64, "theta_qf": 0.13,
        "lambda_htm": 0.52, "psi_1": 0.64, "psi_4": 0.34, "zeta_res_q": 0.52,
    },
    "Estabilización de Shock 2024 (Recomendación Auditoría Independiente)": {
        "alpha_y_lag": 0.25, "alpha_y_lead": 0.65, "alpha_fisc": 0.44,
        "beta_lag": 0.46, "beta_lead": 0.51, "kappa_q": 0.28, "kappa_b": 0.16, "omega_brecha_pt": 0.25,
        "phi_pi": 1.70, "phi_y": 0.25, "phi_q": 0.18, "eta_fisc_embi": 0.35, "alpha_q": -0.08,
        "elas_imp_y": 2.45, "eta_x_q": 0.20, "rho_w": 0.48, "theta_w_q": 0.60, "gamma_w_y": 0.38,
        "omega_prim": 0.26, "lambda_htm": 0.48, "beta_ccl": 0.85, "psi_1": 0.46,
        "phi_y_ia": 2.2,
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

# Unificación de las 6 variables macroeconómicas clave de salida (SPEC_TEORICA_AR.md §1.1)
KEY_OUTPUT_SPECS: List[Dict[str, str]] = [
    {"key": "y_growth", "alias": "y_gap", "obs_col": "pib_total", "label": "Crecimiento PIB (y_growth)", "short": "PIB (%)", "unit": "%"},
    {"key": "pi_anual", "alias": "pi", "obs_col": "ipc_total", "label": "Inflación Anualizada (pi_anual)", "short": "Inflación (%)", "unit": "%"},
    {"key": "rer", "alias": "q_gap", "obs_col": "tcr", "label": "Tipo de Cambio Real Bilateral (rer)", "short": "TCR (rer)", "unit": "% / Índ."},
    {"key": "w_real", "alias": "w_real", "obs_col": "salario_real", "label": "Salario Real (w_real)", "short": "Salario Real (%)", "unit": "%"},
    {"key": "brecha", "alias": "brecha", "obs_col": "brecha_ccl", "label": "Brecha Cambiaria (brecha)", "short": "Brecha CCL (pp)", "unit": "pp"},
    {"key": "delta_nfa", "alias": "reservas_usd", "obs_col": "reservas_netas_var", "label": "Variación Reservas RIN (delta_nfa)", "short": "Var. RIN (USD bn)", "unit": "USD Miles de Millones (bn)"},
]

KEY_OUTPUT_CODES: List[str] = [spec["key"] for spec in KEY_OUTPUT_SPECS]


ALIAS_PARAM_KEYS = ("omega_b", "gamma_e", "gamma_gap", "psi_y", "eta_m", "chi_j", "chi_j_bop")


def resolve_structural_params(
    raw_params: Dict[str, float] | None = None, paradigm: str = "DSGE"
) -> Dict[str, float]:
    """
    Sincroniza el diccionario de parámetros estructurales con los alias canónicos
    del Sandbox (`omega_b`, `gamma_e`, `gamma_gap`, `rho_w`, `psi_y`, `eta_m`, `chi_j`).
    """
    raw = raw_params or {}
    p = {**DEFAULT_PARAMS, **raw}

    if "omega_b" in raw:
        val_ob = float(raw["omega_b"])
        if paradigm == "PK_SFC":
            if "psi_1" not in raw or float(raw["psi_1"]) == DEFAULT_PARAMS["psi_1"]:
                p["psi_1"] = val_ob
        else:
            if "beta_lag" not in raw or float(raw["beta_lag"]) == DEFAULT_PARAMS["beta_lag"]:
                p["beta_lag"] = val_ob

    if "gamma_e" in raw:
        val_ge = float(raw["gamma_e"])
        if paradigm == "PK_SFC":
            if "psi_2" not in raw or float(raw["psi_2"]) == DEFAULT_PARAMS["psi_2"]:
                p["psi_2"] = val_ge
        else:
            if "kappa_q" not in raw or float(raw["kappa_q"]) == DEFAULT_PARAMS["kappa_q"]:
                p["kappa_q"] = val_ge

    if "gamma_gap" in raw and (
        "kappa_y" not in raw or float(raw["kappa_y"]) == DEFAULT_PARAMS["kappa_y"]
    ):
        p["kappa_y"] = float(raw["gamma_gap"])

    if "psi_y" in raw and (
        "gamma_w_y" not in raw or float(raw["gamma_w_y"]) == DEFAULT_PARAMS["gamma_w_y"]
    ):
        p["gamma_w_y"] = float(raw["psi_y"])

    if "eta_m" in raw and (
        "elas_imp_y" not in raw or float(raw["elas_imp_y"]) == DEFAULT_PARAMS["elas_imp_y"]
    ):
        p["elas_imp_y"] = float(raw["eta_m"])

    if ("chi_j" in raw or "chi_j_bop" in raw) and (
        "chi_costo" not in raw or float(raw["chi_costo"]) == DEFAULT_PARAMS["chi_costo"]
    ):
        p["chi_costo"] = float(raw.get("chi_j", raw.get("chi_j_bop", DEFAULT_PARAMS["chi_costo"])))

    # Espejar alias canónicos de salida para serialización / inspección
    p["omega_b"] = float(p["psi_1"] if paradigm == "PK_SFC" else p["beta_lag"])
    p["gamma_e"] = float(p["psi_2"] if paradigm == "PK_SFC" else p["kappa_q"])
    p["gamma_gap"] = float(p["kappa_y"])
    p["psi_y"] = float(p["gamma_w_y"])
    p["eta_m"] = float(p["elas_imp_y"])
    p["chi_j"] = float(p["chi_costo"])
    p["chi_j_bop"] = float(p["chi_costo"])
    return p


# Bloques conceptuales del Sandbox Interactivo de Calibración Paramétrica por Escuela
SANDBOX_SCHOOL_BLOCKS: Dict[str, Dict[str, List[str]]] = {
    "QPM_AR": {
        "1. Inercia Inflacionaria y Pass-Through": ["beta_lag", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Dinámica Salarial y Fricciones Laborales": ["rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "alpha_y_lag", "alpha_fisc", "phi_y_ia"],
        "3. Sector Externo y Reservas": ["elas_imp_y", "chi_costo", "eta_x_q", "alpha_ext", "alpha_q"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_y", "phi_q", "beta_ccl", "kappa_b"],
    },
    "SOE_MULTI": {
        "1. Inercia Inflacionaria y Pass-Through": ["beta_lag", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Dinámica Salarial y Fricciones Laborales": ["rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "omega_prim", "phi_y_ia"],
        "3. Sector Externo y Reservas": ["elas_imp_y", "chi_costo", "eta_x_q", "theta_tot_prim", "mu_imp_dom", "eta_res_embi"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_y", "phi_q", "beta_ccl", "kappa_b"],
    },
    "TANK_AR": {
        "1. Inercia Inflacionaria y Pass-Through": ["theta_calvo", "omega_index", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Dinámica Salarial y Fricciones Laborales": ["lambda_htm", "rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "alpha_y_lag", "alpha_r", "alpha_fisc", "hump_lag_share", "rho_g_pot", "eta_scarring", "phi_y_ia"],
        "3. Sector Externo y Reservas": ["elas_imp_y", "chi_costo", "eta_x_q", "alpha_ext", "alpha_q"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_q", "beta_ccl", "rho_b", "kappa_b"],
    },
    "TANK_MS": {
        "1. Inercia Inflacionaria y Pass-Through": ["theta_calvo", "omega_index", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Dinámica Salarial y No Transable (78% VAB)": ["lambda_htm", "rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "alpha_y_lag", "alpha_r", "alpha_fisc", "hump_lag_share", "rho_g_pot", "eta_scarring", "phi_y_ia"],
        "3. Sector Transable (22% VAB) y Reservas": ["omega_prim", "theta_tot_prim", "elas_imp_y", "chi_costo", "eta_x_q", "alpha_q"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_q", "beta_ccl", "rho_b", "kappa_b"],
    },
    "TANK_3S": {
        "1. Phillips T/NT y Pass-Through": ["theta_calvo", "omega_index", "omega_cpi_t", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Servicios No Transables (63% VAB) y Salarios": ["lambda_htm", "rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "alpha_y_lag", "alpha_r", "alpha_fisc", "hump_lag_share", "phi_y_ia"],
        "3. Industria (15%), Primario (22%) y Reservas": ["omega_ind", "eta_ind_q", "omega_prim", "theta_tot_prim", "elas_imp_y", "chi_costo", "eta_x_q", "alpha_q", "eta_fae_embi", "eta_fae_q", "eta_fae_r"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_q", "beta_ccl", "rho_b", "kappa_b"],
    },
    "TANK_BM_LAB": {
        "1. Phillips T/NT y Pass-Through": ["theta_calvo", "omega_index", "omega_cpi_t", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Servicios, Salarios y Mercado Laboral Dual": ["lambda_htm", "rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "rho_n", "eta_n_y", "eta_mono_n", "eta_u_n", "kappa_u_pi", "phi_y_ia"],
        "3. Industria, Primario y Sector Externo": ["omega_ind", "eta_ind_q", "omega_prim", "theta_tot_prim", "elas_imp_y", "chi_costo", "eta_x_q", "alpha_q", "eta_fae_embi", "eta_fae_q", "eta_fae_r"],
        "4. Bimonetarismo, Crédito y Regla Monetaria": ["rho_m", "eta_q_m", "kappa_m_pi", "eta_cred_y", "eta_cred_r", "eta_dep_embi", "rho_i", "phi_pi", "phi_q", "beta_ccl", "rho_b", "kappa_b"],
    },
    "HANK_LITE": {
        "1. Inercia Inflacionaria y Pass-Through": ["beta_lag", "beta_lead", "kappa_q", "kappa_y", "omega_brecha_pt"],
        "2. Dinámica Salarial y Fricciones Laborales": ["rho_w", "alpha_w", "gamma_w_y", "theta_w_q", "mpc_m", "phi_y_ia"],
        "3. Sector Externo y Reservas": ["elas_imp_y", "chi_costo", "eta_x_q", "alpha_ext", "alpha_q"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_pi", "phi_q", "beta_ccl", "rho_b", "kappa_b"],
    },
    "PK_SFC": {
        "1. Inercia Inflacionaria y Pass-Through": ["psi_1", "psi_2", "psi_3", "omega_brecha_pt"],
        "2. Dinámica Salarial y Fricciones Laborales": ["rho_w", "alpha_w_pk", "gamma_w_y", "theta_w_q", "psi_4", "phi_y_ia"],
        "3. Sector Externo y Reservas": ["elas_imp_y", "chi_costo", "eta_x_q", "zeta_res_q", "eta_res_embi"],
        "4. Regla Monetaria y Brecha Cambiaria": ["rho_i", "phi_q", "beta_ccl", "kappa_b", "theta_qf"],
    },
}


