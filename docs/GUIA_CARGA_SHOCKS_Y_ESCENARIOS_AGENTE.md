# Guía Maestra de Carga de Shocks y Escenarios (Para Usuarios y Agentes IA)

> **Propósito de este documento:** Especificación técnica y económica exacta de **qué significa cada fila de la Matriz de Shocks del Laboratorio Condicionado (`Pestaña 4 → Laboratorio Contrafáctico / Pseudo OOS`)**, en qué unidad se expresa según si la casilla **`¿Condicional?`** está **TILDADA (`True`)** o **DESTILDADA (`False`)**, cómo convertir datos mensuales/anuales de consultoras o presupuesto a valores trimestrales de la tabla, y cómo estructurar **4 escenarios macroeconómicos consistentes** en `TANK_3S`.

---

## 1. Concepto Fundamental: La Columna `¿Condicional?` (`True` vs `False`)

Cada una de las 16 filas de la tabla en el Laboratorio tiene a su izquierda una casilla booleana llamada **`¿Condicional?`**:

1. **✅ `¿Condicional? = TILDADO (True)` $\rightarrow$ MODO OBJETIVO / DATO OBSERVADO:**
   - El número que ingresás **NO es un shock aditivo**: es el **valor final objetivo (o dato observado)** que querés que tenga esa variable en ese trimestre.
   - **Nota sobre el `0.0`:** En la tabla, **`0.0` significa "celda vacía / sin condicionamiento"** (el modelo proyecta ese trimestre libremente). Si algún día necesitás condicionar una variable exactamente al nivel `0` (ej. crecimiento `0%`), poné `0.01` o `-0.01`.
   - **Qué hace el motor internamente:** Antes de inyectar nada, calcula cuánto esperaba el modelo para esa variable dado todo lo que ocurrió antes (**Esperado Actualizado**), obtiene la diferencia (`Objetivo - Esperado`) y la divide por el multiplicador estructural contemporáneo exacto $(Z_{\text{ext}} Q)$ para inyectar la **Sorpresa Neta** que clava la variable en tu objetivo.

2. **❌ `¿Condicional? = DESTILDADO (False)` $\rightarrow$ MODO SHOCK PURO / IMPULSO ADITIVO:**
   - El número que ingresás se suma **encima** de lo que el modelo ya proyectaba por sus ecuaciones internas.
   - *Ejemplo:* Si el modelo proyectaba que el Agro crezca `+6.0%` por los Términos de Intercambio y ponés `eps_agro = 5.0` con **`¿Condicional?` DESTILDADO**, estás inyectando un impulso exógeno adicional de `+5.0 pp` (cosecha récord / Vaca Muerta), llevando el Agro a `~11.0%`. Si en cambio lo pusieras **TILDADO**, le estarías diciendo que el Agro creció solo `5.0%` en total (lo cual implicaría un shock negativo de `-1.0 pp`).

---

## 2. Diccionario Completo de los 16 Canales de la Tabla (Fila por Fila)

Esta tabla es la referencia definitiva para saber qué poner en cada celda en cada modo:

