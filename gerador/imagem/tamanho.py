"""Deixa o personagem do mesmo tamanho em todas as poses.

O modelo aumenta ou diminui o corpo de uma pose para outra. A altura não serve de medida, porque muda com o joelho dobrado: a cabeça,
que é sempre a mesma, serve.
"""
import numpy as np
from PIL import Image
from scipy.signal import fftconvolve

from ..configuracao import CONFIG
from .reduzir import figura_por_alto, no_branco

CFG = CONFIG["tamanho_da_pose"]


def _cabeca(parado):
    """A cabeça do parado, reduzida para uma altura fixa, onde há cabeça nela, a escala usada e a coluna do meio."""
    parado = no_branco(parado)
    figura = figura_por_alto(parado)
    linhas = np.nonzero(figura.any(1))[0]
    alto = round(np.ptp(linhas) * CFG["cabeca"])
    colunas = np.nonzero(figura[linhas[0]:linhas[0] + alto].any(0))[0]
    caixa = (int(colunas[0]), int(linhas[0]), int(colunas[-1]) + 1, int(linhas[0]) + alto)
    escala = CFG["altura"] / alto
    tamanho = round((caixa[2] - caixa[0]) * escala), CFG["altura"]
    dentro = Image.fromarray(figura).crop(caixa).resize(tamanho)
    return np.asarray(parado.crop(caixa).resize(tamanho, Image.BILINEAR)).astype(np.float32), np.asarray(dentro), escala


def _diferenca(desenho, cabeca, dentro, escala, perto):
    """Quanto a cabeça mais parecida do desenho, nesta escala, difere da do parado. perto: entre que colunas ela pode estar."""
    menor = no_branco(desenho).resize((round(desenho.width * escala), round(desenho.height * escala)), Image.BILINEAR)
    x0, x1 = (round(x * escala) for x in perto)
    q = np.asarray(menor).astype(np.float32)[:round(menor.height * CFG["ate"]), max(0, x0):x1]
    falta = [(0, max(0, dela - daqui)) for dela, daqui in zip(cabeca.shape, q.shape)]
    q = np.pad(q, falta, constant_values=255)  # um chapéu largo pode ser maior do que o pedaço olhado
    # a soma dos quadrados das diferenças em todos os lugares de uma vez: (q - c)² = q² - 2qc + c²
    virados = dentro[::-1, ::-1, None].astype(np.float32), (cabeca * dentro[..., None])[::-1, ::-1]
    quadrados, juntos = (fftconvolve(a, b, "valid", axes=(0, 1)).sum(-1) for a, b in zip((q ** 2, q), virados))
    return float((quadrados - 2 * juntos).min())


def _quanto_mudar(desenho, parado, meio):
    """Por quanto multiplicar o desenho para a cabeça ficar do tamanho da do parado. meio: a coluna em que ela deve estar."""
    cabeca, dentro, escala = _cabeca(parado)
    alcance = CFG["lados"] * desenho.width + cabeca.shape[1] / escala / 2
    perto = meio - alcance, meio + alcance
    return min(CFG["escalas"], key=lambda e: _diferenca(desenho, cabeca, dentro, escala * e, perto))


def igualar(desenho, parado, meio):
    """O desenho com a cabeça do tamanho da do parado, sem sair do lugar dos pés. meio: a coluna em que a cabeça deve estar."""
    x0, y0, x1, y1 = Image.fromarray(figura_por_alto(desenho)).getbbox()
    vezes = min(_quanto_mudar(desenho, parado, meio), y1 / (y1 - y0))  # maior do que isso, a cabeça sairia do quadro
    maior = desenho.resize((round(desenho.width * vezes), round(desenho.height * vezes)), Image.LANCZOS)
    quadro = Image.new(desenho.mode, desenho.size, (255, 255, 255, 0)[:len(desenho.getbands())])
    quadro.paste(maior, (round((x0 + x1) / 2 * (1 - vezes)), round(y1 * (1 - vezes))))
    return quadro
