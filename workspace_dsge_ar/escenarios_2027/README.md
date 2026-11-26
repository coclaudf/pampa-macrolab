# Suite de Escenarios 2027 — PAMPA-MacroLab (`TANK_3S`, Régimen Sin Cepo)

Esta carpeta contiene los archivos `.json` listos para importar en la **Pestaña 4 (Laboratorio OOS)** de `app_main.py`, junto con el pack gráfico interactivo para stream (`escenarios_pesimistas_2027_stream.html`).

---

## 1. Paso previo: Calibración del Sandbox (Pestaña 3)

Antes de importar los escenarios en el Laboratorio OOS, cargá en la **Pestaña 3 (Sandbox / Calibración)** el JSON:

- **`workspace_dsge_ar/calibracion_tank3s_sin_cepo_uip_endogena_2027.json`**

Este archivo parte de la calibración base validada (`calibracion_tank3s_24_11_2026_recomendada.json`) y deja listos los parámetros de `TANK_3S` para el régimen sin cepo 2026–2027:

| Parámetro | Valor | Rol en las simulaciones 2027 |
| :--- | :---: | :--- |
| `fae_open_regime` | `1.0` | Activa régimen sin cepo (FAE SPNF en Ec. 5 + UIP endógena en Ec. 4) |
| `eta_fae_embi` | `0.80` | Drenaje FAE de reservas por `+100 pb` de EMBI (USD bn/trim) |
| `eta_fae_q` | `0.11` | Drenaje FAE asimétrico ante atraso cambiario (`q_gap < 0`) |
| `eta_fae_r` | `0.035` | Alivio financiero / carry de tasa real sobre FAE |
| `eta_q_embi` | `0.40` | Sensibilidad endógena del TCR al EMBI sin cepo (~+2,2% acum. / +100 pb) |
| `eta_q_r` | `0.02` | Freno cambiario adicional por tasa real sin cepo |
| `eta_q_rin` | `0.02` | Presión cambiaria adicional ante escasez/caída de RIN |
| `alpha_q` | `-0.05` | Efecto balance / hoja de balance sobre demanda doméstica |
| `eta_ind_q` | `0.22` | Sensibilidad industrial moderada al TCR |

---

## 2. Catálogo de Escenarios 2027 (Pestaña 4 — Laboratorio OOS)

| Archivo JSON | Modo Dólar (`eps_e`) | Descripción rápida |
| :--- | :---: | :--- |
| `escenario_1_optimista_desinflacion_2027.json` | Exógeno | Desinflación consolidada, EMBI comprimido, recuperación de actividad y RIN |
| `escenario_2_base_consenso_2027.json` | Exógeno | Escenario base consenso 2027 |
| `escenario_4_pesimista_revisado_con_anclas.json` | Exógeno | **4B — Pesimista con Anclas:** EMBI 1.550 pb, brecha 26%, anclas contenidas (IPC 29,2%, TCN \$2.389, PIB -1,38%) |
| `escenario_5_pesimista_desanclado_2018_19.json` | Exógeno | **5 — Pesimista Desanclado (2018–19):** Quiebre de expectativas con `eps_e` manual (IPC 48,7%, TCN \$2.766, PIB -2,35%) |
| `escenario_5b_pesimista_desanclado_tc_endogeno.json` | **100% Endógeno** | **5B — Pesimista Desanclado sin `eps_e`:** El dólar deriva solo vía UIP sin cepo (TCN \$2.776, IPC 47,9%, PIB -1,10%, Salario -12,0%, RIN -2,91 bn) |
| `escenario_5b_pol1_apreton_monetario.json` | **100% Endógeno** | **Paquete 1 sobre 5B:** Sólo apretón monetario (Tasa hasta 56% TNA) sin tocar oficial → TCN \$2.725, IPC 54,4% YoY, PIB -2,62%, Deuda 86,3% |
| `escenario_5b_pol2_ancla_financiera_regulados.json` | **100% Endógeno** | **Paquete 2 sobre 5B:** Compresión EMBI (-300 pb) + Brecha (-8 pp) + Tarifas suaves (27Q4: 12%) → TCN \$2.452, IPC 39,3% YoY, Salario -8,8%, RIN +0,43 bn |
| `escenario_5b_pol3_paquete_mixto.json` | **100% Endógeno** | **Paquete 3 sobre 5B:** Mixto (Tasa 52% + Ancla Financiera + Tarifas suaves + Paritarias +0,8 pp/trim) → TCN \$2.458, IPC 40,2% YoY, Salario -7,6%, PIB -1,55%, RIN +0,38 bn |

---

## 3. Pack Gráfico para Stream

- **`escenarios_pesimistas_2027_stream.html`**: archivo autocontenido (abrir directo en cualquier navegador) con selector de escenario (`4B`, `5 Exógeno`, `5B Endógeno`, `Comparativa`), selector de fondo (`Negro`, `Slate`, `Claro`), tarjetas con dólar nominal y exportación de 1 clic en PNG (placa completa o 5 PNGs separados).
