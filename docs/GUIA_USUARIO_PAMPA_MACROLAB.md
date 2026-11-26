# Guía Completa de Uso — PAMPA-MacroLab v3.5

Esta guía documenta el funcionamiento integral de **PAMPA-MacroLab v3.5** (`app_main.py`), con foco especial en el **Laboratorio Condicional Out-of-Sample (OOS)**, el nuevo **condicionamiento por variable**, la **Estimación Bayesiana por ventana muestral** y ejemplos numéricos reales calculados sobre **`TANK_MS`** con la calibración de referencia (`bayes_map_TANK_MS_(1).json` + `eta_x_q = 0.22`).

---

## 1. Arquitectura de Modelos y Selector Lateral

En la barra lateral izquierda elegís el modo de trabajo:
* **`TANK_MS` (por defecto — `3B. TANK-2S`):** Modelo Two-Agent New Keynesian Multisectorial. Desdobla el PIB según el VAB en:
  * **Sector No Transable (`y_dom`, 78% del VAB):** gobernado por salario real de hogares *Hand-to-Mouth* (`lambda_htm`), tasa real ex-ante con rezagos *hump-shaped* (`alpha_r`, `hump_lag_share`), impulso fiscal (`alpha_fisc`), hoja de balance en impacto (`alpha_q` en `t=0`) y un canal rezagado de competitividad / sustitución importadora (`-0.70 * eta_x_q` en `t-1`).
  * **Sector Transable Agro / Energía / Minería (`y_prim`, 22% del VAB):** gobernado por términos de intercambio (`theta_tot_prim`), tipo de cambio real rezagado y oferta sectorial (`eps_agro`).
* **`TANK_3S` (`3C. TANK-3S` — `N=20, M=19, K=14`):** Extiende `TANK_MS` desdoblando la actividad en **3 sectores** (Servicios 63%, Industria 15%, Primario 22%), incorporando **5 observables directas de inflación** (`ipc_total`, `ipc_nucleo`, `ipc_regulados`, `ipc_bienes`, `ipc_servicios`) y **cierre Stock-Flujo de Deuda/PIB y Stock de RIN** con retroalimentación a EMBI y UIP.
* **`TANK_AR` (`3. TANK-AR`):** Modelo agregado anterior (útil como *benchmark* contra el cual medir la ganancia explicativa de desdoblar el VAB).
* **`Comparar Ambos` / `Comparar los 3 TANK`:** Corre los modelos seleccionados en paralelo en todas las pestañas y exporta comparativos conjuntos.

> **Referencia de Carga de Datos:** Para consultar la unidad exacta de medida de cada una de las 28 columnas de `data/Base_de_datos.csv` y todas las transformaciones automáticas que realiza `data/monthly_bridge.py` al generar `data/dataset_maestro_ar.csv`, ver **[`docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md`](DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md)**.

---

## 2. Mapa de Pestañas de PAMPA-MacroLab v3.5

