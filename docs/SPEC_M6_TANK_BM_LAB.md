# Especificación Maestra y Handoff — Modelo `M6` (`TANK_BM_LAB`)
## DSGE Bimonetario con Mercado de Trabajo Dual para Argentina

> **Propósito de este documento:** Preservar el diseño económico, el contrato de datos para `data_scripts/` y la hoja de ruta de implementación del nuevo modelo `M6` (`TANK_BM_LAB`). Cualquier agente que retome este desarrollo debe leer este archivo completo antes de programar.

---

## 0. Principios Rectores y Reglas de Aislamiento

1. **Modelo nuevo, sin tocar los actuales:** `M6` (`TANK_BM_LAB`) se implementará en un archivo independiente (`models/m6_tank_bm_lab.py`) y se registrará en `core/catalog.py` como una opción adicional en el selector de modelos.
   - **Prohibido modificar** `models/m3_tank_3sector.py` (`TANK_3S`), `models/m3_tank_multisector.py` (`TANK_MS`), ni `models/m3_tank.py` (`TANK_AR`).
2. **Retrocompatibilidad estricta de datos:** Las columnas nuevas se agregarán al final de `data/Base_de_datos.csv` sin renombrar, reescalar ni alterar ninguna de las columnas existentes que consumen `TANK_3S` y los modelos previos.
3. **Parsimonia y disciplina empírica (no "agregar por agregar"):** Cada ecuación y observable nuevo debe justificarse bajo **dos criterios simultáneos**:
   - **Capacidad explicativa *ex-post*:** mejorar la descomposición histórica de shocks (remonetización/huida del peso, canal de crédito, masa salarial formal vs. informal).
   - **Capacidad predictiva *ex-ante*:** competir en backtest *rolling* sin *look-ahead* contra `TANK_3S` y contra el REM (si una ecuación degrada el RMSE fuera de muestra por sobre-parametrización o ruido, se simplifica o se poda).

---

## 1. Contrato de Datos para el Agente de `data_scripts/`

### 1.1 Series que YA existen en `data/Base_de_datos.csv` (reutilizadas por `M6`)
No hace falta volver a crear scripts para estas variables porque ya están operativas y consolidadas:
- `m2_privado` *(BCRA `panhis.xls`, mensual, miles de ARS)* → **Ya cubre la demanda de pesos / remonetización (`M2 privado transaccional`)**.
- `base_monetaria` *(BCRA, mensual)* → Referencia monetaria complementaria.
- `salarios_nominal` *(RIPTE oficial, mensual)* → **Salario formal limpio** (sin rezago de 5 meses ni quiebre de captación EPH).
- `tasa_badlar`, `tc_oficial`, `tc_ccl`, `brecha_ccl`, `reservas_usd`, `reservas_netas_usd`, `embi`, `tcr`, `fisc_primario`, `deuda_bruta_usd`, `tot`, `ipc_*`, `emae_desestac`, `ipi_manufacturero`, `pib_*`.

### 1.2 Columnas NUEVAS a incorporar en `data/Base_de_datos.csv`

Entregar esta tabla tal cual al agente de `data_scripts/` para construir los módulos nuevos (siguiendo las convenciones de `data_scripts/CONTEXTO_Y_ARQUITECTURA.md`):

