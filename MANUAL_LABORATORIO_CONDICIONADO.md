# Manual de Buenas Prácticas: Laboratorio Contrafáctico y Pronóstico Condicionado (`SOE-TANK`)

Este documento resume **exactamente qué valor ingresar en cada campo**, en qué unidad está expresado y cómo interpretar los resultados cuando trabajás en **Pestaña 4 → Subpestaña 2 (`Laboratorio Contrafáctico / Pseudo OOS`)**.

---

## 1. Regla de Oro: ¿Cargás Sorpresas o Valores Objetivo?

El laboratorio tiene dos modos de trabajo en la matriz de shocks:

1. **Modo Directo (Check `🔄 Ajuste Secuencial Automático` DESACTIVADO):**
   - Cada número que cargás representa una **sorpresa neta** respecto a lo que el modelo ya esperaba por su propia dinámica interna.
   - *Ejemplo:* Si el modelo esperaba `30%` de inflación y cargás `eps_pi = 10`, estás inyectando `+10 pp` **por encima** de lo esperado (`~40%`).
   - *Cuándo usarlo:* Para shocks puntuales de un solo trimestre o análisis de sensibilidad pura (*"¿qué pasa si hay un desvío inesperado de X pp?"*).

2. **Modo Trayectoria Condicional (Check `🔄 Ajuste Secuencial Automático` ACTIVADO — Recomendado):**
   - Cargás directamente los **valores observados o pautas objetivo** trimestre a trimestre (`eps_e`, `eps_pi`, `eps_y`, `eps_w`).
   - Al presionar **`▶ Ejecutar Simulación del Laboratorio`**, el modelo recorre trimestre por trimestre:
     1. Lee qué esperaba tras los shocks previos (**Esperado Actualizado**).
     2. Calcula automáticamente la **Sorpresa Neta** (`Objetivo - Esperado Actualizado`).
     3. La inyecta y recalcula las expectativas para el trimestre siguiente.
   - *Cuándo usarlo:* Siempre que quieras **reproducir una trayectoria histórica real** (ej. `2025Q4–2026Q3`) o **simular un sendero futuro de política económica** (pauta cambiaria + pauta salarial).

> **Nota de flujo:** Editá todas las celdas y anclas primero; el laboratorio **no recalcula** hasta que presionás **`▶ Ejecutar Simulación del Laboratorio`**.

---

## 2. Qué ingresar en cada canal de la Matriz de Shocks

### A. Canales con soporte de Ajuste Secuencial Automático

| Canal | Qué representa | Qué cargar con **Secuencial OFF** (Sorpresa Directa) | Qué cargar con **Secuencial ON** (Valor Objetivo) |
| :--- | :--- | :--- | :--- |
| **`eps_e`** / **`eps_q`** *(Modo Real, default)* | Tipo de cambio real (UIP) | Desvío en **pp trimestrales** sobre el TCR respecto al base (no i.a., no anualizado). | **Variación % trimestral del TCR** respecto al trimestre inmediato anterior (ej. `12.7`, `-1.2`, `6.4`). |
| **`eps_e`** / **`eps_q`** *(Con check `💵 TCN Nominal` ON)* | **Tipo de Cambio Nominal (TCN)** | *(Requiere Modo Secuencial ON)* | **Variación % trimestral del TCN oficial** respecto al trimestre anterior (ej. `7.8`, `-1.2`, `6.4`). El modelo la deflacta internamente con su propia inflación trimestral proyectada (`IPCq`) para deducir la sorpresa real sobre el TCR. |
| **`eps_pi`** | Inflación (Curva de Phillips) | Desvío en **pp anualizados** respecto a la inflación esperada del modelo. | **Inflación trimestral anualizada (%)** objetivo/observada (ej. `35.3`, `43.5`). |
| **`eps_y`** | Actividad / PIB | Desvío en **pp** de la brecha del producto. | **Crecimiento del PIB i.a. (%)** objetivo/observado (ej. `2.18`, `-1.62`). |
| **`eps_w`** *(Modo Real, default)* | Salario Real / Paritaria | Desvío en **pp** de variación real interanual del salario. | **Variación i.a. del Salario Real (%)** objetivo/observada (ej. `4.38`, `-0.55`, `-4.69`). |
| **`eps_w`** *(Con check `💵 Pauta Salarial Nominal` ON)* | **Pauta Salarial Nominal** | *(Requiere Modo Secuencial ON)* | **Variación nominal trimestral (%)** del salario/RIPTE respecto al trimestre anterior (ej. `3.03` para 1% m/m). El modelo la deflacta con su propia inflación proyectada y deduce la sorpresa real i.a. |

