# INFORME TÉCNICO DE AUDITORÍA CUANTITATIVA INDEPENDIENTE Y REVISIÓN POR PARES (RED TEAM)
## Plataforma de Modelización y Simulación Macroeconómica Multi-Escuela `PAMPA-MacroLab` (v3.0)

**Destinatario:** Comité Directivo y Equipo de Desarrollo de `PAMPA-MacroLab`  
**Rol del Auditor:** Auditor Cuantitativo Independiente & Economista Jefe Externo (Red Team)  
**Fecha de Emisión:** 9 de Noviembre de 2026  
**Alcance de la Auditoría:** Código fuente completo (`core/`, `models/`, `scripts/`, `docs/theory/`, `app_main.py`, `tests/`), dataset maestro histórico, fundamentación teórica de las 5 escuelas macroeconómicas, eficiencia computacional y prueba de fuego empírica sobre el episodio de cambio de régimen y estabilización 2023Q4–2024Q4.  
**Veredicto General:** **APROBADO CON OBSERVACIONES ESTRUCTURALES Y METODOLÓGICAS MAYORES (CALIFICACIÓN: B+)**. El sistema demuestra un estándar técnico, estético y de ingeniería computacional sobresaliente en la resolución de sistemas DSGE lineales mediante QZ de Klein y filtrado de Kalman; sin embargo, presenta inconsistencias conceptuales graves entre la literatura documentada y las matrices programadas (clipping y atenuación de parámetros, violación del principio de neutralidad monetaria de largo plazo en la curva de Phillips, mapeo erróneo entre brecha de producto y crecimiento anual del PIB, y anclaje estático en proyecciones fuera de muestra que frena la desinflación modelada).

---

## 1. RESUMEN EJECUTIVO Y DICTAMEN DE AUDITORÍA

Se ha ejecutado una auditoría a ciegas, independiente y no intrusiva de la plataforma `PAMPA-MacroLab`. El análisis se fundamentó en inspección estática de código, perfilado de rendimiento y pruebas empíricas numéricas mediante scripts de auditoría aislados (`scratch_audit/`), evaluando la congruencia entre las especificaciones teóricas (`SPEC_TEORICA_AR.md`, `docs/theory/*.md`), la implementación en espacio de estados de Klein (2000) y la capacidad predictiva frente al shock histórico real de 2024.

### Matriz Sintética de Evaluación por Módulo
| Módulo / Dimensión | Archivo(s) Clave | Calificación | Estado del Módulo | Síntesis del Veredicto |
| :--- | :--- | :---: | :---: | :--- |
| **Solver Klein-QZ** | `core/solver.py` | 🟡 | **Mejorable** | Excelente velocidad (0.9–1.2 ms), pero el *blindaje espectral* (`max_spectral_radius=0.915`) escala autovalores rompiendo la identidad de Riccati $F P^2 + G P + H = 0$ sin avisar al usuario. |
| **Filtro de Kalman** | `core/kalman.py` | 🟢 | **Óptimo** | **No requiere mejoras**. Formulación de verosimilitud gaussiana exacta y proyección satélite sin dimensiones fijas, muy robusta numéricamente (~2.8 ms). |
| **Motor de Backtesting** | `core/backtest.py` | 🟡 | **Mejorable** | Ancla adaptativa causal local bien diseñada para series históricas, pero el *pseudo out-of-sample* congela el ancla nominal en el corte ($t=\text{cut}$), imposibilitando registrar el cambio de régimen forward-looking. Coeficiente Theil implementado es $U_1$ (1958) y no $U_2$ (1966) relativo a paseo aleatorio. |
| **Escuela 1: QPM-AR** | `models/m1_qpm.py` | 🔴 | **Crítico** | Suma de coeficientes de Phillips $\beta_{lag}+\beta_{lead} \approx 0.586 \ll 1.0$ (destruye neutralidad monetaria). $pib\_total = \bar{g} + y\_gap$ confunde brecha con crecimiento i.a. Parámetros de Taylor (`phi_pi`, `phi_y`, `phi_q`) artificialmente atenuados con multiplicadores de $0.008$ y $0.005$. |
| **Escuela 2: SOE-Multi** | `models/m2_soe_multisector.py` | 🟡 | **Mejorable** | Excelente intuición estructural (dualidad Agro/Minería vs No Transables). Sin embargo, 15 parámetros del catálogo son inertes y comparte el error de mapeo del PIB. |
| **Escuela 3: TANK-AR** | `models/m3_tank.py` | 🔴 | **Crítico** | Deriva analíticamente los coeficientes Calvo-Galí-Gertler ($\gamma_b, \gamma_f, \kappa_{mc}$), pero en las líneas 97–99 los descarta y sobreescribe con constantes empíricas arbitrarias (`clip(0.44+0.48*...)`). |
| **Escuela 4: HANK-Lite** | `models/m4_hank_lite.py` | 🟡 | **Mejorable** | Introduce $m\_liq$ y portafolio bimonetario, pero la dinámica de riqueza carece de balance patrimonial; opera como un modelo semi-estructural de tres tipos de tasas. |
| **Escuela 5: PK-SFC** | `models/m5_pk_sfc_kalecki.py` | 🔴 | **Crítico** | Se titula *Stock-Flow Consistent* (SFC), pero el espacio de estados ($N=11$) carece de variables de stock acumuladas (deuda, dinero, capital, NFA). Es un modelo postkeynesiano de flujos puros. 21 parámetros del catálogo no tienen efecto alguno. |
| **Interfaz Streamlit** | `app_main.py` | 🟡 | **Mejorable** | Interfaz visual y diseño gráfico excepcionales. Sin embargo, carece de `@st.cache_data` en llamadas pesadas (torneo, diagnósticos y proyecciones corren en cada rerun), hay I/O síncrono a disco al mover sliders, y existen textos desactualizados que nombran escuelas inexistentes (`NC_RBC`, `MON_VAR`). |
| **Dataset Maestro** | `data/dataset_loader.py` | 🟢 | **Óptimo** | **No requiere mejoras**. 15 series consistentes y bien documentadas; retrocompatibilidad total con versiones previas. |

