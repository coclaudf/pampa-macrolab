# ESPECIFICACIÓN TÉCNICA Y MATEMÁTICA: PAMPA-MACROLAB v3.5 (ARGENTINA)

## 1. Contrato de Matrices, Variables Clave Unificadas y Solucionador
Todos los modelos DSGE/NK (M1, M2, M3, M4) y el modelo Poskeynesiano SFC (M5) heredan de `BaseDSGEModel` y devuelven matrices compatibles con la forma canónica de espacio de estados de Klein (2000):
$$F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P z_{t-1} + Q \varepsilon_t$$
- Cada modelo define sus propios atributos dinámicos:
  - `state_names`: Lista de $N$ variables de estado.
  - `obs_names`: Lista de $M$ variables observables mapeadas a columnas del CSV.
  - `shock_names`: Lista de $K$ shocks estructurales.
  - `paradigm`: `"DSGE"` (expectativas racionales con punto de silla Blanchard-Kahn) o `"PK_SFC"` (expectativas adaptativas/estructuralistas con estabilidad espectral de Lyapunov).
  - `measurement_matrix(p, steady_state)`: Devuelve matriz $Z \in \mathbb{R}^{M \times N}$ y vector de constantes $D \in \mathbb{R}^M$ tales que $Y_t = D + Z z_t + v_t$.
- Adaptabilidad dinámica: El filtro de Kalman, diagnósticos clínicos y fan charts se adaptan dinámicamente a `len(model.state_names)` y `len(model.obs_names)`.

### 1.1 Unificación de las 6 Variables Macroeconómicas Clave de Salida
Para garantizar comparabilidad analítica estricta en proyecciones, funciones impulso-respuesta (IRFs) y pruebas de estrés, las **5 escuelas económicas** exponen obligatoriamente el vector estandarizado de 6 salidas clave $Y_t^{\text{key}} = D_{\text{key}} + Z_{\text{key}} z_t \in \mathbb{R}^6$ mediante `key_output_matrix(p, steady_state)` y `project_key_outputs(...)`:
1. **Crecimiento PIB (`y_growth` / `y_gap` $\leftrightarrow$ `pib_total`):** Tasa de crecimiento anual / brecha del PIB real agregado (%).
2. **Inflación Anualizada (`pi_anual` $\leftrightarrow$ `ipc_total`):** Variación trimestral anualizada del nivel general de precios (%).
3. **Tipo de Cambio Real Bilateral / Multilateral (`rer` $\leftrightarrow$ `tcr`):** Índice de competitividad cambiaria real (Equilibrio = 100; desvíos porcentuales $\hat{q}_t$).
4. **Salario Real (`w_real` $\leftrightarrow$ `salario_real`):** Variación interanual / brecha del salario real promedio RIPTE/INDEC (%).
5. **Brecha Cambiaria (`brecha` $\leftrightarrow$ `brecha_ccl`):** Prima cambiaria financiera CCL respecto al tipo de cambio oficial (% / pp).
6. **Variación de Reservas Internacionales Netas (`delta_nfa` / `reservas_usd` $\leftrightarrow$ `reservas_netas_var`):** Flujo trimestral de activos externos netos del BCRA ($\Delta \text{NFA}_t$, en miles de millones de USD).

### 1.2 Identidades Contables Duras y Restricciones Macroeconómicas Argentinas
Todos los modelos del laboratorio respetan cierres contables explícitos y cotas empíricas estructurales:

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

### 1.3 Identidad de Devaluación Nominal Oficial ($\Delta e_t$) y Dinámica del Tipo de Cambio Real
Para contrastar de forma directa y transparente propuestas de corrección cambiaria discreta (por ejemplo, saltos del $+15\%$ o $+18\%$ en el tipo de cambio oficial nominal), el sistema formaliza el canal canónico de devaluación nominal $\varepsilon_t^e \equiv \Delta \ln E_t$:
$$\Delta q_t = \Delta e_t + \pi_t^* - \pi_t$$
Bajo la aproximación de economía pequeña con inflación externa normalizada $\pi_t^* \approx 0$, la devaluación nominal se distribuye estructuralmente en tres componentes simultáneos:
1. **Salto Inicial en el Tipo de Cambio Real:** $\varepsilon_t^q = \Delta e_t \cdot (1 - \text{PT}_{\text{inmediato}})$.
2. **Presión de Costos Importados en la Curva de Phillips:** $\varepsilon_t^\pi = \Delta e_t \cdot \kappa_q$.
3. **Licuación Inicial Transitoria del Salario Real:** $\varepsilon_t^w = - \Delta e_t \cdot 0.38$, reflejando la erosión del poder adquisitivo antes de la apertura de negociaciones colectivas.