| # | Nombre exacto de columna | Bloque | Dato exacto a recoger y fuente oficial | Unidad exacta | Frecuencia y manejo de faltantes | Horizonte objetivo | Función que cumple en `M6` (`TANK_BM_LAB`) |
|---|---|---|---|---|---|---|---|
| 1 | `credito_privado_ars` | Bimonetario / Bancario | **Préstamos al sector privado en pesos** — promedio mensual del stock total (BCRA: API v4.0 / *Series Estadísticas* / `panhis.xls`, hoja Préstamos). | **Millones de ARS** (corrientes; el modelo deflacta por IPC y toma crecimiento/brecha real). | **Mensual**. Sin `NaN` en el rango disponible. | `2004-01` → actualidad | Captura el canal de crédito bancario doméstico en moneda local hacia consumo privado e industria/no transables (`crowding-in` / `crowding-out` frente a deuda del Tesoro). |
| 2 | `credito_privado_usd` | Bimonetario / Bancario | **Préstamos al sector privado en moneda extranjera** — promedio mensual del stock total (BCRA: API v4.0 / `panhis.xls`, hoja Préstamos en USD). | **Millones de USD** (en dólares originales; **no** convertir a pesos). | **Mensual**. Sin `NaN` en el rango disponible. | `2004-01` → actualidad | Mide financiamiento comercial/productivo en dólares (exportadores y capital de trabajo). Separarlo de `credito_privado_ars` evita que un salto cambiario fabrique un "boom" ficticio de crédito en pesos. |
| 3 | `depositos_privados_usd` | Bimonetario / Cartera | **Depósitos del sector privado en moneda extranjera** — promedio mensual del stock total (BCRA: API v4.0 / `panhis.xls`, hoja Depósitos en USD). | **Millones de USD**. | **Mensual**. Sin `NaN` en el rango disponible. | `2004-01` → actualidad | Termómetro de confianza financiera doméstica y capacidad prestable en USD. Permite distinguir **dolarización dentro del sistema** (estabilizadora, suma encajes a RIN brutas y crédito USD) de **fuga / FAE fuera del sistema** (desestabilizadora). |
| 4 | `empleo_asalariado_privado` | Laboral Dual | **Trabajadores asalariados registrados del sector privado** — SIPA (Secretaría de Trabajo / Ministerio de Capital Humano, serie **desestacionalizada** oficial; si la fuente trae ambas, guardar la desestacionalizada y documentar en el README del script). | **Miles de personas** (ej. `6250.4`). | **Mensual**. Censal, sin error muestral (~1–2 meses de rezago). | `2009-01` (o inicio oficial SIPA) → actualidad | Ancla de cantidades del empleo formal. Multiplicado por el salario real formal (`salarios_nominal / IPC`) construye la **masa salarial formal real** que empuja el consumo de hogares restringidos (*Hand-to-Mouth*) y mide holgura en la Phillips de servicios. |
| 5 | `tasa_desempleo` | Laboral Dual | **Tasa de desocupación abierta — Total 31 aglomerados urbanos** — EPH (INDEC, cuadro principal de tasas básicas del mercado de trabajo). | **Porcentaje (`%`)**, escala `0–100` (ej. `7.6`, **no** decimal `0.076`). | **Trimestral**. Volcar el dato **solo en el mes de cierre de cada trimestre** (`YYYY-03`, `YYYY-06`, `YYYY-09`, `YYYY-12`) y dejar **`NaN` en los meses intermedios** (misma convención que `pib_*`). | `2004-03` → actualidad | Ancla trimestral de holgura laboral agregada (`Okun` + Curva de Phillips de No Transables/Servicios). Al ser una serie de **cantidades** (ocupados/desocupados), no sufre el quiebre reciente de captación de ingresos de la EPH. |
| 6 | `empleo_monotributo` *(Opcional recomendada)* | Laboral Dual | **Trabajadores independientes registrados en Monotributo** (SIPA — Secretaría de Trabajo; **Monotributo puro**, excluyendo Monotributo Social si es posible para evitar saltos administrativos de altas/bajas de programas sociales; documentar el criterio exacto). | **Miles de personas** (ej. `2050.0`). | **Mensual**. | `2012-01` (o inicio oficial SIPA) → actualidad | Proxy limpio y censal del **desplazamiento laboral formal → cuentapropismo/informalidad** durante recesiones. Permite diferenciar destrucción de empleo formal que pasa a desempleo vs. la que pasa a trabajo independiente. |

### 1.3 Reglas y Alertas Estadísticas Obligatorias para `data_scripts/`

