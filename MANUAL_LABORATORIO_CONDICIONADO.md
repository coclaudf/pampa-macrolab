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

### B. Otros canales exógenos (funcionan como shocks directos en ambos modos)

| Canal | Qué representa | Unidad a ingresar |
| :--- | :--- | :--- |
| **`eps_cost`** | **Energía / Tarifas / Petróleo (Oferta)** | **pp de inflación anualizada** de impacto directo por costos (ej. `+10.0` o `+14.0`). Internamente suma `+1.0 × valor` en inflación y resta `-0.18 × valor` en actividad (`eps_y`) para capturar el efecto estanflacionario sobre el ingreso disponible sin tocar `eps_pi`. |
| **`eps_i`** | Política Monetaria (Regla de Taylor) | **pp** de tasa nominal anualizada sobre la regla del BCRA (ej. `+5.0` = suba de tasa de 500 pb). |
| **`eps_fisc`** | Política Fiscal Primaria | **pp del PIB** sobre el resultado primario (signo según convención del modelo; ver signo en el editor). |
| **`eps_embi`** | Riesgo País (EMBI) | **100 pb** o **pb** según escala del canal (revisar valores de referencia en el editor). |
| **`eps_b`** | Brecha Cambiaria CCL | **pp** de desvío sobre la brecha financiera. |
| **`eps_tot`** | Términos de Intercambio | **pp** de desvío del índice de TdI respecto a su equilibrio. |
| **`eps_res`** | Cuenta Financiera / Reservas | **USD miles de millones (bn)** de flujo neto trimestral de reservas. |

---

## 3. Cómo convertir datos mensuales a trimestrales (sin errores de escala)

En Argentina, casi todos los datos de coyuntura salen mensuales (IPC, RIPTE, TCN). Al pasarlos al trimestre:

1. **Tasas de variación trimestral (`eps_e`, `eps_w` en modo nominal):**
   Usá siempre **capitalización compuesta** (no suma simple, especialmente cuando las tasas superan 2% mensual):
   $$r_{\text{trim}} (\%) = \left[(1 + r_{m1})(1 + r_{m2})(1 + r_{m3}) - 1\right] \times 100$$
   - *Ejemplo 1% mensual parejo:* $((1.01)^3 - 1)\times 100 = \mathbf{3.03\%}$ (a 1% mensual, la suma simple `3.00%` es un proxy aceptable; a 5% mensual, la diferencia es importante: compuesto `15.76%` vs simple `15.0%`).

2. **Tasas trimestrales anualizadas (`eps_pi`):**
   $$r_{\text{anualizada}} (\%) = \left[(1 + r_{m1})(1 + r_{m2})(1 + r_{m3})\right]^4 - 1 \times 100$$
   - *Ejemplo 2% mensual parejo:* $((1.02)^3)^4 - 1 = (1.02)^{12} - 1 = \mathbf{26.82\%}$.

3. **Variables en nivel o promedio trimestral (`tcr`, `brecha_ccl`, `embi`, `tasa_bcra`):**
   Se toma el **promedio aritmético** de los 3 meses del trimestre.

---

## 4. Anclas y Aprendizaje Dinámico: cuándo activarlos

- **Para auditar la capacidad pura del modelo (Zero Look-Ahead):**
  Dejá **desactivados** `"🎯 Activar Sendero de Metas Anunciadas"` y `"⚡ Anclas Adaptativas Endógenas"`. Así evaluás si las ecuaciones de `SOE-TANK` por sí solas reproducen la economía sin "ayuda" de metas futuras.
- **Para simular cambios de régimen futuros (2027–2028):**
  Activá el sendero de metas cuando quieras evaluar un programa con nueva ancla nominal (por ejemplo, convergencia de inflación meta o nuevo equilibrio de TCR) y compará contra el baseline sin anclas.

---

## 5. Checklist rápido para leer el Excel descargado (`.xlsx`)

Al presionar **`📥 Descargar Estimaciones del Laboratorio (.xlsx)`**, revisá las hojas en este orden:

1. **`Auditoria_Secuencial`:** Verificá que `Esperado Actualizado + Sorpresa Neta Inyectada = Objetivo Cargado (Real i.a.)`. En `eps_w` nominal, chequeá la columna `Detalle` (`Nom X% / IPCq Y%`) para validar el deflactor endógeno que usó el modelo.
2. **`Proyeccion_SOE_TANK` vs `Observado`:** Compará trimestre a trimestre niveles y puntos de giro.
3. **`Baseline_Sin_Shocks`:** Contrastá cuánto cambió la trayectoria gracias a los shocks cargados frente al modelo ciego.
4. **`Metricas_OOS`:** Mirá primero **Acierto Dirección (%)** y **Theil U1** (< 0.30 es bueno), y luego el desglose de **RMSE por variable** para detectar exactamente qué ecuación concentra el desvío.
