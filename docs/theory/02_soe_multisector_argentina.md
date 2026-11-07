# docs/theory/02_soe_multisector_argentina.md
# Modelo 2: SOE-Multisectorial Dual para Argentina (Agro/Energía vs. No Transables)
# Economía Pequeña y Abierta, Precios Relativos, Términos de Intercambio y Restricción Externa

---

## 1. Corpus Bibliográfico de Autoridad

### 1.1 Modelos Australianos y Economías Dependientes
1. **Salter, W. E. G. (1959):** *"Internal and External Balance: The Role of Price and Expenditure Effects"*, *Economic Record*, 35(71), 226–238.
   - Establece la descomposición canónica de una pequeña economía abierta en dos sectores: bienes transables ($T$), cuyos precios vienen dados por los mercados mundiales en moneda extranjera, y bienes no transables ($N$), determinados por el equilibrio doméstico de oferta y demanda. Define el tipo de cambio real interno como el precio relativo $P_T / P_N$.
2. **Swan, T. W. (1960):** *"Economic Control in a Dependent Economy"*, *Economic Record*, 36(73), 51–66.
   - Formaliza el diagrama de Swan para economías dependientes: el logro simultáneo del equilibrio interno (pleno empleo sin sobrecalentamiento en no transables) y externo (cuenta corriente sostenible) requiere coordinar el nivel de absorción doméstica con el gasto desviado vía precios relativos.
3. **Bruno, Michael (1976):** *"The Two-Sector Open Economy and the Real Exchange Rate"*, *American Economic Review*, 66(4), 566–577.
   - Analiza la dinámica de corto y mediano plazo de los salarios reales, la formación de capital sectorial y los movimientos del tipo de cambio real interno frente a perturbaciones arancelarias y de términos de intercambio.

### 1.2 Dinámica de Precios Relativos y Enfermedad Holandesa
1. **Dornbusch, Rudiger (1980):** *"Open Economy Macroeconomics"*, *Basic Books*, Nueva York.
   - Sistematiza la interacción entre la fijación de precios transables bajo la ley de un solo precio y la rigidez nominal en bienes no transables, mostrando cómo los shocks cambiarios alteran drásticamente los ingresos reales y la estructura de producción.
2. **Corden, W. Max & Neary, J. Peter (1982):** *"Booming Sector and De-industrialisation in a Small Open Economy"*, *The Economic Journal*, 92(368), 825–848.
   - Desarrolla el modelo analítico de "Enfermedad Holandesa": un auge exportador en un sector primario/extractivo (energía, minería, agricultura) genera un efecto gasto (*spending effect*) y un efecto desplazamiento de factores (*resource movement effect*), apreciando el tipo de cambio real interno ($P_N / P_T \uparrow$) y contrayendo la rentabilidad de las restantes actividades transables.
3. **Frenkel, Roberto & Rapetti, Martín (2012):** *"Exchange Rate Regimes in the Modern Emerging Market Economies"*, *Center for Financial Stability / CEFI*.
   - Explica el rol central del tipo de cambio real competitivo y estable como precio macroeconómico distributivo y de asignación en América Latina. Subraya que en economías con canasta de consumo salarial intensiva en transables (alimentos en Argentina), la devaluación actúa como un shock regresivo y contractivo en el corto plazo.

### 1.3 Tradición Estructuralista Argentina de Devaluación Contractiva
1. **Díaz-Alejandro, Carlos F. (1963):** *"A Note on the Impact of Devaluation and the Redistributive Effect"*, *Journal of Political Economy*, 71(6), 577–580.
   - Demuestra que en Argentina, una devaluación encarece inmediatamente los bienes de consumo exportables (carne, trigo, granos), transfiriendo ingreso desde los asalariados urbanos con alta propensión a consumir hacia el sector agropecuario terrateniente con mayor propensión al ahorro. Esto genera una contracción recesiva inmediata de la demanda de bienes y servicios no transables.
2. **Krugman, Paul & Taylor, Lance (1978):** *"Contractionary Effects of Devaluation"*, *Journal of International Economics*, 8(3), 445–456.
   - Formaliza los canales de devaluación contractiva mediante el déficit inicial de balanza comercial, la redistribución hacia utilidades e impuestos aduaneros, y la caída del salario real.

---

## 2. Microfundamentación y Ecuaciones del Sistema Dinámico

El modelo **SOE-Multisectorial (M2)** captura la dualidad estructural de la economía argentina contemporánea (Agro Pampa Húmeda, Hidrocarburos No Convencionales de Vaca Muerta y Minería vs. Servicios Urbanos, Construcción e Industria orientada al mercado interno).

