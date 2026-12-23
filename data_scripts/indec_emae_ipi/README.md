# EMAE e IPI Manufacturero (INDEC FTP, sin clave API)

Extrae directamente sin clave API desde `indec.gob.ar/ftp/cuadros/economia/`:
- **`emae_desestac`** ← `sh_emae_mensual_base2004.xls` (hoja `Tabla`, col 4: Serie Desestacionalizada, base 2004=100)
- **`ipi_manufacturero`** ← `sh_ipi_manufacturero_YYYY.xls` (hoja `Cuadro 1`, col 7: Serie Desestacionalizada, base 2004=100)

## Cómo correrlo

```bash
streamlit run data_scripts/indec_emae_ipi/app_emae_ipi.py
```

O por CLI:
```bash
python -m data_scripts.indec_emae_ipi.build_emae_ipi
```
