# 🧪 PAMPA Macro Auditor

Herramienta modular e independiente del proyecto DSGE principal para **diagnosticar, limpiar, filtrar y auditar series macroeconómicas** (y ejercitar conceptos de macroeconometría con ayuda interactiva `(? )` en pantalla).

---

## 1. Instalación rápida

Desde la raíz del repositorio `pampa-macrolab`:

```bash
pip install -r macro_auditor/requirements.txt
```

## 2. Cómo ejecutar la app Streamlit

```bash
streamlit run macro_auditor/app_auditor.py
```

En la barra lateral izquierda podés elegir entre:
1. **Base del repositorio DSGE** (`data/Base_de_datos.csv`, `data/dataset_maestro_ar.csv`, `data/fae_spnf_*.csv`).
2. **Carpeta local** (ingresás la ruta de cualquier carpeta de tu PC y elegís el `.csv` o `.xlsx`).
3. **Subir archivo** (arrastrar y soltar `.csv` o `.xlsx`).

---

## 3. Qué incluye cada bloque

- **Preprocesamiento automático por tipo de variable:**
  - Cantidades y niveles de precios/índices positivos → logaritmo natural `ln(x)`.
  - Tasas, porcentajes y variables con negativos → en niveles (sin logaritmo).
  - Desestacionalización opcional vía **STL robusto** y diferenciación (`Δ`, `Δ²`).
- **Bloque 1 (Estacionariedad, Quiebres y Filtros):**
  - `ADF` (`c` y `ct`), `KPSS` (`c` y `ct`), `DF-GLS` (estadístico + crítico al 5%) y `Zivot-Andrews` (estadístico, p-value y fecha exacta de quiebre).
  - Extracción y comparación visual de brecha cíclica **Filtro HP** (`λ=1600` trimestral / `129600` mensual) vs. **Filtro de Hamilton** (`h=8, p=4` trimestral / `h=24, p=12` mensual).
  - Re-ejecución automática tras diferenciar o sobre las brechas filtradas → **Tabla 1**.
- **Bloque 2 (Cointegración para pares `I(1)`):**
  - Regresión OLS en niveles (`R²`, `Durbin-Watson`, alerta booleana `R² > DW`) y test de **Engle-Granger** → **Tabla 3** + gráfico OLS/residuos.
- **Bloques 3 y 4 (Auditoría de Residuos y GARCH Condicional):**
  - Modelo de prueba **ARIMA univariado** o **VAR multivariado** (sobre serie diferenciada, transformada o brecha HP/Hamilton).
  - Selección de rezagos (`AIC`, `BIC`, `HQIC`), **Ljung-Box** (`6, 12, 24` mensual / `4, 8, 12` trimestral), **Jarque-Bera** + Skewness + Kurtosis, y **ARCH-LM** (`1, 5, 10`).
  - **Bloque 4 automático** si `ARCH-LM p < 0.05` (o forzado manualmente): ajusta **GARCH(1,1)** y variante asimétrica (**GJR-GARCH** o **EGARCH**), reportando `α`, `β`, `α+β`, parámetro de asimetría y re-testeando Ljung-Box y ARCH-LM sobre residuos estandarizados al cuadrado → **Tabla 2**.
- **Exportación en 1 clic:** Excel multi-hoja (`.xlsx`), CSV individuales, Reporte **PDF** con tablas y gráficos incrustados, y **ZIP de PNGs** en alta resolución.

---

## 4. Correr tests unitarios

```bash
python3 -m unittest macro_auditor/tests/test_macro_auditor.py
```
