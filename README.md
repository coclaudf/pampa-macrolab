# 🏛️ PAMPA-MacroLab v3.5
### Plataforma Cuantitativa de Simulación, Proyección y Experimentación Macroeconómica Comparada para la República Argentina

[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/frontend-Streamlit%20v1.30+-FF4B4B.svg)](https://streamlit.io/)
[![Klein QZ Solvers](https://img.shields.io/badge/solver-Klein%20(2000)%20QZ-success.svg)]()
[![Tests](https://img.shields.io/badge/unit%20tests-28%2F28%20passing-brightgreen.svg)]()

---

## 📚 DOCUMENTACIÓN MAESTRA DEL PROYECTO
> [!IMPORTANT]
> - 🗂️ **Diccionario de Datos y Transformaciones (`Base_de_datos.csv` → `dataset_maestro_ar.csv`):** 👉 **[docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md](docs/DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md)** (Referencia operativa de las 28 columnas mensuales, unidades exactas a cargar y transformaciones automáticas hacia las 21 columnas trimestrales).
> - 📖 **Guía Completa de Uso y Laboratorio Condicional OOS:** 👉 **[docs/GUIA_USUARIO_PAMPA_MACROLAB.md](docs/GUIA_USUARIO_PAMPA_MACROLAB.md)** (Manual de `TANK_3S`, `TANK_MS`, condicionamiento intra-trimestre, paneles de 20 variables + Kalman y exportación a Excel).
> - 🤖 **Para Agentes de IA y Desarrolladores:** 👉 **[AGENT_HANDOFF.md](AGENT_HANDOFF.md)** (Manual exhaustivo de continuidad técnica, arquitectura mensual–trimestral, protocolo operativo y hoja de ruta).
> - 📐 **Especificación Matemática y Epistemológica:** 👉 **[SPEC_TEORICA_AR.md](SPEC_TEORICA_AR.md)** (Matrices en espacio de estados, puente INDEC Cuadro 8 ÷ 4 + 4Q LTM, equilibrios empíricos y convergencia Kalman).
> - 📖 **Manual General de Interfaz:** 👉 **[MANUAL_DE_USUARIO.md](MANUAL_DE_USUARIO.md)**.

---

## 🎯 ¿Qué es PAMPA-MacroLab?
**PAMPA-MacroLab v3.5** es un entorno interactivo y cuantitativo de vanguardia diseñado para contrastar, proyectar y experimentar con modelos Nuevo Keynesianos de Agentes Heterogéneos (*Two-Agent New Keynesian*, TANK) aplicados a la estructura específica de la República Argentina (inflación crónica, dualidad productiva, bimonetarismo, restricciones de balance de pagos, deuda soberana e histéresis salarial), alimentado de forma continua desde la base mensual **`data/Base_de_datos.csv`** (`2004-01` al presente, 28 columnas) con puente automático INDEC (EMAE desestacionalizado, IPI Manufacturero, Cuadro 2 y Cuadro 8 ÷ 4 con acumulado móvil 4T) hacia las 21 columnas de **`data/dataset_maestro_ar.csv`**.

La barra lateral permite operar o comparar en paralelo la **tríada TANK activa**:
1. **`TANK_MS` (`3B. TANK-2S Multisectorial`, $N=13, M=12, K=11$ — *por defecto*):** Desdobla el VAB en Sector No Transable HtM ($78\%$) y Sector Primario Exportador Agro/Energía/Minería ($22\%$).
2. **`TANK_3S` (`3C. TANK-3S 3 Sectores + 5 Bloques IPC + Stock-Flujo`, $N=20, M=19, K=14$):** Separa Servicios Puros ($63\%$, con arrastre manufacturero B2B y sensibilidad salarial HtM), Industria Manufacturera ($15\%$, observable vía VAB Industrial + puente OLS IPI Manufacturero $r=0.9958$) y Sector Primario ($22\%$). Filtra directamente en Kalman **5 series de inflación** (`ipc_total`, `ipc_nucleo`, `ipc_regulados`, `ipc_bienes`, `ipc_servicios`) e incorpora **cierre Stock-Flujo** de Deuda Pública Bruta / PIB (`deuda_pib`) y Stock de Reservas Netas (`rin_stock_bn`) con retroalimentación a EMBI y UIP, más ancla real neutral calibrada a BADLAR.
3. **`TANK_AR` (`3. SOE-TANK Agregado`, $N=11, M=10, K=10$):** Modelo TANK de PIB agregado (1 sector) mantenido como *benchmark* comparativo.

*(El motor incluye además las escuelas de referencia `QPM_AR`, `SOE_MULTI`, `HANK_LITE` y `PK_SFC` en `models/`).*

---

## 🚀 Inicio Rápido

### 1. Clonar el repositorio
```bash
git clone https://github.com/coclaudf/pampa-macrolab.git
cd pampa-macrolab
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Ejecutar la aplicación
```bash
streamlit run app_main.py
```
El tablero se abrirá automáticamente en tu navegador web. Cada vez que actualices **`data/Base_de_datos.csv`** en GitHub (o lo subas en la Pestaña 9), el sistema agregará automáticamente los nuevos meses, completará el último trimestre mediante los puentes OLS EMAE/IPI y PIB nominal LTM 4Q, y actualizará las vistas trimestrales y mensuales.

---

## 🗂️ Estructura del Repositorio

```text
pampa-macrolab/
├── app_main.py                 # Aplicación interactiva principal en Streamlit v3.5
├── AGENT_HANDOFF.md            # Protocolo de continuidad técnica para agentes de IA
├── MANUAL_DE_USUARIO.md        # Manual general para economistas y analistas
├── MANUAL_LABORATORIO_CONDICIONADO.md # Guía rápida del Laboratorio Condicional OOS
├── SPEC_TEORICA_AR.md          # Especificación analítica, espacio de estados y puente mensual
├── requirements.txt            # Dependencias oficiales de Python
│
├── core/                       # Núcleo cuantitativo desacoplado
│   ├── base_model.py           # Contrato abstracto y matriz extendida de 20 observables
│   ├── solver.py               # Solución Klein (2000) QZ, radio espectral y IRF
│   ├── forecasting.py          # Proyecciones multi-escenario, fancharts y pisos de dominio
│   ├── backtest.py             # Backtesting, descomposición Theil, anclas Kalman y pseudo OOS (20 vars)
│   ├── oos_validation.py       # Validación Rolling-Window OOS expansiva y test Diebold-Mariano (HLN 1997)
│   ├── scenarios.py            # Escenarios prospectivos 2026-2028 y mapeo de shocks
│   ├── diagnostics.py          # Stress-testing macroeconómico (3/3) y diagnóstico clínico
│   ├── tournament.py           # Torneo de modelos y Bayesian Model Averaging (BMA)
│   ├── kalman.py               # Filtro de Kalman causal multivariado y descomposición histórica
│   ├── bayesian.py             # Estimación MAP y algoritmo Metropolis-Hastings por ventana muestral
│   └── catalog.py              # Catálogo de parámetros, priors y equilibrios empíricos (v3.5)
│
├── models/                     # Las escuelas macroeconómicas
│   ├── m3_tank_multisector.py  # 3B. TANK-2S Multisectorial (TANK_MS: N=13, M=12, K=11)
│   ├── m3_tank_3sector.py      # 3C. TANK-3S 3 Sectores + 5 IPC + Stock-Flujo (TANK_3S: N=20, M=19, K=14)
│   ├── m3_tank.py              # 3. SOE-TANK Agregado (TANK_AR: N=11, M=10, K=10)
│   ├── m1_qpm.py               # 1. Semi-Estructural QPM (Estándar BCRA/FMI)
│   ├── m2_soe_multisector.py   # 2. Economía Pequeña Abierta Multisectorial
│   ├── m4_hank_lite.py         # 4. Heterogeneidad de Liquidez y Bimonetarismo
│   └── m5_pk_sfc_kalecki.py    # 5. Post-Keynesiano Kaleckiano (Congelado)
│
├── data/                       # Series estadísticas y puente mensual -> trimestral
│   ├── Base_de_datos.csv       # Fuente canónica mensual (2004-01 a 2026-10+, 28 columnas, ';')
│   ├── monthly_bridge.py       # Puente INDEC Cuadro 8÷4 LTM, EMAE/IPI OLS, 5 IPCs, RIN, Deuda/PIB y M2
│   ├── dataset_maestro_ar.csv  # 21 columnas maestras trimestrales (trimestre + 20 series numéricas)
│   └── dataset_loader.py       # Validador, normalizador y auto-sincronizador de datos
│
├── docs/                       # Documentación operativa, teórica y reportes
│   ├── DICCIONARIO_DATOS_Y_TRANSFORMACIONES.md # Unidades exactas y transformaciones de las 28 columnas
│   ├── GUIA_USUARIO_PAMPA_MACROLAB.md          # Guía integral v3.5, Lab OOS, Kalman y Bayesiano
│   ├── ROADMAP_TANK_MS_V4.md                   # Estado de evolución v3.5 -> v4.0 (TANK_3S implementado)
│   ├── TESTS_VALIDACION_TANK_MS.md             # Protocolo de validación científica
│   └── theory/                                 # Microfundamentos y notas de calibración
│
└── tests/                      # Suite de tests unitarios
    └── test_macrolab_v3.py     # 28 pruebas de consistencia matemática, mensual, OOS y Diebold-Mariano
```

---

## 🧪 Ejecución de Tests Unitarios
Para auditar la consistencia matemática, el cumplimiento del contrato Klein, el puente mensual `Base_de_datos.csv`, el modelo `TANK_3S` (`N=20, M=19, K=14`) y la validación Rolling OOS + Diebold-Mariano:
```bash
.venv/bin/pytest tests/test_macrolab_v3.py -v
```
Todos los **28 tests** deben reportar `PASSED`.

---

## 📄 Licencia y Citación
Desarrollado para el análisis y debate de política económica en la República Argentina bajo estándares reproducibles de investigación cuantitativa.
