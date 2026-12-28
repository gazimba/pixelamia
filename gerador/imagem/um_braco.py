"""Nos gestos em que só um braço se mexe, o resto do corpo fica igual ao desenho parado.

O vídeo inventa: levanta o outro braço, baixa a cabeça, encolhe a manga. Aqui só a faixa do braço do gesto vem dele. A emenda desce
pelo tronco por onde os dois desenhos são mais parecidos, e por isso não aparece.
"""
import numpy as np
from PIL import Image

from ..configuracao import CONFIG
from . import manequim

CFG = CONFIG["um_braco"]


def _faixa(parado, direcao):
    """(primeira linha, última linha, meio do corpo): do queixo até abaixo da mão, com as medidas do boneco 3D em pé."""
    partes = manequim.partes(direcao)
    linhas, colunas = np.nonzero(partes)
    x0, y0, x1, y1 = parado.getbbox()
    vezes = (y1 - y0) / (np.ptp(linhas) + 1)
    pescoco = np.nonzero((partes == manequim.PARTES["cabeca"]).any(1))[0].max()
    mao = np.nonzero((partes == manequim.PARTES["mao"]).any(1))[0].max()
    de, ate = (y0 + (y - linhas.min()) * vezes for y in (pescoco, mao))
    folga = CFG["folga"] * (y1 - y0)
    return round(de + CFG["queixo"] * (y1 - y0)), round(ate + folga), (x0 + x1) // 2


def _emenda(diferenca):
    """Uma coluna por linha, de cima para baixo e sem saltos, por onde a diferença é menor."""
    soma = diferenca.astype(float).copy()
    for y in range(1, len(soma)):
        acima = np.pad(soma[y - 1], 1, constant_values=np.inf)
        soma[y] += np.minimum(np.minimum(acima[:-2], acima[1:-1]), acima[2:])
    colunas = [int(soma[-1].argmin())]
    for y in range(len(soma) - 2, -1, -1):
        x = colunas[-1]
        perto = soma[y, max(0, x - 1): x + 2]
        colunas.append(max(0, x - 1) + int(perto.argmin()))
    return np.array(colunas[::-1])


def so_o_braco(quadro, parado, direcao, lado):
    """`lado`: 1 se o braço do gesto está à direita da imagem, -1 à esquerda, 0 de perfil, quando ele cobre o corpo todo."""
    novo, base = (np.asarray(im.convert("RGBA")).astype(int) for im in (quadro, parado))
    de, ate, meio = _faixa(parado, direcao)
    vem = np.zeros(base.shape[:2], bool)
    vem[de:ate] = True
    if lado:
        perto, longe = (round(p * (ate - de)) for p in CFG["emenda"])
        inicio = meio + perto if lado > 0 else meio - longe
        caminho = _emenda(np.abs(novo - base).sum(-1)[de:ate, inicio: inicio + longe - perto]) + inicio
        colunas = np.arange(base.shape[1])[None]
        vem[de:ate] = colunas >= caminho[:, None] if lado > 0 else colunas <= caminho[:, None]
    return Image.fromarray(np.where(vem[..., None], novo, base).astype(np.uint8))
