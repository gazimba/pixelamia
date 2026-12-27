"""Punhos de quem está de mãos livres.

De frente e de costas o modelo desenha a palma ou dedos embolados, mesmo com o punho certo no boneco. Por isso a mão dele sai e entra
um punho pronto, visto pelo dorso, na cor e no tamanho da mão que estava ali. Ele é encaixado por trás da manga.
"""
from functools import lru_cache

import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["maos"]


@lru_cache(maxsize=1)
def _punho():
    with Image.open(manequim.GUIAS / "punho.png") as im:
        return im.convert("LA")


def _na_cor(rgb, cor):
    """Onde está o tom da mão, sem ligar para a sombra."""
    lab = para_lab(rgb)
    return (np.hypot(*(lab - cor)[..., 1:].transpose(2, 0, 1)) < CFG["mesmo_tom"]) & (lab[..., 0] > CFG["traco"])


def _achar(rgb, figura, direcao, lado):
    """A mão que o modelo desenhou deste lado (0 esquerda, 1 direita da imagem): a máscara dela, ou None."""
    y0, y1, x0, x1 = manequim.janela_da_mao(direcao, lado, CFG["folga"])
    perto = np.s_[y0:y1, x0:x1]
    cor = manequim.cor_que_mais_aparece(rgb[manequim.onde_fica_a_mao(direcao, lado) & figura])
    if cor is None:
        return None
    na_cor = np.zeros_like(figura)
    na_cor[perto] = _na_cor(rgb[perto], cor) & figura[perto]
    # os riscos entre os dedos não separam a mão em pedaços
    juntas, quantas = ndimage.label(ndimage.binary_closing(na_cor, iterations=CFG["risco"]))
    if not quantas:
        return None
    maior = juntas == 1 + int(np.argmax(ndimage.sum(na_cor, juntas, range(1, quantas + 1))))
    maior = ndimage.binary_fill_holes(maior)
    menor, maximo = CFG["tamanho"]  # em relação à mão do boneco: fora disso, o que se achou não é uma mão
    return maior if menor < maior.sum() / manequim.onde_fica_a_mao(direcao, lado).sum() < maximo else None


def _beiras(mascara):
    """Primeira e última coluna cheias de cada linha, sem os degraus do recorte.

    Onde a mão está vazia ou meio escondida pela manga, vale a linha inteira mais próxima.
    """
    linhas, quantas = np.arange(len(mascara)), mascara.sum(1)
    cheias = np.nonzero(quantas > CFG["linha_inteira"] * np.median(quantas[quantas > 0]))[0]
    primeira, ultima = mascara.argmax(1), mascara.shape[1] - mascara[:, ::-1].argmax(1)
    return [ndimage.gaussian_filter1d(np.interp(linhas, cheias, b[cheias].astype(float)), CFG["liso"]) for b in (primeira, ultima)]


def _emendar(peca, velha):
    """Afina ou alarga o pulso do punho, linha por linha, até a largura que o braço tinha ali. `velha`: a mão antiga na mesma caixa."""
    ate, saida, x = round(len(peca) * CFG["emenda"]), peca.copy(), np.arange(peca.shape[1])
    if not velha.any():
        return peca
    braco, pulso = _beiras(velha), _beiras(peca[..., 1] > 128)
    for y in range(ate):
        quanto = 0.5 + 0.5 * np.cos(np.pi * y / ate)  # 1 em cima, 0 onde o punho já é só ele
        e, d = (b[y] * quanto + p[y] * (1 - quanto) for b, p in zip(braco, pulso))
        de_onde = pulso[0][y] + (x + 0.5 - e) / max(d - e, 1) * (pulso[1][y] - pulso[0][y]) - 0.5
        saida[y, :, 0] = np.interp(de_onde, x, peca[y, :, 0])
        saida[y, :, 1] = np.clip(np.minimum(x + 1 - e, d - x), 0, 1) * 255
    return saida


