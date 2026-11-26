# Diccionario de Datos y Transformaciones — PAMPA-MacroLab v3.5

Este documento es la referencia operativa para cargar y actualizar la base mensual **`data/Base_de_datos.csv`** (28 columnas) y entender exactamente qué transformaciones aplica automáticamente el script **`data/monthly_bridge.py`** para generar el dataset trimestral maestro **`data/dataset_maestro_ar.csv`** (21 columnas: `trimestre` + 20 series numéricas).

---

## 1. Formato del Archivo `data/Base_de_datos.csv`

| Propiedad | Regla exacta |
| :--- | :--- |
| **Delimitador de columnas** | Punto y coma (`;`) |
| **Separador decimal** | Punto (`.`). Si hubiera separadores de miles con coma (`,`), el script los limpia automáticamente. |
| **Columna de fecha** | `fecha` en formato `YYYY-MM` (ej. `2026-09`, `2026-10`), ordenada cronológicamente sin saltos ni filas vacías al final. |
| **Celdas faltantes** | Dejar vacío (`;;`). Nunca escribir `N/D`, `-` o `0` cuando un dato aún no se publicó. |
| **Frecuencia de series trimestrales** | Las columnas trimestrales (`pib_total`, `pib_agro_min`, `pib_no_transable`, `pib_industria`, `pib_corriente`) se cargan **en el último mes del trimestre** (marzo, junio, septiembre, diciembre) o repetidas en los 3 meses; el script toma el último dato válido del trimestre (`.last()`). |

---

## 2. Diccionario Completo de las 28 Columnas de `Base_de_datos.csv`

### A. Precios e Inflación (6 columnas)

| # | Columna en `Base_de_datos.csv` | Unidad exacta a cargar | Fuente recomendada | Ejemplo real (`2026-09`) | Transformación automática en `monthly_bridge.py` | Salida en `dataset_maestro_ar.csv` |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `fecha` | Texto `YYYY-MM` | Calendario | `2026-09` | Agrupa meses en trimestres `YYYYQ#`. Solo incluye trimestres completos (3 meses) en `dataset_maestro_ar.csv`. | `trimestre` (`2026Q3`) |
| 2 | `ipc_m` | **`% m/m`** (ej. `2.1` = +2.1% mensual) | INDEC IPC Nivel General | `2.4` | 1) Construye índice acumulado base 100 (`ipc_idx`). 2) Compone los 3 meses del trimestre y anualiza: $\left[\prod_{m=1}^{3}(1 + r_m/100)\right]^{4} - 1$. | `ipc_total` (`% anualiz.`) |
| 3 | `ipc_nucleo_m` | **`% m/m`** | INDEC IPC Núcleo | `2.1` | Misma composición trimestral anualizada. | `ipc_nucleo` (`% anualiz.`) |
| 4 | `ipc_regulados_m` | **`% m/m`** | INDEC IPC Regulados | `2.8` | Misma composición trimestral anualizada. | `ipc_regulados` (`% anualiz.`) |
| 5 | `ipc_bienes_m` | **`% m/m`** | INDEC IPC Bienes | `2.0` | Misma composición trimestral anualizada. **Observable directa de $\pi_t$ (Phillips Transable) en `TANK_3S`.** | `ipc_bienes` (`% anualiz.`) |
| 6 | `ipc_servicios_m` | **`% m/m`** | INDEC IPC Servicios | `3.2` | Misma composición trimestral anualizada. **Observable directa de $\pi_{nt}$ (Phillips No Transable) en `TANK_3S`.** | `ipc_servicios` (`% anualiz.`) |
| 7 | `rem_ipc_exp` | **`% m/m`** (mediana esperada) | BCRA REM (próximo mes) | `1.9` | Anualizada a `rem_ipc_exp_ann` como control/benchmark en desagregación mensual (no entra en Kalman). | *(Uso mensual / benchmark)* |

---

### B. Dinero, Tasas y Mercado Cambiario (7 columnas)

