# ITCRM (`tcr`) y REM IPC Mensual (`rem_ipc_exp`) — BCRA

Extrae dos series oficiales de Excel directamente desde `bcra.gob.ar`:
- **`ITCRMSerie.xlsx`** → hoja `ITCRM y bilaterales prom. mens.` (base `17-12-15=100` y columna `tcr_base_datos` re-expresada con el factor exacto `1.2089054`).
- **Último informe REM** (`relevamiento-expectativas-mercado-tablas-YYYY-MM.xlsx`, autodescubierto en la página del BCRA) → tabla de expectativas de inflación **% mensual** (mediana, promedio, desvío).

## Cómo correrlo

```bash
streamlit run data_scripts/bcra_itcrm_rem/app_itcrm_rem.py
```

O por CLI:
```bash
python -m data_scripts.bcra_itcrm_rem.build_itcrm_rem
```
