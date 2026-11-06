# ESPECIFICACIÓN TÉCNICA Y MATEMÁTICA: PAMPA-MACROLAB v3.0 (ARGENTINA)

## 1. Contrato de Matrices y Convención del Solucionador
Todos los modelos DSGE/NK (M1, M2, M3, M4) deben heredar de `BaseDSGEModel` y devolver matrices compatibles con la forma canónica de Klein (2000):
$$F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0$$
- Cada modelo define sus propios atributos:
  - `state_names`: Lista de $N$ variables de estado.
  - `obs_names`: Lista de $M$ variables observables mapeadas a columnas del CSV.
  - `shock_names`: Lista de $K$ shocks estructurales.
  - `measurement_matrix(p, steady_state)`: Devuelve matriz $Z \in \mathbb{R}^{M \times N}$ y vector de constantes $D \in \mathbb{R}^M$ tales que $Y_t = D + Z z_t + v_t$.
- PROHIBIDO hardcodear $N=8$ o $M=7$ en el filtro de Kalman o en el Fan Chart. El motor debe adaptarse dinámicamente a `len(model.state_names)` y `len(model.obs_names)`.

## 2. Diccionario de Datos Maestro (`dataset_maestro_ar.csv`)
El generador sintético calibrado con historia real argentina (2020Q1-2026Q3) y el cargador CSV deben soportar las siguientes 15 series trimestrales:
1. `trimestre`: String (ej. 2024Q1)
2. `pib_total`: Crecimiento PIB Anual (%)
3. `pib_agro_min`: Crecimiento PIB Primario Exportador Agro/Energía/Minería (%)
4. `pib_no_transable`: Crecimiento PIB Mercado Interno Industria/Comercio/Construcción (%)
5. `ipc_total`: Inflación Trimestral Anualizada (%)
6. `ipc_nucleo`: Inflación Núcleo Anualizada (%)
7. `ipc_regulados`: Inflación Tarifas y Regulados Anualizada (%)
8. `tcr`: Índice Tipo de Cambio Real Multilateral (Equilibrio=100)
9. `brecha_ccl`: Brecha Cambiaria Financiera CCL vs Oficial (%)
10. `tasa_bcra`: Tasa de Política Monetaria (% TNA)
11. `embi`: Prima de Riesgo Soberano EMBI (pb)
12. `fisc_primario`: Resultado Fiscal Primario (% PIB, +=Superávit)
13. `tot`: Índice de Términos de Intercambio (Base=100)
14. `salario_real`: Variación Interanual Salario Real Promedio RIPTE/INDEC (%)
15. `reservas_netas_var`: Variación Trimestral de Reservas Internacionales Netas ( miles de millones USD)

## 3. Especificación de las Escuelas Macroeconómicas

### Modelo 1: QPM-AR / CRAWL-CEPO / FTPL (Línea Base Validada)
Mantener intactas las 3 variantes ya calibradas en `app_dsge_bayesiano_ar.py` ($N=8, M=7$).

### Modelo 2: SOE-MULTI-AR (Economía Pequeña y Abierta de 3 Sectores)
Desagrega el producto total $\hat{y}_t = \omega_{\text{prim}} \hat{y}_t^{\text{prim}} + (1 - \omega_{\text{prim}}) \hat{y}_t^{\text{dom}}$ con $\omega_{\text{prim}} = 0.22$:
- Sector Primario Exportador ($\hat{y}_t^{\text{prim}}$): Impulsado por Términos de Intercambio ($\hat{tot}_t$), Tipo de Cambio Real ($\hat{q}_t$) y shocks climáticos/Vaca Muerta ($\varepsilon_t^{\text{agro}}$), insensible a la tasa de interés en pesos y al salario local.
- Sector Doméstico/No Transable ($\hat{y}_t^{\text{dom}}$): Sensible a la tasa real ($-\alpha_r \hat{r}_t$), al impulso fiscal ($\alpha_f \hat{fisc}_t$) y al salario real ($\alpha_w \hat{w}_t$).
- Acumulación de Reservas ($\hat{res}_t$): Depende positivamente del superávit comercial ($\hat{y}_t^{\text{prim}} - \mu \hat{y}_t^{\text{dom}} + \phi_q \hat{q}_t$) y reduce endógenamente el EMBI.

### Modelo 3: TANK-AR (Two-Agent New Keynesian con Hoja de Balance y Trabajadores Informales)
- Agentes Hand-to-Mouth ($\lambda \in [0.35, 0.55]$): Consumen exactamente su ingreso laboral corriente ($\hat{c}_t^H = \hat{w}_t + \hat{y}_t$).
- Agentes Ricardianos ($1-\lambda$): Suavizan consumo vía ecuación de Euler intertemporal y arbitran entre pesos y activos dolarizados según la brecha cambiaria ($\hat{b}_t$).
- Canal de Devaluación Contractiva (Díaz-Alejandro / Krugman-Taylor): Una aceleración del crawl o salto devaluatorio ($\Delta \hat{q}_t > 0$) licúa el salario real de corto plazo ($\hat{w}_t = \hat{w}_{t-1} - \theta_w \Delta \hat{q}_t + \gamma_w \hat{y}_t$), deprimiendo el consumo de los agentes Hand-to-Mouth con elasticidad proporcional a $\lambda$.

### Modelo 4: HANK-LITE-AR (Heterogeneidad de Liquidez y Portafolio Bimonetario en Espacio de Estados)
Aproximación lineal en espacio de estados inspirada en Auclert et al. (2021):
- Añade la variable de estado de Liquidez Real en Pesos ($\hat{m}_t$) y Dolarización de Portafolio / Brecha ($\hat{b}_t$).
- Propensión Marginal a Consumir (MPC) elevada sobre transferencias fiscales y saldos reales.
- Pass-through cambiario dependiente del régimen de brecha: la inflación núcleo responde tanto al crawl oficial como a la variación de la brecha cambiaria ($\kappa_b \Delta \hat{b}_t$).

### Modelo 5: PK-SFC-AR (Poskeynesiano / Estructuralista Latinoamericano de Puja Distributiva)
- Inflación por Conflicto Distributivo y Costos (Kalecki / Pazos / Frenkel):
  $$\pi_t = \psi_1 \pi_{t-1} + \psi_2 \Delta e_t + \psi_3 \pi_t^{\text{reg}} + \psi_4 (\hat{w}_t^{\text{target}} - \hat{w}_{t-1}) + \varepsilon_t^\pi$$
  No asume expectativas racionales forward-looking dominantes ($\beta_{\text{lead}} \le 0.15$).
- Demanda Wage-Led en el mercado interno vs. Restricción Externa (Stop-and-Go de Braun-Joy / Canitrot): La expansión del salario real impulsa el consumo doméstico, pero deteriora la balanza comercial y drena reservas ($\hat{res}_t$), forzando devaluaciones correctivas si las reservas caen bajo el umbral crítico.

## 4. Módulo de Torneo de Modelos y Combinación Óptima (Pestaña 6)
Implementar una pestaña dedicada que ejecute simultáneamente el Backtesting Fuera de Muestra (ej. corte en 2024Q1) sobre los 5 modelos seleccionados y calcule:
1. Tabla comparativa de RMSE, MAE, U de Theil y Log-Marginal Likelihood (Laplace/Harmonic Mean) por variable para cada escuela económica.
2. Gráfico superpuesto ("Consenso vs. Escuelas"): muestra el dato real, las trayectorias proyectadas por cada escuela (QPM, SOE-Multi, TANK, HANK, Poskeynesiano) y el "Pronóstico Combinado BMA" ponderado por la inversa del MSE de backtesting.