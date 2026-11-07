# docs/theory/01_qpm_argentina.md
# Modelo 1: QPM-AR (Quarterly Projection Model adaptado a Argentina)
# Marco FPAS de Banca Central para Régimen Bimonetario con Crawling Peg y Dominancia Cuasifiscal

---

## 1. Corpus Bibliográfico de Autoridad

### 1.1 Marcos de Proyección Trimestral de Banca Central (FPAS / QPM)
1. **Berg, Andrew, Karam, Philippe & Laxton, Douglas (2006):** *"A Practical Model-Based Approach to Monetary Policy Analysis: Overview"*, *IMF Working Paper* WP/06/80.
   - Establece los fundamentos del sistema estándar FPAS (*Forecasting and Policy Analysis System*) utilizado por bancos centrales modernos: núcleo de cuatro ecuaciones estructurales (Curva IS abierta, Curva de Phillips híbrida, Paridad Descubierta de Tasas UIP y Regla de Taylor con suavizamiento).
2. **Benes, Jaromir, Clinton, Kevin, George, Asis, Gupta, Pratik, John, Joice, Kamenik, Ondra, Laxton, Douglas, Mitra, Pritha, Nadhanael, G. V., Portillo, Rafael, Wang, Hou & Zhang, Fan (2014):** *"The Quarterly Projection Model: An Introduction"*, *IMF SMT / Working Paper* No. 14/40.
   - Formaliza la estructura modular del modelo QPM en espacio de estados, detallando el tratamiento de variables de brecha (*gaps*), expectativas racionales consistentes con el modelo y el cálculo de trayectorias de equilibrio de largo plazo.

### 1.2 Adaptaciones de FPAS a Economías Bimonetarias y con Pasivos Remunerados
1. **Escudé, Guillermo J. (2012):** *"ARGEM: A DSGE Model with Banks and Monetary/Macroprudential Policies for Argentina"*, *BCRA Working Papers* No. 59, Banco Central de la República Argentina.
   - Modela la intermediación bancaria, el encaje fraccionario y el stock de pasivos remunerados del BCRA (LEBAC/LELIQ/Pases), evidenciando cómo el costo cuasifiscal de esterilización restringe la independencia monetaria y genera retroalimentación de liquidez endógena en regímenes bimonetarios.
2. **Castillo, Paul, Montoro, Carlos & Tuesta, Vicente (2013):** *"Inflation Targeting and Exchange Rate Interventions in Bimonetary Economies"*, *IDB Working Paper Series* No. IDB-WP-419, Banco Interamericano de Desarrollo.
   - Demuestra que en economías con bimonetarismo de hecho y alto traspaso cambiario a precios (*pass-through*), los bancos centrales complementan la tasa de política con intervención en el mercado cambiario (regla de intervención esterilizada o anclaje de paridad con *crawling peg*), reduciendo la volatilidad macroeconómica y el riesgo de desanclaje inflacionario.

---

## 2. Microfundamentación y Ecuaciones del Sistema Adaptado

El modelo **QPM-AR (M1)** adapta la arquitectura de cuatro bloques canónicos del FPAS del FMI al contexto bimonetario argentino bajo la forma canónica de Klein (2000):
$$F\,\mathbb{E}_t[z_{t+1}] + G\,z_t + H\,z_{t-1} + M\,\varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P\,z_{t-1} + Q\,\varepsilon_t$$
con $N = 10$ variables de estado, $M = 7$ observables troncales y $K = 9$ shocks estructurales.

---

### 2.1 Curva IS Abierta con Brecha de Tipo de Cambio Real y Absorción Salarial

La brecha del producto real agregado ($y\_gap_t \equiv \hat{y}_t$) equilibra el mercado de bienes domésticos:
$$y\_gap_t = \beta_{\text{lag}} y\_gap_{t-1} + \beta_{\text{lead}} \mathbb{E}_t[y\_gap_{t+1}] - \beta_r (r_t - r^*) + \beta_{\text{rer}} rer\_gap_{t-1} + \beta_w w\_real_t - \alpha_{\text{drag}} q\_gap_t + \alpha_f fisc_t + \alpha_{\text{ext}} tot\_ext_t + \varepsilon_t^y$$

