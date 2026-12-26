"""Confere se o desenho de lado virou mesmo e se o de costas continua vestido."""
import numpy as np
from PIL import Image

from ..configuracao import CONFIG
from .cores import para_lab, para_rgb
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


def _cores_do_lado(desenho, faixa, lado):
    """As cores, em Lab, do ombro ou do braço de um lado."""
    c = CFG["ombros_e_bracos"]
    rgb, m = recortar(desenho)
    meio = m.shape[1] // 2
    linhas = np.nonzero(m[:, meio - c["perto"]:meio + c["perto"]].any(1))[0]
    if not len(linhas):
        return np.zeros((0, 3))
    altura = np.ptp(linhas)
    y = slice(*(int(linhas[0] + p * altura) for p in faixa))
    x = slice(*sorted(int(meio + lado * p * altura) for p in c["longe"]))
    return para_lab(rgb[y, x][m[y, x]].astype(float)[None])[0]


def _pares(costas, frente):
    """As cores de cada ombro e braço nas costas e na frente, onde há desenho nas duas."""
    pares = [(_cores_do_lado(costas, faixa, lado), _cores_do_lado(frente, faixa, -lado))
             for faixa in CFG["ombros_e_bracos"]["faixas"] for lado in (-1, 1)]
    return [(a, b) for a, b in pares if len(a) and len(b)]


def _por_alto(cores):
    """Quanto há de cada cor, em caixas grandes."""
    grade = [np.linspace(0, 1, 6), np.linspace(-0.2, 0.2, 9), np.linspace(-0.2, 0.2, 9)]
    return np.histogramdd(cores, grade)[0] / len(cores)


def mesma_roupa(desenho, frente):
    """De 0 a 1, quanto os ombros e os braços de costas têm as cores da frente. Cai quando somem ombreiras, colete ou braçadeiras."""
    iguais = [float(np.minimum(_por_alto(a), _por_alto(b)).sum()) for a, b in _pares(desenho, frente)]
    return float(np.mean(iguais)) if iguais else 1.0


def sem_tinta(costas, frente):
    """As costas sem a tinta que o modelo às vezes põe por cima de tudo, como o aço que volta roxo.

    Só mexe se todos os ombros e braços mudaram para o mesmo lado: se cada um mudou de um jeito, a roupa é que é outra ali.
    """
    c, pares = CFG["tinta"], _pares(costas, frente)
    if len(pares) < len(CFG["ombros_e_bracos"]["faixas"]) * 2:
        return costas
    mudou = np.array([np.median(a, 0) - np.median(b, 0) for a, b in pares])[:, 1:]
    tinta = np.median(mudou, 0)
    if not c["de"] < np.hypot(*tinta) < c["ate"] or np.hypot(*(mudou - tinta).T).max() > c["diferenca"]:
        return costas
    rgb, m = recortar(costas)
    lab = para_lab(rgb.astype(float))
    lab[..., 1:] -= tinta
    return Image.fromarray(np.where(m[..., None], para_rgb(lab), np.asarray(costas.convert("RGB"))).astype(np.uint8))
