# Módulo 1 — Estadística Descriptiva, Regresión Lineal (OLS) y sus Límites

> **Propósito del módulo:** Entender operativamente qué significan $\sigma$, $t$, $p$-value, $R^2$ y $N$, cómo se usaron regresiones OLS para calibrar `TANK_3S` en régimen sin cepo (FAE SPNF y UIP), y por qué OLS **no alcanza** para modelar solo la macro argentina.
> **Archivos de referencia en el repo:** `SPEC_TEORICA_AR.md` (§3 — Modelo 3C `TANK_3S`), `core/catalog.py` (secciones `3. Mercado Cambiario` y `6. Volatilidades de Shocks`), `models/m3_tank_3sector.py`.

---

## 1. Estadística Descriptiva en Criollo: Media, Varianza, $\sigma$ y Correlación

Antes de ajustar cualquier modelo, necesitamos medir dos cosas de una serie: **dónde está el centro** y **cuánto se sacude**.

### 1.1 Media ($\mu$), Varianza ($\sigma^2$) y Desvío Estándar ($\sigma$)
- **Media:** El promedio histórico (el "centro de gravedad").
- **Desvío Estándar ($\sigma$):** La **amplitud típica de una sorpresa trimestral**. Se mide en las **mismas unidades** que la variable original (por eso es la medida más intuitiva).
- **Varianza ($\sigma^2$):** Es simplemente el desvío estándar elevado al cuadrado. Se usa adentro de las fórmulas matemáticas porque las varianzas de shocks independientes se pueden sumar, pero para hablar en criollo siempre miramos **$\sigma$**.

#### Cómo leer $\sigma$ directamente en `core/catalog.py`
En `PAMPA-MacroLab`, cada uno de los 14 shocks estructurales tiene su desvío estándar trimestral calibrado:

| Parámetro en `core/catalog.py` | Valor base ($\sigma$) | Qué significa un shock de `1σ` en un trimestre |
| :--- | :---: | :--- |
| `sig_q` (Shock cambiario UIP) | **2.50** | Un movimiento cambiario real inesperado de **2,5%** en un trimestre. |
| `sig_embi` (Shock riesgo país) | **1.40** | Un salto inesperado de **140 pb** de EMBI en un trimestre *(recordá: 1 unidad = 100 pb)*. |
| `sig_res` (Shock cuenta financiera) | **1.10** | Una entrada o salida inesperada de **USD 1.100 millones** en un trimestre. |
| `sig_pi` (Shock costos/inflación) | **1.80** | Una sorpresa inflacionaria anualizada de **1,8 pp**. |
| `sig_fisc` (Shock fiscal) | **0.85** | Un desvío fiscal inesperado de **0,85% del PIB**. |

#### ¿Qué significa entonces ver un shock de `2σ` o `-6.7σ` en una simulación?
Bajo una distribución normal (la famosa "campana de Gauss"):
- Entre **`-1σ` y `+1σ`** cae aproximadamente el **68%** de los trimestres normales (ruido habitual).
- Entre **`-2σ` y `+2σ`** cae el **95%** de los trimestres. Un shock de **`+2σ`** (ej.: EMBI saltando `+280 pb` en un solo trimestre) es un evento **fuerte pero plausible** (ocurre ~1 vez cada 20 trimestres, o 1 vez cada 5 años).
- Un shock de **`+3σ`** ya está en el **0,3%** más extremo (una crisis fuerte).
- Un shock de **`-6.7σ`** (como aparece a veces en `Kalman_Shocks_Sigma` durante una crisis cambiaria aguda o si forzamos un escenario extremo en el Laboratorio Condicionado) significa que **ese evento es casi imposible bajo el régimen normal**: te está prendiendo una luz roja indicando o un *cisne negro* histórico (2018–19, pandemia 2020, devaluación dic-2023) o que le estás exigiendo al modelo un escenario fuera de escala.

