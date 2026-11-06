# Modelo 5: PostKeynesiano SFC (PK-SFC) para la Economía Argentina
## Enfoque Estructuralista, Devaluación Contractiva y Consistencia Stock-Flujo

---

### Corpus Bibliográfico de Autoridad
1. **Devaluación Contractiva y Redistribución:**
   - Díaz-Alejandro, C. F. (1963). *A Note on the Impact of Devaluation and the Redistributive Effect*. The Journal of Political Economy, 71(6), 577-580.
   - Krugman, P. R., & Taylor, L. (1978). *Contractionary effects of devaluation*. Journal of International Economics, 8(3), 445-456.

2. **Conflicto Distributivo y Precios por Mark-up:**
   - Frenkel, R. (1983). *El régimen de pass-through y la dinámica inflacionaria en Argentina*. Ensayos Económicos, Banco Central de la República Argentina (BCRA).
   - Heymann, D., & Leijonhufvud, A. (1995). *High Inflation: The Arne Ryde Memorial Lectures*. Oxford University Press.
   - Blecker, R. A. (2002). *Distribution, demand and growth in neo-Kaleckian macro-models*. The Foundations of Non-Essentialist Macroeconomics, 129-152.
   - Blecker, R. A. (2011). *Open economy models of distribution and growth*. A Modern Guide to Keynesian Macroeconomics and Economic Policies, Edward Elgar.

3. **Restricción Externa y Consistencia Stock-Flujo:**
   - Thirlwall, A. P. (1979). *The balance of payments constraint as an explanation of international growth rate differences*. PSL Quarterly Review, 32(128).
   - Godley, W., & Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan.

---

### Ecuaciones del Sistema Dinámico

#### 1. Precios por Mark-up e Inercia:
$$\pi_t = \omega_{\text{inercia}} \pi_{t-1} + (1 - \omega_{\text{inercia}}) \left[ \alpha_w \hat{w}_t + \alpha_e \Delta e_t + \alpha_m \Delta ccl_t \right] + \mu_t$$

*(Parámetros calibrados: $\omega_{\text{inercia}} = 0.50$, $\alpha_w = 0.40$, $\alpha_e = 0.35$, $\alpha_m = 0.25$)*

La formación de precios en la economía argentina responde a una regla de mark-up sobre costos variables unitarios (salarios, insumos transables cotizados al tipo de cambio oficial y costo de reposición financiero/paralelo). El componente retrospectivo $\omega_{\text{inercia}} = 0.50$ captura la memoria inflacionaria y las cláusulas de indexación contractual, satisfaciendo la cota mínima argentina de inercia ($\ge 0.45$).

#### 2. Puja Salarial Asimétrica (Sin Overshooting):
$$\hat{w}_t = \lambda_w \pi_{t-1} + (1 - \lambda_w) \pi_t^{\text{esperada}} + \phi_y y\_gap_t - \delta_{\text{rezago}} (\hat{w}_{t-1} - \pi_{t-1})$$

**Regla de consistencia estricta:**
$$\Delta w\_real_t = \hat{w}_t - \pi_t$$

Ante un shock cambiario ($\Delta e > 0$), la aceleración inmediata de precios supera el ajuste salarial escalonado en el impacto ($\pi_t > \hat{w}_t$), provocando una contracción inevitable del salario real ($w\_real_t < 0$). La convergencia hacia el equilibrio debe ser estrictamente monótona y asintótica hacia 0 ($w\_real_t \le 0$ en todo el horizonte de impulso, sin cruzar jamás a terreno positivo). Ninguna devaluación pura puede generar ganancias netas de poder adquisitivo sin aumentos genuinos en la productividad física.

#### 3. Demanda Agregada con Devaluación Contractiva (Díaz-Alejandro):
$$y\_gap_t = \beta_w w\_real_t - \beta_e \Delta rer_t^{\text{corto}} + \beta_{tb} tb_{t-1} + \rho_y y\_gap_{t-1}$$

