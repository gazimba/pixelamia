"""Encaixa a arma e o escudo, desenhados sozinhos, no corpo visto de costas.

De costas o braço e a mão ficam entre quem olha e a arma. Por isso ela entra por trás do desenho do corpo: o punho cobre o cabo,
e nunca aparecem os dedos da frente. A espada, ao lado do corpo, vai na frente dele e fica em volta da mão: o cabo atravessa o punho
por trás dos dedos, com a ponta aparecendo do lado de dentro, e a guarda e a lâmina passam pela frente (ver punho.py).
As medidas saem do desenho de frente, espelhado.
"""
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageOps

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["empunhar"]


class Pega(NamedTuple):
    """Como a arma é segurada, na tela do desenho visto de costas."""

    x: float
    y: float
    ponta: tuple  # direção da mão até a ponta da arma
    adiante: float  # da mão (ou da guarda, na espada) até a ponta
    total: float  # da arma inteira; na espada, só a lâmina
    altura: float  # do personagem
    lado: int  # 1 se está à direita de quem olha
    grossura: float = 0  # da lâmina; 0 quando vale a do desenho sozinho


def _pontos(tem):
    ys, xs = np.nonzero(tem)
    return np.array([xs, ys], float).T


def _eixo(pontos):
    """Direção mais comprida de um punhado de pontos."""
    return np.linalg.svd(np.cov(pontos.T))[0][:, 0]


def _largura_no_meio(de_lado):
    """Largura do que passa pelo eixo sem falha: o braço ao lado da lâmina não conta."""
    if not len(de_lado):
        return 0
    em_ordem = np.sort(de_lado)
    grupo = np.cumsum(np.diff(em_ordem, prepend=em_ordem[0]) > CFG["guarda"]["falha"])
    do_meio = em_ordem[grupo == grupo[np.argmin(np.abs(em_ordem))]]
    return np.ptp(do_meio)


def _guarda(ao_longo, de_lado, altura):
    """Distância da ponta até a guarda: o primeiro lugar em que a espada fica bem mais larga que a lâmina. None se não houver."""
    c, passo = CFG["guarda"], altura / 200
    onde = (ao_longo / passo).astype(int)
    larguras = np.array([_largura_no_meio(de_lado[onde == n]) for n in range(onde.max() + 1)])
    de, ate = (round(altura * v / passo) for v in c["lamina"])
    largas = np.flatnonzero(larguras[ate:] > c["mais_larga"] * np.median(larguras[de:ate]))
    return (ate + largas[0]) * passo if len(largas) else None


def _para_cima(eixo):
    return np.array(eixo) * (-1 if eixo[1] > 0 else 1)


def cabo_abaixo_da_mao(desenho, mao):
    """Até onde o cabo desce depois da mão. Acompanha o desenho inteiro, porque o recorte da arma às vezes corta o cabo."""
    c, m, eixo = CFG["cabo"], recortar(desenho)[1], _para_cima(mao.eixo)
    fora, ultimo, larguras = np.array([-eixo[1], eixo[0]]), 0, []
    alcance = np.arange(-round(c["alcance"] * mao.altura), round(c["alcance"] * mao.altura) + 1)
    for s in range(round(c["depois_da_mao"] * mao.altura), round(mao.altura)):
        xs, ys = (np.array([mao.x, mao.y]) - eixo * s + alcance[:, None] * fora).round().astype(int).T
        dentro = (xs >= 0) & (xs < m.shape[1]) & (ys >= 0) & (ys < m.shape[0])
        largura = _largura_no_meio(alcance[dentro][m[ys[dentro], xs[dentro]]])
        if not largura or (larguras and largura > c["mais_largo"] * np.median(larguras)):
            break
        larguras.append(largura)
        ultimo = s
    return ultimo


