"""O rastro claro que a arma deixa no golpe: uma lua crescente entre onde a ponta estava e onde ela chegou."""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG

CFG = CONFIG["rastro"]


def _mascaras(sprites):
    return np.stack([np.asarray(s)[..., 3] > 127 for s in sprites])


def _ombro(corpo):
    """De onde o braço gira: no meio do corpo, na altura do ombro."""
    y, x = np.nonzero(corpo)
    return np.median(x), y.min() + (y.max() - y.min()) * CFG["ombro"]


def _pontas(cheios, ombro, corpo):
    """A ponta da arma em cada quadro, como (ângulo, distância): o ponto mais longe do ombro fora do corpo.

    O ângulo cresce no sentido do golpe: 0 é para trás, 90 para cima, 180 para a frente e 270 para baixo. Capa e pernas, atrás e
    embaixo, ficam de fora. Embaixo só vale a arma esticada: um ponto mais perto é a barra da capa balançando.
    """
    perto = ndimage.binary_dilation(corpo, iterations=2)
    y, x = np.mgrid[:corpo.shape[0], :corpo.shape[1]]
    longe = np.hypot(x - ombro[0], y - ombro[1])
    angulo = np.degrees(np.arctan2(ombro[1] - y, x - ombro[0])) % 360
    soltos = cheios & ~perto & (angulo > CFG["angulos"][0]) & (angulo < CFG["angulos"][1])
    soltos &= (angulo < CFG["embaixo"]) | (longe >= CFG["esticada"] * (longe * soltos).max())
    pontas = []
    for solto in soltos:
        i = np.argmax(np.where(solto, longe, -1))
        pontas.append((float(angulo.flat[i]), float(longe.flat[i])) if solto.any() else None)
    return pontas


def _golpes(pontas):
    """Os quadros em que a arma desceu depressa ou se esticou, vinda de cima: {quadro: (de, até)}. Cada descida tem um rastro só, no fim.

    O último quadro só ganha rastro se for o único da descida, porque depois dele não há onde o rastro se desfazer.
    """
    achados, comeco, ultimo = {}, None, None
    for k in range(1, len(pontas)):
        antes, agora = pontas[k - 1], pontas[k]
        if not antes or not agora or agora[0] <= antes[0]:
            comeco = ultimo = None
            continue
        comeco = comeco or antes
        depressa = agora[0] - antes[0] >= CFG["giro_minimo"] or agora[1] - antes[1] >= CFG["estica"]
        vem_de_cima = comeco[0] <= CFG["sai_de"] and agora[0] >= CFG["chega_em"]
        if depressa and vem_de_cima and agora[0] - comeco[0] >= CFG["arco_minimo"]:
            if ultimo and k == len(pontas) - 1:
                break
            achados.pop(ultimo, None)
            achados[k], ultimo = (comeco, agora), k
    return achados


def _lua(formato, ombro, de, ate, sumindo):
    """Camada do rastro. Fina onde a arma estava, larga perto de onde ela está; sumindo=True deixa só pedaços da ponta de fora."""
    y, x = np.mgrid[:formato[0], :formato[1]]
    angulo = np.degrees(np.arctan2(ombro[1] - y, x - ombro[0])) % 360
    t = (angulo - de[0]) / (ate[0] - de[0])
    borda = de[1] + (ate[1] - de[1]) * np.clip(t, 0, 1)
    dentro = borda - np.hypot(x - ombro[0], y - ombro[1])  # quanto falta para a borda de fora
    grossura = CFG["grossura"] * ate[1] * np.sin(np.pi * np.clip(t, 0, 1) ** 0.7 * 0.8)
    if sumindo:
        lua, grossura = t > 0, np.zeros(formato)
        for i, f in CFG["pedacos"]:  # cada pedaço afina nas duas pontas
            grossura += CFG["grossura"] * ate[1] * 0.3 * np.sin(np.pi * np.clip((t - i) / (f - i), 0, 1))
    else:
        # fios que se soltam por dentro, para não parecer um recorte liso
        lua = (t > 0) & ((dentro < grossura * 0.75) | (np.floor(dentro / 2) % 2 == 0) & (t > 0.3))
    lua &= (t <= 1) & (dentro >= 0) & (dentro < grossura)
    camada = np.zeros((*formato, 4), np.uint8)
    parte = np.where(grossura > 0, dentro / np.maximum(grossura, 1e-6), 1)
    cores = CFG["cores"][1:] if sumindo else CFG["cores"]
    for k, cor in enumerate(cores):
        camada[lua & (parte >= k / len(cores))] = (*cor, 255)
    return Image.fromarray(camada)


def com_rastro(sprites, espelhado=False):
    """Os quadros do golpe com o rastro por trás do personagem. Se a arma quase não avança, ficam como estavam.

    espelhado=True é para quem golpeia para a direita da tela, como de costas.
    """
    if espelhado:
        return [s.transpose(Image.FLIP_LEFT_RIGHT) for s in com_rastro([s.transpose(Image.FLIP_LEFT_RIGHT) for s in sprites])]
    cheios = _mascaras(sprites)
    corpo = cheios.mean(0) >= 0.7
    ombro = _ombro(corpo)
    golpes = _golpes(_pontas(cheios, ombro, corpo))
    prontos = []
    for k, s in enumerate(sprites):
        fundo = Image.new("RGBA", s.size)
        if k in golpes:
            fundo = _lua(corpo.shape, ombro, *golpes[k], sumindo=False)
        elif k - 1 in golpes:
            fundo = _lua(corpo.shape, ombro, *golpes[k - 1], sumindo=True)
        prontos.append(Image.alpha_composite(fundo, s))
    return prontos
