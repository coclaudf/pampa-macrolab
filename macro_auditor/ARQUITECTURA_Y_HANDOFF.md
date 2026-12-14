# Arquitectura y Guía de Handoff — `macro_auditor`

> **Para el próximo agente que tome la posta:** este paquete vive en `macro_auditor/` y está **100% desacoplado** de `core/`, `models/` y `app_main.py` del proyecto DSGE. Ningún módulo estadístico importa Streamlit ni los modelos DSGE; únicamente lee por defecto los CSV de `data/` si el usuario elige ese preset.

---

## 1. Mapa de Módulos

| Archivo | Responsabilidad | Dependencia de UI |
| :--- | :--- | :---: |
| `config.py` | Clasificación `KNOWN_LOG_VARS` / `KNOWN_LEVEL_VARS`, parámetros por frecuencia (`FREQ_PARAMS`), esquemas obligatorios (`TABLE1_COLUMNS`, `TABLE2_COLUMNS`, `TABLE3_COLUMNS`) y textos didácticos `(?)` (`HELP_TEXTS`). | No |
| `data_io.py` | Carga flexible de CSV (auto-separador `;`/`,`/`\t`, coma decimal) y Excel (`.xlsx`/`.xls`), listado de carpeta local, parseo de fechas `YYYY-MM` / `YYYYQn`, y detección automática de frecuencia efectiva por serie (`extract_clean_series`). | No |
| `preprocessing.py` | `recommend_transform`, STL (`apply_seasonal_adjustment_stl`), diferenciación, `compute_hp_filter`, `compute_hamilton_filter` y contenedor `PreparedSeries`. | No |
| `block1_stationarity.py` | ADF (`c`/`ct`), KPSS (`c`/`ct`), DF-GLS (`arch.unitroot.DFGLS`), Zivot-Andrews (con fecha exacta de quiebre) y veredicto combinado (`I(0)`/`I(1)`/`Ambigua`). Genera **Tabla 1**. | No |
| `block2_cointegration.py` | OLS en niveles (`R²`, `DW`, alerta `R² > DW`) y cointegración de Engle-Granger (`statsmodels.tsa.stattools.coint`). Genera **Tabla 3**. | No |
| `block3_residuals.py` | Selección de rezagos (`AIC`, `BIC`, `HQIC`), ajuste de **ARIMA** o **VAR**, Ljung-Box (`6/12/24` M, `4/8/12` Q), Jarque-Bera, Skewness, Kurtosis (Pearson, Normal=3) y ARCH-LM (`1, 5, 10`). | No |
| `block4_garch.py` | Ajuste condicional (`ARCH-LM p < 0.05` o manual) de **GARCH(1,1)** y **GJR-GARCH / EGARCH** vía `arch`, re-test de Ljung-Box y ARCH-LM sobre residuos estandarizados al cuadrado. Construye **Tabla 2**. | No |
| `plotting.py` | Gráficos PNG en alta resolución (Matplotlib, tema `dark`/`light`): panel apilado + HP vs. Hamilton, ACF/PACF, histograma + Q-Q plot, residuos² + volatilidad GARCH, y cointegración. | No |
| `exporters.py` | Exportador a Excel multi-hoja (`openpyxl`), ZIP de PNGs y reporte PDF horizontal (`fpdf2`). | No |
| `app_auditor.py` | Interfaz Streamlit con CSS custom, botones `(?)` (`help_button`), 4 pestañas operativas y acumulación de resultados en `st.session_state`. | Sí |
| `tests/test_macro_auditor.py` | Suite unitaria end-to-end sobre `data/Base_de_datos.csv` y `data/dataset_maestro_ar.csv`. | No |

---

## 2. Contratos Obligatorios a Preservar

Al ampliar la herramienta, **no renombrar ni eliminar** columnas de las tres tablas de salida definidas en `config.py`:
- **Tabla 1 (`TABLE1_COLUMNS`):** `Serie, Transformación, Especificación, ADF_stat, ADF_pval, KPSS_stat, KPSS_pval, DFGLS_stat, DFGLS_crit_5pct, ZA_stat, ZA_pval, ZA_fecha_quiebre, Veredicto_sugerido`.
- **Tabla 2 (`TABLE2_COLUMNS`):** `Modelo, Rezagos_AIC, Rezagos_BIC, LB_pval_corto, LB_pval_medio, LB_pval_largo, JB_pval, Skewness, Kurtosis, ARCH_LM_pval_1, ARCH_LM_pval_5, ARCH_LM_pval_10, GARCH_alpha, GARCH_beta, GARCH_suma, GARCH_asimetria, PostGARCH_LB_pval, PostGARCH_ARCH_pval`.
- **Tabla 3 (`TABLE3_COLUMNS`):** `Par, R2, DW, Alerta_R2_mayor_DW, Engle_Granger_pval`.

---

## 3. Cómo Agregar un Nuevo Bloque o Test (Patrón de Extensión)

1. Crear `macro_auditor/block5_<tema>.py` como módulo Python puro (ej. `block5_johansen.py`, `block5_granger.py`, `block5_structural_breaks.py` para Bai-Perron / Chow, o Phillips-Perron dentro de `block1_stationarity.py`).
2. Agregar las explicaciones didácticas correspondientes en `HELP_TEXTS` de `config.py` para exponerlas con `help_button("<clave>")`.
3. Agregar funciones de graficación en `plotting.py` devolviendo `bytes` PNG (usando `_style_ax` y `_fig_to_png_bytes`) para que funcionen automáticamente con el ZIP de PNGs y el reporte PDF.
4. Registrar la nueva tabla/gráfico en `exporters.py` y agregar la pestaña o subsección en `app_auditor.py`.
5. Añadir cobertura en `macro_auditor/tests/test_macro_auditor.py` y verificar que pasen tanto los tests de `macro_auditor` como los del proyecto principal (`tests/test_macrolab_v3.py`).

---

## 4. Ideas de Próximas Ampliaciones Sugeridas

- **Test de Cointegración de Johansen** (traza y máximo autovalor) y **VECM** para sistemas de >2 series `I(1)`.
- **Causalidad de Granger** y matriz de p-values por pares sobre el VAR del Bloque 3.
- **Test de Phillips-Perron (PP)** y **quiebres múltiples (Bai-Perron / ruptures)** como complemento a Zivot-Andrews.
- **Comparador de distribuciones GARCH** (`normal` vs `t-Student` vs `skewt`) para capturar mejor las colas pesadas argentinas.
- **Filtro Baxter-King / Christiano-Fitzgerald** para comparar contra HP y Hamilton.
