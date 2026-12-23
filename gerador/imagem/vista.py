"""Confere se o desenho de lado virou mesmo, ou se o modelo só copiou a frente."""
import numpy as np
from PIL import Image

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["vista"]


def _silhueta(desenho):
    m = recortar(desenho)[1]
    ys, xs = np.nonzero(m)
    if not len(ys):
        return np.zeros((96, 48), bool)
    return np.asarray(Image.fromarray(m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).resize((48, 96)))


def virou(desenho, frente):
    """De 0 a 1, quanto a silhueta mudou em relação à da frente. Perto de 0, é a mesma pose."""
    a, b = _silhueta(desenho), _silhueta(frente)
    return 1 - float((a & b).sum() / max(1, (a | b).sum()))