### B. Canales adicionales con soporte de `¿Condicional?` (por variable) o shock directo

| Canal | Qué representa | Si **`¿Condicional?` = TILDADO** (Objetivo / Dato Real) | Si **`¿Condicional?` = DESTILDADO** (Shock Puro) |
| :--- | :--- | :--- | :--- |
| **`eps_agro`** | VAB Primario (`pib_agro_min`, 22% VAB) | **Crecimiento `% i.a.` observado/objetivo** (ej. `13.97`, `17.03`). | Shock físico/productivo puro (`pp`). |
| **`eps_ind`** | VAB Industrial (`pib_industria`, 15% VAB en `TANK_3S`) | **Crecimiento `% i.a.` observado/objetivo** (ej. `-5.08`, `-1.82`). | Shock de competitividad/oferta industrial (`pp`). |
| **`eps_reg`** | Tarifas y Regulados (`ipc_regulados` en `TANK_3S`) | **Inflación Regulados `% anualiz.`** (ej. `28.62`, `18.43`). | Shock tarifario puro (`pp`). |
| **`eps_i`** | Tasa de Política / BADLAR (`tasa_bcra`) | **Tasa `% TNA` observada/objetivo** (ej. `34.88`, `21.49`). | Innovación de tasa sobre regla de Taylor (`pp`). |
| **`eps_fisc`** | Resultado Fiscal Primario (`fisc_primario`) | **Superávit/Déficit primario `% PIB`** (signo `+` superávit). | Impulso fiscal expansivo (`% PIB`). |
| **`eps_embi`** | Riesgo País (`embi`) | **Nivel EMBI en `pb`** (ej. `747`, `553`; escala auto `÷100`). | Shock de prima soberana (`100 pb`). |
| **`eps_b`** | Brecha Cambiaria CCL (`brecha_ccl`) | **Brecha `%`** (ej. `5.0`, `6.0`). | Shock de brecha (`pp`). |
| **`eps_tot`** | Términos de Intercambio (`tot`) | **Índice TdI** (ej. `140.68`; reescalado auto `× 100 / tot_eq`). | Shock porcentual de TdI (`%`). |
| **`eps_res`** | Flujo de Reservas (`reservas_netas_var`) | **Variación trimestral `USD MM`** (ej. `2.01`, `2.78`). | Shock de cuenta financiera (`USD MM`). |
| **`eps_d`** | Deuda Pública / Valuación (`TANK_3S`) | *Sin condicionamiento directo en tabla; shock puro.* | Shock de valuación de Deuda/PIB (`pp PIB`). |
| **`eps_cost`** | **Energía / Tarifas / Petróleo (Oferta)** | *Sin observable directo; shock puro.* | **pp de IPC i.a.** (`+1.0 × valor` en `eps_pi` y `-0.18 × valor` en `eps_y`). |

> **Re-evaluación Causal Intra-Trimestre:** El motor re-evalúa el estado esperado **después de cada variable condicionada** dentro del mismo trimestre. Si condicionás **`eps_tot` y `eps_agro`** juntos, primero aplica el efecto de los precios internacionales (`tot`) sobre el Agro y luego calcula en `eps_agro` únicamente el **shock productivo propio del sector** (clima, cosecha, Vaca Muerta), evitando cualquier doble conteo.

---

## 3. Cómo convertir datos mensuales a trimestrales (sin errores de escala)

En Argentina, casi todos los datos de coyuntura salen mensuales (IPC, RIPTE, TCN). Al pasarlos al trimestre:

1. **Tasas de variación trimestral (`eps_e`, `eps_w` en modo nominal):**
   Usá siempre **capitalización compuesta** (no suma simple, especialmente cuando las tasas superan 2% mensual):
   $$r_{\text{trim}} (\%) = \left[(1 + r_{m1})(1 + r_{m2})(1 + r_{m3}) - 1\right] \times 100$$

2. **Tasas trimestrales anualizadas (`eps_pi`, `eps_reg`):**
   $$r_{\text{anualizada}} (\%) = \left(\left[(1 + r_{m1})(1 + r_{m2})(1 + r_{m3})\right]^4 - 1\right) \times 100$$