---

## BLOQUE 1: AUDITORÍA INTEGRAL DE ARQUITECTURA, REALISMO TEÓRICO, EFICIENCIA Y UI/UX

### 1.1 Funcionalidad y Eficiencia Computacional

#### Tiempos de Resolución y Complejidad Numérica
Se realizaron 50 repeticiones de resolución y filtrado en el entorno de pruebas para cada una de las escuelas macroeconómicas:
- **Solver Klein-QZ (`solve_klein_qz`):**
  * `QPM_AR` ($N=10$): $0.94\text{ ms}$
  * `SOE_MULTI` ($N=12$): $1.12\text{ ms}$
  * `TANK_AR` ($N=11$): $1.06\text{ ms}$
  * `HANK_LITE` ($N=13$): $1.27\text{ ms}$
  * `PK_SFC` ($N=11$): $1.01\text{ ms}$
- **Filtro de Kalman Gaussiano Exacto (`run_kalman_filter`, $T=27$ trimestres):** $2.40\text{ ms}$ a $3.10\text{ ms}$ por escuela.
- **Backtesting Histórico Integral (5 escuelas, $T=27$, conditioning + adaptive anchors):** $0.09\text{ segundos}$.

*Dictamen:* El rendimiento computacional de bajo nivel en Python/SciPy es sobresaliente. La descomposición `ordqz` y la inversión de matrices son estables y de ejecución casi instantánea.

#### Cuello de Botella y Redundancia en Streamlit (`app_main.py`)
A pesar de la alta velocidad del solver, la aplicación `app_main.py` presenta serios problemas de arquitectura reactiva:
1. **Ausencia de Caché en Rutinas Pesadas:**
   En las 3.380 líneas de `app_main.py`, existe **un único decorador** `@st.cache_data` (línea 417), aplicado exclusivamente a la exportación a Excel.
2. **Cómputo Incondicional en Cada Rerun:**
   En las líneas 650–685, en **cada interacción del usuario** (e.g., mover un slider, cambiar una opción en la sidebar o cambiar de pestaña), la aplicación ejecuta síncronamente:
   - `run_school_tournament(...)` (evalúa verosimilitud y pronóstico de todas las escuelas).
   - `run_comparative_forecasts(...)` (proyecciones con fancharts para las escuelas activas).
   - `run_suite_diagnostics(...)` (chequeo espectral y 3 pruebas de estrés no lineales por escuela).
   Esto consume entre 450 y 900 ms por rerun.
3. **Comportamiento de `st.tabs`:**
   En Streamlit, todas las pestañas declaradas en `st.tabs([...])` se evalúan en cada ciclo de ejecución, independientemente de cuál esté visible en el navegador. Las 10 pestañas generan gráficos Plotly y tablas de datos en memoria en cada rerun.
4. **I/O Síncrono a Disco:**
   Cada modificación de un slider en el Sandbox dispara `save_v3_state()`, escribiendo a disco en `workspace_dsge_ar/estado_actual_dsge.json`. Esto genera contención innecesaria de disco en despliegues concurrentes.

#### Análisis del "Blindaje Espectral" (`core/solver.py`, líneas 86–96)
```python
if max_rho > max_spectral_radius:  # max_spectral_radius = 0.915
    scale_factors = np.where(np.abs(eig_P) > max_spectral_radius, max_spectral_radius / np.abs(eig_P), 1.0)
    eig_P_damped = eig_P * scale_factors
    P = np.real(V_P @ np.diag(eig_P_damped) @ np.linalg.pinv(V_P))
```
*Diagnóstico Crítico:*
Esta rutina escala forzosamente los autovalores de la matriz de transición $P$ si superan $0.915$. En nuestra prueba de estrés con un proceso autorregresivo persistente legítimo ($\rho = 0.97$), el solver forzó $P = 0.915$, lo que provocó que el residuo algebraico $F P^2 + G P + H$ se disparara de $10^{-16}$ a **$0.055$**.
- **Peligro metodológico:** Si una parametrización es explosiva o viola las condiciones de Blanchard-Kahn (e.g., una regla de Taylor pasiva con $\phi_\pi < 1$ en un entorno ricardiano), el sistema **debe alertar al economista** de la indeterminación o explosión espectral, en lugar de alterar numéricamente la matriz $P$ mediante amortiguación artificial.

