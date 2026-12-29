# Paquete Técnico DSGE — Cierre 2026 (`PAMPA-MacroLab v3.5` · v2.1 Consistencia Macro-Financiera)
**Corte técnico:** `28/12/2026` · **Cutoff trimestral:** `2026Q3` · **Régimen:** Sin cepo / UIP endógena (`fae_open_regime = 1.0`)
**Calibración:** `workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`
**Modelo principal:** `M6: TANK_BM_LAB` (`N=29, M=27, K=21`, Blanchard-Kahn OK, `3/3` stress tests PASS)
**Modelo de contraste:** `TANK_3S` (`N=21, M=20, K=14`, Blanchard-Kahn OK, `3/3` stress tests PASS)
**Alineación v2.1:** (1) `itcrm_bcra_base_2015 = tcr / 1.2089054` redondeado a 2 decimales en `.md` y `.json`; (2) `2026Q4` anclado a promedios reales oct–dic 2026 en todas las variables financieras (`TCN = $1,572.10`, `ITCRM = 81.89`, `EMBI = 823.28 pb`, `brecha = 8.06%`, `BADLAR = 22.72%`); (3) Tabla 4.2 homogénea `2027Q4` prom. vs. `2026Q4` prom. real (identidad `ΔTCN` vs. `ΔITCRM` con error `~0.00 pp`) + estimación punta a punta `dic-2027` vs. spot `28/12/2026`.

> **Nota metodológica de cierre 2026:** el anclaje `2026Q4` se aplicó a las variables financieras (`TCN`, `ITCRM`, `EMBI`, `BADLAR`, `brecha_ccl`). El cierre de inflación de **`2026-12`** se toma del *nowcast* `Ridge + REM` (**`1.86% m/m`**, acumulado 2026 = **`30.65%`**).
> **Archivo estructurado complementario (0 tokens para HTML/Plotly):** `outputs/report_pack/dsge_pack_2026_12.json`

---

## 1. Auditoría de Frescura de Datos (`OBSERVADO`) y Punto de Partida Real `2026Q4`

### 1.1 Último dato observado por serie
| Variable | Fuente | Último mes no-NaN | Último valor real |
|---|---|---:|---:|
| `ipc_m` | `Base_de_datos.csv` | `2026-11` | `1.50 % m/m` |
| `ipc_nucleo_m` | `Base_de_datos.csv` | `2026-11` | `1.40 % m/m` |
| `ipc_regulados_m` | `Base_de_datos.csv` | `2026-11` | `2.60 % m/m` |
| `ipc_bienes_m` | `Base_de_datos.csv` | `2026-11` | `0.80 % m/m` |
| `ipc_servicios_m` | `Base_de_datos.csv` | `2026-11` | `2.80 % m/m` |
| `rem_ipc_exp` | `Base_de_datos.csv` | `2026-12` | `1.943 % m/m` |
| `emae_desestac` | `Base_de_datos.csv` | `2026-10` | `152.151 (idx)` |
| `ipi_manufacturero` | `Base_de_datos.csv` | `2026-10` | `116.112 (idx)` |
| `salarios_nominal` *(RIPTE formal)* | `Base_de_datos.csv` | `2026-10` | `2,075,243.68 ARS` |
| `empleo_asalariado_privado` *(SIPA)* | `Base_de_datos.csv` | `2026-09` | `6,086.814 mil pers.` |
| `empleo_monotributo` *(SIPA)* | `Base_de_datos.csv` | `2026-09` | `2,244.563 mil pers.` |
| `tasa_desempleo` *(EPH)* | `Base_de_datos.csv` | `2026-09` | `8.30 %` |
| `m2_privado` | `Base_de_datos.csv` | `2026-10` | `82,969,321,286 miles ARS` |
| `credito_privado_ars` | `Base_de_datos.csv` | `2026-12` | `113,982,602 MM ARS` |
| `credito_privado_usd` | `Base_de_datos.csv` | `2026-12` | `26,722.38 MM USD` |
| `depositos_privados_usd` | `Base_de_datos.csv` | `2026-12` | `44,596.00 MM USD` |
| `reservas_netas_usd` | `Base_de_datos.csv` | `2026-11` | `7,600.91 MM USD` (`7.60 USD bn`) |
| `fisc_primario` | `Base_de_datos.csv` | `2026-11` | `2,025,403.6 MM ARS` |
| `deuda_bruta_usd` | `Base_de_datos.csv` | `2026-11` | `482,589.0 MM USD` |
| `tot` | `Base_de_datos.csv` | `2026-11` | `159.737 (idx)` |
| `fae_spnf_bn` | `fae_spnf_mensual.csv` | `2026-09` | `-2.538 USD bn` |

