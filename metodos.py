"""Métodos numéricos sobre el forward del mismo vencimiento de la opción."""
from dataclasses import dataclass
from math import exp, expm1, sqrt

import numpy as np


def pago(f, k, tipo):
    return np.maximum((1 if tipo == "Call" else -1) * (f - k), 0)


def monte_carlo(f, k, r, sigma, t, tipo, n, semilla):
    rng = np.random.default_rng(semilla)
    # Simulación exacta del nivel terminal. Cada pago descontado es independiente.
    terminal = f * np.exp(-0.5 * sigma**2 * t + sigma * sqrt(t) * rng.standard_normal(n))
    valores = exp(-r*t) * pago(terminal, k, tipo)
    # Las trayectorias visuales se simulan aparte con incrementos brownianos exactos.
    tiempos = np.linspace(0, t, 51)
    browniano = np.column_stack((np.zeros(24), np.cumsum(rng.normal(
        0, sqrt(t/50), size=(24, 50)), axis=1)))
    caminos = f * np.exp(-0.5 * sigma**2 * tiempos + sigma * browniano)
    return valores, tiempos, caminos


@dataclass
class Arbol:
    dt: float
    u: float
    d: float
    p: float
    precios: list
    valores: list
    probabilidades: list


def crr(f, k, r, sigma, t, tipo, n):
    dt = t/n
    h = sigma*sqrt(dt)
    u, d = exp(h), exp(-h)
    # p=(1-d)/(u-d)=1/(1+u). El forward es martingala con tasas deterministas.
    p = 1/(1+u)
    precios = [f*np.exp(h*(2*np.arange(i+1)-i)) for i in range(n+1)]
    valores = [None]*(n+1)
    valores[n] = pago(precios[n], k, tipo)
    descuento = exp(-r*dt)
    for i in range(n-1, -1, -1):
        hijos = valores[i+1]
        valores[i] = descuento*((1-p)*hijos[:-1] + p*hijos[1:])
    # Propagar masas hacia ambos hijos. Cada nivel suma probabilidad uno.
    masas = [np.ones(1)]
    for _ in range(n):
        masas.append(np.pad((1-p)*masas[-1], (0, 1)) + np.pad(p*masas[-1], (1, 0)))
    return Arbol(dt, u, d, p, precios, valores, masas)


def ajustes_credito(arbol, r, cantidad_firmada, hazard_c, hazard_p, rec_c, rec_p):
    # Closeout limpio antes del pago final. Sin colateral y sin prima pendiente.
    tiempos = arbol.dt*np.arange(len(arbol.valores))
    epe, ene = [], []
    for valor, masa in zip(arbol.valores, arbol.probabilidades):
        posicion = cantidad_firmada*valor
        epe.append(masa @ np.maximum(posicion, 0))
        ene.append(masa @ np.maximum(-posicion, 0))
    hazard = hazard_c + hazard_p
    peso = np.zeros(len(tiempos)-1)
    if hazard > 0:
        # Probabilidad conjunta de supervivencia y primer default en el intervalo.
        peso = np.exp(-hazard*tiempos[:-1]) * (-expm1(-hazard*arbol.dt))/hazard
    descuento = np.exp(-r*tiempos)
    epe_pv, ene_pv = descuento*epe, descuento*ene
    cva = (1-rec_c)*hazard_c*(peso @ ((epe_pv[:-1]+epe_pv[1:])/2))
    dva = (1-rec_p)*hazard_p*(peso @ ((ene_pv[:-1]+ene_pv[1:])/2))
    return cva, dva, tiempos, epe, ene
