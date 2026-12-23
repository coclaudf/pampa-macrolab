# Contexto Maestro y Arquitectura — `data_scripts/`

> **Propósito de este documento:** Preservar el contexto técnico, fuentes oficiales, reglas de negocio y decisiones de diseño de todos los pipelines de extracción de datos de `pampa-macrolab`. Si una conversación se retira, se reinicia o se agota la ventana de contexto, **leer este archivo primero** antes de modificar o crear nuevos scrapers.

El objetivo de `data_scripts/` es **automatizar al máximo la actualización mensual de series macroeconómicas argentinas** para alimentar los modelos DSGE de `pampa-macrolab` **sin depender de agentes de IA** (usando scripts Python reproducibles y apps locales en Streamlit).

---

## 0. Lanzador Unificado y Consolidador Seguro

```bash
streamlit run data_scripts/app_hub.py
```

- Orquesta los 11 módulos sin modificarlos (`consolidator.py` + `app_hub.py`).
- Separa en pasos manuales: **(1)** barrido de módulos, **(2)** vista previa del diff (`solo_nuevos` vs `reemplazar_todo`, respetando `NaN` en meses intermedios de series trimestrales `pib_*`) y **(3)** exportación a `data_scripts/output/Base_de_datos_actualizada.csv` (+ `.xlsx`) para copiar y pegar en `data/`. **Nunca** sobreescribe `data/Base_de_datos.csv` automáticamente.

---

## 1. Mapa de Pipelines en `data_scripts/`

| Carpeta | Serie / Objetivo | Estado | Entrypoint local |
| :--- | :--- | :---: | :--- |
| [`rin_bcra/`](rin_bcra/README.md) | Reservas Internacionales Netas (RIN) mensuales del BCRA (`2004-01` → actualidad, MM USD) | ✅ Operativo | `streamlit run data_scripts/rin_bcra/app_rin.py` |
| [`resultado_primario_mecon/`](resultado_primario_mecon/README.md) | Resultado Primario SPNF Base Caja (Cuenta AIF MECON, fila `XIV)`, columna `TOTAL`, MM ARS) | ✅ Implementado *(correr local)* | `streamlit run data_scripts/resultado_primario_mecon/app_mecon.py` |
| [`embi_riesgo_pais/`](embi_riesgo_pais/README.md) | Riesgo País / EMBI+ Argentina (`1999-01-22` → actualidad, diario/mensual/trimestral, pbs) | ✅ Operativo | `streamlit run data_scripts/embi_riesgo_pais/app_embi.py` |
| [`indec_api/`](indec_api/README.md) | API-INDEC v1 (PostgREST + clave local): `ipc_nacional`, `emae`, `ipi_manufacturero`, `indice_salarios` *(≠ RIPTE)* | ✅ Implementado *(requiere `INDEC_API_KEY`)* | `streamlit run data_scripts/indec_api/app_indec.py` |
| [`bcra_monetarias/`](bcra_monetarias/README.md) | API BCRA v4.0 (sin clave) + **`panhis.xls`**: `reservas_usd` (prom. ×1e6), `base_monetaria`, `tasa_badlar`, `tc_oficial`, **`m2_privado`** (`M2[K]+M1[K]+M1[I]`) | ✅ Operativo | `streamlit run data_scripts/bcra_monetarias/app_bcra.py` |
| [`ccl_brecha/`](ccl_brecha/README.md) | Ámbito CCL + ArgentinaDatos fallback: `tc_ccl` (prom./cierre) y `brecha_ccl` decimal | ✅ Operativo | `streamlit run data_scripts/ccl_brecha/app_ccl.py` |
| [`datos_gob_ar/`](datos_gob_ar/README.md) | **`argentina.gob.ar` RIPTE oficial** (override 2025→hoy) + histórico `datos.gob.ar` (`158.1_REPTE_0_0_5`) | ✅ Operativo | `streamlit run data_scripts/datos_gob_ar/app_datos_gob.py` |
| [`bcra_itcrm_rem/`](bcra_itcrm_rem/README.md) | `itcrm-serie.xlsx` (`tcr` + rebase exacto `1.2089054` + MTD) y último informe **REM** IPC `% mensual` (BCRA) | ✅ Operativo | `streamlit run data_scripts/bcra_itcrm_rem/app_itcrm_rem.py` |
| [`indec_pib/`](indec_pib/README.md) | `sh_oferta_demanda_MM_YY.xls` (INDEC): `pib_corriente`, `pib_total`, `pib_agro_min`, `pib_no_transable`, `pib_industria` | ✅ Operativo | `streamlit run data_scripts/indec_pib/app_pib.py` |
| [`finanzas_deuda/`](finanzas_deuda/README.md) | `boletin_mensual_DD_MM_YYYY.xlsx` (Finanzas, hoja `A.1`): `deuda_bruta_usd` (match `0.0000`) | ✅ Operativo | `streamlit run data_scripts/finanzas_deuda/app_deuda.py` |
| [`indec_tot/`](indec_tot/README.md) | `ica_cuadros_DD_MM_YY.xls` (INDEC, hoja `c5`) + ref. trim. `82.2_ITI_2004_T_27`: `tot` | ✅ Operativo | `streamlit run data_scripts/indec_tot/app_tot.py` |
| [`indec_emae_ipi/`](indec_emae_ipi/README.md) | INDEC FTP sin clave (`sh_emae_mensual_base2004.xls` + `sh_ipi_manufacturero_YYYY.xls`): `emae_desestac`, `ipi_manufacturero` | ✅ Operativo | `streamlit run data_scripts/indec_emae_ipi/app_emae_ipi.py` |