| # | Código (`Canal`) | Nombre en la Tabla | Observable Asociada (`dataset_maestro_ar.csv`) | Si `¿Condicional?` = ✅ **TILDADO (`True`)** *(Qué valor objetivo cargar)* | Si `¿Condicional?` = ❌ **DESTILDADO (`False`)** *(Qué shock aditivo cargar)* | Ejemplo concreto (`5.0` en `2026Q4`) |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`eps_e`** | Devaluación Nominal Oficial ($\Delta e$ %) | `tcr` / `dep_tc` | **Variación `%` trimestral del Dólar Oficial (TCN)** respecto al trimestre anterior (`t-1`). El modelo toma tu suba nominal trimestral, le suma la inflación externa ($\pi^*$, default `+0.70%` trim.) y la deflacta por la inflación trimestral proyectada del propio modelo para calcular cuánto cambia el TCR. | Salto cambiario nominal puro (`%`) que se reparte por pass-through de Calvo-Reinhart (`35%` si $\le 20\%$, hasta `72%` en saltos grandes) entre TCR (`eps_q`), costos (`eps_pi`) y licuación salarial (`eps_w`). | **Tildado:** `5.0` = el dólar oficial promedio del trimestre sube **+5,0% respecto al trimestre anterior** (`~1,64%` mensual).<br>**Destildado:** `5.0` = salto devaluatorio nominal sorpresa de +5%. |
| 2 | **`eps_q`** | Shock TCR real (pp) | `tcr` | **Variación `%` trimestral del Tipo de Cambio Real (ITCRM)** respecto al trimestre anterior (`t-1`). | Impulso directo sobre la brecha del TCR real (`pp` trimestrales). | **Tildado:** `5.0` = el índice TCR real sube (se deprecia en términos reales) **+5,0% respecto al trimestre previo**.<br>**Destildado:** `5.0` = shock de depreciación real exógena de +5 pp. |
| 3 | **`eps_b`** | Shock Brecha Financiera CCL (pp) | `brecha_ccl` | **Nivel promedio de la Brecha CCL vs. Oficial (`%`)** en ese trimestre. | Salto aditivo de la brecha cambiaria en puntos porcentuales (`pp`). | **Tildado:** `5.0` = la brecha CCL promedio del trimestre se ubica en **5,0%** (ej. CCL a `$1.575` con oficial a `$1.500`).<br>**Destildado:** `5.0` = la brecha salta **+5,0 pp** por encima de lo esperado. |
| 4 | **`eps_tot`** | Shock Términos de Intercambio (%) | `tot` | **Nivel del Índice de Términos de Intercambio** (Base `100`, equilibrio `~136.8`, nivel actual 2026 `~144`). *(¡Ojo! Con check tildado se carga el nivel del índice, ej. `142.0`, NO una variación `%`)*. | Variación/impulso porcentual (`%`) sobre la brecha de Términos de Intercambio. | **Tildado:** cargar `144.0` (nivel del índice). *(Cargar `5.0` tildado significaría un colapso del índice de 144 a 5)*!<br>**Destildado:** `5.0` = los precios de exportación vs. importación suben **+5,0%** sobre lo esperado. |
| 5 | **`eps_agro`** | Shock Oferta Agro/Energía/Minería (%) | `pib_agro_min` | **Tasa de crecimiento interanual (`% i.a.`) del VAB Primario** en ese trimestre. | Shock físico/productivo puro en puntos porcentuales (`pp`) sobre el sector primario (sequía, cosecha récord, salto físico de Vaca Muerta), **adicional** al efecto de los ToT. | **Tildado:** `5.0` = el VAB Agro/Minería crece **+5,0% interanual** en total.<br>**Destildado:** `5.0` = impulso exógeno propio del sector de **+5,0 pp** por encima de lo que ya explican los ToT. |
| 6 | **`eps_ind`** | Shock Oferta / Competitividad Industrial (%) | `pib_industria` | **Tasa de crecimiento interanual (`% i.a.`) del VAB Industrial** en ese trimestre. | Shock exógeno puro sobre la industria manufacturera (`pp`), adicional a lo que ya explican TCR, salario real, tasa, EMBI, brecha y tarifas (ej. apertura comercial / desestoqueo). | **Tildado:** `5.0` = la industria crece **+5,0% i.a.** (o `-5.0` = cae `-5,0% i.a.`).<br>**Destildado:** `-5.0` = shock negativo propio de **-5,0 pp** sobre la industria. |
| 7 | **`eps_i`** | Shock Tasa Política Monetaria BCRA (pp) | `tasa_bcra` | **Nivel de la Tasa de Interés Nominal Anual (`% TNA`)** promedio del trimestre (mapeada a BADLAR/TM20/Política en `TANK_3S`). | Desvío aditivo en puntos porcentuales de TNA (`pp`) por encima o por debajo de la Regla de Taylor del BCRA. | **Tildado:** `35.0` = la tasa nominal se fija en **35,0% TNA**.<br>**Destildado:** `5.0` = el BCRA endurece la tasa **+5,0 pp de TNA (500 pb)** por encima de su regla de Taylor. |
| 8 | **`eps_fisc`** | Shock Impulso Fiscal Primario (% PIB) | `fisc_primario` | **Resultado Fiscal Primario en `% del PIB`** con convención **Positivo (`+`) = Superávit Primario**, **Negativo (`-`) = Déficit Primario**. | **Impulso fiscal expansivo** en `% del PIB` con convención inversa: **Positivo (`+`) = Expansión del gasto / Mayor déficit**, **Negativo (`-`) = Ajuste fiscal**. | **Tildado:** `1.5` = superávit primario de **+1,5% del PIB**.<br>**Destildado:** `1.5` = impulso fiscal expansivo (mayor gasto/déficit) de **+1,5% del PIB**. |
| 9 | **`eps_embi`** | Shock Prima Riesgo Soberano EMBI (100 pb) | `embi` | **Nivel del Riesgo País EMBI en puntos básicos (`pb`)** (ej. `550`, `800`, `1200`). El motor lo divide automáticamente por `100`. | Shock aditivo sobre el EMBI expresado en **centenas de puntos básicos (`100 pb`)**. | **Tildado:** cargar `800` o `1100` (en `pb`).<br>**Destildado:** `5.0` = salto exógeno de **+500 pb** en el riesgo país. |
| 10 | **`eps_pi`** | Shock Costos / Puja Inflacionaria Núcleo (pp) | `ipc_total` | **Inflación Trimestral Anualizada (`% anualiz.`) del IPC Total** objetivo en ese trimestre. | Shock aditivo puro de costos/márgenes/puja sobre las Curvas de Phillips núcleo (`pi_nt` y `pi_t`) en **puntos porcentuales anualizados (`pp`)**. | **Tildado:** `25.0` = la inflación trimestral anualizada total se fija en **25,0%** (`~1,88%` mensual).<br>**Destildado:** `5.0` = shock de costos/márgenes que suma **~4,5 pp anualizados** al IPC. |
| 11 | **`eps_reg`** | Shock Tarifas y Precios Regulados (% i.a.) | `ipc_regulados` | **Inflación Trimestral Anualizada (`% anualiz.`) del bloque Regulados/Tarifas** del IPC (que pesa 20% del IPC Total). | Shock aditivo en **puntos porcentuales anualizados (`pp`)** sobre la inflación de tarifas y regulados (`pi_reg`). | **Tildado:** `35.0` = las tarifas reguladas corren a un ritmo del **35,0% anualizado** en ese trimestre (`~2,53%` m/m).<br>**Destildado:** `5.0` = shock tarifario puro de **+5,0 pp anualizados** sobre `ipc_regulados` (impacta `~+1,0 pp` en IPC Total en `t=0` y encarece costos industriales en `t+1`). |
| 12 | **`eps_cost`** | Shock Energía / Tarifas / Petróleo (pp IPC i.a.) | *(Sin observable directa; siempre actúa como shock)* | *(Igual que destildado: no tiene observable directa para condicionar nivel; siempre inyecta el shock compuesto).* | **Shock estanflacionario compuesto de oferta (`pp` sobre IPC anualizado):** inyecta simultáneamente **`+1.0 × valor` en `eps_pi`** y **`-0.18 × valor` en `eps_y`**. | **Tildado o Destildado:** `5.0` = un shock energético/tarifario/petrolero que **suma ~+4,5 pp anualizados a la inflación total** y **resta ~-0,3 pp al PIB** en ese trimestre. |
| 13 | **`eps_res`** | Shock Cuenta Financiera / Reservas (USD MM) | `reservas_netas_var` | **Variación trimestral de Reservas Internacionales Netas (`ΔRIN`) en miles de millones de USD (`USD bn / MM`)**. | Shock exógeno de flujo financiero/reservas en **`USD MM`** (ej. desembolso, salida de capitales, intervención). | **Tildado:** `2.0` = el BCRA acumula **+USD 2.000 millones** de reservas netas en el trimestre.<br>**Destildado:** `-1.5` = salida exógena de **-USD 1.500 millones**. |
| 14 | **`eps_y`** | Shock Demanda Interna Autónoma (%) | `pib_total` | **Tasa de crecimiento interanual (`% i.a.`) del PIB Total** en ese trimestre. *(En `TANK_3S` mueve el bloque de Servicios/No Transables `y_serv` hasta que el PIB Total alcanza el objetivo)*. | Shock autónomo de demanda interna sobre **Servicios / Construcción / Comercio (`y_serv`, 63% del VAB)** en **`pp`**. | **Tildado:** `2.5` = fuerza al PIB Total a crecer **+2,5% i.a.**<br>**Destildado:** `-2.0` = contracción autónoma de **-2,0 pp** en la demanda de servicios/construcción. |
| 15 | **`eps_w`** | Shock Salarial Paritario / Costo Laboral (%) | `salario_real` | **Variación nominal trimestral (`%`) del salario (pauta paritaria del trimestre respecto al trimestre anterior `t-1`)**. El motor la deflacta internamente con la inflación trimestral proyectada del modelo y encadena los últimos 4 trimestres para obtener el salario real `% i.a.`. | Shock aditivo directo sobre la brecha del **Salario Real (`% i.a.`)** en puntos porcentuales (`pp`). | **Tildado:** `5.0` = los salarios nominales (paritarias) suben **+5,0% en el trimestre respecto al trimestre anterior** (`~1,64%` mensual).<br>**Destildado:** `5.0` = el salario real salta **+5,0 pp** por encima de la dinámica endógena. |
| 16 | **`eps_m`** | Shock Oferta Monetaria / Leliqs (%) | `m2_real_var` | *(Sin condicionamiento de nivel; actúa como shock monetario).* | En `HANK_LITE` mueve liquidez en pesos; en `TANK_3S` equivale por forma reducida a **`-0.50 × valor` en `eps_i`** (expansión de liquidez = baja de tasa). | **Destildado:** `5.0` = expansión monetaria equivalente a una baja exógena de `-2,5 pp` en la tasa de interés. |

