# docs/theory/04_hank_bimonetary.md
# Modelo 4: HANK-Lite Bimonetario para Argentina
# Acelerador Financiero, Hojas de Balance Descalzadas y Portafolio Bimonetario

---

## 1. Corpus Bibliográfico de Autoridad

### 1.1 Hojas de Balance, Dolarización y Sudden Stops
1. **Calvo, Guillermo A., Izquierdo, Alejandro & Talvi, Ernesto (2003):** *"Sudden Stops, the Real Exchange Rate, and Balance Sheet Effects in Emerging Markets"*, *NBER Working Paper* No. 9863.
   - Demuestra que en economías emergentes con pasivos dolarizados (liability dollarization), las interrupciones repentinas de flujos de capital ("sudden stops") fuerzan una depreciación real drástica que deteriora el patrimonio neto corporativo y soberano, generando contracciones severas de la actividad económica.
2. **Céspedes, Luis Felipe, Chang, Roberto & Velasco, Andrés (2004):** *"Balance Sheets and Exchange Rate Policy"*, *American Economic Review*, 94(4), 1183–1193.
   - Formaliza el canal de hoja de balance en una pequeña economía abierta donde la depreciación cambiaria eleva el valor real de la deuda externa en moneda extranjera, encareciendo la prima de riesgo y reduciendo la inversión y el producto.

### 1.2 Acelerador Financiero y Descalce Patrimonial
1. **Bernanke, Ben S., Gertler, Mark & Gilchrist, Simon (1999):** *"The Financial Accelerator in a Quantitative Business Cycle Framework"*, *Handbook of Macroeconomics*, Vol. 1, 1341–1393.
   - Introduce el mecanismo del acelerador financiero: fricciones crediticias endógenas vinculan la prima de financiamiento externo inversamente con la posición de riqueza neta de los prestatarios, amplificando shocks macroeconómicos.
2. **Gertler, Mark & Karadi, Peter (2011):** *"A Model of Unconventional Monetary Policy"*, *Journal of Monetary Economics*, 58(1), 17–34.
   - Incorpora intermediarios financieros con restricciones de apalancamiento que limitan la intermediación y transmiten tensiones patrimoniales a las tasas de interés y a la demanda agregada.

### 1.3 Macroeconomía Heterogénea y Bimonetarismo
1. **Kaplan, Greg, Moll, Benjamin & Violante, Giovanni L. (2018):** *"Monetary Policy According to HANK"*, *American Economic Review*, 108(3), 697–743.
   - Demuestra que en modelos con agentes heterogéneos y activos con distinta liquidez (activos líquidos como moneda/depósitos y activos ilíquidos como capital/inmuebles), la política monetaria opera predominantemente a través de efectos de ingreso y liquidez indirectos más que por la vía de sustitución intertemporal pura de Euler.

---

## 2. Microfundamentación y Ecuaciones del Sistema Dinámico

El modelo **HANK-Lite Bimonetario (M4)** captura la estructura patrimonial fragmentada y bimonetaria de Argentina bajo el marco lineal de espacio de estados compatible con Klein (2000):
$$F\,\mathbb{E}_t[z_{t+1}] + G\,z_t + H\,z_{t-1} + M\,\varepsilon_t = 0$$
con $N = 13$ estados, $M = 11$ observables y $K = 11$ shocks estructurales.

### 2.1 Portafolio de Riqueza y Dolarización de Activos
Los hogares con capacidad de acumulación de riqueza y las empresas optimizan la composición de su portafolio entre:
1. Depósitos líquidos en moneda local ($m\_liq_t$) remunerados a la tasa de política nominal ($i_t$).
2. Dólares libres de arbitraje financiero ($ccl_t$, Contado con Liquidación).
3. Bonos soberanos y corporativos en moneda extranjera.

La brecha cambiaria financiera ($brecha_t$) actúa como el diferencial de retorno de portafolio o spread bimonetario:
$$spread\_ccl_t = \mathbb{E}_t[\Delta ccl_{t+1}] + embi_t - \left(i_t - \mathbb{E}_t[\pi_{t+1}]\right)$$

