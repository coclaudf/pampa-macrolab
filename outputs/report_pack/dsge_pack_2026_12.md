# Paquete Técnico DSGE — Cierre 2026 (`PAMPA-MacroLab v3.5` · `v3.0` Tres Escenarios Oficiales 2027)
**Corte técnico:** `30/12/2026` · **Spot financiero ref.:** `28/12/2026` · **Cutoff trimestral:** `2026Q3` · **Régimen:** Sin cepo / UIP endógena (`fae_open_regime = 1.0`)
**Calibración:** `workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`
**Modelo principal:** `M6: TANK_BM_LAB` (`N=29, M=27, K=21`, BK OK, `3/3` stress tests PASS) · **Contraste:** `TANK_3S`
**JSON estructurado (0 tokens para `Litoral_Macro` / `scenario_lab.py`):** `outputs/report_pack/dsge_pack_2026_12.json`

> **Nota metodológica clave:** en los 3 escenarios, **`2026Q4` está anclado a las variables financieras reales observadas oct–dic 2026** (`TCN = $1,572.10`, `ITCRM = 81.89`, `EMBI = 823.28 pb`, `BADLAR = 22.72%`, `brecha = 8.06%`). El cierre de inflación **`2026-12`** se toma del *nowcast* `Ridge + REM` (**`1.86% m/m`**, acumulado 2026 = **`30.65%`**). En `2027`, **`TCN/TCR`, `IPC`, `PIB`, `industria`, `fiscal`, `deuda/PIB` y `RIN/FAE` son resueltos endógenamente por `M6`.**

---

## 1. Contexto Económico e Intuición de los 3 Escenarios (Guía para el Agente Financiero)

### Escenario 1 — Presupuestario Ajustado (Constructivo Realista)
- **Intuición / lógica macro:** Toma el espíritu del presupuesto oficial pero ajustado por realismo: NO se fuerza el crecimiento ni el superávit fiscal ni el dólar. Se impone una convergencia gradual y creíble de riesgo país (640→460 pb), baja suave de tasa (21.5→18.5%), brecha comprimiendo (6.0→3.5%), moderación tarifaria y salarios reales levemente positivos, dejando que el modelo resuelva PIB, fiscal, TCN/TCR, IPC y RIN/FAE por convergencia.
- **Qué esperar en variables financieras:** Compresión ordenada de curvas en pesos (desinflación perforando 1.5% m/m desde marzo), compresión de spreads soberanos USD, deuda/PIB bajando a 68.8%, acumulación de RIN en 2S27 y mejora gradual de actividad/industria (ADRs cíclicos) sin sobresaltos cambiarios.
- **Inputs condicionados:** `eps_embi`, `eps_i`, `eps_b`, `eps_reg`, `eps_w`, `target_ss (pi_meta 23→18%)`
- **Resuelto endógenamente por `M6`:** `pib_total`, `pib_industria`, `fisc_primario`, `tcn_ars`, `tcr/ITCRM`, `ipc_total`, `rin_stock_bn/FAE`, `deuda_pib`, `tasa_desempleo`

### Escenario 2 — Electoral Controlado (FAE + Tasa + Brecha, con ventana exportadora)
- **Intuición / lógica macro:** Captura la dolarización preventiva típica de año electoral (efecto FAE), con el gobierno lejos de la banda superior del oficial: evita quemar reservas a fondo, defiende con tasa de interés / apretón monetario (afectando su hoja de balance, industria y actividad) y deja que el CCL se despegue moderadamente. Incorpora una ventana exportadora/comercial neta en 1T y 4T (eps_res neto: +0.2, -0.5, -0.8, +0.3 USD bn/t, SIN impulsar artificialmente la actividad) que permite preservar reservas netas positivas (+1.32 USD bn al cierre).
- **Qué esperar en variables financieras:** Tasa real positiva alta (BADLAR 28–30% TNA) con piso inflacionario pegajoso (~2.0% m/m), brecha abriéndose a 14% en previa electoral y descomprimiendo en 4T27, EMBI en 830–940 pb, TCN subiendo a ~$2,209 fin de año (+35.5% vs 28/12), economía creciendo moderadamente (+2.13%) pero con la Industria rezagada (-0.42% prom.) por el costo financiero.
- **Inputs condicionados:** `eps_embi`, `eps_i`, `eps_b`, `eps_w`, `eps_res neto (FAE + ventana exportadora)`
- **Resuelto endógenamente por `M6`:** `tcn_ars`, `tcr/ITCRM`, `ipc_total`, `pib_total`, `pib_industria`, `rin_stock_bn`, `fisc_primario`, `deuda_pib`, `tasa_desempleo`