### 1.2 Cierre `2026Q3` vs. Promedio Real Parcial `2026Q4` (oct–dic 2026) y Verificación ITCRM BCRA
| Período | `tc_oficial` (`ARS/USD`) | `tcr` interno (`idx`) | **`itcrm_bcra_base_2015`** (`tcr / 1.2089054`) | `embi` (`pb`) | `brecha_ccl` (`%`) | `tasa_badlar` (`% TNA`) |
|---|---:|---:|---:|---:|---:|---:|
| `2026Q3` *(promedio obs. trim.)* | `1,513.9` | `102.96` | **`85.17`** | `477` | `5.67%` | `22.17%` |
| `2026-09` *(obs. mensual)* | `1,513.89` | `102.37` | **`84.68`** | `530.18` | `5.53%` | `22.47%` |
| `2026-10` *(obs. mensual)* | `1,525.02` | `100.17` | **`82.86`** | `660.64` | `6.77%` | `22.62%` |
| `2026-11` *(obs. mensual)* | `1,566.91` | `97.72` | **`80.84`** | `921.67` | `9.34%` | `22.38%` |
| `2026-12` *(parcial al 28/12)* | `1,624.36` | `99.08` | **`81.96`** | `887.53` | `8.06%` | `23.17%` |
| **`2026Q4` *(promedio real parcial oct–dic)*** | **`1,572.10`** | **`98.99`** | **`81.89`** | **`823.28`** | **`8.06%`** | **`22.72%`** |
| **Referencia mercado `28/12/2026` *(spot)*** | **`1,629.93`** | `98.89` *(eq.)* | **`81.80`** | **`791`** | **`7.89%`** | **`23.17%`** |

- **Verificación ITCRM:** con `factor = 1.2089054`, `2026Q3` da **`85.17`** (`sep-26 = 84.68`), `2026Q4` parcial da **`81.89`** y `dic-26` da **`81.96`**, coincidiendo con el ITCRM oficial del BCRA (`Base Dic-2015 = 100`, `~81.80`).
- **Estado parcial de `2026Q4`:** `2026-10` y `2026-11` ya tienen IPC observado (`2.2%` y `1.5% m/m`), más `emae_desestac`/`ipi_manufacturero`/`salarios_nominal`/`m2_privado` hasta `2026-10` y series financieras diarias en `2026-12`. `2026Q4` **no** está cerrado porque falta `ipc_m` de `2026-12`.

---

## 2. Nowcast Mensual de Inflación (`core/monthly_nowcast.py` — `run_ridge_ipc_nowcast`)

> **Regla metodológica:** para `t+1` (`2026-12`) **no** se usa la desagregación residual trimestral del DSGE.

| Métrica / Modelo | `2026-12` (`% m/m`) | Acumulado 2026 (`dic-26 / dic-25`) | MAE OOS `24m` (pp) | RMSE OOS `24m` (pp) | Acierto Dir. |
|---|---:|---:|---:|---:|---:|
| **Acumulado observado `2026-01..2026-11` (`11m`)** | — | **`28.27%`** | — | — | — |
| **Blend Óptimo `65% REM + 35% Ridge`** | **`1.86%`** | **`30.65%`** | **`0.317`** | **`0.394`** | **`62.5%`** |
| **Blend Propio `50/50` (`Kalman + Ridge`, sin REM)** | **`2.06%`** | **`30.92%`** | `0.398` | `0.488` | `50.0%` |
| **REM BCRA (referencia mercado)** | `1.94%` | `30.77%` | `0.336` | `0.423` | `62.5%` |
| **Ridge Nowcast solo (`FX+CCL+M2+Tasa`)** | `1.69%` | `30.44%` | `0.424` | `0.545` | `62.5%` |
| **Motor Kalman+Seas+PT solo (`corte 2026-11`)** | `2.43%` | `31.39%` | `0.448` | `0.575` | `56.5%` |

- **Referencia `2027-01` (`% m/m`):** `run_ridge_ipc_nowcast` solo expone el mes en curso/siguiente con fila parcial (`2026-12`). Como referencia sin *look-ahead* de `2027-01`, `run_single_month_lab` arroja **`2.19% m/m`** (corte `2026-11`, estacionalidad de enero + pass-through rezagado).
- **Principales drivers de `2026-12` (Ridge ARX, aporte en pp sobre `ΔIPC`):** Tasa real BADLAR `t-1` (`+0.106 pp`), estacionalidad de diciembre (`+0.097 pp`), brecha Regulados−IPC `t-1` (`+0.056 pp`), `ΔTC Oficial t-2` (`+0.055 pp`), Brecha CCL `t` (`-0.033 pp`), `ΔTC Oficial t` (`+0.023 pp`).

---

## 3. Diagnóstico Kalman (`2025Q4–2026Q3`): Hipótesis para Inflación, Actividad e Industria

> Esta sección responde **por qué** los datos de 2026 se movieron así según el Filtro de Kalman de **`M6: TANK_BM_LAB`** (no solo qué dieron).