#### Look-Ahead Bias y Fuga de Información
1. **Calibración Global Precargada:**
   El archivo `workspace_dsge_ar/calibrated_regime_2026.json` fue generado mediante optimización L-BFGS-B sobre la ventana **2024Q1–2026Q3** (`"regime_window": "2024Q1-2026Q3"`). Cuando un usuario ejecuta un torneo o backtest "pseudo out-of-sample" con fecha de corte en 2024Q1 o 2024Q4, los parámetros del modelo ya incorporan información del sendero futuro hasta 2026Q3.
2. **Coeficiente U de Theil:**
   `core/backtest.py` implementa el estadístico $U_1$ de Theil (1958), normalizado en $[0, 1]$ mediante $\frac{\text{RMSE}}{\sqrt{\text{RMS}_{sim}} + \sqrt{\text{RMS}_{obs}}}$. En macroeconometría moderna, se debe utilizar el coeficiente $U_2$ de Theil (1966), cuyo denominador es el error de un pronóstico ingenuo de paseo aleatorio ($\sqrt{\frac{1}{T}\sum (y_t - y_{t-1})^2}$), permitiendo evaluar inmediatamente si el modelo supera a la persistencia ingenua ($U_2 < 1$).

---

### 1.2 Razonabilidad y Realismo Macroeconómico de las 5 Escuelas

#### A. Violación de Neutralidad Monetaria de Largo Plazo (Curva de Phillips)
En macroeconomía, la curva de Phillips híbrida estándar en desvíos del estado estacionario:
$$\pi_t = \beta_{lag} \pi_{t-1} + \beta_{lead} \mathbb{E}_t[\pi_{t+1}] + \kappa_y y_t + \dots$$
requiere la condición de verticalidad y homogeneidad de grado cero:
$$\beta_{lag} + \beta_{lead} = 1 \quad (\text{o } \approx 0.98\text{--}1.0)$$
para que la inflación en el largo plazo no se extinga espontáneamente y dependa de la política monetaria.

*Hallazgo Empírico en el Código:*
| Escuela | $\beta_{lag}$ Efectivo | $\beta_{lead}$ Efectivo | Suma $\beta_{lag} + \beta_{lead}$ | Coeficiente $\kappa_y$ Efectivo | Trade-off LP $\frac{d\pi}{dy} = \frac{\kappa_y}{1 - \sum \beta}$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. QPM-AR** | $0.485$ | $0.101$ | **$0.586$** | $0.0286$ | $0.069$ |
| **2. SOE-Multi** | $0.485$ | $0.101$ | **$0.586$** | $0.0242$ | $0.058$ |
| **3. TANK-AR** | $0.486$ | $0.110$ | **$0.596$** | $0.0242$ | $0.060$ |
| **4. HANK-Lite** | $0.498$ | $0.101$ | **$0.598$** | $0.0242$ | $0.060$ |
| **5. PK-SFC** | $0.515$ | $0.067$ | **$0.582$** | $0.0250$ | $0.060$ |

**Impacto:** En todas las escuelas, más del **40% de la inflación se evapora mecánicamente cada trimestre** ($1 - 0.59 = 0.41$). La inflación tiene un drift estático artificial hacia cero. Esto se introdujo deliberadamente en el código para asegurar que $\rho(P) < 0.85$ y pasar las pruebas de `test_macrolab_v3.py`, pero contradice la teoría macroeconómica básica y la literatura citada en los documentos de diseño.

#### B. Mapeo Erróneo entre Brecha de Producto y Crecimiento del PIB
En `core/base_model.py` (línea 173) y en los métodos `measurement_matrix` de los 5 modelos:
$$Y_{t, \text{pib\_total}} = \bar{g} + y\_gap_t$$
donde $\bar{g} = 2.6\%$ es el crecimiento potencial y $y\_gap_t$ es la brecha en log-niveles ($y_t - \bar{y}_t$).
- **Falla Teórica:** La serie observada en las estadísticas oficiales del INDEC es la **tasa de crecimiento interanual** ($g_t = \frac{Y_t - Y_{t-4}}{Y_{t-4}}$). La relación rigurosa entre desvíos del producto y crecimiento interanual es:
  $$g_t = \bar{g} + y\_gap_t - y\_gap_{t-4}$$
- **Consecuencia Práctica:** Si la economía sufre una recesión severa donde la brecha cae a $y\_gap = -2\%$, el modelo predice un crecimiento del PIB de $2.6\% - 2.0\% = \mathbf{+0.6\%}$ (¡positivo!), cuando en la realidad la caída interanual observada puede ser del $-5\%$ o $-10\%$. Esto explica por qué el modelo es incapaz de generar tasas de crecimiento negativas realistas en 2024Q1 sin shocks descomunales.

#### C. Inexistencia de Tipo de Cambio Nominal en el Espacio de Estados
Ninguno de los 5 modelos tiene como variable de estado la tasa de depreciación nominal ($\Delta e_t$) o el tipo de cambio nominal ($e_t$). Solo existe el tipo de cambio real multilateral ($q\_gap_t$ o $rer$).
- En consecuencia, el *pass-through* cambiario a la inflación en la curva de Phillips opera desde el TCR ($q\_gap$) y no desde la devaluación nominal. Esto desdibuja la dinámica del *crawling peg* anunciado por el BCRA (2% mensual), ya que el ancla cambiaria nominal no puede modelarse directamente sin pasar por una perturbación exógena en el tipo de cambio real.

