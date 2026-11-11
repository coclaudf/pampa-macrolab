# AGENT_HANDOFF.md: DOCUMENTO MAESTRO DE CONTINUIDAD, ARQUITECTURA Y AUDITORÍA
### Protocolo de Traspaso Técnico para Futuros Agentes de Inteligencia Artificial y Líderes de Desarrollo
**Repositorio:** `coclaudf/pampa-macrolab`  
**Rama Activa:** `main`  
**Versión del Sistema:** `PAMPA-MacroLab v3.3` (Edición Argentina)  
**Última Actualización:** Noviembre de 2026  
**Estado de Tests:** **23/23 tests pasando** (`tests/test_macrolab_v3.py`)

---

## 1. OBJETIVO PRIMORDIAL DEL PROYECTO

`PAMPA-MacroLab` es una plataforma computacional y econométrica de vanguardia diseñada para la **evaluación rigurosa de políticas económicas, contrastación de escenarios prospectivos, simulación de shocks contrafácticos y pronóstico fuera de muestra** en la economía argentina.

### Pilares Rectores de Diseño:
1. **Modelos de Vanguardia y Nivel Profesional:**
   El laboratorio no implementa simplificaciones de juguete; opera con modelos basados en el estado del arte de bancos centrales y academia (Semi-estructural QPM, modelos Two-Agent New Keynesian TANK, y Heterogeneous-Agent HANK-Lite en espacio de estados).
2. **Respeto a las Reglas Consensuadas de la Disciplina:**
   Todo modelo debe respetar las identidades contables duras (Balanza de Pagos, restricción fiscal consolidada Tesoro-BCRA), la condición de estabilidad de punto de silla de Blanchard-Kahn (1980), el Principio de Taylor ($\phi_\pi > 1.0$) y la neutralidad del dinero de largo plazo.
3. **Capacidad Explícita de Relajar Supuestos (Sin "Tirar Humo"):**
   Cuando un supuesto estándar es insuficiente para capturar la realidad argentina (e.g. credibilidad perfecta o ajuste pasivo de salarios), el modelo **permite relajarlo de forma explícita, transparente y parametrizable desde la interfaz** (aprendizaje adaptativo bayesiano ante la Crítica de Lucas, segunda vuelta paritaria, agentes Hand-to-Mouth), sin trucos ocultos en el código.
4. **Interactividad y Control Total del Usuario:**
   El economista debe poder "jugar" con el sistema, modificar parámetros, inyectar shocks de cualquier persistencia y auto-calibrar estados latentes con el Filtro de Kalman, sin depender de programadores para alterar el código fuente.

---

## 2. LÍNEA DE TIEMPO DE LA EVOLUCIÓN DEL SISTEMA

A continuación se resume cronológicamente la evolución de la plataforma desde que el equipo auditor tomó contacto con el código base:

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
   └─► HITO 5: Congelamiento de Modelos y Suite de Tests (v3.3)
        • Congelamiento explícito del modelo Poskeynesiano (M5) para concentrarse en la triada estándar.
        • Cobertura completa de tests unitarios: 23/23 tests pasando exitosamente.