El sistema dinámico se formula en forma canónica de espacio de estados compatible con Klein (2000):
$$F\,\mathbb{E}_t[z_{t+1}] + G\,z_t + H\,z_{t-1} + M\,\varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P\,z_{t-1} + Q\,\varepsilon_t$$
con $N = 12$ variables de estado, $M = 11$ variables observables y $K = 10$ shocks estructurales.

---

### 2.1 Estructura Bidisectorial de Producción

El producto total agregado ($\hat{y}_t \equiv y\_gap_t$) resulta de la agregación contable ponderada:
$$\hat{y}_t = \omega_{\text{prim}} \hat{y}_{T,t} + (1 - \omega_{\text{prim}}) \hat{y}_{N,t}$$
donde $\omega_{\text{prim}} = 0.22$ es la participación del sector primario exportador (Agro, Petróleo/Gas y Minería) en el PIB total, y $1 - \omega_{\text{prim}} = 0.78$ corresponde al sector no transable y mercado interno.

#### Sector Transable ($T$ — Agro, Energía Vaca Muerta, Minería)
El sector transable opera bajo precios internacionales en dólares ($P_T^*$), sujeto a derechos de exportación (retenciones $\tau_x$):
$$\pi_{T,t} = \Delta e_t + \Delta p_t^* - \Delta \tau_{x,t}$$
donde $\Delta e_t$ es la devaluación oficial, $\Delta p_t^* \equiv \hat{tot}_t$ es la variación de los términos de intercambio y $\tau_{x,t}$ es la alícuota efectiva de retenciones.

La oferta del sector transable exhibe rigideces técnicas y ciclos biológicos/inversión:
$$\hat{y}_{T,t} = \rho_T \hat{y}_{T,t-1} + \theta_{\text{tot}} \hat{tot}_t + \theta_q \hat{q}_{t-1} + \varepsilon_t^{\text{agro}}$$
- **Insensibilidad salarial y monetaria directa:** Los productores transables se financian en dólares o con prefinanciación de exportaciones; no responden a la tasa nominal en pesos del BCRA ($i_t$) ni al salario real urbano doméstico ($w\_real_t$).
- **Estímulo externo y cambiario rezagado:** La mejora de términos de intercambio ($\theta_{\text{tot}} = 0.36$) y el tipo de cambio real competitivo rezagado ($\theta_q = 0.14$, tras el lapso de siembra/cosecha o puesta en producción de pozos hidrocarburíferos) expanden la producción exportadora.
- **Shock agroclimático y de pozos ($\varepsilon_t^{\text{agro}}$):** Captura contingencias climáticas (sequía/inundación) o aceleración de infraestructura de evacuación (gasoductos/oleoductos).

#### Sector No Transable ($N$ — Servicios, Construcción, Comercio Doméstico)
El sector no transable determina sus precios mediante un mark-up sobre los costos laborales salariales con inercia contractual:
$$\pi_{N,t} = \omega_N \pi_{N,t-1} + (1 - \omega_N) \hat{w}_t + \kappa_N \hat{y}_{N,t}$$

La demanda de bienes no transables depende centralmente del poder adquisitivo del salario real urbano y de las condiciones crediticias:
$$\hat{y}_{N,t} = \alpha_{y,\text{lead}} \mathbb{E}_t[\hat{y}_{N,t+1}] + \alpha_{y,\text{lag}} \hat{y}_{N,t-1} + \beta_w w\_real_t - \alpha_r \hat{r}_t + \alpha_f \hat{fisc}_t - \alpha_{\text{drag}} \hat{q}_t + \varepsilon_t^y$$
- **Consumo asalariado intensivo ($\beta_w = 0.25$):** Los trabajadores urbanos gastan la mayor parte de su ingreso en servicios, vivienda y bienes locales; una caída del salario real contrae directamente la demanda no transable.
- **Canal de costo de financiamiento ($-\alpha_r \hat{r}_t$):** La tasa real ex-ante enfría el crédito al consumo y capital de trabajo.
- **Efecto contracción devaluatoria inmediata ($-\alpha_{\text{drag}} \hat{q}_t$):** El salto del tipo de cambio desata un freno de absorción transitorio (*Díaz-Alejandro*).

---

### 2.2 Precios Relativos e Inflación General Ponderada

