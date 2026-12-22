# RIN BCRA — Pipeline Modular y App Streamlit

Serie histórica mensual de **Reservas Internacionales Netas (RIN)** del Banco Central de la República Argentina (BCRA) expresada en **millones de USD** (`2004-01` hasta la actualidad).

> **Contexto general del área de scripts:** ver [`../CONTEXTO_Y_ARQUITECTURA.md`](../CONTEXTO_Y_ARQUITECTURA.md).

---

## 1. Cómo correr la app en local

Desde la raíz del repositorio `pampa-macrolab`:

```bash
pip install -r data_scripts/rin_bcra/requirements.txt
streamlit run data_scripts/rin_bcra/app_rin.py
```

También podés usar el pipeline por línea de comandos (CLI):

```bash
# Actualizar solo un mes puntual y fusionar con el histórico local
python -m data_scripts.rin_bcra.build_rin --desde 2026-11 --hasta 2026-11 --merge

# Reconstruir toda la serie desde cero (2004-01 hasta hoy)
python -m data_scripts.rin_bcra.build_rin --desde 2004-01 --force
```

---

## 2. Arquitectura de Módulos

| Archivo | Responsabilidad |
| :--- | :--- |
| `config.py` | URLs oficiales BCRA, IDs de variables API v4.0, rutas y esquema canónico de columnas (`OUTPUT_COLUMNS`, `RESUMEN_ANUAL_COLUMNS`). |
| `download.py` | Descarga los balances contables `.xls` (con autodetección de enlace actualizado en `bcra.gob.ar`, caché local y reintentos) y consulta paginada a la API Monetaria v4.0. |
| `parse_balance.py` | Parser flexible para `estados-resumidos-activos-pasivos-bcra-serie-anual-1998-actualidad.xls` (maneja unidades, headers espaciados tipo `P  A  S  I  V  O` y fechas con notas como `31/12/2015 (*)`) y `balbcrhis.xls` (Depósitos Gobierno Nacional en ME). |
| `build_rin.py` | Homologa escalas a millones de USD, cruza con API BCRA v4.0, calcula las 3 variantes de RIN, fusiona actualizaciones incrementales y ejecuta sanity checks. |
| `app_rin.py` | Interfaz Streamlit con 4 pestañas: **Serie Histórica**, **Actualizar Fecha / Rango**, **Reconstrucción Completa** y **Auditoría y Resumen**. |
| `data/` | `rin_bcra_mensual_2004_2026.xlsx` (hojas `RIN_Mensual` y `Resumen_Fin_de_Año`) y `.csv`. |
| `cache/` | Descargas temporales del BCRA (ignorado por git). |

---

## 3. Fuentes Oficiales Consumidas

1. **Balances Semanales (Serie anual):**
   - `https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/estados-resumidos-activos-pasivos-bcra-serie-anual-1998-actualidad.xls`
   - Fallback automático scrapeando `https://www.bcra.gob.ar/estados-resumidos-activos-pasivos-semanales/` o `Serieanual.xls` (nota: `Serieanual.xls` quedó congelado a mediados de 2026).
2. **Balance Consolidado Histórico (para aislar Depósitos Gobierno Nacional en ME):**
   - `https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/balbcrhis.xls` (hoja `B.C.R.A.`).
3. **API Monetaria BCRA v4.0:**
   - Base: `https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias/{idVariable}`
   - `75`: Reservas Internacionales Brutas (MM USD)
   - `76`: Préstamos BIS / REPO / Pase pasivo en dólares con el exterior (MM USD)
   - `84`: Tipo de cambio de valuación contable (ARS/USD)
   - `158`: Títulos emitidos en ME / BOPREAL (MM USD, contraste)

> Nota técnica: `download.py` usa `verify=False` y headers de navegador para evitar rechazos SSL/WAF del servidor del BCRA.

---

## 4. Fórmulas y Esquema de Salida

- **`RIN_Liquidez_BCRA`**:
  `Reservas_Brutas_USD - Encajes_ME_USD - Swap_y_Otras_Oblig_ME_USD - Prestamos_BIS_REPO_USD - Otros_Depositos_SEDESA_ME_USD`
- **`RIN_Neta_Tesoro`**:
  `RIN_Liquidez_BCRA - Depositos_Gobierno_ME_USD`
- **`RIN_Neta_Tesoro_sin_BOPREAL`**:
  `RIN_Neta_Tesoro - Titulos_ME_BOPREAL_USD`

Notas de mapeo contable (`serie semanal YYYY`):
- `Encajes_ME_USD` ← `CUENTAS CORRIENTES EN OTRAS MONEDAS`
- `Otros_Depositos_SEDESA_ME_USD` ← `MEDIOS DE PAGO EN OTRAS MONEDAS` + `OTROS DEPOSITOS VARIOS`
- `Org_Int_y_Conv_ME_USD` ← `OBLIGACIONES CON ORGANISMOS INTERNACIONALES` + `DEUDAS POR CONVENIOS MULTILATERALES DE CRÉDITO`
- `Swap_y_Otras_Oblig_ME_USD` ← `OTROS PASIVOS` desde `2014-10` (configurable desde la app)
- `Titulos_ME_BOPREAL_USD` ← subcuenta `-en Moneda Extranjera` bajo `TITULOS EMITIDOS POR EL B.C.R.A.`
- `Depositos_Gobierno_ME_USD` ← `balbcrhis.xls` (`Del Gobierno nacional / En moneda extranjera`, col 29)

---

## 5. Notas de Auditoría y Mejora Aplicada (Diciembre 2026)

- En el archivo Excel original subido (`2004-01` a `2026-10`, 274 meses), el parser anterior había ignorado las columnas de fecha de fin de año escritas como texto con asterisco (ej. `'31/12/2015 (*)'`), tomando en su lugar el corte del `23/12` en los cierres `2014-12` a `2021-12` y `2023-12`.
- `parse_balance.py` ya corrige esto usando `re.search` sin ancla de fin de línea, tomando el cierre real `31/12`.
- Al correr una **Reconstrucción Completa** desde la app, se obtienen los **275+ meses continuos** incluyendo esos cierres `31/12` corregidos y los meses nuevos (`2026-11`, etc.).
- El histórico subido originalmente en `data/rin_bcra_mensual_2004_2026.xlsx` se dejó intacto para que decidas cuándo actualizarlo o reconstruirlo desde la app.