> **Nota crítica de datos (RIPTE):** En `data/Base_de_datos.csv`, la columna `salarios_nominal` es **RIPTE**, no el Índice de Salarios del INDEC. Mantener `indec_salarios` como serie separada.
>
> **Nota crítica de datos (`pib_no_transable` — `TANK_3S`):** En `indec_pib/data/indec_pib_trimestral.xlsx/.csv` se guardan **dos** columnas:
> - `pib_no_transable` = `(pib_total - 0.22 * pib_agro_min) / 0.78` *(identidad contable exacta para `Base_de_datos.csv` / Filtro de Kalman de `TANK_3S`)*
> - `pib_no_transable_ep_real` = var. % i.a. real de sectores `E..P` del Cuadro 4 *(conservada solo para análisis propio; **no** se vuelca a `Base_de_datos.csv`).*

---

## 2. Convenciones para Todos los Scripts en `data_scripts/`

1. **Desacoplados del core DSGE:** Ningún módulo dentro de `data_scripts/` debe importar `core/`, `models/` ni `app_main.py`.
2. **Estructura modular estándar** (inspirada en `macro_auditor/`):
   - `config.py` — URLs oficiales, IDs de variables API, rutas, esquemas de columnas obligatorios.
   - `download.py` — Descarga con caché local en `cache/` (no versionado), reintentos, timeouts y fallback.
   - `parse_*.py` — Parser flexible que tolere cambios históricos de formato, nombres de columnas/filas y unidades.
   - `build_*.py` — Transformación, **actualización incremental por fecha/rango**, fusión con histórico, sanity checks y CLI (`if __name__ == "__main__":`).
   - `app_*.py` — Interfaz local **Streamlit** con:
     - Consulta / gráficos de la serie histórica.
     - Actualización **incremental** (un solo mes o rango) sin correr todo desde cero.
     - **Reconstrucción completa** desde cero.
     - Pestaña de auditoría / sanity checks y descargas Excel/CSV.
   - `data/` — Serie histórica consolidada (`.xlsx` + `.csv`) para carga instantánea sin red.
   - `cache/` — Descargas crudas temporales (`.xls`, `.xlsx`, `.json`), ignoradas por git mediante `.gitignore`.
   - `README.md` — Guía local, metodología y handoff específico del pipeline.
3. **Actualización incremental obligatoria:** Dado que ya existen series históricas largas (ej. 2004–2026), los scripts y apps deben permitir actualizar **solo el último mes (o un rango puntual)** y fusionarlo (`merge`) con la base guardada.
4. **Handoff persistente:** Cada vez que se resuelva un quirk de una fuente oficial (ej. enlaces rotos, asteriscos en fechas, cambios de plan de cuentas), **documentarlo acá y en el `README.md` de la subcarpeta**.

---

## 3. Especificación Conservada — Resultado Primario MECON (Cuenta AIF)

*(Contexto rescatado de la conversación previa `Scraping Riesgo País Rava` para cuando se incorpore en `data_scripts/resultado_primario_mecon/`)*

- **Fuente:** `https://www.mecon.gob.ar/onp/ejecucion/{AÑO}` (`2004` hasta año actual), bloque **"CUENTA AIF SEC. PÚBLICO NACIONAL - BASE CAJA - MENSUAL"**.
- **Unidad:** Millones de pesos (ARS), sin convertir.
- **Dato objetivo:** Fila que arranca con **`XIV)`** (Resultado / Superávit / Déficit Primario), en la **última columna** cuyo encabezado normalizado dice **`TOTAL`**.
- **Serie previa validada:** 273 observaciones continuas (`2004-01` a `2026-09`).
- **Variantes y quirks ya detectados (obligatorio contemplar):**
  - **Formato:** `.xls` (`xlrd`) en 2004–2019; mix `.xls`/`.xlsx` (`openpyxl(..., data_only=True)`) desde 2019/2020.
  - **Nombre de hoja:** por mes en 2004–2018 (`ENE-04`, `12-04`, `Dic`, `AIF NOV`, etc.); explícitamente `AIF` en los recientes. Priorizar `AIF` o la primera hoja.
  - **Índice de columna `TOTAL`:** 2004 → col 10 (11 cols, col 0 vacía + `EX-CAJAS PVCIALES`); 2015–2025 → col 9 (10 cols); 2026 → col 8 (9 cols, sin `EX-CAJAS PVCIALES`). Detectar **dinámicamente** la última columna `TOTAL`.
  - **Texto de la fila `XIV)`:** cambia entre `SUPERAVIT PRIMARIO SIN PRIVATIZAC.`, `SUPERAVIT PRIMARIO (XI-XII)`, `SUPERÁVIT PRIMARIO (XI-XII)` y `RESULTADO PRIMARIO (XI-XII)`, en col 1 (2004) o col 0 (2026).
  - **Enlace roto en MECON (`2007-09`):** el link en la página de 2007 apunta a `sep07.xls` (HTTP 404), pero el archivo real en el servidor es **`set07.xls`**. Implementar fallback automático `sep` → `set`.

---

## 4. Próximos Pasos Sugeridos

- [ ] Probar localmente `streamlit run data_scripts/rin_bcra/app_rin.py` y actualizar `2026-11` (y meses siguientes) desde la pestaña incremental.
- [ ] Reconstruir `data_scripts/resultado_primario_mecon/` siguiendo la sección 3 con el mismo patrón modular + Streamlit.
- [ ] Evaluar sumar otros scrapers de alta frecuencia (Riesgo País EMBI Rava, REM, IPC/EMAE INDEC, TCN/MEP/CCL).
- [ ] Opcional: agregar un botón o exportador que consolide las series actualizadas hacia `data/dataset_maestro_ar.csv` / `data/Base_de_datos.csv`.