---

## 3. Respuestas Directas a las Dudas Más Frecuentes

### A. "¿Si cargo `5` en `2026Q4` en `eps_w` (Shock Salarial), qué estoy cargando?"
- **Si `eps_w` tiene `¿Condicional?` ✅ TILDADO (como viene por defecto):**
  Estás cargando que **el salario nominal promedio de `2026Q4` sube un `+5,0%` respecto al trimestre anterior (`2026Q3`)** (es decir, una paritaria nominal de `~1,64%` por mes durante ese trimestre).
  - El modelo toma ese `+5,0%` nominal, lo divide por la inflación trimestral que esté dando la simulación en `2026Q4` (por ejemplo, si la inflación anualizada de `2026Q4` es `25,4%`, la inflación del trimestre es `(1 + 0,254)^0.25 - 1 = +5,82%`), calcula que en ese trimestre el salario real cayó `-0,78%` (`1,05 / 1,0582 - 1`), lo acumula con los 3 trimestres previos (`2026Q1–2026Q3`) y fija el **Salario Real interanual (`% i.a.`)** resultante.
- **Si `eps_w` tiene `¿Condicional?` ❌ DESTILDADO:**
  Estás inyectando un shock positivo de **`+5,0 pp` directamente sobre el Salario Real interanual** por encima de lo que proyectaba el modelo.