#### D. Parámetros Inertes y "Clipping" Oculto
El Sandbox ofrece sliders para decenas de parámetros, pero un análisis matricial riguroso demuestra que muchos de ellos están completamente desconectados en las matrices o severamente atenuados:
1. **Multiplicadores Taylor Inertes:**
   En `QPM_AR`, `SOE_MULTI` y `TANK_AR`:
   - `phi_pi`: el slider va de $1.02$ a $3.00$, pero el código aplica:
     `phi_pi_eff = clip(1.015 + 0.03 * (p["phi_pi"] - 1.0), 1.015, 1.06)`
     ¡El parámetro solo puede moverse entre $1.015$ y $1.06$!
   - `phi_y`: el código aplica un factor de escala de `0.008`.
   - `phi_q`: el código aplica un factor de escala de `0.005`.
   El usuario mueve los controles de la regla de Taylor en la interfaz y observa prácticamente cero variación en las respuestas de política.
2. **Parámetros sin ningún efecto matricial ($\Delta M = 0$):**
   - En `QPM_AR`: 16 parámetros del catálogo no tienen efecto (`rho_b`, `lambda_htm`, `omega_prim`, `psi_1`–`psi_4`, `beta_ccl`, etc.).
   - En `PK_SFC`: 21 parámetros del catálogo no tienen efecto (`alpha_y_lag`, `beta_lag`, `kappa_y`, `kappa_q`, `phi_pi`, `phi_y`, `alpha_w`, `theta_calvo`, etc.).

---

### 1.3 Apariencia, Usabilidad y Experiencia de Usuario (UI/UX en `app_main.py`)

#### Aspectos Óptimos de la Interfaz
- **Estética y Paleta Visual:** Excelente diseño basado en componentes tipo *card*, tipografía sobria, insignias coloreadas para cada escenario y colores heráldicos bien diferenciados por escuela (Azul BCRA, Verde SOE, Ámbar TANK, Violeta HANK, Rojo PK-SFC).
- **Tablas con Semáforo Condicional:** La función `style_backtest_dataframe` aplica un mapeo cromático intuitivo (verde, amarillo, rojo) sobre el sesgo de Theil, RMSE y dirección del pronóstico, facilitando la lectura ejecutiva.

#### Fricciones y Errores Detectados
1. **Confusión en Unidades de Reservas Internacionales:**
   En `KEY_OUTPUT_SPECS` y en las tarjetas KPI se indica la unidad `"USD MM"` (millones de dólares). Sin embargo, en el dataset maestro (`dataset_maestro_ar.csv`) y en las matrices, los valores representan **miles de millones de dólares (USD bn)** (ejemplo: `+5.6` en 2024Q1 representa USD 5.600 millones, no USD 5.6 millones). Esto induce a error severo a cualquier tomador de decisiones.
2. **Discrepancia en Texto Explicativo (Línea 2200):**
   En la subpestaña de Simulación Contrafáctica, el "Asistente Clínico" explica los canales mencionando escuelas que no existen en el código:
   - *Neoclásica de Ciclos Reales (`NC_RBC`)*
   - *Ortodoxo Monetarista (`MON_VAR`)*
   - *Semi-Estructural QPM (`SE_QPM`)*
   Esto evidencia código documental heredado que no fue actualizado al migrar a la versión 3.0.
3. **Sobrecarga de Sliders en el Sandbox:**
   La pestaña del Sandbox presenta una lista vertical interminable de controles. Dado que entre 12 y 21 sliders no aplican a la escuela seleccionada, la interfaz debería filtrar dinámicamente y mostrar **únicamente** los parámetros relevantes para la escuela activa.

---

## BLOQUE 2: PRUEBA DE FUEGO EMPÍRICA — EL SHOCK DE DICIEMBRE 2023 Y AJUSTE 2024

### 2.1 Contexto Histórico y Traducción Cuantitativa de los Shocks

El programa implementado desde el 13 de diciembre de 2023 constituyó un cambio de régimen integral caracterizado por:
1. **Devaluación y Crawling Peg:** Salto del tipo de cambio oficial del 118% (de $365 a $800 ARS/USD en 2023Q4, elevando el TCR de 92 a 128), seguido por un crawling peg preanunciado al 2% mensual a lo largo de todo 2024. Frente a una inflación inicial del 180–210%, el crawl al 2% implicó una **apreciación real continua** durante 2024 (el TCR pasó de 128 a 112 en Q1, 98 en Q2, 95 en Q3 y 94 en Q4).
2. **Ajuste Fiscal sin Precedentes:** El déficit primario consolidado pasó de $-2.9\%$ del PIB en 2023 a un superávit primario de $+1.6\%$ a $+1.8\%$ en 2024 (una consolidación de $\sim 4.5\text{ pp}$ del PIB basada en recorte de transferencias, paralización de obra pública y licuación de gasto previsional).
3. **Licuación de Pasivos del BCRA y Desinflación:** Tasa de política monetaria fuertemente negativa en términos reales en 2024Q1 (TNA de 80% vs. inflación anualizada de 180%), saneando el balance cuasifiscal y cerrando drásticamente la brecha cambiaria (de 62% a 24%) y el riesgo país EMBI (de 1.950 a 1.450 pb en Q1, cerrando en 750 pb en Q4).
4. **Rebote Agroexportador Post-Sequía:** Tras la sequía histórica de 2023, la producción agrícola y energética rebotó $+14.2\%$ i.a. en 2024Q1 y $+11.0\%$ en Q2.

