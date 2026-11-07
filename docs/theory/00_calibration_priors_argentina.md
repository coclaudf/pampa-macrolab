# Documentación Formal de Priors, Cotas Paramétricas y Respaldo Empírico para Argentina (2024Q1–2026Q3)

**Proyecto:** PAMPA-MacroLab v3.0 — Suite Multi-Escuela de Modelación Macroeconómica  
**Módulo:** Especificación de Priors Acotados y Optimización Supervisada (`scripts/calibrate_models.py`)  
**Ventana de Calibración del Régimen Vigente:** `2024Q1–2026Q3` ($T = 11$ trimestres)  
**Restricción Espectral de Estabilidad:** $\rho(P) < 0.85$ estricta (determinancia Blanchard-Kahn y convergencia de Lyapunov)

---

## Introducción Metodológica

La calibración estructural de modelos macroeconómicos dinámicos para la economía argentina enfrenta el desafío simultáneo de capturar **no-linealidades de alta inflación, indexación contractual, restricción externa y dolarización de portafolio** sin violar las condiciones de estabilidad asintótica ($\rho(P) < 0.85$) ni incurrir en sobreajuste muestral (*overfitting*). Siguiendo la tradición de estimación con información previa acotada en economías emergentes (Escudé, 2012; Berg, Karam & Laxton, 2006; Álvarez et al., 2019), cada parámetro estructural $\theta_j$ se restringe a un soporte compacto $[\underline{\theta}_j, \overline{\theta}_j]$ derivado directamente de microdatos oficiales (INDEC, SIPA, BCRA, MULC, BYMA) y de la literatura estructuralista y neokeynesiana sobre Argentina.

---

## 1. Mercado Laboral y Distribución del Ingreso

### 1.1. Fracción de Hogares *Hand-to-Mouth* (TANK-AR)
$$\lambda_{\text{htm}} \in [0.35, 0.50]$$
- **Fuente empírica:** Encuesta Permanente de Hogares (EPH-INDEC) y base SEDLAC/CEDLAS (Gasparini, Tornarolli & Gluzmann, 2019; Maurizio, 2021). En Argentina, la tasa de informalidad asalariada estructural oscila entre el $35\%$ y el $43\%$, a lo que se adiciona el segmento de trabajadores cuentapropistas de baja calificación sin acceso a líneas de crédito bancario formal ni tenencia de activos externos líquidos.
- **Respaldo teórico:** Campbell & Mankiw (1989), *"Consumption, Income, and Interest Rates: Reinterpreting the Time Series Evidence"*; Galí, López-Salido & Vallés (2007), *"Understanding the Effects of Government Spending on Consumption"*, *JEEA*. Justifica por qué la caída del salario real ($\hat{w}_t < 0$) tras una devaluación deprime el consumo agregado aun cuando los hogares ricardianos suavicen intertemporalmente.

### 1.2. Inercia Contractual e Histéresis del Salario Real (Todas las Escuelas)
$$\rho_w \in [0.55, 0.72]$$
- **Fuente empírica:** Sistema Integrado Previsional Argentino (SIPA) y Secretaría de Trabajo, Empleo y Seguridad Social (ex Ministerio de Trabajo). Documenta el acortamiento endógeno de la duración de los Convenios Colectivos de Trabajo (CCT) desde revisiones anuales hacia cláusulas gatillo y revisiones trimestrales o bimestrales en regímenes de inflación elevada, junto con la persistencia de pérdidas reales tras saltos cambiarios discretos.
- **Respaldo teórico:** Frenkel (1983, 1984), *"Salarios industriales e inflación: el período 1976-82"*, *Desarrollo Económico*; Heymann & Leijonhufvud (1995), *High Inflation: The Arne Ryde Memorial Lectures*. Modela la recuperación salarial gradual, monótona y sin sobrepaso espurio ($\hat{w}_t \le 0$ ante devaluación pura).

### 1.3. Elasticidad del Producto / Consumo ante el Salario Real
$$\alpha_w, \; \alpha_{w,\text{pk}} \in [0.22, 0.32]$$
- **Fuente empírica:** Dirección Nacional de Cuentas Nacionales — Cuenta de Generación del Ingreso (INDEC). La participación de la masa salarial remunerada en el Valor Agregado Bruto (VAB) a precios básicos se ubica históricamente en el rango $40\%–46\%$, con una propensión marginal a consumir bienes domésticos significativamente superior a la del excedente bruto de explotación.
- **Respaldo teórico:** Díaz-Alejandro (1963), *"A Note on the Impact of Devaluation and the Redistributive Effect"*, *JPE*; Taylor (1991), *Income Distribution, Inflation, and Growth*; Blecker (2002, 2011), *"Distribution, Demand and Growth in Neo-Kaleckian Macro Models"*.