### Escenario 3 — Electoral Descontrolado (Estrés Extremo / Pesimista)
- **Intuición / lógica macro:** Misma lógica electoral que el Escenario 2 pero bajo pérdida de anclas: corrida FAE severa (-1.8, -3.0, -3.5, -1.5 USD bn/t), riesgo país en zona de estrés (1,150→1,650→1,450 pb), suba agresiva de tasas (34→47→42%), brecha tensionada (16→28→23%) y desanclaje de expectativas inflacionarias (pi_meta 26→44%). El modelo resuelve 100% endógenamente el salto del dólar, la aceleración inflacionaria y la recesión.
- **Qué esperar en variables financieras:** Fuerte repricing de deuda soberana USD (Deuda/PIB salta a 84.0%, RIN en -7.61 bn), aceleración rápida de IPC mensual hacia ~3% m/m ya en junio (41.2% acum. / 48.9% ritmo 4T), salto nominal del dólar a ~$2,759 dic-27 (+69.2% vs 28/12, ITCRM 100.0), caída fuerte de salario real (-10.1%), industria (-4.3%) y PIB (-1.86%).
- **Inputs condicionados:** `eps_embi`, `eps_i`, `eps_b`, `eps_res (corrida FAE)`, `target_ss (desanclaje pi_meta 26→44%)`
- **Resuelto endógenamente por `M6`:** `tcn_ars`, `tcr/ITCRM`, `ipc_total`, `pib_total`, `pib_industria`, `salario_real`, `rin_stock_bn`, `fisc_primario`, `deuda_pib`, `tasa_desempleo`

- **Baseline Incondicional (referencia neutra):** solo ancla `2026Q4` financiero y deja evolucionar `2027` por pura inercia del modelo sin shocks adicionales.

---

## 2. Resumen Comparativo `2027` y Bloque Directo para Scripts Financieros (`Litoral_Macro`)

