# Plan de Estudio Progresivo: Econometría, Estadística y DSGE aplicados a PAMPA-MacroLab

> **Propósito de este documento:** Servir como hoja de ruta y guía de contexto para que un agente tutor recorra el repositorio `pampa-macrolab` y elabore un material de estudio rápido, práctico y progresivo adaptado a un perfil con criterio macroeconómico aplicado pero sin formación formal previa en econometría ni estadística avanzada.

---

## 1. Mapa de Lectura Rápida para el Agente Tutor

Antes de explicar cada módulo, el agente tutor debería apoyarse únicamente en estos archivos clave (evitando leer `app_main.py` completo para no saturar contexto):

| Concepto / Bloque | Archivo(s) de referencia en el repo |
| :--- | :--- |
| Arquitectura teórica, ecuaciones y calibración | `SPEC_TEORICA_AR.md` |
| Modelo principal (`TANK_3S`: 3 sectores, FAE, UIP sin cepo) | `models/m3_tank_3sector.py` |
| Catálogo de parámetros, priors y rangos | `core/catalog.py` |
| Solver QZ, Blanchard-Kahn, IRF y estabilidad | `core/solver.py`, `core/diagnostics.py` |
| Filtro de Kalman, verosimilitud y descomposición histórica | `core/kalman.py` |
| Estimación Bayesiana (priors, MAP, MCMC) | `core/bayesian.py` |
| Backtesting OOS, shocks condicionales, `tcn_ars` y bandas | `core/backtest.py` |
| Torneo de modelos y BMA | `core/tournament.py` |
| Desagregación mensual e índices de nivel | `core/monthly_nowcast.py`, `data/dataset_loader.py` |
| Uso práctico y escenarios 2027 | `docs/GUIA_USUARIO_PAMPA_MACROLAB.md`, `MANUAL_LABORATORIO_CONDICIONADO.md`, `workspace_dsge_ar/escenarios_2027/README.md` |

---

## 2. Punteo Progresivo de Contenidos (7 Módulos)

### Módulo 0 — Series de Tiempo y Transformaciones Macro (Base Operativa)
*Objetivo:* Dominar cómo se transforman y leen los datos antes de que entren al modelo.
- Niveles vs. índices (Base 2004 = 100, ITCRM Base dic-15 = 100).
- Tasas de variación: interanual (**YoY**), trimestral (**QoQ**), mensual (**m/m**) y anualizada (fórmula compuesta vs. promedio simple).
- Logaritmos como aproximación de variaciones porcentuales ($\Delta \ln x_t \approx \% \Delta x_t$).
- **Estado estacionario (`steady_state`)** y concepto de **brecha / desvío** (`y_gap`, `q_gap`): por qué el DSGE trabaja en desvíos respecto al equilibrio y luego reconstruye niveles.
- Estacionalidad y desagregación de trimestral a mensual sin promedios planos (`disaggregate_tank3s_to_monthly_dynamic`).
- Identidad contable TCR $\leftrightarrow$ TCN nominal (`derive_nominal_fx_path` en `core/backtest.py`).

### Módulo 1 — Estadística Descriptiva, Regresión Lineal (OLS) y sus Límites
*Objetivo:* Poder leer e interpretar (y criticar con fundamento) regresiones empíricas como las usadas para calibrar FAE SPNF y UIP sin cepo.
- Media, desvío estándar ($\sigma$), varianza, covarianza y correlación (qué significa un shock de `2σ` o `-6.7σ`).
- **Mínimos Cuadrados Ordinarios (OLS):** qué es una pendiente ($\beta$), intercepto y residuo ($\varepsilon_t$).
- Cómo leer una tabla de regresión sin fórmulas innecesarias:
  - **Estadístico $t$** y **$p$-value** (significancia estadística vs. relevancia económica).
  - **$R^2$** (cuánto explica el modelo y por qué un $R^2$ bajo en macro no siempre invalida una relación).
  - Tamaño de muestra ($N$) y grados de libertad (ej. por qué $N = 21$ sin cepo obliga a sensibilizar parámetros).
- **Trampas clásicas en macroeconomía argentina:**
  - **Endogeneidad / simultaneidad** (ej. `EMBI ↔ Dólar`).
  - **Cambio estructural / regímenes** (por qué mezclar años con cepo y sin cepo sesga las pendientes hacia cero).
  - **Linealidad vs. no linealidad** (por qué una pendiente constante subestima pánicos / *sudden stops*).

