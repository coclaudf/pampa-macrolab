# Módulo 0 — Series de Tiempo y Transformaciones Macro (Base Operativa)

> **Propósito del módulo:** Entender exactamente qué le pasa a un dato real de INDEC o BCRA antes de entrar a `TANK_3S`, por qué el modelo trabaja en **brechas/logaritmos** y no en pesos o índices crudos, y cómo vuelve a traducir sus resultados a dólar oficial (`tcn_ars`) y proyecciones mensuales.
> **Archivos de referencia en el repo:** `SPEC_TEORICA_AR.md`, `models/m3_tank_3sector.py`, `core/backtest.py` (`derive_nominal_fx_path`), `core/monthly_nowcast.py` (`disaggregate_tank3s_to_monthly_dynamic`), `data/monthly_bridge.py`.

---

## 1. La duda del millón: ¿Por qué se reemplazan valores por sus logaritmos directamente en una serie?

Vos ya sabés algo fundamental: la derivada del logaritmo natural respecto al tiempo es la tasa de crecimiento ($\frac{d \ln x}{dt} = \frac{\dot{x}}{x}$). Pero la pregunta práctica es: **si tengo una columna con el PIB o el Dólar en Excel, ¿por qué los econometristas reemplazan directamente la serie $x_t$ por $\ln(x_t)$?**

Hay **4 razones operativas concretas** por las que en macroeconomía cuantitativa se trabaja con $\ln(x_t)$ en vez de $x_t$:

### Razón 1: Convierte multiplicaciones en sumas (y el modelo solo sabe sumar)
Casi todas las identidades macroeconómicas son **multiplicativas**, no aditivas. Mirá el Tipo de Cambio Real:
$$\text{TCR}_t = \frac{E_t \cdot P_t^*}{P_t}$$
Un modelo lineal (OLS o DSGE linealizado) **solo puede sumar y restar variables** con coeficientes fijos ($a \cdot X + b \cdot Y$). No puede multiplicar ni dividir variables entre sí.
Si aplicás logaritmo a los dos lados, la multiplicación y la división se vuelven sumas y restas exactas:
$$\ln(\text{TCR}_t) = \ln(E_t) + \ln(P_t^*) - \ln(P_t)$$
Y si restás el período $t-1$ (tomás la diferencia temporal $\Delta$), obtenés automáticamente la identidad que usa `SPEC_TEORICA_AR.md` (Sección 1.3):
$$\Delta q_t = \Delta e_t + \pi_t^* - \pi_t$$
*En criollo:* sin logaritmos, el Tipo de Cambio Real es una fracción no lineal; con logaritmos, es una resta lineal que entra directo en las ecuaciones de `TANK_3S`.

### Razón 2: "Aplana" el crecimiento exponencial y estabiliza las oscilaciones
En Argentina, una serie nominal como el tipo de cambio oficial o el IPC crece de forma **exponencial**.
- Si el dólar pasa de \$100 a \$110, subió **\$10** (+10%).
- Si pasa de \$1.000 a \$1.100, subió **\$100** (+10%).

Si metieras el dólar en pesos sin logaritmo en una regresión, un movimiento de +10% en 2025 pesaría **10 veces más** que un movimiento de +10% en 2021 solo por la escala nominal. La varianza explotaría con el tiempo.
En cambio, en escala logarítmica:
- $\ln(110) - \ln(100) = 0{,}0953$
- $\ln(1100) - \ln(1000) = 0{,}0953$

**Valen exactamente lo mismo.** El logaritmo hace que la distancia vertical entre dos puntos mida **cambios proporcionales** en cualquier época, sin importar si el dólar valía \$15, \$100 o \$1.500.

### Razón 3: Simetría matemática (el problema de los porcentajes crudos)
Los porcentajes comunes son asimétricos y traicioneros en modelos dinámicos:
- Si el TCR sube **+100%** (de 100 a 200) y después baja **-50%** (de 200 a 100), volviste al punto de partida, pero la suma de porcentajes da $+100\% - 50\% = +50\%$ (¡parecería que subió!).
- En logaritmos: subir de 100 a 200 es $+\ln(2) = +0{,}693$; bajar de 200 a 100 es $-\ln(2) = -0{,}693$. La suma es **exactamente 0**.

