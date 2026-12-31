# Paquete Técnico DSGE — Cierre 2026 (`PAMPA-MacroLab v3.5` · `v3.1` Validado para `Litoral_Macro`)
**Corte técnico:** `30/12/2026` · **Spot financiero ref.:** `28/12/2026` · **Cutoff trimestral:** `2026Q3` · **Régimen:** Sin cepo / UIP endógena (`fae_open_regime = 1.0`)
**Calibración:** `workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`
**Modelo principal:** `M6: TANK_BM_LAB` (`N=29, M=27, K=21`, BK OK, `3/3` stress tests PASS) · **Contraste:** `TANK_3S`
**JSON estructurado (0 tokens para `Litoral_Macro` / `scenario_lab.py`):** `outputs/report_pack/dsge_pack_2026_12.json`

> **Notas de versión `v3.1`:** (1) `monthly_2027.reservas_usd_bn` corregido — anclado a `50.21 USD bn` (`2026-12`) siguiendo `ΔRIN` (`delta_rin_stock_bn`) para evitar el sobre-drenaje lineal de la observable de flujo bruto en estrés; (2) agregado **`tcn_ars` mensual** en `monthly_2027` para contrastar directo contra futuros `DLR`; (3) agregada **`r_real_ex_ante_tea_pp`** (`TEA` compuesta) y ajustada la narrativa de `Esc. 2`; (4) agregadas notas de transparencia en `metadata.model_caveats` y `relative_intensity_index` en Kalman.

---

## 1. Contexto Económico e Intuición de los 3 Escenarios (Guía para el Agente Financiero)

### Escenario 1 — Presupuestario Ajustado (Constructivo Realista)
- **Intuición / lógica macro:** Toma el espíritu del presupuesto oficial pero ajustado por realismo: NO se fuerza el crecimiento ni el superávit fiscal ni el dólar. Se impone una convergencia gradual y creíble de riesgo país (640→460 pb), baja suave de tasa (21.5→18.5%), brecha comprimiendo (6.0→3.5%), moderación tarifaria y salarios reales levemente positivos, dejando que el modelo resuelva PIB, fiscal, TCN/TCR, IPC y RIN/FAE por convergencia.
- **Qué esperar en variables financieras:** Compresión ordenada de curvas en pesos (desinflación perforando 1.5% m/m desde marzo), compresión de spreads soberanos USD, deuda/PIB bajando a 68.8%, acumulación de RIN en 2S27 y mejora gradual de actividad/industria (ADRs cíclicos) sin sobresaltos cambiarios.
- **Inputs condicionados:** `eps_embi`, `eps_i`, `eps_b`, `eps_reg`, `eps_w`, `target_ss (pi_meta 23→18%)`
- **Resuelto endógenamente por `M6`:** `pib_total`, `pib_industria`, `fisc_primario`, `tcn_ars`, `tcr/ITCRM`, `ipc_total`, `rin_stock_bn/FAE`, `deuda_pib`, `tasa_desempleo`

### Escenario 2 — Electoral Controlado (FAE + Tasa + Brecha, con ventana exportadora)
- **Intuición / lógica macro:** Captura la dolarización preventiva típica de año electoral (efecto FAE), con el gobierno lejos de la banda superior del oficial: evita quemar reservas a fondo, defiende con tasa de interés / apretón monetario (afectando su hoja de balance, industria y actividad) y deja que el CCL se despegue moderadamente. Incorpora una ventana exportadora/comercial neta en 1T y 4T (eps_res neto: +0.2, -0.5, -0.8, +0.3 USD bn/t, SIN impulsar artificialmente la actividad) que permite preservar reservas netas positivas (+1.32 USD bn al cierre).
- **Qué esperar en variables financieras:** Tasa real ex-ante positiva durante 2T–3T27 al subir BADLAR a 28.0–29.5% TNA (31.9–33.8% TEA vs. IPC ~27.0–27.8% an.), con relajamiento hacia fin de año en 4T27 (BADLAR 25.98% TNA / 29.31% TEA, r_real lineal -2.40 pp, TEA +0.72 pp; prom. anual lineal -0.06 pp / TEA +2.85 pp). Piso inflacionario pegajoso (~2.0% m/m), brecha abriéndose a 14% en previa electoral y descomprimiendo a 10% en 4T27, EMBI en 820–940 pb, TCN ~$2,209.5 dic-27 (+35.6% vs 28/12), PIB +2.13% pero Industria rezagada (-0.42% prom.) por el costo financiero.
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

