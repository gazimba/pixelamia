"""Folha de personagem: um arquivo só com o mesmo personagem visto de frente, de lado e de costas."""
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from ..configuracao import CONFIG
from .basico import LADO, centralizar
from .reduzir import recortar

CFG = CONFIG["folha"]


def separar(folha):
    """Os desenhos da folha, cada um sem o fundo, na ordem em que se lê. Todos ficam na mesma escala.

    Letreiro e enfeite solto são pequenos perto de um personagem e ficam de fora. Peça solta ao lado dele, como a pedra do
    cajado, vai junto.
    """
    fundo = Image.new("RGBA", folha.size, "white")
    fundo.alpha_composite(folha.convert("RGBA"))
    fundo.thumbnail((CFG["lado"], CFG["lado"]), Image.LANCZOS)
    rgb, m = recortar(fundo)
    partes, quantas = ndimage.label(m, np.ones((3, 3)))
    if not quantas:
        return []
    areas = np.bincount(partes.ravel())[1:]
    caixas = ndimage.find_objects(partes)
    grandes = np.flatnonzero(areas > CFG["menor"] * areas.max())
    donos = {n: [n] for n in grandes}
    for n in set(range(quantas)) - set(grandes):
        dono = next((g for g in grandes if _dentro(caixas[n], caixas[g])), None)
        if dono is not None:
            donos[dono].append(n)
    altura = max(caixas[g][0].stop - caixas[g][0].start for g in grandes)
    em_ordem = sorted(grandes, key=lambda g: ((caixas[g][0].start + caixas[g][0].stop) // 2 // altura, caixas[g][1].start))
    return [_sem_o_resto(rgb, np.isin(partes, [n + 1 for n in donos[g]])) for g in em_ordem[:CFG["maximo"]]]


def _dentro(caixa, dono):
    return all(d.start <= (c.start + c.stop) / 2 < d.stop for c, d in zip(caixa, dono))


def _sem_o_resto(rgb, m):
    im = Image.fromarray(np.dstack([rgb, m * 255]).astype(np.uint8), "RGBA")
    return im.crop(im.getbbox())


def palpites(desenhos):
    """A direção mais provável de cada desenho, pela ordem de costume. None quando não dá para saber. A pessoa confere na tela."""
    vistas = CFG["palpites"].get(str(len(desenhos)), ["baixo"])
    vistas = [*vistas, *[None] * (len(desenhos) - len(vistas))]
    if vistas.count("esquerda") == 1 and "direita" not in vistas:
        lado = vistas.index("esquerda")
        vistas[lado] = _para_onde_olha(desenhos[lado])
    return vistas


def _para_onde_olha(desenho):
    """De lado, os pés apontam para onde a pessoa olha."""
    m = np.asarray(desenho)[..., 3] > 0
    alto, (de, ate) = m.shape[0], CFG["pernas"]
    pes = np.nonzero(m[int(alto * (1 - CFG["pes"])):])[1].mean()
    pernas = np.nonzero(m[int(alto * de):int(alto * ate)])[1].mean()
    return "esquerda" if pes < pernas else "direita"


def para_desenhar(vistas, espelhos):
    """{direção: imagem} do jeito que o motor espera, todas na mesma escala. `espelhos`: de qual direção cada uma é o espelho."""
    maior = max(max(im.size) for im in vistas.values())
    prontas = {}
    for direcao, im in vistas.items():
        tela = Image.new("RGBA", (maior, maior))
        tela.paste(im, ((maior - im.width) // 2, maior - im.height))
        prontas[espelhos.get(direcao, direcao)] = centralizar(ImageOps.mirror(tela) if direcao in espelhos else tela)
    return prontas


def seguiu(desenho, vista):
    """De 0 a 1, quanto a silhueta do desenho repete a da vista enviada, sem contar um pequeno desvio de lugar."""
    a, b = (_no_meio(recortar(im)[1]) for im in (desenho, vista))
    return float((a & b).sum() / max(1, (a | b).sum()))


def _no_meio(m):
    if not m.any():
        return m
    y, x = (int(round(v)) for v in ndimage.center_of_mass(m))
    return ndimage.shift(m.astype(np.uint8), (LADO // 2 - y, LADO // 2 - x), order=0) > 0