| # | Columna en `Base_de_datos.csv` | Unidad exacta a cargar | Fuente recomendada | Ejemplo real (`2026-09`) | Transformación automática en `monthly_bridge.py` | Salida en `dataset_maestro_ar.csv` |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 8 | `base_monetaria` | **Millones de ARS** (promedio mensual) | BCRA Informe Monetario | `44,612,000` | Cargada como control monetario mensual. | *(Uso mensual / diagnóstico)* |
| 9 | `m2_privado` | **Miles de ARS** (promedio mensual, moneda nacional) | BCRA `PANHIS` (`Billetes y monedas fuera del sist. fin. + Cta. Cte. Privada + Caja de Ahorro Privada`) | `82,804,906,727` | 1) Deflacta por `ipc_idx`: `m2_real_idx = (m2_privado / ipc_idx) * 100`. 2) Promedio trimestral y variación **% i.a. (4Q)**. *(Al ser variación % i.a., es invariante a la escala siempre que toda la serie esté en la misma unidad: miles de ARS).* | `m2_real_var` (`% i.a. real`) |
| 10 | `tasa_badlar` | **`% TNA`** (ej. `38.5` = 38.5% TNA) | BCRA BADLAR Bancos Privados | `38.2` | Mapeada a `tasa_bcra` por continuidad histórica 2004–2026. Promedio trimestral. | `tasa_bcra` (`% TNA`) |
| 11 | `tc_oficial` | **ARS / USD** (tipo de cambio vendedor/mayorista) | BCRA Com. "A" 3500 | `1,355.0` | Promedio mensual; se usa el **dato de cierre de trimestre (`.last()`)** para valuar `deuda_bruta_usd` en pesos al calcular `deuda_pib`. | *(Insumo de `deuda_pib`)* |
| 12 | `tc_ccl` | **ARS / USD** | Mercado / CCL implícito | `1,410.0` | Control mensual de paridad financiera. | *(Uso mensual / control)* |
| 13 | `brecha_ccl` | **Decimal** (ej. `0.07` = 7%) o **`%`** (`7.0`) | `(tc_ccl / tc_oficial) - 1` | `0.041` | **Autodetección de escala:** si `max(|brecha_ccl|) <= 5.0`, multiplica automáticamente por `100` para convertir a puntos porcentuales (`pp`). Luego promedio trimestral. | `brecha_ccl` (`% / pp`) |
| 14 | `tcr` | **Índice** (ITCRM multilateral, dic-2015 = 100) | BCRA ITCRM | `96.4` | Promedio trimestral directo. | `tcr` (`Índice`) |

---

### C. Actividad Económica Real y Salarios (8 columnas)

| # | Columna en `Base_de_datos.csv` | Unidad exacta a cargar | Fuente recomendada | Ejemplo real (`2026-09`) | Transformación automática en `monthly_bridge.py` | Salida en `dataset_maestro_ar.csv` |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 15 | `emae_desestac` | **Índice desestacionalizado** (base 2004 = 100) | INDEC EMAE Desest. | `151.8` | Calcula `emae_yoy` trimestral y ajusta un **puente OLS histórico (`PIB ~ EMAE_yoy`, $r \approx 0.99$)** para nowcastear `pib_total` cuando el dato trimestral de INDEC aún no se publicó. También extiende `pib_corriente` junto con `ipc_idx`. | *(Puente OLS de `pib_total` y `pib_corriente`)* |
| 16 | `ipi_manufacturero` | **Índice** (base 2004 = 100) | INDEC IPI Manufacturero | `124.5` | Calcula `ipi_yoy` trimestral y ajusta un **puente OLS histórico (`VAB Industria ~ IPI_yoy`, $r = 0.9958$)** para nowcastear `pib_industria` en trimestres pendientes (ej. `2026Q3`). | *(Puente OLS de `pib_industria`)* |
| 17 | `salarios_nominal` | **ARS nominales o Índice salarial** (ej. RIPTE / Índice Salarios) | SIPA / RIPTE / INDEC | `1,620,400` | 1) Deflacta por `ipc_idx`: `salario_real_idx = (salarios_nominal / ipc_idx) * 100`. 2) Promedio trimestral y variación **% i.a. (4Q)**. | `salario_real` (`% i.a. real`) |
| 18 | `pib_total` | **`% i.a.`** trimestral (ej. `-1.2`) | INDEC Cuentas Nacionales | *(vacío en Q pendiente)* | Toma `.last()` del trimestre. Si está vacío, rellena con el puente OLS de `emae_desestac`. | `pib_total` (`% i.a.`) |
| 19 | `pib_agro_min` | **`% i.a.`** trimestral (VAB Agro + Energía + Minería) | INDEC Cuentas Nacionales | *(vacío en Q pendiente)* | Toma `.last()` del trimestre. Si está vacío y `pib_total` existe, estima con puente AR(1) + PIB/EMAE + ToT. | `pib_agro_min` (`% i.a.`) |
| 20 | `pib_no_transable` | **`% i.a.`** trimestral (VAB No Primario = 78%) | INDEC / Identidad contable | *(reconciliado)* | **Identidad contable exacta:** se reconcilia automáticamente como $(\text{PIB} - 0.22 \cdot \text{AgroMin}) / 0.78$ para garantizar cierre exacto en los modelos sectoriales. | `pib_no_transable` (`% i.a.`) |
| 21 | `pib_industria` | **Nivel real VAB** (millones de ARS a precios de 2004, ej. `112,450`) o **`% i.a.`** | INDEC VAB Industria Manufacturera | `110,820` | **Autodetección:** si `median(|pib_industria|) > 200`, convierte automáticamente el nivel real VAB a variación **% i.a. (4Q)**. Si falta el último trimestre, rellena con el puente OLS de `ipi_manufacturero`. | `pib_industria` (`% i.a.`) |
| 22 | `pib_corriente` | **Millones de ARS anualizados** (INDEC Cuadro 8, sin desestacionalizar) | INDEC Cuadro 8 (PIB a precios corrientes) | *(vacío en Q pendiente)* | 1) Si falta el trimestre más reciente, lo estima con $PIB_{t-4} \times (EMAE_t / EMAE_{t-4}) \times (IPC_t / IPC_{t-4})$. 2) Divide por `4` (`pib_q_nom = pib_corriente / 4`) para pasar de tasa anualizada a flujo trimestral real, y suma 4 trimestres móviles (**PIB LTM 4Q**) como denominador de `fisc_primario` y `deuda_pib`. | *(Denominador de `fisc_primario` y `deuda_pib`)* |

