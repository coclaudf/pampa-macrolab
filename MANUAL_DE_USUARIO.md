# 🏛️ MANUAL DEL USUARIO: PAMPA-MacroLab v3.5
## Plataforma Cuantitativa de Simulación, Proyección y Experimentación Macroeconómica Comparada para la República Argentina

---

### Prólogo para el Economista Usuario
Este manual está concebido para graduados y profesionales en Ciencias Económicas, analistas de coyuntura, consultores y decisores de política que conocen los fundamentos de la macroeconomía (cuentas nacionales, régimen cambiario, esquema monetario, brecha del producto, curva de Phillips y balances sectoriales), pero no necesariamente están especializados en econometría de series de tiempo complejas o en álgebra de espacio de estados.

El objetivo de **PAMPA-MacroLab v3.5** es cerrar la brecha entre la **teoría macroeconómica rigurosa** y la **experimentación interactiva en tiempo real**, integrando la base mensual observada (**`data/Base_de_datos.csv`**, 2004–presente) con estimaciones trimestrales en espacio de estados, cuentas nacionales INDEC (Cuadros 2 y 8), nowcasting por EMAE desestacionalizado y desagregación mensual consistente. A lo largo de este manual, cada concepto econométrico (como el filtro de Kalman, la solución de Klein o la descomposición de Theil) es traducido a su significado económico directo y aplicado a la realidad estructural de la economía argentina.

---

## ÍNDICE GENERAL