1. **NO incluir el "Salario Privado No Registrado" del INDEC como observable contemporáneo de `M6`:**
   - Tiene un **rezago estructural de ~5 meses** respecto al mes de publicación (se construye con la EPH rezagada).
   - Presenta un **quiebre de nivel sin empalme retrospectivo** en 2024–2026 atribuido a mejoras de captación de ingresos en la EPH.
   - Meterlo crudo contaminaría el filtro de Kalman (fabricando un *boom* ficticio de ingresos informales y desfasando la dinámica salarial).
2. **Emergencia estadística EPH (2015Q3–2016Q1):** En los trimestres donde el INDEC no publicó tasa de desempleo oficial, **dejar `NaN` explícito** (el filtro de Kalman de PAMPA maneja `NaN` de forma nativa). No interpolar ni rellenar con fuentes no oficiales sin documentarlo.
3. **No mezclar unidades en `m2_privado` vs. `credito_privado_ars`:** `m2_privado` ya está en `Base_de_datos.csv` en **miles de ARS**; las columnas nuevas (`credito_privado_ars`) pueden ir en **millones de ARS** (más legible) siempre que la unidad quede fija en el `README.md` del scraper y en `data/monthly_bridge.py`. En `M6`, las variables monetarias y de crédito entran en **log-diferencia real o brecha/ratio sobre PBI nominal**, por lo que un factor constante de escala no afecta la dinámica, pero **no debe cambiar nunca a lo largo de la serie histórica**.
4. **Criterio de `consolidator.py`:** Respetar la regla de `NaN` en meses intermedios para `tasa_desempleo` (igual que `pib_*`), para no sobrescribir `NaN` con ceros ni propagar valores con `ffill`.

---

## 2. Arquitectura Económica de `M6` (`TANK_BM_LAB`)

`M6` parte de la base validada de `TANK_3S` (3 sectores productivos: Primario Transable, Industria Manufacturera y No Transables/Servicios; hogares ricardianos + restringidos; bloque externo con RIN, EMBI, FAE y UIP abierta; bloque fiscal/deuda) y le agrega **dos bloques acoplados de forma parsimoniosa**:

### 2.1 Bloque Bimonetario y de Crédito (Cartera Pesos vs. Dólares)
- **Demanda real de pesos (`m_real_t`):**
  - Depende positivamente de la actividad doméstica (`y_t`), negativamente del costo de oportunidad nominal (`i_t`) y de las expectativas de depreciación/riesgo (`E_t[\Delta e_{t+1}]`, `embi_t`), más un shock estructural de **preferencia por liquidez / confianza en el peso** ($\varepsilon^m_t$).
  - Define la **brecha monetaria / velocidad de circulación (`vel_t = y_t - m_real_t`)**:
    - Cuando hay **remonetización** ($\varepsilon^m_t > 0$, sube `M2/PBI`), cae la velocidad y reduce presiones inflacionarias y cambiarias.
    - Cuando hay **huida del peso** ($\varepsilon^m_t < 0$), sube la velocidad y presiona simultáneamente la UIP (TCN/brecha) y la inflación núcleo/bienes.
- **Canal de crédito privado (`cred_ars_real_t`, `cred_usd_t`):**
  - El crédito real en pesos responde negativamente a la tasa real y al riesgo soberano (nexo Tesoro–Bancos / *crowding-out*) y positivamente a la actividad y liquidez bancaria.
  - El crédito en dólares responde a `depositos_privados_usd` (capacidad prestable en USD) y a las exportaciones/sector primario.
  - El crédito total entra como acelerador directo en la demanda agregada (`IS` de consumo durable/inversión e Industria).
- **Cartera en dólares doméstica (`dep_usd_t`) vs. Fuga (`fae_t`):**
  - Separa la dolarización **dentro del sistema bancario** (sensible a confianza/EMBI, alimenta `credito_privado_usd` y colchón de encajes) de la **formación de activos externos fuera del sistema (`FAE`)** que drena RIN y presiona la UIP.

### 2.2 Bloque de Mercado de Trabajo Dual (Formal vs. Informal)
- **Empleo asalariado formal (`n_f_t`, observado vía SIPA):**
  - Ecuación de demanda de trabajo con rigidez/costos de ajuste (persistencia en `n_{f,t-1}`), responde a la actividad urbana (`y_ind`, `y_nt`) y negativamente al salario real formal (`w_f_t`).
