# 🏛️ PAMPA-MacroLab v3.0
### Plataforma Cuantitativa de Simulación, Proyección y Experimentación Macroeconómica Comparada para la República Argentina

[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/frontend-Streamlit%20v1.30+-FF4B4B.svg)](https://streamlit.io/)
[![Klein QZ Solvers](https://img.shields.io/badge/solver-Klein%20(2000)%20QZ-success.svg)]()
[![Tests](https://img.shields.io/badge/unit%20tests-19%2F19%20passing-brightgreen.svg)]()

---

## 📖 MANUAL DE USUARIO COMPLETO
> [!IMPORTANT]
> Para consultar la guía exhaustiva y pedagógica con explicación de todas las funciones, utilidades, parámetros económicos y tutoriales paso a paso, consulta el archivo:
> 👉 **[MANUAL_DE_USUARIO.md](MANUAL_DE_USUARIO.md)**

---

## 🎯 ¿Qué es PAMPA-MacroLab?
**PAMPA-MacroLab v3.0** es un entorno interactivo y cuantitativo diseñado para contrastar, proyectar y experimentar con las principales corrientes de la teoría macroeconómica aplicadas a la estructura específica de la República Argentina (inflación crónica, bimonetarismo, restricciones de balance de pagos, pasivos del BCRA e histéresis salarial).

En lugar de imponer un único dogma, la plataforma formaliza **5 escuelas macroeconómicas rivales** bajo un contrato estricto de medición común sobre las 6 variables macroeconómicas clave de la economía argentina:
1. **`PK_SFC` (Estructuralista / Post-Keynesiana):** Conflicto distributivo, devaluación contractiva (Díaz-Alejandro 1963) e inercia salarial (Frenkel 1983).
2. **`NC_RBC` (Neoclásica de Ciclos Reales):** Precios flexibles, shocks de productividad total de los factores y equivalencia ricardiana.
3. **`NK_DSGE` (Nuevo Keynesiana TANK):** Rigideces de precios con 42% de hogares *Hand-to-Mouth* sin acceso al crédito (Galí et al. 2007).
4. **`MON_VAR` (Ortodoxa Monetarista):** Enfoque cuantitativo del dinero con balance de pasivos remunerados del BCRA (LEFI/pases).
5. **`SE_QPM` (Semi-Estructural QPM):** Modelo de proyección trimestral estándar de bancos centrales (gap del producto, curva de Phillips y regla de Taylor).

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
El tablero se abrirá automáticamente en tu navegador web.

---

## 🗂️ Estructura del Repositorio

```text
pampa-macrolab/
├── app_main.py                 # Aplicación interactiva principal en Streamlit v3.0
├── MANUAL_DE_USUARIO.md        # Manual exhaustivo para economistas y analistas
├── SPEC_TEORICA_AR.md          # Especificación analítica y fundamentos estructurales
├── requirements.txt            # Dependencias oficiales de Python
│
├── core/                       # Núcleo cuantitativo desacoplado
│   ├── base_model.py           # Contrato abstracto para modelos macroeconómicos
│   ├── solver.py               # Solución Klein (2000) QZ, radio espectral y IRF
│   ├── backtest.py             # Backtesting, descomposición Theil y pseudo OOS
│   ├── scenarios.py            # Escenarios prospectivos 2026-2028 y mapeo de shocks
│   ├── diagnostics.py          # Stress-testing macroeconómico y diagnóstico clínico
│   ├── tournament.py           # Torneo de modelos y Bayesian Model Averaging (BMA)
│   ├── kalman.py               # Filtro de Kalman causal multivariado
│   ├── bayesian.py             # Estimación MAP y algoritmo Metropolis-Hastings
│   └── catalog.py              # Catálogo de parámetros, priors y steady-states
│
├── models/                     # Las 5 escuelas macroeconómicas
│   ├── m1_qpm.py               # Semi-Estructural QPM
│   ├── m2_rbc.py               # Neoclásico de Ciclos Reales
│   ├── m3_tank.py              # Nuevo Keynesiano con Hogares TANK
│   ├── m4_monetarista.py       # Monetarista con Pasivos Remunerados del BCRA
│   └── m5_pk_sfc.py            # Estructuralista Post-Keynesiano Stock-Flujo
│
├── data/                       # Series estadísticas y datasets
│   ├── dataset_maestro_ar.csv  # 15 series macroeconómicas oficiales (2020Q1–2026Q3)
│   └── dataset_loader.py       # Validador y cargador de datos
│
├── docs/                       # Documentación teórica y reportes
│   ├── theory/                 # Microfundamentos y notas de calibración
│   └── calibration_report.md   # Reporte de calibración supervisada 2024-2026
│
├── scripts/                    # Scripts de calibración y exportación
│   ├── calibrate_models.py     # Calibrador supervisado con estabilidad espectral
│   └── export_audit_pack.py    # Generador de auditoría integral en Excel
│
└── tests/                      # Suite de tests unitarios
    └── test_macrolab_v3.py     # 19 pruebas de consistencia matemática y empírica
```

---

## 🧪 Ejecución de Tests Unitarios
Para auditar la consistencia matemática, el cumplimiento del contrato Klein y la robustez de las proyecciones:
```bash
python -m unittest discover -s tests -v
```
Todos los 19 tests deben reportar `OK`.

---

## 📄 Licencia y Citación
Desarrollado para el análisis y debate de política económica en la República Argentina bajo estándares reproducibles de investigación cuantitativa.
