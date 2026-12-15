"""Ecuaciones y definiciones de los modelos de la pestaña Metodología."""

import streamlit as st

from presentacion import mostrar_variables


def metodologia_precio(dias, fx, opcion, unidad, cotizacion, divisa):
    st.write(f"Plazo de **{dias:,} días** con ACT/365 fijo. Tasas cero con capitalización continua.")
    if fx:
        st.latex(r"F = S_0 e^{(r_{\mathrm{MXN}}-r_{\mathrm{USD}})T}")
        st.caption("Paridad cubierta de tasas sin ajuste por base cambiaria.")
        fuente = "Tipo de cambio forward teórico, calculado con el spot y el diferencial de tasas."
    elif opcion:
        fuente = "Cotización de mercado del futuro WTI subyacente a la opción."
    else:
        fuente = "Cotización forward WTI de mercado para la fecha de entrega pactada."

    tasa = r"r_{\mathrm{MXN}}" if fx else r"r_{\mathrm{USD}}"
    st.latex(rf"D(T) = e^{{-{tasa}T}}")
    if opcion:
        st.latex(r"V = s\,N\,D(T)\,\phi\left[F\Phi(\phi d_1)-K\Phi(\phi d_2)\right]")
        st.latex(r"d_1 = \frac{\ln(F/K)+\tfrac{1}{2}\sigma^2 T}{\sigma\sqrt{T}},"
                 r"\qquad d_2 = d_1-\sigma\sqrt{T}")
        st.write("La opción es europea y el modelo usa volatilidad constante. La prima teórica "
                 "unitaria se calcula como el valor absoluto del VP dividido entre el nocional. "
                 "El valor de la posición excluye primas pagadas o cobradas previamente.")
        st.latex(r"V = s\,N\,D(T)\max\{\phi(F-K),0\} \quad"
                 r"\text{si }T=0\text{ o }\sigma=0")
    else:
        st.latex(r"V = s\,N\,D(T)(F-K)")
        st.write("Para una posición larga, el valor de la posición sube cuando la cotización "
                 "forward de mercado supera el precio pactado.")

    st.subheader("Variables y unidades")
    variables = [
        ("Fecha de valuación y vencimiento", "Fecha desde la que se mide el plazo y fecha de liquidación."
         if not opcion else "Fecha desde la que se mide el plazo y fecha de ejercicio de la opción europea."),
        ("$T$", "Días naturales entre ambas fechas divididos entre 365 (ACT/365 fijo), en años."),
        ("$s$", "Signo de la posición. +1 para larga y −1 para corta."),
        ("$N$", f"Nocional o cantidad de subyacente, en {unidad}."),
        ("$K$", f"{'Precio de ejercicio' if opcion else 'Precio pactado'} del contrato, en {cotizacion}."),
        ("$F$", f"{fuente} Se expresa en {cotizacion}."),
    ]
    if fx:
        variables.extend([
            ("$S_0$", "Tipo de cambio spot USD/MXN, en MXN por USD."),
            (r"$r_{\mathrm{MXN}}, r_{\mathrm{USD}}$",
             "Tasas cero anuales de MXN y USD al plazo $T$, en decimal y con capitalización continua."),
        ])
    else:
        variables.append((r"$r_{\mathrm{USD}}$",
                          "Tasa cero anual de USD al plazo $T$, en decimal y con capitalización continua."))
    variables.append(("$D(T)$", f"Factor de descuento en {divisa} desde el vencimiento hasta hoy."))
    if opcion:
        variables.extend([
            (r"$\phi$", "Tipo de opción. +1 para call y −1 para put."),
            (r"$\sigma$", "Volatilidad anual del subyacente en decimal. Por ejemplo, 12 % equivale a 0.12."),
            (r"$\ln(F/K)$", "Logaritmo natural del cociente entre la cotización de referencia y el ejercicio."),
            ("$d_1, d_2$", "Argumentos adimensionales de la normal acumulada que usa la fórmula."),
            (r"$\Phi(x)$", "Probabilidad de que una normal estándar tome un valor menor o igual a $x$."),
        ])
    variables.extend([
        ("$V$ o VP", f"Valor presente total de la posición, con signo, en {divisa}."),
        ("Prima teórica unitaria" if opcion else "VP unitario",
         f"{'Prima sin signo' if opcion else 'Valor presente firmado'} por unidad de subyacente, en {cotizacion}."),
        ("Delta" + (" y gamma" if opcion else ""),
         "Sensibilidad de primer" + (" y segundo orden, respectivamente," if opcion else " orden")
         + f" del VP al {'spot' if fx else 'futuro' if opcion else 'forward'} ingresado."),
        (r"$\Delta$ VP, pb, pp",
         "Cambio de VP respecto al caso base. Un punto base (pb) equivale a 0.01 puntos porcentuales "
         "y un punto porcentual (pp) equivale a 0.01 en decimal."),
    ])
    mostrar_variables(variables)


