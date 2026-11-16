# 🏛️ PAMPA-MacroLab v3.5
### Plataforma Cuantitativa de Simulación, Proyección y Experimentación Macroeconómica Comparada para la República Argentina

[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/frontend-Streamlit%20v1.30+-FF4B4B.svg)](https://streamlit.io/)
[![Klein QZ Solvers](https://img.shields.io/badge/solver-Klein%20(2000)%20QZ-success.svg)]()
[![Tests](https://img.shields.io/badge/unit%20tests-25%2F25%20passing-brightgreen.svg)]()

---

## 📚 DOCUMENTACIÓN MAESTRA DEL PROYECTO
> [!IMPORTANT]
> - 🤖 **Para Agentes de IA y Desarrolladores:** 👉 **[AGENT_HANDOFF.md](AGENT_HANDOFF.md)** (Manual exhaustivo de continuidad técnica, arquitectura mensual–trimestral, protocolo operativo y hoja de ruta).
> - 📐 **Especificación Matemática y Epistemológica:** 👉 **[SPEC_TEORICA_AR.md](SPEC_TEORICA_AR.md)** (Matrices en espacio de estados, puente INDEC Cuadro 8 ÷ 4 + 4Q LTM, equilibrios empíricos y convergencia Kalman).
> - 📖 **Manual de Usuario Completo para Economistas:** 👉 **[MANUAL_DE_USUARIO.md](MANUAL_DE_USUARIO.md)** (Guía interactiva de interfaz, vista mensual, carga de CSVs y tutoriales en Streamlit).

---

## 🎯 ¿Qué es PAMPA-MacroLab?
**PAMPA-MacroLab v3.5** es un entorno interactivo y cuantitativo de vanguardia diseñado para contrastar, proyectar y experimentar con las principales corrientes de la teoría macroeconómica aplicadas a la estructura específica de la República Argentina (inflación crónica, bimonetarismo, restricciones de balance de pagos, pasivos del BCRA e histéresis salarial), alimentado de forma continua desde la base mensual **`data/Base_de_datos.csv`** (2004-01 al presente) con puente automático INDEC (EMAE desestacionalizado, Cuadro 2 y Cuadro 8 ÷ 4 con acumulado móvil 4T), equilibrios empíricos de largo plazo, convergencia gradual adaptativa (Kalman) y desagregación mensual de pronósticos.

En lugar de imponer un único dogma, la plataforma formaliza **las escuelas macroeconómicas** bajo un contrato estricto de medición común sobre las 6 variables macroeconómicas clave de la economía argentina:
1. **`QPM_AR` (Semi-Estructural QPM Estándar BCRA/FMI):** Proyección con IS abierta, Phillips con segunda vuelta paritaria, regla de Taylor e UIP ajustada por riesgo.
2. **`SOE_MULTI` (Economía Pequeña Abierta 3 Sectores):** Dualidad sector primario exportador (Agro/Vaca Muerta) vs. sector doméstico no transable.
3. **`TANK_AR` (Two-Agent New Keynesian):** Microfundamentado con 45% de hogares *Hand-to-Mouth* sin acceso al crédito (canal Díaz-Alejandro de devaluación contractiva).
4. **`HANK_LITE` (Heterogeneidad de Liquidez y Bimonetarismo):** Dinámica de saldos reales en pesos y dolarización de portafolios / brecha financiera.
5. **`PK_SFC` (Estructuralista Post-Keynesiano):** Puja distributiva y conflicto de costos (mantenido temporalmente congelado por metodología).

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
El tablero se abrirá automáticamente en tu navegador web. Cada vez que actualices **`data/Base_de_datos.csv`** en GitHub (o lo subas en la Pestaña 9), el sistema agregará automáticamente los nuevos meses, completará el último trimestre mediante puente EMAE/PIB nominal y actualizará las vistas trimestrales y mensuales.

---

## 🗂️ Estructura del Repositorio

```text
pampa-macrolab/
├── app_main.py                 # Aplicación interactiva principal en Streamlit v3.5
├── AGENT_HANDOFF.md            # Protocolo de continuidad técnica para agentes de IA
├── MANUAL_DE_USUARIO.md        # Manual exhaustivo para economistas y analistas
├── SPEC_TEORICA_AR.md          # Especificación analítica, espacio de estados y puente mensual
├── requirements.txt            # Dependencias oficiales de Python
│
├── core/                       # Núcleo cuantitativo desacoplado
│   ├── base_model.py           # Contrato abstracto para modelos macroeconómicos
│   ├── solver.py               # Solución Klein (2000) QZ, radio espectral y IRF
│   ├── forecasting.py          # Proyecciones multi-escenario, fancharts y pisos de dominio post-proyección
│   ├── backtest.py             # Backtesting, descomposición Theil, anclas Kalman y pseudo OOS
│   ├── scenarios.py            # Escenarios prospectivos 2026-2028 y mapeo de shocks
│   ├── diagnostics.py          # Stress-testing macroeconómico y diagnóstico clínico
│   ├── tournament.py           # Torneo de modelos y Bayesian Model Averaging (BMA)
│   ├── kalman.py               # Filtro de Kalman causal multivariado (soporte nativo NaN)
│   ├── bayesian.py             # Estimación MAP y algoritmo Metropolis-Hastings
│   └── catalog.py              # Catálogo de parámetros, priors y equilibrios empíricos (v3.5)
│
├── models/                     # Las escuelas macroeconómicas
│   ├── m1_qpm.py               # Semi-Estructural QPM (Estándar BCRA/FMI)
│   ├── m2_soe_multisector.py   # Economía Pequeña Abierta 3 Sectores
│   ├── m3_tank.py              # Nuevo Keynesiano TANK (Hogares Hand-to-Mouth)
│   ├── m4_hank_lite.py         # Heterogeneidad de Liquidez y Bimonetarismo
│   └── m5_pk_sfc_kalecki.py    # Post-Keynesiano Kaleckiano (Congelado)
│
├── data/                       # Series estadísticas y puente mensual -> trimestral
│   ├── Base_de_datos.csv       # Fuente canónica mensual (2004-01 a 2026-10+, separador ';')
│   ├── monthly_bridge.py       # Puente INDEC Cuadro 8÷4 LTM, EMAE nowcast, identidad 0.22/0.78 y PCHIP
│   ├── dataset_maestro_ar.csv  # 15 series maestras trimestrales sincronizadas automáticamente
│   └── dataset_loader.py       # Validador, normalizador y auto-sincronizador de datos
│
├── docs/                       # Documentación teórica y reportes
│   ├── theory/                 # Microfundamentos y notas de calibración
│   ├── INFORME_AUDITORIA_INDEPENDIENTE.md # Dictamen integral Red Team
│   └── calibration_report.md   # Reporte de calibración supervisada 2024-2026
│
├── scripts/                    # Scripts de calibración y exportación
│   ├── calibrate_models.py     # Calibrador supervisado con estabilidad espectral
│   └── export_audit_pack.py    # Generador de auditoría integral en Excel
│
└── tests/                      # Suite de tests unitarios
    └── test_macrolab_v3.py     # 25 pruebas de consistencia matemática, mensual y empírica
```

---

## 🧪 Ejecución de Tests Unitarios
Para auditar la consistencia matemática, el cumplimiento del contrato Klein y el puente mensual `Base_de_datos.csv`:
```bash
pytest tests/test_macrolab_v3.py -v
```
Todos los 25 tests deben reportar `PASSED`.

---

## 📄 Licencia y Citación
Desarrollado para el análisis y debate de política económica en la República Argentina bajo estándares reproducibles de investigación cuantitativa.