### 1.4 Espirales de Segunda Vuelta: Recomposición Paritaria en la Curva de Phillips
A diferencia de los modelos de economías avanzadas donde los salarios reales se ajustan de manera suave o pasiva, en Argentina las paritarias escalonadas generan una fuerte persistencia inflacionaria de segunda vuelta (*second-round wage-price spiral*).
En los modelos M1 (QPM), M3 (TANK) y M4 (HANK-Lite), la curva de Phillips incorpora formalmente el término de aceleración por recuperación salarial rezagada:
$$\pi_t = \beta_{\text{lag}} \pi_{t-1} + \beta_{\text{lead}} \mathbb{E}_t[\pi_{t+1}] + \kappa_y \hat{y}_t + \mathcal{PT}_t + \underbrace{\kappa_w (\hat{w}_{t-1} - \hat{w}_{t-2}^*)}_{\text{Empuje de Costos Paritarios}} + \varepsilon_t^\pi$$
donde $\kappa_w > 0$ transmite la recomposición salarial a precios cuando el salario real fue licuado en trimestres previos, impidiendo que la inflación se extinga de manera artificialmente rápida tras una devaluación.

### 1.5 Mecanismo de Aprendizaje Adaptativo Endógeno y Credibilidad de Metas (Crítica de Lucas)
En regímenes de desinflación o shocks de política en economías con alta memoria inflacionaria, la hipótesis de expectativas racionales con metas perfectamente creíbles ($\omega = 1$) subestima sistemáticamente la persistencia.
Siguiendo la literatura de aprendizaje adaptativo bayesiano (Evans & Honkapohja 2001; Sargent 1999), el motor de backtest fuera de muestra (`core/backtest.py`) implementa la actualización endógena del ancla nominal cuando la credibilidad es imperfecta ($\omega < 1$):
$$\pi_{t+1}^{\text{meta}} = \pi_t^{\text{meta}} + K_t \cdot \max\left(0, \; \pi_t^{\text{efectiva}} - \pi_t^{\text{meta}}\right)$$
$$K_t = 0.35 \cdot (1 - \omega)$$
- Si $\omega = 1.0$ (Credibilidad Plena / Hipótesis Cohan): $K_t = 0$, los agentes descuentan que el desvío es transitorio y el ancla permanece inalterada en la meta anunciada.
- Si $\omega < 1.0$ (Credibilidad Imperfecta / Estándar Histórico Argentino): Las sorpresas inflacionarias devalutorias desanclan las expectativas futuras, generando una persistencia de entre $5$ y $13$ puntos porcentuales adicionales de inflación en el horizonte prospectivo.

---

## 2. Arquitectura de Datos Dual: Base Mensual (`Base_de_datos.csv`, 28 col.) y Dataset Maestro (`dataset_maestro_ar.csv`, 21 col.)