### B. "¿Si cargo `5` en la parte de Tarifas (`eps_reg` vs `eps_cost`), qué estoy cargando?"
Tenés dos filas distintas para tarifas/energía y conviene elegir **una sola** según el dato que tengas:
1. **Fila `eps_reg` (`Shock Tarifas y Precios Regulados (% i.a.)`):**
   - **Con `¿Condicional?` ✅ TILDADO:** estás fijando la **tasa anualizada de inflación de Regulados (`ipc_regulados`)** de ese trimestre. *(Ojo: si ponés `5.0` tildado cuando la inflación general es `25%`, le estás diciendo que hubo un congelamiento tarifario donde las tarifas subieron solo `5%` anualizado, es decir `~0,4%` mensual. Si querés decir que las tarifas suben `3%` por mes en el trimestre, tenés que cargar `((1.03)^12 - 1)*100 = 42.6`)*.
   - **Con `¿Condicional?` ❌ DESTILDADO:** estás sumando **`+5,0 pp` anualizados** encima de la inflación de regulados que el modelo ya proyectaba (`~21%`), llevándola a `~26%` anualizado (lo que suma `~+1,0 pp` al IPC Total porque Regulados pesa 20% de la canasta, y en el trimestre siguiente resta actividad industrial por costo energético).
2. **Fila `eps_cost` (`Shock Energía / Tarifas / Petróleo (pp IPC i.a.)`, siempre DESTILDADO):**
   - Si ponés `5.0` acá, le estás pegando **directamente al IPC Total anualizado** (`~+4,5 pp` sobre la inflación general) y al mismo tiempo restándole actividad por shock de oferta (`-0.18 × 5.0 = -0.9 pp` de impulso IS). Es el atajo ideal cuando pensás *"el reacomodamiento tarifario/energético le va a agregar X puntos a la inflación anualizada del trimestre"*.

