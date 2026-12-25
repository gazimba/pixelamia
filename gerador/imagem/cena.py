"""Junta as peças de uma cena em uma imagem só, na ordem em que foram dadas: a última fica na frente."""
from PIL import Image, ImageOps


def recortar(im):
    """O desenho sem a borda transparente, para a peça ser pega e apoiada pelo que se vê."""
    im = im.convert("RGBA")
    return im.crop(im.getbbox() or (0, 0, 1, 1))


def juntar(tamanho, pecas):
    """`pecas`: (imagem, x, y, espelhada). O que passa da borda é cortado."""
    tela = Image.new("RGBA", tamanho)
    for im, x, y, espelhada in pecas:
        camada = Image.new("RGBA", tamanho)
        camada.paste(ImageOps.mirror(im) if espelhada else im, (x, y))
        tela.alpha_composite(camada)
    return tela
