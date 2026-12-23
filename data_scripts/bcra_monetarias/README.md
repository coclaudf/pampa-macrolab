# BCRA Monetarias y Cambiarias (API v4.0) — Pipeline Modular y App Streamlit

Extrae **sin clave** desde la API oficial del BCRA (`https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias`) las series monetarias y cambiarias en **promedio mensual** (exacto mismo criterio que `data/Base_de_datos.csv`) y también **cierre fin de mes**.

> **Contexto general del área de scripts:** ver [`../CONTEXTO_Y_ARQUITECTURA.md`](../CONTEXTO_Y_ARQUITECTURA.md).

---

## 1. Mapeo exacto verificado contra `data/Base_de_datos.csv`

| Columna | BCRA `idVariable` | Agregación | Escala | Coincidencia |
| :--- | :---: | :---: | :---: | :---: |
| `reservas_usd` | `1` | Promedio mensual | `× 1.000.000` (USD unidades) | ✅ Exacto |
| `base_monetaria` | `15` | Promedio mensual | Miles de ARS | ✅ Exacto |
| `tasa_badlar` | `7` | Promedio mensual | % TNA (bancos privados) | ✅ Exacto |
| `tc_oficial` | `5` | Promedio mensual | ARS/USD (Com. "A" 3500) | ✅ Exacto |
| `m2_total_bcra` *(referencia)* | `109` | Promedio mensual | Miles de ARS | ℹ️ M2 total |
| `m2_transacc_priv_bcra` *(referencia)* | `197` | Promedio mensual | Desde `2021-01` | ℹ️ M2 transacc. priv. |

---

## 2. Cómo correrlo en local

```bash
pip install -r data_scripts/bcra_monetarias/requirements.txt
streamlit run data_scripts/bcra_monetarias/app_bcra.py
```

O por CLI:

```bash
# Actualizar solo el último mes (o un rango) y fusionar
python -m data_scripts.bcra_monetarias.build_bcra --desde 2026-11 --hasta 2026-12 --merge

# Reconstruir toda la serie 2004-01 hasta hoy
python -m data_scripts.bcra_monetarias.build_bcra --desde 2004-01
```

---

## 3. Archivos de Salida (`data/`)

- `bcra_monetarias_mensual.xlsx` con 3 hojas: `Mensual_Promedio`, `Mensual_Cierre` y `Ultimos_12_Meses`.
- `bcra_monetarias_mensual.csv` (promedios mensuales).
