# EPH Tasa de Desocupación Abierta (`indec_eph_desempleo/`)

Pipeline modular sin clave API para la serie trimestral `tasa_desempleo` del modelo `M6` (`TANK_BM_LAB`).

## Especificación

- **Fuente:** `datos.gob.ar` serie oficial `45.2_ECTDT_0_T_33` (*Tasa de desempleo total*, Total 31 aglomerados EPH-INDEC).
- **Unidad:** Porcentaje (`0–100`, ej. `7.9`). Se convierte desde la escala decimal de `datos.gob.ar` (`× 100`).
- **Imputación trimestral:** `01→03`, `04→06`, `07→09`, `10→12`. Los meses intermedios quedan **`NaN`** en `Base_de_datos.csv`.
- **Emergencia estadística EPH:** `2015-12` (2015Q4) y `2016-03` (2016Q1) permanecen **`NaN` explícito**.

## Uso

```bash
python -m data_scripts.indec_eph_desempleo.build_desempleo
python -m data_scripts.indec_eph_desempleo.build_desempleo --force
streamlit run data_scripts/indec_eph_desempleo/app_desempleo.py
```
