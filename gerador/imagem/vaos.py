"""Abre os vãos entre os braços, as pernas e o corpo de uma pose.

Quando o punho encosta na perna, o fundo fica preso no meio e parece roupa branca. O boneco 3D diz onde não há corpo.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import figura_por_alto

CFG = CONFIG["vaos_da_pose"]


def _entre_as_partes(corpo):
    """O que fica no meio do corpo sem ser dele. A arma fica longe, e o brilho dela não entra na conta."""
    perto = ndimage.distance_transform_edt(~corpo) < CFG["alcance"]
    return (ndimage.distance_transform_edt(perto) >= CFG["alcance"]) & ~corpo


def abrir(desenho, corpo):
    """O desenho com os vãos transparentes. corpo: onde o boneco da pose tem corpo, do tamanho que for."""
    rgb = np.asarray(desenho.convert("RGB"))
    branco = figura_por_alto(desenho) & (rgb.min(-1) > CFG["branco"])
    vao = np.asarray(Image.fromarray(_entre_as_partes(corpo)).resize(desenho.size)) & branco
    manchas, quantas = ndimage.label(branco)
    numeros = range(quantas + 1)
    tamanhos = ndimage.sum(branco, manchas, numeros)
    dele = (tamanhos > CFG["menor"]) & (ndimage.sum(vao, manchas, numeros) > CFG["no_vao"] * tamanhos)
    # a beirada borrada sai junto, sem entrar no traço
    fundo = ndimage.binary_dilation(dele[manchas], iterations=CFG["beirada"]) & (rgb.min(-1) > CFG["borrado"])
    return Image.fromarray(np.dstack([rgb, np.where(fundo, 0, 255).astype(np.uint8)]))