| Pestaña | Función Principal | Cuándo usarla |
| :--- | :--- | :--- |
| **1. Proyecciones** | Proyección prospectiva desde el último dato completo con *fan charts*, escenarios base/alternativos e impulsos condicionales futuros. | Para armar escenarios hacia adelante (`2026Q4–2028Q4`). |
| **2. IRFs y Política** | Funciones Impulso-Respuesta ante shocks unitarios (`eps_q`, `eps_i`, `eps_fisc`, `eps_tot`, `eps_agro`, etc.). | Para auditar signos, persistencia y mecanismos de transmisión. |
| **3. Sandbox** | Edición manual de parámetros estructurales, semáforo de estabilidad (`rho < 0.85`), **3 stress-tests canónicos** (`fx_jump_10`, `rate_hike_500bp`, `fiscal_exp_15gdp`) e **importación/exportación de `.json`**. | Para ajustar parámetros (ej. `eta_x_q = 0.22`), validar stress-tests y guardar calibraciones. |
| **4. Laboratorio OOS** | Simulación *pseudo out-of-sample* desde un trimestre de corte histórico (ej. `2025Q3`, horizonte `H=6`) con condicionamiento variable por variable y descarga a Excel. | Para testear el modelo contra la realidad observada y evaluar escenarios condicionales. |
| **5. Backtest** | Evaluación in-sample histórica (`U de Theil`, `RMSE`, descomposición `UM/US/UC`). | Para medir ajuste histórico agregado. |
| **6. Transable / No-T** | Comparativo sectorial `pib_agro_min` vs. `pib_no_transable`. | Para analizar la dualidad productiva argentina. |
| **7. Kalman** | Descomposición histórica de estados latentes y shocks estructurales. | Para entender qué shocks explicaron cada trimestre pasado. |
| **8. Bayesiano** | Estimación MAP + MCMC con **selector de ventana muestral (`Inicio` / `Fin`)** y exportación directa a `.json` (Media Posterior / Moda MAP) sin pisar el Sandbox. | Para estimar parámetros sobre un régimen específico (ej. `2024Q3–2026Q3` excluyendo `2024Q1`). |
| **9. Datos** | Inspección y actualización del dataset maestro (`dataset_maestro_ar.csv`). | Para revisar series observadas y fechas de corte. |

---

## 3. Cómo usar el Laboratorio Condicional OOS (Pestaña 4)

### 3.1. Configuración Inicial
1. Elegí **Trimestre de Corte (`cutoff`)** (por ejemplo `2025Q3`), **Horizonte (`H`)** (ej. `6` trimestres: `2025Q4–2027Q1`) y **Inicio de Memoria** (`2024Q1`).
2. En **Matriz de Shocks e Impulsos**, la tabla tiene ahora una columna **`¿Condicional?`** al lado de `Canal`.

### 3.2. Regla de la Columna `¿Condicional?`
Cada fila se comporta de forma independiente según su checkbox:
* **Checkbox TILDADO (`True`):** Todo valor **distinto de `0`** que ingreses en un trimestre se interpreta como el **dato observado o proyección propia** para esa variable. El laboratorio corre trimestre a trimestre (`h = 0, 1, ..., H-1`), compara tu dato contra lo que esperaba el modelo actualizado hasta `h-1`, deduce automáticamente la **sorpresa neta** (`Objetivo - Esperado`) y la inyecta antes de pasar al trimestre siguiente.
  * *Nota:* Las celdas en `0.0` (o vacías) no condicionan ese trimestre; el modelo proyecta endógenamente.
* **Checkbox DESTILDADO (`False`):** El valor ingresado se inyecta directamente como **shock estructural puro** (innovación).

### 3.3. Tabla de Unidades por Canal

