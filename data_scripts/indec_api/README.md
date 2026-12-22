# API INDEC — Pipeline Modular y App Streamlit

Cliente local para consultar los endpoints PostgREST de **`https://api.indec.gob.ar/v1/{slug}`** y mantener actualizadas las series de **inflación (`ipc_nacional`)**, **EMAE (`estimador-mensual-de-actividad-economica-nivel-general`)**, **IPI manufacturero (`ipi_manufacturero`)** e **Índice de Salarios INDEC (`indice_salarios`)**.

> **Nota crítica sobre salarios:** En `data/Base_de_datos.csv`, la columna `salarios_nominal` corresponde a **RIPTE** (no al Índice de Salarios del INDEC). Por eso `indice_salarios` se descarga en un archivo separado (`data/indec_salarios.xlsx`).

> **Contexto general del área de scripts:** ver [`../CONTEXTO_Y_ARQUITECTURA.md`](../CONTEXTO_Y_ARQUITECTURA.md).

---

## 1. Configuración segura de tu clave `INDEC_API_KEY`

**No subas ni pegues tu clave en GitHub ni en el chat.** Tenés dos opciones locales:

1. **En un archivo `.env`** (no versionado) en la raíz o en esta carpeta:
   ```env
   INDEC_API_KEY=tu_clave_aqui
   ```
2. **Directamente en el campo contraseña** de la barra lateral de la app Streamlit (no se guarda en disco).

---

## 2. Cómo correrlo en local

```bash
pip install -r data_scripts/indec_api/requirements.txt
streamlit run data_scripts/indec_api/app_indec.py
```

O por CLI:

```bash
# Prueba rápida (5 filas) / actualización del año en curso
python -m data_scripts.indec_api.build_indec --dataset ipc_nacional --anio-desde 2026 --anio-hasta 2026 --merge

# Descarga completa de EMAE nivel general (desde 2004)
python -m data_scripts.indec_api.build_indec --dataset estimador-mensual-de-actividad-economica-nivel-general
```