### 2.1 Dataset Maestro Trimestral (`dataset_maestro_ar.csv`)
El núcleo analítico y los filtros de Kalman consumen **21 columnas trimestrales estandarizadas** (`trimestre` + **20 series numéricas**, ventana por defecto `2020Q1–2026Q3`, extensible en Tab 9 a `2016Q1+` o `2005Q1+` desde la base mensual; ver detalle completo en [`docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md`](docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md)):
1. `trimestre`: Identificador temporal (ej. `2026Q3`).
2. `pib_total`: Crecimiento PIB Anual (% i.a.).
3. `pib_agro_min`: Crecimiento VAB Primario Exportador Agro/Energía/Minería (% i.a., 22% VAB).
4. `pib_no_transable`: Crecimiento VAB No Primario (% i.a., 78% VAB = Servicios 63% + Industria 15%).
5. `pib_industria`: Crecimiento VAB Industria Manufacturera (% i.a., 15% VAB; observable nativa en `TANK_3S`).
6. `ipc_total`: Inflación Trimestral Anualizada (%).
7. `ipc_nucleo`: Inflación Núcleo Anualizada (%; observable nativa de $\pi_{\text{core}}$ en `TANK_3S`).
8. `ipc_regulados`: Inflación Tarifas y Regulados Anualizada (%; observable nativa de $\pi_{\text{reg}}$ en `TANK_3S`).
9. `ipc_bienes`: Inflación Bienes Anualizada (%; observable nativa de $\pi_t$ Transable en `TANK_3S`).
10. `ipc_servicios`: Inflación Servicios Anualizada (%; observable nativa de $\pi_{nt}$ No Transable en `TANK_3S`).
11. `tcr`: Índice Tipo de Cambio Real Multilateral ITCRM (Equilibrio = `tcr_eq`).
12. `brecha_ccl`: Brecha Cambiaria Financiera CCL vs Oficial (% / pp).
13. `tasa_bcra`: Tasa de Política Monetaria (% TNA, serie continua BADLAR `tasa_badlar`).
14. `embi`: Prima de Riesgo Soberano EMBI (pb).
15. `fisc_primario`: Resultado Fiscal Primario LTM 4Q (% PIB, $+ =$ Superávit).
16. `tot`: Índice de Términos de Intercambio (Base 2004 = 100).
17. `salario_real`: Variación Interanual Salario Real Promedio RIPTE/INDEC (%).
18. `reservas_netas_var`: Flujo Trimestral de Reservas Internacionales (miles de millones USD).
19. `rin_stock_bn`: Stock de Reservas Internacionales Netas `RIN_Neta_Tesoro` al cierre del trimestre (miles de millones USD; observable nativa de `rin_stock` en `TANK_3S`).
20. `deuda_pib`: Deuda Pública Bruta de la Administración Central (% PIB LTM 4Q; observable nativa de `d_pib` en `TANK_3S`).
21. `m2_real_var`: Variación Interanual de M2 Privado Real deflactado por IPC (% i.a.).

### 2.2 Puente Matemático Mensual–Trimestral y Desagregación (`data/monthly_bridge.py`)
La fuente primaria observada es `data/Base_de_datos.csv` (`2004-01` en adelante, 28 columnas, delimitador `;`). Los insumos oficiales siguen las convenciones exactas del INDEC, BCRA y Secretaría de Finanzas:
- `emae_desestac` e `ipi_manufacturero`: Índices mensuales de actividad general e industrial INDEC (con puentes OLS históricos $r \approx 0.99$ hacia `pib_total` y `pib_industria` para trimestres pendientes).
- `pib_total` y `pib_industria`: Variación interanual del PIB (**INDEC Cuadro 2**) y nivel real de VAB manufacturero (auto-convertido a `% i.a.`).
- `pib_corriente`: PIB nominal a precios corrientes sin ajuste estacional (**INDEC Cuadro 8**), expresado en **valores anualizados** ($\text{PIB}^{\text{Cuadro 8}}_t = 4 \times \text{PIB}^{q}_t$).
- `fisc_primario` y `deuda_bruta_usd`: Resultado primario mensual base caja (millones de ARS) y stock de deuda bruta (millones de USD, valuado al `tc_oficial` de cierre), ambos divididos por el **PIB nominal LTM 4Q** ($\sum_{j=0}^3 \text{PIB}^{\text{Cuadro 8}}_{t-j}/4$).

Al detectar un archivo mensual más reciente o una carga desde la interfaz, `monthly_bridge.py` ejecuta las siguientes transformaciones auditables:
1. **Inflación Trimestral Anualizada Exacta:**
   $$\pi_q = \left[\left(\prod_{m \in q} \left(1 + \frac{\pi_m}{100}\right)\right)^{12/n_q} - 1\right] \cdot 100$$