def pega_do_cabo(arma, mao, abaixo=0):
    """A pega de cajado, lança, machado ou martelo: a ponta é a de cima. `arma`: o recorte só dela, já do lado das costas.

    `abaixo`: quanto o cabo desce depois da mão, quando o recorte o corta antes.
    """
    eixo = _para_cima(mao.eixo)
    s = (_pontos(_do_lado_da_mao(arma, mao)) - (mao.x, mao.y)) @ eixo
    return Pega(mao.x, mao.y, tuple(eixo), float(s.max()), float(s.max() + max(-s.min(), abaixo)), mao.altura, mao.lado)


def pega_da_espada(arma, mao):
    """A pega da espada, medida pela lâmina: perto do punho, o recorte de frente traz junto o antebraço."""
    c, pontos = CFG["guarda"], _pontos(_do_lado_da_mao(arma, mao))
    ponta = pontos[np.argmax(np.hypot(*(pontos - (mao.x, mao.y)).T))]
    perto = pontos[np.hypot(*(pontos - ponta).T) < c["lamina"][1] * mao.altura]
    eixo = _eixo(perto)
    eixo = eixo if (ponta - (mao.x, mao.y)) @ eixo > 0 else -eixo
    volta = perto.mean(0) - ponta
    ao_longo, de_lado = (pontos - ponta) @ -eixo, (pontos - ponta - volta) @ (-eixo[1], eixo[0])
    na_reta = (np.abs(de_lado) < c["alcance"] * mao.altura) & (ao_longo >= 0)
    lamina = _guarda(ao_longo[na_reta], de_lado[na_reta], mao.altura) or c["sem_guarda"] * mao.altura
    x, y = ponta + volta - eixo * (volta @ eixo) - eixo * (lamina + c["punho"] * mao.altura)
    meio = np.abs(ao_longo - lamina / 2) < 0.1 * lamina
    grossura = float(_largura_no_meio(de_lado[na_reta & meio]))
    return Pega(float(x), float(y), tuple(eixo), lamina, lamina, mao.altura, mao.lado, grossura)


def _do_lado_da_mao(arma, mao):
    tem = np.asarray(arma)[..., 3] > 0
    metade = np.arange(tem.shape[1]) >= tem.shape[1] // 2
    return tem & (metade if mao.lado > 0 else ~metade)


def recorte(desenho):
    """A peça desenhada sozinha, sem o fundo."""
    rgb, m = recortar(desenho)
    im = Image.fromarray(np.dstack([rgb, m * 255]).astype(np.uint8), "RGBA")
    return im.crop(im.getbbox())


def e_a_peca(desenho, proporcao):
    """1 se a largura do desenho, em partes da altura, está entre as duas de `proporcao`. Pessoa ou duas peças juntas passam disso."""
    m = recortar(desenho)[1]
    if not m.any():
        return 0.0
    de, ate = proporcao
    razao = np.ptp(np.nonzero(m.any(0))[0]) / max(1, np.ptp(np.nonzero(m.any(1))[0]))
    return float(min(1, razao / de, ate / razao))


def em_pe(peca):
    """A arma sozinha endireitada, com a ponta para cima como foi pedida."""
    eixo = _eixo(_pontos(np.asarray(peca)[..., 3] > 0))
    torta = np.degrees(np.arctan2(eixo[0], -eixo[1]))
    torta = (torta + 90) % 180 - 90
    certa = peca.rotate(torta, Image.BICUBIC, expand=True) if abs(torta) > CFG["torta"] else peca
    return certa.crop(certa.getbbox())


def _linha_da_guarda(m):
    """Na espada em pé, a linha mais larga."""
    larguras = m.sum(1)
    return float(np.flatnonzero(larguras == larguras.max()).mean())


def _fim_da_guarda(m):
    """Na espada em pé, a primeira linha do cabo, logo abaixo da guarda."""
    larguras, guarda = m.sum(1), int(_linha_da_guarda(m))
    cabo = np.median(larguras[guarda:])
    return guarda + int(np.argmax(larguras[guarda:] <= CFG["guarda"]["mais_larga"] * cabo))