### 1.2 Covarianza y Correlación ($r$)
- **Covarianza:** Mide si dos variables se mueven juntas (positiva = suben juntas; negativa = cuando una sube, la otra baja). Su problema es que depende de las unidades (pesos, millones, puntos básicos), así que no podés decir si "covarianza = 450" es mucho o poco.
- **Correlación ($r$):** Es la covarianza "limpiada" de unidades, siempre encerrada entre **`-1`** y **`+1`**:
  - $r = +1$: se mueven en espejo perfecto hacia el mismo lado.
  - $r = 0$: no tienen relación lineal.
  - $r = -1$: se mueven en espejo perfecto en direcciones opuestas.

**Ejemplo real del repo:** En `data/monthly_bridge.py`, la correlación histórica entre el crecimiento del EMAE y el PIB trimestral del INDEC es **`r ≈ 0,992`**. Por eso podemos usar el EMAE para estimar el PIB de un trimestre antes de que salga el dato oficial.
*Regla de oro:* **Correlación no implica causalidad.** Que el consumo de helado correlacione con los incendios forestales ($r > 0$) no significa que comer helado cause incendios; ambos dependen del calor de verano.

---

## 2. Regresión Lineal (OLS): Qué hace y cómo se lee una tabla sin fórmulas pesadas

Cuando queremos pasar de "se mueven juntas" a **"¿cuántos millones de dólares de reservas pierdo por cada +100 pb de EMBI?"**, usamos **Mínimos Cuadrados Ordinarios (OLS)**.

En su versión más simple, OLS busca la mejor recta que atraviesa una nube de puntos:
$$Y_t = \alpha + \beta \cdot X_t + \varepsilon_t$$
- **$\alpha$ (Intercepto):** Valor de $Y$ cuando $X = 0$.
- **$\beta$ (Pendiente):** Cuánto cambia $Y$ por cada **+1 unidad** que sube $X$. *(Es exactamente la derivada parcial $\frac{\partial Y}{\partial X} = \beta$).*
- **$\varepsilon_t$ (Residuo):** La distancia vertical entre el dato real y la recta (todo lo que tu recta no pudo explicar en el trimestre $t$).

**¿Por qué "Mínimos Cuadrados"?** Porque elige $\alpha$ y $\beta$ para minimizar la suma de todos los errores **al cuadrado** ($\sum \varepsilon_t^2$). Al elevar al cuadrado, los errores positivos y negativos no se cancelan entre sí, y además se castiga mucho más un error grande que varios errores chiquitos.

### Cómo leer los 4 números clave de cualquier tabla de regresión

| Indicador | Qué mide en criollo | Regla práctica de lectura |
| :--- | :--- | :--- |
| **Pendiente ($\hat{\beta}$) y Error Estándar ($SE$)** | $\hat{\beta}$ es tu mejor estimación del efecto; $SE$ es el margen de imprecisión de esa estimación. | Un intervalo de confianza del 95% es aproximadamente $\hat{\beta} \pm 2 \cdot SE$. Si incluye el `0`, no podés descartar que el efecto sea nulo. |
| **Estadístico $t$** ($t = \hat{\beta} / SE$) | Cuántas veces entra el margen de error dentro de tu pendiente (señal dividida por ruido). | **`|t| > 2`** suele indicar que el efecto es estadísticamente distinto de cero al 5%. |
| **$p$-value** | Probabilidad de ver una pendiente tan grande **por puro azar** si en la realidad el efecto fuera cero. | **`p < 0,05`** = "estadísticamente significativo". **Ojo:** *significancia estadística $\neq$ relevancia económica* (una pendiente diminuta puede tener $p < 0,01$ si $N = 10.000$, y una pendiente enorme puede tener $p = 0,12$ solo porque tenés pocos trimestres). |
| **$R^2$** (entre 0 y 1) | Qué porcentaje de las subas y bajas de $Y$ logra explicar tu recta. | En macro financiera argentina, un **$R^2 = 0,55$ a $0,66$ es muy bueno** (el resto son shocks políticos, climáticos o globales). Un $R^2 = 0,99$ en series en niveles suele ser trampa (*regresión espuria* por tendencia común). |

