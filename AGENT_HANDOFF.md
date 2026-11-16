# AGENT_HANDOFF.md: DOCUMENTO MAESTRO DE CONTINUIDAD, ARQUITECTURA Y AUDITORÍA
### Protocolo de Traspaso Técnico para Futuros Agentes de Inteligencia Artificial y Líderes de Desarrollo
**Repositorio:** `coclaudf/pampa-macrolab`  
**Rama Activa:** `main`  
**Versión del Sistema:** `PAMPA-MacroLab v3.4` (Edición Argentina — Frecuencia Dual Mensual/Trimestral)  
**Última Actualización:** Noviembre de 2026  
**Estado de Tests:** **25/25 tests pasando** (`tests/test_macrolab_v3.py`)

---

## 1. OBJETIVO PRIMORDIAL DEL PROYECTO

`PAMPA-MacroLab` es una plataforma computacional y econométrica de vanguardia diseñada para la **evaluación rigurosa de políticas económicas, contrastación de escenarios prospectivos, simulación de shocks contrafácticos y pronóstico fuera de muestra** en la economía argentina.

### Pilares Rectores de Diseño:
1. **Modelos de Vanguardia y Nivel Profesional:**
   El laboratorio no implementa simplificaciones de juguete; opera con modelos basados en el estado del arte de bancos centrales y academia (Semi-estructural QPM, modelos Two-Agent New Keynesian TANK, y Heterogeneous-Agent HANK-Lite en espacio de estados).
2. **Respeto a las Reglas Consensuadas de la Disciplina:**
   Todo modelo debe respetar las identidades contables duras (Balanza de Pagos, restricción fiscal consolidada Tesoro-BCRA, identidad sectorial $0.22 \cdot \text{Agro/Min} + 0.78 \cdot \text{No Transable} = \text{PIB Total}$), la condición de estabilidad de punto de silla de Blanchard-Kahn (1980), el Principio de Taylor ($\phi_\pi > 1.0$) y la neutralidad del dinero de largo plazo.
3. **Capacidad Explícita de Relajar Supuestos (Sin "Tirar Humo"):**
   Cuando un supuesto estándar es insuficiente para capturar la realidad argentina (e.g. credibilidad perfecta o ajuste pasivo de salarios), el modelo **permite relajarlo de forma explícita, transparente y parametrizable desde la interfaz** (aprendizaje adaptativo bayesiano ante la Crítica de Lucas, segunda vuelta paritaria, agentes Hand-to-Mouth), sin trucos ocultos en el código.
4. **Frecuencia Dual Sin Ruptura Estructural (`v3.4`):**
   La ingesta canónica proviene directamente de la base mensual actualizada por el usuario (`data/Base_de_datos.csv`, `2004-01` al presente). Los modelos estructurales mantienen su rigor trimestral en espacio de estados, mientras `data/monthly_bridge.py` resuelve automáticamente agregación, fórmulas faltantes, nowcasting por EMAE y desagregación mensual consistente de las proyecciones.
5. **Interactividad y Control Total del Usuario:**
   El economista debe poder "jugar" con el sistema, modificar parámetros, cargar nuevas versiones mensuales de `Base_de_datos.csv` (o actualizarlas en GitHub), alternar ventanas históricas (`2020Q1+`, `2016Q1+`, `2005Q1+`) y auto-calibrar estados latentes con el Filtro de Kalman, sin depender de programadores para alterar el código fuente.

---

## 2. LÍNEA DE TIEMPO DE LA EVOLUCIÓN DEL SISTEMA

