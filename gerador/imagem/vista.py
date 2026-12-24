"""Confere se o desenho de lado virou mesmo e se o de costas continua vestido."""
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


def _pele_no_tronco(desenho):
    """Parte do meio do tronco, de 0 a 1, que tem cor de pele clara."""
    c = CFG["tronco"]
    rgb, m = recortar(desenho)
    meio = m.shape[1] // 2
    linhas = np.nonzero(m[:, meio])[0]
    if not len(linhas):
        return 0.0
    altura = np.ptp(linhas)
    cima, baixo = (linhas[0] + int(p * altura) for p in c["entre"])
    lado = int(c["lado"] * altura)
    r, g, b = np.moveaxis(rgb[cima:baixo, meio - lado:meio + lado].astype(int), -1, 0)
    amarelo = r - b
    return float(((r > c["claro"]) & (r > g) & (g > b) & (amarelo > c["amarelo"][0]) & (amarelo < c["amarelo"][1])).mean())


def vestido(desenho, frente):
    """De 0 a 1: cai com a pele que aparece no tronco de costas e não aparece de frente."""
    return 1 - max(0.0, _pele_no_tronco(desenho) - _pele_no_tronco(frente))