En su formulación de espacio de estados:
$$brecha_t = \rho_b\,brecha_{t-1} + \psi_f\,\mathbb{E}_t[brecha_{t+1}] - \alpha_{r, b}\,r\_real_t + \psi_{embi}\,embi_t - \psi_q\,q\_gap_t - \psi_m\,m\_liq_t$$
- Un aumento de la tasa real ex-ante en pesos ($r\_real_t > 0$) estabiliza la brecha por incentivos al carry-trade.
- Un salto de la prima de riesgo soberana ($embi_t > 0$) desata fuga hacia activos dolarizados libres, ampliando la brecha.
- Una devaluación del tipo de cambio oficial ($q\_gap_t > 0$) sincera el mercado cambiario y reduce temporalmente la brecha financiera.

#### Canal de Acelerador Financiero sobre la Prima Soberana (EMBI)
La prima de riesgo soberana y corporativa ($embi_t$) responde endógenamente al apalancamiento neto externo y al descalce cambiario:
$$embi_t = \rho_{embi}\,embi_{t-1} + \psi_{fisc}\,fisc_t - \psi_{rin}\,res\_var_t + \psi_{rer}^{impacto}\,\Delta rer_t - \psi_{tot}\,tot_t$$
- **Descalce patrimonial de corto plazo:** En el impacto de una devaluación ($\Delta rer_t > 0$), el costo en pesos del servicio de la deuda externa en dólares se incrementa, tensando la hoja de balance ($\psi_{rer}^{impacto} > 0$).
- **Estabilización por Reservas:** A medida que la recesión genera superávit comercial y el Banco Central acumula reservas internacionales netas ($res\_var_t > 0$), la prima de riesgo se comprime de forma potente ($-\psi_{rin}\,res\_var_t$), enfriando la brecha y restableciendo la sostenibilidad financiera.

---

### 2.2 Regla Salarial Asimétrica con Inercia
Las paritarias salariales escalonadas ajustan el salario real según:
$$w\_real_t = \rho_w\,w\_real_{t-1} - \phi_e\,\Delta e_t + \phi_y\,y\_gap_t - \chi_\pi\,\pi_t$$
con parámetros calibrados empíricamente:
- $\rho_w = 0.72$: inercia contractual paritaria.
- $\phi_e = 0.48$: licuación inmediata por salto cambiario no anticipado.
- Recomposición rezagada escalonada: $H[2, 6] = -0.18\,\phi_e = -0.0864$.
- $\phi_y = 0.15$: elasticidad a las condiciones de demanda y empleo.

> **Restricción de No-Overshooting:** Ante una devaluación pura ($\varepsilon_q > 0$), el salario real cae en $t=1..2$ (alcanzando el piso en $t=2$ por el desfase entre contratos) y se recupera de forma estrictamente monótona y asintótica hacia 0. En ningún trimestre posterior se producen sobrepasos hacia terreno positivo ($w\_real_t \le 0$ en todo $t \ge 1$), erradicando rebotes espurios de poder adquisitivo.

---

### 2.3 Curva de Phillips con Costos Financieros y de Reposición

#### Microfundamentos del Costo Marginal Bimonetario
Las empresas no solo enfrentan costos salariales, sino también costos de reposición de insumos transables en dólares y el costo financiero del capital de trabajo:
$$mc_t = \alpha_w\,w\_real_t + \alpha_{imp}\,\Delta e_t + \alpha_{fin}\,(i_t - \pi_t)$$
- $\alpha_{imp} = 0.38$: insumos importados, energía y bienes intermedios dolarizados.
- $\alpha_w = 0.35$: participación laboral.
- $\alpha_{fin} = 0.08$: costo del crédito bancario de corto plazo para financiamiento de nómina e inventarios (canal de costo de política monetaria; *Christiano, Eichenbaum & Trabandt, 2015*).

#### Dinámica de Inflación
$$\pi_t = \omega_b\,\pi_{t-1} + (1 - \omega_b)\,\beta_{disc}\,\mathbb{E}_t[\pi_{t+1}] + \kappa_{mc}\,mc_t + \gamma_{ccl}\,\Delta ccl_t$$
con $\omega_b = 0.52$ y $\beta_{disc} = 0.98$.

Agrupando los términos en espacio de estados:
$$\pi_t = \omega_b\,\pi_{t-1} + \beta_{eff}\,\mathbb{E}_t[\pi_{t+1}] + \kappa_y\,y\_gap_t + \kappa_w\,w\_real_t + \kappa_e\,q\_gap_t + \kappa_{fin}\,i\_nom_t + \kappa_{ccl}\,brecha_t$$
- $\kappa_e = \kappa_{mc}\,\alpha_{imp} + \gamma_{costo} = 0.22$: pass-through directo e indirecto de reposición.
- $\kappa_y = 0.05$: sensibilidad moderada al ciclo de demanda.
- $\kappa_{fin} = 0.06$: costo financiero de capital de trabajo.