### 2.1 Comparativa Macro `2027` (`M6: TANK_BM_LAB` — identidad PPP verificada `< 0.5 pp`)
| Escenario | `PIB` prom. (`4T`) | `Ind.` prom. (`4T`) | `IPC` acum. (`4T` an.) | `TCN 4T27` (`Δ vs 26Q4`) | **`TCN dic-27` (`Δ vs 28/12`)** | `ITCRM 4T27` (`dic-27`) | `BADLAR` `4T` | `EMBI` `4T` | `Brecha` `4T` | `RIN 4T` (`Δ27`) | `Prim.` `4T` | `Deuda/PIB` | `Sal. Real` `4T` | `Desemp.` `4T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 1 — Presupuestario Ajustado** | `+2.42%` (`+3.60`) | `+0.20%` (`+1.70`) | `17.56%` (`15.46%`) | `$1,868.7` (`+18.9%`) | `$1,885.9` (`+15.7%`) | `84.80` (`84.73`) | `18.31%` | `460` | `3.25%` | `5.99` (`-0.72`) | `1.30%` | `68.82%` | `+2.00%` | `7.99%` |
| **Escenario 2 — Electoral Controlado** | **`+2.13%` (`+2.80`)** | **`-0.42%` (`+0.50`)** | **`27.29%` (`28.38%`)** | `$2,161.6` (`+37.5%`) | **`$2,209.5` (`+35.6%`)** | `90.59` (`90.88`) | `25.98%` | `820` | `10.00%` | **`1.32` (`-5.30`)** | `1.30%` | `72.94%` | `+0.50%` | `8.29%` |
| **Escenario 3 — Electoral Descontrolado** | `-1.86%` (`-3.18`) | `-4.29%` (`-5.08`) | `41.24%` (`48.94%`) | `$2,648.2` (`+68.5%`) | `$2,758.7` (`+69.2%`) | `100.02` (`100.99`) | `41.98%` | `1,450` | `23.00%` | `-7.61` (`-14.24`) | `1.29%` | `84.02%` | `-10.10%` | `10.56%` |
| **Baseline Incondicional** | `+1.77%` (`+2.06`) | `-0.38%` (`+0.31`) | `26.64%` (`27.21%`) | `$2,060.0` (`+31.0%`) | `$2,098.9` (`+28.8%`) | `86.78` (`86.83`) | `26.76%` | `567` | `9.39%` | `4.97` (`-1.65`) | `1.30%` | `69.93%` | `-1.87%` | `8.35%` |

### 2.2 Insumos Directos para Scripts Financieros (`financial_script_inputs` en JSON)
> Base spot `28/12/2026`: `A3500 = $1,629.93` · `ITCRM = 81.80` · `EMBI = 791 pb` · `BADLAR = 23.17%` · `Brecha = 7.89%`

| Escenario | `ΔTCN` dic27 vs 28/12 | `ΔITCRM` dic27 vs 28/12 | `ΔEMBI` vs 28/12 | `ΔBADLAR` vs 28/12 | `r_real` ex-ante prom. 2027 | Carry USD aprox. (`Tasa − ΔTCN`) | `IPC` prom. `1S27` (`m/m`) | `Cred ARS real` `4T` | `Cred USD` `4T` | `Dep USD` `4T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 1 — Presupuestario Ajustado** | `+15.70%` | `+3.58%` | `-331 pb` | `-4.86 pp` | `+2.26 pp` | `+2.61 pp` | `1.46%` | `+7.03%` | `+22.82%` | `+16.61%` |
| **Escenario 2 — Electoral Controlado** | `+35.56%` | `+11.09%` | `+29 pb` | `+2.81 pp` | `-0.06 pp` | `-9.58 pp` | `1.98%` | `-1.08%` | `+5.18%` | `-1.26%` |
| **Escenario 3 — Electoral Descontrolado** | `+69.25%` | `+23.46%` | `+659 pb` | `+18.81 pp` | `-0.39 pp` | `-27.27 pp` | `2.57%` | `-22.61%` | `-25.38%` | `-31.70%` |
| **Baseline Incondicional** | `+28.77%` | `+6.15%` | `-224 pb` | `+3.59 pp` | `-1.24 pp` | `-2.01 pp` | `1.96%` | `+5.10%` | `+17.44%` | `+11.17%` |

---

## 3. Inflación Mensual: Cierre `2026-12` (Nowcast) y Sendero `2027` (`m/m %`)

- **Cierre `2026-12` (`run_ridge_ipc_nowcast`):** blend `65% REM + 35% Ridge` = **`1.86% m/m`** → acumulado 2026 = **`30.65%`** (`dic-26 / dic-25`; 11 meses obs. = `28.27%`). Referencias: `REM` `1.94%`, `Ridge` solo `1.69%`, `Blend propio 50/50` `2.06%`.

