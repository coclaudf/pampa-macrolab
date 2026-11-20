# AGENT_HANDOFF.md: DOCUMENTO MAESTRO DE CONTINUIDAD, ARQUITECTURA Y AUDITORÍA
### Protocolo de Traspaso Técnico para Futuros Agentes de Inteligencia Artificial y Líderes de Desarrollo
**Repositorio:** `coclaudf/pampa-macrolab`  
**Rama Activa:** `main`  
**Versión del Sistema:** `PAMPA-MacroLab v3.5` (Edición Argentina — Estándar INDEC Cuadro 8, Equilibrios Empíricos y Frecuencia Dual)  
**Última Actualización:** Noviembre de 2026  
**Estado de Tests:** **28/28 tests pasando** (`tests/test_macrolab_v3.py`) + `AppTest` multi-modo (`TANK_MS`, `TANK_3S`, `TANK_AR`)

### Registro Reciente (Noviembre 2026)
- **Expansión Completa de `TANK_3S` (`models/m3_tank_3sector.py`, $N=20, M=19, K=14$) y 28 Columnas Mensuales (`data/Base_de_datos.csv` → 21 Columnas Maestras `data/dataset_maestro_ar.csv`):**
  1. **Base de Datos y Diccionario:** Se integraron 5 nuevas series trimestrales (`ipc_bienes`, `ipc_servicios`, `rin_stock_bn`, `deuda_pib`, `m2_real_var`) y el puente OLS `ipi_manufacturero → pib_industria` ($r=0.9958$), documentadas exhaustivamente en [`docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md`](docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md).
  2. **Arquitectura `TANK_3S` ($N=20, M=19, K=14$, sin modificar `TANK_MS` ni `TANK_AR`):** Desdobla el VAB en Servicios Puros ($63\%$, `y_serv` con arrastre manufacturero B2B `G[0,13]=-0.20` y sensibilidad salarial HtM `0.50*lam`), Industria Manufacturera ($15\%$, `y_ind` con competitividad rezagada `eta_ind_q`) y Primario Exportador ($22\%$, `y_prim`); filtra directamente en Kalman **5 observables de inflación** (`ipc_total`, `ipc_nucleo`, `ipc_regulados`, `ipc_bienes` $\to \pi_t$, `ipc_servicios` $\to \pi_{nt}$); incorpora **cierre Stock-Flujo** de Deuda/PIB (`d_pib`, shock `eps_d`) y Stock de RIN (`rin_stock`) con feedback a EMBI y UIP; y calibra el ancla neutral de BADLAR (`max(r_neutral - 3.0, 1.5)`) y la elasticidad crediticia (`0.45 * alpha_r`).
  3. **Laboratorio OOS (Pestaña 4), Diagnóstico Kalman y Validación Rolling OOS + Diebold-Mariano (`core/oos_validation.py`, Pestaña 5):**
     - Re-evaluación causal intra-trimestre después de **cada** variable condicionada (`if _dirty_intra_q:`) y escala exacta `100 / tot_eq` en `eps_tot`, eliminando el doble conteo entre `eps_tot` y `eps_agro`.
     - `PseudoOOSResult` expone `dict_extended_paths` y `df_observed_extended` con las **20 variables numéricas completas**.
     - Nuevos paneles interactivos en Pestaña 4: **`📊 Variables Desagregadas del Laboratorio (20 Series)`**, **`🔬 Diagnóstico Kalman de la Ventana OOS`** (Top shocks `|z| >= 1.5σ`, tablas en `σ` y naturales, descomposición de PIB e IPC) y **`📅 Proyección Mensualizada del Laboratorio OOS`**, más exportación completa a Excel de 11 hojas (incluyendo `Errores_Sim_vs_Obs` y 4 hojas de Kalman) y exportación de diagnóstico Kalman en Pestaña 7.
     - Nuevo módulo `core/oos_validation.py` conectado en Pestaña 5 con validación Rolling-Window OOS expansiva ($h \in \{1,2,4,8\}$) y test **Diebold-Mariano (corrección HLN 1997)**.