2. **Normalización Cambiaria y Tasa:** `brecha_ccl` expresada en ratio decimal se reescala automáticamente a puntos porcentuales ($\times 100$); `tasa_bcra` se mapea a `tasa_badlar`.
3. **Resultado Primario Base Caja (% PIB) — Estándar INDEC Cuadro 8 ÷ 4 y Acumulado Móvil 4T (LTM):**
   Dado que `pib_corriente` proviene de INDEC Cuadro 8 a tasa anualizada y los flujos base caja AIF presentan fuerte estacionalidad intra-anual (SAC/aguinaldo en Q2 y Q4, vencimientos impositivos), se convierte primero el denominador a flujo trimestral efectivo ($\text{PIB}^q_t = \text{PIB}^{\text{Cuadro 8}}_t / 4$) y se calcula el **ratio acumulado móvil de 4 trimestres (4Q LTM)** sobre pares válidos completos desde `2004Q1` antes de recortar la ventana:
   $$\text{fisc\_primario}_t^{\text{LTM}} = \frac{\sum_{j=0}^{3} \text{AIF}_{t-j}}{\sum_{j=0}^{3} \left(\text{PIB}_{t-j}^{\text{Cuadro 8}} / 4\right)} \times 100$$
   *(Criterio estándar de bancos centrales y consultoras macroeconómicas para neutralizar la estacionalidad del aguinaldo sin distorsionar el nivel anual del resultado fiscal).* Cuando falta el `pib_corriente` del trimestre más reciente (ej. `2026Q3`), se completa en unidades anualizadas de Cuadro 8 mediante:
   $$\text{PIB}_t^{\text{corr}} = \text{PIB}_{t-4}^{\text{corr}} \cdot \left(\frac{\overline{\text{EMAE}}_t}{\overline{\text{EMAE}}_{t-4}}\right) \cdot \left(\frac{\overline{\text{IPC}}_t}{\overline{\text{IPC}}_{t-4}}\right)$$
4. **Puente Sombra EMAE $\to$ PIB e Identidad Contable Sectorial:** Si `pib_total` falta para un trimestre completo con EMAE publicado, se aplica la regresión OLS histórica $\widehat{\text{pib\_total}}_t = \hat{a} + \hat{b}\,\text{EMAE}_t^{\text{a/a}}$ ($r \approx 0.992$). Asimismo, se impone en todo trimestre la identidad exacta:
   $$\text{pib\_no\_transable}_t = \frac{\text{pib\_total}_t - 0.22 \cdot \text{pib\_agro\_min}_t}{0.78}$$
5. **Desagregación Mensual Consistente de Pronósticos y Control REM:** Mediante interpolación monótona PCHIP (`_smooth_quarterly_rates_to_monthly` y `_smooth_quarterly_levels_to_monthly`), las trayectorias trimestrales proyectadas se desagregan a meses calendario preservando el compuesto inflacionario trimestral y las medias trimestrales de nivel, conservando observaciones reales de trimestres parciales (`Observado (Trim. Parcial)`) y reportando la brecha frente al benchmark `rem_ipc_exp` (`dif_vs_rem_pp`, estrictamente visual, nunca como ancla endógena del modelo).
6. **Respaldo Visual Kalman (`fill_trailing_nans_with_kalman`):** Cualquier `NaN` residual en extremos de series trimestrales se completa en la capa visual mediante el promedio ponderado por BMA de `y_filt_all` (con etiqueta explícita `(Est.)`).

### 2.3 Calibración Empírica de Equilibrios de Largo Plazo (`STEADY_STATE_DEFAULTS`)
Un índice con base `2004=100` (`tot`, `tcr`) no representa necesariamente su equilibrio macroeconómico de mediano plazo en 2026+. Para evitar saltos espurios de reversión hacia valores históricos obsoletos, `core/catalog.py` (`STEADY_STATE_DEFAULTS`) y `data/monthly_bridge.py` (`estimate_empirical_steady_states`) fijan las metas de largo plazo por evidencia empírica y estándar de bancos centrales:
- **Términos de Intercambio (`tot_eq = 136.8`):** Media muestral post-`2016Q1` de `tot` (base `2004=100` en `Base_de_datos.csv` oscila entre `125` y `148` tras el cambio estructural agro-energético).
- **Tipo de Cambio Real de Equilibrio (`tcr_eq = 116.7`):** Mediana muestral post-`2016Q1` del ITCRM, consistente con un balance comercial sostenible y competitividad histórica libre de atraso cambiario extremo.
- **Crecimiento Potencial (`pib_pot_growth = 2.2%`, `pib_prim_pot = 3.6%`, `pib_dom_pot = 1.8%`):** Media histórica muestral completa de crecimiento real respetando $0.22 \cdot 3.6 + 0.78 \cdot 1.8 \approx 2.20\%$.
- **Anclas Nominales y Soberanas de Régimen:** Meta de inflación de mediano plazo `pi_meta = 14.0%`, regulados `pi_reg_eq = 15.0%`, brecha de equilibrio `brecha_eq = 5.0%`, tasa real neutral `r_neutral = 4.5%`, riesgo soberano de equilibrio `embi_eq = 550.0 pb`, superávit primario de consolidación `superavit_eq = 1.35% PIB`, crecimiento salarial real de productividad `salario_real_eq = 2.0%` y acumulación de reservas `reservas_var_eq = 1.2 MM USD/trim`.