| Mes | **1. Presup. Ajustado** (`ipc` / `núcleo`) | **2. Electoral Controlado** (`ipc` / `núcleo`) | **3. Electoral Descontrolado** (`ipc` / `núcleo`) | **Baseline Incond.** (`ipc`) |
|---|---:|---:|---:|---:|
| `2026-12` *(nowcast)* | `1.86%` | `1.86%` | `1.86%` | `1.86%` |
| `2027-01` | `1.56%` (`1.59`) | `1.92%` (`1.94`) | `2.13%` (`2.16`) | `1.92%` |
| `2027-02` | `1.53%` (`1.56`) | `1.95%` (`1.96`) | `2.33%` (`2.34`) | `1.94%` |
| `2027-03` | `1.49%` (`1.53`) | `1.97%` (`1.98`) | `2.50%` (`2.52`) | `1.95%` |
| `2027-04` | `1.43%` (`1.50`) | `1.99%` (`2.01`) | `2.67%` (`2.69`) | `1.97%` |
| `2027-05` | `1.39%` (`1.47`) | `2.01%` (`2.03`) | `2.82%` (`2.85`) | `1.98%` |
| `2027-06` | `1.36%` (`1.44`) | `2.03%` (`2.05`) | `2.95%` (`2.99`) | `1.99%` |
| `2027-07` | `1.34%` (`1.42`) | `2.05%` (`2.07`) | `3.08%` (`3.12`) | `2.00%` |
| `2027-08` | `1.31%` (`1.39`) | `2.07%` (`2.09`) | `3.18%` (`3.22`) | `2.01%` |
| `2027-09` | `1.27%` (`1.36`) | `2.08%` (`2.11`) | `3.26%` (`3.31`) | `2.02%` |
| `2027-10` | `1.24%` (`1.33`) | `2.09%` (`2.12`) | `3.33%` (`3.38`) | `2.02%` |
| `2027-11` | `1.21%` (`1.30`) | `2.10%` (`2.13`) | `3.38%` (`3.43`) | `2.03%` |
| `2027-12` | `1.17%` (`1.27`) | `2.11%` (`2.13`) | `3.41%` (`3.46`) | `2.03%` |

> En el JSON (`monthly_2027`) también se exportan mes a mes `ipc_regulados_m`, `tasa_badlar`, `embi`, `brecha_ccl`, `tcr`, `itcrm_bcra_base_2015` y `reservas_usd_bn` para graficar los 12 meses de 2027.

---

## 4. Trayectorias Trimestrales Completas (`M6: TANK_BM_LAB`)

### 4.1 Escenario 1 — Presupuestario Ajustado

