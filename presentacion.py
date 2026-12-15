"""Formato y controles compartidos de la interfaz."""

from re import fullmatch

import streamlit as st


def configurar_idioma():
    # La app ya está redactada en español. Evita que el traductor altere
    # los nombres de instrumentos, los tipos de opción o las ecuaciones.
    st.html(
        """<script>
        (() => {
            const documento = document.documentElement;
            documento.lang = "es-MX";
            documento.translate = false;
            documento.classList.add("notranslate");
            if (!document.head.querySelector('meta[name="google"][content="notranslate"]')) {
                const meta = document.createElement("meta");
                meta.name = "google";
                meta.content = "notranslate";
                document.head.append(meta);
            }
        })();
        </script>""",
        unsafe_allow_javascript=True,
    )


def moneda(valor: float, divisa: str, decimales: int = 2) -> str:
    if abs(valor) < 0.5 * 10 ** (-decimales):
        valor = 0.0
    return f"{valor:,.{decimales}f} {divisa}"


def _leer_numero(texto, decimales):
    entero = r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)"
    patron = entero + r"(?:\.[0-9]+)?" if decimales else entero
    if not fullmatch(patron, texto.strip()):
        raise ValueError
    limpio = texto.replace(",", "")
    return float(limpio) if decimales else int(limpio)


def entrada_agrupada(etiqueta, minimo, maximo, inicial, *, decimales=0, key):
    """Acepta números con o sin comas de miles y normaliza al confirmar."""
    formato = f",.{decimales}f" if decimales else ",d"

    def normalizar():
        texto = st.session_state[key]
        try:
            valor = _leer_numero(texto, decimales)
        except ValueError:
            return
        if minimo <= valor <= maximo:
            # Evita redondear una entrada manual con más precisión que la demo.
            precision = max(decimales, len(texto.strip().partition(".")[2]))
            st.session_state[key] = f"{valor:,.{precision}f}" if decimales else f"{valor:,d}"

    ayuda = "Usa comas para separar miles y punto para los decimales." if decimales else (
        "Ingresa un entero. Puedes usar comas para separar miles."
    )
    if key not in st.session_state:
        st.session_state[key] = format(inicial, formato)
    texto = st.text_input(etiqueta, key=key, help=ayuda, max_chars=32, on_change=normalizar)
    try:
        valor = _leer_numero(texto, decimales)
    except ValueError:
        valor = None
    if valor is None or not minimo <= valor <= maximo:
        ejemplo = format(inicial, formato)
        st.error(f"{etiqueta} requiere un número de {minimo:,} a {maximo:,}. Ejemplo válido {ejemplo}.")
        st.stop()
    return valor


def mostrar_variables(filas):
    encabezado = "| Variable | Definición |\n| --- | --- |\n"
    st.markdown(encabezado + "\n".join(f"| {variable} | {definicion} |" for variable, definicion in filas))


def formato_grafica(figura, *, x=",.2f", y=",.2f"):
    figura.update_layout(separators=".,")
    figura.update_xaxes(tickformat=x, hoverformat=x, separatethousands=True)
    figura.update_yaxes(tickformat=y, hoverformat=y, separatethousands=True)
