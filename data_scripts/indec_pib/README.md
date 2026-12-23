# PIB Trimestral INDEC — Pipeline Modular y App Streamlit

Autodescubre y parsea el último `sh_oferta_demanda_MM_YY.xls` publicado en `indec.gob.ar/ftp/cuadros/economia/`:
- **`pib_corriente`**: `cuadro 8`, fila `B1b` (MM ARS corrientes)
- **`pib_total`**: `cuadro 5`, fila `B1b` (var. % i.a.)
- **`pib_industria`**: `cuadro 4`, fila `D` (MM ARS precios 2004)
- **`pib_agro_min`**: var. % i.a. de `A + B + C` (Agro + Pesca + Minería) en `cuadro 4`
- **`pib_no_transable`** *(para DSGE `Base_de_datos.csv`)*: identidad contable exacta de `TANK_3S`: `(pib_total - 0.22 * pib_agro_min) / 0.78`
- **`pib_no_transable_ep_real`** *(solo referencia, NO se vuelca a `Base_de_datos.csv`)*: var. % i.a. real de sectores `E..P` en `cuadro 4`

## Cómo correrlo

```bash
streamlit run data_scripts/indec_pib/app_pib.py
```

O por CLI:
```bash
python -m data_scripts.indec_pib.build_pib
```
