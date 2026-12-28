"""Confere o desenho de um golpe contra a pose do boneco 3D em que ele foi feito.

O modelo às vezes inventa um terceiro braço ou estica o corpo até a altura de quem está em pé. Nos dois casos sobra desenho longe do boneco.
"""
import numpy as np
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["conferir_pose"]


def _figura(imagem, lado):
    return recortar(imagem.convert("RGB").resize((lado, lado)))[1]


def nota(desenho, boneco):
    """De 0 a 1: perde o maior pedaço do desenho longe do boneco e o que falta dele, em partes da área do boneco."""
    feito, pedido = (_figura(im, CFG["lado"]) for im in (desenho, boneco))
    longe = feito & (ndimage.distance_transform_edt(~pedido) > CFG["folga"])
    manchas, _ = ndimage.label(longe)
    sobra = np.bincount(manchas[longe]).max(initial=0)
    falta = (pedido & (ndimage.distance_transform_edt(~feito) > CFG["falta"])).sum()
    return max(0.0, 1 - float((sobra + falta) / pedido.sum()))
