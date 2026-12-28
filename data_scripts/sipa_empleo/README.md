# SIPA Empleo Asalariado Privado y Monotributo (`sipa_empleo/`)

Pipeline modular sin clave API para las series mensuales de cantidades laborales del modelo `M6` (`TANK_BM_LAB`).

## Series y criterios

| Columna | Fuente | Unidad | Criterio |
|---|---|---|---|
| `empleo_asalariado_privado` | `trabajoregistrado_YYMM_estadisticas.xlsx` hoja `T.2.2` (+ backfill `152.1_TL_SIN_EST_2009_M_13` para `2009-01`→`2011-12`) | **Miles de personas** | **Desestacionalizada** oficial |
| `empleo_monotributo` | `trabajoregistrado_YYMM_estadisticas.xlsx` hoja `T.2.2` | **Miles de personas** | **Desestacionalizada**, **Monotributo puro** (excluye Monotributo Social) |

> **Quirk documentado:** En `argentina.gob.ar/trabajo/estadisticas/situacion-y-evolucion-del-trabajo-registrado`, el enlace al Excel viene prefijado con `blank:#` y se limpia automáticamente en `download.py`. Además, el Excel oficial publica ~3 meses más fresco que `datos.gob.ar`.

## Uso

```bash
python -m data_scripts.sipa_empleo.build_sipa
python -m data_scripts.sipa_empleo.build_sipa --force
streamlit run data_scripts/sipa_empleo/app_sipa.py
```
