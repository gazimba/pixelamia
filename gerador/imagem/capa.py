"""Capa vista de costas: veste o boneco cinza e confere se o desenho saiu com uma peça só."""
import numpy as np
from PIL import Image, ImageDraw

from ..configuracao import CONFIG
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["capa"]


def cor_na_frente(desenho):
    """Cor da capa no desenho de frente, onde ela aparece dos dois lados das pernas."""
    rgb, m = recortar(desenho)
    c, linhas = CFG["cor_da_frente"], np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    perto, longe = (int(x * np.ptp(np.nonzero(m.any(0))[0])) for x in c["beirada"])  # o começo é o contorno
    pontos = []
    for y in range(int(topo + c["faixa"][0] * altura), int(topo + c["faixa"][1] * altura), 2):
        xs = np.nonzero(m[y])[0]
        if len(xs) > 2 * longe:
            pontos += [rgb[y, xs[0] + perto:xs[0] + longe], rgb[y, xs[-1] - longe:xs[-1] - perto]]
    if not pontos:
        return None
    pontos = np.concatenate(pontos)
    lab = para_lab(pontos)
    claros = lab[:, 0] > min(c["escuro"], np.quantile(lab[:, 0], 0.7))  # o forro, por dentro, é mais escuro
    pontos, lab = pontos[claros], lab[claros]
    meio = np.median(lab, 0)
    iguais = np.hypot(lab[:, 1] - meio[1], lab[:, 2] - meio[2]) < CFG["tinta"]
    return tuple(int(v) for v in np.median(pontos[iguais] if iguais.any() else pontos, 0))


def sem_abas(frente):
    """O desenho de frente sem as pontas da capa que aparecem dos lados das pernas.

    É ele que mostra ao modelo quem desenhar de costas: vendo as pontas, ele as repete atrás da capa que está na frente.
    """
    rgb, m = recortar(frente)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    tronco = np.nonzero(m[topo:int(topo + 0.3 * altura)].any(0))[0]
    meio = (tronco[0] + tronco[-1]) / 2
    saida = np.asarray(frente.convert("RGB")).copy()
    for comeco, fim, metade in CFG["abas"]:
        faixa = saida[int(topo + comeco * altura):int(topo + fim * altura)]
        faixa[:, :int(max(0, meio - metade * altura))] = 255
        faixa[:, int(meio + metade * altura):] = 255
    return Image.fromarray(saida)


def _largura_na_frente(desenho):
    """Metade da largura da barra da capa no desenho de frente, em relação à altura do personagem."""
    m = recortar(desenho)[1]
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    a, b = (int(topo + x * altura) for x in CFG["barra"])
    xs = np.nonzero(m[a:b].any(0))[0]
    return np.ptp(xs) / 2 / altura if len(xs) else 0


def vestir(boneco, frente=None):
    """O boneco de costas com uma capa inteira por cima, dos ombros às canelas.

    Com o desenho de `frente`, ela tem a cor de lá e cobre toda a largura que aparece lá. Se fosse mais estreita, o modelo
    desenharia a sobra como outra capa, atrás do corpo.
    """
    ys, xs = np.nonzero(np.asarray(boneco.convert("L")) < 235)
    meio, metade = (xs.min() + xs.max()) / 2, np.ptp(xs) / 2
    cor = cor_na_frente(frente) if frente else None
    abre = max(1, _largura_na_frente(frente) * np.ptp(ys) / (metade * CFG["contorno"][3][0])) if frente else 1
    im = boneco.convert("RGB")
    pontos = [(meio + x * metade * (abre if y > CFG["barra"][0] else 1), ys.min() + y * np.ptp(ys)) for x, y in CFG["contorno"]]
    ImageDraw.Draw(im).polygon(pontos, fill=cor or (150, 150, 158), outline=(70, 70, 78), width=6)
    return im


def inteira(desenho):
    """De 0 a 1, quanto da figura, entre a cintura e as canelas, tem a tinta da capa. Pano sobrando atrás ou perna à mostra abaixam."""
    rgb, m = recortar(desenho)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    faixa = np.s_[int(topo + CFG["faixa"][0] * altura):int(topo + CFG["faixa"][1] * altura):4, ::4]
    m, lab = m[faixa], para_lab(rgb[faixa].reshape(-1, 3)).reshape(*m[faixa].shape, 3)
    xs = np.nonzero(m.any(0))[0]
    meio, perto = (xs[0] + xs[-1]) // 2, max(2, np.ptp(xs) // 10)
    miolo = np.s_[:, meio - perto:meio + perto]
    cor = np.median(lab[miolo][m[miolo]], 0)
    igual = (np.hypot(lab[..., 1] - cor[1], lab[..., 2] - cor[2]) < CFG["tinta"]) & (np.abs(lab[..., 0] - cor[0]) < CFG["claridade"])
    return float(((igual & m).sum(1) / np.maximum(1, m.sum(1))).mean())