### C. "¿Qué pasa si pongo `5` en `eps_tot`, `eps_embi` o `eps_i` con `¿Condicional?` TILDADO?"
- **¡Mucho cuidado con las escalas en modo TILDADO!**
  - En **`eps_tot` tildado** va el **Índice de Términos de Intercambio** (que hoy está en **`~144`**). Si un agente busca "los términos de intercambio suben 5%" y escribe `5.0` con el check tildado, el modelo interpreta que el índice cayó de `144` a `5` (un colapso del 96%).
    - *Regla para el Agente:* si quiere aplicar una variación porcentual (`+5%` o `-8%` en ToT), debe **DESTILDAR `¿Condicional?` en `eps_tot`** y poner `5.0` o `-8.0`; o bien dejarlo tildado y poner el nivel del índice (`143.91 × 1.05 = 151.1`).
  - En **`eps_embi` tildado** va el nivel en **puntos básicos (`pb`)**, por ejemplo **`750`** o **`1200`** (no `+50`).
  - En **`eps_i` tildado** va el nivel de la tasa en **`% TNA`**, por ejemplo **`28.0`** o **`40.0`**.

---

## 4. Fórmulas Rápidas de Conversión para el Agente IA

Cuando el Agente recopile pronósticos del REM-BCRA, Presupuesto Nacional, FMI o informes de consultoras (que suelen venir en `% mensual` o `% punta a punta anual`), debe transformarlos a las celdas trimestrales (`2026Q4`, `2027Q1`, `2027Q2`, `2027Q3`, `2027Q4`) con estas 4 fórmulas exactas:

1. **De tasa mensual ($r_m$ en `% m/m`) a Variación Trimestral (`% trim.`) para `eps_e` (tildado) y `eps_w` (tildado):**
   $$\text{Valor a cargar} = \left[\left(1 + \frac{r_m}{100}\right)^3 - 1\right] \times 100$$
   - *Ejemplos rápidos:*
     - `1,0% m/m` $\rightarrow$ **`3.03`**
     - `1,5% m/m` $\rightarrow$ **`4.57`**
     - `2,0% m/m` $\rightarrow$ **`6.12`**
     - `2,5% m/m` $\rightarrow$ **`7.69`**
     - `3,0% m/m` $\rightarrow$ **`9.27`**
     - `4,0% m/m` $\rightarrow$ **`12.49`**

