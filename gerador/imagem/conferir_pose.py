"""Confere o desenho de uma pose contra o boneco 3D em que ela foi feita.

O modelo às vezes inventa um terceiro braço, estica o corpo até a altura de quem está em pé ou esquece o escudo. Nos dois primeiros casos
sobra desenho longe do boneco; no último, aparece roupa onde devia estar a arma.
"""
import numpy as np
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["conferir_pose"]


def _pequena(imagem):
    return imagem.convert("RGB").resize((CFG["lado"], CFG["lado"]))


def nota(desenho, guia, direcao, cores):
    """De 0 a 1. `guia`: o nome da pose do boneco 3D. `cores`: as da roupa, por parte do corpo, com que ele foi pintado."""
    boneco = _pequena(manequim.na_pose(guia, direcao, cores))
    return min(_silhueta(_pequena(desenho), boneco), _arma(_pequena(desenho), boneco, manequim.arma_na_pose(guia, direcao), cores))


def _silhueta(desenho, boneco):
    """Perde o maior pedaço do desenho longe do boneco e o que falta dele, em partes da área do boneco."""
    feito, pedido = recortar(desenho)[1], recortar(boneco)[1]
    longe = feito & (ndimage.distance_transform_edt(~pedido) > CFG["folga"])
    manchas, _ = ndimage.label(longe)
    sobra = np.bincount(manchas[longe]).max(initial=0)
    falta = (pedido & (ndimage.distance_transform_edt(~feito) > CFG["falta"])).sum()
    return max(0.0, 1 - float((sobra + falta) / pedido.sum()))


def _arma(desenho, boneco, onde, cores):
    """1 quando a arma e o escudo aparecem no lugar deles: com as cores do boneco, ou pelo menos com cores que não são da roupa."""
    c = CFG["arma"]
    onde = np.asarray(onde.resize(desenho.size)) > 127
    if onde.mean() < c["pouco"]:
        return 1.0
    aqui, no_boneco = (para_lab(np.asarray(im)[onde]) for im in (desenho, boneco))
    roupa = [*cores.values(), np.array([1.0, 0, 0])]  # e o branco do fundo
    peso = np.array([c["claridade"], 1, 1])
    igual = np.linalg.norm((aqui - no_boneco) * peso, axis=-1) < c["perto"]
    diferente = np.min([np.linalg.norm((aqui - cor) * peso, axis=-1) for cor in roupa], axis=0) > c["perto"]
    return min(1.0, float(max(igual.mean(), diferente.mean())) / c["visivel"])