---

## 2. Fijación de Precios, Calvo y Pass-Through Cambiario

### 2.1. Probabilidad Trimestral de No Reoptimización de Precios (TANK-AR)
$$\theta_{\text{calvo}} \in [0.35, 0.50]$$
- **Fuente empírica:** Microdatos del Índice de Precios al Consumidor (IPC-INDEC) y relevamientos de alta frecuencia de *PriceStats / Billion Prices Project*. En contextos de inflación moderada-alta en Argentina, la frecuencia mensual de cambio de precios se sitúa entre el $25\%$ y el $35\%$, lo que implica una duración media de precios de $4$ a $6$ meses ($\theta_{\text{calvo}}$ trimestral entre $0.35$ y $0.50$, sustancialmente inferior al $0.75$ estándar de economías desarrolladas con inflación baja).
- **Respaldo teórico:** Calvo (1983), *"Staggered Prices in a Utility-Maximizing Framework"*, *JME*; Álvarez, Beraja, Gonzalez-Rozada & Neumeyer (2019), *"From Hyperinflation to Stable Prices: Argentina's Evidence on Menu Cost Models"*, *Quarterly Journal of Economics / AER*; Cavallo (2018), *"Scraped Data and Sticky Prices"*, *Review of Economics and Statistics*.

### 2.2. Inercia de Indexación Retrospectiva y Mark-Up ($\omega_{\text{index}} / \psi_1 / \beta_{\text{lag}}$)
$$\omega_{\text{index}}, \; \psi_1, \; \beta_{\text{lag}} \in [0.45, 0.65]$$
- **Fuente empírica:** Relevamiento de Expectativas de Mercado (REM-BCRA) y estimaciones de curvas de Phillips híbridas de la Subgerencia General de Investigaciones Económicas del BCRA. Refleja la indexación de contratos comerciales, alquileres, tarifas y listas mayoristas a la inflación pasada ($\pi_{t-1}$).
- **Respaldo teórico:** Galí & Gertler (1999), *"Inflation Dynamics: A Structural Econometric Analysis"*, *JME*; Christiano, Eichenbaum & Evans (2005), *"Nominal Rigidities and the Dynamic Effects of a Shock to Monetary Policy"*, *JPE*; Bastourre, Castagnino & Roffo (2012), *Ensayos Económicos BCRA*.

### 2.3. Pass-Through Cambiario Oficial al IPC ($\psi_2 / \alpha_e / \kappa_q$)
$$\psi_2, \; \alpha_e, \; \kappa_q \in [0.28, 0.40]$$
- **Fuente empírica:** Ponderación de bienes transables directos (alimentos exportables, combustibles, bienes industriales con insumos importados) en la canasta del IPC Nacional (INDEC, $33\%–38\%$) y elasticidad de precios mayoristas importados (IPIM-INDEC).
- **Respaldo teórico:** Carrera, Feliz & Panigo (2000), *"El traspaso de las devaluaciones a precios en Argentina"*; D'Amato, Garegnani & Sardi (2007), *"El traspaso del tipo de cambio a precios en la Argentina"*, *Ensayos Económicos BCRA*. Garantiza que ante una devaluación el efecto costo de reposición domine sobre la brecha de producto, eliminando cualquier deflación espuria ($\pi_t \ge 0$).

---

## 3. Sector Externo y Balanza Comercial

### 3.1. Elasticidad Ingreso de las Importaciones ($\eta_m$)
$$\text{elas\_imp\_y} \; (\eta_m) \ge 1.90 \quad (\text{rango operativo } [1.90, 3.00])$$
- **Fuente empírica:** Series de Balanza de Pagos, Intercambio Comercial Argentino (ICA-INDEC) y Cuentas Nacionales INDEC. La estructura productiva argentina presenta una elevada elasticidad ingreso de las importaciones de bienes intermedios, piezas y accesorios para bienes de capital y combustibles ante expansiones de la absorción interna.
- **Respaldo teórico:** Thirlwall (1979), *"The Balance of Payments Constraint as an Explanation of International Growth Rate Differences"*, *BNL Quarterly Review*; Porta, Santarcángelo & Schorr (CEPAL, 2014); Braun & Joy (1968), *"A Model of Economic Stagnation: A Case Study of the Argentine Economy"*, *Economic Journal*.

