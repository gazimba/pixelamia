"""A conferência das poses desenhadas sobre o boneco 3D."""
import numpy as np
import pytest
from PIL import Image, ImageDraw
from scipy import ndimage

from gerador.imagem import manequim
from gerador.imagem.conferir_pose import CFG, _maos, _pequena, nota, um_relogio_so
from gerador.imagem.cores import para_lab

VERDE, CINZA, PELE = (47, 110, 100), (120, 120, 125), (240, 200, 175)
PINTADO = (("cabeca", (120, 70, 40)), ("tronco", VERDE), ("braco", VERDE), ("antebraco", VERDE), ("coxa", CINZA), ("canela", CINZA),
           ("pe", (90, 60, 45)), ("mao", PELE))
CORES = {parte: para_lab(np.array([cor], np.uint8))[0] for parte, cor in PINTADO}
POSE = ("golpe-espada-escudo-4", "baixo", CORES)


def _com(caixa, cor):
    def mudar(desenho):
        ImageDraw.Draw(desenho).rectangle(caixa, fill=cor)
        return desenho
    return mudar


def _mao_no_escudo(desenho):
    y, x = ndimage.center_of_mass(ndimage.binary_erosion(np.asarray(manequim.arma_na_pose(*POSE[:2])) > 127, iterations=22))
    return _com((x - 35, y - 35, x + 35, y + 35), PELE)(desenho)


def _mao_a_mais(desenho):
    y, x = np.argwhere(manequim.parte_na_pose(*POSE[:2], "canela"))[0]  # em cima da perna, longe dos braços
    return _com((x - 30, y - 30, x + 30, y + 30), PELE)(desenho)


def _sem_escudo(desenho):
    onde = manequim.arma_na_pose(*POSE[:2]).point(lambda v: 255 * (v > 127))
    desenho.paste(Image.new("RGB", desenho.size, CINZA), mask=onde)
    return desenho


def _sem_espada(desenho):
    onde = np.asarray(manequim.arma_na_pose(*POSE[:2])) > 127
    onde &= ~ndimage.binary_dilation(ndimage.binary_erosion(onde, iterations=22), iterations=30)
    desenho.paste("white", mask=Image.fromarray(onde))
    return desenho


@pytest.mark.parametrize("mudar, certa", [
    (lambda desenho: desenho, True),
    (_com((150, 450, 450, 540), VERDE), False),  # um braço a mais
    (_com((300, 1000, 1280, 1280), "white"), False),  # sem os pés
    (_mao_no_escudo, False),
    (_mao_a_mais, False),
    (_sem_escudo, False),
    (_sem_espada, False)])
def test_so_passa_o_desenho_que_segue_a_pose(mudar, certa):
    assert (nota(mudar(manequim.na_pose(*POSE)), *POSE) >= CFG["minimo"]) == certa


def test_a_mao_a_mais_e_vista_pela_pele():
    desenho = manequim.na_pose(*POSE)
    assert _maos(_pequena(desenho), *POSE) == 1
    assert _maos(_pequena(_mao_a_mais(desenho)), *POSE) == 0


def test_a_segunda_mao_encostada_na_arma_e_vista():
    guia = "golpe-espada-4", "esquerda"
    desenho = manequim.na_pose(*guia, CORES)
    assert _maos(_pequena(desenho), *guia, CORES) == 1
    y, x = min(np.argwhere(manequim.parte_na_pose(*guia, "mao")), key=lambda ponto: ponto[1])  # a mão da arma, a mais à esquerda
    na_lamina = _com((x - 100, y - 120, x - 40, y - 60), PELE)
    assert _maos(_pequena(na_lamina(desenho)), *guia, CORES) == 0


def test_so_um_relogio_e_no_pulso_certo():
    guia = "golpe-espada-1", "baixo"
    pulso, desenho = manequim.pulso_do_relogio(*guia), manequim.na_pose(*guia, CORES)
    certo = manequim.com_pulseira(desenho, *guia)
    assert um_relogio_so(certo, pulso, CORES, obrigatorio=True) and not um_relogio_so(desenho, pulso, CORES, obrigatorio=True)
    outro = _com((400, 700, 430, 730), (70, 170, 235))
    assert um_relogio_so(certo, pulso, CORES) and um_relogio_so(desenho, pulso, CORES)
    assert not um_relogio_so(outro(certo.copy()), pulso, CORES) and not um_relogio_so(outro(desenho.copy()), pulso, CORES)


def test_quem_nao_mostra_as_maos_tambem_e_conferido():
    cores = {parte: cor for parte, cor in CORES.items() if parte != "mao"}
    assert nota(manequim.na_pose(*POSE), *POSE[:2], cores) >= CFG["minimo"]