- **Desempleo (`u_t`, observado trimestral vía EPH) y Cuentapropismo (`n_m_t`, observado vía SIPA Monotributo):**
  - En recesiones, parte de la caída del empleo formal (`n_f_t`) va a desempleo abierto (`u_t`) y parte se absorbe vía **desplazamiento al cuentapropismo/informalidad (`n_m_t`)**, suavizando `u_t` (rasgo típico del mercado laboral argentino).
- **Salarios duales (`w_f_t` observado vs. `w_inf_t` estado latente):**
  - **`w_f_t` (formal, observado vía RIPTE):** ecuación con fuerte inercia e indexación a inflación pasada (paritarias) y respuesta moderada a la holgura laboral.
  - **`w_inf_t` (informal, variable estructural latente):** sin rigidez paritaria; responde de forma mucho más flexible y contemporánea a la actividad no transable (`y_nt_t`), a la holgura (`u_t`) y a la inflación de corto plazo. *(Queda abierta la opción de evaluar en Fase 4 si conviene mostrar o contrastar `w_inf_t` contra el índice no registrado del INDEC desfasado 2 trimestres, fuera de la verosimilitud).*
- **Acoplamiento con TANK y Curva de Phillips:**
  - La **Masa Salarial Real** ($MS_t = \theta_f (n_{f,t} + w_{f,t}) + (1-\theta_f)(n_{inf,t} + w_{inf,t})$) reemplaza al salario unitario simple dentro del consumo de los hogares *Hand-to-Mouth* (`TANK`).
  - La **Curva de Phillips de No Transables / Servicios** incorpora costos salariales formales (`w_f_t`) y holgura laboral (`u_t`), mejorando la explicación de la persistencia inflacionaria en servicios.

---

## 3. Protocolo de Validación (Ex-Post y Ex-Ante)

Antes de promover `M6` como modelo principal alternativo en la app, deberá pasar estos 4 filtros objetivos:

1. **Estabilidad y signos teóricos (unit tests en `tests/test_m6_tank_bm_lab.py`):**
   - Condición de Blanchard-Kahn satisfecha (determinancia única) y radio espectral $\rho(T) < 0.90$.
   - IRFs con signos económicamente consistentes ante: (a) shock de tasa, (b) shock de EMBI/corrida, (c) shock de demanda de pesos (remonetización), (d) shock de actividad no transable sobre empleo SIPA, monotributo y desempleo.
2. **Auditoría estadística previa de las 6 series nuevas:**
   - Correr `macro_auditor/` (ADF, KPSS, Zivot-Andrews, ACF/PACF, HP vs. Hamilton) sobre cada serie nueva antes de definir transformaciones y brechas para `dataset_maestro_m6.csv`.
3. **Validación *Ex-Post* (Descomposición Histórica):**
   - Verificar que `M6` explique con coherencia episodios clave:
     - 2023 (huida del peso + caída de `M2/PBI` + aceleración inflacionaria).
     - 2024–2026 (remonetización + despegue de `credito_privado_ars`/`usd` + recuperación asimétrica entre empleo asalariado SIPA y monotributo).
4. **Validación *Ex-Ante* (Backtest *Rolling* sin *Look-Ahead*):**
   - Comparar `M6 (TANK_BM_LAB)` vs. `TANK_3S` vs. **REM** sobre horizontes `h = 1, 2, 4` trimestres (y puente mensual `h = 1` mes) en `IPC`, `PBI`, `TCN`, `RIN` y `Salario Real`.
   - Criterio de aceptación: `M6` debe mejorar o igualar el RMSE de `TANK_3S` en las variables núcleo, además de sumar pronósticos consistentes de `M2`, `Crédito`, `Depósitos USD`, `Empleo SIPA` y `Desempleo`.

---

## 4. Hoja de Ruta por Fases (Handoff para Próximos Agentes)