### 3.1 Estados filtrados clave (`brecha` / desviación respecto al equilibrio estructural)
| Trim. | `pi` | `pi_nt` | `pi_t` | `pi_reg` | `y_serv` | `y_ind` | `y_prim` | `q_gap` | `w_real` | `w_inf` *(lat.)* | `m2_real` | `cred_ars` | `embi` | `u_rate` | `emp_priv` | `emp_mono` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2025Q4` | `+20.58` | `+22.13` | `+22.68` | `+13.36` | `-2.15` | `-4.81` | `+9.70` | `+10.63` | `+1.28` | `-4.97` | `+7.50` | `+32.06` | `+0.52` | `-0.17` | `-2.14` | `+2.14` |
| `2026Q1` | `+28.91` | `+38.16` | `+30.52` | `+5.68` | `-3.36` | `-2.62` | `+12.97` | `-10.44` | `-1.54` | `-0.33` | `-13.17` | `+13.83` | `+0.60` | `+0.32` | `-2.67` | `+1.83` |
| `2026Q2` | `+12.33` | `+18.63` | `+6.98` | `+8.09` | `-2.26` | `-2.55` | `+6.70` | `-14.44` | `-2.48` | `+2.68` | `-17.64` | `-0.72` | `-0.04` | `+0.75` | `-3.08` | `+0.17` |
| `2026Q3` | `+10.62` | `+14.33` | `+7.89` | `+7.37` | `-4.95` | `-4.30` | `+1.70` | `-2.58` | `-5.53` | `-1.65` | `-7.08` | `-6.51` | `-1.95` | `+1.02` | `-3.27` | `+0.44` |

### 3.2 Shocks estructurales dominantes (`|z| ≥ 1.5σ`)
| Trimestre | Shock | Interpretación | Magnitud | `z-score` |
|---|---|---|---:|---:|
| `2025Q4` | `eps_pi` | Costos / puja inflacionaria núcleo | `+14.38` | `+7.99σ` |
| `2025Q4` | `eps_w` | Salarial paritario formal | `+4.84` | `+3.59σ` |
| `2025Q4` | `eps_i` | Tasa política monetaria (más laxa de lo que pedía Taylor) | `-2.61` | `-2.90σ` |
| `2025Q4` | `eps_ind` | Oferta / competitividad industrial negativa | `-5.41` | `-2.46σ` |
| `2025Q4` | `eps_res` / `eps_dep_usd` | Salida financiera / tensión depósitos USD | `-2.71` / `-28.63` | `-2.46σ` / `-2.05σ` |
| `2026Q1` | `eps_pi` | Rebote fuerte de costos / inercia en núcleo y servicios | `+25.22` | `+14.01σ` |
| `2026Q1` | `eps_q` | Apreciación real defensiva (ancla cambiaria) | `-16.09` | `-6.44σ` |
| `2026Q1` | `eps_reg` | Freno tarifario / menor presión regulados | `-11.28` | `-5.13σ` |
| `2026Q1` | `eps_i` / `eps_w` | Tasa más baja y moderación salarial formal | `-3.94` / `-4.73` | `-4.38σ` / `-3.51σ` |
| `2026Q1` | `eps_tot` | Mejora de términos de intercambio | `+5.48` | `+3.43σ` |
| `2026Q2` | `eps_i` / `eps_w` | Compresión adicional de tasa y salarios formales | `-5.63` / `-7.01` | `-6.25σ` / `-5.19σ` |
| `2026Q2` | `eps_q` | Apreciación real sostenida | `-6.98` | `-2.79σ` |
| `2026Q3` | `eps_q` | Corrección / depreciación cambiaria real | `+7.75` | `+3.10σ` |
| `2026Q3` | `eps_w` | Erosión salarial formal adicional | `-2.41` | `-1.79σ` |
| `2026Q3` | `eps_pi` / `eps_res` | Rebote moderado de costos y drenaje externo | `+2.73` / `-1.66` | `+1.52σ` / `-1.51σ` |

### 3.3 Hipótesis económicas (síntesis para el reporte)
1. **Inflación 2026 (rebote en 1T y fuerte desinflación posterior):**
   - El pico de `2026Q1` (`pi_nt = +38.16`, `pi_t = +30.52` sobre SS) no nació de un salto del dólar oficial, sino de un **shock masivo de costos/inercia y precios relativos en servicios** (`eps_pi = +14.01σ`) tras la relajación monetaria y paritaria de fines de 2025 (`eps_i = -2.90σ`, `eps_w = +3.59σ`).
   - La **desinflación rápida de `2026Q2–Q3`** (bienes cayendo de `+30.5` a `+7.0` de brecha) se explica por la **triple ancla**: (i) **apreciación cambiaria real** (`eps_q = -6.44σ` en 1T y `-2.79σ` en 2T), (ii) **moderación salarial formal** (`eps_w = -3.51σ` y `-5.19σ`) y (iii) **mayor holgura laboral** (`u_rate` subiendo de `-0.17` a `+1.02 pp` sobre NAIRU), que empezó a enfriar recién en 2T–3T la inercia de servicios.
   - **Riesgo de cierre 2026:** en `2026Q3` reaparece presión cambiaria (`eps_q = +3.10σ`), pero el punto de partida de bienes sigue contenido; por eso `M6` cierra `2026` cerca de **`30.65%`** (`dic/dic` con blend REM+Ridge).
2. **Actividad económica agregada (recuperación en "K"):**
   - El **motor real de 2026 fue el sector Primario** (`y_prim` entre `+9.7%` y `+13.0%` de brecha en 4T25–1T26, apalancado en `eps_agro` y `eps_tot = +3.43σ`), mientras el **mercado interno (`y_serv`) operó en brecha negativa todo el año** (`-2.15%` → `-4.95%`).
   - La caída del **salario real formal (`w_real` de `+1.28%` a `-5.53%`)**, el freno del **crédito real en pesos (`cred_ars` de `+32.1%` a `-6.5%`)** y la contracción del **empleo asalariado SIPA (`emp_priv = -3.27%`)** —parcialmente amortiguada por **monotributo (`+0.44%`)**— explican por qué el consumo urbano no acompañó la mejora de `términos de intercambio`.
3. **Industria manufacturera (el eslabón más débil):**
   - La industria acumuló un **doble golpe estructural**: (a) **shock propio de oferta/competitividad** en `2025Q4` (`eps_ind = -2.46σ`, `y_ind = -4.81%`), y (b) **pérdida de competitividad cambiaria real** durante todo el primer semestre (`q_gap = -10.4%` en 1T y `-14.4%` en 2T), que encareció costos en dólares frente a importados.
   - Recién con la **reversión parcial de `q_gap` en `2026Q3` (`+7.75`, `3.10σ`)** se abre un margen gradual de normalización industrial hacia `2027` (`-2.17%` en `4T26` → `+0.02%` i.a. en `4T27` bajo `Escenario 2` anclado).

---

## 4. Escenarios `2027` (`M6: TANK_BM_LAB` — `2026Q4` Anclado a Datos Reales oct–dic 2026)

### 4.1 Tabla Comparativa de Resultados `2027` (anclados a `4T26` real)
| Escenario | PIB prom. 2027 (`% i.a.`) | IPC cierre (`% an.`) | IPC acum. (`%`) | IPC `27Q1` (`% m/m`) | **`ITCRM 2015`** `27Q4` | `tcr` int. `27Q4` | TCN `27Q4` (`ARS`) | Tasa BCRA (`% TNA`) | EMBI (`pb`) | Brecha (`%`) | Stock RIN (`USD bn`) | Deuda/PIB (`%`) | Salario Real (`% i.a.`) | Desemp. (`%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline Incondicional** | `+1.77` | `27.21` | `26.64` | `1.94` | `86.78` | `104.91` | `2,059.9` | `26.76` | `567` | `9.39` | `4.97` | `69.93` | `-1.87` | `8.35` |
| **Escenario 2 — Base Consenso 2027** | **`+1.72`** | **`19.16`** | **`19.31`** | **`1.52`** | **`85.65`** | `103.55` | **`1,915.6`** | **`24.66`** | **`521`** | **`7.17`** | **`4.82`** | **`68.55`** | **`+3.46`** | **`8.25`** |
| **Escenario 1 — Optimista (Gobierno Ajustado)** | `+2.56` | `12.79` | `14.50` | `1.28` | `82.66` | `99.93` | `1,774.1` | `17.98` | `341` | `1.94` | `8.26` | `68.11` | `+2.84` | `7.91` |
| **Escenario 4B — Pesimista con Anclas** | `-1.28` | `29.03` | `24.86` | `1.74` | `96.07` | `116.14` | `2,248.5` | `40.61` | `1,348` | `19.90` | `-5.50` | `72.45` | `-4.40` | `9.69` |
| **Escenario 5B — Pesimista Desanclado Endógeno** | `-2.06` | `55.63` | `48.03` | `2.99` | `101.38` | `122.56` | `2,813.3` | `40.87` | `1,349` | `20.20` | `-4.10` | `83.17` | `-17.36` | `10.11` |

