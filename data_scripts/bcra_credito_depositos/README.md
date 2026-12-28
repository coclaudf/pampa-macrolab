# BCRA Crédito Privado y Depósitos en USD (`bcra_credito_depositos/`)

Pipeline modular sin clave API para extraer las 3 series bancarias mensuales del modelo `M6` (`TANK_BM_LAB`) desde la **API oficial BCRA v4.0**.

## Mapeo de columnas

| Columna | ID BCRA v4.0 | Moneda | Unidad | Agregación |
|---|---:|---|---|---|
| `credito_privado_ars` | `117` | `ML` | **Millones de ARS** | Promedio mensual |
| `credito_privado_usd` | `125` | `ME` | **Millones de USD** | Promedio mensual |
| `depositos_privados_usd` | `108` | `ME` | **Millones de USD** | Promedio mensual |

## Uso

```bash
python -m data_scripts.bcra_credito_depositos.build_credito --desde 2004-01
python -m data_scripts.bcra_credito_depositos.build_credito --desde 2026-08 --merge
streamlit run data_scripts/bcra_credito_depositos/app_credito.py
```
