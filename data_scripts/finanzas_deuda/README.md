# Deuda Bruta Administración Central (Finanzas) — Pipeline Modular y App Streamlit

Autodescubre el último `boletin_mensual_DD_MM_YYYY.xlsx` en `https://www.argentina.gob.ar/sites/default/files/` y extrae la hoja `A.1`, fila `A- DEUDA BRUTA ( I + II )` (MM USD) — **match `0.0000` exacto** contra `data/Base_de_datos.csv`.

## Cómo correrlo

```bash
streamlit run data_scripts/finanzas_deuda/app_deuda.py
```

O por CLI:
```bash
python -m data_scripts.finanzas_deuda.build_deuda
```