El precio relativo entre bienes transables y no transables define el tipo de cambio real interno:
$$p_{\text{rel},t} = \frac{P_{T,t}}{P_{N,t}} \quad \Longrightarrow \quad \Delta p_{\text{rel},t} = \pi_{T,t} - \pi_{N,t}$$

El índice de inflación general pondera ambos sectores:
$$\pi_t = \gamma_T \pi_{T,t} + (1 - \gamma_T) \pi_{N,t}, \qquad \gamma_T = 0.38$$
- **Pass-through inmediato en Transables:** Dado que $\pi_{T,t} \approx \Delta e_t + \hat{tot}_t$, una devaluación del $10\%$ genera un traspaso directo de $\gamma_T \times 10\% = 3.8$ pp sobre la inflación general en el impacto contemporáneo ($t=1$).
- **Inercia en No Transables:** El sector no transable absorbe el impacto con inercia $\omega_N \ge 0.50$, impidiendo caídas deflacionarias abruptas y asegurando que $\pi_t$ permanezca **estrictamente positiva ($\pi_t \ge 0$)**.

En forma canónica de curva de Phillips híbrida:
$$\pi_t = b_{\text{lag}} \pi_{t-1} + b_{\text{lead}} \mathbb{E}_t[\pi_{t+1}] + \kappa_y \hat{y}_{N,t} + \kappa_e \hat{q}_t + \kappa_{\text{tot}} \hat{tot}_t + \kappa_i \hat{i}_t + \varepsilon_t^\pi$$
con $b_{\text{lag}} = 0.52 \ge 0.45$, $b_{\text{lead}} = 0.40$, $\kappa_e = 0.22$, $\kappa_y = 0.03$, y $\kappa_i = 0.03$ (costo de capital de trabajo no transable).

---

### 2.3 Dinámica Salarial y Efecto Balassa-Samuelson Inverso

En una economía desarrollada con efecto Balassa-Samuelson tradicional, el crecimiento de productividad transable empuja al alza los salarios no transables y aprecia el tipo de cambio real. En Argentina opera el mecanismo inverso: ante una devaluación o suba de precios internacionales de alimentos/combustibles, el precio transable salta inmediatamente, pero los salarios nominales están fijados por convenios paritarios escalonados:
$$\hat{w}_t = \lambda_w \pi_{t-1} + (1 - \lambda_w) \pi_{N,t} + \phi_y \hat{y}_{N,t}$$
$$w\_real_t = \hat{w}_t - \pi_t$$

Sustituyendo $\pi_t = \gamma_T \pi_{T,t} + (1 - \gamma_T) \pi_{N,t}$:
$$w\_real_t = \rho_w w\_real_{t-1} - \theta_w \Delta \hat{q}_t + \psi_y \hat{y}_{N,t} - \chi_\pi \pi_t + \varepsilon_t^w$$
con $\rho_w = 0.72$, $\theta_w = 0.42$, y $\psi_y = 0.18$.

> **Restricción de Realismo Macroeconómico (No-Overshooting):** Ante una devaluación cambiaria ($\varepsilon_q > 0$), la inflación salta por el pass-through transable mientras los salarios nominales ajustan con rezago. El salario real **cae de forma contundente en $t=1..3$** (alcanzando el piso en $t=2..3$) y se recupera de manera estrictamente monótona y asintótica hacia 0. **En ningún período posterior el salario real sobrepasa el equilibrio basal ($w\_real_t \le 0$ en todo $t$)**, extirpando ganancias adquisitivas espurias generadas por devaluaciones puras.

---

### 2.4 Balanza Comercial y Cierre Estricto de Balanza de Pagos

La balanza comercial neta en divisas ($TB_t$) desacopla los dos sectores:
$$TB_t = \underbrace{\left[ y_{T,t} - c_{T,t}(p_{\text{rel},t}) \right]}_{\text{Superávit Físico Transable (Agro/Energía)}} - \underbrace{m_N(\hat{y}_{N,t})}_{\text{Importaciones de Insumos y Bienes de Capital No Transables}}$$