### Razón 4: Las pendientes se leen directamente como elasticidades
Si corrés una regresión en logaritmos ($\ln M_t = a + \beta \cdot \ln Y_t$), el número $\beta$ ya es directamente la **elasticidad ingreso de las importaciones** ($\varepsilon_{M,Y} = 2{,}15$ en `TANK_3S`): significa que si el PIB sube 1%, las importaciones suben 2,15%.

> **Ojo — ¿Cuándo NO se aplica logaritmo?**
> 1. Cuando la serie puede ser **cero o negativa** (ej.: resultado fiscal primario `fisc_primario`, flujo de reservas `reservas_netas_var`, brecha cambiaria `brecha_ccl`). No existe el logaritmo de un número negativo.
> 2. Cuando la serie **ya es una tasa porcentual** (ej.: `ipc_total`, `tasa_bcra`, `pib_total` en `% i.a.`). Esas variables ya están expresadas en porcentaje; se trabaja directamente con su desvío en puntos porcentuales (pp).

---

## 2. Niveles vs. Índices (Base = 100 NO significa "Equilibrio = 100")

Un error muy común al leer gráficos macro es confundir el **año base de un índice** con su **equilibrio económico**.
En `PAMPA-MacroLab` (`SPEC_TEORICA_AR.md`, Sección 2.3):
- **`tcr` (ITCRM):** tiene base `dic-2015 = 100` (el promedio de diciembre 2015 vale 100 por convención estadística del BCRA). Pero el **equilibrio calibrado** en el modelo es **`tcr_eq = 116.7`** (mediana muestral post-2016Q1).
  - *Implicancia práctica:* Si el ITCRM hoy está en `100`, **NO está en equilibrio**; tiene un **atraso cambiario** de aproximadamente `-14.3%` respecto a `116.7` (`(100 - 116.7) / 116.7`).
- **`tot` (Términos de Intercambio):** tiene base `2004 = 100`, pero su equilibrio calibrado es **`tot_eq = 136.8`** porque post-2016 la canasta exportadora agro-energética argentina operó estructuralmente por encima de 2004.
- **Índices de volumen físico (EMAE, PIB, Salario Real, Industria):** en `core/monthly_nowcast.py`, se encadenan sobre Base `promedio 2004 = 100` usando las variaciones interanuales (`YoY`) para que puedas ver si la actividad de 2027 supera o no el pico de 2011 o 2022.

---

## 3. Tasas de Variación: Compuesto Exacto vs. Cuenta de Almacenero

En economías con inflación baja (2% anual), multiplicar una tasa trimestral por 4 o una mensual por 12 casi no genera error. En Argentina, con inflaciones de dos o tres dígitos, **multiplicar por 4 o por 12 destroza los números**.

Por eso `data/monthly_bridge.py` y `core/backtest.py` usan siempre **tasas compuestas exactas**:

1. **De mensual ($\pi_m$) a trimestral anualizada ($\pi_q$):**
   $$\pi_q = \left[\left((1 + \pi_{m1})(1 + \pi_{m2})(1 + \pi_{m3})\right)^4 - 1\right] \times 100$$
   - *Ejemplo real:* Si la inflación mensual es `2,0%` en los 3 meses de un trimestre:
     - Cuenta ingenua ($2\% \times 12$): `24,0%`.
     - Compuesta exacta ($(1{,}02)^{12} - 1$): **`26,82%`**.
   - Si fuera `10%` mensual: ingenua = `120%`, compuesta exacta = **`213,8%`**. ¡Casi 100 puntos de diferencia!

2. **De trimestral anualizada (`ipc_total`) a trimestral efectiva (`pi_q`):**
   Se invierte el exponente (raíz cuarta, es decir `** 0.25` en `core/backtest.py` línea 141):
   $$\pi_q^{\text{efectiva}} = \left(1 + \frac{\text{ipc\_total}}{100}\right)^{1/4} - 1$$
   - *Ejemplo:* Una inflación anualizada de `26,82%` equivale a una suba de precios efectiva en ese trimestre de $(1{,}2682)^{0{,}25} - 1 = 6{,}12\%$ (no $26{,}82 / 4 = 6{,}71\%$).

