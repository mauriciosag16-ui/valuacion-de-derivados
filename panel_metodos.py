"""Visualizaciones y notas de los métodos numéricos para opciones europeas."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from metodos import ajustes_credito, crr, monte_carlo
from presentacion import entrada_agrupada, formato_grafica, moneda, mostrar_variables


def grafico(fig, x, y, *, formato_x=",.2f", formato_y=",.2f"):
    fig.update_layout(xaxis_title=x, yaxis_title=y, height=350, margin=dict(t=20))
    formato_grafica(fig, x=formato_x, y=formato_y)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def graficar_arbol(arbol, divisa, cantidad, cotizacion):
    niveles = min(len(arbol.precios)-1, 6)
    x, y, etiquetas = [], [], []
    ramas_x, ramas_y = [], []
    # Visualizamos los nodos reales iniciales. El eje vertical indica subidas netas.
    for i in range(niveles+1):
        for j in range(i+1):
            altura = 2*j-i
            x.append(i)
            y.append(altura)
            etiquetas.append(
                f"Cotización: {moneda(arbol.precios[i][j], cotizacion, 4)}<br>"
                f"VP limpio: {moneda(cantidad * arbol.valores[i][j], divisa)}<br>"
                f"Probabilidad del nodo: {arbol.probabilidades[i][j]:,.2%}"
            )
            if i < niveles:
                for signo in (-1, 1):
                    ramas_x.extend((i, i+1, None))
                    ramas_y.extend((altura, altura+signo, None))
    fig = go.Figure()
    fig.add_scatter(x=ramas_x, y=ramas_y, mode="lines", line_color="#9CAEC0",
                    hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=x, y=y, mode="markers", marker=dict(size=11, color="#126A89"),
                    text=etiquetas, hovertemplate="%{text}<extra></extra>", showlegend=False)
    grafico(fig, "Paso del árbol", "Subidas menos bajadas", formato_x=",d", formato_y=",d")
    st.caption(f"Se muestran los primeros {niveles} pasos del árbol real. Pasa el cursor por un nodo para ver sus datos.")


def mostrar_metodos(f, contrato, mercado, referencia, divisa, cotizacion):
    st.subheader("Valuación numérica")
    st.caption("Mismos datos de mercado y contrato que el precio analítico. Opciones europeas.")
    t = contrato.tiempo
    if t == 0:
        st.info("La opción vence hoy. Su valor es el pago inmediato y no existe exposición futura.")
        return
    metodo = st.radio("Método", ("Monte Carlo", "Árbol binomial", "Árbol con XVA"),
                      horizontal=True, key="metodo_numerico")
    r, sigma, k = mercado.local, mercado.vol, contrato.strike
    tipo = contrato.tipo
    cantidad = contrato.signo*contrato.nocional

    def importe(valor):
        return moneda(valor, divisa)

    subyacente = "forward USD/MXN" if contrato.fx else "futuro WTI"
    variables = [
        ("$F_0$", f"Cotización inicial del {subyacente}, en {cotizacion}."),
        ("$T$", "Tiempo hasta el vencimiento de la opción, en años ACT/365 fijo."),
        ("$r$", f"Tasa cero anual de {divisa} con capitalización continua, en decimal."),
        (r"$\sigma$", "Volatilidad anual del modelo en decimal."),
        ("$K$", f"Precio de ejercicio en {cotizacion}."),
        (r"$\phi$", "Tipo de opción. +1 para call y −1 para put."),
        ("$s, N$", "Signo de la posición (+1 larga, −1 corta) y nocional en USD o barriles, según el instrumento."),
        ("$[x]^+$", "Parte positiva de $x$, igual a cero si $x$ es negativo."),
    ]

    if metodo == "Monte Carlo":
        c1, c2 = st.columns(2)
        with c1:
            n = entrada_agrupada("Simulaciones", 1_000, 200_000, 20_000, key="simulaciones_mc")
        with c2:
            semilla = entrada_agrupada("Semilla aleatoria", 0, 4_294_967_295, 42, key="semilla_mc")
        valores, tiempos, caminos = monte_carlo(f, k, r, sigma, t, tipo, n, semilla)
        valores *= cantidad
        vp = valores.mean()
        error = valores.std(ddof=1)/np.sqrt(n)
        c1, c2, c3 = st.columns(3)
        c1.metric("VP Monte Carlo", importe(vp))
        c2.metric("VP analítico", importe(referencia))
        c3.metric("Error estándar", importe(error))
        st.caption(f"IC aproximado al 95 % · {importe(vp-1.96*error)} a {importe(vp+1.96*error)}")
        st.markdown(f"**Trayectorias del {subyacente}**")
        fig = go.Figure()
        for camino in caminos:
            fig.add_scatter(x=tiempos, y=camino, mode="lines", opacity=.32,
                            line_color="#126A89", showlegend=False)
        grafico(fig, "Tiempo transcurrido (años)", f"Cotización del {subyacente} ({cotizacion})", formato_y=",.4f")
        st.markdown("**Convergencia del estimador**")
        muestra = np.unique(np.linspace(1, n, 210, dtype=int))
        fig = go.Figure(go.Scatter(x=muestra, y=np.cumsum(valores)[muestra-1]/muestra,
                                  name="Monte Carlo"))
        fig.add_hline(y=referencia, line_dash="dash", annotation_text="VP analítico")
        grafico(fig, "Simulaciones acumuladas", f"VP de la posición ({divisa})", formato_x=",d")
        with st.expander("Fórmula y supuestos de Monte Carlo"):
            st.latex(r"F_t=F_0\exp(-\sigma^2 t/2+\sigma W_t)")
            st.latex(r"Y_m=sNe^{-rT}[\phi(F_T^{(m)}-K)]^+,\quad \hat V=\frac{1}{M}\sum_{m=1}^{M}Y_m")
            st.write("Se simula la cotización terminal directamente usando una normal estándar. "
                     "El error estándar es la desviación muestral de los pagos descontados dividida por "
                     "la raíz del número de simulaciones. Las 24 trayectorias ilustrativas se simulan aparte.")
            st.markdown("**Variables y unidades**")
            mostrar_variables(variables + [
                ("$t, W_t$", "Tiempo transcurrido en años y valor del movimiento browniano estándar en ese tiempo."),
                ("$F_t, F_T^{(m)}$", "Cotización al tiempo $t$ y cotización al vencimiento en la simulación $m$."),
                ("$m, M$", "Índice de simulación y número total de simulaciones, respectivamente."),
                ("$Y_m$", f"Pago de la posición en la simulación $m$, descontado a hoy y expresado en {divisa}."),
                (r"$\hat V$", f"Estimación del valor presente de la posición, en {divisa}."),
                ("Semilla aleatoria", "Entero que permite reproducir la misma secuencia de simulaciones."),
                ("Error estándar e IC", "Precisión de la estimación y su intervalo de confianza aproximado al 95 %."),
            ])
        return

    n = st.slider("Pasos del árbol", 10, 500, 150)
    arbol = crr(f, k, r, sigma, t, tipo, n)
    limpio = cantidad*arbol.valores[0][0]
    c1, c2, c3 = st.columns(3)
    c1.metric("VP limpio binomial", importe(limpio))
    c2.metric("VP analítico", importe(referencia))
    c3.metric("Diferencia", importe(limpio-referencia))
    graficar_arbol(arbol, divisa, cantidad, cotizacion)
    with st.expander("Fórmula del árbol Cox–Ross–Rubinstein"):
        st.latex(r"\Delta t=T/n,\quad u=e^{\sigma\sqrt{\Delta t}},\quad d=1/u,\quad p=\frac{1}{1+u}")
        st.latex(r"F_{i,j}=F_0u^jd^{i-j},\qquad V_{n,j}=[\phi(F_{n,j}-K)]^+")
        st.latex(r"V_{i,j}=e^{-r\Delta t}[(1-p)V_{i+1,j}+pV_{i+1,j+1}]")
        st.write(f"Se usa la cotización del {subyacente}, cuya deriva es cero bajo la medida de valuación "
                 "con tasas deterministas. El precio se calcula hacia atrás y se multiplica por posición y nocional. "
                 "Para volatilidad cero, ambos hijos coinciden y la fórmula da p = 0.5.")
        st.markdown("**Variables y unidades**")
        mostrar_variables(variables + [
            (r"$n, \Delta t$", "Número de pasos y duración de cada paso en años."),
            ("$u, d$", "Factores multiplicativos de subida y bajada."),
            ("$p, 1-p$", "Probabilidades neutrales al riesgo de subida y bajada, respectivamente."),
            ("$i, j$", "Paso del árbol y número de subidas acumuladas hasta ese nodo."),
            ("$F_{i,j}$", f"Cotización en el nodo $(i,j)$, en {cotizacion}."),
            ("$V_{i,j}$", f"Valor limpio por unidad de subyacente en el nodo $(i,j)$, en {cotizacion}. "
             "En el último paso equivale al pago unitario."),
            ("VP limpio binomial", f"Valor unitario de la raíz, multiplicado por el signo y el nocional, en {divisa}."),
        ])
    if metodo == "Árbol con XVA":
        st.subheader("Ajuste bilateral por crédito")
        a, b = st.columns(2)
        hc = a.number_input("Intensidad anual de default de contraparte (%)", 0.0, 100.0, 2.0)
        hp = b.number_input("Intensidad anual de default propia (%)", 0.0, 100.0, 1.0)
        rc = a.number_input("Recuperación de contraparte (%)", 0.0, 100.0, 40.0)
        rp = b.number_input("Recuperación propia (%)", 0.0, 100.0, 40.0)
        cva, dva, tiempos, epe, ene = ajustes_credito(
            arbol, r, cantidad, hc/100, hp/100, rc/100, rp/100
        )
        a, b, c = st.columns(3)
        a.metric("CVA · ajuste", importe(-cva))
        b.metric("DVA · ajuste", importe(dva))
        c.metric("VP ajustado", importe(limpio-cva+dva))
        fig = go.Figure()
        fig.add_scatter(x=tiempos, y=epe, name="Exposición positiva esperada")
        fig.add_scatter(x=tiempos, y=ene, name="Exposición negativa esperada (magnitud)")
        grafico(fig, "Tiempo transcurrido (años)", f"Exposición esperada ({divisa})")
        with st.expander("Fórmula, probabilidades y alcance de XVA"):
            st.latex(r"\mathrm{EPE}_i=\mathbb{E}[(sNV_i)^+],\qquad \mathrm{ENE}_i=\mathbb{E}[(-sNV_i)^+]")
            st.latex(r"D_i=e^{-rt_i},\qquad w_{k,i}=\int_{t_i}^{t_{i+1}}\lambda_k e^{-(\lambda_c+\lambda_p)t}\,dt")
            st.latex(r"\mathrm{CVA}=(1-R_c)\sum_{i=0}^{n-1} w_{c,i}\,\overline{D\,\mathrm{EPE}}_i")
            st.latex(r"\mathrm{DVA}=(1-R_p)\sum_{i=0}^{n-1} w_{p,i}\,\overline{D\,\mathrm{ENE}}_i,"
                     r"\qquad V_{\mathrm{aj}}=V_{\mathrm{limpio}}-\mathrm{CVA}+\mathrm{DVA}")
            st.write("Las probabilidades de cada nodo se propagan desde la raíz. Para cada intervalo "
                     "se promedian las exposiciones descontadas de sus extremos, antes del pago si es el vencimiento. "
                     "La intensidad anual y la recuperación son supuestos editables. El modelo considera primer "
                     "default, independencia entre crédito y mercado y entre ambas partes, y cierre a valor limpio.")
            st.caption("Alcance didáctico: operación aislada, sin colateral, prima pendiente, compensación, "
                       "FVA, MVA ni KVA. En una opción larga con prima ya liquidada el DVA es cero; "
                       "en una corta el CVA es cero.")
            st.markdown("**Variables y unidades**")
            mostrar_variables([
                ("$i, t_i$", "Índice del paso y tiempo transcurrido al inicio de ese intervalo, en años."),
                ("$t, n$", "Tiempo de integración en años y número de pasos del árbol."),
                ("$c, p, k$", "Contraparte, propia entidad y parte genérica del contrato, respectivamente."),
                (r"$\lambda_k$", "Intensidad anual de incumplimiento de la parte $k$, en decimal."),
                ("$R_c, R_p$", "Tasa de recuperación de contraparte y propia, respectivamente, en decimal."),
                ("$w_{k,i}$", "Probabilidad de que el primer incumplimiento sea de la parte $k$ durante el intervalo $i$."),
                ("$s, N, V_i$", "Signo y nocional de la posición, y valor unitario limpio en los nodos del paso $i$."),
                (r"$\mathbb{E}$ y $[x]^+$", "Promedio ponderado por las probabilidades de los nodos y parte positiva de $x$."),
                (r"$\mathrm{EPE}_i, \mathrm{ENE}_i$", f"Exposición positiva esperada y magnitud esperada de la "
                 f"exposición negativa, respectivamente, en {divisa}."),
                ("$D_i, r$", f"Factor de descuento a hoy y tasa cero anual de {divisa}, en decimal."),
                (r"$\overline{D\,\mathrm{EPE}}_i$ y $\overline{D\,\mathrm{ENE}}_i$",
                 "Promedios de las exposiciones descontadas en los dos extremos del intervalo."),
                ("CVA y DVA", f"Magnitudes de los ajustes por riesgo de incumplimiento de contraparte y propio, en {divisa}."),
                (r"$V_{\mathrm{limpio}}, V_{\mathrm{aj}}$", f"VP binomial antes del ajuste de crédito y VP tras aplicar ambos ajustes, en {divisa}."),
            ])
