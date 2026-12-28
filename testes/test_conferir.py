"""A conferência das vistas: recusa rosto nas costas, braço que falta, coisa solta e roupa de outra cor."""
import numpy as np
import pytest
from PIL import ImageDraw

from gerador.imagem import conferir, manequim
from gerador.imagem.cores import para_lab

PELE, ROUPA, CABELO = (245, 200, 170), (40, 90, 140), (90, 50, 30)


def _pessoa(direcao, roupa=ROUPA, nuca=PELE):
    cor = {nome: para_lab(np.array([c], float))[0] for nome, c in {
        "cabeca": CABELO, "nuca": nuca, "tronco": roupa, "braco": roupa, "antebraco": roupa, "pulso": roupa, "mao": PELE,
        "coxa": (120, 110, 100), "canela": (120, 110, 100), "cano": (70, 40, 20), "pe": (70, 40, 20), "sola": (70, 40, 20)}.items()}
    im = manequim.vestido(direcao, cor)
    if direcao == "baixo":
        ImageDraw.Draw(im).ellipse((330, 180, 438, 340), fill=PELE)
    return im


def _riscar(im, forma, caixa, cor):
    getattr(ImageDraw.Draw(im), forma)(caixa, fill=cor)
    return im


@pytest.mark.parametrize("direcao", ["cima", "esquerda"])
def test_vista_certa_passa(direcao):
    assert conferir.avisos(_pessoa(direcao), _pessoa("baixo"), direcao) == []


@pytest.mark.parametrize("erro, errado", [
    ("rosto", lambda: _riscar(_pessoa("cima"), "ellipse", (330, 180, 438, 340), PELE)),
    ("cor", lambda: _pessoa("cima", roupa=(170, 40, 40))),
    ("sobra", lambda: _riscar(_pessoa("cima"), "ellipse", (10, 600, 140, 800), (120, 90, 60))),
    ("mancha", lambda: _riscar(_pessoa("cima"), "rectangle", (370, 600, 400, 640), (200, 30, 40))),
    ("falta", lambda: _riscar(_pessoa("cima"), "rectangle", (545, 500, 767, 1000), "white")),
])
def test_cada_erro_tem_o_seu_aviso(erro, errado):
    medidas = conferir.medir(errado(), _pessoa("baixo"), "cima")
    # roupa inteira de outra cor também é uma cor que não existe na frente
    assert {nome for nome, valor in medidas.items() if valor > 1} - ({"mancha"} if erro == "cor" else set()) == {erro}
    assert conferir.nota(errado(), _pessoa("baixo"), "cima") < 1


def test_de_lado_tem_de_virar():
    assert conferir.CFG["virar"]["aviso"] in conferir.avisos(_pessoa("baixo"), _pessoa("baixo"), "esquerda")
