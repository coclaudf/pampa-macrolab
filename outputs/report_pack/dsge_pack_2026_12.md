# Paquete Técnico DSGE — Cierre 2026 (`PAMPA-MacroLab v3.5`)
**Corte técnico:** `28/12/2026` · **Cutoff trimestral:** `2026Q3` · **Régimen:** Sin cepo / UIP endógena (`fae_open_regime = 1.0`)
**Calibración:** `workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`
**Modelo principal:** `M6: TANK_BM_LAB` (`N=29, M=27, K=21`, `ρ(P) = 0.8623`, Blanchard-Kahn OK, `3/3` stress tests PASS)
**Modelo de contraste:** `TANK_3S` (`N=21, M=20, K=14`, `ρ(P) = 0.8462`, Blanchard-Kahn OK, `3/3` stress tests PASS)

> **Archivo estructurado complementario (0 tokens para HTML/Plotly):** `outputs/report_pack/dsge_pack_2026_12.json`

---

## 1. Auditoría de Frescura de Datos (`OBSERVADO`)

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

- **Cutoff vigente:** `2026Q3`.
- **Estado parcial de `2026Q4`:** **`2026-10` y `2026-11` ya cuentan con IPC observado completo** (`2.2%` y `1.5% m/m`), más `emae_desestac`/`ipi_manufacturero`/`salarios_nominal`/`m2_privado` hasta `2026-10` y promedios diarios financieros (`tc_oficial`, `tc_ccl`, `embi`, `credito_*`, `depositos_privados_usd`) en `2026-12`. `2026Q4` **no** está cerrado porque falta `ipc_m` de `2026-12`.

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
   - La caída del **salario real formal (`w_real` de `+1.28%` a `-5.53%`)**, el freno del **crédito real en pesos (`cred_ars` de `+32.1%` a `-6.5%`)** y la contracción del **empleo asalariado SIPA (`emp_priv = -3.27%`)** —parcialmente amortiguada por **monotributo (`+0.44%`)**— explican por qué el consumo urbano no acompañó la mejora de `embi` ni de `términos de intercambio`.
3. **Industria manufacturera (el eslabón más débil):**
   - La industria acumuló un **doble golpe estructural**: (a) **shock propio de oferta/competitividad** en `2025Q4` (`eps_ind = -2.46σ`, `y_ind = -4.81%`), y (b) **pérdida de competitividad cambiaria real** durante todo el primer semestre (`q_gap = -10.4%` en 1T y `-14.4%` en 2T), que encareció costos en dólares frente a importados.
   - Recién con la **reversión parcial de `q_gap` en `2026Q3` (`+7.75`, `3.10σ`)** se abre un margen gradual de normalización industrial hacia `2027` (`-1.87%` en `4T26` → `+0.27%` i.a. en `4T27` bajo `Escenario 2`).

---

## 4. Tabla Comparativa de los 5 Escenarios (`M6: TANK_BM_LAB` — Resumen `2027`)