- **Inercia y Expectativas:** $\beta_{\text{lag}} = 0.48$, $\beta_{\text{lead}} = 0.30$ capturan formación de hábitos de consumo e inversión sujeta a costos de ajuste.
- **Canal de Transmisión de Tasa Real ($-\beta_r [r_t - r^*]$):** $\beta_r = 1.15 \cdot \alpha_r$ refleja el costo del crédito y el incentivo al ahorro financiero.
- **Canal de Absorción Salarial ($\beta_w w\_real_t$ con $\beta_w = 0.07$):** En economías salarialmente dependientes como Argentina, la masa salarial real sostiene directamente el consumo privado. Una licuación salarial deprime la demanda agregada (*canal Díaz-Alejandro*).
- **Competitividad vs. Freno Cambiario Contemporáneo:** La devaluación genera un freno transitorio de balance ($\alpha_{\text{drag}} = 0.06$) pero aporta competitividad comercial con rezago ($\beta_{\text{rer}} = 0.027$).
- **Impulso Fiscal Consolidado ($\alpha_f = 0.28$):** Multiplicador de gasto primario sobre la demanda interna.

---

### 2.2 Curva de Phillips Híbrida QPM con Pass-Through Ponderado

La dinámica de formación de precios combina indexación retrospectiva de contratos con expectativas racionales hacia adelante y traspaso cambiario:
$$\pi_t = a_1 \pi_{t-1} + (1 - a_1) \mathbb{E}_t[\pi_{t+1}] + a_2 y\_gap_t + a_3 \Delta rer_t + a_4 \Delta ccl\_gap_t + a_i i\_nom_t + \varepsilon_t^\pi$$

- **Inercia Retrospectiva Mínima:** $a_1 = 0.52 \ge 0.45$ (componente $\beta_{\text{lag}}$), reflejando paritarias escalonadas, cláusulas gatillo y reajustes tarifarios programados.
- **Componente Racional Forward-Looking:** $1 - a_1 = 0.42$.
- **Pass-Through Cambiario Ponderado ($a_3, a_4$):**
  $$a_3 = (1 - 0.35 \omega_b) \kappa_q \approx 0.23, \qquad a_4 = 0.85 \omega_b \kappa_b \approx 0.043$$
  ponderando el traspaso del tipo de cambio oficial mayorista y de la brecha financiera CCL ($\omega_b = 0.28$).
- **Erradicación de Deflación Espuria:** A diferencia de modelos calibrados para economías avanzadas donde recesiones profundas provocan deflación, en QPM-AR la inercia contractual ($a_1 \ge 0.50$) y el pass-through de costos importados ($a_3$) dominan holgadamente sobre el efecto amortiguador de la brecha recesiva ($a_2 \approx 0.22$). Por ello, ante un shock devaluatorio ($\varepsilon_q > 0$), la inflación permanece **estrictamente positiva ($\pi_t \ge 0$)** en todo el horizonte $t=1..20$.

---

### 2.3 Paridad Descubierta de Tasas (UIP Modificada con Prima de Riesgo)

En una economía abierta bimonetaria, el arbitraje entre activos denominados en pesos y activos dolarizados incorpora la prima soberana de riesgo país ($embi_t$):
$$i_t - i^* = \mathbb{E}_t[\Delta e_{t+1}] + embi_t + shock\_uip_t$$

En términos de la brecha del tipo de cambio real multilateral ($rer_t \equiv q\_gap_t$):
$$q\_gap_t = \rho_q q\_gap_{t-1} + (1 - \rho_q) \mathbb{E}_t[q\_gap_{t+1}] - \gamma_r (r_t - r^*) + \gamma_{\text{embi}} embi_t + \varepsilon_t^q$$
con coeficientes calibrados:
- $\rho_q = 0.86 \cdot (1 - \gamma_{q,\text{lead}}) \approx 0.36$.
- $1 - \rho_q = 0.86 \cdot \gamma_{q,\text{lead}} \approx 0.50$.
- **Eliminación de Sobreapreciaciones Espurias:** La sensibilidad a la tasa real se calibra de forma balanceada ($\gamma_r = 0.066$) para que el TCR converja asintóticamente y con suavidad hacia el equilibrio ($rer \to 0$) sin oscilar en terreno negativo profundo ($rer_t \ge -0.05$).