3. **El caso especial del Resultado Fiscal (`fisc_primario` en LTM 4Q):**
   En `Base_de_datos.csv`, el PIB nominal viene del **INDEC Cuadro 8**, que está publicado **anualizado** ($\text{PIB}^{\text{Cuadro 8}}_t = 4 \times \text{PIB}^q_t$), mientras que el resultado fiscal base caja tiene una estacionalidad brutal por el aguinaldo (SAC en Q2 y Q4) y vencimientos de Ganancias.
   Por eso `monthly_bridge.py` primero divide el PIB Cuadro 8 por 4 y después acumula **4 trimestres móviles (LTM = *Last Twelve Months*)** en numerador y denominador:
   $$\text{fisc\_primario}_t^{\text{LTM}} = \frac{\sum_{j=0}^{3} \text{Resultado Primario}_{t-j}}{\sum_{j=0}^{3} (\text{PIB}^{\text{Cuadro 8}}_{t-j} / 4)} \times 100$$
   Así el modelo no confunde "pagar el aguinaldo en diciembre" con "un giro expansivo de la política fiscal".

---

## 4. Estado Estacionario (`steady_state`) y Brechas: Cómo piensa `TANK_3S` por dentro

Esta es la regla de oro para entender todo `PAMPA-MacroLab`:
> **Por dentro, `TANK_3S` NO conoce pesos, ni dólares, ni índices ITCRM. Solo conoce *desvíos* (brechas) respecto al equilibrio de largo plazo (`steady_state`).**

Si todas las perturbaciones se apagan ($\varepsilon_t = 0$) y dejamos pasar el tiempo suficiente, todas las variables internas del modelo (`y_serv`, `q_gap`, `pi`, `embi`, etc.) convergen exactamente a **cero (`0.0`)**.

¿Y cómo aparecen los números reales en las tablas y gráficos? Mediante la **ecuación de medición** (`measurement_matrix` en `models/m3_tank_3sector.py`, líneas 501–575):
$$\text{Observable Real}_t = \underbrace{\text{Equilibrio de Largo Plazo}}_{D} + \underbrace{\text{Escala} \times \text{Brecha Interna}_t}_{Z \cdot z_t}$$

Mirá 4 ejemplos reales de `TANK_3S` para que quede grabado a fuego:

| Variable observable | Equilibrio (`D`) | Fórmula en `m3_tank_3sector.py` | Ejemplo numérico concreto |
| :--- | :---: | :--- | :--- |
| **`ipc_total`** | `14.0%` | `14.0 + pi` | Si `pi = +11.0`, la inflación observable es **`25.0%`** anualizada. |
| **`tcr`** | `116.7` | `116.7 + (116.7/100) * q_gap` | Si `q_gap = -10.0` (10% atrasado), el ITCRM es `116.7 × 0.90 =` **`105.0`**. |
| **`embi`** | `550 pb` | `550 + 100 * embi` | Si el estado interno `embi = +2.5`, el riesgo país es `550 + 250 =` **`800 pb`**. |
| **`fisc_primario`** | `+1.35% PIB` | `1.35 - fisc` *(¡ojo el menos!)* | Si el impulso fiscal interno `fisc = +1.0` (expansivo), el superávit cae a **`+0.35% PIB`**. |

> **Atención al signo de `fisc`:** En las ecuaciones internas del DSGE, `fisc > 0` es un **impulso fiscal expansivo** (más gasto o menos impuestos = menor superávit). Por eso al traducirlo a la observable `fisc_primario` (donde `+` es superávit), `Z` lleva un signo **`-1.0`**.

---

## 5. La Identidad Contable TCR $\leftrightarrow$ TCN Nominal (`derive_nominal_fx_path`)

Como `TANK_3S` proyecta internamente el **Tipo de Cambio Real (`tcr`)** y la **inflación doméstica (`ipc_total`)**, ¿cómo saca el **dólar oficial en pesos (`tcn_ars`)**?

En `core/backtest.py` (líneas 117–147), la función `derive_nominal_fx_path` aplica la identidad contable exacta, sin ningún supuesto oculto:
$$\text{TCN}_t = \text{TCN}_{t-1} \times \left(\frac{\text{TCR}_t}{\text{TCR}_{t-1}}\right) \times \frac{1 + \pi_q^{\text{local}}}{1 + \pi_q^{\text{ext}}}$$
donde $\pi_q^{\text{ext}} = 0{,}006$ (inflación externa trimestral de ~0,6%, equivalente a ~2,4% anual en USD).

