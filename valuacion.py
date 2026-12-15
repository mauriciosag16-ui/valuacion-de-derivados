"""Modelos de valuación independientes de Streamlit.

Tasas y volatilidades en decimales. Tasas cero con capitalización continua.
Los precios devueltos por las funciones de forwards y opciones son unitarios.
"""

from bisect import bisect_right
from dataclasses import dataclass
from math import erf, erfc, exp, expm1, isfinite, log, sqrt


def fx_forward(spot: float, local: float, extranjera: float, tiempo: float) -> float:
    return spot * exp((local - extranjera) * tiempo)


def valor_forward(forward: float, pactado: float, tasa: float, tiempo: float) -> float:
    return exp(-tasa * tiempo) * (forward - pactado)


def normal_acumulada(x: float) -> float:
    return 0.5 * erfc(-x / sqrt(2))


def black76(
    forward: float, strike: float, tasa: float, volatilidad: float,
    tiempo: float, tipo: str,
) -> float:
    """Precio Black-76. Con el forward de FX, equivale a Garman-Kohlhagen."""
    if not all(isfinite(x) for x in (forward, strike, tasa, volatilidad, tiempo)):
        raise ValueError("Los datos del modelo deben ser finitos.")
    if min(forward, strike) <= 0 or min(volatilidad, tiempo) < 0:
        raise ValueError("Precios y strike positivos. Plazo y volatilidad no negativos.")
    if tipo not in ("Call", "Put"):
        raise ValueError("El tipo de opción debe ser Call o Put.")
    descuento = exp(-tasa * tiempo)
    lado = 1 if tipo == "Call" else -1
    desviacion = volatilidad * sqrt(tiempo)
    if desviacion == 0:
        return descuento * max(lado * (forward - strike), 0)
    d1 = (log(forward) - log(strike)) / desviacion + desviacion / 2
    d2 = d1 - desviacion
    # Se valúa la opción fuera del dinero y se recupera la otra por paridad.
    if forward == strike:
        return descuento * forward * erf(desviacion / (2 * sqrt(2)))
    if forward < strike:
        valor_otm = forward * normal_acumulada(d1) - strike * normal_acumulada(d2)
    else:
        valor_otm = strike * normal_acumulada(-d2) - forward * normal_acumulada(-d1)
    return descuento * (max(valor_otm, 0) + max(lado * (forward - strike), 0))


@dataclass(frozen=True)
class CurvaCero:
    plazos: tuple[float, ...]
    tasas: tuple[float, ...]

    def __post_init__(self):
        if len(self.plazos) != len(self.tasas) or not self.plazos:
            raise ValueError("La curva requiere una tasa por nodo.")
        if not all(isfinite(x) for x in (*self.plazos, *self.tasas)):
            raise ValueError("Todos los nodos de la curva deben ser finitos.")
        if self.plazos[0] <= 0 or any(a >= b for a, b in zip(self.plazos, self.plazos[1:])):
            raise ValueError("Los plazos de la curva deben ser positivos y crecientes.")

    def log_descuento(self, tiempo: float) -> float:
        if not 0 <= tiempo <= self.plazos[-1]:
            raise ValueError("El plazo debe estar dentro de la curva.")
        plazos = (0.0, *self.plazos)
        izquierda = min(bisect_right(plazos, tiempo), len(plazos) - 1) - 1
        inicio, fin = plazos[izquierda:izquierda + 2]
        tasas = (0.0, *self.tasas)
        log_inicio = -tasas[izquierda] * inicio
        log_fin = -tasas[izquierda + 1] * fin
        return log_inicio + (log_fin - log_inicio) * (tiempo - inicio) / (fin - inicio)

    def desplazar(self, cambio: float) -> "CurvaCero":
        return CurvaCero(self.plazos, tuple(tasa + cambio for tasa in self.tasas))


@dataclass(frozen=True)
class Cupon:
    inicio: float
    fin: float
    fraccion: float
    forward: float
    descuento: float
    fijo: float
    flotante: float
    vp_fijo: float
    vp_flotante: float


@dataclass(frozen=True)
class Swap:
    inicio_meses: int
    plazo_meses: int
    frecuencia_meses: int
    nocional: float
    tasa_fija: float
    signo_fija: int

    def valuar(self, curva: CurvaCero) -> "ValuacionSwap":
        if self.plazo_meses <= 0 or self.frecuencia_meses <= 0 or self.inicio_meses < 0:
            raise ValueError("Revisa el inicio, el plazo y la frecuencia del swap.")
        if self.plazo_meses % self.frecuencia_meses:
            raise ValueError("El plazo debe ser múltiplo de la frecuencia de pago.")
        if not isfinite(self.nocional) or self.nocional <= 0:
            raise ValueError("El nocional debe ser positivo y finito.")
        if not isfinite(self.tasa_fija) or self.signo_fija not in (-1, 1):
            raise ValueError("Revisa la tasa fija y el sentido de la posición.")
        fraccion = self.frecuencia_meses / 12
        cupones = []
        for desplazamiento in range(0, self.plazo_meses, self.frecuencia_meses):
            inicio = (self.inicio_meses + desplazamiento) / 12
            fin = (self.inicio_meses + desplazamiento + self.frecuencia_meses) / 12
            log_fin = curva.log_descuento(fin)
            descuento = exp(log_fin)
            forward = expm1(curva.log_descuento(inicio) - log_fin) / fraccion
            fijo = self.nocional * fraccion * self.tasa_fija
            flotante = self.nocional * fraccion * forward
            cupones.append(
                Cupon(inicio, fin, fraccion, forward, descuento,
                      fijo, flotante, fijo * descuento, flotante * descuento)
            )
        vp_fijo = sum(c.vp_fijo for c in cupones)
        vp_flotante = sum(c.vp_flotante for c in cupones)
        anualidad = sum(c.fraccion * c.descuento for c in cupones)
        return ValuacionSwap(
            valor=self.signo_fija * (vp_fijo - vp_flotante),
            tasa_par=vp_flotante / (self.nocional * anualidad),
            vp_fijo=vp_fijo,
            vp_flotante=vp_flotante,
            cupones=tuple(cupones),
        )


@dataclass(frozen=True)
class ValuacionSwap:
    valor: float
    tasa_par: float
    vp_fijo: float
    vp_flotante: float
    cupones: tuple[Cupon, ...]