### 2.1 Comparativa Macro `2027` (`M6: TANK_BM_LAB` — identidad PPP `< 0.5 pp`)
| Escenario | `PIB` prom. (`4T`) | `Ind.` prom. (`4T`) | `IPC` acum. (`4T` an.) | `TCN 4T27` (`Δ vs 26Q4`) | **`TCN dic-27` (`Δ vs 28/12`)** | `ITCRM 4T27` (`dic-27`) | `BADLAR` `4T` (`TEA`) | `EMBI` `4T` | `Brecha` `4T` | `RIN 4T` (`Δ27`) | **`Brutas dic-27`** | `Prim.` `4T` | `Deuda/PIB` | `Sal. Real` `4T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 1 — Presupuestario Ajustado** | `+2.42%` (`+3.60`) | `+0.20%` (`+1.70`) | `17.56%` (`15.46%`) | `$1,868.7` (`+18.9%`) | `$1,885.9` (`+15.7%`) | `84.80` (`84.73`) | `18.31%` (`19.93%`) | `460` | `3.25%` | `5.99` (`-0.72`) | **`49.49 bn`** | `1.30%` | `68.82%` | `+2.00%` |
| **Escenario 2 — Electoral Controlado** | **`+2.13%` (`+2.80`)** | **`-0.42%` (`+0.50`)** | **`27.29%` (`28.38%`)** | `$2,161.6` (`+37.5%`) | **`$2,209.5` (`+35.6%`)** | `90.59` (`90.88`) | `25.98%` (`29.31%`) | `820` | `10.00%` | **`1.32` (`-5.30`)** | **`44.91 bn`** | `1.30%` | `72.94%` | `+0.50%` |
| **Escenario 3 — Electoral Descontrolado** | `-1.86%` (`-3.18`) | `-4.29%` (`-5.08`) | `41.24%` (`48.94%`) | `$2,648.2` (`+68.5%`) | `$2,758.7` (`+69.2%`) | `100.02` (`100.99`) | `41.98%` (`51.08%`) | `1,450` | `23.00%` | `-7.61` (`-14.24`) | **`35.97 bn`** | `1.29%` | `84.02%` | `-10.10%` |
| **Baseline Incondicional** | `+1.77%` (`+2.06`) | `-0.38%` (`+0.31`) | `26.64%` (`27.21%`) | `$2,060.0` (`+31.0%`) | `$2,098.9` (`+28.8%`) | `86.78` (`86.83`) | `26.76%` (`30.30%`) | `567` | `9.39%` | `4.97` (`-1.65`) | **`48.56 bn`** | `1.30%` | `69.93%` | `-1.87%` |

### 2.2 Insumos Directos para Scripts Financieros (`financial_script_inputs` en JSON)
> Base spot `28/12/2026`: `A3500 = $1,629.93` · `ITCRM = 81.80` · `EMBI = 791 pb` · `BADLAR = 23.17% TNA` · `Brecha = 7.89%`

| Escenario | `ΔTCN` dic27 | `ΔITCRM` dic27 | `ΔEMBI` | `ΔBADLAR` | `r_real` lineal prom. | **`r_real TEA` prom. (`4T`)** | Carry USD (`TEA − ΔTCN`) | `IPC` prom. `1S27` | `Cred ARS real` `4T` | `Dep USD` `4T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Escenario 1 — Presupuestario Ajustado** | `+15.70%` | `+3.58%` | `-331 pb` | `-4.86 pp` | `+2.26 pp` | **`+3.55 pp` (`+3.87`)** | `+4.23 pp` | `1.46%` | `+7.03%` | `+16.61%` |
| **Escenario 2 — Electoral Controlado** | `+35.56%` | `+11.09%` | `+29 pb` | `+2.81 pp` | `-0.06 pp` | **`+2.85 pp` (`+0.72`)** | `-6.25 pp` | `1.98%` | `-1.08%` | `-1.26%` |
| **Escenario 3 — Electoral Descontrolado** | `+69.25%` | `+23.46%` | `+659 pb` | `+18.81 pp` | `-0.39 pp` | **`+6.00 pp` (`+1.44`)** | `-18.17 pp` | `2.57%` | `-22.61%` | `-31.70%` |
| **Baseline Incondicional** | `+28.77%` | `+6.15%` | `-224 pb` | `+3.59 pp` | `-1.24 pp` | **`+1.53 pp` (`+2.43`)** | `+1.53 pp` | `1.96%` | `+5.10%` | `+11.17%` |