2. **De variación anual punta a punta ($R_{\text{anual}}$ en `%` en los 4 trimestres de 2027) a 4 trimestres iguales para `eps_e` o `eps_w`:**
   $$\text{Valor trimestral uniforme} = \left[\left(1 + \frac{R_{\text{anual}}}{100}\right)^{1/4} - 1\right] \times 100$$
   - *Ejemplo:* Si el Presupuesto dice que el dólar oficial sube `+25,7%` a lo largo de 2027, el promedio compuesto por trimestre es `(1.257^0.25 - 1)*100 =` **`5.88`** por trimestre.

3. **De tasa mensual ($r_m$ en `% m/m`) a Tasa Trimestral Anualizada (`% anualiz.`) para `eps_pi` (tildado) o `eps_reg` (tildado):**
   $$\text{Valor a cargar} = \left[\left(1 + \frac{r_m}{100}\right)^{12} - 1\right] \times 100$$
   - *Ejemplos rápidos:*
     - `1,5% m/m` $\rightarrow$ **`19.56`**
     - `2,0% m/m` $\rightarrow$ **`26.82`**
     - `2,5% m/m` $\rightarrow$ **`34.49`**
     - `3,0% m/m` $\rightarrow$ **`42.58`**

4. **Punto de partida (`2026Q3`, último dato observado en `dataset_maestro_ar.csv`) y Baseline sin shocks (`2026Q4–2027Q4`):**
   - **Dato observado `2026Q3`:** `pib_total = -1.62%`, `pib_agro_min = +5.57%`, `pib_industria = -3.54%`, `pib_no_transable = -3.65%`, `ipc_total = 25.37%` (`1.90% m/m`), `ipc_regulados = 22.14%`, `tcr = 102.96`, `brecha_ccl = 5.67%`, `tasa_bcra = 22.17% TNA`, `embi = 477 pb`, `fisc_primario = +1.31% PIB`, `tot = 143.91`, `salario_real = -4.69% i.a.`, `reservas_netas_var = +2.15 USD bn`, `rin_stock_bn = 7.78 USD bn`, `deuda_pib = 69.84% PIB`.
   - **Proyección Base Incondicional de `TANK_3S` (`2026Q4 → 2027Q4` si dejás toda la tabla en `0.0`):**
     - `pib_total`: `-0.15% (26Q4) → +0.69% (27Q1) → +1.22% (27Q2) → +1.54% (27Q3) → +1.72% (27Q4)` (promedio 2027: **`+1.29%`**).
     - `ipc_total`: **`~26.3%` anualizado** (`~1.97% m/m`).
     - `tcr`: **`~103.5`** | `brecha_ccl`: **`~7.0%`** | `tasa_bcra`: **`~26.5% TNA`** | `embi`: **`~500 pb`** | `reservas_netas_var`: **`~+2.5 USD bn/trim.`**

---

## 5. Plantilla de Diseño para el Agente IA: Cómo Armar 4 Escenarios (`2026Q4–2027Q4`)

### Regla de Oro de Consistencia Macro (No Sobre-Condicionar)
Para que el modelo DSGE (`TANK_3S`) haga su trabajo y devuelva proyecciones internamente consistentes:
- **NO condiciones al mismo tiempo las causas y las consecuencias.**
- **Qué SÍ debe cargar el Agente (las palancas exógenas y de política):**
  1. **`eps_e`** (✅ Tildado): pauta de devaluación nominal trimestral del dólar oficial (`% trim.`).
  2. **`eps_b`** (✅ Tildado): nivel de brecha cambiaria CCL (`%`).
  3. **`eps_embi`** (✅ Tildado): nivel de riesgo país EMBI (`pb`).
  4. **`eps_i`** (✅ Tildado, o dejar en `0` si se quiere que actúe la Regla de Taylor automática del BCRA): tasa nominal `% TNA`.
  5. **`eps_tot`** (❌ **Destildado** para poner variación `%` de precios internacionales, o ✅ **Tildado** poniendo el índice en torno a `144`).
  6. **`eps_w`** (✅ Tildado): pauta paritaria nominal trimestral (`% trim.`).
  7. **`eps_reg`** (✅ Tildado en `% anualiz.`) **o** **`eps_cost`** (❌ Destildado en `pp` aditivos sobre IPC): sendero de tarifas y precios regulados.
  8. **`eps_fisc`** (✅ Tildado en `% PIB` de superávit primario, o dejar en `0` si se mantiene el superávit de equilibrio de `~+1.3% PIB`).
  9. **Shocks físicos sectoriales opcionales (siempre ❌ DESTILDADOS):** **`eps_agro`** (solo si se asume sequía ej. `-6.0` o boom físico de Vaca Muerta/cosecha ej. `+4.0`) y **`eps_ind`** (solo si se asume un shock extra de apertura importadora ej. `-2.0`).
