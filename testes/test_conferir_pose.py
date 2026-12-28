"""A conferência das poses de um golpe."""
import pytest
from PIL import Image, ImageDraw

from gerador.imagem.conferir_pose import CFG, nota

CORPO = ((400, 300, 600, 1100),)


def _figura(*partes):
    im = Image.new("RGB", (1280, 1280), "white")
    for parte in partes:
        ImageDraw.Draw(im).rectangle(parte, fill=(40, 90, 95))
    return im


@pytest.mark.parametrize("partes, certa", [
    (((385, 285, 615, 1110),), True),  # a roupa é mais larga que o boneco
    ((*CORPO, (600, 500, 900, 590)), False),  # um braço a mais
    (((400, 60, 600, 1100),), False),  # o corpo esticado
    (((400, 300, 600, 900),), False)])  # sem os pés
def test_so_passa_o_desenho_que_segue_a_pose(partes, certa):
    assert (nota(_figura(*partes), _figura(*CORPO)) >= CFG["minimo"]) == certa
