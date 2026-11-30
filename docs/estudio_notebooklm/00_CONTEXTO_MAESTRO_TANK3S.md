# Contexto Maestro: PAMPA-MacroLab y Modelo `TANK_3S` (Guía de Referencia para NotebookLM)

> **Cómo usar este archivo en NotebookLM:** Subilo como documento fuente permanente junto con los archivos de cada módulo (`01_MODULO_0_...` a `08_MODULO_7_...`). Funciona como el "diccionario arquitectónico" de `TANK_3S` para que puedas preguntarle al cuaderno qué significa cualquier variable, parámetro, shock o equilibrio del repositorio sin perder el contexto argentino.

---

## 1. ¿Qué es `TANK_3S` en lenguaje llano?

`TANK_3S` (*Two-Agent New Keynesian — 3 Sectores*) es el modelo macroeconómico central de `PAMPA-MacroLab` (archivo `models/m3_tank_3sector.py`). Está diseñado específicamente para la estructura productiva y financiera de Argentina.

Sus cuatro pilares estructurales son:
1. **Dos tipos de hogares (TANK):**
   - **Hogares *Hand-to-Mouth* ($\lambda \in [0.35, 0.55]$):** viven al día; consumen todo su ingreso laboral corriente. Por eso, si una devaluación licúa el salario real, el consumo cae rápido (*efecto Díaz-Alejandro*).
   - **Hogares Ricardianos ($1-\lambda$):** acceden al sistema financiero, suavizan consumo en el tiempo y arbitran entre tasa en pesos y dólar.
2. **Tres sectores productivos (suma = 100% del VAB):**
   - **Servicios / No Transable puro (`y_serv`, 63% del VAB):** depende del salario real, la tasa real, la política fiscal y el efecto hoja de balance.
   - **Industria Manufacturera (`y_ind`, 15% del VAB):** compite con importaciones; es muy sensible al Tipo de Cambio Real rezagado (atraso cambiario = más importaciones y menos producción local), a la demanda doméstica y al costo del capital de trabajo.
   - **Sector Primario Exportador — Agro, Energía y Minería (`y_prim`, 22% del VAB):** tomador de precios internacionales; depende de Términos de Intercambio (`tot`), TCR rezagado y oferta climática/Vaca Muerta (`eps_agro`), y es casi insensible a la tasa de interés local.
3. **Cinco bloques de inflación observables:**
   - **Total (`ipc_total`)**, **Núcleo (`ipc_nucleo`)**, **Regulados/Tarifas (`ipc_regulados`)**, **Bienes Transables (`ipc_bienes`, alto *pass-through* cambiario)** y **Servicios No Transables (`ipc_servicios`, alta inercia e indexación paritaria)**.
4. **Cierre externo y Stock-Flujo adaptado a Argentina:**
   - Elasticidad ingreso de importaciones alta ($\varepsilon_{M,Y} \approx 2.15 > 1.8$): cuando el PIB crece, las importaciones crecen más del doble de rápido.
   - Switch de régimen cambiario (`fae_open_regime` $\in \{0, 1\}$): diferencia el comportamiento de la cuenta financiera (Formación de Activos Externos del Sector Privado No Financiero, FAE SPNF) y del tipo de cambio real (UIP) **con cepo** (`0.0`) vs. **sin cepo** (`1.0`).
   - Cierre stock-flujo explícito de **Reservas Internacionales Netas (`rin_stock`)** y **Deuda Pública Bruta / PIB (`d_pib`)**.

---

## 2. Mapa de Dimensiones de `TANK_3S`

El modelo trabaja con **21 estados internos** (siempre expresados como **desvíos/brechas** respecto al equilibrio), **20 variables observables** (en sus unidades reales de INDEC/BCRA) y **14 shocks estructurales**.

### 2.1 Equilibrios de Largo Plazo (`STEADY_STATE_DEFAULTS`)
*Fuente: `SPEC_TEORICA_AR.md` y `core/catalog.py`.*