### Módulo 2 — Dinámica Temporal: Persistencia, Rezagos y Multiplicadores
*Objetivo:* Entender por qué un parámetro pequeño en una ecuación puede tener un impacto acumulado grande.
- Procesos autorregresivos **AR(1)**: $x_t = \rho\, x_{t-1} + \varepsilon_t$.
- **Persistencia ($\rho$)** y vida media de un shock (ej. `rho_q = 0.76` sin cepo vs. `0.842` con cepo).
- **Multiplicador de largo plazo** $\frac{1}{1-\rho}$: cómo traducir una elasticidad empírica acumulada (ej. `+2,3%` de TCR por `+100 pb` de EMBI) a un coeficiente de impacto en el DSGE (`eta_q_embi = 0.40`).
- Shocks transitorios vs. persistentes, y rezagos distribuidos (ej. Curva J en Balanza de Pagos).

### Módulo 3 — Modelos DSGE Lineales y Expectativas Racionales
*Objetivo:* Comprender qué ocurre dentro de la "caja negra" cuando el modelo resuelve las ecuaciones simultáneamente.
- Diferencia entre una ecuación aislada (OLS) y un **sistema de equilibrio general** (donde PIB, IPC, tasa, TCR, salario, EMBI y RIN se determinan a la vez).
- La forma estructural canónica:
  $$F\,\mathbb{E}_t z_{t+1} + G\,z_t + H\,z_{t-1} + M\,\varepsilon_t = 0$$
  (qué guarda cada matriz en `models/m3_tank_3sector.py`: expectativas futuras $F$, relaciones contemporáneas $G$, inercia/rezagos $H$, entrada de shocks $M$).
- **Solución del modelo (`core/solver.py`):** qué hace la descomposición QZ (sin entrar en álgebra lineal pesada) para llegar a la **forma reducida**:
  $$z_t = P\,z_{t-1} + Q\,\varepsilon_t$$
- **Condición de Blanchard-Kahn** (determinancia vs. indeterminancia vs. explosividad) y **Radio Espectral ($\rho(P) < 1$)**: por qué exigimos $\rho < 0.85$ en los tests.
- **Funciones Impulso-Respuesta (IRF):** cómo se leen y cómo se usan para validar signos económicos (`core/diagnostics.py`, *price puzzle*, efecto Díaz-Alejandro).

### Módulo 4 — Espacio de Estados, Filtro de Kalman y Proyecciones Condicionadas
*Objetivo:* Entender cómo el modelo "mira" los datos reales hasta `2026Q3`, extrae qué shocks ocurrieron en la historia y proyecta escenarios hacia 2027.
- **Modelo en Espacio de Estados:** ecuación de transición (estados latentes $z_t$) + ecuación de medición (variables observables $y_t = D + Z z_t + u_t$).
- **Filtro de Kalman (`core/kalman.py`):** intuición de sus dos pasos (*predicción* y *actualización*) para inferir variables no observables y extraer shocks históricos (`Kalman_Shocks_Sigma`).
- **Descomposición Histórica:** cómo se reparte exactamente cuántos puntos de PIB o inflación explicó cada shock en un trimestre.
- **Proyección condicionada secuencial (`core/backtest.py`):** cómo funciona tildar `¿Condicional?` en el Laboratorio OOS (invertir $Z \cdot Q$ para hallar la sorpresa neta necesaria sin *look-ahead bias*) y la diferencia entre fijar `eps_e` (dólar exógeno) vs. dejarlo libre (dólar 100% endógeno).

### Módulo 5 — Calibración vs. Estimación Bayesiana y Diagnóstico
*Objetivo:* Saber cuándo conviene fijar un parámetro a mano (calibración) y cuándo estimarlo con datos (Bayes).
- Calibración estructural vs. estimación econométrica.
- **Intuición del enfoque Bayesiano (`core/bayesian.py`):**
  - *Prior* (creencia inicial / distribución Beta, Gamma, InvGamma en `core/catalog.py`).
  - *Likelihood* (verosimilitud evaluada vía Filtro de Kalman: qué tan probables son los datos dados esos parámetros).
  - *Posterior*, **MAP** (moda posterior) y noción conceptual de **MCMC** (muestreo para cuantificar incertidumbre).
