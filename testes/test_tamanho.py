"""O personagem do mesmo tamanho em todas as poses e sem fundo preso entre o braço e o corpo."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from gerador.imagem import fundo_colorido, tamanho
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


def test_em_fundo_colorido_o_vao_abre_e_o_branco_do_personagem_fica():
    desenho = _pessoa(camiseta=(255, 255, 255))
    assert recortar(desenho)[1][280, 375]  # em fundo branco, o que está preso no braço parece roupa
    fundo = fundo_colorido.escolher(desenho)
    onde = Image.fromarray(np.uint8(255 * (np.asarray(desenho).min(-1) < 250)))
    ImageDraw.Draw(onde).rectangle((305, 190, 335, 320), fill=255)
    figura = recortar(fundo_colorido.tirar(fundo_colorido.por(desenho, fundo, onde)))[1]
    assert not figura[280, 375]
    assert figura[250, 320]


def test_o_fundo_colorido_foge_das_cores_do_personagem():
    de_verde = Image.new("RGB", (LADO, LADO), "white")
    ImageDraw.Draw(de_verde).rectangle((200, 100, 440, 600), fill=(20, 190, 90))
    fundo = fundo_colorido.escolher(de_verde)
    assert "green" not in fundo["texto"] and fundo["texto"] in fundo_colorido.no_pedido("flat white background", fundo)


def test_chapeu_muito_largo_nao_atrapalha():
    parado = _pessoa()
    ImageDraw.Draw(parado).rectangle((40, 90, 600, 112), fill=(90, 50, 30))
    assert _altura(tamanho.igualar(parado, parado, 320)) == pytest.approx(_altura(parado), rel=0.04)


def test_fundo_que_veio_branco_nao_quebra_e_o_verde_sai_da_borda():
    desenho = _pessoa()
    assert fundo_colorido.tirar(desenho).mode == "RGBA"
    verde = {"cor": [0, 200, 80], "texto": ""}
    pintado = fundo_colorido.por(desenho, verde).resize((LADO // 2, LADO // 2)).resize((LADO, LADO))
    r, g, b, a = np.moveaxis(np.asarray(fundo_colorido.tirar(pintado)).astype(int), -1, 0)
    assert (g - np.maximum(r, b))[a > 0].max() <= 1