### 2.4 Convergencia Gradual Adaptativa (Kalman) y Cotas de Dominio Post-Proyección
1. **Sendero Adaptativo de Equilibrio (`compute_kalman_anchor_path`):** En el Tablero 1, el sistema habilita por defecto (`tab1_use_adaptive_anchors = True`) la convergencia gradual desde las tendencias latentes filtradas por Kalman hacia `STEADY_STATE_DEFAULTS` mediante un decaimiento $\lambda^h$ ($\lambda = 0.82$), evitando saltos abruptos de un solo trimestre en inflación o tipo de cambio real (estándar QPM/FMI). Asimismo, las cotas del filtro de Kalman para `tot_tr` (`[70, 180]`) y `tcr_tr` (`[60, 190]`) en `core/backtest.py` respetan la escala real `2004=100` sin recortar los datos observados.
2. **Pisos de Dominio Económico Post-Proyección (`OBSERVABLE_DOMAIN_FLOORS` en `core/forecasting.py`):** En niveles observables proyectados, ciertas variables poseen cotas económicas naturales (`brecha_ccl >= 0.0`, `embi >= min(150.0, embi_eq)`, `tcr >= 40.0`, `tasa_bcra >= 0.0`, `tot >= 40.0`) que evitan brechas negativas o spreads soberanos inverosímiles en escenarios de estabilización agresiva. Estas cotas se aplican **exclusivamente post-proyección** sobre las series observables agregadas (`mean_obs` y `mean_all_obs`), sin alterar jamás las matrices estructurales $(F, G, H, M)$, las leyes de transición $(P, Q)$ ni las funciones de impulso-respuesta en desvíos (`deviations_only=True`).

---

## 3. Especificación de las Escuelas Macroeconómicas

### Modelo 1: QPM-AR (Semi-Estructural Estándar BCRA / FMI)
- **Bloque de Demanda (Curva IS Abierta):**
  $$\hat{y}_t = \alpha_{\text{lag}} \hat{y}_{t-1} + \alpha_{\text{lead}} \mathbb{E}_t[\hat{y}_{t+1}] - \alpha_r (\hat{r}_t - \bar{r}) + \alpha_q \hat{q}_t + \alpha_f \hat{fisc}_t + \varepsilon_t^y$$
- **Bloque de Precios (Curva de Phillips Híbrida con Segunda Vuelta):**
  $$\pi_t = \beta_{\text{lag}} \pi_{t-1} + \beta_{\text{lead}} \mathbb{E}_t[\pi_{t+1}] + \kappa_y \hat{y}_t + \kappa_q \Delta \hat{q}_t + \kappa_w (\hat{w}_{t-1} - \hat{w}_{t-2}) + \varepsilon_t^\pi$$
- **Regla de Política Monetaria (Taylor con Suavización):**
  $$i_t = \rho_i i_{t-1} + (1 - \rho_i) \left[ \bar{r} + \pi_t^{\text{meta}} + \phi_\pi (\pi_t - \pi_t^{\text{meta}}) + \phi_y \hat{y}_t + \phi_q \hat{q}_t \right] + \varepsilon_t^i$$
  *Requisito de Estabilidad:* Principio de Taylor $\phi_\pi > 1.0$ para unicidad de Blanchard-Kahn.