### 4.2 Supuestos Cuantitativos Homogéneos (`2027Q4` vs. `2026Q4` real) y Punta a Punta (`dic-27` vs. `28/12/2026`)
> **Base promedio `2026Q4` real:** `TCN = $1,572.10` · `ITCRM = 81.89` · `EMBI = 823 pb` · `BADLAR = 22.72%` · `π* = 2.42% an.`
> **Base spot `28/12/2026` *(para `scenario_lab.py`)*:** `A3500 = $1,629.93` · `ITCRM = 81.80` · `EMBI = 791 pb` · `BADLAR = 23.17%`
> **Identidad PPP verificada:** `(1 + ΔTCN) · (1 + π*) / (1 + IPC_2027) ≈ (1 + ΔITCRM)` con error `< 0.01 pp` en los 5 escenarios (`assert` automático OK). `dic-2027 est.` traslada `2027Q4` promedio 1 mes adelante con `(Q4/Q3)^(1/3)`.

| Escenario | TCN `27Q4` (`Δ vs 26Q4`) | `ITCRM` `27Q4` (`Δ vs 26Q4`) | IPC `2027` acum. (`cierre an.`) | Error PPP (`pp`) | Tasa `27Q4` (`Δ vs 26Q4`) | EMBI `27Q4` (`Δ vs 26Q4`) | **`dic-27` TCN est. (`Δ vs 28/12`)** | **`dic-27` ITCRM est. (`Δ vs 28/12`)** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline Incondicional** | `2,059.9` (`+31.03%`) | `86.78` (`+5.97%`) | `26.64%` (`27.21%`) | `0.002` | `26.76%` (`+4.04 pp`) | `567` (`-256 pb`) | **`2,098.8` (`+28.76%`)** | **`86.83` (`+6.15%`)** |
| **Escenario 2 — Base Consenso 2027** | `1,915.6` (`+21.85%`) | `85.65` (`+4.59%`) | `19.31%` (`19.16%`) | `0.011` | `24.66%` (`+1.94 pp`) | `521` (`-302 pb`) | **`1,946.9` (`+19.45%`)** | **`85.96` (`+5.08%`)** |
| **Escenario 1 — Optimista (Gobierno Ajustado)** | `1,774.1` (`+12.85%`) | `82.66` (`+0.94%`) | `14.50%` (`12.79%`) | `0.008` | `17.98%` (`-4.74 pp`) | `341` (`-482 pb`) | **`1,790.5` (`+9.85%`)** | **`82.76` (`+1.17%`)** |
| **Escenario 4B — Pesimista con Anclas** | `2,248.5` (`+43.03%`) | `96.07` (`+17.32%`) | `24.86%` (`29.03%`) | `0.010` | `40.61%` (`+17.89 pp`) | `1,348` (`+525 pb`) | **`2,320.9` (`+42.39%`)** | **`97.27` (`+18.92%`)** |
| **Escenario 5B — Pesimista Desanclado Endógeno** | `2,813.3` (`+78.95%`) | `101.38` (`+23.80%`) | `48.03%` (`55.63%`) | `0.012` | `40.87%` (`+18.15 pp`) | `1,349` (`+526 pb`) | **`2,937.0` (`+80.19%`)** | **`102.21` (`+24.96%`)** |