---

## 3. Sendero Mensual `2027` (`IPC m/m %`, `TCN ARS` para `DLR`, y `Reservas Brutas USD bn`)

- **Cierre `2026-12` (`run_ridge_ipc_nowcast`):** blend `65% REM + 35% Ridge` = **`1.86% m/m`** → acumulado 2026 **`30.65%`** (`dic-26 / dic-25`).

| Mes | **Esc. 1** (`IPC` / `TCN` / `Brutas`) | **Esc. 2** (`IPC` / `TCN` / `Brutas`) | **Esc. 3** (`IPC` / `TCN` / `Brutas`) | **Baseline** (`IPC` / `TCN` / `Brutas`) |
|---|---:|---:|---:|---:|
| `2026-12` *(ref.)* | `1.86%` / `$1,624` / `50.21` | `1.86%` / `$1,624` / `50.21` | `1.86%` / `$1,624` / `50.21` | `1.86%` / `$1,624` / `50.21` |
| `2027-01` | `1.56%` / `$1,641.7` / `49.92` | `1.92%` / `$1,671.7` / `49.70` | `2.13%` / `$1,707.2` / `49.16` | `1.92%` / `$1,663.5` / `49.82` |
| `2027-02` | `1.53%` / `$1,677.7` / `49.63` | `1.95%` / `$1,723.9` / `49.20` | `2.33%` / `$1,779.1` / `48.11` | `1.94%` / `$1,711.2` / `49.43` |
| `2027-03` | `1.49%` / `$1,703.5` / `49.34` | `1.97%` / `$1,772.2` / `48.69` | `2.50%` / `$1,860.4` / `47.06` | `1.95%` / `$1,750.9` / `49.04` |
| `2027-04` | `1.43%` / `$1,729.7` / `49.24` | `1.99%` / `$1,821.8` / `48.15` | `2.67%` / `$1,945.4` / `45.69` | `1.97%` / `$1,791.7` / `48.85` |
| `2027-05` | `1.39%` / `$1,756.4` / `49.13` | `2.01%` / `$1,872.7` / `47.62` | `2.82%` / `$2,034.2` / `44.32` | `1.98%` / `$1,833.3` / `48.67` |
| `2027-06` | `1.36%` / `$1,776.7` / `49.03` | `2.03%` / `$1,921.8` / `47.08` | `2.95%` / `$2,132.2` / `42.95` | `1.99%` / `$1,870.7` / `48.48` |
| `2027-07` | `1.34%` / `$1,797.3` / `49.07` | `2.05%` / `$1,972.1` / `46.55` | `3.08%` / `$2,234.9` / `41.45` | `2.00%` / `$1,908.8` / `48.45` |
| `2027-08` | `1.31%` / `$1,818.1` / `49.12` | `2.07%` / `$2,023.8` / `46.01` | `3.18%` / `$2,342.5` / `39.95` | `2.01%` / `$1,947.7` / `48.42` |
| `2027-09` | `1.27%` / `$1,834.8` / `49.16` | `2.08%` / `$2,068.7` / `45.48` | `3.26%` / `$2,440.3` / `38.45` | `2.02%` / `$1,984.4` / `48.39` |
| `2027-10` | `1.24%` / `$1,851.7` / `49.27` | `2.09%` / `$2,114.6` / `45.29` | `3.33%` / `$2,542.1` / `37.62` | `2.02%` / `$2,021.9` / `48.45` |
| `2027-11` | `1.21%` / `$1,868.7` / `49.38` | `2.10%` / `$2,161.6` / `45.10` | `3.38%` / `$2,648.2` / `36.80` | `2.03%` / `$2,060.0` / `48.50` |
| `2027-12` | `1.17%` / `$1,885.9` / `49.49` | `2.11%` / `$2,209.5` / `44.91` | `3.41%` / `$2,758.7` / `35.97` | `2.03%` / `$2,098.9` / `48.56` |

> En el JSON (`monthly_2027`), cada mes incluye además `ipc_nucleo_m`, `ipc_regulados_m`, `tasa_badlar`, `tasa_badlar_tea`, `embi`, `brecha_ccl`, `tcr`, `itcrm_bcra_base_2015` y `rin_stock_bn`.

---

## 4. Trayectorias Trimestrales Completas (`M6: TANK_BM_LAB`)