- **Activación y Paridad Integral de `TANK_MS` (`models/m3_tank_multisector.py` & `app_main.py`):** Se activó el modelo **TANK-2S Multisectorial (`TANK_MS`, $N=13, M=12, K=11$)** como evolución natural de `TANK_AR` desdoblando el VAB en Transable Agro/Energía/Minería ($\omega_{\text{prim}}=22\%$) y No Transable HtM ($78\%$).
- **Respaldo y Modo Exclusivo `SOE-TANK` (`backups/app_main_17-11-26.py` & `app_main.py`):** Se guardó copia íntegra previa en `backups/app_main_17-11-26.py`. Se refuncionalizó `app_main.py` para operar con `SOE-TANK` (`TANK_AR`), eliminando controles duplicados (`hist_tail`) y agregando botón de descarga en Excel (`.xlsx`) en el Laboratorio OOS (`Observado`, `Metricas_OOS`, `Auditoria_Secuencial`, `Shocks_Cargados` y hojas por modelo). *Pendiente de auditoría con el usuario vía Excel:* revisar la velocidad de recuperación del PIB en `TANK_AR` / `TANK_MS` (`ay_lag_t`) y calibrar específicamente `TANK_MS` contra las series sectoriales `pib_agro_min` y `pib_no_transable`.
- **Persistencia empírica de brecha de producto (`m1_qpm.py` / `m2_soe_multisector.py`):** Se relajó el tope `ay_scale` de `0.58 → 0.75` en `QPM_AR` y de `0.54 → 0.62` en `SOE_MULTI` con base en la persistencia empírica AR(1) del PIB (`~0.687` muestra completa), evitando rebotes artificiales en V en un solo trimestre y preservando la convergencia asintótica `T+16 < 0.40`.
- **Laboratorio OOS con ejecución diferida y ajuste secuencial de expectativas (`app_main.py`):** La Subpestaña 2 de Pestaña 4 ya no recalcula al editar celdas; incorpora el botón único **`▶ Ejecutar Simulación del Laboratorio`** y el check **`🔄 Ajuste Secuencial Automático de Expectativas`**, que interpreta valores cargados en `eps_q`, `eps_pi` o `eps_y` como objetivos totales y deduce paso a paso las sorpresas netas recalculando expectativas tras cada trimestre previo (con tabla de auditoría).
- **Controles globales de frecuencia, períodos y ejes (`app_main.py`):** Selector global Trimestral / Mensual (Anualizada i.a. y Mensualizada m/m), inicio de historia visible, fin de proyección visible (reflejado en tarjetas KPI) y rango manual de eje Y.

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
   ├─► HITO 6: Base Mensual Real (`Base_de_datos.csv`), Puente EMAE y Vista Mensual (v3.4)
   │    • Integración directa de `data/Base_de_datos.csv` (274 meses: 2004-01 a 2026-10) como fuente canónica.
   │    • Nuevo módulo `data/monthly_bridge.py`: lectura tolerante (`;` + miles `,`), normalización de `brecha_ccl`
   │      (decimal -> pp), mapeo `tasa_bcra = tasa_badlar`, puente sombra OLS `EMAE -> PIB`,
   │      y corrección estricta de la identidad contable `0.22·Agro + 0.78·NT = PIB`.
   │    • Auto-sincronización hacia `data/dataset_maestro_ar.csv` y desagregación mensual PCHIP + contraste REM.
   │    • Respaldo por Filtro de Kalman (`fill_trailing_nans_with_kalman`) para eliminar `nan%` en KPIs y gráficos.
   │    • Selector de profundidad histórica en Tab 9 (`2020Q1`, `2016Q1`, `2005Q1`) y panel de auditoría de fórmulas.
   │
   └─► HITO 7: Estándar INDEC Cuadro 8 ÷ 4, Equilibrios Empíricos y Convergencia Kalman (v3.5)
        • Corrección metodológica crítica en `fisc_primario`: `pib_corriente` proviene de INDEC Cuadro 8 (tasas anualizadas = 4× PIB trimestral). Se divide por 4 y se aplica Acumulado Móvil 4 Trimestres (`4Q LTM`) sobre pares válidos desde `2004Q1` para neutralizar la estacionalidad del aguinaldo/SAC (`2025Q4 = 1.38%`, `2026Q3 = 1.31%`).
        • Calibración de `STEADY_STATE_DEFAULTS` + `estimate_empirical_steady_states()` alineada con `Base_de_datos.csv` (`tot_eq=136.8`, `tcr_eq=116.7`, `pib_pot=2.2%`, `pi_meta=14.0%`, `embi_eq=550 pb`, `superavit_eq=1.35%`), más auto-migración por `STEADY_STATE_VERSION = "v3.5_cuadro8"`.
        • Corrección de cotas obsoletas del Kalman en `core/backtest.py` (`tot_tr` [70, 180], `tcr_tr` [60, 190]) que recortaban índices `2004=100` reales.
        • Tab 1 activa por defecto `"🧭 Convergencia Gradual Adaptativa (Kalman)"` y `core/forecasting.py` aplica `OBSERVABLE_DOMAIN_FLOORS` (`brecha_ccl >= 0.0`, `embi >= 150 pb`) exclusivamente post-proyección sin alterar matrices ni IRFs.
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
│   ├── forecasting.py         # Motor de proyección multi-escenario, fan charts y pisos de dominio post-proyección
│   ├── backtest.py            # Backtest pseudo OOS, Theil U1/U2, ancla adaptativa Kalman y aprendizaje
│   ├── scenarios.py           # Shocks canónicos (incluye eps_e) y mapeo semántico
│   ├── diagnostics.py         # Tarjetas diagnósticas: Blanchard-Kahn, Taylor y Theil OOS
│   ├── kalman.py              # Filtro de Kalman causal para extracción de tendencias latentes (soporta NaN)
│   ├── tournament.py          # Torneo de modelos y combinación bayesiana BMA
│   ├── bayesian.py            # Estimación MAP y algoritmo Metropolis-Hastings MCMC
│   └── catalog.py             # Diccionario maestro de parámetros, priors y steady-states empíricos (v3.5)
│
├── models/                    # Implementaciones de las escuelas macroeconómicas
│   ├── m1_qpm.py              # Escuela 1: QPM-AR (Semi-estructural estándar BCRA/FMI)
│   ├── m2_soe_multisector.py  # Escuela 2: SOE-Multi (Economía pequeña abierta 3 sectores)
│   ├── m3_tank.py             # Escuela 3: TANK-AR (Two-Agent New Keynesian)
│   ├── m3_tank_multisector.py # Escuela 3B: TANK-2S Multisectorial (Transable + No Transable)
│   ├── m4_hank_lite.py        # Escuela 4: HANK-Lite (Bimonetarismo y saldos reales)
│   └── m5_pk_sfc_kalecki.py   # Escuela 5: PK-SFC (Estructuralista / CONGELADO — NO MODIFICAR)
│
├── data/                      # Series y datos (Ingesta Dual Mensual -> Trimestral)
│   ├── Base_de_datos.csv      # [FUENTE CANÓNICA MENSUAL] 21 cols., delimitada por ';', 2004-01 a 2026-10+
│   ├── monthly_bridge.py      # [v3.5] Parser, fórmula INDEC Cuadro 8÷4 LTM, puente EMAE, identidad 0.22/0.78 y PCHIP
│   ├── dataset_maestro_ar.csv # 15 series maestras trimestrales (auto-generado/sincronizado desde Base_de_datos.csv)
│   ├── dataset_loader.py      # Cargador robusto, normalizador (acepta CSV mensual o trimestral) y auto-sync
│   └── audit_macro_pampa.xlsx # Pack Excel de auditoría en 6 hojas generado desde scripts/export_audit_pack.py
│
├── docs/                      # Informes técnicos históricos de auditoría
│   ├── INFORME_AUDITORIA_INDEPENDIENTE.md  # Dictamen exhaustivo Red Team (Nov 2026)
│   └── calibration_report.md               # Reporte de calibración supervisada
│
├── tests/                     # Suite de pruebas automatizadas
│   └── test_macrolab_v3.py    # 26 pruebas unitarias exhaustivas (incluye puente mensual, Cuadro 8÷4, NaNs y TANK_MS)
│
└── app_main.py                # Interfaz de usuario interactiva en Streamlit (10 pestañas + Vista Mensual)
```

---

## 4. INTEGRACIÓN DE `data/Base_de_datos.csv` Y DECISIONES CRÍTICAS DE INGENIERÍA (`v3.5`)

Todo agente que trabaje con datos futuros debe conocer **exactamente** cómo se procesa la base mensual y los estándares adoptados:

1. **Formato del Archivo Crudo (`data/Base_de_datos.csv`) y Fuentes INDEC:**
   - Delimitador `;`, coma como separador de miles en números (ej. `234,043.62`), punto decimal y eventuales `;` finales en filas (descartados automáticamente al eliminar columnas `Unnamed:*`).
   - El usuario irá actualizando `data/Base_de_datos.csv` directamente en GitHub a medida que salgan nuevos datos mensuales o trimestrales del INDEC/BCRA/AIF.
   - Al iniciar la app o llamar `load_or_create_master_dataset()`, si `mtime(Base_de_datos.csv) > mtime(dataset_maestro_ar.csv)`, se re-sincroniza automáticamente `dataset_maestro_ar.csv`. En Tab 9 también puede subirse un nuevo `.csv` mensual que sobrescribe `data/Base_de_datos.csv` y recalcula todo en caliente.
   - Definiciones oficiales confirmadas por el usuario: `EMAE` está **desestacionalizado**; `pib_total` es variación trimestral interanual del **Cuadro 2** de Oferta y Demanda Globales INDEC; `pib_corriente` proviene del **Cuadro 8** a precios corrientes (sin ajuste estacional y reportado en valores anualizados $\times 4$); `fisc_primario` es base caja AIF de Nación a precios corrientes sin ajuste estacional.

2. **Reglas de Negocio y Anomalías Detectadas y Corregidas Automáticamente (`data/monthly_bridge.py` & `core/`):**
   - **Tasa de Política Monetaria (`tasa_bcra`):** Unificada en **`tasa_badlar`** (% TNA, serie larga continua 2004–2026). El puente mapea `tasa_bcra = tasa_badlar` y la agrega por promedio simple trimestral.
   - **Escala de `brecha_ccl`:** En `Base_de_datos.csv`, la brecha vino cargada en proporción decimal (`0.05` = 5%, pico `1.61` en 2023). Si `max(|brecha_ccl|) <= 5.0`, `load_monthly_dataset` multiplica automáticamente por `100.0` para respetar la escala en puntos porcentuales (`pp`) de los modelos DSGE y `STEADY_STATE_DEFAULTS`.
   - **Inconsistencia Contable en `pib_no_transable` cruda:** La columna `pib_no_transable` del CSV crudo violaba $\text{PIB}_{\text{total}} = 0.22 \cdot \text{PIB}_{\text{agro}} + 0.78 \cdot \text{PIB}_{\text{no transable}}$ en 85 de 86 trimestres. `aggregate_monthly_to_quarterly` recalcula siempre $\text{pib\_no\_transable}_t = (\text{pib\_total}_t - 0.22 \cdot \text{pib\_agro\_min}_t)/0.78$ y registra la auditoría en `monthly_audit`.
   - **Resultado Primario (`fisc_primario`, % PIB) — Estándar Cuadro 8 ÷ 4 y LTM 4Q:** INDEC Cuadro 8 publica `pib_corriente` **anualizado** ($\times 4$). Dividir el flujo trimestral AIF directo por Cuadro 8 subestimaba 4 veces el ratio fiscal (`~0.35%` en vez de `~1.4%`). Ahora `aggregate_monthly_to_quarterly` convierte `pib_q_nom = pib_corriente / 4.0` y aplica acumulado móvil de 4 trimestres (**4Q LTM** sobre pares válidos desde `2004Q1` antes de recortar la muestra) para eliminar la estacionalidad del aguinaldo/SAC: `2025Q4 = 1.38%`, `2026Q1 = 1.41%`, `2026Q2 = 1.16%`, `2026Q3 = 1.31%` (completando `pib_corriente` rezagado en unidades anualizadas mediante `EMAE × IPC`).
   - **Equilibrios Empíricos y Versionado de Sesión (`STEADY_STATE_VERSION = "v3.5_cuadro8"`):** Índice `2004=100` no implica equilibrio = 100. Se calibró `STEADY_STATE_DEFAULTS` sobre la evidencia real (`tot_eq = 136.8`, `tcr_eq = 116.7`, `pib_pot_growth = 2.2`, `pi_meta = 14.0`, `embi_eq = 550.0`, `superavit_eq = 1.35`), se agregó `estimate_empirical_steady_states()` + botón en Tab 9, y `init_v3_state()` migra automáticamente sesiones antiguas persistidas en JSON que aún tuvieran `tot_eq ≈ 102` / `tcr_eq ≈ 100`.
   - **Cotas Kalman y Convergencia Gradual en Tab 1:** En `core/backtest.py` (`_build_adaptive_anchors`), se ampliaron los clips de `tot_tr` (`[70, 180]`) y `tcr_tr` (`[60, 190]`) que antes recortaban los índices reales a `[85, 120]` / `[75, 140]`. Tab 1 activa por defecto `tab1_use_adaptive_anchors = True` (`compute_kalman_anchor_path`, decaimiento `0.82^h`) evitando saltos abruptos de inflación o riesgo país en el trimestre 1.
   - **Pisos de Dominio Post-Proyección (`OBSERVABLE_DOMAIN_FLOORS`):** `core/forecasting.py` aplica `brecha_ccl >= 0.0`, `embi >= min(150.0, embi_eq)`, `tcr >= 40.0`, `tasa_bcra >= 0.0`, `tot >= 40.0` únicamente sobre los niveles proyectados finales (`mean_obs`, `mean_all_obs`), sin alterar jamás $(F, G, H, M)$, $(P, Q)$ ni IRFs (`deviations_only=True`).
   - **Puente Sombra `EMAE → PIB` para Trimestres Rezago:** Cuando `pib_total` es `NaN` en un trimestre completo con EMAE observado (ej. `2026Q3`), se estima mediante OLS histórica (`pib_total = a + b · EMAE_a/a`, $r \approx 0.992$, arrojando `-1.62%` en `2026Q3`), y `pib_agro_min` con AR(1)+EMAE+ToT.
   - **Expectativas REM (`rem_ipc_exp`):** Mantenidas estrictamente como **benchmark visual comparativo** en la Vista Mensual de Tab 1 (`dif_vs_rem_pp`), nunca como ancla ni insumo del modelo.
   - **Trimestres Parciales (`2026-10` en adelante) y Respaldo Kalman:** Meses sueltos de un trimestre abierto no entran al modelo trimestral, pero se conservan en la Vista Mensual de Tab 1; `fill_trailing_nans_with_kalman` rellena cualquier `NaN` residual en gráficos/KPIs con etiqueta `(Est.)`.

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
   .venv/bin/python
   .venv/bin/pytest tests/test_macrolab_v3.py -v
   ```
   Asegúrate de que los **26/26 tests** sigan pasando antes y después de cualquier cambio.
2. **Smoke Check Interactivo de la UI (Streamlit AppTest):**
   ```bash
   .venv/bin/python -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app_main.py', default_timeout=60).run(); assert not at.exception"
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