| Canal | Qué representa | Unidad si **`¿Condicional?` = TILDADO** (Dato / Objetivo) | Unidad si **`¿Condicional?` = DESTILDADO** (Shock puro) |
| :--- | :--- | :--- | :--- |
| **`eps_e`** | Tipo de Cambio Oficial | **% variación trimestral nominal** del dólar oficial: el modelo lo convierte a $\Delta\text{TCR}$ real usando $\frac{(1+\Delta\text{TCN})(1+\pi^*)}{1+\text{IPC}_q}-1$, con inflación internacional configurable $\pi^* = +0.70\%$ trim. por defecto ($\approx 2.8\%$ anual). | Shock nominal directo (no recomendado sin tildar). |
| **`eps_q`** | Tipo de Cambio Real | **% variación trimestral del TCR** real (ITCRM multilateral directo, sin pasar por $\pi^*$). | Salto exógeno de TCR (`pp`). |
| **`eps_w`** | Salarios | **% variación trimestral nominal** del salario (el modelo lo deflacta por IPCq post-shocks del mismo trimestre y encadena 4 trimestres). | Shock salarial real (`pp`). |
| **`eps_pi`** | Inflación | **IPC total (% i.a.)**. | Shock de costos / puja inflacionaria (`pp`). |
| **`eps_y`** | Actividad Agregada | **PIB total (% i.a.)**. | Shock demanda interna no transable (`pp`). |
| **`eps_agro`** | Sector Transable (Agro/Energía/Min.) | **PIB Agro/Energía/Minería (% i.a.)** (`pib_agro_min`). | Shock de oferta sectorial (`pp`). |
| **`eps_ind`** | Industria Manufacturera (`TANK_3S`) | *En `TANK_3S`, shock de oferta/actividad industrial (`y_ind`); en `TANK_MS` mapea ponderado (15%) a `eps_y`.* | Shock sectorial industrial (`pp`). |
| **`eps_i`** | Tasa de Política BCRA | **Tasa BCRA (% TNA)** (ej. `29.85`). | Innovación de tasa respecto a regla de Taylor (`pp`). |
| **`eps_embi`** | Riesgo País EMBI | **Nivel EMBI en pb** (ej. `553`), convertido internamente a `100 pb`. | Innovación EMBI (`100 pb`, ej. `+1.5`). |
| **`eps_b`** | Brecha Cambiaria CCL | **Brecha CCL (%)** (ej. `5.0`). | Shock de brecha (`pp`). |
| **`eps_res`** | Reservas Netas (RIN) | **Flujo de reservas (USD MM)**. | Shock financiero / reservas (`USD MM`). |
| **`eps_fisc`** | Resultado Fiscal Primario | **Superávit/Déficit primario (% PIB)** (signo invertido internamente: mayor superávit = menor impulso). | Impulso fiscal expansivo (`% PIB`). |
| **`eps_tot`** | Términos de Intercambio | **Índice TdI** (nivel; reescalado internamente por `100 / tot_eq`). | Shock de TdI (`%`). |
| **`eps_reg`** | Tarifas y Regulados (`TANK_3S`) | **IPC Regulados (% anualiz.)**. | Shock directo a precios regulados (`pp`). |
| **`eps_d`** | Deuda Pública / Valuación (`TANK_3S`) | *Sin condicionamiento directo en tabla; shock puro.* | Shock de valuación/stock de Deuda/PIB (`pp PIB`). |
| **`eps_cost`** | **Tarifas / Energía / Petróleo (Precios)** | *Sin observable directo en dataset; si se tilda pasa como shock puro.* | **Incidencia directa en IPC i.a. (`pp`)**: `+10` suma `+10 pp` a `eps_pi` y `-1.8 pp` a `eps_y`. |

> [!NOTE]
> **Supuesto de Inflación Internacional ($\pi^*$) en el pasaje TCN $\to$ TCR (`eps_e`):**
> * El `tcr` del dataset es el **ITCRM multilateral**, mientras que `eps_e` ingresa la variación nominal bilateral del dólar oficial (ARS/USD).
> * Para evitar una apreciación real artificial por omitir precios externos, el Laboratorio OOS asume por defecto una **inflación internacional $\pi^* = +0.70\%$ trimestral** ($\approx 2.83\%$ anual) aplicada **exclusivamente** en el numerador de la conversión `eps_e (Nom→Real)`.
> * Este supuesto puede modificarse libremente desde el campo **`Inflación internacional π* (% trim., solo TCN → TCR)`** de la Pestaña 4.

> [!IMPORTANT]
> **Re-evaluación Causal Intra-Trimestre (Cero Doble Conteo entre Shocks Condicionales):**
> * Cuando condicionás múltiples variables en un mismo trimestre (por ejemplo, **`eps_tot` + `eps_agro`** o **`eps_i` + `eps_ind`**), el motor re-evalúa el estado esperado **después de cada variable** dentro del mismo trimestre.
> * **Interpretación económica directa (`eps_tot` vs `eps_agro`):** Si solo condicionás `eps_tot`, el modelo proyecta cuánto crece el Agro únicamente por precios internacionales. Si además condicionás `eps_agro` con el dato real de `pib_agro_min`, la columna **`Sorpresa Neta Inyectada`** de `eps_agro` en `Auditoria_Secuencial` mide **exactamente el shock físico/productivo propio del sector** (clima, cosecha, Vaca Muerta), limpio del efecto precios.