| Clave interna | Significado económico | Valor base | Criterio de calibración |
| :--- | :--- | :---: | :--- |
| `pib_pot_growth` | Crecimiento potencial del PIB total | **2.2% i.a.** | Media histórica (`0.22*3.6 + 0.78*1.8 ≈ 2.2%`) |
| `pib_prim_pot` | Crecimiento potencial Primario (22% VAB) | **3.6% i.a.** | Tendencia agro-energía-minería |
| `pib_dom_pot` | Crecimiento potencial No Primario (78% VAB) | **1.8% i.a.** | Tendencia servicios + industria |
| `pi_meta` | Meta de inflación de mediano plazo | **14.0% anual.** | Ancla nominal de mediano plazo |
| `pi_reg_eq` | Inflación de tarifas y regulados en equilibrio | **15.0% anual.** | Convergencia tarifaria de mediano plazo |
| `tcr_eq` | Tipo de Cambio Real de equilibrio (ITCRM) | **116.7** | Mediana muestral post-`2016Q1` (no es 100) |
| `tot_eq` | Términos de Intercambio de equilibrio (Base 2004=100) | **136.8** | Media post-`2016Q1` (cambio estructural agro-energético) |
| `brecha_eq` | Brecha cambiaria CCL de equilibrio | **5.0 pp** | Prima financiera normalizada |
| `r_neutral` | Tasa de interés real neutral (política) | **4.5% anual** | En BADLAR se ajusta a ~1.5% real neutral |
| `embi_eq` | Riesgo país soberano de equilibrio | **550 pb** | Acceso normalizado a mercados emergentes |
| `superavit_eq` | Resultado fiscal primario de consolidación | **+1.35% PIB** | Ancla de solvencia (LTM 4Q) |
| `salario_real_eq` | Crecimiento del salario real en equilibrio | **+2.0% i.a.** | Productividad tendencial |
| `reservas_var_eq` | Acumulación trimestral de RIN en equilibrio | **+1.2 USD MM/trim** | Acumulación genuina prudencial |
| `rin_stock_eq` | Stock de RIN de equilibrio (`RIN_Neta_Tesoro`) | **8.0 USD MM** | Nivel objetivo de referencia |
| `deuda_pib_eq` | Deuda pública bruta / PIB de equilibrio | **70.0% PIB** | Nivel de referencia de mediano plazo |

---

### 2.2 Las 20 Variables Observables y cómo se conectan con los Estados Internos

| # | Observable (`dataset_maestro_ar.csv`) | Unidad real | Estado interno principal | Regla de traducción (`Y = D + Z·z`) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `pib_total` | % i.a. | `y_serv`, `y_ind`, `y_prim` | `2.2 + 0.63*y_serv + 0.15*y_ind + 0.22*y_prim` |
| 2 | `salario_real` | % i.a. | `w_real` | `2.0 + w_real` |
| 3 | `brecha_ccl` | pp | `brecha` | `5.0 + brecha` |
| 4 | `ipc_total` | % anualiz. | `pi` | `14.0 + pi` |
| 5 | `tcr` | Índice ITCRM | `q_gap` | `116.7 + (116.7/100)*q_gap` |
| 6 | `reservas_netas_var` | USD MM/trim | `res_var` | `1.2 + res_var` |
| 7 | `tasa_bcra` (BADLAR) | % TNA | `i_nom` | `(r_neutral_badlar + pi_meta) + i_nom` |
| 8 | `embi` | puntos básicos | `embi` | `550 + 100*embi` *(1 unidad interna = 100 pb)* |
| 9 | `fisc_primario` | % PIB (LTM 4Q) | `fisc` | `1.35 - fisc` *(signo invertido: +`fisc` = más déficit)* |
| 10 | `tot` | Índice 2004=100 | `tot_ext` | `136.8 + (136.8/100)*tot_ext` |
| 11 | `pib_agro_min` | % i.a. | `y_prim` | `3.6 + y_prim` |
| 12 | `pib_no_transable` | % i.a. | `y_serv`, `y_ind` | `1.8 + (63/78)*y_serv + (15/78)*y_ind` |
| 13 | `pib_industria` | % i.a. | `y_ind` | `1.8 + y_ind` |
| 14 | `ipc_nucleo` | % anualiz. | `pi_core` | `14.0 + pi_core` |
| 15 | `ipc_regulados` | % anualiz. | `pi_reg` | `15.0 + pi_reg` |
| 16 | `ipc_bienes` | % anualiz. | `pi_t` | `pi_bienes_eq + pi_t` |
| 17 | `ipc_servicios` | % anualiz. | `pi_nt` | `pi_servicios_eq + pi_nt` |
| 18 | `rin_stock_bn` | USD MM | `rin_stock` | `8.0 + rin_stock` |
| 19 | `deuda_pib` | % PIB LTM | `d_pib` | `70.0 + d_pib` |
| 20 | `dep_tc` | % anualiz. | `e_dot` | `14.0 + e_dot` |