**Ejemplo paso a paso (1 trimestre):**
Supongamos que cerramos un trimestre con `TCN = $1.514` y `TCR = 100`. Para el trimestre siguiente, `TANK_3S` proyecta:
- El TCR se deprecia un 3% real (sube de `100` a `103`).
- La inflación anualizada es `26,82%`, lo que da una inflación trimestral efectiva $\pi_q^{\text{local}} = 6{,}12\%$.
- Inflación externa trimestral $\pi_q^{\text{ext}} = 0{,}6\%$.

Entonces el dólar oficial proyectado tiene que ser:
$$\text{TCN}_t = 1.514 \times \left(\frac{103}{100}\right) \times \frac{1{,}0612}{1{,}006} = 1.514 \times 1{,}03 \times 1{,}0549 \approx \mathbf{\$1.645}$$
*Lectura intuitiva:* El dólar nominal tiene que cubrir la inflación local neta de la externa (+5,5%) **más** la ganancia de tipo de cambio real (+3,0%), lo que da un salto nominal cercano al +8,6%.

---

## 6. Desagregación Mensual sin "Promedios Planos" (`disaggregate_tank3s_to_monthly_dynamic`)

El DSGE es **trimestral** (porque las Cuentas Nacionales / PIB del INDEC son trimestrales). Pero en Argentina nadie planifica precios o tesorería mirando solo el promedio del trimestre: necesitás el sendero **mes a mes** (enero, febrero, marzo...).

Si simplemente agarraras el `26,82%` anualizado de un trimestre y pusieras `2,0%` en enero, `2,0%` en febrero y `2,0%` en marzo, cometerías dos errores:
1. Ignorarías los saltos suaves entre trimestres (efecto "escalera").
2. Ignorarías la **estacionalidad argentina** (marzo con colegios/indumentaria, diciembre con fiestas, etc.).

¿Qué hace `disaggregate_tank3s_to_monthly_dynamic` en `core/monthly_nowcast.py`?
1. Convierte la tasa trimestral del DSGE a su tasa mensual equivalente y traza una curva suave (interpolación monótona) conectada con el último mes real observado.
2. Le suma el **factor estacional empírico** de cada mes (estimado sobre la historia de los 5 bloques del IPC).
3. **Reconcilia exactamente** los 3 meses para que el producto compuesto de los 3 meses dé **exactamente al centésimo** la inflación trimestral que arrojó `TANK_3S` (y en niveles como TCR o EMBI, que el promedio de los 3 meses sea exacto; y en flujos como reservas, que la **suma** de los 3 meses sea exacta).

---

## 7. Guía de "Defensa en Público" (Cómo responder críticas difíciles)

### Crítica 1: *"Tu modelo supone que el dólar de equilibrio es 116,7 de ITCRM, pero la base es 100. Estás metiendo un sesgo devaluatorio a mano."*
- **Respuesta sólida:** "Que la base del índice ITCRM sea `dic-2015 = 100` es una convención aritmética del BCRA, no una ley económica: podrían haber puesto base `2001 = 100` o `2002 = 100` y el número cambiaría sin cambiar la realidad. En `PAMPA-MacroLab`, `tcr_eq = 116.7` no está puesto a ojo: es la **mediana empírica post-2016Q1** del propio ITCRM, compatible con cuentas externas sostenibles. Además, es un parámetro explícito y auditable en `STEADY_STATE_DEFAULTS`: si alguien postula que por Vaca Muerta y minería el TCR de equilibrio bajó a `100` o `105`, se cambia ese parámetro y se compara el escenario de forma transparente."

### Crítica 2: *"Aproximar tasas de variación con logaritmos sirve para Estados Unidos con 2% de inflación, pero en Argentina con saltos del 20% o 30% la aproximación falla."*
- **Respuesta sólida:** "Exacto, y por eso el modelo separa dos capas. En las ecuaciones internas de brechas alrededor del equilibrio, los logaritmos dan linealidad y simetría; pero **en toda la capa de datos y reconstrucción de niveles** (`monthly_bridge.py`, `derive_nominal_fx_path` y `monthly_nowcast.py`), las tasas anualizadas, el compuesto mensual-trimestral y el pasaje de TCR a dólar oficial en pesos (`tcn_ars`) se calculan con **fórmulas compuestas exactas**, nunca con aproximaciones lineales ingenuas."