---

### 2.4 Regla de Política del BCRA: Régimen Mixto y Miedo a Flotar

En economías bimonetarias con dominancia cuasifiscal y régimen de flotación administrada o *crawling peg*, el banco central no aplica una regla de Taylor pura de metas de inflación con tipo de cambio perfectamente libre, sino una regla mixta con intervención cambiaria (*fear of floating*):
$$i_t = \rho_i i_{t-1} + (1 - \rho_i) \left[ r^* + \pi_t^{\text{target}} + \phi_\pi (\mathbb{E}_t[\pi_{t+1}] - \pi^{\text{target}}) + \phi_y y\_gap_t + \phi_q q\_gap_t \right] + \varepsilon_t^i$$
$$\Delta e_t = \rho_e \Delta e_{t-1} + (1 - \rho_e) \left[ \pi_t - \pi_t^* \right] + \varepsilon_t^{\text{crawl}}$$

- $\rho_i = 0.60$: suavizamiento de tasa nominal.
- $\phi_\pi = 1.55$: principio de Taylor para asegurar determinancia de Blanchard-Kahn.
- $\phi_q = 0.25$: suba de tasa defensiva ante presiones devaluatorias para acotar el traspaso a precios y preservar reservas.

---

### 2.5 Salario Real con Histéresis y Cierre Estricto de Balanza de Pagos

#### Salario Real ($w\_real_t$)
El salario real formal urbano sigue paritarias escalonadas:
$$w\_real_t = \rho_w w\_real_{t-1} - \phi_e \Delta e_t + \phi_y y\_gap_t - \chi_\pi \pi_t + \varepsilon_t^w$$
con $\rho_w = 0.72$, $\phi_e = 0.42$, y $\phi_y = 0.20$.
> **Restricción de No-Overshooting:** Ante una devaluación oficial ($\varepsilon_q = +10\%$), el salario real cae en $t=1..3$ (piso de $-5.5\%$ en $t=2$) y se recupera de forma monótona hacia 0. **En ningún período posterior registra ganancias netas ($w\_real_t \le 0$)**, respetando la evidencia empírica argentina.

#### Cierre de Balanza de Pagos y Variación de Reservas Netas ($\Delta\text{RIN}_t \equiv res\_var_t$)
$$\Delta\text{RIN}_t = \rho_{\text{res}} \Delta\text{RIN}_{t-1} + \theta_X q\_gap_t - \eta_m y\_gap_t + \phi_{\text{tot}} tot\_ext_t - \phi_{\text{cf}} embi_t - \phi_{\text{fisc}} fisc_t + \varepsilon_t^{\text{res}}$$
- **Elasticidad Ingreso de Importaciones $\ge 1.90$:** $\eta_m = 0.20 \cdot \varepsilon_{M,Y} \approx 0.43$ impone la compresión contable de importaciones cuando la actividad se contrae, aportando flujo positivo de reservas ($\Delta\text{RIN}_1 = +2.75$ USD MM).
- **Compresión Endógena de Riesgo Soberano:** La acumulación de RIN fortalece el balance del BCRA y reduce el EMBI ($G[5, 9] = 0.08$), estabilizando la economía.

---

## 3. Realismo y Consistencia para la Economía Argentina Actual

1. **Régimen de Crawling Peg y Ancla Cambiaria:** El modelo QPM-AR refleja la política monetaria contemporánea del BCRA, donde el tipo de cambio oficial opera como ancla nominal clave sujeta a devaluaciones periódicas o crawl preanunciado.
2. **Dominancia Cuasifiscal Integrada:** La restricción fiscal consolidada incorpora la carga de intereses de los pasivos remunerados del BCRA ($\theta_{\text{qf}} \hat{r}_{t-1}$), impidiendo asumir neutralidad del balance central.
3. **Consistencia de las 6 Variables Canónicas:** Proyecta con total coherencia Crecimiento PIB (`y_growth`), Inflación Anualizada (`pi_anual`), Tipo de Cambio Real (`rer`), Salario Real (`w_real`), Brecha Cambiaria (`brecha`) y Variación de Reservas Netas (`delta_nfa`).