def _afinar(peca, pega):
    """A espada com a lâmina na grossura da frente: sozinha, o modelo a desenha mais larga."""
    m = np.asarray(peca)[..., 3] > 127
    guarda = _linha_da_guarda(m)
    lamina = np.median(m[int(guarda * 0.3):int(guarda * 0.7)].sum(1))
    fina = pega.grossura * guarda / max(1, pega.total * lamina)
    return peca.resize((max(1, round(peca.width * np.clip(fina, *CFG["afina"]))), peca.height), Image.LANCZOS)


def _encurtar_cabo(peca, pega):
    """A espada com pouco cabo sobrando depois da mão: comprido, ele subiria pelo antebraço. Sai o pedaço que a mão esconde."""
    m = np.asarray(peca)[..., 3] > 127
    comeca, por_ponto = _fim_da_guarda(m), pega.total / max(1, _linha_da_guarda(m))
    fica = round((CFG["punho"]["ate_a_guarda"] + CFG["punho"]["sobra_do_cabo"]) * pega.altura / por_ponto)
    sobra = peca.height - comeca - fica
    if sobra <= 0:
        return peca
    curta = Image.new("RGBA", (peca.width, peca.height - sobra))
    curta.paste(peca.crop((0, 0, peca.width, comeca)))
    curta.paste(peca.crop((0, comeca + sobra, *peca.size)), (0, comeca))
    return curta


def _no_lugar(tela, peca, pega_na_peca, escala, ponta, destino):
    """A peça na tela, com `pega_na_peca` em `destino` e o alto dela apontando para `ponta`."""
    # cada ponto da tela vem de: gira de volta, desfaz a escala, soma a pega
    cima, direita = np.array(ponta), np.array([-ponta[1], ponta[0]])
    linhas = np.array([direita, -cima]) / escala
    desvio = np.array(pega_na_peca) - linhas @ np.array(destino)
    return peca.transform(tela, Image.AFFINE, (*linhas[0], desvio[0], *linhas[1], desvio[1]), Image.BICUBIC)


def _parecido(a, b):
    a, b = (np.asarray(im)[..., 3] > 127 for im in (a, b))
    return (a & b).sum()


def arma_na_mao(tela, sozinha, pega, punho, arma_na_frente, pela_guarda=False):
    """A arma sozinha no tamanho e no ângulo da frente, com o cabo no `punho`, virada para o lado que combina com a da frente.

    Devolve o que passa por trás da mão e o que passa pela frente dela, que só a espada (`pela_guarda`) tem.
    """
    peca = em_pe(sozinha)
    if pela_guarda:
        peca = _encurtar_cabo(_afinar(peca, pega) if pega.grossura else peca, pega)

    def por(im, destino, so_ate=None):
        m = np.asarray(im)[..., 3] > 127
        if pela_guarda:
            guarda = _linha_da_guarda(m)
            escala = pega.total / max(1, guarda)
            linha = guarda + CFG["punho"]["ate_a_guarda"] * pega.altura / escala
        else:
            escala = pega.total / m.shape[0]
            linha = pega.adiante / escala
        coluna = np.flatnonzero(m[min(int(linha), m.shape[0] - 1)])
        if so_ate:
            im = im.copy()
            im.paste((0, 0, 0, 0), (0, so_ate, *im.size))
        return _no_lugar(tela, im, (coluna.mean() if len(coluna) else m.shape[1] / 2, linha), escala, pega.ponta, destino)

    virada = max((peca, ImageOps.mirror(peca)), key=lambda im: _parecido(por(im, (pega.x, pega.y)), arma_na_frente))
    na_frente = por(virada, punho, _fim_da_guarda(np.asarray(virada)[..., 3] > 127)) if pela_guarda else None
    return por(virada, punho), na_frente


