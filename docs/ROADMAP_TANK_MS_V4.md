# Plan de Trabajo y Hoja de Ruta — Validación y Escalamiento `TANK_MS` (`v3.5 → v4.0`)

Este documento registra el plan de trabajo futuro para:
1. Cerrar las brechas de validación científica identificadas en la auditoría de literatura (`TANK_MS_gap_analysis_for_agent.md`) sobre el modelo actual (`v3.5`).
2. Escalar estructuralmente **`TANK_MS`** hacia una versión **`v4.0`** con mayor desagregación microfundamentada (consumo HtM/Ricardiano, inversión, 3 sectores VAB, dolarización parcial y deuda pública/externa).

---

## 1. Línea Base Actual (`PAMPA-MacroLab v3.5`)

* **Modelo por defecto (`TANK_MS`):** semi-estructural multisectorial (`N=13, M=12, K=11`), desdoblando el VAB en `y_dom` (78% resto doméstico) e `y_prim` (22% agro/energía/minería), con canal de competitividad rezagado (`t-1`) separado de la hoja de balance (`t=0`).
* **Modelo extendido ya implementado en producción (`TANK_3S`, [`models/m3_tank_3sector.py`](../models/m3_tank_3sector.py) — `N=20, M=19, K=14`):** materializa los bloques **3.2 y 3.4** de esta hoja de ruta sin alterar `TANK_MS`:
  * **3 Sectores Productivos VAB:** Servicios Puros (`y_serv`, 63% VAB, con arrastre manufacturero B2B y sensibilidad salarial HtM), Industria Manufacturera (`y_ind`, 15% VAB, observable vía `pib_industria` + puente OLS `ipi_manufacturero` $r=0.9958$) y Primario Exportador (`y_prim`, 22% VAB).
  * **5 Bloques de Inflación Observables en Kalman:** `ipc_total` ($\pi$), `ipc_nucleo` ($\pi_{\text{core}}$), `ipc_regulados` ($\pi_{\text{reg}}$), `ipc_bienes` ($\pi_t$ Transable) e `ipc_servicios` ($\pi_{nt}$ No Transable).
  * **Cierre Stock-Flujo de Solvencia y Liquidez:** ecuaciones dinámicas para Deuda Pública Bruta / PIB (`d_pib` $\leftrightarrow$ `deuda_pib`, shock `eps_d`) y Stock de Reservas Netas (`rin_stock` $\leftrightarrow$ `rin_stock_bn`) con retroalimentación a EMBI y UIP, más ancla real neutral calibrada a BADLAR.
* **Validación Rolling-Window OOS + Diebold-Mariano ([`core/oos_validation.py`](../core/oos_validation.py)):** implementada en Pestaña 5 con ventana expansiva ($h \in \{1,2,4,8\}$) y test Diebold-Mariano con corrección Harvey-Leybourne-Newbold (1997).
* **Tests actuales:** **28/28 tests pasando** en [`tests/test_macrolab_v3.py`](../tests/test_macrolab_v3.py), documentados junto con [TESTS_VALIDACION_TANK_MS.md](TESTS_VALIDACION_TANK_MS.md) y [DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md](DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md).

---

## 2. Fase A — Batería de Validación Científica (`v3.5`, sin cambiar ecuaciones)

Antes de agregar nuevas ecuaciones, se implementará un módulo de auditoría científica (`scripts/validate_tank_ms.py` o pestaña dedicada) organizado en tres bloques:

### Bloque A1 — Determinación, Identificación y Diagnóstico Bayesiano (P0)
* **#2 Determinación frente a $\lambda$ (`lambda_htm`):** barrido de $\lambda \in [0, 0.75]$ bajo la regla monetaria vigente (`phi_pi`, `rho_i`) para reportar el umbral exacto donde aparece indeterminación o inversión de la demanda agregada (Bilbiie 2008; Elhamzaoui et al. 2026) y medir el margen de seguridad del $\lambda$ calibrado.
* **#4 Sensibilidad de IRFs a $\lambda$:** re-correr los 3 stress-tests en una grilla $\lambda \in \{0.0, 0.20, 0.35, 0.47, 0.55\}$ verificando robustez de signos y formas.
* **#3 Identificación paramétrica local / global:** análisis de rango del jacobiano de momentos / sensibilidad tipo Iskrev (2010) y Ratto-Iskrev para detectar parámetros débilmente identificados.
* **#6 Prior vs. Posterior:** gráfico superpuesto en Pestaña 8 marcando qué parámetros quedaron no informados por la muestra (`posterior ≈ prior`).
* **#10 FEVD teórico:** descomposición de varianza del error de pronóstico a horizontes $h \in \{1, 4, 8, 16\}$ trimestres para verificar que ningún shock domine implausiblemente todo el ciclo.
* **#7 MCMC multi-cadena:** sumar estadístico de Gelman-Rubin ($\hat{R} < 1.05$) con $\ge 2$ cadenas independientes al diagnóstico Geweke actual.