*(La caída de la masa salarial real $w\_real$ contrae el consumo privado y el producto; $\beta_w > 0$, $-\beta_e < 0$)*

De acuerdo con el mecanismo seminal de Díaz-Alejandro (1963) y Krugman & Taylor (1978), una depreciación cambiaria redistribuye ingreso desde los asalariados (con propensión marginal al consumo cercana a 1.0) hacia exportadores primarios y perceptores de rentas (con menor propensión al gasto doméstico). En consecuencia, la devaluación actúa como un impuesto sobre la demanda agregada, generando recesión o estancamiento transitorio en los trimestres $t=1..3$ ($y\_gap_t < 0$).

#### 4. Balanza Comercial con Curva J:
$$tb_t = \theta_x rer_{t-1} - \eta_m y\_gap_t - \chi_{\text{costo}} \Delta e_t$$

*(En $t=1$, el término $-\chi_{\text{costo}} \Delta e_t$ neutraliza la ganancia inmediata; en $t \ge 2$, la contracción de $y\_gap_t$ genera superávit por compresión de importaciones con elasticidad $\eta_m \ge 1.9$)*

En el trimestre inicial ($t=1$), el encarecimiento de los flujos ya pactados y las deudas en moneda extranjera neutraliza la mejora en cantidades físicas (efecto precio perverso de corto plazo de la Curva J). A partir de $t \ge 2$, el desplome de la actividad interna contrae drásticamente las importaciones ($\eta_m \ge 1.90$), recomponiendo el saldo comercial superavitario.

#### 5. Acumulación Estricta de Reservas Netas (SFC):
$$\Delta rin_t = tb_t + \text{flujo\_financiero}_t(\Delta ccl_t - \Delta e_t)$$

El cierre contable Stock-Flow Consistent asegura que las Reservas Internacionales Netas del Banco Central no presenten saltos espurios instantáneos:
- En $t=1$: $\Delta rin_1$ es **neutro/leve** debido a la Curva J.
- En $t=2..4$: $\Delta rin_t$ es **positivo**, reflejando la recomposición externa forzada por la compresión importadora derivada de la recesión interna.
- En el mediano plazo: converge asintóticamente a 0 conforme la economía restablece su nivel potencial.

#### 6. Brecha Cambiaria Endógena:
$$\Delta ccl_t = \beta_{ccl} \Delta e_t + \text{shock\_confianza}_t \quad (\beta_{ccl} \ge 0.65)$$

Para evitar caídas pasivas del 100% de la brecha cambiaria ante saltos del tipo de cambio oficial, el tipo de cambio paralelo financiero (CCL) ajusta endógenamente absorbiendo al menos el 65% ($\beta_{ccl} \ge 0.65$, calibración base $\beta_{ccl} = 0.72$) del salto oficial. Así, la brecha $\text{brecha}_t = (CCL_t - E_t)/E_t$ se reduce de forma parcial y acotada, manteniéndose en valores empíricamente plausibles.

---

### Integración en Espacio de Estados Canónico de Klein (2000)

El sistema se formula matricialmente como:
$$F \mathbb{E}_t[z_{t+1}] + G z_t + H z_{t-1} + M \varepsilon_t = 0 \quad \Longrightarrow \quad z_t = P z_{t-1} + Q \varepsilon_t$$
con vector de estados $z_t \in \mathbb{R}^{11}$:
$$z_t = \big[\, y\_gap_t,\; \pi_t,\; \pi^{\text{reg}}_t,\; w\_real_t,\; q\_gap_t,\; res\_var_t,\; i\_nom_t,\; r\_real_t,\; embi_t,\; fisc_t,\; tot\_ext_t \,\big]^\top$$

La matriz de transición $P$ satisface la estabilidad espectral de Lyapunov para modelos poskeynesianos/estructuralistas:
$$\rho(P) < 1, \qquad \Sigma_z - P \Sigma_z P^\top = Q \Sigma_\varepsilon Q^\top \succeq 0$$
garantizando determinancia macroeconómica y erradicando cualquier comportamiento explosivo u oscilatorio espurio.