### 4.1 Escenario 1 — Presupuestario Ajustado
| Trimestre | Origen | `pib_total` | `pib_ind` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa` (`TEA`) | `r_real` (`TEA`) | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` (`24.57`) | `-3.20` (`-0.64`) | `477` | `5.67` | `7.78` (—) | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.19` | `-2.25` | `21.30` (`1.62`) | `1,572.1` | **`81.89`** | `22.28` (`24.70`) | `+0.98` (`+2.80`) | `821` | `7.59` | `6.71` (`-1.07`) | `1.31` | `69.02` | `-1.68` | `8.97` | `-0.57` |
| `2027Q1` | PROYECTADO | `+1.05` | `-1.38` | `19.89` (`1.52`) | `1,677.7` | **`84.01`** | `21.37` (`23.59`) | `+1.48` (`+3.09`) | `640` | `5.84` | `5.84` (`-0.87`) | `1.30` | `69.01` | `+1.20` | `9.05` | `+0.90` |
| `2027Q2` | PROYECTADO | `+2.09` | `-0.32` | `18.12` (`1.40`) | `1,756.4` | **`84.87`** | `20.32` (`22.32`) | `+2.20` (`+3.56`) | `560` | `4.76` | `5.53` (`-0.31`) | `1.30` | `69.15` | `+1.50` | `8.86` | `+2.32` |
| `2027Q3` | PROYECTADO | `+2.93` | `+0.78` | `16.83` (`1.30`) | `1,818.1` | **`85.01`** | `19.33` (`21.14`) | `+2.50` (`+3.69`) | `500` | `3.78` | `5.66` (`+0.13`) | `1.30` | `69.10` | `+1.80` | `8.48` | `+3.77` |
| `2027Q4` | PROYECTADO | `+3.60` | `+1.70` | `15.46` (`1.21`) | `1,868.7` | **`84.80`** | `18.31` (`19.93`) | `+2.85` (`+3.87`) | `460` | `3.25` | `5.99` (`+0.33`) | `1.30` | `68.82` | `+2.00` | `7.99` | `+5.18` |

### 4.2 Escenario 2 — Electoral Controlado
| Trimestre | Origen | `pib_total` | `pib_ind` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa` (`TEA`) | `r_real` (`TEA`) | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` (`24.57`) | `-3.20` (`-0.64`) | `477` | `5.67` | `7.78` (—) | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.67` | `-1.76` | `25.13` (`1.89`) | `1,572.1` | **`81.89`** | `22.26` (`24.68`) | `-2.87` (`-0.36`) | `820` | `7.57` | `6.62` (`-1.16`) | `1.31` | `68.41` | `-0.38` | `8.89` | `+0.02` |
| `2027Q1` | PROYECTADO | `+1.40` | `-1.24` | `26.02` (`1.95`) | `1,723.9` | **`85.26`** | `25.49` (`28.69`) | `-0.53` (`+2.12`) | `830` | `9.49` | `5.10` (`-1.52`) | `1.30` | `68.70` | `+1.20` | `8.93` | `+0.87` |
| `2027Q2` | PROYECTADO | `+1.99` | `-0.66` | `26.96` (`2.01`) | `1,872.7` | **`87.78`** | `28.00` (`31.89`) | `+1.04` (`+3.88`) | `890` | `11.99` | `3.49` (`-1.61`) | `1.30` | `69.99` | `+1.80` | `8.79` | `+1.24` |
| `2027Q3` | PROYECTADO | `+2.32` | `-0.26` | `27.83` (`2.07`) | `2,023.8` | **`89.74`** | `29.50` (`33.83`) | `+1.67` (`+4.70`) | `940` | `13.99` | `1.89` (`-1.60`) | `1.30` | `71.80` | `+1.50` | `8.58` | `+1.14` |
| `2027Q4` | PROYECTADO | `+2.80` | `+0.50` | `28.38` (`2.10`) | `2,161.6` | **`90.59`** | `25.98` (`29.31`) | `-2.40` (`+0.72`) | `820` | `10.00` | `1.32` (`-0.57`) | `1.30` | `72.94` | `+0.50` | `8.29` | `+1.07` |