---

### 2.3 Los 14 Shocks Estructurales de `TANK_3S`

| Shock | Qué representa en criollo |
| :--- | :--- |
| `eps_y` | Sorpresa de demanda interna en Servicios / consumo urbano |
| `eps_w` | Sorpresa salarial / paritaria por encima o debajo de la regla |
| `eps_b` | Sorpresa financiera en la brecha CCL |
| `eps_pi` | Sorpresa de costos / puja inflacionaria núcleo |
| `eps_q` | Sorpresa cambiaria / devaluación o atraso del dólar oficial |
| `eps_res` | Sorpresa en cuenta financiera / reservas (ej. blanqueo, FMI, fuga exógena) |
| `eps_i` | Sorpresa de política monetaria (BCRA sube/baja tasa fuera de la regla) |
| `eps_embi` | Sorpresa de riesgo soberano (en unidades de 100 pb) |
| `eps_fisc` | Sorpresa de impulso fiscal primario (+ = más déficit / menos superávit) |
| `eps_tot` | Sorpresa en Términos de Intercambio (precios internacionales soja/energía) |
| `eps_agro` | Sorpresa de oferta primaria (sequía, cosecha récord, Vaca Muerta) |
| `eps_ind` | Sorpresa de oferta o competitividad industrial |
| `eps_reg` | Sorpresa en tarifas y precios regulados |
| `eps_d` | Sorpresa de deuda pública / valuación soberana (% PIB) |

---

## 3. Mapa de Archivos Clave del Repositorio

| Archivo | Rol en `PAMPA-MacroLab` |
| :--- | :--- |
| `SPEC_TEORICA_AR.md` | Ecuaciones teóricas, identidades contables y calibración general |
| `models/m3_tank_3sector.py` | Definición exacta de `TANK_3S` (21 estados, 20 observables, 14 shocks) |
| `core/catalog.py` | Valores por defecto, rangos y priors bayesianos de todos los parámetros |
| `core/solver.py` | Resuelve el DSGE (descomposición QZ, Blanchard-Kahn, matrices $P$ y $Q$) |
| `core/kalman.py` | Filtro de Kalman, verosimilitud y descomposición histórica |
| `core/backtest.py` | Backtesting OOS, proyecciones condicionadas, `derive_nominal_fx_path`, bandas cambiarias |
| `core/monthly_nowcast.py` | Desagregación mensual dinámica con estacionalidad (`disaggregate_tank3s_to_monthly_dynamic`) |
| `data/monthly_bridge.py` | Puente desde `Base_de_datos.csv` (mensual) a `dataset_maestro_ar.csv` (trimestral) |
| `core/bayesian.py` | Estimación Bayesiana (MAP, MCMC) |
| `core/diagnostics.py` | Stress tests canónicos, IRFs, chequeo de *price puzzle* y estabilidad |
| `core/tournament.py` | Torneo de modelos y promedio ponderado (BMA) |