- **Stress Tests canónicos (`core/diagnostics.py`):** por qué existen y qué anomalías detectan (ej. *price puzzle* o rebote salarial ante suba de tasa).

### Módulo 6 — Validación Fuera de Muestra (OOS) y Torneo de Modelos
*Objetivo:* Evaluar rigurosamente si un cambio al modelo mejora o empeora las proyecciones reales.
- **Pseudo Out-of-Sample (Zero Look-Ahead):** por qué evaluar dentro de muestra engaña (*overfitting*).
- Métricas de error en `core/backtest.py`:
  - **RMSE** (Raíz del Error Cuadrático Medio).
  - **U de Theil** (comparación contra una caminata aleatoria: $< 1$ le gana al *random walk*).
  - **Sign Hit Rate** (tasa de acierto direccional).
- **Combinación de modelos / BMA (`core/tournament.py`):** por qué promediar escuelas ponderadas por desempeño OOS suele reducir el error.

### Módulo 7 — Extensiones No Lineales y Regímenes (Economía Argentina)
*Objetivo:* Comprender las piezas que van más allá del DSGE lineal estándar.
- Switches de régimen (`fae_open_regime`: cepo vs. sin cepo) y términos asimétricos (drenaje FAE solo cuando `q_gap < 0`).
- **Anclas adaptativas (`adaptive_anchors`, `credibility_weight`):** aprendizaje de expectativas cuando se rompe la credibilidad.
- **Reglas condicionales de política (`fx_band_policy`):** cómo se simula una escalera de reacciones no lineal (alerta preventiva $\rightarrow$ tasa $\rightarrow$ venta de RIN $\rightarrow$ quiebre hacia flotación o cepo) sobre un núcleo lineal.

---

## 3. Prompt Listo para Copiar y Pegar al Agente Tutor

Copiá y pegá el siguiente bloque en una conversación nueva con otro agente que tenga acceso a este repositorio:

```markdown
Sos mi tutor personal de econometría, estadística y macroeconomía cuantitativa aplicada a este repositorio (`pampa-macrolab`).

Mi objetivo es comprender con solidez (pero de manera práctica, intuitiva y progresiva) los conceptos estadísticos, econométricos y de modelos DSGE que necesito para entender, calibrar, validar y defender críticamente las simulaciones de PAMPA-MacroLab (en especial `TANK_3S`). No tengo formación formal previa en econometría/estadística, pero sí criterio macroeconómico aplicado y conozco la realidad argentina.

Antes de escribir ningún material de estudio:
1. Leé el archivo `docs/PLAN_ESTUDIO_ECONOMETRIA_PAMPA.md` para conocer el temario progresivo (Módulos 0 a 7) y el mapa de archivos clave del repositorio.
2. Hacéme entre 4 y 6 preguntas concretas e interactivas para entender exactamente cómo armar el material para que me sea realmente útil:
   - Mi nivel actual de matemática/estadística (qué sé y qué me traba).
   - Cuánto tiempo por sesión tengo y qué formato prefiero (guías cortas de lectura, ejercicios interactivos con preguntas, ejemplos con gráficos/tablas del propio `TANK_3S`, fichas resumen / glosario, etc.).
   - Si prefiero empezar por el Módulo 0 o saltar directo a algún módulo que hoy me genere más dudas (por ejemplo, OLS/regresiones, Filtro de Kalman o cómo resuelve el DSGE).
   - Qué grado de formalismo matemático tolero (intuición primero + fórmula mínima explicada en criollo vs. derivaciones).

Reglas de trabajo mientras armamos el material:
- No tires todo el curso de golpe: trabajemos **un módulo a la vez**, siempre conectado con ejemplos reales y números concretos de `pampa-macrolab` (`SPEC_TEORICA_AR.md`, `models/m3_tank_3sector.py`, `core/kalman.py`, `core/backtest.py`, etc.).
- Al final de cada módulo, hacéme 2 o 3 preguntas cortas de chequeo aplicado (tipo "qué pasaría en el modelo si..." o "cómo responderías esta crítica en público") antes de pasar al siguiente, y preguntame si quiero ajustar el ritmo o el enfoque.
- Usá español argentino claro, directo y sin humo académico innecesario.
```