### 3.4. Nuevos Paneles de Diagnóstico en el Laboratorio OOS (Pestaña 4)
Debajo de los 6 gráficos principales y de la tabla de métricas OOS, el Laboratorio despliega automáticamente tres herramientas clave:
1. **`📊 Variables Desagregadas del Laboratorio (20 Series)`:** Permite inspeccionar gráficos comparativos (*Real Observado vs. Proyectado vs. Baseline sin shocks*), tablas por bloque y la matriz de errores (`Proyectado − Observado`) sobre los **4 bloques completos**:
   * **Actividad Sectorial (VAB):** `pib_total`, `pib_agro_min`, `pib_industria`, `pib_no_transable`.
   * **Inflación Desagregada (5 Bloques):** `ipc_total`, `ipc_nucleo`, `ipc_bienes`, `ipc_servicios`, `ipc_regulados`.
   * **Tasa, Cambiario y Riesgo:** `tasa_bcra`, `tcr`, `brecha_ccl`, `salario_real`, `embi`.
   * **Fiscal, Externo y Stock-Flujo:** `fisc_primario`, `tot`, `reservas_netas_var`, `rin_stock_bn`, `deuda_pib`, `m2_real_var`.
2. **`🔬 Diagnóstico Kalman de la Ventana OOS`:** Extrae con el Filtro de Kalman los shocks estructurales que efectivamente golpearon la economía real en la ventana evaluada:
   * **Ranking de Top Shocks Reales (`|z| >= 1.5σ`)**: muestra de un vistazo qué shocks reales explican la dinámica observada para compararlos contra tus `Shocks_Cargados` y detectar qué canal explica cualquier desvío.
   * **Tablas completas de shocks en `σ` y en unidades naturales**, más **gráfico de barras apiladas de Descomposición Histórica de PIB e Inflación**.
3. **`📅 Proyección Mensualizada del Laboratorio OOS`:** Se activa automáticamente cuando seleccionás **`Mensual (Anualizada i.a.)`** o **`Mensual (Mensualizada m/m)`** en el selector **`Frecuencia de Visualización`** de la barra lateral izquierda, convirtiendo las 5 series de IPC a tasa efectiva mensual `% m/m` con $(1 + \pi_{\text{anual}})^{1/12} - 1$.

### 3.5. Exportación Completa a Excel en Pestaña 4 y Pestaña 7
* **En Pestaña 4 (`📥 Descargar Excel Completo del Laboratorio (.xlsx)`):** exporta hasta **11 hojas** con las **20 variables completas**:
  * `Proyeccion_{modelo}`, `Observado`, `Baseline_{modelo}` (las 20 series del dataset maestro).
  * `Errores_Sim_vs_Obs` (diferencia exacta `Proyectado − Observado` en las 20 variables).
  * `Metricas_OOS`, `Auditoria_Secuencial`, `Shocks_Cargados`.
  * `Kalman_Shocks_Nat`, `Kalman_Shocks_Sigma`, `Kalman_Descomp_PIB`, `Kalman_Descomp_IPC` (y `Mensualizado_OOS` si está activa la vista mensual).
* **En Pestaña 7 (`📥 Descargar Diagnóstico Kalman Completo (.xlsx)`):** exporta `Shocks_Sigma`, `Shocks_Naturales`, `Descomp_{estado}`, `Estados_Filtrados` y `Observables_Filtradas`.
* **En Pestaña 5 (`▶️ Ejecutar Validación Rolling-Window OOS + Diebold-Mariano`):** evalúa pronósticos recursivos con ventana expansiva a horizontes $h \in \{1, 2, 4, 8\}$ y test de significancia estadística **Diebold-Mariano (corrección HLN 1997)** entre `TANK_3S`, `TANK_MS` y `TANK_AR`, con descarga a Excel.

---

