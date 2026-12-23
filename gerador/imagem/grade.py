"""Ida e volta entre o sprite e uma imagem grande com os mesmos pixels, só que enormes.

O modelo melhora a imagem grande sem sair da grade, então cada pixel do sprite pode ser lido de volta no lugar exato.
"""
import numpy as np
from PIL import Image

from ..configuracao import CONFIG
from . import cores as tintas
from .reduzir import espalhar

CFG = CONFIG["retoque"]


def _medidas(tamanho):
    """Lado de cada pixel ampliado e onde o sprite começa na imagem grande."""
    lado = CFG["lado"]
    k = lado // (max(tamanho) + 2 * CFG["folga"])
    return k, [(lado - t * k) // 2 for t in tamanho]


def ampliar(sprite):
    k, inicio = _medidas(sprite.size)
    t = Image.new("RGB", (CFG["lado"], CFG["lado"]), "white")
    g = sprite.convert("RGBA").resize((sprite.width * k, sprite.height * k), Image.NEAREST)
    t.paste(g, inicio, g)
    return t


def ler(grande, sprite):
    """O sprite retocado, com a claridade de antes, ou o original se o modelo saiu da grade ou mudou a silhueta ou as cores."""
    grande = np.asarray(grande.convert("RGB").resize((CFG["lado"], CFG["lado"])))
    k, (x, y) = _medidas(sprite.size)
    w, h = sprite.size
    celulas = grande[y:y + h * k, x:x + w * k].reshape(h, k, w, k, 3).transpose(0, 2, 1, 3, 4)
    beira = k // 4  # a divisa entre dois pixels sai borrada: vale o miolo
    miolo = celulas[:, :, beira:k - beira, beira:k - beira].reshape(h, w, -1, 3)
    cor = np.median(miolo, 2)
    antes = np.asarray(sprite.convert("RGBA"))[..., 3] > 0
    # é fundo o branco que chega até a beirada; branco cercado (armadura, vão entre as pernas) segue o sprite
    branco = np.pad((cor > CFG["branco"]).all(-1), 1, constant_values=True)
    borda = np.ones_like(branco)
    borda[1:-1, 1:-1] = False
    cheio = np.where(branco[1:-1, 1:-1], antes & ~espalhar(borda, branco)[1:-1, 1:-1], True)
    igual = (cheio & antes).sum() / max(1, (cheio | antes).sum())
    if igual < CFG["silhueta_minima"] or miolo[cheio].std(1).mean() > CFG["borrado_maximo"]:
        return sprite
    comuns = cheio & antes
    original = np.asarray(sprite.convert("RGB"))
    if tintas.quanto_mudou(cor[comuns], original[comuns]) > CFG["cor_mudada_maxima"]:  # trocou a roupa ou tirou a barba
        return sprite
    cor[cheio] = tintas.igualar_claridade(cor[cheio], cor[comuns], original[comuns])
    novo = np.zeros((h, w, 4), np.uint8)
    novo[cheio, :3] = cor[cheio]
    novo[cheio, 3] = 255
    return Image.fromarray(novo)