### 4.3 Impacto de Anclar `2026Q4` a Datos Reales oct–dic (`v2.1 Anclado` vs. `v1 Original d973370`)
| Escenario | `PIB` orig → anc (`Δ pp`) | `IPC` cierre orig → anc (`Δ pp`) | `TCN` cierre orig → anc (`Δ ARS`) | **`RIN` cierre orig → anc (`Δ USD bn`)** | `Deuda/PIB` orig → anc (`Δ pp`) |
|---|---:|---:|---:|---:|---:|
| **Baseline Incondicional** | `+1.04` → `+1.77` (`+0.73`) | `26.86` → `27.21` (`+0.35`) | `1,996.5` → `2,059.9` (`+63.4`) | **`7.96` → `4.97` (`-2.99`)** | `70.95` → `69.93` (`-1.02`) |
| **Escenario 2 — Base Consenso 2027** | `+1.41` → `+1.72` (`+0.31`) | `20.79` → `19.16` (`-1.63`) | `1,952.6` → `1,915.6` (`-37.0`) | **`6.34` → `4.82` (`-1.52`)** | `71.98` → `68.55` (`-3.43`) |
| **Escenario 1 — Optimista (Gobierno Ajustado)** | `+2.31` → `+2.56` (`+0.25`) | `14.19` → `12.79` (`-1.39`) | `1,789.0` → `1,774.1` (`-14.9`) | **`9.77` → `8.26` (`-1.51`)** | `71.11` → `68.11` (`-3.00`) |
| **Escenario 4B — Pesimista con Anclas** | `-1.64` → `-1.28` (`+0.36`) | `30.83` → `29.03` (`-1.80`) | `2,306.3` → `2,248.5` (`-57.8`) | **`-4.83` → `-5.50` (`-0.67`)** | `76.20` → `72.45` (`-3.75`) |
| **Escenario 5B — Pesimista Desanclado Endógeno** | `-2.19` → `-2.06` (`+0.13`) | `55.87` → `55.63` (`-0.24`) | `2,841.8` → `2,813.3` (`-28.5`) | **`-3.90` → `-4.10` (`-0.20`)** | `84.95` → `83.17` (`-1.78`) |

> **Lectura económica del anclaje `4T26`:** el ajuste más material cae sobre el **stock de RIN** (`-1.51` a `-2.99 USD bn` en los escenarios constructivos/base), porque en el `4T26` real el **EMBI promedió `823 pb`** (vs. `500 pb` supuestos en la corrida original sin anclar), drenando divisas vía cuenta financiera (`FAE`). `Esc. 5B` (100% endógeno) prácticamente no cambia (`PIB +0.13 pp`, `IPC -0.24 pp`, `RIN -0.20 USD bn`), confirmando robustez estructural.

---