### El rol crítico del tamaño de muestra ($N$) y los grados de libertad ($N - k$)
Si tenés 2 puntos en un plano, siempre podés pasar una recta perfecta ($R^2 = 100\%$), pero eso no demuestra nada porque te quedaste con **0 grados de libertad**.
- **Grados de libertad = $N - k$**, donde $N$ es la cantidad de trimestres y $k$ la cantidad de parámetros que estimás (intercepto + pendientes).
- **Caso real de `TANK_3S`:** Para estimar el comportamiento de Argentina **sin cepo**, solo tenemos dos ventanas históricas recientes:
  - `2016Q1–2019Q3` (**15 trimestres**)
  - `2025Q2–2026Q3` (**6 trimestres**)
  - **Total: `N = 21` trimestres.**

Con `N = 21` (si estimás 3 parámetros, te quedan solo `18` grados de libertad), el margen de error ($SE$) es inevitablemente más ancho que si tuvieras 120 trimestres. **¿Qué hace un buen economista cuantitativo ante `N = 21`?** No se enamora del decimal exacto de OLS: usa OLS como orden de magnitud, calibra con criterio prudencial (en `TANK_3S` se calibró `eta_fae_embi = 0.80` frente a una pendiente OLS bruta de `1.0–1.2`, teniendo en cuenta los efectos de equilibrio general) y **sensibiliza el parámetro** en distintos escenarios.

---

## 3. Evidencia Real en `PAMPA-MacroLab`: Calibración de FAE SPNF y UIP Sin Cepo

Mirá cómo se ven estos conceptos en los datos reales del BCRA (`bal040` / `mlc087`, `SPEC_TEORICA_AR.md` §3):

| Regresión empírica | Régimen CON cepo (`2020Q1–2025Q1`) | Régimen SIN cepo (`2016Q1–2019Q3` + `2025Q2–2026Q3`, $N=21$) | Traducción en `TANK_3S` (`fae_open_regime = 1.0`) |
| :--- | :--- | :--- | :--- |
| **FAE SPNF vs. EMBI** (drenaje de reservas por +100 pb) | `-0,05` USD bn/trim *(casi cero: el cepo frena el atesoramiento oficial)* | **`-1,0` a `-1,2`** USD bn/trim ($R^2 = 0,58\text{–}0,66$) | `eta_fae_embi = 0.80` (sumado al `0.12` base = `0.92` de impacto directo) |
| **FAE SPNF vs. Atraso TCR** (`tcr_{t-1}`) | Nula / amortiguada por cupos | `+0,12` a `+0,16` USD bn/trim por +1 punto de TCR | `eta_fae_q = 0.11` **solo cuando `q_gap < 0`** (término asimétrico) |
| **UIP: TCR vs. EMBI** | Sensibilidad casi nula al EMBI (dólar administrado) | Fuerte sensibilidad ($R^2 = 0,55$) | `eta_q_embi = 0.40` (que por persistencia acumula `~+2,2%` de TCR por +100 pb) |

---

## 4. Las 3 Trampas Clásicas de OLS en Macroeconomía Argentina

Si alguien te muestra una regresión simple en Excel sobre Argentina y saca conclusiones definitivas, revisá siempre estas 3 trampas:

### Trampa 1: Endogeneidad / Simultaneidad (`EMBI ↔ Dólar`)
OLS asume que la variable $X$ (EMBI) causa a $Y$ (TCR/Dólar) en **una sola dirección**, como un experimento de laboratorio.
Pero en Argentina, dentro del mismo trimestre:
- Si sube el **EMBI**, los inversores salen de pesos y sube el **Dólar**.
- Pero si hay una corrida del **Dólar**, aumenta el miedo a un default y sube el **EMBI**.

Como ambas se causan mutuamente a la vez (**simultaneidad**), OLS mezcla los dos efectos y tiende a **sesgar la pendiente**. Por eso en el **Módulo 3** pasamos de ecuaciones aisladas (OLS) a un **sistema simultáneo (DSGE)** donde todas las variables se resuelven juntas.