def _pintar(peca, tom, traco):
    """O punho desta cor, com o contorno da mesma grossura do desenho: as cores, o quanto cada ponto cobre e onde é contorno."""
    miolo = np.pad(peca[..., 1] > 128, ((1, 0), (0, 0)), mode="edge")  # em cima não há contorno: o braço continua
    perto = ndimage.distance_transform_edt(~miolo)[1:]
    borda = np.clip(perto, 0, 1)[..., None]
    luz = (peca[..., :1] / CFG["claro_do_punho"]) ** CFG["contraste"]
    cores = np.clip(tom * luz, 0, 255) * (1 - borda) + traco * borda
    return cores, np.clip(CFG["contorno"] + 0.5 - perto, 0, 1)[..., None], borda


def _encaixar(rgb, figura, mao, lado, tom):
    """Apaga a mão e põe o punho no lugar, com a mesma largura e o mesmo ponto mais baixo."""
    borda, punho = CFG["contorno"], _punho()
    ys, xs = np.nonzero(mao)
    largura = np.ptp(xs) + 1
    dentro = punho.resize((largura, round(punho.height * largura / punho.width)), Image.LANCZOS)
    if lado == 0:
        dentro = dentro.transpose(Image.FLIP_LEFT_RIGHT)
    peca = np.pad(np.asarray(dentro).astype(float), ((0, borda), (borda, borda), (0, 0)))
    topo, esquerda = ys.max() + borda + 1 - len(peca), xs.min() - borda
    onde = np.s_[topo:topo + peca.shape[0], esquerda:esquerda + peca.shape[1]]
    beira = ndimage.binary_dilation(mao, iterations=borda) & ~mao & figura
    cores, cheio, contorno = _pintar(_emendar(peca, mao[onde]), tom, np.percentile(rgb[beira], 20, axis=0))
    velha = ndimage.binary_dilation(mao, iterations=CFG["apagar"]) & ~_manga(mao)
    velha[:topo] = False
    livre = (velha | mao | ~figura)[onde]
    livre[round(len(peca) * CFG["emenda"]):] = True
    # no alto a cor do punho nasce aos poucos da cor do braço; o contorno já começa inteiro
    nasce = np.clip(np.arange(len(peca)) / CFG["nasce"], 0, 1)[:, None, None]
    cheio = cheio * livre[..., None]
    novo = rgb.copy()
    novo[velha] = 255
    novo[onde] = np.where(mao[onde][..., None], rgb[onde], novo[onde]) * (1 - cheio * np.maximum(nasce, contorno)) \
        + cores * cheio * np.maximum(nasce, contorno)
    fora = mao[onde] & (cheio[..., 0] == 0) & livre
    novo[onde][fora] = 255
    return novo


def _manga(mao):
    """Tudo o que está acima da barra da manga, que fica por cima do punho. A barra é a reta que melhor passa pelo alto da mão."""
    alto = np.where(mao.any(0), mao.argmax(0), len(mao))
    pulso = np.nonzero(alto <= alto.min() + CFG["barra"])[0]
    pontas = len(pulso) // 5  # nas pontas a mão já está fazendo a curva
    meio = pulso[pontas:len(pulso) - pontas]
    inclina, comeco = np.polyfit(meio, alto[meio], 1) if len(meio) > 8 else (0, alto.min())
    barra = np.arange(mao.shape[1]) * inclina + comeco
    return np.arange(len(mao))[:, None] < np.where(alto < len(mao), np.minimum(barra, alto), barra)


def _tom(rgb, maos):
    """A cor das duas mãos, sem as dobras."""
    pontos = rgb[np.any(maos, axis=0)]
    luz = pontos.mean(-1)
    return np.median(pontos[luz > np.percentile(luz, CFG["claridade"])], 0)


def fechar(desenho, direcao):
    """O desenho com os dois punhos trocados. De lado a mão já sai certa."""
    if direcao not in CFG["direcoes"]:
        return desenho
    rgb, figura = recortar(desenho)
    maos = {lado: mao for lado in (0, 1) if (mao := _achar(rgb, figura, direcao, lado)) is not None}
    if not maos:
        return desenho
    novo = rgb.astype(float)
    tom = _tom(novo, list(maos.values()))
    for lado, mao in maos.items():
        novo = _encaixar(novo, figura, mao, lado, tom)
    return Image.fromarray(novo.round().astype(np.uint8))