1. [Filosofía y Arquitectura del Sistema](#1-filosofía-y-arquitectura-del-sistema)
2. [Las 5 Escuelas Macroeconómicas: ¿Cómo "piensa" cada modelo?](#2-las-5-escuelas-macroeconómicas-cómo-piensa-cada-modelo)
3. [Puesta en Marcha y Navegación Principal](#3-puesta-en-marcha-y-navegación-principal)
4. [La Barra Lateral (Sidebar): Configuración Global de la Plataforma](#4-la-barra-lateral-sidebar-configuración-global-de-la-plataforma)
5. [Guía Detallada de los 10 Módulos de la Plataforma](#5-guía-detallada-de-los-10-módulos-de-la-plataforma)
   - [Módulo 1: Tablero de Proyecciones Futuras Comparadas](#módulo-1-tablero-de-proyecciones-futuras-comparadas)
   - [Módulo 2: Funciones de Impulso-Respuesta (IRFs)](#módulo-2-funciones-de-impulso-respuesta-irfs)
   - [Módulo 3: Sandbox de Calibración Paramétrica en Tiempo Real](#módulo-3-sandbox-de-calibración-paramétrica-en-tiempo-real)
   - [Módulo 4: Backtesting y Laboratorio de Experimentación Contrafáctica](#módulo-4-backtesting-y-laboratorio-de-experimentación-contrafáctica)
   - [Módulo 5: Diagnóstico Teórico y Stress-Testing Macroeconómico](#módulo-5-diagnóstico-teórico-y-stress-testing-macroeconómico)
   - [Módulo 6: Torneo BMA Fuera de Muestra y Consensos](#módulo-6-torneo-bma-fuera-de-muestra-y-consensos)
   - [Módulo 7: Filtro de Kalman Causal y Estados No Observables](#módulo-7-filtro-de-kalman-causal-y-estados-no-observables)
   - [Módulo 8: Estimación Bayesiana Supervisada (MAP & MCMC)](#módulo-8-estimación-bayesiana-supervisada-map--mcmc)
   - [Módulo 9: Dataset Maestro Histórico (15 Series INDEC/BCRA)](#módulo-9-dataset-maestro-histórico-15-series-indecbcra)
   - [Módulo 10: Especificación Matemática Matricial](#módulo-10-especificación-matemática-matricial)
6. [Tutoriales de Experimentación Práctica (Paso a Paso)](#6-tutoriales-de-experimentación-práctica-paso-a-paso)
   - [Tutorial A: Replicar el Plan de Estabilización de Diciembre 2023](#tutorial-a-replicar-el-plan-de-estabilización-de-diciembre-2023)
   - [Tutorial B: Simular una Sequía Histórica del Agro (Shock Externo)](#tutorial-b-simular-una-sequía-histórica-del-agro-shock-externo)
   - [Tutorial C: Diseñar un Plan de Desinflación Ortodoxo con Tasas Reales Positivas](#tutorial-c-diseñar-un-plan-de-desinflación-ortodoxo-con-tasas-reales-positivas)
   - [Tutorial D: Ajustar un Modelo en el Sandbox ante Sesgo Sistemático](#tutorial-d-ajustar-un-modelo-en-el-sandbox-ante-sesgo-sistemático)
7. [Glosario de Parámetros y Conceptos Macroeconómicos](#7-glosario-de-parámetros-y-conceptos-macroeconómicos)
8. [Preguntas Frecuentes y Solución de Problemas](#8-preguntas-frecuentes-y-solución-de-problemas)

---

## 1. FILOSOFÍA Y ARQUITECTURA DEL SISTEMA

### 1.1. ¿Por qué 5 escuelas macroeconómicas?
En la macroeconomía argentina rara vez existe unanimidad: una misma medida de política económica (por ejemplo, una devaluación del tipo de cambio oficial o una suba abrupta de la tasa de política monetaria) es interpretada de forma radicalmente distinta según la teoría económica de partida.
- Para un **estructuralista**, la devaluación reduce el salario real de los trabajadores y contrae el consumo interno, generando una recesión transitoria (*devaluación contractiva* de Díaz-Alejandro).
- Para un **monetarista**, la devaluación transparenta los precios relativos y, si se corta la emisión de dinero y pasivos del BCRA, la inflación converge rápidamente hacia cero.
- Para un **nuevo keynesiano**, la presencia de familias que gastan todo lo que ganan día a día (*Hand-to-Mouth*) amplifica el impacto de cualquier ajuste fiscal.

En lugar de imponer una única "verdad dogmática", **PAMPA-MacroLab v3.0** formaliza matemáticamente estas 5 visiones rivales en modelos dinámicos consistentes, los calibra contra los datos del INDEC y del Banco Central, y los somete a competir entre sí para ver cuál pronostica mejor la realidad observada.

### 1.2. El Contrato de Variables Clave
Para que la comparación entre modelos sea justa y no sesgada, las 5 escuelas proyectan exactamente las mismas **6 variables macroeconómicas clave**:
1. **PIB Total (`pib_total`):** Crecimiento interanual en términos reales (% i.a.).
2. **Inflación Minorista (`ipc_total`):** Variación interanual del IPC nacional (% i.a.).
3. **Tipo de Cambio Real Multilateral (`tcr`):** Índice de competitividad cambiaria relativa ($100 = \text{base histórica}$).
4. **Salario Real Formal (`salario_real`):** Poder adquisitivo del salario medio del sector formal ($100 = \text{base histórica}$).
5. **Brecha Cambiaria CCL (`brecha_ccl`):** Distancia porcentual entre la cotización financiera libre (CCL) y el tipo de cambio oficial comercial (%).
6. **Variación de Reservas Internacionales Netas (`reservas_netas_var`):** Acumulación neta trimestral en millones de dólares (MM USD).

---

## 2. LAS 5 ESCUELAS MACROECONÓMICAS: ¿CÓMO "PIENSA" CADA MODELO?

| Código | Escuela Económica | Autores Clave de Referencia | Mecanismo Central en Argentina |
| :--- | :--- | :--- | :--- |
| **`PK_SFC`** | **Estructuralista / Post-Keynesiana** | Díaz-Alejandro (1963), Taylor (1991), Frenkel (1983), Godley & Lavoie (2007) | Conflicto distributivo capital-trabajo; histéresis salarial; devaluación contractiva; restricción de balanza de pagos (Thirlwall). |
| **`NC_RBC`** | **Neoclásica de Ciclos Reales** | Kydland & Prescott (1982), Lucas (1976), King & Rebelo (1999) | Precios y salarios perfectamente flexibles; equivalencia ricardiana estricta; shocks de productividad; neutralidad nominal a mediano plazo. |
| **`NK_DSGE`** | **Nuevo Keynesiano con Hogares TANK** | Galí, López-Salido & Vallés (2007), Bilbiie (2008), Campbell & Mankiw (1989) | Rigideces de precios (Calvo); 42% de hogares *Hand-to-Mouth* sin crédito ni ahorro; alto multiplicador del gasto fiscal; regla de Taylor. |
| **`MON_VAR`** | **Ortodoxa Monetarista con Pasivos BCRA** | Friedman (1968), Sargent & Wallace (1981), Calvo & Végh (1993) | La inflación es siempre un fenómeno monetario; pasivos remunerados del BCRA (LEFI/pases); dominancia fiscal del balance del banco central. |
| **`SE_QPM`** | **Semi-Estructural QPM (Tipo FMI/BCRA)** | Berg, Karam & Laxton (2006), Benes et al. (2014) | Brecha del producto (Output Gap); Curva de Phillips híbrida con inercia y expectativas; paridad descubierta de tasas (UIP) con riesgo país EMBI. |

---

## 3. PUESTA EN MARCHA Y NAVEGACIÓN PRINCIPAL

### 3.1. Requisitos e Instalación
El sistema funciona sobre Python 3.10, 3.11 o 3.12 en entornos Linux, macOS o Windows.

1. Abrir una terminal en la raíz del repositorio clonado:
   ```bash
   cd pampa-macrolab
   ```
2. Instalar las dependencias oficiales:
   ```bash
   pip install -r requirements.txt
   ```
3. Lanzar la aplicación interactiva de Streamlit:
   ```bash
   streamlit run app_main.py
   ```
4. El navegador web abrirá automáticamente el tablero central.

---

## 4. LA BARRA LATERAL (SIDEBAR): CONFIGURACIÓN GLOBAL DE LA PLATAFORMA

La barra lateral izquierda contiene los mandos maestros que afectan a todas las pestañas de la aplicación:

### 4.1. Escuelas Macroeconómicas Activas
- **Multiselect de Escuelas:** Permite activar o desactivar cualquiera de las 5 escuelas. Si solo deseas contrastar la escuela Estructuralista contra la Monetarista, desmarca las otras tres.
- **Botón `🏛️ Seleccionar las 5 Escuelas`:** Restaura inmediatamente la visualización completa de las cinco visiones teóricas.

### 4.2. Escenarios Prospectivos de Política (2026Q4–2028Q4)
Determina el sendero exógeno de la economía argentina en los próximos trimestres:
- **Consolidación Fiscal y Cautela (Base):** Ajuste primario consolidado, desinflación paulatina, crawling-peg administrado y riesgo soberano en descenso moderado.
- **Levantamiento Acelerado de Controles (Optimista):** Salida rápida del cepo cambiario, fuerte compresión de la brecha financiera CCL ($< 5\%$), recuperación del crédito e ingreso de divisas.
- **Tensión Financiera y Shock de Commodities (Adverso):** Caída en el precio de la soja y energía, sequía, suba del EMBI ($> 1500$ pb) y presiones devaluatorias.
- **Ajuste Ortodoxo Acelerado (Estabilización Rápida):** Shock fiscal profundo con superávit financiero estricto y convergencia nominal veloz.

### 4.3. Ponderación de Consensos (Combinación de Pronósticos)
El laboratorio no solo muestra las escuelas individuales, sino que calcula una **proyección combinada** según el método seleccionado:
- **Consenso BMA Óptimo (Fuera de Muestra):** Pondera a cada escuela de acuerdo a su precisión empírica objetiva en el pasado reciente (menor error = mayor peso).
- **Consenso FMI / BCRA:** Otorga 60% al modelo Semi-Estructural QPM y 40% al Nuevo Keynesiano.
- **Consenso Ortodoxo / Mercado:** Otorga 50% al modelo Monetarista, 30% al Neoclásico y 20% al QPM.
- **Consenso Heterodoxo / Estructuralista:** Otorga 60% al modelo Estructuralista (PK_SFC) y 40% al TANK.
- **Equitativo Simple:** 20% parejo a cada escuela.
- **Personalizado:** Despliega 5 controles deslizantes para que el usuario asigne manualmente el porcentaje deseado.

### 4.4. Auditoría y Exportación
- **Botón `📥 Descargar Auditoría Excel Completa`:** Genera un archivo `.xlsx` profesional multisolapa con matrices de transición, errores históricos de pronóstico, trayectorias simuladas y parámetros calibrados.

---

## 5. GUÍA DETALLADA DE LOS 10 MÓDULOS DE LA PLATAFORMA

### MÓDULO 1: TABLERO DE PROYECCIONES FUTURAS COMPARADAS
- **Propósito:** Proyectar el sendero macroeconómico de la Argentina desde el trimestre posterior al último dato observado (2026Q4) hasta 2028Q4.
- **Elementos Principales:**
  1. *Convergencia Gradual Adaptativa (`🧭 Convergencia Gradual Adaptativa (Kalman)`):* Activa por defecto siguiendo el estándar de Bancos Centrales (QPM/FMI): las trayectorias parten del estado y tendencia filtrados por Kalman y convergen suavemente ($\lambda = 0.82^h$) hacia los equilibrios empíricos de largo plazo, evitando saltos irreales de un trimestre en inflación o riesgo país. Además, las salidas observables respetan pisos económicos naturales (brecha cambiaria $\ge 0\%$ y riesgo país $\ge 150\text{ pb}$).
  2. *Tarjetas de Métricas de Fin de Horizonte (2028Q4):* Muestran el valor puntual proyectado por el consenso para cada variable y el rango de dispersión entre la escuela más optimista y la más pesimista.
  3. *Gráficos de Proyección con Fancharts y Vista Mensual + Benchmark REM:* Permiten ver la serie histórica empírica unida a los pronósticos trimestrales y desagregados mes a mes (PCHIP conservador), comparando visualmente la inflación contra el REM (`rem_ipc_exp`) sin usar dicho consenso como insumo del modelo.

---

### MÓDULO 2: FUNCIONES DE IMPULSO-RESPUESTA (IRFs)
- **Propósito:** Analizar la "radiografía dinámica" de la economía. Responde a la pregunta: *¿Qué le pasa a la inflación, al salario real y al PIB a lo largo de los próximos 16 trimestres si hoy la economía sufre un shock imprevisto?*
- **Modalidades de Operación:**
  1. **Canal Canónico Individual:**
     - Permite seleccionar un único shock estructural:
       * `eps_q`: Shock Cambiario Oficial (salto discreto de devaluación).
       * `eps_i`: Shock de Tasa de Interés de Política Monetaria del BCRA.
       * `eps_fisc`: Shock de Gasto Primario del Sector Público.
       * `eps_tot`: Shock en Términos de Intercambio (precios de exportación).
       * `eps_b`: Shock en la Brecha Cambiaria Financiera (CCL).
     - El usuario define la **magnitud exacta en porcentaje o puntos básicos** (por ejemplo, $+15.0\%$ o $-5.0\%$) y el horizonte temporal (8 a 32 trimestres).
  2. **Paquete Multi-Shock Compuesto (Políticas Simultáneas):**
     - Permite diseñar un **paquete completo de política económica**: aplicar simultáneamente un salto cambiario, una suba de tasas de interés y un recorte fiscal.
     - Incluye botones de un solo clic para cargar escenarios típicos argentinos:
       * `🇦🇷 Plan Choque Fiscal-FX`
       * `🌾 Shock Externo / Sequía`
       * `🏛️ Endurecimiento Monetario`
       * `⚡ Corrida / Salto Brecha`
- **Interpretación del Gráfico (6 Paneles):**
  - El eje horizontal representa los trimestres transcurridos desde el shock ($t=1, 2, \dots, H$).
  - El eje vertical muestra el **desvío neto** respecto a la situación de reposo (cero).
  - Si una curva está por debajo de cero, significa contracción o caída respecto al equilibrio; si está por encima, expansión o aumento.

---

### MÓDULO 3: SANDBOX DE CALIBRACIÓN PARAMÉTRICA EN TIEMPO REAL
- **Propósito:** Modificar los parámetros estructurales "en caliente" mediante deslizadores (*sliders*) y ver cómo cambia instantáneamente la dinámica de los modelos sin tocar una sola línea de código.
- **Estructura:**
  - Dividido en 5 subpestañas, una para cada escuela económica.
  - Al mover cualquier control deslizante:
    1. Se recalcula en milisegundos la solución del modelo.
    2. El **Semáforo de Estabilidad Espectral** verifica que el sistema no explote:
       * 🟢 **ESTABLE (Radio espectral $\rho < 0.85$):** La economía converge sanamente tras los shocks.
       * 🟡 **ALERTA:** Persistencia muy alta ($\rho \ge 0.85$), la convergencia es lenta.
       * 🔴 **INESTABLE:** El modelo pierde ancla nominal y entra en trayectoria explosiva.
    3. Un mini-gráfico en tiempo real muestra cómo cambia la respuesta del modelo ante una devaluación del 10% con la nueva calibración.
  - **Botón `💾 Guardar Calibración`:** Preserva los parámetros ajustados para todas las demás pestañas.
  - **Botón `🔄 Revertir a Valores Base`:** Restaura los parámetros de fábrica.

---

### MÓDULO 4: BACKTESTING Y LABORATORIO DE EXPERIMENTACIÓN CONTRAFÁCTICA

Este módulo es el corazón empírico de PAMPA-MacroLab y cuenta con dos subpestañas:

#### Subpestaña 1: Backtesting Retrospectivo Histórico (Métricas de Theil y Diagnóstico Clínico)
- **¿Qué hace?** Evalúa qué tan bien cada escuela logra replicar la historia argentina observada entre 2020 y 2026.
- **La Descomposición del Coeficiente U de Theil explicada para no econometristas:**
  El coeficiente U de Theil varía entre 0 (ajuste perfecto) y 1 (predicción inútil). Lo más importante es de dónde proviene el error:
  * **$U^M$ (Proporción de Sesgo Medio):** Mide si el modelo se equivoca sistemáticamente en el promedio. Si $U^M$ es alto, significa que el modelo subestimó o sobreestimó la inflación o el PIB en todo el período.
  * **$U^S$ (Proporción de Varianza):** Mide si el modelo fluctúa demasiado o demasiado poco en comparación con los ciclos reales. Si $U^S$ es alto, el modelo predijo serruchos cuando la realidad fue estable, o viceversa.
  * **$U^C$ (Proporción de Covarianza):** Es el **error "sano" o inevitable**. Representa sorpresas aleatorias no sistemáticas. Un modelo ideal tiene $U^M \approx 0$, $U^S \approx 0$ y $U^C \approx 1$.
- **Asistente Clínico de Diagnóstico de Theil:**
  Si una escuela económica arroja desempeño "Débil" o "Alerta", la plataforma despliega una tarjeta explicativa que traduce la falla matemática a causas económicas concretas y te dice exactamente **qué perilla mover en el Sandbox** para calibrarla correctamente.

#### Subpestaña 2: Laboratorio de Experimentación Contrafáctica y Shocks de Política (Pseudo Out-of-Sample)
- **¿Qué hace?** Permite "viajar en el tiempo" a cualquier trimestre de la historia argentina (ej. 2020Q3, 2022Q4, 2023Q4, 2024Q4), congelar toda la información posterior y aplicar shocks de política para evaluar qué habría predicho cada escuela frente a lo que efectivamente ocurrió.
- **Cómo usarlo:**
  1. **Seleccionar Fecha de Corte:** Elige el trimestre donde se corta la información.
  2. **Inyectar Shocks Contrafácticos:**
     - Usa un botón preajustado (ej. `🇦🇷 Plan Dic-2023` con devaluación de 118% y ajuste fiscal) o define tus propios shocks en los sliders.
     - Define la persistencia (shock transitorio de 1 trimestre, de 2 trimestres o sostenido).
  3. **Visualizar el Gráfico:**
     - **Línea gris punteada:** Serie histórica real antes del corte.
     - **Línea negra gruesa continua:** La **realidad observada por el INDEC y el BCRA** en los trimestres posteriores al corte.
     - **Líneas de colores:** Las trayectorias proyectadas por cada una de las 5 escuelas macroeconómicas bajo los shocks inyectados.
     - **Líneas finas punteadas:** Proyección base del modelo sin shocks (para comparar el efecto neto de tu política).
  4. **Modo Alternativo de Visualización:** Puedes cambiar a *"Desvío Teórico Puro del Shock"* para ver exclusivamente la respuesta neta ($\Delta$) provocada por la política inyectada.

---

### MÓDULO 5: DIAGNÓSTICO TEÓRICO Y STRESS-TESTING MACROECONÓMICO
- **Propósito:** Auditar la robustez y solidez científica de los modelos antes de usarlos para proyecciones de política.
- **Batería de 3 Stress-Tests Estandarizados:**
  1. *Salto Cambiario del 10% (`fx_jump_10`):* Verifica que la inflación no caiga (pass-through positivo) y que el salario real no tenga un comportamiento explosivo.
  2. *Suba de Tasa de 500 pb (`rate_hike_500bp`):* Verifica que la tasa de interés real ex-ante sea contractiva y enfríe la brecha del producto.
  3. *Ajuste Fiscal del 1.5% del PIB (`fiscal_exp_15gdp`):* Verifica que la consolidación fiscal reduzca el endeudamiento y las presiones de demanda.
- **Tarjetas de Diagnóstico de Fallas:** Si un modelo reprueba un test, la plataforma explica qué supuesto económico está fallando y sugiere los parámetros a corregir.

---

### MÓDULO 6: TORNEO BMA FUERA DE MUESTRA Y CONSENSOS
- **Propósito:** Mostrar el ranking empírico formal de precisión de cada escuela macroeconómica.
- **Funcionamiento del Bayesian Model Averaging (BMA):**
  El sistema calcula la verosimilitud de cada modelo sobre los datos reales. Cuanto menor sea el error de pronóstico y más estable sea su dinámica interna, mayor es la probabilidad a posteriori que el algoritmo le asigna en el consenso ponderado.

---

### MÓDULO 7: FILTRO DE KALMAN CAUSAL Y ESTADOS NO OBSERVABLES
- **Propósito:** Extraer las variables latentes fundamentales de la economía que no se publican en el diario pero mueven los precios.
- **¿Qué variables recupera el filtro?**
  * El **PIB Potencial** y la **Brecha del Producto (Output Gap)**.
  * La **Tasa de Interés Real Natural ($r^*$)**.
  * El componente inercial subyacente de la inflación.
  * Las presiones no observables sobre la paridad cambiaria de equilibrio.

---

### MÓDULO 8: ESTIMACIÓN BAYESIANA SUPERVISADA (MAP & MCMC)
- **Propósito:** Fundamentar los parámetros de los modelos combinando la evidencia empírica argentina con microfundamentos teóricos.
- **¿Qué es un Prior?**
  Es el rango admisible de un parámetro basado en la literatura y la evidencia histórica (ej. sabemos por la EPH del INDEC que entre el 35% y 45% de los hogares en Argentina son informales o viven al día).
- **¿Qué es la Optimización MAP y MCMC?**
  El algoritmo confronta los priors con la muestra trimestral de la economía argentina y encuentra la calibración óptima a posteriori garantizando siempre que el radio espectral sea menor a 0.85 ($\rho < 0.85$).

---

### MÓDULO 9: DATASET MAESTRO, EQUILIBRIOS EMPÍRICOS Y BASE MENSUAL (`Base_de_datos.csv`)
- **Propósito:** Inspeccionar, auditar y actualizar las series macroeconómicas oficiales de Argentina desde **`data/Base_de_datos.csv`** (`2004-01` al presente) y su agregación al esquema maestro de 15 variables (`dataset_maestro_ar.csv`).
- **Selector de Profundidad Histórica (`2020Q1` / `2016Q1` / `2005Q1`):** Permite ampliar con un clic la muestra trimestral activa hasta 87+ trimestres (desde `2005Q1`) sin perder compatibilidad con el corte estándar `2020Q1`.
- **Recalibración de Equilibrios de Largo Plazo (`⚖️ Recalibrar Equilibrios Empíricos`):** Dado que índices base `2004=100` (`tot ≈ 136.8`, `tcr ≈ 116.7`) no implican equilibrio = 100, este control estima automáticamente los equilibrios estructurales sobre la base real (`ToT`, `TCR` post-2016 y `PIB potencial` de muestra completa) preservando coherencia sectorial.
- **Resolución Automática de Fórmulas e Identidades INDEC:**
  * *Tasa de Política:* Unificada en **`tasa_badlar`** (% TNA continua 2004–2026).
  * *Resultado Primario Base Caja (% PIB — Estándar Cuadro 8 ÷ 4 y 4Q LTM):* El `pib_corriente` del Cuadro 8 de Oferta y Demanda Globales INDEC está reportado en tasas anualizadas ($\times 4$). El sistema divide por 4 para llevarlo a flujo trimestral y computa el **acumulado móvil de 4 trimestres (4Q LTM)** ($\sum_{4T}\text{AIF} \div \sum_{4T}(\text{PIB Cuadro 8}/4) \times 100$) para eliminar la estacionalidad del aguinaldo/SAC; si falta el PIB corriente del último trimestre, se estima automáticamente mediante `EMAE × IPC`.
  * *Puente Sombra EMAE → PIB:* Completa trimestres cerrados sin publicación oficial aún del Cuadro 2 (p. ej. `2026Q3`) usando regresión OLS histórica sobre `EMAE` desestacionalizado (a/a).
  * *Consistencia Sectorial:* Impone $\text{PIB}_{\text{no transable}} = (\text{PIB}_{\text{total}} - 0.22 \cdot \text{PIB}_{\text{agro}})/0.78$ y normaliza `brecha_ccl` a puntos porcentuales.
- **Actualización Continua (GitHub o Carga Directa):** Al actualizar `data/Base_de_datos.csv` en GitHub o subir un nuevo `.csv` mensual en esta pestaña, el sistema detecta los cambios y re-sincroniza automáticamente el dataset maestro, el panel de auditoría de fórmulas y el explorador mensual completo (`2004-01` al último mes disponible).

---

### MÓDULO 10: ESPECIFICACIÓN MATEMÁTICA MATRICIAL
- **Propósito:** Documentar con transparencia científica total la estructura de ecuaciones en diferencia de primer orden resueltas mediante el algoritmo QZ de Klein (2000):
  $$F \, \mathbb{E}_t [z_{t+1}] + G \, z_t + H \, z_{t-1} + M \, \varepsilon_t = 0$$
  con solución en espacio de estados:
  $$z_t = P \, z_{t-1} + Q \, \varepsilon_t$$
  $$y_t = D + Z \, z_t$$

---

## 6. TUTORIALES DE EXPERIMENTACIÓN PRÁCTICA (PASO A PASO)

### TUTORIAL A: Replicar el Plan de Estabilización de Diciembre 2023
**Pregunta del Economista:** *¿Cómo habrían proyectado las distintas escuelas macroeconómicas el año 2024 si supieran que en 2023Q4 se devaluaba 118% y se recortaba el gasto primario un 3.5% del PIB? ¿Cuál se acercó más a la realidad del INDEC?*

1. Dirígete a la **Pestaña 4: Backtesting y Validación Histórica** y selecciona la subpestaña **"🔬 Laboratorio de Experimentación Contrafáctica"**.
2. En el menú desplegable **"📅 Fecha de Corte"**, selecciona **`2023Q4`**.
3. En el **Panel de Inyección de Shocks**, haz clic en el botón preajustado: **`🇦🇷 Plan Dic-2023`**.
   *(Verás que automáticamente se configura: Salto Cambiario $= +118.0\%$, Gasto Fiscal $= -3.5\%$, Tasa BCRA $= +15.0\%$ y Brecha CCL $= -25.0\%$)*.
4. En **Persistencia Temporal**, deja seleccionado *"Impulso Transitorio (Solo en t=1)"*.
5. En el gráfico de resultados, observa la variable **Inflación Minorista (`ipc_total`)**:
   - La **línea negra gruesa** muestra lo que realmente publicó el INDEC (pico de inflación en 2024Q1 y posterior desinflación rápida).
   - Observa cómo la escuela Monetarista y la Semi-Estructural capturan la convergencia, mientras que la Estructuralista alerta sobre la persistencia por la puja salarial.
6. Cambia la variable del gráfico a **Salario Real (`salario_real`)**:
   - Observa la fuerte caída del poder adquisitivo en 2024Q1 y cómo el modelo Estructuralista (`PK_SFC`) reproduce fielmente el mecanismo de histéresis salarial de Frenkel (1983).

---

### TUTORIAL B: Simular una Sequía Histórica del Agro (Shock Externo)
**Pregunta del Economista:** *¿Qué le sucede al balance de divisas, al tipo de cambio real y al PIB cuando se desploman las exportaciones agrícolas?*

1. En la misma subpestaña del Laboratorio Contrafáctico, selecciona como Fecha de Corte **`2022Q4`** (previo a la sequía récord de 2023).
2. Haz clic en el botón preajustado **`🌾 Sequía Histórica 2023`** o coloca manualmente:
   - `eps_tot` (Términos de Intercambio) $= -18.0\%$
   - `eps_b` (Brecha CCL) $= +30.0\%$
   - `eps_q` (Tensión Cambiaria) $= +20.0\%$
3. Selecciona la persistencia: *"⏱️ Shock de Corto Plazo (t=1 y t=2)"*.
4. Observa el impacto sobre **Variación de Reservas Netas (`reservas_netas_var`)**:
   - Todas las escuelas registran una hemorragia de divisas en 2023, pero la escuela Estructuralista muestra un impacto mucho más duradero sobre la actividad interna debido a la "restricción externa de balanza de pagos" (Thirlwall).

---

### TUTORIAL C: Diseñar un Plan de Desinflación Ortodoxo con Tasas Reales Positivas
**Pregunta del Economista:** *Si el Banco Central fija una tasa de interés real significativamente contractiva (+1500 pb) junto con disciplina fiscal extrema (-5% PIB), ¿qué escuela predice una rápida baja de la inflación sin gran recesión vs. una caída profunda del PIB?*

1. Dirígete a la **Pestaña 2: Funciones de Impulso-Respuesta (IRFs)**.
2. Selecciona la opción **"Paquete Multi-Shock Compuesto (Políticas Simultáneas)"**.
3. Configura los siguientes controles:
   - `Gasto Fiscal (eps_fisc % PIB)`: `-5.0`
   - `Tasa BCRA (eps_i pb/%)`: `+15.0`
   - `Salto Cambiario (eps_q %)`: `0.0`
   - `Brecha CCL (eps_b %)`: `-10.0`
4. Observa el panel **Δ PIB Total** y **Δ IPC Total**:
   - **Enfoque Neoclásico (`NC_RBC`):** La actividad apenas se inmuta debido a la flexibilidad de precios y la equivalencia ricardiana; la inflación cae limpiamente.
   - **Enfoque Nuevo Keynesiano TANK (`NK_DSGE`):** Se genera una fuerte recesión transitoria en el producto porque el 42% de los hogares Hand-to-Mouth no pueden suavizar consumo y sufren el parate del gasto público.

---

### TUTORIAL D: Ajustar un Modelo en el Sandbox ante Sesgo Sistemático
**Pregunta del Economista:** *El modelo Semi-Estructural QPM predice una desinflación demasiado rápida que no coincide con la inercia real observada en Argentina. ¿Cómo corrijo ese comportamiento?*

1. Dirígete a la **Pestaña 3: Sandbox de Calibración Paramétrica**.
2. Haz clic en la subpestaña **`Semi-Estructural QPM`**.
3. Localiza el parámetro **$\gamma_{\pi}$ (Inercia / Persistencia de la Curva de Phillips)**.
4. Sube su valor de `0.45` a `0.65` mediante el control deslizante.
5. Observa el **Semáforo Espectral**: mientras se mantenga en 🟢 **ESTABLE**, la matemática del modelo es coherente.
6. Haz clic en **`💾 Guardar Calibración`**.
7. Vuelve a la **Pestaña 4: Backtesting**: verás que el coeficiente de sesgo medio ($U^M$) para la inflación se reduce drásticamente, mejorando el ranking del modelo.

---

## 7. GLOSARIO DE PARÁMETROS Y CONCEPTOS MACROECONÓMICOS

- **$\lambda_{\text{HTM}}$ (Fracción de Hogares Hand-to-Mouth):**
  Porcentaje de familias que consumen todo su ingreso en el trimestre corriente sin acceso al mercado de crédito o ahorro formal (calibrado en $0.42$, respaldado por la tasa de informalidad del INDEC y CEDLAS).
- **$\rho_w$ (Inercia del Salario Real):**
  Grado en que las paritarias trimestrales logran recuperar el salario real del período anterior frente al salto inflacionario (rango empírico $[0.55, 0.72]$).
- **$\alpha_w$ (Elasticidad Producto ante Salario Real):**
  Mide el efecto Díaz-Alejandro. Cuando $\alpha_w > 0$, una caída del salario real redistribuye ingresos hacia sectores de menor propensión al consumo, contrayendo el mercado interno.
- **$\phi_{\pi}$ (Coeficiente de Taylor ante Inflación):**
  Fuerza con la que el BCRA eleva la tasa de interés nominal ante desvíos de la inflación respecto a la meta. Para garantizar el principio de Taylor, debe ser mayor a 1.0 (calibrado típicamente en $[1.40, 1.75]$).
- **$\alpha_r$ (Sensibilidad del Producto a la Tasa Real):**
  Elasticidad de la demanda agregada (inversión y bienes durables) ante la tasa de interés real del mercado financiero.
- **Pass-Through Cambiario ($\kappa_q$ o $\beta_e$):**
  Porcentaje de una devaluación del tipo de cambio oficial que se traslada a los precios minoristas en el primer trimestre.
- **Radio Espectral ($\rho$):**
  Autovalor dominante de la matriz de transición $P$. Mide la velocidad de absorción de los shocks. Si $\rho \ge 1.0$, el modelo es explosivo; si $\rho < 0.85$, tiene estabilidad asintótica rigurosa.

---

## 8. PREGUNTAS FRECUENTES Y SOLUCIÓN DE PROBLEMAS

#### P: ¿Por qué en algunas pestañas los resultados cambian cuando modifico un slider en el Sandbox?
**R:** Porque el Sandbox modifica los parámetros estructurales en la memoria activa del sistema. Si deseas que los cambios impacten en proyecciones futuras, IRF o Backtesting, debes hacer clic en el botón verde **`💾 Guardar Calibración`** en el Sandbox.

#### P: ¿Qué significa que una escuela tenga semáforo "Alerta" en el Stress-Testing?
**R:** Significa que ante un shock estandarizado (por ejemplo, una suba fuerte de tasas), el modelo reaccionó con signos teóricos contraintuitivos (por ejemplo, la tasa real fue negativa o la actividad no se contrajo). Consulta la tarjeta clínica explicativa desplegada inmediatamente debajo del test para ver qué parámetro requiere ajuste.

#### P: ¿Cómo descargo los datos y gráficos para un informe en Word o PowerPoint?
**R:**
1. Todos los gráficos interactivos de Plotly tienen en la esquina superior derecha un ícono de cámara fotográfica: haz clic allí para descargar una imagen PNG en alta definición.
2. Cada tabla de ranking y proyección cuenta con un botón **`📥 Descargar CSV`**.
3. En la barra lateral izquierda, puedes descargar el paquete integral **`audit_macro_pampa.xlsx`** con todos los datos y modelos en Excel.

---

*PAMPA-MacroLab v3.0 — Sistema Cuantitativo Integrado de Modelización Macroeconómica para la República Argentina.*