### Trampa 2: Cambio estructural / Mezcla de regímenes
Si corrés una sola regresión OLS de `2016Q1` a `2026Q3` sin separar los años con cepo de los años sin cepo:
- En la mitad de los trimestres la pendiente real era `-0,05`.
- En la otra mitad era `-1,10`.
- OLS te va a escupir un promedio tibio (ej. `-0,45`) que **subestima brutalmente una corrida sin cepo y sobreestima la fuga con cepo**.

Eso es el sesgo por cambio de régimen, y es exactamente la razón por la que `TANK_3S` tiene el switch explícito `fae_open_regime` (`0.0` con cepo / `1.0` sin cepo).

### Trampa 3: Linealidad vs. No linealidad (Pánicos y Asimetrías)
Una recta OLS supone que el efecto es **idéntico y simétrico** en cualquier punto:
- Supone que pasar de 500 a 600 pb de EMBI tiene el mismo efecto que pasar de 1.500 a 1.600 pb (cuando en la realidad arriba de cierto umbral se dispara un *sudden stop* no lineal).
- Supone que si el dólar está 15% **barato** (`q_gap = -15%`) la gente compra dólares, y que si está 15% **caro** (`q_gap = +15%`) mágicamente entran capitales en la misma magnitud. En Argentina, tras un *overshooting* cambiario (+30% de TCR), la gente deja de comprar, pero **no necesariamente liquida dólares guardados en el colchón**. Por eso `TANK_3S` usa el término no lineal asimétrico **`min(q_{t-1}, 0)`** en la ecuación de reservas.

---

## 5. Guía de "Defensa en Público" (Cómo responder críticas sobre OLS y calibración)

### Crítica 1: *"Calibraste el régimen sin cepo con solo `N = 21` trimestres. Estadísticamente es una muestra muy chica, esos parámetros tienen mucho error."*
- **Respuesta sólida:** "Coincido completamente: Argentina tuvo apenas 21 trimestres sin cepo en la última década (`2016Q1–2019Q3` y `2025Q2–2026Q3`), no podemos inventar datos que no existen. Justamente por eso **no usamos OLS a ciegas**: usamos la evidencia empírica de BCRA (`bal040`, $R^2 = 0{,}58$–$0{,}66$) para fijar el orden de magnitud y evitar el sesgo mucho peor de usar parámetros del cepo (`-0,05`), calibramos con margen prudencial (`eta_fae_embi = 0.80` en vez de `1.20`), validamos fuera de muestra en `2018–19` (donde el RMSE de reservas cayó `-53%`) y en `2026` (`-32%`), y siempre corremos sensibilidad sobre esos parámetros."

### Crítica 2: *"Tu regresión de UIP sin cepo tiene un $R^2 = 0,55$, o sea que te deja casi la mitad de la varianza sin explicar."*
- **Respuesta sólida:** "En series macro-financieras trimestrales de un país emergente, explicar el 55% al 66% de la varianza de flujos de capitales y del tipo de cambio real con dos o tres fundamentales (EMBI, atraso cambiario, tasa real) es un ajuste excelente. El 35%–45% restante son precisamente los shocks exógenos (elecciones, anuncios del FMI, clima, flujo global hacia emergentes) que en un DSGE entran explícitamente a través de la matriz de shocks y sus desvíos $\sigma$."

### Crítica 3: *"En tu regresión de TCR contra EMBI tenés simultaneidad: no sabés si el EMBI mueve al dólar o el dólar mueve al EMBI."*
- **Respuesta sólida:** "Exacto, y esa es precisamente la limitación de OLS aislado y el motivo por el cual la regresión empírica es solo un insumo de calibración para `TANK_3S`, no el modelo final. Dentro de `TANK_3S`, el TCR (Ec. 4), las reservas (Ec. 5) y el EMBI (Ec. 8) forman un sistema de ecuaciones simultáneas con retroalimentación explícita, y las elasticidades finales se verifican mediante los *stress tests* y validación fuera de muestra (`2018–19` y `2026`)."

---

