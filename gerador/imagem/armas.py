"""O que o personagem segura, visto de costas: sai do desenho de frente, espelhado, e entra no boneco que o modelo segue."""
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["armas"]


def _corpo(boneco):
    return np.asarray(boneco.convert("L")) < CFG["fundo"]


def _altura(m):
    """Primeira e última linha da figura perto do meio da tela, onde só há corpo: um cajado mais alto que ele não conta."""
    meio, perto = m.shape[1] // 2, int(m.shape[1] * CFG["meio"])
    linhas = np.nonzero(m[:, meio - perto:meio + perto].any(1))[0]
    return linhas[0], linhas[-1]


def do_tamanho_de(boneco, frente):
    """O boneco na altura e no lugar em que o personagem saiu de frente, para as coisas na mão caírem no lugar."""
    (a0, a1), (b0, b1) = _altura(_corpo(boneco)), _altura(recortar(frente)[1])
    escala = (b1 - b0) / (a1 - a0)
    maior = boneco.convert("RGB").resize([round(n * escala) for n in boneco.size], Image.LANCZOS)
    tela = Image.new("RGB", boneco.size, "white")
    tela.paste(maior, ((tela.width - maior.width) // 2, round(b0 - a0 * escala)))
    return tela


def seguradas(frente, pano=None):
    """Recorte do que está longe do corpo no desenho de `frente`, já do lado em que aparece de costas.

    `pano`: onde está a capa, que não conta como coisa na mão.
    """
    rgb, m = recortar(frente)
    topo, base = _altura(m)
    longe = np.abs(np.arange(m.shape[1]) - m.shape[1] / 2) / (base - topo)
    fora = m & (longe > CFG["do_corpo"])
    if pano is not None:
        fora &= ~pano
    miolo = ndimage.binary_opening(fora, iterations=CFG["fino"])  # contorno e fiapo de cabelo somem aqui
    fora = ndimage.binary_closing(miolo, iterations=CFG["fino"] * 2) & m | miolo
    partes, _ = ndimage.label(fora)
    vao_longe = np.unique(partes[:, longe > CFG["alcance"]])  # manga e ombreira não chegam até lá; arma e escudo, sim
    fica = np.isin(partes, vao_longe[vao_longe > 0])
    return ImageOps.mirror(Image.fromarray(np.dstack([rgb, fica * 255]).astype(np.uint8), "RGBA"))


def por_atras(boneco, coisas):
    """O boneco com as coisas na mão atrás dele: de costas, o braço e a capa ficam na frente do escudo."""
    im = boneco.convert("RGB")
    im.paste(coisas, mask=Image.fromarray(_a_mostra(boneco, coisas).astype(np.uint8) * 255))
    return im


def _a_mostra(boneco, coisas):
    return (np.asarray(coisas)[..., 3] > 0) & ~_corpo(boneco)


def aparecem(desenho, boneco, coisas):
    """De 0 a 1, quanto das coisas que o boneco não cobre foi mesmo desenhado no lugar."""
    onde = _a_mostra(boneco, coisas)
    return float(recortar(desenho)[1][onde].mean()) if onde.any() else 1.0
