"""Fotos do boneco 3D em cada pose e direção. Elas dizem ao modelo onde fica cada braço, mão e arma."""
from PIL import Image

from ..configuracao import AQUI

GUIAS = AQUI / "ajustes" / "guias"


def abrir(guia, direcao):
    """Por exemplo, ("livre", "baixo") ou ("espada", "esquerda")."""
    with Image.open(GUIAS / f"{guia}-{direcao}.png") as im:
        return im.convert("RGB")