### 3.2. Rezago de Curva J y Efecto Valuación en Reservas Netas ($\chi_{\text{costo}} / \chi_j$)
$$\chi_{\text{costo}}, \; \chi_j \in [0.035, 0.075]$$
- **Fuente empírica:** Informe de Evolución del Mercado de Cambios y Balance Cambiario (MULC-BCRA). Captura el descalce temporal de corto plazo ($t=1$) entre el encarecimiento inmediato de compromisos comerciales/financieros en divisas y la liquidación estacional diferida de exportaciones agroindustriales.
- **Respaldo teórico:** Magee (1973), *"Currency Contracts, Pass-Through, and Devaluation"*, *Brookings Papers on Economic Activity*; Krugman & Taylor (1978), *"Contractionary Effects of Devaluation"*, *Journal of International Economics*.

### 3.3. Participación del Sector Transable Primario y Energético (SOE-Multisectorial)
$$\omega_{\text{prim}} \in [0.18, 0.28]$$
- **Fuente empírica:** Matriz Insumo-Producto (MIP) y agregación del VAB de Agricultura, Ganadería, Minería Metalífera/Litio e Hidrocarburos no convencionales (Vaca Muerta) en Cuentas Nacionales INDEC, incluyendo sus encadenamientos directos de transporte y molienda.
- **Respaldo teórico:** Salter (1959), *"Internal and External Balance: The Role of Price and Expenditure Effects"*, *Economic Record*; Swan (1960), *"Economic Control in a Dependent Economy"*; Corden & Neary (1982), *"Booming Sector and De-Industrialisation in a Small Open Economy"*, *Economic Journal*.

---

## 4. Bloque Financiero y Política Monetaria

### 4.1. Sensibilidad del Dólar Financiero CCL y Arbitraje Bimonetario ($\beta_{\text{ccl}}$)
$$\beta_{\text{ccl}} \in [0.65, 0.85]$$
- **Fuente empírica:** Series diarias y trimestrales de tipos de cambio implícitos en bonos soberanos y ADRs (Contado con Liquidación y MEP en BYMA / MAE, 2019–2026). Mide la elasticidad de transmisión entre la paridad cambiaria oficial, el riesgo soberano y la cotización financiera libre.
- **Respaldo teórico:** Damill, Frenkel & Juvenal (2015), *"Contracción económica, devaluación y controles cambiarios"*, *CEPAL / CEDES*; Rapetti (2013), *"Macroeconomic Policy Coordination in a Competitive Real Exchange Rate Strategy for Development"*.

### 4.2. Suavizamiento de Tasa e Intensidad de la Regla de Taylor con Dominancia Cuasifiscal
$$\rho_i \in [0.68, 0.78], \qquad \phi_\pi \in [1.03, 1.15]$$
- **Fuente empírica:** Estimaciones del modelo DSGE institucional ARGEM y del marco *Forecasting and Policy Analysis System* (FPAS) del BCRA. En presencia de pasivos remunerados e indexados, el banco central suaviza la trayectoria de la tasa nominal ($\rho_i \in [0.68, 0.78]$) y calibra una reacción a la inflación que satisface el Principio de Taylor ($\phi_\pi > 1.0$) pero evita espiralizar el déficit cuasifiscal ($\phi_\pi \le 1.15$).
- **Respaldo teórico:** Escudé (2012), *"ARGEM: A DSGE Model with Banks and Monetary/Macroprudential Policies for Argentina"*, *BCRA*; Berg, Karam & Laxton (2006), *"A Practical Model-Based Approach to Monetary Policy Analysis: Overview"*, *IMF Working Paper*.

---

## 5. Síntesis de Cotas Admisibles y Función de Pérdida Supervisada