La variación trimestral de Reservas Internacionales Netas ($\hat{res}_t \equiv \Delta \text{NFA}_t$, en USD MM) cumple la identidad estricta:
$$\hat{res}_t = \rho_{\text{res}} \hat{res}_{t-1} + \theta_X \hat{y}_{T,t} - \mu_{\text{imp}} \hat{y}_{N,t} + \eta_X \hat{q}_t + \phi_{\text{tot}} \hat{tot}_t - \phi_{\text{cf}} \widehat{\text{embi}}_t - \phi_{\text{fisc}} \hat{fisc}_t + \varepsilon_t^{\text{res}}$$
- **Compresión elástica de importaciones no transables:** La elasticidad ingreso de las importaciones satisface $\varepsilon_{M,Y} \ge 1.90$ (calibrada en $\varepsilon_{M,Y} = 2.15$), generando un coeficiente de absorción $\mu_{\text{imp}} = 0.20 \cdot \varepsilon_{M,Y} \approx 0.43$. Cuando el sector no transable entra en recesión ($\hat{y}_{N,t} < 0$), las importaciones se desploman, aportando un superávit comercial inmediato de divisas ($-\mu_{\text{imp}} \hat{y}_{N,t} > 0$).
- **Aporte exportador de hidrocarburos y granos:** $\theta_X = 0.28$ traduce los mayores volúmenes primarios directamente en acumulación neta de reservas.
- **Términos de intercambio:** Una suba del precio internacional de la soja o del crudo ($\phi_{\text{tot}} = 0.18$) mejora el flujo comercial.
- **Compresión endógena del riesgo país:** La acumulación de RIN retroalimenta la estabilidad macroeconómica reduciendo la prima de riesgo soberana ($\Delta \widehat{\text{embi}}_t = -\eta_{\text{res}} \hat{res}_t$, con $\eta_{\text{res}} = 0.18$).

---

## 3. Realismo y Consistencia con la Economía Argentina Actual

La estructura del Modelo 2 refleja los rasgos distintivos de la economía argentina en 2024–2026:

1. **Bidisectorialismo Real:** Argentina no es una economía pequeña tomadora de precios uniforme; es una economía **dual**:
   - Por un lado, una plataforma exportadora de clase mundial altamente competitiva (complejo sojero-maicero, cuenca hidrocarburífera de Vaca Muerta, minería de litio/cobre) que factura en dólares, genera superávit comercial estructural y demanda capital intensivo.
   - Por otro lado, un entramado urbano de servicios, construcción, manufacturas de ensamble y comercio minorista que opera en pesos, genera más del $75\%$ del empleo asalariado y presenta una alta dependencia de insumos importados.
2. **Efecto Díaz-Alejandro de Corto Plazo:** Los intentos de resolver desequilibrios externos únicamente con salto devaluatorio generan estanflación inmediata si no van acompañados de un marco de anclaje de expectativas: el encarecimiento de alimentos y combustibles deprime el poder de compra urbano, frenando el mercado no transable sin acelerar la cosecha en el mismo trimestre (por la rigidez del ciclo agrícola de 6 a 9 meses).
3. **Rol Fiscal de los Derechos de Exportación (DEX):** La recaudación fiscal incorpora el aporte genuino de las retenciones sobre el sector primario ($\hat{fisc}_t = \dots - \tau_{\text{dex}} \hat{y}_{T,t}$), lo que significa que los shocks climáticos favorables o los booms de términos de intercambio fortalecen de forma automática el superávit primario del Tesoro.

---

## 4. Matriz de Propiedades Dinámicas y Respuestas al Impulso (IRF)

| Variable Macroeconómica | Shock Devaluación ($\varepsilon_q = +10\%$) | Shock TdI Soja/Energía ($\varepsilon_{\text{tot}} = +10\%$) | Shock Tasa BCRA ($\varepsilon_i = +500\text{ pb}$) |
|---|---|---|---|
| **PIB Transable ($\hat{y}_T$)** | Expansión rezagada ($+1.8\%$ en $t=2$) | Expansión inmediata ($+3.6\%$) | Invariante ($0.0\%$) |
| **PIB No Transable ($\hat{y}_N$)** | Contracción severa ($-6.3\%$ en $t=2$) | Expansión moderada ($+0.8\%$) | Enfriamiento gradual ($-1.5\%$) |
| **Salario Real ($w\_real$)** | Caída en $t=1..3$ (piso $-8.9\%$, $max \le 0$) | Mejora leve por recaudación | Caída leve por empleo |
| **Inflación General ($\pi$)** | Salto inicial ($+5.7\%$), sin deflación | Desaceleración moderada | Desinflación gradual |
| **Reservas Netas ($\Delta\text{RIN}$)** | Superávit por compresión ($+5.3$ USD MM) | Fuerte acumulación ($+3.2$ USD MM) | Alivio por menor absorción |
| **TCR Multilateral ($rer$)** | Salto $+13.0\%$, convergencia suave | Apreciación real interna | Apreciación moderada |
