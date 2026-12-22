# EMBI+ / Riesgo País Argentina — Pipeline Modular y App Streamlit

Serie histórica de **Riesgo País (EMBI+ Argentina)** en puntos básicos (`pbs`) desde **`1999-01-22`** hasta la actualidad, con exportación automática en frecuencia **diaria, mensual y trimestral** (lista para alimentar modelos DSGE).

> **Contexto general del área de scripts:** ver [`../CONTEXTO_Y_ARQUITECTURA.md`](../CONTEXTO_Y_ARQUITECTURA.md).

---

## 1. Cómo correrlo en local

Desde la raíz del repositorio `pampa-macrolab`:

```bash
pip install -r data_scripts/embi_riesgo_pais/requirements.txt
streamlit run data_scripts/embi_riesgo_pais/app_embi.py
```

También por línea de comandos (CLI):

```bash
# Actualizar SOLO el último dato y fusionarlo con el histórico local
python -m data_scripts.embi_riesgo_pais.build_embi --mode latest --merge

# Actualizar un rango puntual (ej. últimos días) y fusionarlo
python -m data_scripts.embi_riesgo_pais.build_embi --mode range --desde 2026-12-01 --merge

# Reconstruir toda la serie desde cero (1999-01-22 hasta hoy)
python -m data_scripts.embi_riesgo_pais.build_embi --mode full
```

---

## 2. Fuentes Utilizadas (con fallback automático)

1. **ArgentinaDatos API** (primaria para reconstrucción completa y `/ultimo`):
   - Histórico completo: `https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais`
   - Último dato: `https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais/ultimo`
2. **Ámbito Financiero** (primaria para actualización por rango y fallback):
   - Rango `YYYY-MM-DD`: `https://mercados.ambito.com/riesgopais/historico-general/{desde}/{hasta}`

Ambas fuentes fueron verificadas en diciembre 2026 y coinciden exactamente (`100%` en los valores contrastados).

---

## 3. Archivos de Salida (`data/`)

- `embi_argentina_historico.xlsx` con 3 hojas:
  - `EMBI_Diario` (`fecha`, `EMBI_pbs`, `fuente`)
  - `EMBI_Mensual` (`fecha_ym`, `EMBI_promedio`, `EMBI_cierre`, `EMBI_min`, `EMBI_max`, `EMBI_mediana`, `dias_con_dato`)
  - `EMBI_Trimestral` (`fecha_yq`, `EMBI_promedio`, `EMBI_cierre`, `EMBI_min`, `EMBI_max`, `dias_con_dato`)
- `embi_argentina_diario.csv` y `embi_argentina_mensual.csv`.