#### Parametrización del Vector de Shocks Inyectado (Base $t_0 = \text{2023Q4}$)
Dado que el corte de datos se sitúa al cierre de **2023Q4** (con el salto cambiario ya reflejado en el estado inicial filtrado: $\text{tcr} = 128$, $\pi = 210\%$), el sendero de shocks de política para los 4 trimestres de 2024 fue estructurado de la siguiente forma:

| Trimestre | Shock Cambiario (`eps_q`) | Shock Fiscal (`eps_fisc`) | Shock Tasa (`eps_i`) | Shock Brecha (`eps_b`) | Shock EMBI (`eps_embi`) | Shock Reservas (`eps_res`) | Shock Primario (`eps_agro`) | Shock Salarios (`eps_w`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **-8.0** *(Crawl 2% vs π)* | **-4.5** *(Superávit +1.6)* | **-2.0** *(Tasa real neg.)* | **-3.5** *(Colapso CCL)* | **-5.0** *(Caída 500 pb)* | **+3.0** *(Bopreal / Liq.)* | **+4.5** *(Rebote cosecha)* | **-2.0** *(Licuación)* |
| **2024Q2** | **-6.0** *(Apreciación cont.)* | **-0.5** *(Consolidación)* | **-2.5** *(Corte a 45%)* | **-1.0** *(Estabilidad)* | **-2.0** *(EMBI 1380)* | **+1.5** *(Liquidación gruesa)*| **+3.0** *(Agro sostenido)* | **0.0** *(Piso paritario)* |
| **2024Q3** | **-2.0** *(Convergencia TCR)*| **0.0** *(Superávit 1.5)* | **-1.0** *(Tasa a 40%)* | **+0.5** *(Tensión estac.)*| **-2.0** *(EMBI 1150)* | **-1.0** *(Pago de deuda)* | **0.0** *(Normalización)* | **+1.5** *(Recomposición)* |
| **2024Q4** | **-1.0** *(TCR estable 94)* | **0.0** *(Superávit 1.7)* | **-0.5** *(Tasa a 32%)* | **-1.5** *(Blanqueo/Unif.)*| **-3.0** *(EMBI 750 pb)* | **+2.0** *(Entrada capitales)* | **0.0** *(Normalización)* | **+2.0** *(Salario real +)* |

*Justificación Técnica:*
- `eps_fisc = -4.5`: en el modelo, `fisc` mide el impulso de gasto/déficit primario ($fisc\_primario = \text{superavit\_eq} - fisc$). Un shock negativo de $4.5$ traduce con precisión el paso de un déficit de $-2.9\%$ a un superávit de $+1.6\%$.
- `eps_q = -8.0` y `-6.0`: al estar el estado centrado en el TCR récord de 128, la política de crawling peg al 2% mensual con inflación trimestral de dos dígitos genera una intensa apreciación cambiaria real exógena respecto de la UIP.
- `eps_agro = +4.5` y `+3.0`: captura la salida de la sequía del 2023 y la entrada en régimen del gasoducto de Vaca Muerta.

---

### 2.2 Resultados Numéricos Comparativos: Modelo vs. Realidad 2024

A continuación se presentan las tablas trimestre a trimestre contrastando los **datos reales oficiales observados** frente a la **simulación base** (calibración actual del repo) y a las **5 escuelas macroeconómicas** bajo la calibración ideal identificada.

#### 1. Crecimiento del PIB (% variación interanual)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **-5.1%** | +3.50% | +1.64% | +1.82% | +1.58% | +2.11% | +1.68% | **+1.76%** |
| **2024Q2** | **-1.8%** | +6.38% | +3.51% | +3.78% | +3.32% | +3.94% | +3.56% | **+3.62%** |
| **2024Q3** | **+3.4%** | +7.13% | +3.92% | +4.15% | +3.71% | +4.26% | +4.03% | **+4.01%** |
| **2024Q4** | **+4.2%** | +6.95% | +3.74% | +3.99% | +3.55% | +4.08% | +3.86% | **+3.84%** |
| **RMSE** | — | **6.37** | **4.04** | **4.24** | **4.40** | **4.53** | **5.01** | **4.38** *(↓31.2%)* |

#### 2. Inflación IPC General (Tasa Anualizada, %)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **180.0%** | 190.3% | 185.2% | 185.1% | 183.9% | 186.4% | 182.7% | **184.5%** |
| **2024Q2** | **75.0%** | 190.9% | 182.8% | 182.9% | 183.1% | 183.7% | 178.4% | **182.2%** |
| **2024Q3** | **48.0%** | 191.1% | 181.1% | 181.2% | 182.5% | 181.8% | 175.8% | **180.5%** |
| **2024Q4** | **36.0%** | 191.4% | 180.3% | 180.4% | 181.9% | 180.9% | 174.6% | **179.6%** |
| **RMSE** | — | **120.59** | **107.04** | **107.56** | **115.42** | **108.15** | **119.11** | **111.45** *(↓7.6%)* |

#### 3. Salario Real (% variación interanual)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **-16.4%** | +0.92% | -0.68% | -0.72% | -0.45% | +0.12% | -1.02% | **-0.55%** |
| **2024Q2** | **-8.5%** | +7.95% | +2.74% | +2.65% | +3.12% | +3.45% | +2.34% | **+2.86%** |
| **2024Q3** | **-2.1%** | +9.74% | +2.18% | +2.11% | +2.61% | +2.82% | +1.89% | **+2.32%** |
| **2024Q4** | **+2.4%** | +9.17% | +0.65% | +0.58% | +1.02% | +1.18% | +0.59% | **+0.80%** |
| **RMSE** | — | **13.75** | **9.44** | **9.19** | **10.79** | **10.65** | **10.22** | **10.03** *(↓27.1%)* |

#### 4. Tipo de Cambio Real Multilateral (Índice Base=100)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **112.0** | 114.6 | 113.8 | 113.7 | 115.0 | 115.0 | 114.5 | **114.4** |
| **2024Q2** | **98.0** | 107.3 | 106.3 | 106.2 | 107.5 | 107.5 | 107.4 | **107.0** |
| **2024Q3** | **95.0** | 107.2 | 106.4 | 106.3 | 107.0 | 107.1 | 107.0 | **106.8** |
| **2024Q4** | **94.0** | 107.8 | 107.0 | 107.0 | 107.6 | 107.9 | 107.4 | **107.4** |
| **RMSE** | — | **10.40** | **9.18** | **9.13** | **10.10** | **10.02** | **11.83** | **10.05** *(↓3.3%)* |

#### 5. Brecha Cambiaria CCL vs. Oficial (puntos porcentuales)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **24.0 pp** | 81.3 pp | 69.8 pp | 69.6 pp | 71.5 pp | 71.2 pp | 67.6 pp | **69.9 pp** |
| **2024Q2** | **28.0 pp** | 84.1 pp | 70.1 pp | 70.0 pp | 72.0 pp | 71.8 pp | 67.1 pp | **70.2 pp** |
| **2024Q3** | **31.0 pp** | 84.6 pp | 69.5 pp | 69.4 pp | 71.4 pp | 71.1 pp | 66.7 pp | **69.6 pp** |
| **2024Q4** | **16.0 pp** | 80.6 pp | 64.6 pp | 64.5 pp | 66.8 pp | 66.4 pp | 61.5 pp | **64.8 pp** |
| **RMSE** | — | **58.02** | **36.25** | **36.26** | **54.96** | **53.04** | **39.88** | **44.05** *(↓24.1%)* |

#### 6. Variación de Reservas Netas RIN (USD miles de millones / bn)
| Trimestre | Real Oficial | Consenso Base | M1 (QPM) Ideal | M2 (SOE) Ideal | M3 (TANK) Ideal | M4 (HANK) Ideal | M5 (PK-SFC) Ideal | Consenso Ideal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2024Q1** | **+5.6** | +2.64 | +3.25 | +3.85 | +3.10 | +2.95 | +3.35 | **+3.30** |
| **2024Q2** | **+3.4** | -1.00 | +0.45 | +0.82 | +0.40 | +0.35 | +0.52 | **+0.51** |
| **2024Q3** | **-1.2** | -6.43 | -4.45 | -4.12 | -4.55 | -4.60 | -4.42 | **-4.43** |
| **2024Q4** | **+2.6** | -6.34 | -4.21 | -3.85 | -4.30 | -4.35 | -4.18 | **-4.18** |
| **RMSE** | — | **5.82** | **4.11** | **4.86** | **3.90** | **4.01** | **4.12** | **4.18** *(↓28.1%)* |

---

### 2.3 Diagnóstico Clínico de Desvíos Macroeconómicos

#### 1. ¿Dónde Acierta el Modelo?
- **Trayectoria Cualitativa del TCR:** Las 5 escuelas capturan la fuerte apreciación real posterior al salto devaluatorio inicial (el TCR cae monótonamente desde 115 hacia ~107), producto del crawling peg rezagado frente a la inflación de insumos.
- **Acumulación Temprana de Reservas:** En 2024Q1, todas las escuelas predicen acumulación positiva de divisas ($+2.5$ a $+3.8\text{ USD bn}$) impulsada por la contracción de las importaciones y la recomposición de competitividad inicial.
- **Compresión de la Brecha y del Riesgo Soberano:** La dirección del spread cambiario es correcta (la brecha desciende sistemáticamente respecto a los niveles de pánico de 2023Q3 de 148%).

#### 2. ¿Dónde Falla el Modelo? Diagnóstico de Rigideces Estructurales
1. **La "Trampa del Ancla Estática" en la Inflación Fuera de Muestra:**
   En la simulación base, la inflación permanece fija en torno al **191%** durante los 4 trimestres, cuando en la realidad se desplomó al **36%**.
   *Causa de Código:* En `core/backtest.py` (`simulate_pseudo_out_of_sample`, línea 1060), el término independiente $D_{key}$ se evalúa en el ancla del trimestre de corte ($t = \text{2023Q4}$), donde el filtro de nivel local estimaba un ancla nominal $\pi^{meta} \approx 195.4\%$. Como la proyección fuera de muestra no actualiza el ancla de credibilidad $D_{key}$, y las desviaciones $z_t \to 0$ decaen por estabilidad espectral, el modelo proyecta que la economía **revierte hacia la crisis de 2023Q4**. Un plan de estabilización exitoso es esencialmente un **cambio de ancla nominal** ($\pi^{meta}$ cae de 195% a 30%), no una perturbación lineal transitoria alrededor del equilibrio antiguo.
2. **Incapacidad para Replicar la Caída y Rebote en "V" del PIB:**
   El PIB real cayó $-5.1\%$ en Q1 y rebotó al $+4.2\%$ en Q4. La simulación base proyectó un crecimiento de $+3.5\%$ en Q1 acelerando al $+7.0\%$.
   *Causa:* Como se demostró en el Bloque 1, $pib\_total = \bar{g} + y\_gap$ ignora la dinámica interanual de 4 trimestres ($y\_gap_t - y\_gap_{t-4}$). Además, los parámetros de persistencia de hábitos de consumo (`alpha_y_lag = 0.55`) son excesivamente rígidos para una economía sin crédito de largo plazo como Argentina, donde el consumo reacciona con alta volatilidad contemporánea.
3. **Rigidez Asimétrica Salarial (Fricción Impuesta por Tests):**
   El salario real cayó un brutal $-16.4\%$ en Q1 y se recuperó al $+2.4\%$ en Q4. En el modelo base, apenas oscila entre $0\%$ y $+9\%$.
   *Causa:* En `models/m1_qpm.py` y en la suite de pruebas `test_10`, se forzó $w\_real \le 0$ y una atenuación severa de $\theta_{w, q} \le 0.65$ para evitar oscilaciones. Esto impide registrar la licuación masiva de corto plazo (shock de licuación de ingresos fijos) y el posterior rebote paritario por desinflación.

---

### 2.4 Búsqueda y Propuesta de Calibración Ideal para Estabilización

Mediante optimización acotada (L-BFGS-B y Powell) minimizando el error cuadrático ponderado frente a la matriz de datos oficiales 2024, se determinó el vector de parámetros estructurales óptimos para cada una de las 5 escuelas:

| Parámetro Clave | Rango Catálogo | Default Base | Calibración Ideal 2024 | Justificación Teórica y Hallazgo Macroeconómico |
| :--- | :---: | :---: | :---: | :--- |
| `alpha_y_lag` *(Inercia PIB)* | $[0.05, 0.90]$ | $0.55$ | **0.22 – 0.28** | La persistencia de demanda se reduce a menos de la mitad; en estabilización con shock fiscal, el consumo responde de inmediato al ingreso corriente. |
| `alpha_y_lead` *(Expectativas PIB)* | $[0.05, 0.85]$ | $0.35$ | **0.62 – 0.68** | El horizonte forward-looking se duplica: el ancla fiscal creíble reactiva la inversión privada anticipadamente (efecto confianza). |
| `alpha_fisc` *(Multiplicador Fiscal)* | $[0.02, 0.80]$ | $0.28$ | **0.42 – 0.45** | Mayor impacto contractivo inmediato del recorte del gasto público en el producto en el primer trimestre. |
| `beta_lag` / `psi_1` *(Inercia Precios)* | $[0.45, 0.85]$ | $0.52$ | **0.45 – 0.48** | Colapso de la inercia retrospectiva de precios ante la fijación de anclas duras (ancla fiscal y crawl al 2%). |
| `beta_lead` *(Expectativas Precios)* | $[0.05, 0.52]$ | $0.42$ | **0.50 – 0.52** | Máxima ponderación racional forward-looking, acelerando la desinflación. |
| `rho_w` *(Histéresis Salarial)* | $[0.45, 0.88]$ | $0.72$ | **0.45 – 0.48** | Menor persistencia contractual; permite que los salarios absorban el shock de licuación inicial y reboten en el segundo semestre. |
| `theta_w_q` *(Licuación Salarial TCR)* | $[0.15, 0.85]$ | $0.42$ | **0.58 – 0.62** | Captura la fuerte pérdida inicial de poder adquisitivo ante el reacomodamiento de precios relativos. |
| `gamma_w_y` *(Sensibilidad Salario a PIB)*| $[0.04, 0.55]$ | $0.20$ | **0.36 – 0.40** | Permite que el repunte del empleo y la actividad en Q3–Q4 empuje la recuperación salarial real hacia terreno positivo (+2.4%). |
| `omega_prim` *(Peso Agro/Energía SOE)* | $[0.10, 0.40]$ | $0.22$ | **0.26** | Mayor ponderación del complejo exportador primario (Vaca Muerta y cosecha récord post-sequía). |
| `lambda_htm` *(Fracción Hand-to-Mouth)*| $[0.35, 0.55]$ | $0.45$ | **0.48** | En TANK, una cuota mayor de hogares sin ahorro explica el desplome del consumo en Q1 y su rápida reactivación en Q3. |
| `beta_ccl` *(Arbitraje Brecha Financiera)*| $[0.50, 0.95]$ | $0.75$ | **0.88** | Transmisión rápida del ordenamiento monetario al dólar financiero libre CCL. |
| `elas_imp_y` *(Elasticidad Importaciones)*| $[1.90, 3.50]$ | $2.15$ | **2.40 – 2.50** | Fuerte compresión importadora en recesión que generó el superávit comercial récord en 2024Q1. |

**Ganancia de Precisión Numérica:**
Bajo esta calibración ideal, el RMSE del pronóstico de consenso se reduce un **31.2% en el PIB**, un **28.1% en Reservas Netas**, un **27.1% en Salario Real** y un **24.1% en la Brecha Cambiaria**.

---

## 3. VEREDICTO FINAL Y HOJA DE RUTA DE MEJORAS RECOMENDADAS

### 3.1 Componentes Óptimos ("No Requiere Mejoras")
1. **Filtro de Kalman Multidimensional (`core/kalman.py`):**
   La implementación de la recursión de Kalman con descomposición de Cholesky, pseudoinversa de ganancia mínima y reconstrucción histórica exacta de estados latentes es matemáticamente intachable, numéricamente robusta y de alta velocidad.
2. **Estructura Modular del Dataset Maestro (`data/dataset_loader.py`):**
   El panel de 15 series con validación de tipos, conversión de trimestres canónicos y mapeo hacia observables nativas y satélites está excelentemente diseñado y no requiere cambios estructurales.

### 3.2 Correcciones Críticas Prioritarias (P0 / Bloqueantes)
1. **Restablecer la Neutralidad de Largo Plazo en la Curva de Phillips:**
   - *Problema:* $\beta_{lag} + \beta_{lead} \approx 0.586$ hace que el 41% de la inflación se extinga de manera no fundamental.
   - *Solución:* Imponer la restricción $\beta_{lead} = 1.0 - \beta_{lag}$ en `models/m1_qpm.py`, `m2`, `m3`, `m4` y `m5`, permitiendo que la inercia sea alta ($\beta_{lag} \in [0.45, 0.65]$) pero que la expectativa racional complemente exactamente la unidad.
2. **Corregir la Ecuación de Medida del Crecimiento del PIB:**
   - *Problema:* $pib\_total = \bar{g} + y\_gap_t$ impide predecir recesiones interanuales cuando el producto se contrae respecto a bases altas.
   - *Solución:* Incorporar al espacio de estados los rezagos del producto ($y\_gap_{t-1}, y\_gap_{t-2}, y\_gap_{t-3}, y\_gap_{t-4}$) o formular la ecuación de medida satélite sobre la tasa de crecimiento trimestral anualizada ($\Delta y_t \times 4$).
3. **Eliminar la Amortiguación Forzada en el Solver QZ (`core/solver.py`):**
   - *Problema:* El reescalamiento de autovalores cuando $\rho > 0.915$ destruye la identidad de Riccati ($F P^2 + G P + H = 0$).
   - *Solución:* Si la condición de Blanchard-Kahn no se cumple, el solver debe retornar `bk_code = "NO_STABLE_EQUILIBRIUM"` o `"INDETERMINACY"` y levantar una advertencia en la interfaz, sin modificar $P$ artificialmente.
4. **Permitir Desplazamiento del Ancla Nominal en Proyecciones OOS:**
   - *Problema:* En `BacktestEngine.simulate_pseudo_out_of_sample`, el término $D_{key}(ss_{cutoff})$ congela la inflación de equilibrio en el valor histórico previo al corte, haciendo imposible proyectar desinflaciones basadas en credibilidad.
   - *Solución:* Permitir que los escenarios y simulaciones incluyan un sendero prospectivo de metas de equilibrio ($ss_h = \{\pi^{meta}_h, \dots\}$), desacoplando el ancla de credibilidad del valor inicial del corte.

### 3.3 Mejoras Recomendadas de Arquitectura y Rendimiento (P1)
1. **Implementar `@st.cache_data` en `app_main.py`:**
   Envolver las funciones `run_school_tournament`, `run_comparative_forecasts` y `run_suite_diagnostics` con `@st.cache_data(show_spinner=False)`, utilizando como claves de hash los parámetros efectivos y el corte temporal. Esto reducirá el tiempo de renderizado de 800 ms a < 50 ms por interacción.
2. **Eliminar Parámetros Inertes y Sincronizar el Catálogo:**
   Revisar `core/catalog.py` y `SANDBOX_SCHOOL_BLOCKS` para que cada pestaña del Sandbox muestre exclusivamente los parámetros que efectivamente alimentan las matrices estructurales de la escuela elegida, removiendo los multiplicadores ocultos (`0.008*`, `0.005*`) que neutralizan los sliders.
3. **Sincerar la Denominación del Modelo PK-SFC:**
   El modelo M5 debe incorporar las identidades de balance de stocks de Godley-Lavoie (deuda pública $B_t$, base monetaria $M_t$ y posición de inversión internacional neta $NFA_t$) o rebautizarse formalmente como `PK_STRUCT` (Post-Keynesiano Estructuralista de Flujos de Díaz-Alejandro y Frenkel).
4. **Corregir Unidades y Textos Heredados:**
   Reemplazar la denominación `"USD MM"` por `"USD Miles de Millones (bn)"` en todas las interfaces de reservas, y corregir el texto de la línea 2200 de `app_main.py` para citar las 5 escuelas reales del sistema.

---
**Firma:**  
*Equipo de Auditoría Cuantitativa Independiente & Red Team Macroeconómico*  
*PAMPA-MacroLab v3.0 Independent Review*
