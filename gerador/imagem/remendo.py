"""Corrigir só um pedaço: aproxima a parte marcada para o motor redesenhar e devolve só ela ao desenho.

A marca é uma lista de círculos (x, y, raio), como a pessoa pintou na tela.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["remendo"]
MULTIPLO = 16  # o motor só aceita lados múltiplos disto


def pintar_marca(tamanho, circulos):
    marca = Image.new("L", tamanho)
    caneta = ImageDraw.Draw(marca)
    for x, y, raio in circulos:
        caneta.ellipse((x - raio, y - raio, x + raio, y + raio), fill=255)
    return marca


def em_volta(marca):
    """O quadrado que o motor vai ver: a marca e um tanto do que está perto, para ele saber como continuar."""
    x0, y0, x1, y1 = marca.getbbox()
    lado = min(round(max((x1 - x0) * CFG["folga"], (y1 - y0) * CFG["folga"], CFG["menor"])), *marca.size)
    esquerda, topo = (min(max((a + b - lado) // 2, 0), total - lado) for a, b, total in ((x0, x1, marca.width), (y0, y1, marca.height)))
    return esquerda, topo, esquerda + lado, topo + lado


def _tampa(desenho, marca):
    """Só o corpo é tampado, e não o fundo: a silhueta que sobra mostra o tamanho do que estava ali."""
    corpo = Image.fromarray(recortar(desenho)[1].astype(np.uint8) * 255)
    tampa = Image.composite(marca, Image.new("L", marca.size), corpo)
    return tampa if tampa.getbbox() else marca  # marcou só o fundo: quer algo novo onde não havia nada


def preparar(desenho, marca, caixa):
    """O que o motor recebe, em duas partes.

    Para olhar: o pedaço e o personagem inteiro, os dois com a marca tampada. O inteiro mostra a cor da pele e da roupa.
    Para desenhar dentro: o pedaço como está e onde ele pode mudar.
    """
    lado = CFG["lado"]
    tampado = desenho.copy()
    tampado.paste(tuple(CFG["tampa"]), mask=_tampa(desenho, marca))
    todo = tampado.resize([max(1, round(n * lado / max(desenho.size) / MULTIPLO)) * MULTIPLO for n in desenho.size], Image.LANCZOS)
    pedaco, inteiro, livre = (im.crop(caixa).resize((lado, lado), Image.LANCZOS) for im in (tampado, desenho, marca))
    return (pedaco, todo), (inteiro, livre.filter(ImageFilter.MaxFilter(CFG["borda"] * 2 + 1)).convert("RGB"))


def juntar(desenho, novo, marca, caixa):
    """O desenho com o pedaço novo. Longe da marca, cada ponto continua como era."""
    lado = caixa[2] - caixa[0]
    borda = max(1, round(CFG["borda"] * lado / CFG["lado"]))
    emenda = marca.filter(ImageFilter.MaxFilter(borda * 2 + 1)).filter(ImageFilter.GaussianBlur(borda / 3))
    pronto = desenho.copy()
    pronto.paste(novo.resize((lado, lado), Image.LANCZOS), caixa[:2], emenda.crop(caixa))
    return pronto


def juntar_sprites(antes, depois, circulos, andou):
    """O sprite de antes com o pedaço do novo, para o resto não mudar nem um pixel.

    `circulos`: a marca, em pixels do sprite de antes. `andou`: quantos pixels o começo do corpo mudou no novo, que pode ter crescido.
    """
    x, y = (int(a + b) for a, b in zip(antes.getbbox(), andou))
    depois = depois.crop(depois.getbbox())  # a margem vazia pode mudar de lado ao reduzir, e não é o corpo crescendo
    sobra_x, sobra_y = max(0, -x), max(0, -y)
    tela = (max(antes.width, x + depois.width) + sobra_x, max(antes.height, y + depois.height) + sobra_y)
    velho, novo = Image.new("RGBA", tela), Image.new("RGBA", tela)
    velho.paste(antes, (sobra_x, sobra_y))
    novo.paste(depois, (x + sobra_x, y + sobra_y))
    return Image.composite(novo, velho, pintar_marca(tela, [(cx + sobra_x, cy + sobra_y, raio) for cx, cy, raio in circulos]))
