# Términos del Intercambio (`tot`) — INDEC ICA

Actualiza el índice mensual de **Términos del Intercambio** (`base 2004=100`) encadenando la `var. % i.a.` publicada en el último **`ica_cuadros_DD_MM_YY.xls`** (hoja `c5`, fila `Terminos del intercambio`) sobre el histórico de `data/Base_de_datos.csv`. Además guarda la serie trimestral oficial (`82.2_ITI_2004_T_27` de `datos.gob.ar`) como referencia.

## Cómo correrlo

```bash
streamlit run data_scripts/indec_tot/app_tot.py
```

O por CLI:
```bash
python -m data_scripts.indec_tot.build_tot
```
