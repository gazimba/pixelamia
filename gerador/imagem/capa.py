"""Capa vista de costas: veste o boneco cinza e confere se o desenho saiu com uma peça só."""
import numpy as np
from PIL import Image
from scipy import ndimage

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


def _pregas(u, t):
    """Quanto cada ponto da capa clareia ou escurece. `u`: de -1 a 1 na largura; `t`: de 0, nos ombros, a 1, na barra."""
    luz = np.zeros(u.shape)
    for em_cima, embaixo, comeco, largura, tom in CFG["pregas"]:
        desce = np.clip((t - comeco) / (1 - comeco), 0, 1)
        centro = em_cima + (embaixo - em_cima) * desce ** 1.5  # cai reta e abre perto da barra
        luz[(t >= comeco) & (np.abs(u - centro) < largura * (0.25 + 0.75 * desce))] = tom
    for fundura, meia, tom in CFG["caimento"]:  # o pano cede entre os ombros, em curvas
        curva = fundura * (1 - (u / meia) ** 2)
        luz[(np.abs(u) < meia) & (np.abs(t - curva) < CFG["traco_do_caimento"] * (1 - np.abs(u) / meia))] = tom
    return luz


def _pano(altura, meia, cor):
    """A capa sozinha: cor e recorte de um pano preso nos ombros, com pregas e barra ondulada. `meia`: metade da largura da barra."""
    alto = int(altura * (1 + CFG["onda"]["altura"] * 2))
    y, x = np.mgrid[:alto, -int(meia * 1.05):int(meia * 1.05) + 1]
    t = y / altura
    lado = np.interp(t, *np.transpose(CFG["lateral"])) * meia
    u = x / lado
    onda = CFG["onda"]
    barra = 1 + onda["altura"] * (np.sin(u * onda["voltas"] * np.pi + onda["comeco"]) + onda["pontas"] * np.abs(u) ** 3)
    dentro = (np.abs(u) <= 1) & (t <= barra) & (t >= CFG["gola"] * (np.abs(u) ** 2))
    luz = _pregas(u, t / barra)[..., None]
    rgb = np.clip(np.array(cor) * (1 + np.minimum(luz, 0)) + np.maximum(luz, 0) * 255, 0, 255)
    rgb[dentro & ~ndimage.binary_erosion(dentro, iterations=CFG["contorno"])] = np.array(cor) * 0.3
    return Image.fromarray(np.dstack([rgb, dentro * 255]).astype(np.uint8), "RGBA")


def vestir(boneco, frente=None):
    """O boneco de costas com uma capa inteira por cima, dos ombros às canelas.

    Com o desenho de `frente`, ela tem a cor de lá e cobre toda a largura que aparece lá. Se fosse mais estreita, o modelo
    desenharia a sobra como outra capa, atrás do corpo.
    """
    ys, xs = np.nonzero(np.asarray(boneco.convert("L")) < 235)
    corpo, (ombros, barra) = np.ptp(ys), CFG["altura"]
    cor = cor_na_frente(frente) if frente else None
    meia = max(np.ptp(xs) / 2 * CFG["abertura"], _largura_na_frente(frente) * corpo if frente else 0)
    pano = _pano((barra - ombros) * corpo, meia, cor or CFG["cinza"])
    im = boneco.convert("RGB")
    im.paste(pano, (round((xs.min() + xs.max() - pano.width) / 2), int(ys.min() + ombros * corpo)), pano)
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
