"""Calculadora interactiva de derivados para ejecutar con Streamlit."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from math import exp, isclose

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from metodologia import metodologia_precio, metodologia_swap
from panel_metodos import mostrar_metodos
from presentacion import configurar_idioma, entrada_agrupada, formato_grafica, moneda
from valuacion import CurvaCero, Swap, black76, fx_forward, valor_forward


PRODUCTOS = (
    "Forward USD/MXN", "Opción USD/MXN", "Forward WTI",
    "Opción sobre futuro WTI", "Swap de tasas MXN",
)
NODOS_MESES = (1, 3, 6, 12, 24, 36, 60, 84, 120)
TASAS_DEMO = (9.10, 8.95, 8.80, 8.55, 8.35, 8.25, 8.20, 8.25, 8.30)
BP = 0.0001
AZUL = "#126A89"


@dataclass(frozen=True)
class Contrato:
    tiempo: float
    strike: float
    nocional: float
    signo: int
    fx: bool
    tipo: str | None


@dataclass(frozen=True)
class Mercado:
    precio: float
    local: float
    extranjera: float = 0.0
    vol: float = 0.0

    def referencia(self, contrato: Contrato) -> float:
        if contrato.fx:
            return fx_forward(self.precio, self.local, self.extranjera, contrato.tiempo)
        return self.precio

    def vp(self, contrato: Contrato) -> float:
        forward = self.referencia(contrato)
        if contrato.tipo:
            unitario = black76(
                forward, contrato.strike, self.local, self.vol, contrato.tiempo, contrato.tipo
            )
        else:
            unitario = valor_forward(forward, contrato.strike, self.local, contrato.tiempo)
        return unitario * contrato.nocional * contrato.signo


def descargar(tabla: pd.DataFrame, etiqueta: str, archivo: str, key: str):
    st.download_button(
        etiqueta, tabla.to_csv(index=False).encode("utf-8-sig"), archivo,
        "text/csv", key=key, on_click="ignore",
    )


def resumen(datos: dict, key: str):
    tabla = pd.DataFrame(datos.items(), columns=["Campo", "Valor"])
    descargar(tabla, "Descargar valuación", f"valuacion_{key}.csv", key)


def grafica(escenarios: pd.DataFrame, eje_x: str, divisa: str):
    eje_y = f"Cambio de VP ({divisa})"
    figura = go.Figure(go.Scatter(
        x=escenarios[eje_x], y=escenarios[eje_y], mode="lines+markers",
        marker={"size": 5}, line={"color": AZUL, "width": 3},
        hovertemplate="%{x:+,.1f}<br>Δ VP %{y:,.2f} " + divisa + "<extra></extra>",
    ))
    figura.add_hline(y=0, line_color="#8798A9", line_dash="dot")
    figura.add_vline(x=0, line_color="#8798A9", line_dash="dot")
    figura.update_layout(
        height=310, margin={"l": 12, "r": 12, "t": 18, "b": 12},
        xaxis_title=eje_x, yaxis_title=eje_y,
        hovermode="x unified",
    )
    formato_grafica(figura, x=",.1f")
    st.plotly_chart(figura, width="stretch", config={"displayModeBar": False})


def escenarios_un_factor(valuar, rango: int, eje_x: str, divisa: str, vp: float):
    shocks = [rango * i / 10 for i in range(-10, 11)]
    valores = [valuar(shock) for shock in shocks]
    datos = pd.DataFrame({
        eje_x: shocks, f"VP ({divisa})": valores,
        f"Cambio de VP ({divisa})": [valor - vp for valor in valores],
    })
    grafica(datos, eje_x, divisa)
    descargar(datos, "Descargar escenarios", "escenarios.csv", "escenarios_csv")


def riesgo_precio(contrato: Contrato, mercado: Mercado, vp: float, divisa: str, cotizacion: str):
    st.subheader("Sensibilidades")
    if contrato.tipo and mercado.vol * contrato.tiempo == 0 and isclose(
        mercado.referencia(contrato), contrato.strike, rel_tol=1e-10
    ):
        st.caption("Delta y gamma son indefinidas en el punto de quiebre del payoff.")
    else:
        paso = mercado.precio * 0.0001
        arriba = replace(mercado, precio=mercado.precio + paso).vp(contrato)
        abajo = replace(mercado, precio=mercado.precio - paso).vp(contrato)
        delta = (arriba - abajo) / (2 * paso)
        kpis = st.columns(2)
        kpis[0].metric("Delta de la posición", moneda(delta, divisa), help=f"Δ VP por +1 {cotizacion}.")
        if contrato.tipo:
            gamma = (arriba - 2 * vp + abajo) / paso ** 2
            kpis[1].metric("Gamma de la posición", moneda(gamma, divisa),
                           help=f"Segunda derivada del VP por unidad de {cotizacion} al cuadrado.")
    kpis = st.columns(3)
    kpis[0].metric(
        f"Δ VP · {divisa} +1 pb",
        moneda(replace(mercado, local=mercado.local + BP).vp(contrato) - vp, divisa),
    )
    if contrato.fx:
        kpis[1].metric("Δ VP · USD +1 pb",
                       moneda(replace(mercado, extranjera=mercado.extranjera + BP).vp(contrato) - vp, divisa))
    if contrato.tipo:
        kpis[2 if contrato.fx else 1].metric(
            "Δ VP · volatilidad +1 pp",
            moneda(replace(mercado, vol=mercado.vol + 0.01).vp(contrato) - vp, divisa),
        )
    st.caption("Cada sensibilidad cambia una sola variable. pb = punto base. pp = punto porcentual.")


def mostrar_precio(producto: str, fecha: date):
    fx = "USD/MXN" in producto
    opcion = producto.startswith("Opción")
    divisa = "MXN" if fx else "USD"
    unidad = "USD" if fx else "barriles"
    cotizacion = f"{divisa}/" + ("USD" if fx else "barril")
    modelo = ("Garman–Kohlhagen" if fx else "Black–76") if opcion else (
        "Paridad cubierta de tasas" if fx else "Forward de mercado descontado"
    )
    clave = f"p{PRODUCTOS.index(producto)}"
    lado = st.sidebar.radio("Posición", ("Larga", "Corta"), key=f"lado_{clave}")
    st.caption(f"{modelo}  ·  Valor y escenarios en {divisa}")
    izquierda, derecha = st.columns(2)
    with izquierda, st.container(border=True):
        st.subheader("Contrato")
        tipo = st.radio("Tipo de opción", ("Call", "Put"), format_func=str.lower,
                        horizontal=True, key=f"tipo_{clave}") if opcion else None
        vencimiento = st.date_input(
            "Vencimiento", fecha + timedelta(days=182), min_value=fecha,
            max_value=fecha + timedelta(days=3650), key=f"vence_{clave}",
        )
        strike = entrada_agrupada(
            f"{'Precio de ejercicio' if opcion else 'Precio pactado'} ({cotizacion})",
            0.01, 100_000, (19.0 if opcion else 18.9) if fx else (75.0 if opcion else 73.0),
            decimales=4, key=f"strike_{clave}",
        )
        nocional = entrada_agrupada(
            f"Nocional ({unidad})", 1, 10_000_000_000, 1_000_000 if fx else 10_000,
            decimales=2, key=f"nocional_{clave}",
        )
    with derecha, st.container(border=True):
        st.subheader("Mercado")
        precio_label = "Spot (MXN/USD)" if fx else (
            "Futuro de referencia (USD/barril)" if opcion else "Forward al vencimiento (USD/barril)"
        )
        precio = entrada_agrupada(precio_label, 0.01, 100_000, 18.7 if fx else 72.0,
                                  decimales=4, key=f"precio_{clave}")
        tasa = st.number_input(f"Tasa cero {divisa} (%)", -20.0, 50.0, 8.5 if fx else 4.0,
                               step=0.1, key=f"tasa_{clave}")
        extranjera = st.number_input("Tasa cero USD (%)", -20.0, 50.0, 4.0,
                                     step=0.1, key=f"extranjera_{clave}") if fx else 0.0
        vol = st.number_input("Volatilidad anual (%)", 0.0, 300.0, 12.0 if fx else 32.0,
                              step=0.5, key=f"vol_{clave}") if opcion else 0.0
    dias = (vencimiento - fecha).days
    contrato = Contrato(dias / 365, strike, nocional, 1 if lado == "Larga" else -1, fx, tipo)
    mercado = Mercado(precio, tasa / 100, extranjera / 100, vol / 100)
    vp = mercado.vp(contrato)
    referencia = mercado.referencia(contrato)
    kpis = st.columns(3, border=True)
    kpis[0].metric("Valor presente", moneda(vp, divisa))
    kpis[1].metric("Prima teórica unitaria" if opcion else "VP unitario de la posición",
                   moneda(abs(vp) / nocional if opcion else vp / nocional, cotizacion, 4))
    if fx:
        kpis[2].metric("Tipo de cambio forward teórico", moneda(referencia, cotizacion, 4),
                       help="Tipo de cambio al vencimiento implícito en el spot y las tasas cero de MXN y USD.")
    else:
        kpis[2].metric("Cotización de referencia", moneda(referencia, cotizacion, 4))

    nombres_tabs = ["Riesgo", "Escenarios", "Metodología"]
    if opcion:
        nombres_tabs.append("Monte Carlo, árboles y XVA")
    tabs = st.tabs(nombres_tabs)
    riesgo, escenarios, metodo = tabs[:3]
    if opcion:
        with tabs[3]:
            mostrar_metodos(referencia, contrato, mercado, vp, divisa, cotizacion)
    with riesgo:
        riesgo_precio(contrato, mercado, vp, divisa, cotizacion)
    with escenarios:
        factor = "spot" if fx else "futuro" if opcion else "forward"
        st.subheader("Revaluación del contrato")
        alcance = st.slider(f"Amplitud del gráfico · {factor} (%)", 1, 40, 15)
        escenarios_un_factor(
            lambda shock: replace(mercado, precio=precio * (1 + shock / 100)).vp(contrato),
            alcance, f"Cambio de {factor} (%)", divisa, vp,
        )
        st.subheader("Escenario personalizado")
        controles = st.columns(3 if opcion else 2)
        movimiento = controles[0].number_input(f"Cambio de {factor} (%)", -90.0, 100.0, -5.0, step=1.0)
        cambio_tasa = controles[1].number_input(f"Cambio de tasa {divisa} (pb)", -500, 500, 0, step=25)
        cambio_vol = controles[2].number_input("Cambio de volatilidad (pp)", -vol, 100.0, 0.0,
                                                step=1.0, key=f"choque_{clave}_{vol}") if opcion else 0.0
        mercado_estresado = replace(
            mercado, precio=precio * (1 + movimiento / 100), local=mercado.local + cambio_tasa * BP,
            vol=(vol + cambio_vol) / 100,
        )
        vp_estresado = mercado_estresado.vp(contrato)
        st.metric("Valor presente bajo estrés", moneda(vp_estresado, divisa),
                  delta=f"{vp_estresado - vp:+,.2f} {divisa} vs. base", delta_color="off")
    with metodo:
        metodologia_precio(dias, fx, opcion, unidad, cotizacion, divisa)

    datos = {
        "Instrumento": producto, "Modelo": modelo, "Fecha de valuación": fecha,
        "Vencimiento": vencimiento, "Plazo ACT/365F": contrato.tiempo, "Posición": lado,
        "Tipo": tipo or "Forward", "Moneda VP": divisa, "Unidad de nocional": unidad,
        "Nocional": nocional, "Strike o pactado": strike, "Cotización ingresada": precio,
        "Unidad de cotización": cotizacion, f"Tasa cero {divisa} (%)": tasa,
    }
    if fx:
        datos["Tasa cero USD (%)"] = extranjera
    if opcion:
        datos["Volatilidad anual (%)"] = vol
    datos.update({"Forward de referencia": referencia,
                  "Factor de descuento": exp(-mercado.local * contrato.tiempo), "Valor presente": vp})
    resumen(datos, "precio")


def mostrar_swap(fecha: date):
    lado = st.sidebar.radio("Posición", ("Pago fijo", "Recibo fijo"), key="lado_swap")
    st.caption("Swap fijo contra flotante  ·  Curva cero única  ·  Valor en MXN")
    izquierda, derecha = st.columns(2)
    with izquierda, st.container(border=True):
        st.subheader("Contrato")
        saldo = entrada_agrupada("Nocional (MXN)", 1, 100_000_000_000, 50_000_000,
                                 decimales=2, key="nocional_swap")
        fija = st.number_input("Tasa fija contractual (%)", -20.0, 50.0, 8.75, step=0.05)
        inicio = st.selectbox("Inicio en meses", (0, 3, 6, 12))
        plazo = st.selectbox("Plazo desde el inicio (años)", tuple(range(1, 10)), index=2)
        frecuencia = st.selectbox("Pago cada (meses)", (3, 6, 12))
    with derecha, st.container(border=True):
        st.subheader("Curva cero MXN")
        st.caption("Edita las tasas por nodo. Los plazos se miden desde la fecha de valuación.")
        nodos = st.data_editor(
            pd.DataFrame({"Meses": NODOS_MESES, "Tasa cero (%)": TASAS_DEMO}),
            hide_index=True, disabled=["Meses"], key="curva_mxn",
            column_config={"Tasa cero (%)": st.column_config.NumberColumn(
                required=True, min_value=-20.0, max_value=50.0, format="%.4f",
            )},
        )
    try:
        curva = CurvaCero(tuple(mes / 12 for mes in NODOS_MESES),
                           tuple(float(tasa) / 100 for tasa in nodos["Tasa cero (%)"]))
        contrato = Swap(inicio, plazo * 12, frecuencia, saldo, fija / 100, -1 if lado == "Pago fijo" else 1)
        base = contrato.valuar(curva)
    except (TypeError, ValueError) as error:
        st.error(f"Revisa la curva y el contrato. {error}")
        return

    dv01 = contrato.valuar(curva.desplazar(BP)).valor - base.valor
    kpis = st.columns(3, border=True)
    kpis[0].metric("Valor presente", moneda(base.valor, "MXN"))
    kpis[1].metric("Tasa fija par", f"{base.tasa_par:,.4%}", help="Tasa fija que deja el valor presente en cero.")
    kpis[2].metric("DV01 firmado · curva +1 pb", moneda(dv01, "MXN"),
                   help="VP con la curva cero desplazada +1 pb menos VP base. Se reproyectan los cupones flotantes.")
    flujos, escenarios, metodo = st.tabs(("Flujos", "Escenarios", "Metodología"))
    with flujos:
        st.subheader("Desglose del valor presente")
        kpis = st.columns(2)
        kpis[0].metric("Pata fija firmada", moneda(contrato.signo_fija * base.vp_fijo, "MXN"))
        kpis[1].metric("Pata flotante firmada", moneda(-contrato.signo_fija * base.vp_flotante, "MXN"))
        tabla = pd.DataFrame([{
            "Inicio (años)": c.inicio, "Pago (años)": c.fin, "Fracción": c.fraccion,
            "Forward (%)": c.forward * 100, "Factor de descuento": c.descuento,
            "Flujo fijo (MXN)": contrato.signo_fija * c.fijo,
            "Flujo flotante (MXN)": -contrato.signo_fija * c.flotante,
            "VP neto (MXN)": contrato.signo_fija * (c.vp_fijo - c.vp_flotante),
        } for c in base.cupones])
        st.dataframe(
            tabla, hide_index=True,
            column_config={col: st.column_config.NumberColumn(format="%,.4f" if i < 5 else "%,.2f")
                           for i, col in enumerate(tabla.columns)},
        )
        descargar(tabla, "Descargar flujos", "flujos_swap.csv", "flujos_swap_csv")
    with escenarios:
        st.subheader("Desplazamiento paralelo de la curva")
        rango = st.slider("Amplitud del gráfico (pb)", 25, 300, 100, step=25)
        escenarios_un_factor(
            lambda shock: contrato.valuar(curva.desplazar(shock * BP)).valor,
            rango, "Cambio de la curva (pb)", "MXN", base.valor,
        )
    with metodo:
        metodologia_swap()

    datos = {
        "Instrumento": "Swap de tasas MXN", "Fecha de valuación": fecha, "Posición": lado,
        "Nocional MXN": saldo, "Tasa fija (%)": fija, "Inicio (meses)": inicio, "Plazo (años)": plazo,
        "Pago cada (meses)": frecuencia, "Valor presente MXN": base.valor,
        "Tasa par (%)": 100 * base.tasa_par, "DV01 firmado MXN": dv01,
    }
    datos.update({f"Nodo {mes}m (%)": tasa for mes, tasa in zip(NODOS_MESES, nodos["Tasa cero (%)"])})
    resumen(datos, "swap")


def main():
    st.set_page_config(page_title="Valuación de Derivados", page_icon="📈", layout="wide")
    configurar_idioma()
    st.sidebar.header("Configuración")
    producto = st.sidebar.selectbox("Instrumento", PRODUCTOS, key="instrumento")
    st.sidebar.caption("Casos de ejemplo precargados con datos sintéticos.")
    fecha = date.today()
    st.title("Valuación de Derivados")
    st.header(producto)
    if producto == PRODUCTOS[-1]:
        mostrar_swap(fecha)
    else:
        mostrar_precio(producto, fecha)
    st.divider()
    st.caption(f"Fecha de valuación: {fecha:%d/%m/%Y} · Proyecto de portafolio · Datos editables")


if __name__ == "__main__":
    main()
