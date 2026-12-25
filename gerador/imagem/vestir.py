"""Põe armas, escudos e chapéus em um quadro do personagem, na frente ou atrás do corpo."""
import numpy as np
from PIL import Image, ImageOps


def _dobrar(a):
    """Dobra o tamanho arredondando as quinas da escada, sem criar cor nova."""
    v = np.pad(a, 1, mode="edge")
    meio, cima, baixo, esq, dir_ = v[1:-1, 1:-1], v[:-2, 1:-1], v[2:, 1:-1], v[1:-1, :-2], v[1:-1, 2:]
    saida = np.repeat(np.repeat(a, 2, 0), 2, 1)
    vale = (cima != baixo) & (esq != dir_)
    for (i, j), (um, outro) in {(0, 0): (cima, esq), (0, 1): (cima, dir_), (1, 0): (baixo, esq), (1, 1): (baixo, dir_)}.items():
        saida[i::2, j::2] = np.where(vale & (um == outro), um, meio)
    return saida


def girar(im, pega, graus):
    """Gira a peça em volta do ponto em que ela é segurada. Devolve a peça e o ponto novo. Não cria cor nova."""
    if not graus % 360:
        return im, pega
    px = np.asarray(im.convert("RGBA"))
    cores, indice = np.unique(px.reshape(-1, 4), axis=0, return_inverse=True)
    vazio = len(cores)
    folga = int(np.hypot(*im.size)) + 2
    grade = np.where(px[..., 3] > 127, indice.reshape(px.shape[:2]), vazio)
    for _ in range(2):
        grade = _dobrar(grade)
    y, x = np.mgrid[-folga:folga + 1, -folga:folga + 1]
    a = np.radians(graus)
    # de onde vem cada pixel da peça girada
    ox, oy = x * np.cos(a) + y * np.sin(a) + pega[0] + 0.5, -x * np.sin(a) + y * np.cos(a) + pega[1] + 0.5
    lin, col = np.floor(oy * 4).astype(int), np.floor(ox * 4).astype(int)
    dentro = (lin >= 0) & (lin < grade.shape[0]) & (col >= 0) & (col < grade.shape[1])
    nova = np.full(x.shape, vazio)
    nova[dentro] = grade[lin[dentro], col[dentro]]
    pronta = Image.fromarray(np.vstack([cores, np.zeros((1, 4), cores.dtype)])[nova].astype(np.uint8))
    esq, cima, dir_, baixo = pronta.getbbox() or (folga, folga, folga + 1, folga + 1)
    return pronta.crop((esq, cima, dir_, baixo)), (folga - esq, folga - cima)


def espelhar(im, pega):
    return ImageOps.mirror(im), (im.width - 1 - pega[0], pega[1])


def _na_tela(tamanho, im, pega, ponto):
    tela = Image.new("RGBA", tamanho)
    tela.paste(im, (round(ponto[0] - pega[0]), round(ponto[1] - pega[1])))
    return np.asarray(tela)


def vestir(quadro, pecas):
    """(quadro vestido, camadas). `pecas`: dicionários com im, pega, ponto, atras e mao (a máscara da mão que fica por cima, ou None).

    Cada camada tem só o que se vê daquela peça: posta por cima do quadro sem peças, dá o quadro vestido.
    """
    corpo = np.asarray(quadro.convert("RGBA"))
    saida, dono = np.zeros_like(corpo), np.full(corpo.shape[:2], -1)
    postas = [_na_tela(quadro.size, p["im"], p["pega"], p["ponto"]) for p in pecas]

    def por(px, onde, n):
        saida[onde], dono[onde] = px[onde], n

    for n, p in enumerate(pecas):
        if p["atras"]:
            por(postas[n], postas[n][..., 3] > 127, n)
    por(corpo, corpo[..., 3] > 127, -1)
    for n, p in enumerate(pecas):
        if not p["atras"]:
            por(postas[n], postas[n][..., 3] > 127, n)
            if p["mao"] is not None:
                por(corpo, p["mao"], -1)
    camadas = [Image.fromarray(np.where((dono == n)[..., None], saida, 0).astype(np.uint8)) for n in range(len(pecas))]
    return Image.fromarray(saida), camadas
