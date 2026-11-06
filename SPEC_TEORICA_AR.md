# ESPECIFICACIÓN TÉCNICA Y MATEMÁTICA: PAMPA-MACROLAB v3.0 (ARGENTINA)

## 1. Contrato de Matrices, Variables Clave Unificadas y Solucionador
Todos los modelos DSGE/NK (M1, M2, M3, M4) y el modelo Poskeynesiano SFC (M5) deben heredar de `BaseDSGEModel` y devolver matrices compatibles con la forma canónica de espacio de estados de Klein (2000):
$$F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P z_{t-1} + Q \varepsilon_t$$
- Cada modelo define sus propios atributos dinámicos:
  - `state_names`: Lista de $N$ variables de estado.
  - `obs_names`: Lista de $M$ variables observables mapeadas a columnas del CSV.
  - `shock_names`: Lista de $K$ shocks estructurales.
  - `paradigm`: `"DSGE"` (expectativas racionales con punto de silla Blanchard-Kahn) o `"PK_SFC"` (expectativas adaptativas/estructuralistas con estabilidad espectral de Lyapunov).
  - `measurement_matrix(p, steady_state)`: Devuelve matriz $Z \in \mathbb{R}^{M \times N}$ y vector de constantes $D \in \mathbb{R}^M$ tales que $Y_t = D + Z z_t + v_t$.
- PROHIBIDO hardcodear $N=8$ o $M=7$ en el filtro de Kalman, en los diagnósticos o en el Fan Chart. El motor debe adaptarse dinámicamente a `len(model.state_names)` y `len(model.obs_names)`.

### 1.1 Unificación de las 6 Variables Macroeconómicas Clave de Salida
Para garantizar comparabilidad analítica estricta en proyecciones, funciones impulso-respuesta (IRFs) y pruebas de estrés, las **5 escuelas económicas** exponen obligatoriamente el vector estandarizado de 6 salidas clave $Y_t^{\text{key}} = D_{\text{key}} + Z_{\text{key}} z_t \in \mathbb{R}^6$ mediante `key_output_matrix(p, steady_state)` y `project_key_outputs(...)`:
1. **Crecimiento PIB (`y_growth` / `y_gap` $\leftrightarrow$ `pib_total`):** Tasa de crecimiento anual / brecha del PIB real agregado (%).
2. **Inflación Anualizada (`pi_anual` $\leftrightarrow$ `ipc_total`):** Variación trimestral anualizada del nivel general de precios (%).
3. **Tipo de Cambio Real Bilateral / Multilateral (`rer` $\leftrightarrow$ `tcr`):** Índice de competitividad cambiaria real (Equilibrio = 100; desvíos porcentuales $\hat{q}_t$).
4. **Salario Real (`w_real` $\leftrightarrow$ `salario_real`):** Variación interanual / brecha del salario real promedio RIPTE/INDEC (%).
5. **Brecha Cambiaria (`brecha` $\leftrightarrow$ `brecha_ccl`):** Prima cambiaria financiera CCL respecto al tipo de cambio oficial (% / pp).
6. **Variación de Reservas Internacionales Netas (`delta_nfa` / `reservas_usd` $\leftrightarrow$ `reservas_netas_var`):** Flujo trimestral de activos externos netos del BCRA ($\Delta \text{NFA}_t$, en miles de millones de USD).

### 1.2 Identidades Contables Duras y Restricciones Macroeconómicas Argentinas
Todos los modelos del laboratorio respetan dos cierres contables explícitos y dos cotas empíricas estructurales:

1. **Cierre Estricto de Balanza de Pagos (BoP) y Acumulación de Reservas:**
   El flujo trimestral de Reservas Internacionales Netas ($\Delta \text{NFA}_t$) está atado contablemente al saldo comercial y a la cuenta financiera:
   $$\Delta \text{NFA}_t = \rho_{\text{res}} \Delta \text{NFA}_{t-1} + \underbrace{\theta_X \hat{y}_t^{\text{exp}} + \phi_{q,\text{bop}} \hat{q}_t + \phi_{\text{tot}} \hat{tot}_t - s_M \varepsilon_{M,Y} \hat{y}_t}_{\text{Balanza Comercial } (BC_t)} - \underbrace{\left(\phi_{\text{cf}} \widehat{\text{embi}}_t + \phi_{\text{fisc}} \hat{fisc}_t\right)}_{\text{Drenaje Financiero y Gemelo}} + \varepsilon_t^{\text{res}}$$
   donde la **elasticidad ingreso de las importaciones** cumple estrictamente la regularidad empírica argentina **$\varepsilon_{M,Y} > 1.8$** (calibración base $\varepsilon_{M,Y} = 2.15 \in [1.85, 3.50]$, con coeficiente de apertura importadora $s_M = 0.18$, generando un drenaje comercial marginal $s_M \varepsilon_{M,Y} \approx 0.39$ USD MM trimestrales por punto de expansión del PIB interno).