def metodologia_swap():
    st.latex(r"P(t) = e^{-z(t)t}, \qquad L_i = \frac{P(t_{i-1})/P(t_i)-1}{\alpha_i}")
    st.latex(r"V = s\,N\sum_{i=1}^{m} \alpha_i P(t_i)(K-L_i)")
    st.latex(r"K_{\mathrm{par}} = \frac{\sum_{i=1}^{m} L_i\alpha_i P(t_i)}"
             r"{\sum_{i=1}^{m} \alpha_i P(t_i)}")
    st.write("La misma curva cero proyecta los cupones flotantes y descuenta ambos flujos. "
             "La interpolación es lineal sobre el logaritmo de los factores de descuento. "
             "El inicio puede ser hoy o futuro. La curva proyecta todos los cupones, incluido el primero. "
             "El nocional sirve de base para calcular los cupones y el contrato solo intercambia intereses.")
    st.caption("Modelo genérico en MXN sin calendario de días hábiles, spread flotante ni curvas separadas.")
    st.subheader("Variables y unidades")
    mostrar_variables([
        ("Fecha de valuación", "Origen de todos los plazos de la curva y del contrato."),
        ("Inicio, plazo y frecuencia", "Meses hasta el primer período, duración del swap en años desde su "
         "inicio y meses entre pagos consecutivos."),
        ("$t$", "Tiempo en años desde la fecha de valuación."),
        ("$z(t)$", "Tasa cero anual en MXN al tiempo $t$, en decimal y con capitalización continua. "
         "Los nodos de la curva se ingresan en meses y porcentaje."),
        ("$P(t)$", "Factor de descuento desde el tiempo $t$ hasta la fecha de valuación."),
        ("$i, m$", "Índice de cupón y número total de cupones, respectivamente."),
        ("$t_{i-1}, t_i$", "Inicio del período y fecha de pago del cupón $i$, en años desde la valuación."),
        (r"$\alpha_i$", "Fracción de año del cupón $i$, igual a sus meses entre 12."),
        ("$L_i$", "Tasa forward simple anual proyectada para el cupón flotante $i$, en decimal."),
        ("$s$", "Signo de la pata fija. +1 para recibo fijo y −1 para pago fijo."),
        ("$N$", "Nocional del contrato, en MXN."),
        ("$K$", "Tasa fija anual pactada del swap, en decimal."),
        (r"$K_{\mathrm{par}}$", "Tasa fija anual que hace cero el valor presente del swap, en decimal."),
        ("Flujos y VP por pata", "Cada flujo multiplica el nocional por la fracción del cupón y su tasa. "
         "Su VP aplica además el factor de descuento. Una pata se recibe y la otra se paga."),
        ("$V$ o VP", "Valor presente neto firmado del swap, en MXN."),
        ("DV01 firmado", "Cambio de VP en MXN cuando toda la curva sube 1 pb (0.01 puntos porcentuales), "
         "con nueva proyección y descuento de flujos."),
    ])