def escudo_no_braco(costas, sozinho, na_frente, altura_do_corpo):
    """O lado de dentro do escudo preso no antebraço que está caído, quase de perfil: o braço passa por cima dele.

    `na_frente`: recorte só do escudo, de onde saem a altura e o lado.
    """
    c, (esq, cima, dir_, baixo) = CFG["escudo"], na_frente.getbbox()
    lado = 1 if esq + dir_ > costas.width else -1
    altura = round(min(baixo - cima, c["maior"] * altura_do_corpo))
    largura = round(altura * c["estreito"])
    x, y = _mao_caida(costas, altura_do_corpo, lado)
    dentro = x - lado * c["alem_da_mao"] * altura_do_corpo  # a beira que fica atrás do corpo
    saida = Image.new("RGBA", costas.size)
    saida.paste(sozinho.resize((largura, altura), Image.LANCZOS),
                (round(dentro if lado > 0 else dentro - largura), round(y - c["acima_da_mao"] * altura_do_corpo - altura / 2)))
    return saida


def _mao_caida(costas, altura, lado):
    """A mão do braço caído, sem saber antes onde ela está."""
    m, c = recortar(costas)[1], CFG["punho"]
    raio, meio = c["raio"] * altura, m.shape[1] // 2
    topo = np.nonzero(m[:, meio - 30:meio + 30].any(1))[0][0]
    linhas = np.arange(*(int(topo + p * altura) for p in c["caida"]))
    fora = _beira(m if lado > 0 else m[:, ::-1], linhas)
    y = _fim_do_braco(linhas, fora, raio, linhas.mean())
    x = fora[np.abs(linhas - y) <= raio / 2 + 1].max() - raio
    return (x if lado > 0 else m.shape[1] - 1 - x), y


def _beira(m, linhas):
    """A última coluna com desenho em cada linha."""
    return np.array([np.flatnonzero(m[y])[-1] if m[y].any() else 0 for y in linhas])


def achar_punho(costas, pega, dobrado):
    """Onde o punho saiu no corpo desenhado, perto de onde o boneco o pôs. No braço dobrado, é a ponta de fora; no caído, a de baixo."""
    c, m = CFG["punho"], recortar(costas)[1]
    raio, perto = c["raio"] * pega.altura, c["perto"] * pega.altura
    lado = m if pega.lado > 0 else m[:, ::-1]
    x = pega.x if pega.lado > 0 else m.shape[1] - 1 - pega.x
    linhas = np.arange(max(0, int(pega.y - perto)), min(m.shape[0], int(pega.y + perto) + 1))
    fora = _beira(lado, linhas)
    y = linhas[fora >= fora.max() - raio].mean() if dobrado else _fim_do_braco(linhas, fora, raio, pega.y)
    x = fora[np.abs(linhas - y) <= raio / 2 + 1].max() - raio
    return (float(x if pega.lado > 0 else m.shape[1] - 1 - x), float(y))


def _fim_do_braco(linhas, fora, raio, esperado):
    """A beira de fora volta de repente para o corpo onde o braço caído acaba."""
    passo = max(1, int(raio / 2))
    volta = fora[:-passo] - fora[passo:]
    return linhas[np.argmax(volta)] - raio * 0.8 if volta.max() > raio * 0.6 else esperado


def punho_no_lugar(costas, pega, dobrado):
    """De 0 a 1, quanto o punho desenhado está perto de onde o boneco o pôs."""
    x, y = achar_punho(costas, pega, dobrado)
    return max(0.0, 1 - float(np.hypot(x - pega.x, y - pega.y)) / (CFG["punho"]["longe"] * pega.altura))


def em_camadas(costas, atras, na_frente=()):
    """O corpo de costas entre as peças de trás e as da frente dele."""
    rgb, m = recortar(costas)
    corpo = Image.fromarray(np.dstack([rgb, m * 255]).astype(np.uint8), "RGBA")
    im = Image.new("RGB", costas.size, "white")
    for p in (*atras, corpo, *na_frente):
        im.paste(p, mask=p.getchannel("A").point(lambda v: 255 * (v > 127)))
    return im


def so_o_escudo(coisas, mao):
    """O recorte das coisas na mão do lado que não tem a arma."""
    cor = np.asarray(coisas).copy()
    if mao:
        direita = np.arange(cor.shape[1]) >= cor.shape[1] // 2
        cor[:, direita if mao.lado > 0 else ~direita, 3] = 0
    im = Image.fromarray(cor)
    return im if im.getbbox() else None
