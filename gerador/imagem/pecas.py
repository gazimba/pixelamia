"""Acertos no desenho de uma peça de vestir, antes de ela ir para o guarda-roupa."""
import numpy as np

from .cena import recortar


def _larguras(im):
    return np.count_nonzero(np.asarray(im.convert("RGBA"))[..., 3], axis=1)


def so_o_chapeu(im, aba, resto_minimo):
    """Tira a cabeça que às vezes vem desenhada embaixo do chapéu: tudo depois da aba, onde a largura cai de uma vez.

    `aba`: abaixo desta parte da maior largura, não é mais a aba. `resto_minimo`: sobra menor que isto da altura é do chapéu.
    """
    larguras = _larguras(im)
    mais_larga = int(np.flatnonzero(larguras == larguras.max())[-1])
    estreitas = np.flatnonzero(larguras[mais_larga:] < larguras.max() * aba)
    if not len(estreitas):
        return im
    fim = mais_larga + int(estreitas[0])
    return recortar(im.crop((0, 0, im.width, fim))) if im.height - fim >= im.height * resto_minimo else im


def ponta_para_cima(im):
    """Vira a espada desenhada de ponta-cabeça. A guarda, que é a parte mais larga, fica perto do cabo."""
    larguras = _larguras(im)
    guarda = float(np.flatnonzero(larguras == larguras.max()).mean())
    return im.rotate(180) if guarda < im.height / 2 else im