- **Qué debe dejar en `0.0` (100% LIBRE) para que lo calcule `TANK_3S`:**
  - **`eps_pi`** (`ipc_total`, `ipc_nucleo`, `ipc_bienes`, `ipc_servicios` salen endógenamente).
  - **`eps_y`** (`pib_total` y `pib_no_transable` salen endógenamente).
  - **`eps_ind`** y **`eps_agro`** (salvo que se inyecte un shock físico destildado).
  - **`eps_res`** (salvo que se quiera forzar un shock exógeno de cuenta financiera/desembolso con `¿Condicional?` destildado).

---

### Estructura Recomendada para los 4 Escenarios (`H = 5`: `2026Q4` a `2027Q4`)

El Agente puede construir las 4 tablas usando esta grilla de referencia:

1. **Escenario 1 — Optimista / Desinflación + Boom Energético-Exportador:**
   - **Narrativa:** Compresión rápida del riesgo país (`embi` baja a `380–350 pb`), brecha CCL mínima (`3%–4%`), términos de intercambio favorables (`eps_tot` destildado `+4%` a `+6%`), shock físico positivo de Vaca Muerta/agro (`eps_agro` destildado `+3.0 pp`), crawling peg desacelerando de `4.5%` a `3.2%` trimestral (`eps_e` tildado), paritarias nominales acompañando más1 punto real (`eps_w` tildado), tasa BCRA bajando a `18%–20% TNA`.
2. **Escenario 2 — Base / Estabilización Gradual (Central):**
   - **Narrativa:** Dólar oficial acompañando la inflación (`eps_e` tildado `~5.0%–6.0%` trim., ITCRM estable en `~102–103`), brecha CCL en `~7%`, EMBI en `~480–500 pb`, reacomodamiento moderado de tarifas en el 1er semestre (`eps_cost` destildado `+3.5` en `2027Q1` y `+2.7` en `2027Q2`), paritarias nominales levemente contenidas (`eps_w` tildado `~5.2%–6.0%` trim.).
3. **Escenario 3 — Adverso Moderado / Tensión Pre-Electoral (Estanflación Acotada):**
   - **Narrativa:** Ruido político electoral en 2027 lleva el EMBI a `1050–1350 pb` (`eps_embi` tildado) y la brecha CCL a `16%–25%` (`eps_b` tildado); el BCRA defiende con tasa en `36%–42% TNA` (`eps_i` tildado) y acelera el crawling/deslizamiento del dólar oficial (`eps_e` tildado `8.5% → 13.5% → 10.5%` trim.); tarifas/costos suman presión (`eps_cost` destildado `+4.5` y `+4.0` en Q1–Q2) y las paritarias corren de atrás (`eps_w` tildado `6.0%–7.0%` trim.).
4. **Escenario 4 — Estrés Externo + Salto Discreto (Shock Internacional / Sequía):**
   - **Narrativa:** Caída de precios internacionales de commodities (`eps_tot` destildado `-8%` a `-10%`) combinada con shock climático adverso (`eps_agro` destildado `-5.0 pp`), salto del EMBI a `1500+ pb`, salto discreto del dólar oficial en `2027Q1–Q2` (`eps_e` tildado `18%–22%` trimestral) con brecha en `35%`, seguido de ajuste fiscal/monetario defensivo.