```
[Contacto Inicial: v3.0]
   │
   ├─► HITO 1: Auditoría Integral y Diagnóstico Red Team
   │    • Descubrimiento de parámetros acotados artificialmente (np.clip) en QPM, TANK y HANK-Lite.
   │    • Detección de atenuación artificial en la regla de Taylor y suma de Phillips < 1.
   │    • Identificación de amortiguación no informada en el solver Klein-QZ (blindaje espectral).
   │
   ├─► HITO 2: Auditoría del Shock Diciembre 2023 y Coeficientes de Theil Débiles
   │    • Explicación metodológica del Theil débil en el Plan Dic-2023: desfasaje de media (mean bias)
   │      por anclaje a niveles pasados frente a un salto inflacionario con ajuste fiscal del 5% del PIB.
   │    • Implementación del botón de auto-calibración causal mediante Filtro de Kalman adaptativo.
   │    • Incorporación del estadístico Theil U2 (1966) relativo a caminata aleatoria (Random Walk).
   │
   ├─► HITO 3: Debate Público de Devaluación Nominal (+18%) y Canales Estructurales
   │    • Incorporación del canal de devaluación nominal oficial ('eps_e') y su descomposición:
   │      ΔTCR = Δe - Δπ, impacto en costos importados y erosión salarial transitoria.
   │    • Introducción de la segunda vuelta de pugna distributiva/paritaria (κ_w > 0) en las Phillips.
   │    • Implementación del mecanismo endógeno de aprendizaje adaptativo de credibilidad (Crítica de Lucas).
   │    • Demostración cuantitativa: Hipótesis Cohan (Credibilidad 1.0) vs. Estándar Argentino (Credibilidad 0.30).
   │
   ├─► HITO 4: Tarjetas Interactivas de Diagnóstico Clínico en Pantalla
   │    • Tarjeta de Estabilidad y Blanchard-Kahn en Tab 2 (alerta de Taylor e inestabilidad espectral).
   │    • Tarjeta de Pronóstico Theil U1/U2 en Tab 3 (explica desfasajes de nivel y guía de perillas).
   │
   ├─► HITO 5: Congelamiento de Modelos y Suite de Tests (v3.3)
   │    • Congelamiento explícito del modelo Poskeynesiano (M5) para concentrarse en la triada estándar.
   │    • Cobertura completa de tests unitarios: 23/23 -> 24/24 tests pasando (soporte nativo de NaNs).
   │
   └─► HITO 6: Base Mensual Real (`Base_de_datos.csv`), Puente EMAE y Vista Mensual (v3.4)
        • Integración directa de `data/Base_de_datos.csv` (274 meses: 2004-01 a 2026-10) como fuente canónica.
        • Nuevo módulo `data/monthly_bridge.py`: lectura tolerante (`;` + miles `,`), normalización de `brecha_ccl`
          (decimal -> pp), mapeo `tasa_bcra = tasa_badlar`, cierre de `fisc_primario` vía PIB corriente (`EMAE × IPC`),
          puente sombra OLS `EMAE -> PIB`, y corrección estricta de la identidad contable `0.22·Agro + 0.78·NT = PIB`.
        • Auto-sincronización hacia `data/dataset_maestro_ar.csv` cuando `Base_de_datos.csv` es más reciente.
        • Desagregación mensual PCHIP conservadora de compuestos/medias en Tab 1 + contraste con REM BCRA.
        • Respaldo por Filtro de Kalman (`fill_trailing_nans_with_kalman`) para eliminar `nan%` en KPIs y gráficos.
        • Selector de profundidad histórica en Tab 9 (`2020Q1`, `2016Q1`, `2005Q1`) y panel de auditoría de fórmulas.
```

---

## 3. ARQUITECTURA TÉCNICA DEL REPOSITORIO