## 6. Ficha Resumen (Cheat Sheet) — Módulo 1

| Concepto | Traducción rápida en criollo | Referencia en `pampa-macrolab` |
| :--- | :--- | :--- |
| **$\sigma$ (Desvío estándar)** | Tamaño típico de una sorpresa en 1 trimestre (en las mismas unidades de la variable). | `core/catalog.py` (`sig_q = 2.50`, `sig_embi = 1.40`, `sig_res = 1.10`) |
| **`2σ` vs. `6.7σ`** | `2σ` = evento fuerte pero plausible (~5%); `6.7σ` = cisne negro o escenario extremo. | `Kalman_Shocks_Sigma` en `core/kalman.py` / backtests |
| **Correlación ($r$)** | Movimiento conjunto sin unidades (`-1` a `+1`). No implica causalidad. | Puente `EMAE → PIB` (`r ≈ 0,992`) en `data/monthly_bridge.py` |
| **OLS ($\hat{\beta}$)** | Pendiente de la recta que minimiza errores al cuadrado ($\sum \varepsilon_t^2$). | Calibración FAE SPNF y UIP sin cepo (`SPEC_TEORICA_AR.md` §3) |
| **$t$ y $p$-value** | $|t| > 2$ o $p < 0{,}05$ = poco probable que sea puro azar. Ojo con muestras chicas. | Regresiones BCRA `bal040` (`N = 21` trimestres sin cepo) |
| **$R^2$** | % de la variación de $Y$ explicada por el modelo (`0,55–0,66` es sólido en finanzas AR). | FAE SPNF ($R^2=0,58\text{–}0,66$), UIP sin cepo ($R^2=0,55$) |
| **3 Trampas de OLS** | 1) Simultaneidad (`EMBI ↔ Dólar`), 2) Mezcla de regímenes (cepo/sin cepo), 3) No linealidades. | Switch `fae_open_regime` + término asimétrico `min(q_{t-1}, 0)` |

---

## 7. Anexo Técnico (Ampliación Opcional para Consulta Posterior)

### A. Fórmula del Desvío Estándar Muestral ($\sigma$)
Dada una serie $x_1, x_2, \dots, x_N$ con promedio $\bar{x}$:
$$s = \sqrt{\frac{1}{N - 1} \sum_{t=1}^{N} (x_t - \bar{x})^2}$$
*(Se divide por $N - 1$ y no por $N$ porque ya "gastaste" 1 grado de libertad al estimar el promedio $\bar{x}$).*

### B. ¿De dónde sale la fórmula de la pendiente OLS $\hat{\beta}$? (Usando derivadas)
Como ya manejás derivadas, mirá qué limpio es el truco de OLS. Queremos elegir $\alpha$ y $\beta$ para minimizar la Suma de Errores al Cuadrado:
$$S(\alpha, \beta) = \sum_{t=1}^{N} (Y_t - \alpha - \beta X_t)^2$$
Si derivás $S$ respecto a $\beta$ e igualás a cero ($\frac{\partial S}{\partial \beta} = 0$, condición de mínimo) y hacés lo mismo respecto a $\alpha$, obtenés directamente:
$$\hat{\beta} = \frac{\text{Cov}(X, Y)}{\text{Var}(X)} = \frac{\sum (X_t - \bar{X})(Y_t - \bar{Y})}{\sum (X_t - \bar{X})^2}$$
*Lectura intuitiva:* La pendiente es **cuánto se mueven juntas $X$ e $Y$**, dividido por **cuánto se mueve $X$ por su cuenta**.

### C. ¿Cómo se calcula el $R^2$?
$$R^2 = 1 - \frac{\sum \varepsilon_t^2}{\sum (Y_t - \bar{Y})^2} = 1 - \frac{\text{Variación NO explicada (residuos)}}{\text{Variación TOTAL de } Y}$$
Si tus residuos son cero ($\varepsilon_t = 0$), $R^2 = 1$ (100%). Si tu modelo no explica nada mejor que predecir siempre el promedio $\bar{Y}$, $R^2 = 0$.
