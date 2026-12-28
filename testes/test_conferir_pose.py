"""A conferência das poses desenhadas sobre o boneco 3D."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from gerador.imagem import escudo_na_frente, manequim
from gerador.imagem.conferir_pose import CFG, nota
from gerador.imagem.cores import para_lab

VERDE, CINZA, PELE = (47, 110, 100), (120, 120, 125), (240, 200, 175)
PINTADO = (("tronco", VERDE), ("braco", VERDE), ("coxa", CINZA), ("mao", PELE))
CORES = {parte: para_lab(np.array([cor], np.uint8))[0] for parte, cor in PINTADO}
POSE = ("golpe-espada-escudo-4", "esquerda", CORES)


def _com(caixa, cor):
    def mudar(desenho):
        ImageDraw.Draw(desenho).rectangle(caixa, fill=cor)
        return desenho
    return mudar


def _sem_escudo(desenho):
    onde = manequim.arma_na_pose(*POSE[:2]).point(lambda v: 255 * (v > 127))
    desenho.paste(Image.new("RGB", desenho.size, CINZA), mask=onde)
    return desenho


@pytest.mark.parametrize("mudar, certa", [
    (lambda desenho: desenho, True),
    (_com((900, 450, 1200, 540), VERDE), False),  # um braço a mais
    (_com((300, 1000, 1280, 1280), "white"), False),  # sem os pés
    (_com((540, 750, 610, 820), PELE), False),  # a mão na frente do escudo
    (_sem_escudo, False)])
def test_so_passa_o_desenho_que_segue_a_pose(mudar, certa):
    assert (nota(mudar(manequim.na_pose(*POSE)), *POSE) >= CFG["minimo"]) == certa


def test_escudo_posto_por_cima_tapa_a_mao():
    com_a_mao = _com((540, 750, 610, 820), PELE)(manequim.na_pose(*POSE))
    escudo = escudo_na_frente.molde("golpe-espada-escudo-1", "esquerda")
    assert nota(escudo_na_frente.por(com_a_mao, escudo, *POSE[:2]), *POSE) >= CFG["minimo"]