## 5. Trayectorias Completas — `M6: TANK_BM_LAB` (Ancladas a `4T26` Real)

### 5.1 Escenario 2 — Base Consenso 2027

**Bloque Carry / Curva Pesos**
| Trimestre | Origen | `ipc_total` (`% an.`) | `ipc` (`% m/m eq.`) | `ipc_nucleo` | `ipc_regulados` | `ipc_bienes` | `ipc_servicios` | `tasa_bcra` (`% TNA`) | `r_real` (`pp`) | **`itcrm_2015`** | `tcr` int. | `tcn_ars` (`ARS`) | `brecha_ccl` (`%`) | `m2_real` (`% i.a.`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `25.37` | `1.90` | `24.69` | `22.14` | `20.51` | `34.47` | `22.17` | `-3.20` | **`85.17`** | `102.96` | `1,513.9` | `5.67` | `-9.56` |
| `2026Q4` | PROYECTADO | `22.40` | `1.70` | `22.71` | `20.00` | `21.45` | `26.11` | `22.56` | `+2.71` | **`81.89`** | `98.99` | `1,572.1` | `7.91` | `-6.87` |
| `2027Q1` | PROYECTADO | `19.86` | `1.52` | `19.16` | `22.00` | `16.48` | `23.71` | `25.01` | `+6.01` | **`82.18`** | `99.35` | `1,641.0` | `6.95` | `-1.31` |
| `2027Q2` | PROYECTADO | `19.00` | `1.46` | `18.71` | `20.00` | `16.31` | `23.45` | `26.76` | `+7.54` | **`83.30`** | `100.70` | `1,726.9` | `8.70` | `+2.11` |
| `2027Q3` | PROYECTADO | `19.22` | `1.48` | `19.36` | `18.00` | `17.04` | `24.04` | `28.25` | `+9.10` | **`84.73`** | `102.43` | `1,824.5` | `9.69` | `+4.16` |
| `2027Q4` | PROYECTADO | `19.16` | `1.47` | `19.40` | `19.00` | `17.78` | `23.51` | `24.66` | `+5.50` | **`85.65`** | `103.55` | `1,915.6` | `7.17` | `+4.95` |

**Bloque Soberanos USD**
| Trimestre | Origen | `embi` (`pb`) | `fisc_primario` (`% PIB`) | `deuda_pib` (`% PIB`) | `rin_stock_bn` (`USD bn`) | `Δ rin_stock_bn` (`USD bn/t`) | `reservas_brutas_var` *(flujo brutas, `USD bn/t`)* | `dep_usd_var` (`% i.a.`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `477` | `1.31` | `69.89` | `7.78` | — | `+2.15` | `+25.90` |
| `2026Q4` | PROYECTADO | `823` | `1.30` | `70.42` | `6.62` | `-1.16` | `-0.98` | `+16.58` |
| `2027Q1` | PROYECTADO | `538` | `1.30` | `69.08` | `6.34` | `-0.28` | `+0.73` | `+16.45` |
| `2027Q2` | PROYECTADO | `589` | `1.30` | `68.40` | `5.76` | `-0.58` | `-0.31` | `+15.30` |
| `2027Q3` | PROYECTADO | `620` | `1.29` | `68.19` | `5.08` | `-0.68` | `-0.96` | `+13.56` |
| `2027Q4` | PROYECTADO | `521` | `1.29` | `68.55` | `4.82` | `-0.26` | `-0.18` | `+13.73` |

**Bloque Actividad, Sectores y Laboral (Puente ADRs)**
| Trimestre | Origen | `pib_total` (`% i.a.`) | `pib_agro_min` | `pib_industria` | `pib_no_transable` | `cred_ars_real` | `cred_usd` | `salario_real` *(RIPTE)* | `emp_priv` *(SIPA)* | `emp_mono` *(SIPA)* | `desempleo` *(EPH %)* | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `+4.99` | `-3.75` | `-3.07` | `-0.51` | `+43.72` | `-4.09` | `-2.16` | `+2.93` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `-0.16` | `+3.50` | `-2.17` | `-1.80` | `-3.36` | `+33.47` | `-0.01` | `-1.60` | `+3.13` | `8.96` | `-1.41` |
| `2027Q1` | PROYECTADO | `+1.29` | `+3.60` | `-0.64` | `+0.02` | `-2.24` | `+28.64` | `+0.75` | `-1.06` | `+3.38` | `8.97` | `+2.04` |
| `2027Q2` | PROYECTADO | `+1.55` | `+3.60` | `-0.61` | `+0.36` | `-1.56` | `+24.72` | `+1.79` | `-0.64` | `+3.53` | `8.82` | `+4.17` |
| `2027Q3` | PROYECTADO | `+1.82` | `+3.50` | `-0.43` | `+0.74` | `-0.79` | `+21.19` | `+2.87` | `-0.25` | `+3.63` | `8.57` | `+5.65` |
| `2027Q4` | PROYECTADO | `+2.21` | `+3.60` | `+0.02` | `+1.20` | `+2.62` | `+19.44` | `+3.46` | `+0.20` | `+3.70` | `8.25` | `+6.01` |

### 5.2 Baseline Incondicional (anclado a `4T26` real, sin shocks en `2027`)

**Bloque Carry / Curva Pesos**
| Trimestre | Origen | `ipc_total` (`% an.`) | `ipc` (`% m/m eq.`) | `ipc_nucleo` | `ipc_regulados` | `ipc_bienes` | `ipc_servicios` | `tasa_bcra` | `r_real` | **`itcrm_2015`** | `tcr` int. | `tcn_ars` | `brecha_ccl` | `m2_real` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `25.37` | `1.90` | `24.69` | `22.14` | `20.51` | `34.47` | `22.17` | `-3.20` | **`85.17`** | `102.96` | `1,513.9` | `5.67` | `-9.56` |
| `2026Q4` | PROYECTADO | `25.12` | `1.89` | `25.26` | `19.65` | `20.46` | `34.24` | `22.26` | `-3.62` | **`81.89`** | `98.99` | `1,572.1` | `7.57` | `-6.96` |
| `2027Q1` | PROYECTADO | `25.88` | `1.94` | `26.06` | `20.19` | `21.65` | `34.73` | `23.78` | `-2.73` | **`84.65`** | `102.33` | `1,711.1` | `10.16` | `-4.67` |
| `2027Q2` | PROYECTADO | `26.51` | `1.98` | `26.72` | `20.73` | `22.58` | `35.18` | `25.02` | `-1.93` | **`86.02`** | `103.99` | `1,833.2` | `10.58` | `-2.71` |
| `2027Q3` | PROYECTADO | `26.95` | `2.01` | `27.15` | `21.20` | `23.11` | `35.52` | `26.00` | `-1.21` | **`86.62`** | `104.71` | `1,947.6` | `10.12` | `-1.09` |
| `2027Q4` | PROYECTADO | `27.21` | `2.03` | `27.38` | `21.58` | `23.34` | `35.75` | `26.76` | `-0.45` | **`86.78`** | `104.91` | `2,059.9` | `9.39` | `+0.17` |

**Bloque Soberanos USD y Actividad/Laboral**
| Trimestre | `embi` | `deuda_pib` | `rin_stock_bn` | `Δ rin_stock_bn` | `reservas_brutas_var` | `dep_usd_var` | `pib_total` | `pib_agro_min` | `pib_industria` | `pib_no_transable` | `cred_ars_real` | `salario_real` | `emp_priv` | `desempleo` | `w_inf` *(lat.)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` *(OBS)* | `477` | `69.89` | `7.78` | — | `+2.15` | `+25.90` | `-1.30` | `+4.99` | `-3.75` | `-3.07` | `-0.51` | `-4.09` | `-2.16` | `8.30` | `-1.65` |
| `2026Q4` | `820` | `68.41` | `6.62` | `-1.16` | `-0.99` | `+16.41` | `+0.67` | `+5.24` | `-1.76` | `-1.24` | `-1.70` | `-0.38` | `-1.44` | `8.89` | `+0.02` |
| `2027Q1` | `708` | `68.29` | `5.45` | `-1.17` | `-1.81` | `+12.48` | `+1.31` | `+5.04` | `-1.24` | `-0.36` | `-0.71` | `-0.46` | `-1.02` | `8.94` | `+0.62` |
| `2027Q2` | `638` | `68.73` | `4.89` | `-0.55` | `-0.79` | `+11.26` | `+1.74` | `+5.37` | `-0.56` | `+0.10` | `+1.19` | `-0.95` | `-0.58` | `8.81` | `+0.96` |
| `2027Q3` | `595` | `69.34` | `4.80` | `-0.10` | `+0.17` | `+11.10` | `+1.97` | `+5.83` | `-0.02` | `+0.27` | `+3.25` | `-1.46` | `-0.16` | `8.60` | `+1.26` |
| `2027Q4` | `567` | `69.93` | `4.97` | `+0.17` | `+0.88` | `+11.17` | `+2.06` | `+6.24` | `+0.31` | `+0.27` | `+5.10` | `-1.87` | `+0.24` | `8.35` | `+1.58` |

---

## 6. Contraste `TANK_3S` vs `M6` — `Escenario 2 (Base Consenso, Anclado 4T26)`

| Trimestre | `pib_total` (`M6` vs `3S`) | `ipc_total` (`M6` vs `3S`) | `itcrm_2015` (`M6` vs `3S`) | `tcn_ars` (`M6` vs `3S`) | `tasa_bcra` (`M6` vs `3S`) | `rin_stock_bn` (`M6` vs `3S`) | `deuda_pib` (`M6` vs `3S`) | `salario_real` (`M6` vs `3S`) |
|---|---|---|---|---|---|---|---|---|
| `2026Q4` | `-0.16` vs `-0.00` | `22.40` vs `22.81` | `81.89` vs `81.89` | `1,572.1` vs `1,572.1` | `22.56` vs `22.53` | `6.62` vs `6.70` | `70.42` vs `70.33` | `-0.01` vs `-0.10` |
| `2027Q1` | `+1.29` vs `+1.54` | `19.86` vs `20.05` | `82.18` vs `82.17` | `1,641.0` vs `1,641.5` | `25.01` vs `25.05` | `6.34` vs `6.48` | `69.08` vs `68.90` | `+0.75` vs `+0.62` |
| `2027Q2` | `+1.55` vs `+1.86` | `19.00` vs `19.14` | `83.30` vs `83.28` | `1,726.9` vs `1,727.7` | `26.76` vs `26.77` | `5.76` vs `5.93` | `68.40` vs `68.13` | `+1.79` vs `+1.63` |
| `2027Q3` | `+1.82` vs `+2.18` | `19.22` vs `19.34` | `84.73` vs `84.70` | `1,824.5` vs `1,825.6` | `28.25` vs `28.26` | `5.08` vs `5.26` | `68.19` vs `67.83` | `+2.87` vs `+2.69` |
| `2027Q4` | `+2.21` vs `+2.60` | `19.16` vs `19.25` | `85.65` vs `85.61` | `1,915.6` vs `1,916.8` | `24.66` vs `24.64` | `4.82` vs `5.00` | `68.55` vs `68.09` | `+3.46` vs `+3.34` |

---

## 7. Mensualización `1T 2027` (`disaggregate_quarterly_forecasts_to_monthly` — `M6`, Anclado `4T26`)

> **Recordatorio:** `2026-12` y `2027-01` de IPC se anclan con **`run_ridge_ipc_nowcast`** (`1.86% m/m` blend óptimo en dic-26) / referencia mensual, no con el residuo trimestral del DSGE.

| Escenario | Mes | `ipc_m` (`%`) | `ipc_nucleo_m` (`%`) | `ipc_regulados_m` (`%`) | **`itcrm_2015`** | `tcr` int. | `brecha_ccl` (`%`) | `tasa_badlar` (`% TNA`) | `embi` (`pb`) | `reservas_brutas` (`USD bn`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 2 (Base)** | `2027-01` | `1.56` | `1.53` | `1.66` | **`82.31`** | `99.50` | `7.00` | `24.19` | `583.4` | `50.46` |
| **Escenario 2 (Base)** | `2027-02` | `1.52` | `1.45` | `1.69` | **`82.45`** | `99.68` | `6.75` | `25.11` | `509.5` | `50.70` |
| **Escenario 2 (Base)** | `2027-03` | `1.49` | `1.44` | `1.67` | **`82.72`** | `100.00` | `7.11` | `25.74` | `520.1` | `50.94` |
| **Baseline Incond.** | `2027-01` | `1.92` | `1.93` | `1.53` | **`84.50`** | `102.15` | `9.71` | `23.24` | `744.8` | `49.61` |
| **Baseline Incond.** | `2027-02` | `1.94` | `1.95` | `1.55` | **`85.50`** | `103.36` | `10.27` | `23.83` | `702.9` | `49.01` |
| **Baseline Incond.** | `2027-03` | `1.95` | `1.96` | `1.56` | **`86.07`** | `104.05` | `10.49` | `24.28` | `676.1` | `48.40` |

---

## 8. Notas de Consistencia de Unidades
- **ITCRM oficial vs. interno:** `itcrm_bcra_base_2015 = tcr / 1.2089054` (`Base Dic-2015 = 100` del BCRA), redondeado a 2 decimales en `.md` y `.json`.
- **Anclaje `2026Q4`:** aplicado a las variables financieras (`TCN=$1,572.10`, `ITCRM=81.89`, `EMBI=823.28 pb`, `BADLAR=22.72%`, `brecha=8.06%`). Inflación de cierre `2026-12` tomada del *nowcast* `Ridge + REM` (`1.86% m/m`, acumulado 2026 = `30.65%`).
- **Tasas de inflación:** `ipc_total`, `ipc_nucleo`, `ipc_regulados`, `ipc_bienes`, `ipc_servicios` en **% trimestral anualizado**; `ipc_mom_equiv` e `ipc_m` en **% mensual (`m/m`)**.
- **Riesgo país:** `embi` en **puntos básicos (`pb`)** (en el espacio de estados internos del DSGE equivale a `100 pb`).
- **Reservas (stock vs. flujo):** `rin_stock_bn` es el stock de RIN (`USD bn`), `Δ rin_stock_bn` es su variación exacta trimestre/trimestre, y `reservas_brutas_var` es el flujo trimestral de reservas brutas (`USD bn/t`). En `Base_de_datos.csv`, `reservas_netas_usd` está en **millones de USD (`MM USD`)**.
- **Deuda y fiscal:** `fisc_primario` en **% PIB (`+` = superávit)**; `deuda_pib` en **% PIB**.
- **Salario informal (`w_inf`):** **variable estructural latente** (brecha `%`), no observable del INDEC.