## 4. Ejemplos Reales con `TANK_MS` (Calibración de Referencia)

Todos los cálculos siguientes están verificados sobre **`TANK_MS`** usando la calibración de referencia (**`bayes_map_TANK_MS_(1).json`** + **`eta_x_q = 0.22`**), que presenta:
* **Radio espectral:** `rho = 0.8100` (`< 0.85`), determinancia Blanchard-Kahn válida (`True`).
* **Stress-tests:** **`3/3` aprobados** (`fx_jump_10`, `rate_hike_500bp`, `fiscal_exp_15gdp`).

### Ejemplo 1: Test OOS Completo `2025Q3–H6` (TCN, Salarios y Tarifas)

**Configuración cargada en la matriz (`cutoff = 2025Q3`, `H = 6`):**
* **`eps_e` (`¿Condicional?` = ✅):** `7.8` (`25Q4`), `-1.2` (`26Q1`), `-0.6` (`26Q2`), `6.4` (`26Q3`), `1.6` (`26Q4`)
* **`eps_w` (`¿Condicional?` = ✅):** `5.3` (`25Q4`), `6.6` (`26Q1`), `8.7` (`26Q2`), `4.7` (`26Q3`), `5.0` (`26Q4`)
* **`eps_cost` (`¿Condicional?` = ❌):** `4.0` (`25Q4`), `10.0` (`26Q1`) *(incidencia tarifaria en pp IPC i.a.)*

**Cómo calcula el motor secuencial (`Auditoria_Secuencial` real):**

| Trimestre | Canal | Esperado Modelo | Cálculo Interno (Nom → Real) | Objetivo Real | Sorpresa Neta Inyectada |
| :--- | :--- | :---: | :--- | :---: | :---: |
| `2025Q4` | `eps_e` | `-1.35%` | `TCN +7.80% / IPCq +7.73%` | `+0.07%` | **`+1.41 pp`** |
| `2025Q4` | `eps_w` | `+7.80%` | `Nom +5.30% / IPCq +7.73%` (encadenado 4T) | `+3.72%` | **`-4.08 pp`** |
| `2026Q1` | `eps_e` | `-0.63%` | `TCN -1.20% / IPCq +9.27%` | `-9.59%` | **`-8.96 pp`** |
| `2026Q1` | `eps_w` | `+4.36%` | `Nom +6.60% / IPCq +9.27%` (encadenado 4T) | `-1.43%` | **`-5.79 pp`** |
| `2026Q2` | `eps_e` | `+0.99%` | `TCN -0.60% / IPCq +7.68%` | `-7.69%` | **`-8.68 pp`** |
| `2026Q2` | `eps_w` | `+4.53%` | `Nom +8.70% / IPCq +7.68%` (encadenado 4T) | `-2.54%` | **`-7.07 pp`** |
| `2026Q3` | `eps_e` | `+2.45%` | `TCN +6.40% / IPCq +6.65%` | `-0.23%` | **`-2.68 pp`** |
| `2026Q3` | `eps_w` | `+4.10%` | `Nom +4.70% / IPCq +6.65%` (encadenado 4T) | `-5.50%` | **`-9.60 pp`** |

**Resultados OOS reales (`TANK_MS` vs. Observado y `TANK_AR`):**
* **Métricas globales `TANK_MS` (`🟢 Sólido`):** `Theil U1 = 0.1350` (vs. `0.1900` en `TANK_AR`), `Theil U2 = 0.6677` (vs. `0.8204`), `RMSE Normalizado = 0.938`, `Acierto Dirección = 83.3%`, **`RMSE PIB = 0.76`** (vs. `1.89` en `TANK_AR`).
* **Trayectoria proyectada de `TANK_MS`:**
  * `2025Q4`: PIB `+2.75%` (obs `+2.18%`) | IPC `35.09%` (obs `35.33%`) | Salario Real `+3.11%`
  * `2026Q1`: PIB `+1.94%` (obs `+2.41%`) | IPC `40.02%` (obs `43.46%`) | TCR `106.57` (obs `108.75`)
  * `2026Q2`: PIB `+1.55%` (obs `+1.97%`) | IPC `31.94%` (obs `29.93%`) | TCR `100.29` (obs `102.34`)
  * `2026Q3`: **PIB `-0.35%`** (obs `-1.62%` — captura el cambio de signo recesivo, mientras `TANK_AR` queda en `+1.86%`) | Salario Real **`-4.37%`** (obs `-4.69%`)

