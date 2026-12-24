"""O que o personagem segura, visto de costas: sai do desenho de frente, espelhado, e entra no boneco que o modelo segue."""
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["armas"]


def corpo(boneco):
    """Onde está o boneco cinza na tela."""
    return np.asarray(boneco.convert("L")) < CFG["fundo"]


def _altura(m):
    """Primeira e última linha da figura perto do meio da tela, onde só há corpo: um cajado mais alto que ele não conta."""
    meio, perto = m.shape[1] // 2, int(m.shape[1] * CFG["meio"])
    linhas = np.nonzero(m[:, meio - perto:meio + perto].any(1))[0]
    return (linhas[0], linhas[-1]) if len(linhas) else (0, m.shape[0])  # desenho sem figura no meio


def _encaixe(boneco, frente):
    """(escala, primeira linha do boneco, primeira linha do personagem) para um ficar do tamanho do outro."""
    (a0, a1), (b0, b1) = _altura(corpo(boneco)), _altura(recortar(frente)[1])
    return (b1 - b0) / (a1 - a0), a0, b0


def do_tamanho_de(boneco, frente):
    """O boneco na altura e no lugar em que o personagem saiu de frente, para as coisas na mão caírem no lugar."""
    escala, a0, b0 = _encaixe(boneco, frente)
    maior = boneco.convert("RGB").resize([round(n * escala) for n in boneco.size], Image.LANCZOS)
    tela = Image.new("RGB", boneco.size, "white")
    tela.paste(maior, ((tela.width - maior.width) // 2, round(b0 - a0 * escala)))
    return tela


def _perna_aberta(m, fora):
    """O que continua, sem falha, do corpo para fora em cada linha: nas linhas de baixo, é perna ou bota de quem pisa largo."""
    esquerda, direita = (np.nonzero(~fora)[0][i] for i in (0, -1))
    perna = np.zeros(m.shape, bool)
    perna[:, :esquerda] = np.logical_and.accumulate(m[:, :esquerda][:, ::-1], 1)[:, ::-1]
    perna[:, direita + 1:] = np.logical_and.accumulate(m[:, direita + 1:], 1)
    return perna


def seguradas(frente, quantas, pano=None):
    """Recorte do que está longe do corpo no desenho de `frente`, já do lado em que aparece de costas.

    `quantas`: valem as maiores entre as que vão além de manga e ombreira.
    `pano`: onde está a capa, que não conta como coisa na mão.
    """
    rgb, m = recortar(frente)
    topo, base = _altura(m)
    longe = np.abs(np.arange(m.shape[1]) - m.shape[1] / 2) / (base - topo)
    fora = m & (longe > CFG["do_corpo"])
    if pano is not None:
        fora &= ~pano
    embaixo = int(topo + CFG["pernas"]["abaixo_de"] * (base - topo))
    fora[embaixo:] &= ~(_perna_aberta(m[embaixo:], longe > CFG["do_corpo"]) & (longe < CFG["pernas"]["ate"]))
    miolo = ndimage.binary_opening(fora, iterations=CFG["fino"])  # contorno e fiapo de cabelo somem aqui
    fora = ndimage.binary_closing(miolo, iterations=CFG["fino"] * 2) & m | miolo
    em_pe = ndimage.binary_opening(fora, np.ones((CFG["em_pe"], 1)))  # perto do chão, cabo e lâmina são altos; retalho de capa, não
    fora[embaixo:] &= em_pe[embaixo:]
    partes, n = ndimage.label(fora)
    alcance = ndimage.maximum(np.broadcast_to(longe, m.shape), partes, range(1, n + 1)) if n else np.zeros(0)
    area = np.bincount(partes.ravel(), minlength=n + 1)[1:] * (alcance > CFG["alcance"])
    fica = np.isin(partes, [i + 1 for i in np.argsort(-area)[:quantas] if area[i]])
    return ImageOps.mirror(Image.fromarray(np.dstack([rgb, fica * 255]).astype(np.uint8), "RGBA"))


def atras_de_quem_vira(coisas):
    """Se, com ele virado para a esquerda, a única coisa na mão ficaria atrás do corpo. `coisas`: vistas de costas, ao contrário."""
    xs = np.nonzero(np.asarray(coisas)[..., 3])[1]
    return bool(len(xs)) and xs.mean() < coisas.width / 2


def ao_lado(boneco, coisas):
    """O boneco virado para a esquerda com o escudo no braço de perto, por cima do corpo, e a arma na mão da frente.

    Sem isso o modelo deixa o corpo de frente, para as duas coisas caberem onde estavam.
    """
    im, c = boneco.convert("RGB"), CFG["de_lado"]
    ys, xs = np.nonzero(corpo(im))
    altura, solta = np.ptp(ys), ImageOps.mirror(coisas)
    metade = solta.width // 2
    arma, escudo = solta.crop((0, 0, metade, solta.height)), solta.crop((metade, 0, solta.width, solta.height))
    for coisa, lugar, ponto in ((arma, xs.min() + c["arma"] * altura, 2), (escudo, xs.mean() + c["escudo"] * altura, 1)):
        caixa = coisa.getbbox()
        if caixa:  # `ponto`: a arma encosta na mão pela ponta de dentro; o escudo, pelo meio
            coisa = coisa.crop(caixa)
            im.paste(coisa, (round(lugar - coisa.width * ponto / 2), caixa[1]), coisa)
    return im


def por_atras(boneco, coisas):
    """O boneco com as coisas na mão atrás dele: de costas, o braço e a capa ficam na frente do escudo."""
    im = boneco.convert("RGB")
    im.paste(coisas, mask=Image.fromarray(_a_mostra(boneco, coisas).astype(np.uint8) * 255))
    return im


class Mao(NamedTuple):
    """A mão que segura a arma, vista de costas, na tela do desenho."""

    x: float
    y: float
    topo: float  # primeira linha da figura
    altura: float  # da figura toda, para medir o resto em partes dela
    eixo: tuple  # direção do cabo
    lado: int  # 1 se está à direita de quem olha, -1 à esquerda


def achar_mao(frente, coisas, ate_do_cabo=1):
    """A mão da arma, onde o cabo engrossa, na altura dos braços. None se não houver.

    `ate_do_cabo`: parte da arma, a partir do corpo, em que a mão pode estar; na espada, só o punho.
    """
    c = CFG["mao"]
    topo, base = _altura(recortar(frente)[1])
    altura, tem = base - topo, np.asarray(coisas)[..., 3] > 0
    meio_da_tela = tem.shape[1] // 2
    lado = 1 if tem[:, meio_da_tela:].any() else -1  # com arma e escudo, o escudo fica do outro lado
    ys, xs = np.nonzero(tem & _do_lado(tem.shape, lado))
    if not len(xs):
        return None
    meio = np.array([xs.mean(), ys.mean()])
    eixo = np.linalg.svd(np.cov(np.array([xs, ys])))[0][:, 0]
    longo = ((np.array([xs, ys]).T - meio) @ eixo).round().astype(int)
    grosso = np.bincount(longo - longo.min()).astype(float)
    grosso = ndimage.gaussian_filter1d(grosso, c["alisa"] * altura, mode="constant")
    pontos = meio + (np.arange(len(grosso)) + longo.min())[:, None] * eixo
    braco = (pontos[:, 1] > topo + c["entre"][0] * altura) & (pontos[:, 1] < topo + c["entre"][1] * altura)
    do_corpo = np.arange(len(grosso)) / len(grosso)
    if abs(pontos[0, 0] - meio_da_tela) > abs(pontos[-1, 0] - meio_da_tela):
        do_corpo = 1 - do_corpo
    braco &= do_corpo <= ate_do_cabo
    braco &= np.abs(pontos[:, 0] - meio_da_tela) < c["ate"] * altura
    if not braco.any():
        return None
    x, y = pontos[np.argmax(np.where(braco, grosso, -1))]
    if ate_do_cabo == 1:  # o punho da espada é curto demais para achar a reta dele
        x, y, eixo = _no_cabo(xs, ys, x, y, eixo, altura)
    return Mao(float(x), float(y), float(topo), float(altura), tuple(eixo), lado)


def _no_cabo(xs, ys, x, y, eixo, altura):
    """O ponto e a direção acertados pelo cabo: a reta perto dos dados que mais passa por dentro da arma. Manga e lâmina torta a desviam."""
    c, melhor = CFG["mao"], (-1, None)
    pula = max(1, len(xs) // c["amostra"])
    pontos = np.array([xs[::pula] - x, ys[::pula] - y]).T
    for grau in np.arange(-c["gira"], c["gira"] + 1):
        a = np.radians(grau)
        d = np.array([eixo[0] * np.cos(a) - eixo[1] * np.sin(a), eixo[0] * np.sin(a) + eixo[1] * np.cos(a)])
        lados = pontos @ (-d[1], d[0])
        for passo in np.linspace(-1, 1, 9) * c["desvia"] * altura:
            dentro = int((np.abs(lados - passo) < c["meio_cabo"] * altura / 2).sum())
            if dentro > melhor[0]:
                melhor = dentro, (x - d[1] * passo, y + d[0] * passo, d)
    return melhor[1]


def _do_lado(forma, lado):
    """A metade da tela em que a mão está."""
    colunas = np.arange(forma[1]) - forma[1] // 2
    return np.broadcast_to(colunas >= 0 if lado > 0 else colunas < 0, forma)


def so_a_arma(coisas, mao, cabo_liso=False):
    """As coisas sem o braço de frente que veio no recorte: manga e ombreira do lado do corpo e, no cabo liso, a pulseira do outro."""
    c, cor = CFG["mao"], np.asarray(coisas).copy()
    linhas, colunas = np.ogrid[:cor.shape[0], :cor.shape[1]]
    para_fora = (colunas - mao.x) * mao.lado
    longe_do_cabo = np.abs((colunas - mao.x) * mao.eixo[1] - (linhas - mao.y) * mao.eixo[0]) > c["meio_cabo"] * mao.altura
    braco = (para_fora < 0) & (linhas > mao.topo + c["ombro"] * mao.altura)
    if cabo_liso:
        braco = braco | ((para_fora >= 0) & (np.abs(linhas - mao.y) < c["pulseira"] * mao.altura))
    da_arma = _do_lado(cor.shape[:2], mao.lado)
    cor[braco & longe_do_cabo & da_arma, 3] = 0
    ao_longo = ((colunas - mao.x) * mao.eixo[0] + (linhas - mao.y) * mao.eixo[1]) / mao.altura
    tem = ao_longo[(cor[..., 3] > 0) & da_arma]
    if len(tem):
        curto = -1 if -tem.min() < tem.max() else 1
        if (tem * curto).max() < c["ponta"]["cabo_curto"]:  # depois da ponta de um cabo curto vem bolsa ou cinto; lança segue até o chão
            cor[(ao_longo * curto > c["ponta"]["ate"]) & da_arma, 3] = 0
            if cabo_liso:
                _continua_o_cabo(cor, mao, curto)
    partes, n = ndimage.label((cor[..., 3] > 0) & da_arma)
    if n:
        area = np.bincount(partes.ravel())[1:]
        cor[np.isin(partes, np.nonzero(area < c["retalho"] * area.max())[0] + 1), 3] = 0
    return Image.fromarray(cor)


def _continua_o_cabo(cor, mao, curto):
    """Faz o cabo aparecer do outro lado da mão, com o pedaço que está antes dela: no desenho de frente, a mão e a bolsa o escondem."""
    c, eixo = CFG["mao"], np.array(mao.eixo) * curto
    linhas, colunas = np.mgrid[:cor.shape[0], :cor.shape[1]]
    ao_longo = (colunas - mao.x) * eixo[0] + (linhas - mao.y) * eixo[1]
    de_lado = np.abs((colunas - mao.x) * eixo[1] - (linhas - mao.y) * eixo[0])
    ys, xs = np.nonzero((ao_longo > 0) & (ao_longo < c["ponta"]["continua"] * mao.altura) & (de_lado < c["meio_cabo"] * mao.altura))
    volta = 2 * ao_longo[ys, xs]
    cor[ys, xs] = cor[(ys - volta * eixo[1]).round().astype(int), (xs - volta * eixo[0]).round().astype(int)]


def afastar(coisas, mao):
    """(coisas, mão) com a arma longe do corpo: de costas o braço abre para o lado e o antebraço aparece. Não passa da beira da tela."""
    cor = np.asarray(coisas)
    da_arma = cor * _do_lado(cor.shape[:2], mao.lado)[..., None]
    xs = np.nonzero(da_arma[..., 3].any(0))[0]
    if not len(xs):
        return coisas, mao
    sobra = (cor.shape[1] - 1 - xs[-1] if mao.lado > 0 else xs[0]) - CFG["mao"]["beira"]
    falta = CFG["mao"]["longe"] * mao.altura - abs(mao.x - cor.shape[1] / 2)
    anda = mao.lado * int(max(0, min(sobra, falta)))
    parada = cor - da_arma
    movida = np.roll(da_arma, anda, 1)
    return Image.fromarray(np.where(movida[..., 3:] > 0, movida, parada)), mao._replace(x=mao.x + anda)


def sem_dedos(desenho, mao):
    """O desenho com a mão da arma lisa, da cor dela: vendo os dedos de frente, o modelo os repete nas costas."""
    rgb, m = recortar(desenho)
    linhas, colunas = np.ogrid[:m.shape[0], :m.shape[1]]
    onde = m & (np.hypot(colunas - mao.x, linhas - mao.y) < CFG["mao"]["raio"] * mao.altura)
    if not onde.any():
        return desenho
    saida = np.asarray(desenho.convert("RGB")).copy()
    saida[onde] = np.median(rgb[onde], 0)
    return Image.fromarray(saida)


def sem_a_arma(desenho, coisas, mao):
    """O desenho sem a arma e a mão que a segura: vendo as duas por cima do braço, o modelo as repete assim nas costas."""
    tem = (np.asarray(coisas)[..., 3] > 0) & _do_lado(coisas.size[::-1], mao.lado)
    perto = ndimage.binary_dilation(tem, iterations=CFG["fino"] * 2) & _do_lado(tem.shape, mao.lado)
    return Image.composite(Image.new("RGB", desenho.size, "white"), desenho.convert("RGB"), Image.fromarray(perto))


def no_boneco(boneco, frente, x, y):
    """O ponto (x, y) da tela no boneco antes de `do_tamanho_de`."""
    escala, a0, b0 = _encaixe(boneco, frente)
    return (x - boneco.width / 2) / escala + boneco.width / 2, (y - b0) / escala + a0


def _a_mostra(boneco, coisas):
    return (np.asarray(coisas)[..., 3] > 0) & ~corpo(boneco)


def aparecem(desenho, boneco, coisas):
    """De 0 a 1, quanto do que o boneco não cobre foi mesmo desenhado no lugar. Entre a arma e o escudo, vale o pior."""
    onde, m = _a_mostra(boneco, coisas), recortar(desenho)[1]
    partes = [onde & _do_lado(onde.shape, lado) for lado in (-1, 1)]
    return min([float(m[p].mean()) for p in partes if p.sum() > CFG["solto"]], default=1.0)


def sem_sobra(desenho, guia, ate=None):
    """De 0 a 1: perde pontos o desenho com um pedaço grande longe do guia, como outra arma ou a capa voando.

    `ate`: olhar só as colunas antes dessa. De lado, na frente do corpo só deve haver a arma.
    """
    c, m = CFG["sobra"], recortar(desenho)[1].copy()
    if ate is not None:
        m[:, ate:] = False
    fora = ndimage.binary_opening(m & ~ndimage.binary_dilation(corpo(guia), iterations=c["folga"]), iterations=CFG["fino"])
    partes, n = ndimage.label(fora)
    return 1 - float(np.bincount(partes.ravel())[1:].max() / recortar(desenho)[1].sum()) if n else 1.0


def braco_solto(desenho, boneco, guia, arma, lado):
    """De 0 a 1, quanto do vão entre o braço e a arma ficou vazio. Cheio, é um segundo escudo atrás do braço.

    `boneco`: sem nada na mão. `guia`: com as coisas no lugar. `arma`: recorte só dela.
    """
    metade = _do_lado(corpo(guia).shape, lado)
    do_corpo = corpo(boneco) & metade
    da_arma = (np.asarray(arma)[..., 3] > 0) & metade & ~do_corpo
    dentro, fora = (do_corpo, da_arma) if lado > 0 else (do_corpo[:, ::-1], da_arma[:, ::-1])
    vao = np.logical_or.accumulate(dentro, 1) & np.logical_or.accumulate(fora[:, ::-1], 1)[:, ::-1]
    vao = (vao if lado > 0 else vao[:, ::-1]) & ~ndimage.binary_dilation(corpo(guia), iterations=CFG["vao"]["folga"])
    return 1 - float(recortar(desenho)[1][vao].mean()) if vao.sum() > CFG["solto"] else 1.0


def so_o_escudo(desenho, guia, lado):
    """De 0 a 1: perde pontos o desenho com outro cabo saindo do lado do escudo, o contrário de `lado`. Só da cintura para cima."""
    c, m = CFG["cabo_extra"], recortar(desenho)[1]
    topo, base = _altura(m)
    fora = m & _do_lado(m.shape, -lado) & ~ndimage.binary_dilation(corpo(guia), iterations=c["folga"])
    fora[int(topo + c["ate"] * (base - topo)):] = False
    partes, n = ndimage.label(ndimage.binary_opening(fora, iterations=c["fino"]))
    return 1 - float(np.bincount(partes.ravel())[1:].max() / m.sum()) if n else 1.0


def _repetidas(desenho, boneco, coisas):
    """Onde uma arma aparece também do lado em que estava de frente, e só ali: fora do corpo e longe da arma certa."""
    certas = np.asarray(coisas)[..., 3] > 0
    fica = ndimage.binary_dilation(certas | corpo(boneco), iterations=CFG["folga_das_certas"])
    m, apaga = recortar(desenho)[1], np.zeros(certas.shape, bool)
    lugares, n = ndimage.label(certas[:, ::-1])
    for i in range(1, n + 1):
        lugar = lugares == i
        vazio = lugar & ~fica
        if vazio.any() and m[vazio].mean() > CFG["repetida"]:
            apaga |= ndimage.binary_dilation(lugar, iterations=CFG["folga"]) & ~fica
    return apaga


def uma_de_cada(desenho, boneco, coisas):
    """1 se nenhuma arma se repete, 0 se alguma se repete."""
    return float(not _repetidas(desenho, boneco, coisas).any())


def sem_repetidas(desenho, boneco, coisas):
    """Apaga a arma repetida. Perto da certa pode ficar um resto: melhor é o desenho que já sai sem ela."""
    apaga, m = _repetidas(desenho, boneco, coisas), recortar(desenho)[1]
    if not apaga.any() or aparecem(desenho, boneco, coisas) < CFG["minimo"]:  # trocadas de lado, a "repetida" é a única
        return desenho
    partes, _ = ndimage.label(m & ~apaga)
    rgb = np.asarray(desenho.convert("RGB")).copy()
    rgb[apaga | (m & (np.bincount(partes.ravel()) < CFG["solto"])[partes])] = 255
    return Image.fromarray(rgb)
