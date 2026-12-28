"""Mãos de quem está de mãos livres.

Num braço solto a palma olha para a coxa: de frente se vê o polegar e de costas o lado do dedo mínimo. De frente e de lado o modelo acerta,
com o boneco de mão relaxada. De costas ele repete a mão de frente. Por isso ela sai e entra uma pronta, na cor e no tamanho da que
estava ali, encaixada por trás da manga.

O relógio também é uma peça pronta: pedido ao modelo, ele aparece nos dois pulsos ou troca de braço de uma vista para a outra.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["maos"]


@lru_cache
def _punho(direcao):
    """A mão da direita da imagem: a claridade de cada ponto e onde ela está."""
    with Image.open(manequim.GUIAS / f"punho-{direcao}.png") as im:
        return im.convert("LA")


@lru_cache(maxsize=1)
def _relogio(peca):
    with Image.open(manequim.GUIAS / f"{peca}.png") as im:
        return im.convert("RGBA")


def _na_cor(rgb, cor):
    """Onde está o tom da mão, com a sombra dela. O marrom e o verde-oliva têm o matiz de uma pele clara, mas são bem mais escuros."""
    lab, menor_luz = para_lab(rgb), max(CFG["traco"], cor[0] * CFG["mesma_luz"])
    return (np.hypot(*(lab - cor)[..., 1:].transpose(2, 0, 1)) < CFG["mesmo_tom"]) & (lab[..., 0] > menor_luz)


def _sem_o_friso(na_cor, altura):
    """Tira o friso da manga, que às vezes é da cor da pele: um pedaço baixinho, acima da mão."""
    pedacos, quantos = ndimage.label(na_cor)
    if quantos < 2:
        return na_cor
    maior = int(np.argmax(ndimage.sum(na_cor, pedacos, range(1, quantos + 1))))
    onde = ndimage.find_objects(pedacos)
    meio = (onde[maior][0].start + onde[maior][0].stop) / 2
    frisos = [i for i, (linhas, _) in enumerate(onde, 1) if linhas.stop < meio and linhas.stop - linhas.start < altura * CFG["friso"]]
    return na_cor & ~np.isin(pedacos, frisos)


def _achar(rgb, figura, direcao, lado):
    """A mão que o modelo desenhou deste lado (0 esquerda, 1 direita da imagem): a máscara dela, ou None."""
    y0, y1, x0, x1 = manequim.janela_da_mao(direcao, lado, CFG["folga"])
    perto, no_boneco = np.s_[y0:y1, x0:x1], manequim.onde_fica_a_mao(direcao, lado)
    cor = manequim.cor_que_mais_aparece(rgb[no_boneco & figura])
    if cor is None:
        return None
    altura = np.ptp(np.nonzero(no_boneco)[0])
    na_cor = _sem_o_friso(_na_cor(rgb[perto], cor) & figura[perto], altura)
    # os riscos entre os dedos não separam a mão em pedaços
    juntas, quantas = ndimage.label(ndimage.binary_closing(np.pad(na_cor, CFG["risco"]), iterations=CFG["risco"]))
    if not quantas:
        return None
    juntas = juntas[(np.s_[CFG["risco"]:-CFG["risco"]],) * 2]
    mao = juntas == 1 + int(np.argmax(ndimage.sum(na_cor, juntas, range(1, quantas + 1))))
    # a luz e a sombra da pele fogem da cor, mas ficam dentro do mesmo traço
    claro = figura[perto] & (para_lab(rgb[perto])[..., 0] > CFG["traco"])
    toda = ndimage.binary_propagation(mao, mask=claro | mao)
    mao = ndimage.binary_fill_holes(toda if toda.sum() < mao.sum() * CFG["dentro_do_traco"] else mao)
    menor, maximo = CFG["tamanho"]  # em relação à mão do boneco: fora disso, o que se achou não é uma mão
    if not menor < mao.sum() / no_boneco.sum() < maximo:
        return None
    inteira = np.zeros_like(figura)
    inteira[perto] = mao
    return inteira


def _beiras(mascara):
    """Primeira e última coluna cheias de cada linha, sem os degraus do recorte.

    Onde a mão está meio escondida pela manga, as beiras seguem na mesma inclinação. Embaixo dela, vale a última linha inteira.
    """
    linhas, quantas = np.arange(len(mascara)), mascara.sum(1)
    cheias = np.nonzero(quantas > CFG["linha_inteira"] * np.median(quantas[quantas > 0]))[0]
    primeira, ultima = mascara.argmax(1), mascara.shape[1] - mascara[:, ::-1].argmax(1)
    suave = CFG["liso"] * CFG["ampliar"]
    escondidas, comeco = linhas[:cheias[0]], cheias[:suave * 2]
    beiras = []
    for beira in (primeira, ultima):
        inteira = np.interp(linhas, cheias, beira[cheias].astype(float))
        inclina = np.polyfit(comeco, beira[comeco], 1)[0] if len(comeco) > 2 else 0
        inteira[escondidas] += inclina * (escondidas - cheias[0])
        beiras.append(ndimage.gaussian_filter1d(inteira, suave))
    return beiras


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
    return cores, np.clip(CFG["contorno"] * CFG["ampliar"] + 0.5 - perto, 0, 1)[..., None], borda


def _ampliar(mascara, vezes):
    return mascara.repeat(vezes, 0).repeat(vezes, 1)


def _reduzir(camada, vezes):
    alto, largo = (n // vezes for n in camada.shape[:2])
    return camada.reshape(alto, vezes, largo, vezes, -1).mean((1, 3))


def _punho_pronto(punho, mao_na_caixa, comeco, tom, traco, lado):
    """As camadas de `_pintar` do tamanho da caixa, com a peça na coluna `comeco`.

    São feitas maiores, um pouco amaciadas e reduzidas, para o traço sair como o do resto do desenho.
    """
    vezes, macio = CFG["ampliar"], (CFG["ampliar"] * CFG["macio"],) * 2 + (0,)
    peca = np.zeros([n * vezes for n in mao_na_caixa.shape] + [2])
    altura, largura = (n * vezes for n in _medida(punho, len(mao_na_caixa) - CFG["contorno"]))
    dentro = punho.resize((largura, altura), Image.LANCZOS)
    if lado == 0:
        dentro = dentro.transpose(Image.FLIP_LEFT_RIGHT)
    peca[:altura, comeco * vezes:comeco * vezes + largura] = np.asarray(dentro)
    return [_reduzir(ndimage.gaussian_filter(c, macio), vezes) for c in _pintar(_emendar(peca, _ampliar(mao_na_caixa, vezes)), tom, traco)]


def _medida(punho, altura):
    return altura, round(altura * punho.width / punho.height)


def _encaixar(rgb, figura, mao, punho, lado, tom):
    """Apaga a mão e põe a pronta no lugar, com o pulso e o ponto mais baixo onde estavam."""
    borda, folga = CFG["contorno"], CFG["contorno"] + CFG["apagar"]
    ys, xs = np.nonzero(mao)
    altura, largura = _medida(punho, round(np.ptp(ys) * CFG["altura"]))
    topo = ys.max() + 1 - altura
    pulso = round(np.mean([b[0] for b in _beiras(mao[ys.min():ys.max() + 1])]))
    meio = np.nonzero(np.asarray(punho)[0, :, 1] > 128)[0].mean() / punho.width
    comeco = pulso - round(largura * (meio if lado else 1 - meio))
    esquerda = min(xs.min(), comeco) - folga
    onde = np.s_[topo:topo + altura + borda, esquerda:max(xs.max() + 1, comeco + largura) + folga]
    beira = ndimage.binary_dilation(mao, iterations=borda) & ~mao & figura
    traco = np.percentile(rgb[beira], 20, axis=0)
    cores, cheio, contorno = _punho_pronto(punho, mao[onde], comeco - esquerda, tom, traco, lado)
    manga = _manga(mao) & ~mao
    velha = ndimage.binary_dilation(mao, iterations=CFG["apagar"]) & ~manga
    velha[:topo] = False
    livre = ((velha | mao | ~figura) & ~manga)[onde]
    livre[round(altura * CFG["emenda"]):] = True
    # por cima da mão antiga a cor da nova nasce aos poucos da cor do braço; o contorno já começa inteiro
    nasce = np.where(mao[onde], np.clip(np.arange(len(livre)) / CFG["nasce"], 0, 1)[:, None], 1)[..., None]
    cheio = cheio * livre[..., None]
    novo = rgb.copy()
    novo[velha] = 255
    braco = (nasce < 1) & (cheio > 0)
    quanto = cheio * np.maximum(nasce, contorno)
    novo[onde] = np.where(braco, rgb[onde], novo[onde]) * (1 - quanto) + cores * quanto
    return novo


def _manga(mao):
    """Tudo o que está acima da barra da manga, que fica por cima do punho. A barra é a curva que melhor passa pelo alto da mão."""
    alto = np.where(mao.any(0), mao.argmax(0), len(mao))
    pulso = np.nonzero(alto <= alto.min() + CFG["barra"])[0]
    pontas = len(pulso) // 5  # nas pontas a mão já está fazendo a curva
    meio = pulso[pontas:len(pulso) - pontas]
    curva = np.polyfit(meio - pulso.mean(), alto[meio], 2) if len(meio) > 8 else [alto.min()]
    barra = np.polyval(curva, np.arange(mao.shape[1]) - pulso.mean())
    return np.arange(len(mao))[:, None] < np.where(alto < len(mao), np.minimum(barra, alto), barra)


def _tom(rgb, maos):
    """A cor das duas mãos, sem as dobras."""
    pontos = rgb[np.any(maos, axis=0)]
    luz = pontos.mean(-1)
    return np.median(pontos[luz > np.percentile(luz, CFG["claridade"])], 0)


def _por_relogio(imagem, mao, direcao, lado):
    """O relógio em volta do pulso, onde a mão começa, um pouco mais largo que o braço.

    Com a palma na coxa a tela olha para fora do corpo: só de lado ela aparece inteira. De frente e de costas é a beirada, no lado de fora.
    """
    ajuste = CFG["relogio"]
    comeco = int(np.nonzero(mao.any(1))[0][0]) + round(np.ptp(np.nonzero(mao)[0]) * ajuste["abaixo"])
    e, d = (b[comeco] for b in _beiras(mao[: np.nonzero(mao.any(1))[0][-1] + 1]))
    de_perfil = direcao in ajuste["perfil"]["direcoes"]
    peca = _relogio("relogio-perfil" if de_perfil else "relogio")
    largura = round((d - e) * (ajuste["perfil"]["largura"] if de_perfil else ajuste["largura"]))
    peca = peca.resize((largura, round(peca.height * largura / peca.width)), Image.LANCZOS)
    x = (e + d - largura) / 2
    if de_perfil:  # a pulseira cobre o pulso e a caixa passa da beira de fora
        por_dentro = (d - e) * ajuste["perfil"]["por_dentro"]
        x = e - por_dentro if lado else d + por_dentro - largura
        peca = peca if lado else ImageOps.mirror(peca)
    imagem.paste(peca, (round(x), comeco - peca.height // 2), peca)
    return imagem


def _maos(rgb, figura, direcao):
    achadas = {lado: _achar(rgb, figura, direcao, lado) for lado in (0, 1)}
    return {lado: mao for lado, mao in achadas.items() if mao is not None}


def cor(frente):
    """A cor da mão ou da luva no desenho de frente, para as outras vistas saírem iguais. None se não houver mão à vista."""
    rgb, figura = recortar(frente)
    maos = _maos(rgb, figura, manequim.FRENTE)
    return _tom(rgb.astype(float), list(maos.values())) if maos else None


def _sem_vao_claro(rgb, figura, mao, tom):
    """O vão entre os dedos com a cor do fundo vira sombra: recortado, ele seria um ponto branco no meio da mão."""
    c = CFG["vao"]
    inteira = ndimage.binary_fill_holes(ndimage.binary_closing(mao, iterations=c["fecha"]))
    vao = ndimage.binary_opening(inteira & figura & (rgb.min(-1) > c["claro"]), iterations=2)  # um brilho na unha é menor que isso
    if vao.any():
        beira = ndimage.binary_dilation(vao, iterations=4) & (rgb.min(-1) > c["beira"])
        rgb = np.where((vao | beira)[..., None], tom * c["sombra"], rgb)
    return rgb


def fechar(desenho, direcao, relogio=False, tom=None):
    """O desenho com as mãos certas e, se ele usa, o relógio no pulso.

    `tom`: a cor da mão, se já existe uma vista pronta; senão, vale a que o modelo pintou.
    """
    rgb, figura = recortar(desenho)
    maos = _maos(rgb, figura, direcao)
    if not maos:
        return desenho
    do_relogio = CFG["relogio"]["lado"][direcao]
    novo = rgb.astype(float)
    for mao in maos.values():
        novo = _sem_vao_claro(novo, figura, mao, _tom(novo, [mao]))
    if direcao in CFG["direcoes"]:
        tom = _tom(novo, list(maos.values())) if tom is None else tom
        for lado, mao in maos.items():
            novo = _encaixar(novo, figura, mao, _punho(direcao), lado, tom)
    pronto = Image.fromarray(novo.round().astype(np.uint8))
    return _por_relogio(pronto, maos[do_relogio], direcao, do_relogio) if relogio and do_relogio in maos else pronto