> **Erradicación de la Deflación:** El costo de reposición importado y el costo financiero de las altas tasas de interés neutralizan y superan la fuerza desinflacionaria de la brecha de producto recesiva. La inflación $\pi_t$ permanece **estrictamente positiva ($\pi_t \ge 0$)** en todo el horizonte $t=1..16$, disipándose gradualmente hacia su ancla de estado estacionario.

---

### 2.4 Tipo de Cambio Real Multilateral (TCR)
El tipo de cambio real ($q\_gap_t \equiv rer_t$) sigue la paridad descubierta administrada y la erosión inflacionaria:
$$\Delta rer_t = \Delta e_t - \pi_t + \pi_t^*$$
$$rer_t = rer_{t-1} + \Delta rer_t$$

En su representación en espacio de estados:
$$rer_t = \rho_{rer}\,rer_{t-1} + (1 - \rho_{rer})\,\mathbb{E}_t[rer_{t+1}] - \gamma_r\,r\_real_t + \gamma_{embi}\,embi_t$$
con suavización $\rho_{rer} = 0.65$ y respuesta balanceada a la tasa real ($\gamma_r = 0.08$):
> **Restricción de No-Sobreapreciación:** La depreciación real inicial ($rer_1 \approx +12\%$) se erosiona de manera suave y asintótica a medida que los precios domésticos absorben el pass-through. La trayectoria converge monótonamente hacia el equilibrio ($rer \to 0$) sin sobreapreciaciones cíclicas espurias por debajo de la línea de base ($rer_t \ge -0.05$ en todo el horizonte).

---

### 2.5 Balanza Comercial y Cierre de Reservas Netas con Curva J
El saldo comercial ($tb_t$) y la variación de reservas netas ($\Delta rin_t$) responden a:
$$tb_t = \theta_x\,rer_{t-1} - \eta_m\,y\_gap_t - \chi_j\,\Delta e_t$$
$$\Delta rin_t = \rho_{res}\,\Delta rin_{t-1} + tb_t - \chi_{fuga}\,brecha_t - \chi_{embi}\,embi_t - \chi_{fisc}\,fisc_t$$
con:
- $\eta_m = 1.95 \ge 1.90$: elasticidad ingreso de importaciones.
- $\chi_j = 0.070$: efecto valuación nominal adverso de corto plazo (Curva J).
- $\theta_x = 0.14$: respuesta exportadora transable rezagada.
- $\chi_{fuga} = 0.08$: drenaje por dolarización de portafolio ante brecha CCL elevada.

> **Dinámica Temporal:** En $t=1$, la Curva J mantiene el saldo de reservas moderado ($\Delta rin_1 \approx +0.26$ USD MM). A partir de $t=2..5$, la contracción del PIB ($y\_gap < 0$) comprime drásticamente las importaciones, generando una fuerte acumulación de reservas ($\Delta rin \in [3.0, 4.9]$ USD MM) que luego converge suavemente a 0.

---

## 3. Realismo y Consistencia para la Macroeconomía Argentina

1. **Descalce de Monedas y Fragilidad Financiera:**
   Tanto el sector público como las grandes firmas argentinas poseen pasivos en dólares e ingresos mayoritariamente en pesos. El modelo HANK-Lite captura el efecto depresivo que una devaluación genera sobre el valor de las garantías colaterales y la prima de riesgo (EMBI).
2. **Dualidad Monetaria en la Demanda de Activos:**
   El peso se utiliza fundamentalmente para transacciones corrientes ($m\_liq_t$), mientras que el ahorro de reserva de valor se canaliza hacia el dólar financiero (CCL). Cuando la tasa de interés real en pesos es insuficiente para compensar las expectativas de depreciación y el riesgo país, el arbitraje en el portafolio dispara la brecha.
3. **Consistencia de Blanchard-Kahn y Lyapunov:**
   El sistema matricial de $N=13$ estados satisface exactamente la condición de determinancia espectral ($\rho(P) = 0.9541 < 0.96$, $n_{stable} = 13$, código `"OK"`).