### Modelo 2: SOE-MULTI-AR (Economía Pequeña y Abierta Multisectorial)
Desagrega el producto total $\hat{y}_t = \omega_{\text{prim}} \hat{y}_t^{\text{prim}} + (1 - \omega_{\text{prim}}) \hat{y}_t^{\text{dom}}$ con $\omega_{\text{prim}} = 0.22$:
- **Sector Primario Exportador ($\hat{y}_t^{\text{prim}}$):** Impulsado por Términos de Intercambio ($\hat{tot}_t$), competitividad cambiaria rezagada ($\hat{q}_{t-1}$, rezago biológico/extractivo) y shocks climáticos/Vaca Muerta ($\varepsilon_t^{\text{agro}}$), insensible a la tasa de interés local.
- **Sector Doméstico/No Transable ($\hat{y}_t^{\text{dom}}$):** Sensible a la tasa real ($-\alpha_r \hat{r}_t$), al impulso fiscal ($\alpha_f \hat{fisc}_t$) y contractivo en el corto plazo ante saltos cambiarios (licuación de ingreso disponible urbano).
- **Cierre Externo:** Balanza de pagos con elasticidad importadora $\varepsilon_{M,Y} > 1.8$, transmitiendo reservas a prima de riesgo soberano.

### Modelo 3: TANK-AR (Two-Agent New Keynesian con Fricciones Financieras)
- **Hogares Hand-to-Mouth ($\lambda \in [0.35, 0.55]$):** Consumen íntegramente su ingreso laboral corriente ($\hat{c}_t^H = \hat{w}_t + \hat{y}_t$).
- **Hogares Ricardianos ($1-\lambda$):** Suavizan consumo intertemporalmente mediante ecuación de Euler y arbitran portafolios en pesos y dólares.
- **Canal Díaz-Alejandro:** La devaluación nominal/real licúa el salario real inmediato, provocando una contracción transitoria del consumo agregado proporcional a $\lambda$.
- **Phillips TANK:** Rigideces Calvo con costo marginal dependiente de salarios e insumos importados.

### Modelo 3B: TANK-2S Multisectorial (`TANK_MS` — VAB Transable + No Transable)
Evolución directa de `TANK-AR` ($N=13, M=12, K=11$) que desdobla la actividad real siguiendo la partición contable del VAB argentino ($\omega_{\text{prim}} = 0.22$):
$$\hat{y}_t = (1 - \omega_{\text{prim}})\hat{y}_t^{\text{dom}} + \omega_{\text{prim}}\hat{y}_t^{\text{prim}} + g_{\text{pot},t}$$
- **Sector No Transable Doméstico ($\hat{y}_t^{\text{dom}}$, 78% VAB):** Mantiene íntegramente la IS TANK con hogares *Hand-to-Mouth* ($\lambda$), rezagos *hump-shaped* de tasa real y salario real, impulso fiscal y efecto hoja de balance cambiario, sin recibir empuje directo de TdI.
- **Sector Transable Primario ($\hat{y}_t^{\text{prim}}$, 22% VAB Agro/Energía/Minería):** Gobernado por persistencia sectorial ($\rho_{\text{prim}} = 0.65$), Términos de Intercambio ($\theta_{\text{tot,prim}}\widehat{tot}_t$), competitividad real rezagada ($0.12\hat{q}_{t-1}$) y perturbaciones de oferta/clima ($\varepsilon_t^{\text{agro}}$), insensible a la tasa de interés local.
- **Identidad Contable Exacta en Observables (`measurement_matrix`):** Incorpora las 12 observables nativas (sumando `pib_agro_min` y `pib_no_transable`) verificando exactamente $\omega_{\text{prim}} Z_{\text{pib\_agro\_min}} + (1 - \omega_{\text{prim}}) Z_{\text{pib\_no\_transable}} = Z_{\text{pib\_total}}$ bajo cualquier escala `phi_y_ia` y con o sin histéresis tendencial (`g_pot`).

