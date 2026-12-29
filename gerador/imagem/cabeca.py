"""A cabeça do adulto cresce um pouco antes de virar pixel art.

Com a proporção de verdade, o rosto fica com uns 24 pixels e os olhos somem. O desenho grande não muda: só o que é reduzido. Perto do
queixo o aumento diminui até acabar, e assim o cabelo comprido e a gola continuam inteiros, sem emenda.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG

CFG = CONFIG["cabeca"]


def _suave(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def subida(vezes):
    """Quantas linhas a imagem ganha em cima, para o topo da cabeça caber."""
    return round((vezes - 1) * (CFG["queixo"] - CFG["topo"]))


def _de_onde(x, y, vezes, meio):
    """O ponto do desenho original que aparece em (x, y) do aumentado, antes de contar a subida."""
    perto, longe = CFG["ao_lado"]
    aumento = 1 + (vezes - 1) * (1 - _suave((np.abs(x - meio) - perto * vezes) / (longe - perto * vezes)))
    dos_lados = 1 + (aumento - 1) * (1 - _suave((y - CFG["queixo"]) / (CFG["ombro"] - CFG["queixo"])))
    return meio + (x - meio) / dos_lados, np.where(y < CFG["queixo"], CFG["queixo"] + (y - CFG["queixo"]) / aumento, y)


def aumentar(desenho, vezes, vista):
    """`desenho`: um personagem no quadrado de `manequim.no_quadrado`. `vista`: "frente", "lado" ou "costas"."""
    a, sobe = np.asarray(desenho if desenho.mode == "RGBA" else desenho.convert("RGB")), subida(vezes)
    y, x = np.mgrid[-sobe:a.shape[0], :a.shape[1]]
    de_x, de_y = _de_onde(x, y, vezes, CFG["meio"][vista])
    fora = (255, 255, 255, 0)  # branco e, se houver transparência, transparente
    return Image.fromarray(np.dstack([ndimage.map_coordinates(a[..., c], [de_y, de_x], order=1, cval=fora[c])
                                      for c in range(a.shape[2])]))


def no_original(circulos, vezes, vista):
    """Círculos (x, y, raio) marcados no desenho aumentado, no lugar deles no original."""
    sobe, prontos = subida(vezes), []
    for x, y, raio in circulos:
        (de, ate), (cy, _) = _de_onde(np.array([x - raio, x + raio]), np.full(2, y - sobe), vezes, CFG["meio"][vista])
        prontos.append((float(de + ate) / 2, float(cy), float(ate - de) / 2))
    return prontos