| Bloque Estructural | Parámetro | Escuelas Aplicables | Cota Mín ($\underline{\theta}$) | Cota Máx ($\overline{\theta}$) | Fuente Empírica Principal |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **1. Mercado Laboral** | `lambda_htm` | `TANK_AR` | `0.350` | `0.500` | EPH-INDEC / CEDLAS |
| **1. Mercado Laboral** | `rho_w` | Todas (M1–M5) | `0.550` | `0.720` | SIPA / Sec. de Trabajo (CCT) |
| **1. Mercado Laboral** | `alpha_w` / `alpha_w_pk` | Todas (M1–M5) | `0.220` | `0.320` | Cuentas Nacionales INDEC |
| **2. Precios y Pass-Through** | `theta_calvo` | `TANK_AR` | `0.350` | `0.500` | Microdatos IPC-INDEC / PriceStats |
| **2. Precios y Pass-Through** | `omega_index` / `psi_1` / `beta_lag` | Todas (M1–M5) | `0.450` | `0.650` | REM-BCRA / Investigaciones BCRA |
| **2. Precios y Pass-Through** | `psi_2` / `alpha_e` / `kappa_q` | Todas (M1–M5) | `0.280` | `0.400` | Canasta IPC Transable / IPIM-INDEC |
| **3. Sector Externo** | `elas_imp_y` ($\eta_m$) | Todas (M1–M5) | `1.900` | `3.000` | Balanza de Pagos / ICA-INDEC |
| **3. Sector Externo** | `chi_costo` / `chi_j` | Todas (M1–M5) | `0.035` | `0.075` | Balance Cambiario MULC-BCRA |
| **3. Sector Externo** | `omega_prim` | `SOE_MULTI` | `0.180` | `0.280` | MIP / VAB Agro-Minería-Energía INDEC |
| **4. Financiero y Monetario** | `beta_ccl` | Todas (M1–M5) | `0.650` | `0.850` | Series BYMA / MAE (2019–2026) |
| **4. Financiero y Monetario** | `rho_i` | Todas (M1–M5) | `0.680` | `0.780` | Modelo ARGEM / FPAS BCRA |
| **4. Financiero y Monetario** | `phi_pi` | M1–M4 | `1.030` | `1.150` | Modelo ARGEM / FPAS BCRA |

### Función Objetivo de Optimización Supervisada (`2024Q1–2026Q3`)

Para cada escuela macroeconómica $m \in \{\text{QPM\_AR}, \text{SOE\_MULTI}, \text{TANK\_AR}, \text{HANK\_LITE}, \text{PK\_SFC}\}$, el motor `scripts/calibrate_models.py` resuelve mediante `scipy.optimize.minimize` (`method="L-BFGS-B"`):

$$\min_{\theta \in [\underline{\theta}, \overline{\theta}]} \; \mathcal{L}(\theta) = \sum_{v \in \mathcal{V}} w_v \frac{\frac{1}{T}\sum_{t=2024\text{Q1}}^{2026\text{Q3}} \left[y_{\text{obs},v,t} - y_{\text{sim},v,t}(\theta)\right]^2}{\text{Var}\!\left(y_{\text{obs},v}\right)} + \mathcal{P}_{\text{estabilidad}}(\theta) + \mathcal{P}_{\text{signos}}(\theta)$$

donde:
- **Pesos macroeconómicos ($w_v$):**
  - Inflación Anualizada (`pi_anual`): $w_{\pi} = 1.5$
  - Salario Real (`w_real`): $w_{w} = 1.4$
  - Crecimiento del PIB (`y_growth`): $w_{y} = 1.2$
  - Variación de Reservas Internacionales Netas (`delta_nfa`): $w_{\text{rin}} = 1.2$
  - Brecha Cambiaria CCL (`brecha`): $w_{\text{b}} = 1.0$
- **Penalizaciones duras ($\mathcal{P}$):**
  1. **Barrera espectral estricta ($\rho < 0.85$):** Si $\rho(\theta) \ge 0.85$, se suma $+5000 \cdot (\rho(\theta) - 0.85)^2$.
  2. **Determinancia Blanchard-Kahn y Lyapunov:** Si el sistema no cumple estabilidad BK/Lyapunov, se suma $+50000$.
  3. **Coherencia teórica ante shock cambiario ($\varepsilon_q > 0$):** Si ante una devaluación del $+10\%$ el salario real presenta ganancias espurias ($\max_h \hat{w}_h > 0$) o la inflación presenta deflación ($\min_h \hat{\pi}_h < 0$), se suma $+10000$.