---

### D. Sector Externo, Fiscal y Deuda Soberana (6 columnas)

| # | Columna en `Base_de_datos.csv` | Unidad exacta a cargar | Fuente recomendada | Ejemplo real (`2026-09`) | Transformación automática en `monthly_bridge.py` | Salida en `dataset_maestro_ar.csv` |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 23 | `reservas_usd` | **USD enteros** (ej. `41,250,000,000` = USD 41.25 bn) | BCRA Reservas Internacionales Brutas | `41,100,000,000` | Divide por `1e9` (`reservas_usd_bn`), toma cierre de trimestre (`.last()`) y calcula la diferencia trimestral $\Delta_q = R_t - R_{t-1}$. | `reservas_netas_var` (`USD miles de mill.`) |
| 24 | `reservas_netas_usd` | **USD millones** (criterio `RIN_Neta_Tesoro`, ej. `7780.0` = +USD 7.78 bn; negativo si son negativas) | BCRA Balance Semanal / Metodología FMI + Depósitos Tesoro | `7,780.0` | Divide por `1000` (`rin_stock_bn`) y toma cierre de trimestre (`.last()`). **Observable directa de `rin_stock` en `TANK_3S`.** | `rin_stock_bn` (`USD miles de mill.`) |
| 25 | `tot` | **Índice** (base 2004 = 100) | INDEC Índice de Términos de Intercambio | `134.2` | Promedio trimestral directo. | `tot` (`Índice`) |
| 26 | `embi` | **Puntos básicos (`pb`)** (ej. `580` = 580 pb) | J.P. Morgan EMBI+ Argentina | `575` | Promedio trimestral directo. *(Internamente los modelos escalan 1 unidad de estado `embi` = `100 pb`.)* | `embi` (`pb`) |
| 27 | `fisc_primario` | **Millones de ARS mensuales** (base caja, signo `+` superávit / `-` déficit) | MECON / AIF Resultado Primario SPN | `695,000` | Suma los 3 meses del trimestre, calcula la suma móvil de 4 trimestres (**LTM 4Q**) y divide por el **PIB nominal LTM 4Q** (`pib_corriente / 4` acumulado 4Q) $\times 100$. Depura estacionalidad de aguinaldo/diciembre. | `fisc_primario` (`% PIB LTM`) |
| 28 | `deuda_bruta_usd` | **USD millones** (stock total de Deuda Bruta Administración Central valuada en USD) | MECON Secretaría de Finanzas (Informes Mensuales de Deuda) | `452,300` | Toma cierre de trimestre (`.last()`) de `deuda_bruta_usd` y de `tc_oficial`, convierte a millones de ARS (`deuda_bruta_usd * tc_oficial`) y divide por el **PIB nominal LTM 4Q** $\times 100$. **Observable directa de `d_pib` en `TANK_3S`.** | `deuda_pib` (`% PIB`) |

---

## 3. Mapa de Uso en los Modelos (`TANK_3S` vs `TANK_MS`)

El dataset maestro `data/dataset_maestro_ar.csv` contiene **20 series numéricas** (`2020Q1–2026Q3` sin valores faltantes):