| Trimestre | Origen | `pib_total` | `pib_ind` | `pib_nt` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa_bcra` | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `res_brutas_var` | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `-3.07` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` | `477` | `5.67` | `7.78` (—) | `+2.15` | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.19` | `-2.25` | `-1.85` | `21.30` (`1.62`) | `1,572.1` | **`81.89`** | `22.28` | `821` | `7.59` | `6.71` (`-1.07`) | `-0.73` | `1.31` | `69.02` | `-1.68` | `8.97` | `-0.57` |
| `2027Q1` | PROYECTADO | `+1.05` | `-1.38` | `-0.68` | `19.89` (`1.52`) | `1,677.7` | **`84.01`** | `21.37` | `640` | `5.84` | `5.84` (`-0.87`) | `-0.90` | `1.30` | `69.01` | `+1.20` | `9.05` | `+0.90` |
| `2027Q2` | PROYECTADO | `+2.09` | `-0.32` | `+0.58` | `18.12` (`1.40`) | `1,756.4` | **`84.87`** | `20.32` | `560` | `4.76` | `5.53` (`-0.31`) | `+0.17` | `1.30` | `69.15` | `+1.50` | `8.86` | `+2.32` |
| `2027Q3` | PROYECTADO | `+2.93` | `+0.78` | `+1.57` | `16.83` (`1.30`) | `1,818.1` | **`85.01`** | `19.33` | `500` | `3.78` | `5.66` (`+0.13`) | `+1.20` | `1.30` | `69.10` | `+1.80` | `8.48` | `+3.77` |
| `2027Q4` | PROYECTADO | `+3.60` | `+1.70` | `+2.36` | `15.46` (`1.21`) | `1,868.7` | **`84.80`** | `18.31` | `460` | `3.25` | `5.99` (`+0.33`) | `+1.89` | `1.30` | `68.82` | `+2.00` | `7.99` | `+5.18` |

### 4.2 Escenario 2 — Electoral Controlado

| Trimestre | Origen | `pib_total` | `pib_ind` | `pib_nt` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa_bcra` | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `res_brutas_var` | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `-3.07` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` | `477` | `5.67` | `7.78` (—) | `+2.15` | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.67` | `-1.76` | `-1.24` | `25.13` (`1.89`) | `1,572.1` | **`81.89`** | `22.26` | `820` | `7.57` | `6.62` (`-1.16`) | `-0.99` | `1.31` | `68.41` | `-0.38` | `8.89` | `+0.02` |
| `2027Q1` | PROYECTADO | `+1.40` | `-1.24` | `-0.23` | `26.02` (`1.95`) | `1,723.9` | **`85.26`** | `25.49` | `830` | `9.49` | `5.10` (`-1.52`) | `-2.80` | `1.30` | `68.70` | `+1.20` | `8.93` | `+0.87` |
| `2027Q2` | PROYECTADO | `+1.99` | `-0.66` | `+0.41` | `26.96` (`2.01`) | `1,872.7` | **`87.78`** | `28.00` | `890` | `11.99` | `3.49` (`-1.61`) | `-4.03` | `1.30` | `69.99` | `+1.80` | `8.79` | `+1.24` |
| `2027Q3` | PROYECTADO | `+2.32` | `-0.26` | `+0.64` | `27.83` (`2.07`) | `2,023.8` | **`89.74`** | `29.50` | `940` | `13.99` | `1.89` (`-1.60`) | `-5.01` | `1.30` | `71.80` | `+1.50` | `8.58` | `+1.14` |
| `2027Q4` | PROYECTADO | `+2.80` | `+0.50` | `+1.04` | `28.38` (`2.10`) | `2,161.6` | **`90.59`** | `25.98` | `820` | `10.00` | `1.32` (`-0.57`) | `-3.06` | `1.30` | `72.94` | `+0.50` | `8.29` | `+1.07` |

### 4.3 Escenario 3 — Electoral Descontrolado

