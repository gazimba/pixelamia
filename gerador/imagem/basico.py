"""Imagens que entram no motor e o que sai dele: moldes, arquivos enviados e redução no estilo do projeto."""
import base64
import binascii
import io

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from ..erros import ErroDePedido
from .reduzir import reduzir

LADO = 1024  # tamanho das imagens de referência
CINZAS = {"escuro": (110, 110, 116), "medio": (150, 150, 156), "claro": (190, 190, 196)}


def desenhar_molde(molde):
    im = Image.new("RGB", (LADO, LADO), "white")
    d = ImageDraw.Draw(im)
    traco = dict(outline=(46, 34, 47), width=10)
    for tipo, tom, pontos in molde["formas"]:
        cor = CINZAS[tom]
        if tipo == "poligono":
            d.polygon([tuple(p) for p in pontos], fill=cor, **traco)
        elif tipo == "oval":
            d.ellipse(pontos, fill=cor, **traco)
        elif tipo == "redonda":
            d.rounded_rectangle(pontos, 60, fill=cor, **traco)
        else:
            d.rectangle(pontos, fill=cor, **traco)
    return im


def boneco_neutro():
    """Silhueta de 64 px, para comparar tamanhos quando o projeto não tem personagem."""
    im = Image.new("RGBA", (28, 64))
    d = ImageDraw.Draw(im)
    linha, corpo, claro = (46, 40, 56), (128, 122, 146), (164, 158, 182)
    d.rounded_rectangle((3, 22, 24, 46), 4, fill=corpo, outline=linha)
    d.rectangle((7, 44, 12, 62), fill=corpo, outline=linha)
    d.rectangle((15, 44, 20, 62), fill=corpo, outline=linha)
    d.ellipse((4, 1, 23, 22), fill=claro, outline=linha)
    return im


def abrir_enviada(dado):
    """Imagem que veio da tela, em base64."""
    try:
        im = Image.open(io.BytesIO(base64.b64decode(dado.split(",", 1)[-1], validate=True)))
        if im.width * im.height > 40_000_000:
            raise ValueError
        return im.convert("RGBA")
    except (ValueError, OSError, binascii.Error, Image.DecompressionBombError):
        raise ErroDePedido("Não consegui abrir essa imagem. Use PNG, JPG ou WEBP.")


def centralizar(im):
    """Imagem enviada, em fundo branco, do jeito que o motor espera."""
    k = 900 / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.NEAREST if k > 3 else Image.LANCZOS)
    fundo = Image.new("RGBA", (LADO, LADO), "white")
    fundo.alpha_composite(im, ((LADO - im.width) // 2, (LADO - im.height) // 2))
    return fundo.convert("RGB")


def cor_do_contorno(projeto):
    return ImageColor.getrgb(projeto["contorno"]) if projeto["contorno"] else None


def encolher(bruta, px, projeto):
    return reduzir(bruta, px, projeto["cores"], cor_do_contorno(projeto))


def em_png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def ponta_da_frente(sprite):
    """(x, y) do ponto mais à esquerda do desenho, que é para onde o personagem de lado olha."""
    y, x = np.nonzero(np.asarray(sprite)[..., 3] > 127)
    frente = x.min()
    return int(frente), int(np.median(y[x == frente]))