| Escenario | PIB prom. 2027 (`% i.a.`) | IPC cierre 2027 (`% anualiz.`) | IPC prom. 2027 (`% anualiz.`) | IPC `2027Q1` (`% m/m`) | TCR cierre 2027 (`idx`) | TCN cierre 2027 (`ARS/USD`) | Tasa BCRA cierre (`% TNA`) | EMBI cierre (`pb`) | Brecha cierre (`%`) | Stock RIN cierre (`USD bn`) | Deuda/PIB cierre (`%`) | Salario Real cierre (`% i.a.`) | Desempleo cierre (`%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline Incondicional** | `+1.04` | `26.86` | `26.72` | `1.98` | `104.16` | `1,996.5` | `27.62` | `506` | `6.74` | `7.96` | `70.95` | `-2.42` | `8.72` |
| **Escenario 2 — Base Consenso 2027** | **`+1.41`** | **`20.79`** | **`21.12`** | **`1.65`** | **`107.48`** | **`1,952.6`** | **`24.72`** | **`521`** | **`7.24`** | **`6.34`** | **`71.98`** | **`+1.91`** | **`8.37`** |
| **Escenario 1 — Optimista 2027** | `+2.31` | `14.19` | `16.14` | `1.42` | `103.12` | `1,789.0` | `18.03` | `341` | `1.99` | `9.77` | `71.11` | `+1.38` | `8.00` |
| **Escenario 4B — Pesimista con Anclas** | `-1.64` | `30.83` | `26.48` | `1.82` | `121.26` | `2,306.3` | `40.71` | `1,349` | `20.01` | `-4.83` | `76.20` | `-5.60` | `9.91` |
| **Escenario 5B — Desanclado Endógeno** | `-2.19` | `55.87` | `48.56` | `3.03` | `123.85` | `2,841.8` | `40.86` | `1,349` | `20.20` | `-3.90` | `84.95` | `-17.61` | `10.25` |

---

## 5. Trayectorias Completas — `M6: TANK_BM_LAB`

### 5.1 Escenario 2 — Base Consenso 2027

**Bloque Carry / Curva Pesos**
| Trimestre | Origen | `ipc_total` (`% an.`) | `ipc` (`% m/m eq.`) | `ipc_nucleo` (`% an.`) | `ipc_regulados` (`% an.`) | `ipc_bienes` (`% an.`) | `ipc_servicios` (`% an.`) | `tasa_bcra` (`% TNA`) | `r_real` ex-ante (`pp`) | `tcr` (`idx`) | `tcn_ars` (`ARS`) | `brecha_ccl` (`%`) | `m2_real_var` (`% i.a.`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `25.37` | `1.90` | `24.69` | `22.14` | `20.51` | `34.47` | `22.17` | `-3.20` | `102.96` | `1,513.9` | `5.67` | `-9.56` |
| `2026Q4` | PROYECTADO | `22.05` | `1.67` | `22.27` | `20.00` | `20.86` | `25.79` | `23.92` | `+2.15` | `103.20` | `1,585.4` | `5.91` | `-4.36` |
| `2027Q1` | PROYECTADO | `21.77` | `1.66` | `21.55` | `22.00` | `19.88` | `25.28` | `25.49` | `+4.59` | `103.95` | `1,667.5` | `7.50` | `-0.82` |
| `2027Q2` | PROYECTADO | `20.90` | `1.59` | `21.08` | `20.00` | `19.70` | `24.98` | `26.84` | `+5.82` | `105.13` | `1,757.8` | `8.79` | `+1.61` |
| `2027Q3` | PROYECTADO | `21.01` | `1.60` | `21.60` | `18.00` | `20.23` | `25.49` | `28.33` | `+7.53` | `106.70` | `1,860.0` | `9.77` | `+3.21` |
| `2027Q4` | PROYECTADO | `20.80` | `1.59` | `21.45` | `19.00` | `20.70` | `24.84` | `24.72` | `+3.93` | `107.48` | `1,952.6` | `7.24` | `+3.78` |

**Bloque Soberanos USD**
| Trimestre | Origen | `embi` (`pb`) | `fisc_primario` (`% PIB`) | `deuda_pib` (`% PIB`) | `rin_stock_bn` (`USD bn`) | `reservas_netas_var` (`USD bn/t`) | `dep_usd_var` (`% i.a.`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `477` | `1.31` | `69.89` | `7.78` | `+2.15` | `+25.90` |
| `2026Q4` | PROYECTADO | `500` | `1.31` | `70.22` | `7.73` | `+2.21` | `+22.70` |
| `2027Q1` | PROYECTADO | `540` | `1.30` | `70.34` | `7.52` | `+1.62` | `+20.45` |
| `2027Q2` | PROYECTADO | `590` | `1.30` | `70.63` | `7.07` | `+0.82` | `+17.95` |
| `2027Q3` | PROYECTADO | `620` | `1.30` | `71.12` | `6.51` | `+0.20` | `+15.34` |
| `2027Q4` | PROYECTADO | `521` | `1.29` | `71.98` | `6.34` | `+0.98` | `+14.93` |

**Bloque Actividad, Sectores y Laboral (Puente ADRs)**
| Trimestre | Origen | `pib_total` (`% i.a.`) | `pib_agro_min` | `pib_industria` | `pib_no_transable` | `cred_ars_real` | `cred_usd` | `salario_real` *(RIPTE)* | `emp_priv` *(SIPA)* | `emp_mono` *(SIPA)* | `desempleo` *(EPH %)* | `w_inf` *(latente)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `+4.99` | `-3.75` | `-3.07` | `-0.51` | `+43.72` | `-4.09` | `-2.16` | `+2.93` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `-0.03` | `+3.50` | `-1.87` | `-1.63` | `-0.72` | `+37.69` | `+0.06` | `-1.52` | `+3.13` | `8.94` | `-0.97` |
| `2027Q1` | PROYECTADO | `+0.87` | `+3.60` | `-0.96` | `-0.51` | `-0.27` | `+32.88` | `+0.43` | `-1.11` | `+3.32` | `9.00` | `+0.59` |
| `2027Q2` | PROYECTADO | `+1.30` | `+3.60` | `-0.53` | `+0.04` | `-0.09` | `+28.47` | `+1.05` | `-0.71` | `+3.45` | `8.89` | `+2.07` |
| `2027Q3` | PROYECTADO | `+1.58` | `+3.50` | `-0.19` | `+0.43` | `+0.17` | `+24.29` | `+1.75` | `-0.32` | `+3.54` | `8.66` | `+3.26` |
| `2027Q4` | PROYECTADO | `+1.87` | `+3.60` | `+0.27` | `+0.77` | `+3.08` | `+21.88` | `+1.91` | `+0.10` | `+3.58` | `8.37` | `+3.41` |

### 5.2 Baseline Incondicional (sin shocks)

**Bloque Carry / Curva Pesos**
| Trimestre | Origen | `ipc_total` (`% an.`) | `ipc` (`% m/m eq.`) | `ipc_nucleo` | `ipc_regulados` | `ipc_bienes` | `ipc_servicios` | `tasa_bcra` | `r_real` | `tcr` | `tcn_ars` | `brecha_ccl` | `m2_real_var` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `25.37` | `1.90` | `24.69` | `22.14` | `20.51` | `34.47` | `22.17` | `-3.20` | `102.96` | `1,513.9` | `5.67` | `-9.56` |
| `2026Q4` | PROYECTADO | `26.22` | `1.96` | `26.60` | `19.78` | `22.79` | `34.78` | `25.88` | `-0.65` | `103.76` | `1,607.4` | `6.87` | `-5.02` |
| `2027Q1` | PROYECTADO | `26.53` | `1.98` | `26.79` | `20.54` | `22.90` | `35.04` | `26.49` | `-0.21` | `104.06` | `1,699.7` | `7.15` | `-2.12` |
| `2027Q2` | PROYECTADO | `26.70` | `1.99` | `26.88` | `21.05` | `22.85` | `35.23` | `26.97` | `+0.17` | `104.18` | `1,794.6` | `7.12` | `-0.19` |
| `2027Q3` | PROYECTADO | `26.80` | `2.00` | `26.92` | `21.39` | `22.77` | `35.38` | `27.34` | `+0.48` | `104.20` | `1,893.2` | `6.95` | `+1.09` |
| `2027Q4` | PROYECTADO | `26.86` | `2.00` | `26.94` | `21.60` | `22.67` | `35.49` | `27.62` | `+0.76` | `104.16` | `1,996.5` | `6.74` | `+1.96` |

**Bloque Soberanos USD y Actividad/Laboral**
| Trimestre | `embi` | `deuda_pib` | `rin_stock_bn` | `dep_usd_var` | `pib_total` | `pib_agro_min` | `pib_industria` | `pib_no_transable` | `cred_ars_real` | `salario_real` | `emp_priv` | `desempleo` | `w_inf` *(lat.)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` *(OBS)* | `477` | `69.89` | `7.78` | `+25.90` | `-1.30` | `+4.99` | `-3.75` | `-3.07` | `-0.51` | `-4.09` | `-2.16` | `8.30` | `-1.65` |
| `2026Q4` | `496` | `70.34` | `7.80` | `+22.68` | `-0.16` | `+5.26` | `-2.32` | `-2.30` | `-0.21` | `-3.06` | `-1.67` | `9.02` | `-2.37` |
| `2027Q1` | `502` | `70.64` | `7.87` | `+21.12` | `+0.50` | `+5.62` | `-1.41` | `-1.56` | `+1.09` | `-2.69` | `-1.31` | `9.18` | `-1.69` |
| `2027Q2` | `504` | `70.82` | `7.92` | `+20.01` | `+0.96` | `+5.91` | `-0.79` | `-1.06` | `+2.77` | `-2.53` | `-0.93` | `9.14` | `-0.68` |
| `2027Q3` | `506` | `70.92` | `7.94` | `+18.90` | `+1.26` | `+6.14` | `-0.38` | `-0.73` | `+4.48` | `-2.46` | `-0.52` | `8.96` | `+0.30` |
| `2027Q4` | `506` | `70.95` | `7.96` | `+17.68` | `+1.45` | `+6.29` | `-0.12` | `-0.53` | `+6.01` | `-2.42` | `-0.12` | `8.72` | `+1.15` |

---

## 6. Contraste `TANK_3S` vs `M6` — `Escenario 2 (Base Consenso)`

| Trimestre | `pib_total` (`M6` vs `3S`) | `ipc_total` (`M6` vs `3S`) | `tcn_ars` (`M6` vs `3S`) | `tasa_bcra` (`M6` vs `3S`) | `rin_stock_bn` (`M6` vs `3S`) | `deuda_pib` (`M6` vs `3S`) | `salario_real` (`M6` vs `3S`) |
|---|---|---|---|---|---|---|---|
| `2026Q4` | `-0.03` vs `+0.12` | `22.05` vs `22.53` | `1,585` vs `1,585` | `23.92` vs `23.87` | `7.73` vs `7.76` | `70.22` vs `70.08` | `+0.06` vs `-0.04` |
| `2027Q1` | `+0.87` vs `+1.12` | `21.77` vs `21.98` | `1,668` vs `1,667` | `25.49` vs `25.50` | `7.52` vs `7.56` | `70.34` vs `70.09` | `+0.43` vs `+0.28` |
| `2027Q2` | `+1.30` vs `+1.58` | `20.90` vs `21.00` | `1,758` vs `1,757` | `26.84` vs `26.84` | `7.07` vs `7.12` | `70.63` vs `70.28` | `+1.05` vs `+0.89` |
| `2027Q3` | `+1.58` vs `+1.89` | `21.01` vs `21.07` | `1,860` vs `1,860` | `28.33` vs `28.33` | `6.51` vs `6.56` | `71.12` vs `70.69` | `+1.75` vs `+1.57` |
| `2027Q4` | `+1.87` vs `+2.21` | `20.80` vs `20.83` | `1,953` vs `1,953` | `24.72` vs `24.71` | `6.34` vs `6.39` | `71.98` vs `71.47` | `+1.91` vs `+1.83` |

---

## 7. Mensualización `1T 2027` (`disaggregate_quarterly_forecasts_to_monthly` — `M6`)

> **Recordatorio:** `2026-12` y `2027-01` de IPC se anclan con **`run_ridge_ipc_nowcast`** (`1.86% m/m` blend óptimo en dic-26) / referencia mensual, no con el residuo trimestral del DSGE.

| Escenario | Mes | `ipc_m` (`%`) | `ipc_nucleo_m` (`%`) | `ipc_regulados_m` (`%`) | `tcr` (`idx`) | `brecha_ccl` (`%`) | `tasa_badlar` (`% TNA`) | `embi` (`pb`) | `reservas_brutas` (`USD bn`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 2 (Base)** | `2027-01` | `1.67` | `1.66` | `1.66` | `103.66` | `6.97` | `25.01` | `522.9` | `50.75` |
| **Escenario 2 (Base)** | `2027-02` | `1.66` | `1.64` | `1.69` | `103.92` | `7.53` | `25.50` | `539.8` | `51.29` |
| **Escenario 2 (Base)** | `2027-03` | `1.64` | `1.62` | `1.67` | `104.26` | `7.99` | `25.96` | `556.6` | `51.83` |
| **Baseline Incond.** | `2027-01` | `1.98` | `2.00` | `1.55` | `104.00` | `7.13` | `26.33` | `500.0` | `51.03` |
| **Baseline Incond.** | `2027-02` | `1.98` | `2.00` | `1.57` | `104.07` | `7.17` | `26.49` | `501.9` | `51.85` |
| **Baseline Incond.** | `2027-03` | `1.98` | `2.00` | `1.58` | `104.12` | `7.16` | `26.66` | `503.1` | `52.68` |

---

## 8. Notas de Consistencia de Unidades
- **Tasas de inflación:** `ipc_total`, `ipc_nucleo`, `ipc_regulados`, `ipc_bienes`, `ipc_servicios` en **% trimestral anualizado**; `ipc_mom_equiv` e `ipc_m` en **% mensual (`m/m`)**.
- **Riesgo país:** `embi` en **puntos básicos (`pb`)** (en el espacio de estados internos del DSGE equivale a `100 pb`).
- **Reservas:** `rin_stock_bn` y `reservas_netas_var` en **miles de millones de USD (`USD bn`)**; `reservas_netas_usd` en `Base_de_datos.csv` está en **millones de USD (`MM USD`)**.
- **Deuda y fiscal:** `fisc_primario` en **% PIB (`+` = superávit)**; `deuda_pib` en **% PIB**.
- **Salario informal (`w_inf`):** **variable estructural latente** (brecha `%`), no observable del INDEC.