### Bloque A2 — Momentos del Ciclo y Bloque Externo SOE (P0)
* **#9 y #21 Momentos no condicionados (`Sigma_z`) vs. Datos:** comparar desviaciones estándar absolutas/relativas al PIB, autocorrelaciones de orden 1–4 y correlaciones contemporáneas con el PIB (modelo teórico vs. datos observados) sobre las 12 observables de `TANK_MS`.
* **#19 Prima de riesgo país (`embi`):** verificar contraciclicidad ($\text{corr}(\text{embi}, y) < 0$) y correlación con flujo de reservas.
* **#22 TCR, Pass-Through y UIP:** contrastar el pass-through acumulado del modelo a 1, 4 y 8 trimestres contra estimaciones empíricas locales.
* **#23 Estacionariedad externa / No-Ponzi:** verificar convergencia asintótica de `res_var` y deuda externa neta en simulaciones largas.
* **#29 Participaciones sectoriales:** contrastar `0.78 / 0.22` contra Cuentas Nacionales INDEC y documentar explícitamente la equivalencia *Resto Doméstico vs. Primario Exportador*.

### Bloque A3 — Contrastes Empíricos y Saneamiento de Umbrales (P1/P2)
* **#11 Contraste IRF vs. SVAR empírico:** estimar un SVAR/BVAR trimestral para Argentina (tasa, TCR, inflación, PIB) y superponer sus IRFs con las de `TANK_MS`.
* **#13 Comparación formal RANK vs. TANK:** evaluar Bayes Factor (`Laplace MDD` + *Modified Harmonic Mean* de Geweke) entre $\lambda = 0$ (RANK) y $\lambda > 0$ (TANK).
* **#33 Estabilidad por submuestras:** comparar ajuste y parámetros entre regímenes (`2020–2023` vs. `2024–2026`).
* **Etiquetado de umbrales (`†`):** distinguir formalmente en documentación los umbrales convencionales del proyecto (`rho < 0.85`, `Theil U < 0.50`) de los derivados de literatura.

---

## 3. Fase B — Escalamiento Estructural (`TANK_MS v4.0`)

Expansión ambiciosa de ecuaciones para dotar al modelo de microfundación completa y habilitar los tests avanzados del corpus:

### 3.1. Desagregación de la Demanda Interna (Consumo HtM/Ricardiano + Inversión)
* **Separar `y_dom` en:**
  * `c_htm`: consumo *Hand-to-Mouth* (atado 1:1 a masa salarial real + transferencias fiscales netas).
  * `c_ric`: consumo Ricardiano (ecuación de Euler intertemporal con hábitos de consumo y tasa real ex-ante).
  * `inv`: inversión privada (función de $q$ de Tobin / costo de uso del capital, tasa real y riesgo país `embi`, con costos de ajuste).
* **Beneficio:** habilita testear directamente *crowding-in* fiscal en consumo privado (`#35`), volatilidad relativa $\sigma(c)/\sigma(y)$ y $\sigma(I)/\sigma(y)$ (`#9`), y canal de ingreso real sobre consumo restringido (`#26`).

### 3.2. Apertura en 3 Sectores Productivos (VAB Real INDEC)
* **Reemplazar el esquema `y_dom / y_prim` (78/22) por 3 bloques explícitos:**
  1. **Transable Primario / Energía / Minería (`y_prim`, ~22% VAB):** tomador de precios internacionales (`tot_ext`), clima/oferta (`eps_agro`) y TCR.
  2. **Transable Industrial / Manufacturero (`y_ind`, ~15% VAB):** compite con importaciones; sensible al nivel de TCR real, apertura comercial y costo salarial/energético.
  3. **No Transable Servicios / Comercio / Construcción (`y_serv`, ~63% VAB):** intensivo en trabajo y demanda `c_htm + c_ric`.
* **Beneficio:** permite **Curvas de Phillips sectoriales con rigidez Calvo y pass-through diferenciados** (`#28`), elasticidad de sustitución T/NT explícita (`#30`) y calibración exacta contra Cuentas Nacionales (`#29`).

### 3.3. Dolarización Parcial, Fricciones Financieras y Regímenes Cambiarios (`#24`, `#25`)
* Incorporar un bloque de **portafolio bimonetario / dolarización parcial** (demanda de pesos vs. activos en USD) y **hoja de balance con pasivos dolarizados** (tipo Céspedes-Chang-Velasco / Castillo-Montoro-Tuesta).
* Parametrizar explícitamente el **régimen cambiario** (control de cambios / brecha `brecha_ccl` vs. flotación administrada unificada) para evitar rupturas estructurales al cambiar de régimen histórico.

### 3.4. Bloque Fiscal Intertemporal y Deuda Pública (`#23`, `#30`)
* Incorporar ley de movimiento explícita para el stock de **deuda pública (pesos + moneda extranjera)** y **reservas internacionales netas (RIN)**, con regla fiscal de estabilización de deuda y prima endógena de riesgo país (`embi` respondiendo a deuda/PIB y RIN).

---

## 4. Criterios de Promoción a Producción (`v4.0`)

Ninguna expansión de `v4.0` reemplazará a `TANK_MS v3.5` como modelo por defecto hasta cumplir simultáneamente:
1. Aprobación de todos los **P0 de Fase A** (`#2`, `#3`, `#4`, `#6`, `#9`, `#10`, `#19`–`#23`, `#28`, `#29`).
2. `3/3` stress-tests canónicos (más verificación de *crowding-in* en `c_htm`) con `rho(P) < 0.85`.
3. Igualar o superar las métricas OOS de referencia de `v3.5` (`Theil U1 <= 0.135`, `Theil U2 <= 0.67`, `RMSE PIB <= 0.80`) en el Laboratorio Condicional.
