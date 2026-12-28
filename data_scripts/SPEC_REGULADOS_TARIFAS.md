# Especificación y Relevamiento de Fuentes — Scraper de Tarifas / `IPC Regulados`

> **Propósito:** Permitir al agente de `data_scripts/` construir un módulo modular (`data_scripts/regulados_tarifas/`) que releve mensualmente —y, donde exista fuente estructurada, construya un histórico— los principales componentes de **`IPC Regulados`** (20% de la canasta IPC INDEC) **sin depender exclusivamente de portales de noticias**, dejando medios/RSS solo como *fallback* para rubros sin API oficial (ej. prepagas, telecomunicaciones).

---

## 1. Mapa de Fuentes Oficiales Verificadas (por rubro)

| Rubro | Peso aprox. en `Regulados` | Fuente oficial primaria | Formato / Tipo | Histórico | Dificultad |
|---|---|---|---|---|---|
| **Combustibles (nafta/gasoil)** | **Alto** | **Secretaría de Energía — `datos.gob.ar`:**<br>• *Precios en Surtidor (Res. 314/2016)*<br>• *Precios combustibles por período (Res. 1104)* (`https://datos.gob.ar/dataset/energia-precios-volumenes-eess---resolucion-110404`) | **CSV / API CKAN** (`datos.gob.ar`) | ✅ Largo (mensual ARS/litro) | **Baja** *(ideal para arrancar primero)* |
| **Electricidad (AMBA / Nacional)** | **Alto** | **ENReGE** *(fusión ENRE + ENARGAS desde mayo 2026)*:<br>• `https://www.argentina.gob.ar/enre/tarifas`<br>• **Boletín Oficial Primera Sección:** `https://www.boletinoficial.gob.ar/seccion/primera` | HTML + PDF / Resoluciones | Parcial (anexos PDF `IF-...`) | **Media–Alta** (requiere parsear resoluciones/anexos) |
| **Gas Natural** | **Alto** | **ENReGE / ex-ENARGAS:**<br>• `https://www.enargas.gob.ar/`<br>• **Boletín Oficial Primera Sección** + `argentina.gob.ar/normativa/nacional/` | HTML + PDF / Resoluciones | Parcial (por distribuidora/fecha de vigencia) | **Media–Alta** |
| **Subte y Premetro (CABA)** | **Bajo–Medio** | `https://buenosaires.gob.ar/subte/pases-y-tarifas-especiales-0` | HTML estático (valor $ por tramo SUBE) | No directo (snapshot mensual) | **Baja** |
| **Colectivos / Trenes AMBA** | **Medio–Alto** | **Boletín Oficial** (Secretaría de Transporte) y GCBA *(fórmula mensual `IPC(t-2) + adicional` en CABA/PBA)* | Resoluciones HTML / PDF | Parcial | **Media** |
| **Agua y Cloacas (AySA)** | **Bajo–Medio** | **Boletín Oficial** (Secretaría de Obras Públicas / ERAS) — variación del coeficiente `K` | Resoluciones HTML / PDF | Parcial | **Media** |
| **Prepagas** | **Alto** | Sin API pública centralizada (las empresas notifican por mail/carta ~15–20 días antes). **Fallback:** RSS/búsqueda de noticias (*"aumento prepagas [mes] [año]"*) + limpieza estructurada. | Texto / Noticias | No estructurado | **Alta** (ideal con script + agente limpiador) |
| **Telecomunicaciones / Educación privada** | **Bajo–Medio** | Sin API pública unificada. **Fallback:** noticias de fin de mes (*"aumentos [mes] [año]"*) o input manual en Streamlit. | Texto / Noticias | No estructurado | **Alta** |

---

## 2. Arquitectura Recomendada (Enfoque Híbrido: Script + Agente Limpiador)

1. **Capa 1 — Script determinístico (`data_scripts/regulados_tarifas/`):**
   - **Descarga automática y reproducible** de las fuentes limpias:
     - `combustibles_res1104.py` / `combustibles_res314.py` → promedio mensual nacional (o ponderado GBA/Pampeana) en ARS/litro → variación `% m/m`.
     - `boletin_oficial.py` → busca avisos de la Primera Sección publicados entre el **25 del mes `t-1` y el 5 del mes `t`** que mencionen `ENREGE`, `ENARGAS`, `ENRE`, `AySA`, `Transporte`, `cuadro tarifario`, `combustible`, guardando texto y link en `cache/`.
     - `subte_caba.py` → snapshot mensual de la tarifa `1 a 20 viajes SUBE registrada` (ej. `$1.966,00` dic-2026).
2. **Capa 2 — Agente limpiador / estructurador (opcional, solo para texto libre):**
   - Toma los textos crudos de las resoluciones del Boletín Oficial (y, si faltan rubros como prepagas/telecom, las notas de fin de mes *"Aumento por aumento: qué sube en [mes]"*) y devuelve **un JSON estructurado y auditable** por mes con fuente, fecha de vigencia y `% m/m` estimado.
3. **Salida compatible con `pampa-macrolab`:**
   - Archivo `data_scripts/regulados_tarifas/data/regulados_componentes_mensual.csv` con columnas:
     - `fecha` (`YYYY-MM`)
     - `combustibles_m` (`% m/m`, desde Res. 1104/314 — **histórico real verificable**)
     - `electricidad_m` (`% m/m`, estimado o `NaN`)
     - `gas_m` (`% m/m`, estimado o `NaN`)
     - `agua_m` (`% m/m`, estimado o `NaN`)
     - `transporte_m` (`% m/m`, estimado o `NaN`)
     - `prepagas_m` (`% m/m`, estimado o `NaN`)
     - `telecom_m` (`% m/m`, estimado o `NaN`)
     - `regulados_est_m` (`% m/m` ponderado — alimenta el casillero **`Var. mensual Regulados anunciada (%)`** del Ridge Nowcast en `app_main.py`)
     - `fuente_nota` (trazabilidad de URL/resolución)

---

## 3. Primer Paso de Alto Retorno (para validar empíricamente)

Antes de construir el scraper de noticias/PDFs, el experimento de **mayor retorno y menor esfuerzo** es:
1. Bajar el **histórico mensual de `combustibles_m`** desde `datos.gob.ar` (Res. 1104 / Res. 314).
2. Probarlo directamente en el backtest de `run_ridge_ipc_nowcast` (`core/monthly_nowcast.py`) para medir cuánto baja el error de `IPC Regulados` (hoy `MAE = 1.22 pp`) y de `IPC Total`.
3. Recién después sumar `ENReGE` (luz/gas) + `Boletín Oficial` + *fallback* de noticias para prepagas.