- [x] **Fase 1 — Recolección de datos (`data_scripts/`):** *(Completada en commit `2bb7977`)*
  - Módulos operativos: `data_scripts/bcra_credito_depositos/`, `data_scripts/sipa_empleo/`, `data_scripts/indec_eph_desempleo/` integrados en `data_scripts/consolidator.py` y `data/Base_de_datos.csv` (`276` filas, `34` columnas, `2004-01` → `2026-12`).
  - Blindaje aplicado en `data/monthly_bridge.py`: los trimestres completos se cuentan por `ipc_m` observado (no por filas `fecha`), evitando que meses parciales en curso con solo promedios BCRA (ej. `2026-12`) cierren prematuramente un trimestre (`34/34` tests `TANK_3S` OK).
- [x] **Fase 2 — Diagnóstico y transformaciones (`macro_auditor/` + `data/monthly_bridge.py`):**
  - **Resultados de auditoría inicial (`2004-01` → `2026-12`):**
    - `log(m2_real)` (`n=274`), `log(cred_ars_real)` (`n=276`), `log(cred_usd)` (`n=276`), `log(dep_usd)` (`n=276`), `log(emp_priv)` (`n=213`, `2009-01`→`2026-09`) y `log(emp_mono)` (`n=177`, `2012-01`→`2026-09`) son **I(1)** en niveles y **estrictamente I(0) en primeras diferencias** (`ADF p <= 0.004`, `KPSS p = 0.100`).
    - `tasa_desempleo` (`n=89`, `2004-03`→`2026-09`, `NaN` en intermedios) es **estacionaria I(0) en niveles** (`ADF p = 0.016`, `KPSS p = 0.081`).
  - Puente trimestral implementado en `data/monthly_bridge.py` (`build_m6_quarterly_dataset` + `M6_EXTRA_OBS_COLUMNS`), sin alterar `dataset_maestro_ar.csv` ni `TANK_3S`.
- [x] **Fase 3 — Implementación del modelo (`models/m6_tank_bm_lab.py`):**
  - `TANKBimonetaryLaborModel` (`TANK_BM_LAB`, `N=29`, `M=27`, `K=21`) registrado en `models/__init__.py` y parámetros en `core/catalog.py` (Bloque 7).
  - Estabilidad verificada: `rho(P) = 0.8374` (cepo) y `0.8720` (sin cepo / FAE); signos de IRFs verificados (remonetización, EMBI y desplazamiento formal → monotributo).
- [x] **Fase 4 — Backtest y calibración disciplinada (`tests/test_m6_tank_bm_lab.py`):**
  - Suite dedicada (`4/4` OK) + regresión completa (`34/34` OK en `tests/test_macrolab_v3.py`).
  - **Benchmark OOS *Rolling* sin *look-ahead* (`2022Q4–2026Q3`, `M6` vs `TANK_3S`):**
    - `ipc_total`: **-1.5%** (`h=1Q`), **-1.2%** (`h=2Q`), **-0.9%** (`h=4Q`) RMSE.
    - `tcr`: **-9.8%** (`h=1Q`), **-12.0%** (`h=2Q`), **-11.5%** (`h=4Q`) RMSE.
    - `salario_real`: **-14.8%** (`h=1Q`), **-15.5%** (`h=2Q`), **-10.5%** (`h=4Q`) RMSE.
    - `reservas_netas_var`: **-5.9%** (`h=1Q`), **-9.1%** (`h=2Q`), **-10.3%** (`h=4Q`) RMSE.
    - `embi`: empatado (`+0.2%` a `+1.0%`); `pib_total`: `+8.3%` a `+9.3%` en `h=1Q/4Q`.
- [x] **Fase 5 — Integración en UI (`app_main.py`):**
  - Selector lateral habilitado con `M6: TANK-BM-LAB` individual y `Comparar TANK_BM_LAB vs TANK_3S`, más panel dedicado en Pestaña 1 (`🧬 Panel M6`) con KPIs, 2 gráficos (Bimonetario/Crédito y Laboral Dual + `w_inf` latente) y descarga CSV.
