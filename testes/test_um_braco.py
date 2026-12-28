"""Gesto de um braço só: o vídeo pode inventar o que quiser no resto do corpo, que o sprite não muda."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from gerador.imagem import liso, maos
from gerador.imagem.um_braco import so_o_braco


def _parado():
    im = Image.new("RGBA", (400, 400))
    d = ImageDraw.Draw(im)
    d.ellipse((175, 20, 225, 75), fill=(240, 200, 170, 255))
    d.rectangle((160, 80, 240, 200), fill=(40, 90, 140, 255))
    d.rectangle((130, 85, 155, 200), fill=(40, 90, 140, 255))
    d.rectangle((245, 85, 270, 200), fill=(40, 90, 140, 255))
    d.rectangle((165, 200, 235, 380), fill=(120, 110, 100, 255))
    return im


@pytest.mark.parametrize("lado", [1, -1])
def test_so_o_braco_do_gesto_vem_do_video(lado):
    parado, quadro = _parado(), _parado()
    d = ImageDraw.Draw(quadro)
    d.rectangle((90, 120, 130, 135), fill=(255, 0, 0, 255))  # os dois braços sobem
    d.rectangle((270, 120, 310, 135), fill=(255, 0, 0, 255))
    d.rectangle((180, 30, 220, 60), fill=(255, 0, 0, 255))  # a cabeça muda
    d.rectangle((170, 300, 230, 370), fill=(255, 0, 0, 255))  # as pernas mudam
    novo, base = (np.asarray(x).astype(int) for x in (so_o_braco(quadro, parado, "baixo", lado), parado))
    mudou = np.nonzero((novo != base).any(-1))
    assert mudou[0].min() >= 120 and mudou[0].max() <= 135
    assert mudou[1].min() >= 270 if lado > 0 else mudou[1].max() <= 130


def test_tom_que_o_video_inventou_volta_ao_do_desenho():
    parado = _parado()
    sujo = np.asarray(parado).copy()
    sujo[300:340, 180:220, :3] = (60, 170, 60)
    limpo, quanto = liso._nos_tons(Image.fromarray(sujo), liso._tons_de([parado]))
    cor = np.asarray(limpo)[320, 200, :3].astype(int)
    assert 0 < quanto < 0.1 and np.ptp(cor) < 40
    assert (np.asarray(limpo)[150, 200] == sujo[150, 200]).all()


def test_quadro_mais_limpo_nao_repete():
    sujeira = [0.1] * 20
    sujeira[7] = sujeira[11] = 0.01
    quais = [n for n, _ in liso._mais_limpo([(n, 0) for n in (6, 8, 10, 12)], sujeira)]
    assert quais == [7, 8, 11, 12]


def test_vao_entre_os_dedos_nao_fica_branco():
    mao = np.zeros((60, 60), bool)
    mao[10:50, 10:50] = True
    rgb = np.where(mao[..., None], [240.0, 200, 170], 255.0)
    rgb[25:35, 25:35] = 255
    mao[25:35, 25:35] = False
    novo = maos._sem_vao_claro(rgb, np.pad(np.ones((40, 40), bool), 10), mao, np.array([240.0, 200, 170]))
    assert novo[30, 30].max() < 150 and (novo[5, 5] == 255).all() and (novo[15, 15] == rgb[15, 15]).all()