### Modelo 3C: TANK-3S (`TANK_3S`) — Canal FAE SPNF en Ec. 5 (Régimen con Cepo vs. Sin Cepo)
En `models/m3_tank_3sector.py`, la Ec. 5 de Balanza de Pagos y acumulación de reservas (`res_var`, en USD miles de millones por trimestre) incorpora un switch paramétrico de régimen cambiario $\kappa_{\text{fae}} = \text{fae\_open\_regime} \in [0, 1]$ (default `0.0` para compatibilidad con el backtest histórico con cepo `2020Q1–2025Q1`, activable en `1.0` para escenarios post-cepo `2025Q2–2027`):
$$\Delta \text{res\_var}_t = 0.32\,\text{res\_var}_{t-1} + s_{\text{bop}}\!\left(-\text{imp}(\mathbf{y}_t) - \chi_j q_t + (\chi_j + \theta_x)\,q_{t-1} - 0.04\,w_t + 0.18\,\text{tot}_t\right) + \kappa_{\text{fae}}\eta_{\text{fae},r}\,r_t - (0.12 + \kappa_{\text{fae}}\eta_{\text{fae},\text{embi}})\,\text{embi}_t - 0.42\,\text{fisc}_t + \kappa_{\text{fae}}\eta_{\text{fae},q}\,\min(q_{t-1}, 0) + \varepsilon_{\text{res},t}$$
donde $s_{\text{bop}} = 1 - 0.50\,\kappa_{\text{fae}}$ reescala el bloque comercial a magnitudes reales de la BoP argentina (evitando superávits irreales ante *overshooting* cambiario `+30%` en corridas) y el término asimétrico $\min(q_{t-1}, 0)$ (ejecutado en `core/backtest.py`) drena reservas cuando hay **atraso cambiario** ($q_{t-1} < 0$) sin fabricar entradas falsas de capitales cuando el TCR hace *overshooting* ($q_{t-1} > 0$).
- **Evidencia empírica (BCRA `bal040` / `mlc087`, `data/fae_spnf_trimestral.csv`):** En régimen con cepo (`2020Q1–2025Q1`), la sensibilidad de FAE SPNF al EMBI es mínima (`-0.05` USD bn/trim por +100 pb). En régimen sin cepo (`2016Q1–2019Q3` + `2025Q2–2026Q3`, $R^2=0.58$–$0.66$), salta a `-1.0` a `-1.2` USD bn/trim por +100 pb de EMBI y `+0.12` a `+0.16` USD bn/trim por +1 punto de `tcr_{t-1}`.
- **Calibración final validada:** `eta_fae_embi = 0.80`, `eta_fae_q = 0.11` (asimétrico), `eta_fae_r = 0.035`. Mantiene `3/3` stress tests PASS y $\rho < 0.85$, reduciendo el RMSE de `res_var` en **`-53%`** en la validación `2018Q1–2019Q4` (`15.25 → 7.17`) y en **`-32%`** en la validación `2026` (`3.20 → 2.19`, con `rin_stock` `-30%`).
- **Canal Cambiario Endógeno en Ec. 4 (UIP Sin Cepo) y TCN Nominal Derivado (`tcn_ars`):** Bajo el mismo switch $\kappa_{\text{fae}} = \text{fae\_open\_regime}$, la Ec. 4 (UIP) incorpora elasticidades empíricas calibradas sobre `2016Q1–2019Q3` + `2025Q2–2026Q3` ($R^2 = 0.55$, vs. sensibilidad nula al EMBI con cepo) junto con la reversión a la media más rápida tras *overshooting* ($\rho_q = 0.842 - 0.082\,\kappa_{\text{fae}} = 0.76$):
  - `eta_q_embi = 0.40`: sensibilidad adicional del TCR al EMBI (+100 pb sostenidos generan ~`+2,2%` acumulado en el TCR).
  - `eta_q_r = 0.02`: mayor tracción de la tasa real para frenar corridas sin cepo.
  - `eta_q_rin = 0.02`: presión de depreciación real ante caída/escasez del stock de RIN.
  - Mantiene `3/3` stress tests PASS, $\rho = 0.843 < 0.85$ y **100% compatibilidad con shocks exógenos `eps_e`/`eps_q`** (si el usuario impone `eps_e`, domina la trayectoria condicional; si lo deja libre, el TCR y el TCN oficial derivado `tcn_ars` en `core/backtest.py` evolucionan endógenamente).