```text
pampa-macrolab/
├── AGENT_HANDOFF.md           # [ESTE ARCHIVO] Manual de continuidad y directivas para agentes
├── SPEC_TEORICA_AR.md         # Especificación matemática, puente mensual-trimestral y espacio de estados
├── MANUAL_DE_USUARIO.md       # Guía paso a paso para el usuario final en Streamlit
├── README.md                  # Portada pública y badge de estado
├── requirements.txt           # Dependencias de Python (SciPy, Streamlit, Pandas, Plotly, OpenPyXL)
│
├── core/                      # Núcleo analítico desacoplado del frontend
│   ├── base_model.py          # Clase abstracta BaseDSGEModel y contrato de matrices
│   ├── solver.py              # Solucionador QZ de Klein (2000) y cálculo de IRFs
│   ├── backtest.py            # Backtest pseudo OOS, Theil U1/U2, bucle adaptativo de credibilidad
│   ├── scenarios.py           # Shocks canónicos (incluye eps_e) y mapeo semántico
│   ├── diagnostics.py         # Tarjetas diagnósticas: Blanchard-Kahn, Taylor y Theil OOS
│   ├── kalman.py              # Filtro de Kalman causal para extracción de tendencias latentes (soporta NaN)
│   ├── tournament.py          # Torneo de modelos y combinación bayesiana BMA
│   ├── bayesian.py            # Estimación MAP y algoritmo Metropolis-Hastings MCMC
│   └── catalog.py             # Diccionario maestro de parámetros, priors y steady-states
│
├── models/                    # Implementaciones de las escuelas macroeconómicas
│   ├── m1_qpm.py              # Escuela 1: QPM-AR (Semi-estructural estándar BCRA/FMI)
│   ├── m2_soe_multisector.py  # Escuela 2: SOE-Multi (Economía pequeña abierta 3 sectores)
│   ├── m3_tank.py             # Escuela 3: TANK-AR (Two-Agent New Keynesian)
│   ├── m4_hank_lite.py        # Escuela 4: HANK-Lite (Bimonetarismo y saldos reales)
│   └── m5_pk_sfc_kalecki.py   # Escuela 5: PK-SFC (Estructuralista / CONGELADO — NO MODIFICAR)
│
├── data/                      # Series y datos (Ingesta Dual Mensual -> Trimestral)
│   ├── Base_de_datos.csv      # [FUENTE CANÓNICA MENSUAL] 21 cols., delimitada por ';', 2004-01 a 2026-10+
│   ├── monthly_bridge.py      # [NUEVO v3.4] Parser, fórmulas, puente EMAE, identidad 0.22/0.78 y desagregador PCHIP
│   ├── dataset_maestro_ar.csv # 15 series maestras trimestrales (auto-generado/sincronizado desde Base_de_datos.csv)
│   ├── dataset_loader.py      # Cargador robusto, normalizador (acepta CSV mensual o trimestral) y auto-sync
│   └── audit_macro_pampa.xlsx # Pack Excel de auditoría en 6 hojas generado desde scripts/export_audit_pack.py
│
├── docs/                      # Informes técnicos históricos de auditoría
│   ├── INFORME_AUDITORIA_INDEPENDIENTE.md  # Dictamen exhaustivo Red Team (Nov 2026)
│   └── calibration_report.md               # Reporte de calibración supervisada
│
├── tests/                     # Suite de pruebas automatizadas
│   └── test_macrolab_v3.py    # 25 pruebas unitarias exhaustivas (incluye puente mensual y NaNs)
│
└── app_main.py                # Interfaz de usuario interactiva en Streamlit (10 pestañas + Vista Mensual)
```

---

## 4. INTEGRACIÓN DE `data/Base_de_datos.csv` Y DECISIONES CRÍTICAS DE INGENIERÍA (`v3.4`)

Todo agente que trabaje con datos futuros debe conocer **exactamente** cómo se procesa la base mensual:

1. **Formato del Archivo Crudo (`data/Base_de_datos.csv`):**
   - Delimitador `;`, coma como separador de miles en números (ej. `234,043.62`), punto decimal y eventuales `;` finales en filas (descartados automáticamente al eliminar columnas `Unnamed:*`).
   - El usuario irá actualizando `data/Base_de_datos.csv` directamente en GitHub a medida que salgan nuevos datos mensuales o trimestrales del INDEC/BCRA/AIF.
   - Al iniciar la app o llamar `load_or_create_master_dataset()`, si `mtime(Base_de_datos.csv) > mtime(dataset_maestro_ar.csv)`, se re-sincroniza automáticamente `dataset_maestro_ar.csv`. En Tab 9 también puede subirse un nuevo `.csv` mensual que sobrescribe `data/Base_de_datos.csv` y recalcula todo en caliente.