---

### Ejemplo 2: Condicionamiento Sectorial en `eps_agro` (Sector Transable Agro / Energía / Minería)

Supongamos que en el escenario base (`cutoff = 2025Q3`, sin shocks), el modelo proyecta que el VAB Transable (`pib_agro_min`) crecerá **`+5.51%` i.a. en `2026Q4`**, pero vos estimás por datos de producción energética/agropecuaria que crecerá **`+10.00%` i.a.**

1. Tildás **`¿Condicional?`** en la fila **`eps_agro`**.
2. Cargás **`10.0`** en la columna `2026Q4`.
3. Al presionar **Ejecutar**, el modelo:
   * Detecta `Esperado = 5.51%` vs. `Objetivo = 10.00%` → deduce una sorpresa neta de **`+4.49 pp`**.
   * Lleva `pib_agro_min` exactamente a **`10.00%`** en `2026Q4` (y por persistencia sectorial `0.65`, lo eleva a **`8.44%`** en `2027Q1` frente a `5.52%` del baseline).
   * Como `y_prim` pesa `22%` del VAB (`omega_prim = 0.22`), el **PIB agregado (`y_growth`)** sube de **`2.88% → 3.88%`** (`+1.00 pp`) en `2026Q4` y de **`2.70% → 3.37%`** en `2027Q1`.

---

## 5. Flujo Recomendado para Estimación Bayesiana (Pestaña 8)

1. Seleccioná **`Inicio Ventana Muestral = 2024Q3`** (o `2024Q4`) y **`Fin Ventana Muestral = 2026Q3`** para aislar el régimen macroeconómico vigente y evitar que el outlier de dic-2023 / `2024Q1` (`428.5%` i.a.) infle las varianzas.
2. Destildá los parámetros de volatilidad (`sig_*`) y estimá un subconjunto estructural acotado (por ej. `theta_calvo`, `omega_index`, `kappa_q`, `alpha_r`, `alpha_y_lag`, `lambda_htm`, `rho_w`, `theta_w_q`, `theta_tot_prim`).
3. Usá **`📥 Exportar Moda MAP (.json)`** para descargar el archivo sin pisar tu sesión actual, probalo en el Sandbox (Pestaña 3) verificando `3/3` stress-tests y `rho < 0.85`, y validalo en el Laboratorio OOS (Pestaña 4).

---

## 6. Régimen Sin Cepo / Canal FAE SPNF en `TANK_3S` (Escenarios `2025Q2–2027`)

En la barra lateral izquierda, debajo de *Tendencia Endógena / Histéresis (`g_pot`)*, encontrás el interruptor **`Régimen Sin Cepo / FAE SPNF (TANK_3S)`** (`fae_open_regime`):

* **❌ Destildado (`0.0`, default):** Recomendado para **backtesting histórico con cepo (`2020Q1–2025Q1`)**. Mantiene intacta la calibración histórica de la Ec. 5 (`res_var`).
* **✅ Tildado (`1.0`):** Recomendado para **proyecciones y escenarios `2025Q2–2027` sin cepo** (especialmente escenarios de atraso cambiario o estrés electoral). Activa el drenaje endógeno de reservas por atesoramiento del SPNF en la Ec. 5 de `TANK_3S`, calibrado con BCRA `bal040` (`data/fae_spnf_trimestral.csv`) sobre `2016–2019` y `2025–2026`.