2. **Restricción Cuasifiscal y Monetaria Consolidada (BCRA – Tesoro):**
   El costo real de esterilización de los pasivos remunerados del BCRA y deuda corta del Tesoro retroalimenta de forma endógena el impulso deficitario/cuasifiscal consolidado ($\hat{fisc}_t$, donde $\hat{fisc}_t > 0$ denota expansión neta del déficit primario + cuasifiscal):
   $$\hat{fisc}_t = \rho_{\text{fisc}} \hat{fisc}_{t-1} - \tau_{\text{auto}} \hat{y}_t + \theta_{\text{qf}} \hat{r}_{t-1} + \varepsilon_t^{\text{fisc}}, \qquad \theta_{\text{qf}} > 0$$
   El aumento de la carga cuasifiscal $\theta_{\text{qf}} \hat{r}_{t-1}$ presiona el riesgo soberano ($\widehat{\text{embi}}_t$), inyecta liquidez endógena en esquemas bimonetarios y amplía la brecha cambiaria si no media consolidación fiscal genuina.

3. **Cotas Empíricas Mínimas de Formación de Precios en Argentina:**
   - **Inercia inflacionaria estructural:** Toda curva de Phillips híbrida o ecuación de precios por costos/conflicto incorpora un componente retrospectivo mínimo **$\beta_{\text{lag}} \ge 0.45$** (modelos DSGE M1–M4) y **$\psi_1 \ge 0.45$** (modelo Poskeynesiano M5), reflejando indexación paritaria, tarifaria y contractual.
   - **Pass-through cambiario ponderado:** El traspaso a precios combina la depreciación del tipo de cambio oficial ($\Delta \hat{q}_t$) y la variación de la brecha cambiaria paralela/financiera ($\Delta \hat{b}_t$):
     $$\mathcal{PT}_t = (1 - \omega_b^{\text{eff}})\kappa_q (\hat{q}_t - \delta_q \hat{q}_{t-1}) + \omega_b^{\text{eff}} \kappa_b \Delta \hat{b}_t$$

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
15. `reservas_netas_var`: Variación Trimestral de Reservas Internacionales Netas (miles de millones USD)

## 3. Especificación de las Escuelas Macroeconómicas

### Modelo 1: QPM-AR / CRAWL-CEPO / FTPL (Línea Base Validada)
Mantiene la arquitectura compacta ($N=8, M=7$) de `app_dsge_bayesiano_ar.py`, incorporando inercia $\beta_{\text{lag}} \ge 0.45$, pass-through ponderado oficial/financiero, retroalimentación cuasifiscal $\theta_{\text{qf}} \hat{r}_{t-1}$ y proyección contable exacta de BoP ($\varepsilon_{M,Y} > 1.8$) sobre las 6 variables clave.

### Modelo 2: SOE-MULTI-AR (Economía Pequeña y Abierta de 3 Sectores)
Desagrega el producto total $\hat{y}_t = \omega_{\text{prim}} \hat{y}_t^{\text{prim}} + (1 - \omega_{\text{prim}}) \hat{y}_t^{\text{dom}}$ con $\omega_{\text{prim}} = 0.22$:
- Sector Primario Exportador ($\hat{y}_t^{\text{prim}}$): Impulsado por Términos de Intercambio ($\hat{tot}_t$), competitividad cambiaria rezagada ($\hat{q}_{t-1}$, rezago biológico/extractivo) y shocks climáticos/Vaca Muerta ($\varepsilon_t^{\text{agro}}$), insensible a la tasa de interés en pesos y al salario local.
- Sector Doméstico/No Transable ($\hat{y}_t^{\text{dom}}$): Sensible a la tasa real ($-\alpha_r \hat{r}_t$), al impulso fiscal ($\alpha_f \hat{fisc}_t$) y contractivo en el corto plazo ante saltos cambiarios (licuación de ingreso disponible urbano).
- Acumulación de Reservas ($\hat{res}_t = \Delta \text{NFA}_t$): Cierre explícito de Balanza de Pagos con elasticidad ingreso de importaciones $\varepsilon_{M,Y} > 1.8$ sobre la absorción doméstica, reduciendo endógenamente el EMBI cuando acumula RIN.

### Modelo 3: TANK-AR (Two-Agent New Keynesian con Hoja de Balance y Trabajadores Informales)
- Agentes Hand-to-Mouth ($\lambda \in [0.35, 0.55]$): Consumen exactamente su ingreso laboral corriente ($\hat{c}_t^H = \hat{w}_t + \hat{y}_t$).
- Agentes Ricardianos ($1-\lambda$): Suavizan consumo vía ecuación de Euler intertemporal y arbitran entre pesos y activos dolarizados según la brecha cambiaria ($\hat{b}_t$).
- Canal de Devaluación Contractiva (Díaz-Alejandro / Krugman-Taylor): Una aceleración del crawl o salto devaluatorio ($\Delta \hat{q}_t > 0$) licúa el salario real de corto plazo ($\hat{w}_t = \rho_w \hat{w}_{t-1} - \theta_w \Delta \hat{q}_t + \gamma_w \hat{y}_t - \theta_\pi \Delta \hat{\pi}_t + \varepsilon_t^w$), deprimiendo el consumo de los agentes Hand-to-Mouth con elasticidad proporcional a $\lambda$ y sumando efecto hoja de balance.