2. **Reglas de Negocio y Anomalías Detectadas y Corregidas Automáticamente (`data/monthly_bridge.py`):**
   - **Tasa de Política Monetaria (`tasa_bcra`):** El usuario decidió unificar en **`tasa_badlar`** (% TNA, serie larga continua 2004–2026). El puente mapea `tasa_bcra = tasa_badlar` y la agrega por promedio simple trimestral.
   - **Escala de `brecha_ccl`:** En `Base_de_datos.csv`, la brecha vino cargada en proporción decimal (`0.05` = 5%, pico `1.61` en 2023). Si `max(|brecha_ccl|) <= 5.0`, `load_monthly_dataset` multiplica automáticamente por `100.0` para respetar la escala en puntos porcentuales (`pp`) de los modelos DSGE y `STEADY_STATE_DEFAULTS`.
   - **Inconsistencia Contable en `pib_no_transable` cruda:** Se auditó que la columna `pib_no_transable` del CSV crudo violaba la identidad contable $\text{PIB}_{\text{total}} = 0.22 \cdot \text{PIB}_{\text{agro}} + 0.78 \cdot \text{PIB}_{\text{no transable}}$ en 85 de 86 trimestres (desvío máximo `18.46 pp`, p. ej. `2025Q2`: PIB Total `6.52%`, Agro `4.81%`, pero CSV NT `19.08%` vs. identidad real `7.00%`). Para evitar que `SOE_MULTI` y el resto del sistema reciban series contablemente incompatibles, `aggregate_monthly_to_quarterly` recalcula siempre:
     $$\text{pib\_no\_transable}_t = \frac{\text{pib\_total}_t - 0.22 \cdot \text{pib\_agro\_min}_t}{0.78}$$
     y registra la auditoría en `monthly_audit`.
   - **Resultado Primario (`fisc_primario`, % PIB):** `Base_de_datos.csv` provee el flujo mensual base caja AIF de Nación a precios corrientes y el PIB trimestral corriente (`pib_corriente`, repetido en los 3 meses del trimestre). Se suman los 3 flujos mensuales del trimestre y se divide por `pib_corriente`. Para trimestres sin `pib_corriente` oficial (ej. `2026Q3`), se completa el PIB nominal mediante puente i.a.:
     $$\text{PIB}^{\text{corr}}_t = \text{PIB}^{\text{corr}}_{t-4} \cdot \left(\frac{\text{EMAE}_t}{\text{EMAE}_{t-4}}\right) \cdot \left(\frac{\overline{\text{IPC}}_t}{\overline{\text{IPC}}_{t-4}}\right)$$
     (arrojando `+0.55% PIB` para `2026Q3`).
   - **Puente Sombra `EMAE → PIB` para Trimestres Rezago:** Cuando `pib_total` es `NaN` en un trimestre completo con EMAE observado (ej. `2026Q3`), se estima mediante OLS sobre la muestra histórica válida (`pib_total = a + b · EMAE_a/a`, $r \approx 0.9923$, arrojando `-1.62%` en `2026Q3`), y `pib_agro_min` se proyecta con AR(1)+EMAE+ToT (`+5.57%` en `2026Q3`), marcando su trazabilidad como estimado en Tab 1 y Tab 9.
   - **Expectativas REM (`rem_ipc_exp`):** Mantenidas estrictamente como **benchmark observacional** en la Vista Mensual de Tab 1 (`dif_vs_rem_pp`), sin forzar el ancla de los modelos estructurales.
   - **Trimestres Parciales (`2026-10` en adelante):** Los meses sueltos de un trimestre aún abierto (`< 3` meses) **no** crean un trimestre artificial incompleto en el modelo trimestral (para no sesgar estacionalidades ni variaciones de PIB), pero **sí** se inyectan como observaciones reales (`origen = "Observado (Trim. Parcial)"`) en el módulo mensual de Tab 1 (`disaggregate_quarterly_forecasts_to_monthly`).
   - **Protección contra `nan%` en Interfaz:** `fill_trailing_nans_with_kalman(df_hist, comp_forecast)` completa cualquier `NaN` residual de cola usando el promedio ponderado por BMA de `y_filt_all` (con alineación de cola si `comp_forecast` usó una ventana más corta como `2024Q1+`) y etiqueta las celdas completadas con `(Est.)`.

---

## 5. DELIMITACIÓN EPISTEMOLÓGICA DE LAS ESCUELAS

