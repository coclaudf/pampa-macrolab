# Dólar CCL y Brecha Cambiaria — Pipeline Modular y App Streamlit

Extrae **`tc_ccl`** desde **Ámbito Financiero** (fallback automático a ArgentinaDatos) y calcula **`brecha_ccl = (tc_ccl / tc_oficial) - 1`** en decimal cruzando con `data_scripts/bcra_monetarias/` — **match exacto** contra `data/Base_de_datos.csv`.

## Cómo correrlo

```bash
streamlit run data_scripts/ccl_brecha/app_ccl.py
```

O por CLI:

```bash
# Actualizar solo los últimos días y fusionar
python -m data_scripts.ccl_brecha.build_ccl --desde 2026-12-01 --merge

# Reconstruir desde 2019-01-01
python -m data_scripts.ccl_brecha.build_ccl --desde 2019-01-01
```