### 4.3 Escenario 3 — Electoral Descontrolado
| Trimestre | Origen | `pib_total` | `pib_ind` | `ipc_an.` (`m/m`) | `tcn_ars` | **`itcrm_2015`** | `tasa` (`TEA`) | `r_real` (`TEA`) | `embi` | `brecha` | `rin_stock` (`Δ rin`) | `fisc_prim.` | `deuda_pib` | `sal_real` | `desemp.` | `w_inf` *(lat.)* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026Q3` | OBSERVADO | `-1.30` | `-3.75` | `25.37` (`1.90`) | `1,513.9` | **`85.17`** | `22.17` (`24.57`) | `-3.20` (`-0.64`) | `477` | `5.67` | `7.78` (—) | `1.31` | `69.89` | `-4.09` | `8.30` | `-1.65` |
| `2026Q4` | PROYECTADO | `+0.57` | `-1.86` | `24.33` (`1.83`) | `1,572.1` | **`81.89`** | `22.26` (`24.68`) | `-2.07` (`+0.28`) | `821` | `7.58` | `6.63` (`-1.15`) | `1.31` | `68.54` | `-0.65` | `8.90` | `-0.10` |
| `2027Q1` | PROYECTADO | `-0.04` | `-2.83` | `31.70` (`2.32`) | `1,779.1` | **`87.02`** | `34.02` (`39.86`) | `+2.32` (`+6.20`) | `1,150` | `16.00` | `3.48` (`-3.15`) | `1.30` | `70.26` | `-3.27` | `9.19` | `-1.78` |
| `2027Q2` | PROYECTADO | `-1.29` | `-3.90` | `39.49` (`2.81`) | `2,034.2` | **`92.11`** | `41.02` (`49.68`) | `+1.53` (`+7.31`) | `1,400` | `22.00` | `-0.63` (`-4.11`) | `1.30` | `73.98` | `-6.32` | `9.57` | `-5.35` |
| `2027Q3` | PROYECTADO | `-2.93` | `-5.33` | `45.46` (`3.17`) | `2,342.5` | **`97.16`** | `47.03` (`58.62`) | `+1.57` (`+9.04`) | `1,650` | `28.00` | `-5.13` (`-4.50`) | `1.30` | `79.47` | `-9.98` | `10.11` | `-10.17` |
| `2027Q4` | PROYECTADO | `-3.18` | `-5.08` | `48.94` (`3.38`) | `2,648.2` | **`100.02`** | `41.98` (`51.08`) | `-6.96` (`+1.44`) | `1,450` | `23.00` | `-7.61` (`-2.48`) | `1.29` | `84.02` | `-10.10` | `10.56` | `-13.14` |

---

## 5. Notas de Transparencia Modelística (`metadata.model_caveats`)
- **Contabilidad de reservas (`res_brutas_var` vs. `ΔRIN`):** En M6/monthly_bridge.py:426, la observable 'reservas_netas_var' corresponde en realidad al flujo trimestral de RESERVAS BRUTAS (res_end_bn - res_end_bn.shift(1)). En estrés extremo (Esc. 3), su ecuación lineal sobre-reacciona (-48.51 bn acumulados vs ΔRIN = -14.24 bn). En v3.1, 'monthly_2027.reservas_usd_bn' se reconstruye de forma contablemente consistente anclada en 50.21 USD bn (2026-12 observado) siguiendo ΔRIN (delta_rin_stock_bn) del modelo, sin asumir caída espuria de encajes. Se conserva 'res_brutas_var_modelo' en m6_trajectories solo para auditoría interna.
- **Rigidez de `fisc_primario`:** fisc_primario se mantiene rígido entre 1.29% y 1.30% del PIB en los 4 escenarios (incluso en la recesión de Esc. 3) porque M6 usa alta persistencia (rho_fisc) y ancla superavit_eq = 1.3%, sin un bloque explícito de estabilizadores automáticos cíclicos.
- **Base de `tot` (`159.737` vs `143.91`):** En data_freshness, tot = 159.737 corresponde al dato mensual aislado de 2026-11 (Base_de_datos.csv), mientras que m6_trajectories parte del promedio trimestral observado de 2026Q3 (tot = 143.91) y converge suavemente hacia tot_eq (144.12 en 2027Q4).
- **Escala de `z_score` en Kalman:** Los z_score del diagnóstico Kalman (ej. +14.01σ en 2026Q1) están estandarizados contra la varianza de innovación de estado estacionario del modelo, no contra la volatilidad empírica de crisis argentinas. Se agrega 'relative_intensity_index' (base 100 al mayor shock en 2025Q4–2026Q3).
- **Unidades:** `itcrm_bcra_base_2015 = tcr / 1.2089054` (2 dec.); `ipc_*` trimestral en `% anualizado`, `ipc_m` en `% m/m`; `embi` en `pb`; `w_inf` es variable estructural latente (no dato observable del INDEC).