| Serie en `dataset_maestro_ar.csv` | Unidad | `TANK_3S` (`N=20, M=19, K=14`) | `TANK_MS` (`N=13, M=12, K=11`) |
| :--- | :--- | :---: | :---: |
| `pib_total`, `pib_agro_min`, `pib_no_transable` | `% i.a.` | ✅ Nativa | ✅ Nativa |
| `pib_industria` | `% i.a.` | ✅ Nativa (`y_ind`) | 🔁 Satélite |
| `ipc_total` | `% anualiz.` | ✅ Nativa (`pi`) | ✅ Nativa (`pi`) |
| `ipc_nucleo` | `% anualiz.` | ✅ Nativa (`pi_core`) | 🔁 Satélite |
| `ipc_regulados` | `% anualiz.` | ✅ Nativa (`pi_reg`) | 🔁 Satélite |
| `ipc_bienes` | `% anualiz.` | ✅ Nativa (`pi_t`) | 🔁 Satélite |
| `ipc_servicios` | `% anualiz.` | ✅ Nativa (`pi_nt`) | 🔁 Satélite |
| `tcr`, `brecha_ccl`, `tasa_bcra`, `embi`, `fisc_primario`, `tot`, `salario_real`, `reservas_netas_var` | Varias | ✅ Nativa | ✅ Nativa |
| `rin_stock_bn` | `USD miles de mill.` | ✅ Nativa (`rin_stock`) | 🔁 Satélite |
| `deuda_pib` | `% PIB` | ✅ Nativa (`d_pib`) | 🔁 Satélite |
| `m2_real_var` | `% i.a. real` | 🔁 Satélite (diagnóstico monetario) | 🔁 Satélite |

---

## 4. Checklist Rápida para Cargar un Nuevo Mes

1. **Agregar la fila nueva** al final de `data/Base_de_datos.csv` con `fecha` en formato `YYYY-MM` (sin dejar filas vacías al final).
2. **Chequear las 5 unidades más propensas a error de escala:**
   - `m2_privado`: siempre en **miles de ARS** (orden de magnitud actual: `~80,000,000,000`).
   - `reservas_usd`: en **USD enteros** (`~41,000,000,000`).
   - `reservas_netas_usd`: en **USD millones** (`~7,800`, alineado a la fecha correcta).
   - `deuda_bruta_usd`: en **USD millones** (`~452,000`).
   - `fisc_primario` y `pib_corriente`: ambos en **millones de ARS** (`pib_corriente` tal como sale anualizado de INDEC Cuadro 8).
3. **Sincronizar el dataset maestro** (desde la Pestaña 9 **Datos** de la app o corriendo en terminal):
   ```bash
   .venv/bin/python -c "from data.monthly_bridge import sync_master_from_monthly; df, info = sync_master_from_monthly(); print(df.shape, info['audit']['remaining_nans'])"
   ```
4. **Verificar que `remaining_nans` sea `{}`** (cero NaNs en la ventana `2020Q1–último trimestre completo`).

---

## 5. Series de Referencia FAE SPNF (`data/fae_spnf_trimestral.csv` y `data/fae_spnf_mensual.csv`)

A partir de noviembre 2026 el repositorio versiona las series oficiales del Balance Cambiario del BCRA (*Anexo Estadístico del Mercado de Cambios*) de Formación de Activos Externos del Sector Privado No Financiero (SPNF), separadas con `;` y expresadas en **USD miles de millones (`USD bn`)**, signo BCRA (**negativo = compra neta / salida de divisas**):

| Archivo | Frecuencia y Cobertura | Columnas | Identidad / Notas |
|---|---|---|---|
| `data/fae_spnf_mensual.csv` | Mensual (`2003-01-01` a `2026-09-01`, 285 obs) | `fecha`, `trimestre`, `fae_spnf_bn`, `fae_billetes_bn`, `fae_divisas_bn`, `canje_ext_bn`, `fae_personas_humanas_bn` | `fae_spnf_bn = bal040 / 1000 = mlc087 / 1000`. Identidad exacta: `fae_spnf_bn == fae_billetes_bn + fae_divisas_bn` ($\max |\Delta| \le 10^{-6}$). |
| `data/fae_spnf_trimestral.csv` | Trimestral (`2003Q1` a `2026Q3`, 95 obs, `n_meses = 3`) | `trimestre`, `fae_spnf_bn`, `fae_billetes_bn`, `fae_divisas_bn`, `canje_ext_bn`, `fae_personas_humanas_bn`, `n_meses` | Suma exacta de los 3 meses del trimestre. `fae_personas_humanas_bn` (sin Sector Público) tiene cobertura continua sin huecos desde `2007Q1` (`2007-01-01`) hasta `2026Q3`. |

> **Nota metodológica (¿por qué NO se agrega como columna observable de `dataset_maestro_ar.csv` / Filtro de Kalman `2020–2026`?):** Durante el cepo (`2020Q1–2025Q1`), `fae_spnf_bn` estuvo comprimida cerca de cero (media `-0.11 bn/trim`) porque la presión cambiaria se descargaba en `brecha_ccl`. Desde abril 2025 (`2025Q2–2026Q3`, media `-9.03 bn/trim`), vuelve al régimen abierto tipo `2016–2019` (media `-6.52 bn/trim`). Incluir la serie cruda en un Kalman lineal `2020–2026` mezclaría dos regímenes con elasticidades 10x–20x distintas. Por ello, las series se mantienen en `data/` como **base de calibración externa y monitoreo**, mientras que en `TANK_3S` el canal opera mediante el switch `fae_open_regime` en la Ec. 5 (`res_var`).