| Trimestre | Origen | `pib_total` | `pib_ind` | `pib_nt` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa_bcra` | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `res_brutas_var` | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `-3.07` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` | `477` | `5.67` | `7.78` (—) | `+2.15` | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.57` | `-1.86` | `-1.36` | `24.33` (`1.83`) | `1,572.1` | **`81.89`** | `22.26` | `821` | `7.58` | `6.63` (`-1.15`) | `-0.94` | `1.31` | `68.54` | `-0.65` | `8.90` | `-0.10` |
| `2027Q1` | PROYECTADO | `-0.04` | `-2.83` | `-2.08` | `31.70` (`2.32`) | `1,779.1` | **`87.02`** | `34.02` | `1,150` | `16.00` | `3.48` (`-3.15`) | `-7.48` | `1.30` | `70.26` | `-3.27` | `9.19` | `-1.78` |
| `2027Q2` | PROYECTADO | `-1.29` | `-3.90` | `-3.87` | `39.49` (`2.81`) | `2,034.2` | **`92.11`** | `41.02` | `1,400` | `22.00` | `-0.63` (`-4.11`) | `-12.19` | `1.30` | `73.98` | `-6.32` | `9.57` | `-5.35` |
| `2027Q3` | PROYECTADO | `-2.93` | `-5.33` | `-6.29` | `45.46` (`3.17`) | `2,342.5` | **`97.16`** | `47.03` | `1,650` | `28.00` | `-5.13` (`-4.50`) | `-15.89` | `1.30` | `79.47` | `-9.98` | `10.11` | `-10.17` |
| `2027Q4` | PROYECTADO | `-3.18` | `-5.08` | `-7.06` | `48.94` (`3.38`) | `2,648.2` | **`100.02`** | `41.98` | `1,450` | `23.00` | `-7.61` (`-2.48`) | `-12.95` | `1.29` | `84.02` | `-10.10` | `10.56` | `-13.14` |

### 4.4 Contraste `TANK_3S` vs. `M6` — `Escenario 2 (Electoral Controlado)`
| Trimestre | `pib_total` (`M6` vs `3S`) | `ipc_total` (`M6` vs `3S`) | `tcn_ars` (`M6` vs `3S`) | `itcrm_2015` (`M6` vs `3S`) | `rin_stock_bn` (`M6` vs `3S`) | `deuda_pib` (`M6` vs `3S`) |
|---|---|---|---|---|---|---|
| `2026Q4` | `+0.67` vs `+0.91` | `25.13` vs `25.78` | `1,572.1` vs `1,572.1` | `81.89` vs `81.89` | `6.62` vs `6.69` | `68.41` vs `68.28` |
| `2027Q1` | `+1.40` vs `+1.83` | `26.02` vs `26.21` | `1,723.9` vs `1,718.5` | `85.26` vs `84.96` | `5.10` vs `5.28` | `68.70` vs `68.34` |
| `2027Q2` | `+1.99` vs `+2.48` | `26.96` vs `26.86` | `1,872.7` vs `1,862.8` | `87.78` vs `87.29` | `3.49` vs `3.79` | `69.99` vs `69.37` |
| `2027Q3` | `+2.32` vs `+2.84` | `27.83` vs `27.53` | `2,023.8` vs `2,009.4` | `89.74` vs `89.14` | `1.89` vs `2.31` | `71.80` vs `70.95` |
| `2027Q4` | `+2.80` vs `+3.31` | `28.38` vs `27.93` | `2,161.6` vs `2,142.7` | `90.59` vs `89.91` | `1.32` vs `1.84` | `72.94` vs `71.90` |

---

## 5. Diagnóstico Kalman de Partida (`2025Q4–2026Q3` — Síntesis)
- **Inflación 2026:** el pico de `2026Q1` vino de un shock de costos/inercia en servicios (`eps_pi = +14.01σ`), no del dólar oficial. La desinflación posterior (`2T–3T26`) respondió a la triple ancla: apreciación real (`eps_q = -6.44σ / -2.79σ`), moderación salarial formal (`eps_w = -3.51σ / -5.19σ`) y mayor holgura laboral (`u_rate` `+1.02 pp` sobre NAIRU).
- **Actividad (recuperación en "K"):** el sector primario sostuvo el crecimiento (`y_prim` `+9.7%` a `+13.0%` de brecha), mientras el mercado interno (`y_serv` `-4.95%`), el salario real formal (`w_real` `-5.53%`), el crédito en pesos y el empleo SIPA (`emp_priv` `-3.27%`) operaron rezagados.
- **Industria:** doble golpe por competitividad/oferta (`eps_ind = -2.46σ`) y apreciación real del 1S26 (`q_gap` `-10.4% / -14.4%`). Recién con la reversión cambiaria de `2026Q3` (`+3.10σ`) se abre margen de normalización en 2027 — siempre que la tasa de interés no vuelva a asfixiarla (`Esc. 2` vs. `Esc. 1`).
- **Aclaraciones de unidades y lectura:** `itcrm_bcra_base_2015 = tcr / 1.2089054` (2 dec.); `ipc_*` trimestral en `% anualizado` y `ipc_m` en `% m/m`; `embi` en `pb`; `rin_stock_bn` es stock (`USD bn`), `Δ rin` es su cambio trimestral y `res_brutas_var` es flujo trimestral de brutas; `w_inf` es variable estructural latente (no dato observable del INDEC).