### Modelo 4: HANK-LITE-AR (Heterogeneidad de Liquidez y Portafolio Bimonetario en Espacio de Estados)
Aproximación lineal en espacio de estados inspirada en Auclert et al. (2021):
- Añade la variable de estado de Liquidez Real en Pesos ($\hat{m}_t$) y Dolarización de Portafolio / Brecha ($\hat{b}_t$).
- Propensión Marginal a Consumir (MPC) elevada sobre transferencias fiscales y saldos reales; un salto cambiario licúa saldos reales en pesos ($\hat{m}_t$) y contrae el gasto privado.
- Pass-through cambiario dependiente del régimen de brecha: la inflación núcleo responde tanto al crawl oficial como a la variación de la brecha cambiaria ($\kappa_b \Delta \hat{b}_t$) con inercia $\beta_{\text{lag}} \ge 0.45$.

### Modelo 5: PK-SFC-AR (Poskeynesiano / Estructuralista Latinoamericano de Puja Distributiva)
- Inflación por Conflicto Distributivo y Costos (Kalecki / Pazos / Frenkel):
  $$\pi_t = \beta_{\text{lead}}^{\text{pk}} \mathbb{E}_t[\pi_{t+1}] + \psi_1 \pi_{t-1} + \psi_2 \Delta e_t^{\text{pond}} + \psi_3 \pi_t^{\text{reg}} + \psi_4 (\hat{w}_t^{\text{target}} - \nu_w \hat{w}_{t-1}) + \varepsilon_t^\pi$$
  con inercia indexatoria $\psi_1 \ge 0.45$ y expectativas forward-looking acotadas ($\beta_{\text{lead}}^{\text{pk}} \le 0.15$).
- Curva de Puja Salarial Estabilizada (Stock-Flow Consistent): Paritarias escalonadas con recomposición parcial hacia la meta sindical $\hat{w}_t^{\text{target}} = \gamma_w \hat{y}_t$ ($\hat{w}_t = (1-\chi_w)\hat{w}_{t-1} + \gamma_w \hat{y}_t - \theta_w \Delta \hat{q}_t - \theta_\pi \Delta \hat{\pi}_t + \varepsilon_t^w$, $\chi_w \in (0, 1)$), evitando raíces unitarias o espirales explosivas.
- Demanda Wage-Led vs. Cierre Externo Stop-and-Go (Braun-Joy / Canitrot): La expansión interna y salarial impulsa el PIB pero drena reservas con elasticidad importadora $\varepsilon_{M,Y} > 1.8$, induciendo depreciación real correctiva estabilizadora ($\hat{q}_t$) que recompone el balance externo con estabilidad espectral de Lyapunov ($\rho(P) < 1, \Sigma_z \succeq 0$).

## 4. Módulo de Torneo de Modelos y Combinación Óptima (Pestaña 6)
Ejecuta simultáneamente el Backtesting Fuera de Muestra (ej. corte en 2024Q1) sobre los 5 modelos seleccionados y calcula:
1. Tabla comparativa de RMSE, MAE, U de Theil y Log-Marginal Likelihood (Laplace/Harmonic Mean) por variable para cada escuela económica.
2. Gráfico superpuesto ("Consenso vs. Escuelas"): muestra el dato real, las trayectorias proyectadas por cada escuela y el "Pronóstico Combinado BMA" ponderado por la inversa del MSE de backtesting.

## 5. Diagnóstico Espectral y Stress-Testing Estandarizado (`core/diagnostics.py`)
1. **`check_stability(model)`:** Verifica formalmente autovalores del lápiz generalizado QZ y de la matriz de transición $P$: condición de punto de silla de **Blanchard-Kahn** para modelos DSGE (M1–M4) y **estabilidad espectral de Lyapunov** ($\rho(P) < 1$ y covarianza estacionaria definida positiva $\Sigma_z$) para el modelo Poskeynesiano SFC (M5), auditando además el cumplimiento de las cotas empíricas argentinas ($\beta_{\text{lag}}, \psi_1 \ge 0.45$; $\varepsilon_{M,Y} > 1.8$).
2. **`run_stress_tests(model)`:** Ejecuta 3 shocks estructurales estandarizados a 8 trimestres y evalúa la consistencia teórica (`PASS` / `FAIL`):
   - **Shock 1 — Salto cambiario / crawl (`+10%`):** Verifica caída inicial del salario real (`w_real`) y contracción/estancamiento transitorio de la actividad (`y_growth`), capturando el canal Díaz-Alejandro / Krugman-Taylor.
   - **Shock 2 — Suba de tasa de política monetaria (`+500 pb`):** Verifica transmisión gradual y costo contractivo sobre el nivel de actividad.
   - **Shock 3 — Expansión de gasto público primario (`+1.5% PIB`):** Verifica impulso de demanda interna acompañado de deterioro en cuenta corriente y caída de reservas internacionales netas (`delta_nfa` / `reservas_usd`).