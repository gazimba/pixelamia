"""A mão fechada no cabo, vista de costas, no lugar da mão que o modelo desenhou.

Sem ver a arma, o modelo desenha uma mão caída, de dedos soltos, e nenhum cabo posto depois parece seguro nela. Aqui a mão dá lugar a
um punho virado para o lado do cabo, nas cores dela, e o antebraço volta por cima do cabo.
"""
from typing import NamedTuple

import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["empunhar"]["fechado"]
BRILHO = np.array([0.3, 0.59, 0.11])


class Cores(NamedTuple):
    contorno: np.ndarray
    sombra: np.ndarray
    meio: np.ndarray
    luz: np.ndarray


def fechar(costas, centro, pega):
    """(corpo sem a mão, antebraço, punho fechado em volta do cabo). Os dois últimos ficam na frente do cabo."""
    rgb, m = recortar(costas)
    m, raio = m.astype(bool), CFG["raio"] * pega.altura
    antebraco = _antebraco(rgb, m, centro, pega)
    perto = m & (_distancia(m.shape, centro) < raio)
    cores = _cores_da_mao(rgb[perto])
    sem_mao = rgb.copy()
    sem_mao[_mao_antiga(rgb, m, centro, pega.lado, raio, cores)] = 255
    return (Image.fromarray(sem_mao),
            Image.fromarray(np.dstack([sem_mao, 255 * (antebraco & (sem_mao < 255).any(2))]).astype(np.uint8), "RGBA"),
            _punho(costas.size, centro, np.array(pega.ponta), raio, cores))


def _distancia(tamanho, centro):
    ys, xs = np.indices(tamanho)
    return np.hypot(xs - centro[0], ys - centro[1])


def _antebraco(rgb, m, centro, pega):
    """O antebraço logo acima da mão, da beira de fora até o contorno que o separa da roupa."""
    if pega.lado < 0:
        rgb, m, centro = rgb[:, ::-1], m[:, ::-1], (m.shape[1] - 1 - centro[0], centro[1])
    escuro, saida = rgb @ BRILHO < CFG["escuro"], np.zeros_like(m)
    linhas = np.arange(*(max(0, int(centro[1] - v * pega.altura)) for v in CFG["antebraco"]["linhas"]))
    de, ate = (round(v * pega.altura) for v in CFG["antebraco"]["largura"])
    beiras, larguras = [], []
    for y in linhas:
        fora = np.flatnonzero(m[y])[-1] if m[y].any() else 0
        para = [n for n in range(de, ate) if not m[y, max(0, fora - n)] or escuro[y, max(0, fora - n)]]
        beiras.append(fora)
        larguras.append(para[0] if para else ate)
    vizinhas = CFG["antebraco"]["alisa"]
    for y, fora, largura in zip(linhas, beiras, ndimage.median_filter(larguras, vizinhas, mode="nearest"), strict=True):
        saida[y, max(0, fora - largura):fora + 1] = m[y, max(0, fora - largura):fora + 1]
    return saida if pega.lado > 0 else saida[:, ::-1]


def _cores_da_mao(cor):
    """Contorno, sombra, meio e luz, tirados da mão desenhada.

    No mesmo material, a luz é mais amarela que o meio. Se for menos, é o dedo saindo da luva: a luz passa a ser a do próprio meio.
    """
    cor = cor.astype(float)
    contorno = cor[cor @ BRILHO <= np.percentile(cor @ BRILHO, 8)].mean(0)
    clara = cor @ BRILHO > CFG["escuro"]
    cor = cor[clara] if clara.any() else cor
    brilho = cor @ BRILHO

    def tom(de, ate):
        return np.median(cor[(brilho >= np.percentile(brilho, de)) & (brilho <= np.percentile(brilho, ate))], 0)

    sombra, meio, luz = (tom(*faixa) for faixa in CFG["tons"])
    if _amarelo(luz) < _amarelo(meio) - CFG["outra_pele"]["menos_amarela"]:
        luz = meio * CFG["outra_pele"]["clareia"]
    return Cores(contorno, sombra, meio, luz)


def _amarelo(cor):
    return (cor[1] - cor[2]) / max(1, cor.sum())


def _mao_antiga(rgb, m, centro, lado, raio, cores):
    """A mão desenhada pelo modelo, com o contorno dela. A roupa ao lado fica: tem outra cor."""
    ys, xs = np.indices(m.shape)
    regiao = m & (_distancia(m.shape, centro) < CFG["apaga"] * raio) & (ys > centro[1] - 0.4 * raio)
    regiao &= (xs - centro[0]) * lado > -CFG["apaga_para_dentro"] * raio
    mao = np.zeros_like(m)
    for cor in cores[1:]:
        mao |= np.linalg.norm(rgb.astype(float) - cor, axis=2) < CFG["mesma_cor"]
    em_volta = ndimage.binary_dilation(mao & regiao, iterations=round(CFG["contorno"]) + 2)
    apagada = regiao & (mao | (em_volta & (rgb @ BRILHO < CFG["escuro"])))
    pedacos, _ = ndimage.label(m & ~apagada)
    return apagada | (regiao & (np.bincount(pedacos.ravel())[pedacos] < CFG["restos"]))


def _punho(tela, centro, ponta, raio, cores):
    """O punho: mais comprido ao longo do cabo, luz de cima à esquerda e os dedos separados na beira de baixo."""
    para_baixo = np.array([-ponta[1], ponta[0]]) * (1 if ponta[0] >= 0 else -1)
    xs, ys = np.meshgrid(np.arange(tela[0]) - centro[0], np.arange(tela[1]) - centro[1])
    ao_longo, atraves = (xs * d[0] + ys * d[1] for d in (ponta / raio, para_baixo / raio))
    dedos = CFG["dedos"]
    nos = dedos["onda"] * np.cos(2 * np.pi * (ao_longo - dedos["riscos"][0]) / np.diff(dedos["riscos"])[0] + np.pi) * (atraves > 0.2)
    fora = (np.abs(ao_longo) ** 3 + np.abs(atraves) ** 3) ** (1 / 3) - nos
    dentro, luz = fora < 1 - CFG["contorno"] / raio, -(xs * 0.55 + ys * 0.83) / raio
    riscos = np.any([np.abs(ao_longo - r) < dedos["grossura"] for r in dedos["riscos"]], 0) & (atraves > dedos["comeca"])
    saida = np.zeros((*xs.shape, 4), np.uint8)
    for onde, cor in ((fora < 1, cores.contorno), (dentro, cores.meio), (dentro & (luz > CFG["luz"]), cores.luz),
                      (dentro & (luz < CFG["sombra"]), cores.sombra), (dentro & riscos, cores.contorno)):
        saida[onde] = (*cor.clip(0, 255).astype(int), 255)
    return Image.fromarray(saida)