### Modelo 4: HANK-LITE-AR (Heterogeneidad de Liquidez y Bimonetarismo)
- Espacio de estados extendido que incorpora Saldos Reales en Pesos ($\hat{m}_t$) y Dolarización de Portafolios / Brecha ($\hat{b}_t$).
- Propensión Marginal a Consumir (MPC) asimétrica según liquidez; la devaluación licúa los activos líquidos nominales domésticos.
- Pass-through dual: la inflación responde tanto al tipo de cambio oficial como a la brecha financiera ($\kappa_b \Delta \hat{b}_t$).

### Modelo 5: PK-SFC-AR (Poskeynesiano / Conflicto Distributivo Kaleckiano)
*(Actualmente congelado por decisión metodológica para priorizar la triada estándar mainstream)*.
- Precios determinados por mark-up sobre costos laborales unitarios e insumos transables.
- Puja distributiva explícita entre meta sindical y margen empresarial.
- Criterio de estabilidad: Lyapunov espectral ($\rho(P) < 1$).

---

## 4. Diagnóstico Clínico de Estabilidad y Frontera Econométrica (`core/diagnostics.py`)

### 4.1 Auditoría de Blanchard-Kahn y Principio de Taylor
El sistema audita formalmente la matriz de transición del sistema $z_t = P z_{t-1} + Q \varepsilon_t$:
1. **Condición de Punto de Silla (Blanchard-Kahn 1980):** El número de autovalores fuera del círculo unitario $|\lambda_i| > 1$ en la descomposición QZ debe coincidir exactamente con el número de variables de expectativas racionales (*forward-looking*).
2. **Principio de Taylor:** En modelos DSGE, una respuesta pasiva a la inflación ($\phi_\pi < 1.0$) induce **indeterminación**, generando equilibrios múltiples y volatilidad autocumplida. La tarjeta interactiva alerta la violación y recomienda calibrar $\phi_\pi \ge 1.20$.
3. **Radio Espectral $\rho(P)$:** Debe ser estrictamente menor a $1.0$ para evitar explosividad dinámica.

### 4.2 Descomposición y Diagnóstico de Theil Fuera de Muestra (OOS)
El laboratorio evalúa los pronósticos mediante dos métricas complementarias:
1. **Theil $U_1$ (Coeficiente de Calidad de Escala):**
   $$U_1 = \frac{\sqrt{\frac{1}{T}\sum (y_t - \hat{y}_t)^2}}{\sqrt{\frac{1}{T}\sum y_t^2} + \sqrt{\frac{1}{T}\sum \hat{y}_t^2}} \in [0, 1]$$
   Valores $U_1 < 0.35$ señalan un ajuste macroeconómico satisfactorio.
2. **Theil $U_2$ (Calidad Relativa vs. Caminata Aleatoria / Random Walk):**
   $$U_2 = \frac{\sqrt{\frac{1}{T}\sum (y_t - \hat{y}_t)^2}}{\sqrt{\frac{1}{T}\sum (y_t - y_{t-1})^2}}$$
   - **$U_2 < 1.0$:** El modelo es científicamente informativo y supera al pronóstico ingenuo de persistencia inercial.
   - **$U_2 \ge 1.0$:** El pronóstico tiene mayor error que asumir que la variable se mantendrá en su último nivel observado. Indica habitualmente desfasaje de nivel (*mean bias*) por anclas descalibradas o shocks sobre-dimensionados.

---

## 5. Delimitación Epistemológica y Criterios de Consistencia
1. **Autonomía Paradigmática:** Los modelos mainstream (QPM, SOE, TANK, HANK-Lite) respetan microfundamentos de optimización intertemporal, expectativas racionales y restricciones de solvencia.
2. **Flexibilidad Explícita:** La relajación de supuestos (aprendizaje adaptativo $\omega < 1$, paritarias $\kappa_w > 0$, agentes hand-to-mouth $\lambda > 0$) debe ser **transparente y parametrizable en pantalla**, nunca forzada mediante alteraciones no documentadas en el código del solver.
3. **Reproducibilidad:** Cada corrida produce las matrices exactas de Klein ($F, G, H, M$) y permite replicar idénticamente las trayectorias de simulación mediante exportación estandarizada en JSON.