---

### Formato JSON Exacto por si el Agente genera archivos `.json` importables

Si el Agente además de darte la tabla quiere entregarte un archivo `.json` para subir directamente en **`📂 Cargar / Restaurar Experimento o Calibración (.json)`**, solo necesita respetar estas claves en el JSON (los pasos `"0"`, `"1"`, `"2"`, `"3"`, `"4"` corresponden a `2026Q4`, `2027Q1`, `2027Q2`, `2027Q3`, `2027Q4` cuando `cutoff_quarter = "2026Q3"` y `horizon = 5`):

```json
{
  "version": "3.4",
  "tab": "Laboratorio OOS",
  "environment": {
    "cutoff_quarter": "2026Q3",
    "memory_start": "2024Q1",
    "horizon": 5,
    "active_scenario": "piloto_automatico",
    "conditional_channels": [
      "eps_e",
      "eps_b",
      "eps_i",
      "eps_embi",
      "eps_w"
    ]
  },
  "custom_shocks": {
    "0": { "eps_e": 4.5, "eps_b": 7.0, "eps_embi": 500.0, "eps_w": 5.2 },
    "1": { "eps_e": 5.4, "eps_b": 7.5, "eps_embi": 490.0, "eps_w": 5.8, "eps_cost": 3.5 },
    "2": { "eps_e": 7.8, "eps_b": 7.7, "eps_embi": 480.0, "eps_w": 6.2, "eps_cost": 2.68 },
    "3": { "eps_e": 5.8, "eps_b": 7.2, "eps_embi": 470.0, "eps_w": 5.5 },
    "4": { "eps_e": 5.5, "eps_b": 6.8, "eps_embi": 460.0, "eps_w": 5.3 }
  }
}
```
*(Cualquier canal listado en `"conditional_channels"` entra con la casilla `¿Condicional?` ✅ TILDADA; cualquier canal que NO esté en esa lista —como `"eps_cost"`, `"eps_tot"`, `"eps_agro"` o `"eps_ind"` cuando se usan como impulsos puros— entra con la casilla ❌ DESTILDADA).*

### Nota Operativa para Escenarios `2026Q4–2027Q4` sin Cepo (`fae_open_regime = 1.0`)
- En `TANK_3S`, para cualquier escenario post-cepo (`2025Q2–2027`), importar en la Pestaña 3 (Sandbox) el archivo **`workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`** (que activa `fae_open_regime = 1.0`, `eta_fae_embi = 0.80`, `eta_fae_q = 0.11`, `eta_fae_r = 0.035`, `eta_q_embi = 0.40`, `eta_q_r = 0.02`, `eta_q_rin = 0.02`, `alpha_q = -0.05`, `eta_ind_q = 0.22`).
- Con este régimen activo, **NO inyectar salidas de atesoramiento a mano en `eps_res`**: el drenaje de divisas ante saltos de `eps_embi` o atraso cambiario ocurre **endógenamente** en la Ec. 5 y se propaga al stock `rin_stock_bn` (Ec. 19). Utilizar `eps_res` exclusivamente para eventos financieros discretos y exógenos (ej. desembolsos FMI/organismos, colocaciones de deuda o pagos puntuales de capital).
- **Dólar exógeno vs. 100% endógeno:** si querés fijar la trayectoria nominal del dólar a priori, mantené `"eps_e"` en `conditional_channels` y cargá la devaluación trimestral (%) (ej. `escenario_5_pesimista_desanclado_2018_19.json`). Si preferís que el modelo determine **endógenamente el TCR y el TCN Oficial en pesos (`tcn_ars`)**, simplemente omití `"eps_e"` (ej. `escenario_5b_pesimista_desanclado_tc_endogeno.json` y sus paquetes de política `escenario_5b_pol1/2/3_*.json` en `workspace_dsge_ar/escenarios_2027/`).