3. **Variables en nivel o promedio trimestral (`tcr`, `brecha_ccl`, `embi`, `tasa_bcra`, `tot`):**
   Se toma el **promedio aritmético** de los 3 meses del trimestre.

---

## 4. Anclas y Aprendizaje Dinámico: cuándo activarlos

- **Para auditar la capacidad pura del modelo (Zero Look-Ahead):**
  Dejá **desactivados** `"🎯 Activar Sendero de Metas Anunciadas"` y `"⚡ Anclas Adaptativas Endógenas"`. Así evaluás si las ecuaciones del modelo por sí solas reproducen la economía sin ayuda de metas futuras.
- **Para simular cambios de régimen futuros (2027–2028):**
  Activá el sendero de metas cuando quieras evaluar un programa con nueva ancla nominal y compará contra el baseline sin anclas.

- **Régimen Sin Cepo / FAE SPNF (`TANK_3S`) + Canal Cambiario Endógeno (UIP):** Para escenarios electorales o de estrés financiero `2025Q2–2027` (tipo `2018–2019`), cargá en la Pestaña 3 (Sandbox) el archivo `workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json` (o activá **`Régimen Sin Cepo / FAE SPNF (TANK_3S)`** en la barra lateral, `fae_open_regime = 1.0`). Esto activa simultáneamente:
  1. El drenaje endógeno de reservas por atesoramiento SPNF en Ec. 5 (`eta_fae_embi = 0.80`, `eta_fae_q = 0.11` asimétrico, `eta_fae_r = 0.035`), evitando cargar fugas manuales en `eps_res`.
  2. El **canal cambiario endógeno sin cepo** en Ec. 4 (`eta_q_embi = 0.40`, `eta_q_r = 0.02`, `eta_q_rin = 0.02`, $\rho_q = 0.76$): si dejás `eps_e` vacío, el modelo proyecta el **TCR y el TCN Oficial en pesos (`tcn_ars`) de forma 100% endógena** ante saltos de EMBI, tasa real y caída de RIN; si cargás `eps_e`, se preserva intacta la exogeneidad.
- **Bandas Cambiarias y Escalera de Reacción (`🛡️` opcional en Pestaña 4):** Permite modelar techos explícitos en pesos (indexados a $\pi_{t-1}$ o crawling fijo), reordenar la respuesta del BCRA (`Tasa` vs. `Venta de RIN`) y comparar en un clic los dos desenlaces posibles al agotarse las reservas (`Soltar TC` vs. `Reimponer Cepo`). Funciona tanto con `eps_e` libre (presión 100% endógena) como con shocks `eps_e` de intento de corrida, mostrando el **TCN Oficial Derivado (`tcn_ars`)** en la barra superior, en la bitácora y en el Excel.

---

## 5. Checklist rápido para leer el Excel Completo del Laboratorio (`.xlsx`)

Al presionar **`📥 Descargar Excel Completo del Laboratorio (20 Variables + Errores + Kalman) (.xlsx)`**, revisá las hojas en este orden:

1. **`Auditoria_Secuencial`:** Verificá `Esperado Actualizado`, `Objetivo Cargado` y `Sorpresa Neta Inyectada` canal por canal (con re-evaluación intra-trimestre).
2. **`Proyeccion_{modelo}` vs `Observado` vs `Baseline_{modelo}`:** Contienen las **20 variables completas** (`pib_total`, `pib_agro_min`, `pib_industria`, `pib_no_transable`, los **5 bloques de IPC**, `tcr`, `brecha_ccl`, `tasa_bcra`, `embi`, `fisc_primario`, `tot`, `salario_real`, `reservas_netas_var`, `rin_stock_bn`, `deuda_pib`, `m2_real_var`).
3. **`Errores_Sim_vs_Obs`:** Matriz directa `Proyectado − Observado` en las 20 variables para identificar qué ecuación o sector concentra el desvío en cada trimestre.
4. **`Kalman_Shocks_Sigma` y `Kalman_Shocks_Nat`:** Shocks estructurales que el Filtro de Kalman extrae de los datos reales observados (en desvíos estándar `σ` y en unidades naturales), ideales para contrastar contra **`Shocks_Cargados`**.
5. **`Kalman_Descomp_PIB` y `Kalman_Descomp_IPC`:** Contribución exacta de cada shock estructural al crecimiento del PIB y a la inflación en la ventana evaluada.
6. **`Metricas_OOS`** (y **`Mensualizado_OOS`** si elegiste frecuencia mensual en la barra lateral).