1. **Triada Mainstream (`QPM_AR`, `TANK_AR`, `HANK_LITE`) + Multisectorial (`SOE_MULTI`):** Núcleo activo de calibración, Kalman y proyecciones.
2. **Heterodoxa (`PK_SFC`, `models/m5_pk_sfc_kalecki.py`):** **CONGELADA.** Prohibido modificar ecuaciones o parámetros sin orden explícita del usuario.

---

## 6. EXPERIMENTO DE REFERENCIA: SHOCK DEVALUATORIO (+18%) Y CRÍTICA DE LUCAS

1. **Hipótesis Mainstream de Credibilidad Plena ("Tesis Cohan" / Metas Creíbles):** `adaptive_anchors = False`, `credibility_weight = 1.0`. Impacto de precios inmediato $+8.1\text{ pp}$, convergencia suave a meta en $T+4$ ($+6.7\text{ pp}$ transitorios) reteniendo 70% de ganancia real de TCR.
2. **Hipótesis Empírica Argentina (Credibilidad Imperfecta y Segunda Vuelta Paritaria):** `adaptive_anchors = True`, `credibility_weight = 0.30` o `0.50`:
   $$\pi_{t+1}^{\text{meta}} = \pi_t^{\text{meta}} + 0.35 \cdot (1 - \omega) \cdot (\pi_t - \pi_t^{\text{meta}})$$
   La aceleración salarial ($\kappa_w > 0$) lleva la inflación en $T+4$ a $+12.87\text{ pp}$ sobre el baseline.

---

## 7. PROTOCOLO OPERATIVO PARA EL AGENTE QUE RETOME ESTE CÓDIGO

1. **Entorno Virtual de Ejecución:**
   ```bash
   /home/antigravity/.venv_audit/bin/python
   /home/antigravity/.venv_audit/bin/pytest tests/test_macrolab_v3.py -v
   ```
   Asegúrate de que los **25/25 tests** sigan pasando antes y después de cualquier cambio.
2. **Smoke Check Interactivo de la UI (Streamlit AppTest):**
   ```bash
   /home/antigravity/.venv_audit/bin/python -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app_main.py', default_timeout=60).run(); assert not at.exception"
   ```
3. **Reglas de Oro del Código:**
   - 🚫 **PROHIBIDO introducir `np.clip` o acotamientos ciegos en matrices estructurales** que dejen inertes los sliders de la interfaz.
   - 🚫 **PROHIBIDO tocar `models/m5_pk_sfc_kalecki.py`** sin directiva expresa del usuario.
   - 🚫 **PROHIBIDO alterar el esquema de 15 columnas (`MASTER_COLUMNS`) o las 6 salidas clave (`KEY_OUTPUT_SPECS`)** sin actualizar todos los contratos y tests.
   - ✅ **Al actualizar `data/Base_de_datos.csv`:** al completarse `2026-11` y `2026-12` nacerá `2026Q4` completo; verificar si corresponde actualizar `SCENARIOS_2026Q4_2028Q4` y el corte base de tests cuando el horizonte avance a `2027Q1+`.
4. **Actualización Obligatoria:**
   Cualquier cambio estructural o de datos debe reflejarse en `AGENT_HANDOFF.md` y [`SPEC_TEORICA_AR.md`](SPEC_TEORICA_AR.md).

---

## 8. BACKLOG Y PRÓXIMAS ITERACIONES SUGERIDAS

1. **Desplazamiento Dinámico del Horizonte de Escenarios (`2026Q4+` → `2027Q1+`):**
   Cuando `data/Base_de_datos.csv` complete `2026-12`, parametrizar dinámicamente las etiquetas de escenarios y períodos de `tests/test_macrolab_v3.py` respecto a `last_complete_quarter`.
2. **Calibración Extendida (`2005Q1–2026Q3`):**
   Aprovechar la nueva disponibilidad de 87+ trimestres limpios en Tab 9 para ofrecer estimación bayesiana/MAP comparada entre regímenes (2005–2015, 2016–2023, 2024–actual).
3. **Optimización con `st.fragment`:**
   Envolver el explorador mensual de Tab 1 y los editores de Tab 9 en `@st.fragment` para evitar re-renderizados completos al cambiar únicamente el indicador mensual visualizado.
