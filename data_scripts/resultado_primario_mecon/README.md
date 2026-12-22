# Resultado Primario MECON — Pipeline Modular y App Streamlit

Serie histórica mensual del **Resultado Primario del Sector Público Nacional Base Caja (Cuenta AIF)** en **millones de ARS** (`2004-01` hasta la actualidad).

> **Contexto general del área de scripts:** ver [`../CONTEXTO_Y_ARQUITECTURA.md`](../CONTEXTO_Y_ARQUITECTURA.md).

---

## 1. Cómo correrlo en local

Desde la raíz del repositorio `pampa-macrolab`:

```bash
pip install -r data_scripts/resultado_primario_mecon/requirements.txt
streamlit run data_scripts/resultado_primario_mecon/app_mecon.py
```

O por línea de comandos (CLI):

```bash
# Actualizar solo un mes puntual y fusionar con el histórico local
python -m data_scripts.resultado_primario_mecon.build_mecon --desde 2026-10 --hasta 2026-11 --merge

# Reconstruir toda la serie desde cero (2004-01 hasta hoy)
python -m data_scripts.resultado_primario_mecon.build_mecon --desde 2004-01 --force
```

---

## 2. Arquitectura de Módulos

| Archivo | Responsabilidad |
| :--- | :--- |
| `config.py` | URL base (`mecon.gob.ar/onp/ejecucion/{year}`), rutas, esquema de columnas y alias de meses. |
| `download.py` | Descubre los enlaces Excel mensuales debajo de **"CUENTA AIF ... BASE CAJA - MENSUAL"**, maneja caché en `cache/` y aplica fallback automático `sep` → `set` (por el enlace roto `sep07.xls` → `set07.xls`) y `.xls` ↔ `.xlsx`. |
| `parse_aif.py` | Lee `.xls` (`xlrd`) y `.xlsx` (`openpyxl data_only=True`), prioriza la hoja `AIF` (o la primera), detecta dinámicamente la **última columna `TOTAL`** (col 10 en 2004, col 9 en 2015–2025, col 8 en 2026) y extrae la fila **`XIV)`**. |
| `build_mecon.py` | Orquesta extracción completa o incremental, fusiona con el histórico, calcula `Resumen Anual`, ejecuta sanity checks y expone CLI. |
| `app_mecon.py` | Interfaz Streamlit con 4 pestañas: **Serie Histórica**, **Actualizar Fecha / Rango**, **Reconstrucción Completa** y **Auditoría y Resumen**. Acepta subir un `.xlsx/.csv` previo (compatibilidad automática con columnas `Fecha (Año-Mes)` / `Resultado Primario (Millones ARS)` del Excel anterior). |

---

## 3. Nota de Conectividad

Desde la VM remota donde se creó este módulo, `www.mecon.gob.ar` devolvió timeout en conexión (HTTP/HTTPS) — típico bloqueo/filtro regional a IPs de nube. Por eso **la primera extracción o carga del Excel previo debe correrse localmente en tu compu** (o subiendo tu `resultado_primario_mecon_2004_2026.xlsx` en la barra lateral de la app).
