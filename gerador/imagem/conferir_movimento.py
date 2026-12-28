"""Confere os quadros de um movimento filmado contra o personagem parado.

O vídeo às vezes vira a cabeça, borra o rosto ou some com ela no meio do caminho. A cabeça quase não muda enquanto alguém anda ou aponta,
então o quadro em que não há nenhuma parecida com a do parado saiu errado. Não vale para rolamentos, em que ela gira de propósito.
"""
import numpy as np
from PIL import Image

from ..configuracao import CONFIG

CFG = CONFIG["conferir_movimento"]


def _reduzido(quadro, escala):
    menor = quadro.convert("RGBa").resize((round(quadro.width * escala), round(quadro.height * escala)), Image.BILINEAR)
    return np.asarray(menor).astype(np.float32)


def _cabeca(parado):
    """A cabeça do parado, reduzida para uma altura fixa, e a escala usada."""
    topo, altura = parado.getbbox()[1], CFG["altura"]
    escala = altura / ((parado.getbbox()[3] - topo) * CFG["cabeca"])
    pequeno = _reduzido(parado, escala)
    cheio = pequeno[..., 3] > 127
    topo = np.nonzero(cheio.any(1))[0][0]
    colunas = np.nonzero(cheio[topo:topo + altura].any(0))[0]
    return pequeno[topo:topo + altura, colunas[0]:colunas[-1] + 1], escala


def _diferenca(quadro, cabeca, escala):
    """Quanto a cabeça mais parecida do quadro difere da do parado, de 0 a 255."""
    folga = CFG["folga"]
    q = np.pad(_reduzido(quadro, escala), ((folga, folga), (folga, folga), (0, 0)))
    dentro = cabeca[..., 3] > 127
    janelas = np.lib.stride_tricks.sliding_window_view(q, cabeca.shape[:2], axis=(0, 1))[: len(q) // 2]
    diferencas = np.abs(janelas - cabeca.transpose(2, 0, 1)).mean(2)
    return float((diferencas * dentro).sum((-1, -2)).min() / dentro.sum())


def quadros_ruins(quadros, parado):
    """Os quadros, contados a partir de 1, em que a cabeça não é mais a do personagem."""
    cabeca, escala = _cabeca(parado)
    return [n for n, q in enumerate(quadros, 1) if _diferenca(q, cabeca, escala) > CFG["limite"]]


def confere(movimento):
    """Se dá para conferir este movimento pela cabeça."""
    return not (movimento.get("poses") or movimento.get("giros"))