### Crítica 3: *"¿Por qué tu serie fiscal no muestra el déficit de diciembre por el aguinaldo?"*
- **Respuesta sólida:** "Porque usamos el estándar de bancos centrales: **acumulado móvil de 4 trimestres (LTM 4Q)** sobre el PIB nominal del INDEC Cuadro 8 dividido por 4. Un DSGE trimestral interpreta un salto brusco en un trimestre como un 'shock de política fiscal'. Si le pasáramos la caja cruda sin LTM, el modelo creería todos los años que en diciembre el Gobierno abandonó el ancla fiscal y en enero hizo un ajuste heroico."

---

## 8. Ficha Resumen (Cheat Sheet) — Módulo 0

| Concepto | Idea clave en 1 línea | Dónde vive en `pampa-macrolab` |
| :--- | :--- | :--- |
| **$\ln(x_t)$ en series** | Convierte productos en sumas, estabiliza la escala exponencial y vuelve simétricos los cambios. | `SPEC_TEORICA_AR.md` §1.3 |
| **Base = 100 vs. Equilibrio** | La base es una convención histórica; el equilibrio (`tcr_eq = 116.7`, `tot_eq = 136.8`) es empírico. | `core/catalog.py` (`STEADY_STATE_DEFAULTS`) |
| **Tasa compuesta exacta** | $(1 + \pi_m)^{12} - 1$ y $(1 + \pi_{\text{anual}})^{1/4} - 1$. Nunca $\times 12$ ni $\div 4$ en Argentina. | `data/monthly_bridge.py`, `core/backtest.py` |
| **Brecha / Estado interno** | Todo estado interno $z_t$ es desvío respecto al equilibrio; en equilibrio vale `0`. | `models/m3_tank_3sector.py` (`measurement_matrix`) |
| **Signo de `fisc`** | Interno `+` = impulso expansivo (menos superávit). Observable `+` = superávit (`Z = -1`). | `models/m3_tank_3sector.py` línea 542 |
| **Identidad TCR $\leftrightarrow$ TCN** | $\text{TCN}_t = \text{TCN}_{t-1} \cdot (\text{TCR}_t/\text{TCR}_{t-1}) \cdot (1+\pi_q)/(1+\pi_q^*)$. | `core/backtest.py` (`derive_nominal_fx_path`) |
| **Desagregación mensual** | Suaviza + suma estacionalidad + reconcilia exacto (producto en IPC, media en TCR, suma en RIN). | `core/monthly_nowcast.py` |

---

## 9. Anexo Técnico (Ampliación Opcional para Consulta Posterior)

### ¿Por qué $\Delta \ln(x_t) \approx \frac{x_t - x_{t-1}}{x_{t-1}}$ y cuánto error tiene?
Usando la expansión de Taylor de primer orden de $\ln(1 + g)$ alrededor de $g = 0$ (donde $g = \frac{x_t - x_{t-1}}{x_{t-1}}$ es la tasa de crecimiento exacta):
$$\ln(x_t) - \ln(x_{t-1}) = \ln\!\left(\frac{x_t}{x_{t-1}}\right) = \ln(1 + g) = g - \frac{g^2}{2} + \frac{g^3}{3} - \dots$$
- Si $g = +2\%$ ($0{,}02$): $\ln(1{,}02) = 0{,}0198$ (error despreciable: `0,02 pp`).
- Si $g = +10\%$ ($0{,}10$): $\ln(1{,}10) = 0{,}0953$ (error moderado: `0,47 pp`).
- Si $g = +50\%$ ($0{,}50$): $\ln(1{,}50) = 0{,}4055$ (error grande: `9,45 pp`).

**Regla práctica:** Para variaciones chicas o moderadas (hasta ~10%), $\Delta \ln x$ y el porcentaje común son casi gemelos. Para saltos grandes (como una devaluación discreta o inflación anual argentina), las ecuaciones exactas compuestas son obligatorias al traducir a pesos o tasas observables —que es exactamente lo que hace `PAMPA-MacroLab` en `derive_nominal_fx_path` y `monthly_bridge.py`.