### Ajuste fino en el Sandbox (Pestaña 3 → `TANK_3S` → Bloque 3)
Cuando el interruptor está activo, podés ajustar las tres elasticidades del canal FAE desde el Bloque 3 (*Industria, Primario y Reservas*):
* `eta_fae_embi` (default **`0.80`** USD bn/trim por `+100 pb` de EMBI): drenaje por riesgo país / incertidumbre electoral.
* `eta_fae_q` (default **`0.11`** USD bn/trim por `-1%` de atraso TCR, **asimétrico**): drena reservas solo cuando hay atraso cambiario (`q_gap < 0`, ej. `-10%` en TCR suma `-1.1` USD bn/trim adicionales de salida), pero no fabrica entradas falsas de capitales cuando el TCR hace *overshooting* en una corrida (`q_gap > 0`).
* `eta_fae_r` (default **`0.035`** USD bn/trim por `+1 pp` de tasa real): alivio financiero por *carry trade* / defensa monetaria.
* **Canal Cambiario Endógeno Sin Cepo (Ec. 4 UIP):** cuando `fae_open_regime = 1.0`, se activan también `eta_q_embi` (default **`0.40`**), `eta_q_r` (default **`0.02`**) y `eta_q_rin` (default **`0.02`**), permitiendo proyectar el **TCR y el TCN Oficial en pesos (`tcn_ars`) de forma 100% endógena** ante saltos de EMBI, tasa real y caída de RIN si dejás `eps_e` vacío — sin perder nunca la posibilidad de fijar el dólar de forma exógena cargando `eps_e`.

> **Buenas prácticas:** Con `fae_open_regime = 1.0`, **no cargues fugas arbitrarias en `eps_res`** en escenarios de estrés 2027; cargá únicamente el shock de origen (`eps_embi`, `eps_tot`, y opcionalmente `eps_e` si querés imponer el dólar a priori) y dejá que `TANK_3S` calcule endógenamente el drenaje de `reservas_netas_var`, `rin_stock_bn` y el **TCN Oficial Derivado (`tcn_ars`)**. Reservá `eps_res` solo para flujos exógenos discretos (desembolsos FMI/organismos, pagos de capital o emisiones soberanas).

---

## 7. Bandas Cambiarias y Escalera de Reacción de Política (Pestaña 4, Opcional)

En el Laboratorio OOS (Pestaña 4), el expander **`🛡️ Bandas Cambiarias y Escalera de Reacción de Política (Opcional)`** (apagado por defecto para no alterar backtests históricos) permite simular la reacción secuencial del BCRA cuando la presión cambiaria (sea **100% endógena** por EMBI/TdI o impulsada por un shock `eps_e` de intento de corrida) se acerca o supera el techo de la banda:

1. **Techo explícito en ARS → conversión exacta a TCR:** ingresás el TCN oficial y el techo de banda en pesos al trimestre de corte (ej. `\$1.514` y `\$1.680` en `2026Q3`), y elegís si el techo ajusta **indexado a inflación pasada ($\pi_{t-1}$)** o por **crawling fijo (% mensual)**.
2. **Orden de reacción reordenable y switches individuales:** elegís entre **`1° Suba de Tasa → 2° Venta de RIN`** o **`1° Venta de RIN → 2° Suba de Tasa`**, con switches ON/OFF y topes configurables (`rate_cap_tna`, `gamma_interv_bn`, `rin_floor_bn`).
3. **Desenlace al perforar `rin_floor_bn`:**
   * **`🔴 Soltar TC (Flotación / Overshooting)`:** se abandona el techo y el TCR libera la presión acumulada.
   * **`🔒 Reimponer Cepo`:** mantiene el oficial en el techo, apaga dinámicamente `fae_open_regime` (`1 → 0`) en los trimestres siguientes y descarga la presión reprimida en `brecha_ccl`.
4. **Bitácora Trimestral de Reacciones:** al ejecutar la corrida, la app despliega una tabla paso a paso detallando el techo nominal/real, el TCR sombra vs. efectivo, la tasa agregada, las reservas vendidas y el cambio de régimen.
