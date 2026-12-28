"""O personagem do mesmo tamanho em todas as poses e sem fundo preso entre o braço e o corpo."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from gerador.imagem import tamanho, vaos
from gerador.imagem.reduzir import recortar

LADO = 640


def _pessoa(camiseta=(60, 90, 100)):
    """Cabeça com cabelo e olhos, tronco, um braço longe do corpo com o punho encostado na perna, e as pernas."""
    im = Image.new("RGB", (LADO, LADO), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((290, 100, 350, 170), fill=(230, 180, 150), outline=(30, 20, 20), width=4)
    d.rectangle((290, 100, 350, 122), fill=(90, 50, 30))
    d.rectangle((302, 135, 312, 143), fill=(20, 20, 40))
    d.rectangle((328, 135, 338, 143), fill=(20, 20, 40))
    d.rectangle((280, 170, 360, 340), fill=(90, 130, 140), outline=(30, 20, 20), width=4)
    d.rectangle((305, 190, 335, 320), fill=camiseta)
    d.rectangle((290, 340, 350, 600), fill=(110, 110, 110), outline=(30, 20, 20), width=4)
    d.line([(360, 180), (400, 200), (400, 360), (350, 360)], fill=(230, 180, 150), width=16)
    return im


def _altura(im):
    return np.ptp(np.nonzero(recortar(im)[1].any(1))[0])


@pytest.mark.parametrize("vezes", [0.86, 1, 1.14])
def test_volta_ao_tamanho_do_parado_sem_tirar_os_pes_do_lugar(vezes):
    parado = _pessoa()
    maior = parado.resize((round(LADO * vezes),) * 2)
    desenho = Image.new("RGB", parado.size, "white")
    desenho.paste(maior, (round(320 * (1 - vezes)), round(600 * (1 - vezes))))
    igual = tamanho.igualar(desenho, parado, 320)
    assert _altura(igual) == pytest.approx(_altura(parado), rel=0.04)
    assert np.nonzero(recortar(igual)[1].any(1))[0][-1] == pytest.approx(600, abs=6)


def test_o_vao_do_braco_abre_e_a_camiseta_branca_fica():
    desenho = _pessoa(camiseta=(255, 255, 255))
    assert recortar(desenho)[1][280, 375]  # o fundo está preso ali
    corpo = np.asarray(desenho.convert("L")) < 200
    corpo[185:325, 300:340] = True
    corpo[350:372, 352:392] = False  # no boneco o punho não encosta na perna
    figura = recortar(vaos.abrir(desenho, corpo))[1]
    assert not figura[280, 375]
    assert figura[250, 320]


def test_chapeu_muito_largo_nao_atrapalha():
    parado = _pessoa()
    ImageDraw.Draw(parado).rectangle((40, 90, 600, 112), fill=(90, 50, 30))
    assert _altura(tamanho.igualar(parado, parado, 320)) == pytest.approx(_altura(parado), rel=0.04)