```

---

## 3. ARQUITECTURA TÉCNICA DEL REPOSITORIO

```text
pampa-macrolab/
├── AGENT_HANDOFF.md           # [ESTE ARCHIVO] Manual de continuidad y directivas para agentes
├── SPEC_TEORICA_AR.md         # Especificación matemática y ecuaciones de espacio de estados
├── MANUAL_DE_USUARIO.md       # Guía paso a paso para el usuario final en Streamlit
├── README.md                  # Portada pública y badge de estado
├── requirements.txt           # Dependencias de Python (SciPy, Streamlit, Pandas, Plotly)
│
├── core/                      # Núcleo analítico desacoplado del frontend
│   ├── base_model.py          # Clase abstracta BaseDSGEModel y contrato de matrices
│   ├── solver.py              # Solucionador QZ de Klein (2000) y cálculo de IRFs
│   ├── backtest.py            # Backtest pseudo OOS, Theil U1/U2, bucle adaptativo de credibilidad
│   ├── scenarios.py           # Shocks canónicos (incluye eps_e) y mapeo semántico
│   ├── diagnostics.py         # Tarjetas diagnósticas: Blanchard-Kahn, Taylor y Theil OOS
│   ├── kalman.py              # Filtro de Kalman causal para extracción de tendencias latentes
│   ├── tournament.py          # Torneo de precisión y combinación bayesiana BMA
│   ├── bayesian.py            # Estimación MAP y algoritmo Metropolis-Hastings MCMC
│   └── catalog.py             # Diccionario maestro de parámetros, rangos y descripciones
│
├── models/                    # Implementaciones de las escuelas macroeconómicas
│   ├── m1_qpm.py              # Escuela 1: QPM-AR (Semi-estructural estándar BCRA/FMI)
│   ├── m2_soe_multisector.py  # Escuela 2: SOE-Multi (Economía pequeña abierta 3 sectores)
│   ├── m3_tank.py              # Escuela 3: TANK-AR (Two-Agent New Keynesian)
│   ├── m4_hank_lite.py        # Escuela 4: HANK-Lite (Bimonetarismo y saldos reales)
│   └── m5_pk_sfc_kalecki.py   # Escuela 5: PK-SFC (Estructuralista / Congelado temporalmente)
│
├── data/                      # Series y datos
│   ├── dataset_maestro_ar.csv # 15 series macroeconómicas oficiales (2020Q1–2026Q3)
│   └── dataset_loader.py      # Cargador robusto y normalizador
│
├── docs/                      # Informes técnicos históricos de auditoría
│   ├── INFORME_AUDITORIA_INDEPENDIENTE.md  # Dictamen exhaustivo Red Team (Nov 2026)
│   └── calibration_report.md               # Reporte de calibración supervisada
│
├── tests/                     # Suite de pruebas automatizadas
│   └── test_macrolab_v3.py    # 23 pruebas unitarias exhaustivas
│
└── app_main.py                # Interfaz de usuario interactiva en Streamlit (10 pestañas)
```

---

## 4. DELIMITACIÓN EPISTEMOLÓGICA DE LAS ESCUELAS

Para evitar mezclas metodológicas incorrectas en el futuro, todo agente debe comprender el marco teórico de cada escuela:

### A. La Triada Mainstream (Foco de Desarrollo Actual)
1. **QPM-AR (`models/m1_qpm.py`):**
   - *Fundamento:* Macroeconomía semi-estructural (Berg, Karam & Laxton 2006). Brecha de producto (IS), curva de Phillips con inercia e inflación esperada, regla de Taylor y paridad descubierta de tasas (UIP) modificada por prima soberana.
   - *Uso:* Estándar de comunicación y proyección de consultoras, BCRA y staff del FMI.
2. **TANK-AR (`models/m3_tank.py`):**
   - *Fundamento:* Microfundamentado con optimización intertemporal. Fracción $\lambda \approx 45\%$ de hogares *Hand-to-Mouth* (restringidos por liquidez, gastan todo su salario) y $1-\lambda$ hogares ricardianos.
   - *Efecto clave:* Explica por qué una devaluación es contractiva a corto plazo (licuación de ingresos laborales reduce de inmediato el consumo de los agentes Hand-to-Mouth).
3. **HANK-Lite (`models/m4_hank_lite.py`):**
   - *Fundamento:* Introduce saldos reales en pesos ($\hat{m}_t$) y asignación de portafolio bimonetario.
   - *Efecto clave:* La inflación núcleo responde tanto al tipo de cambio oficial como a la brecha financiera ($\Delta b_t$).

### B. Escuela Multisectorial
- **SOE-Multi (`models/m2_soe_multisector.py`):**
  Separa el producto en sector primario exportador (agro/minería/Vaca Muerta, insensible a la tasa en pesos) y sector doméstico no transable (sensible a tasas y salarios).

### C. Escuela Heterodoxa (Congelada)
- **PK-SFC (`models/m5_pk_sfc_kalecki.py`):**
  Basado en conflicto distributivo (Kalecki-Frenkel). **Directiva explícita del usuario:** Mantener este modelo congelado y no realizarle modificaciones hasta que los modelos mainstream estén completamente convalidados.

---

## 5. EXPERIMENTO DE REFERENCIA: SHOCK DEVALUATORIO (+18%) Y CRÍTICA DE LUCAS

Cuando un usuario o economista consulte cómo reacciona la economía ante una suba del tipo de cambio nominal del 18% a fines de 2026 o inicios de 2027, el sistema responde mediante dos hipótesis contrastables:

1. **Hipótesis Mainstream de Credibilidad Plena ("Tesis Cohan" / Metas Creíbles):**
   - *Configuración:* `adaptive_anchors = False`, `credibility_weight = 1.0`.
   - *Mecanismo:* Los agentes anticipan que el Banco Central y el Tesoro mantendrán el ancla fiscal. El salto cambiario del 18% genera un impacto de precios inmediato de $+8.1\text{ pp}$ en el primer trimestre, pero las expectativas se mantienen ancladas en la meta de largo plazo. En un año ($T+4$), la inflación converge suavemente a la línea de base ($+6.7\text{ pp}$ transitorios) y se retiene el 70% de la ganancia de competitividad del TCR.
2. **Hipótesis Empírica Argentina (Credibilidad Imperfecta y Segunda Vuelta Paritaria):**
   - *Configuración:* `adaptive_anchors = True`, `credibility_weight = 0.30` o `0.50`.
   - *Mecanismo:* La sorpresa inflacionaria activa reclamos salariales paritarios ($\kappa_w > 0$) y desgasta la credibilidad del ancla. Mediante el algoritmo de aprendizaje adaptativo, los agentes revisan al alza sus expectativas de inflación período a período:
     $$\pi_{t+1}^{\text{meta}} = \pi_t^{\text{meta}} + 0.35 \cdot (1 - \omega) \cdot (\pi_t - \pi_t^{\text{meta}})$$
   - *Resultado Cuantitativo:* En $T+4$, la inflación se acelera a $+12.87\text{ pp}$ por encima de la línea de base (superando el 30% anual) y la ganancia cambiaria real se licúa en menos de un año.

---

## 6. PROTOCOLO OPERATIVO PARA EL AGENTE QUE RETOME ESTE CÓDIGO

Si eres un modelo de lenguaje o un agente de programación que retoma este proyecto:

1. **Entorno Virtual de Ejecución:**
   Utiliza siempre el entorno dedicado:
   ```bash
   /home/antigravity/.venv_audit/bin/python
   /home/antigravity/.venv_audit/bin/pytest tests/test_macrolab_v3.py
   ```
2. **Ejecutar la Suite de Pruebas Antes de Cualquier Cambio:**
   Asegúrate de que los 23 tests sigan pasando:
   ```bash
   /home/antigravity/.venv_audit/bin/pytest tests/test_macrolab_v3.py -v
   ```
3. **Reglas de Oro del Código:**
   - 🚫 **PROHIBIDO introducir `np.clip` o acotamientos ciegos** que dejen inertes los sliders de la interfaz. Si un parámetro es inestable, el solver debe alertarlo mediante las tarjetas diagnósticas, no ocultarlo adulterando matrices.
   - 🚫 **PROHIBIDO tocar `models/m5_pk_sfc_kalecki.py`** a menos que el usuario lo solicite expresamente en su prompt.
   - 🚫 **PROHIBIDO alterar la estructura de 6 salidas clave** (`key_output_matrix`) ni las 15 columnas del dataset maestro (`dataset_maestro_ar.csv`).
4. **Actualización Obligatoria de este Archivo y de la Especificación:**
   Cualquier agregado o modificación estructural en ecuaciones, canales de shock o parámetros debe registrarse inmediatamente en este archivo (`AGENT_HANDOFF.md`) y en [`SPEC_TEORICA_AR.md`](SPEC_TEORICA_AR.md).

---

## 7. BACKLOG Y HOJA DE RUTA RECOMENDADA

Para futuras iteraciones de desarrollo:
1. **Mensualización Opcional de Series:**
   Evaluar la incorporación de un interpolador spline cúbico / Denton para permitir simulaciones con periodicidad mensual manteniendo compatibilidad con las series trimestrales.
2. **Ampliación de Series Hacia Atrás:**
   Permitir cargar series históricas más largas (e.g. 2004–2026) sin alterar el corte por defecto 2024Q1/2026Q3.
3. **Optimización con `st.fragment`:**
   Envolver paneles de edición de datos y tarjetas en fragmentos reactivos de Streamlit para evitar re-renderizados innecesarios del dashboard completo.
