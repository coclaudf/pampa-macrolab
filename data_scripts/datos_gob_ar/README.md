# RIPTE y Series `apis.datos.gob.ar` — Pipeline Modular y App Streamlit

Extrae sin clave desde `https://apis.datos.gob.ar/series/api/series/`:
- **`salarios_nominal_ripte`** (`158.1_REPTE_0_0_5`): match exacto con `salarios_nominal` en `data/Base_de_datos.csv` (con alerta automática si la API repite un valor al final).
- **`m2_privado_ref`** (`90.1_AMTMA_0_0_39`): M2 privado en millones de ARS (referencia).

## Cómo correrlo

```bash
streamlit run data_scripts/datos_gob_ar/app_datos_gob.py
```

O por CLI:

```bash
python -m data_scripts.datos_gob_ar.build_datos_gob --desde 2026-01 --merge
```
