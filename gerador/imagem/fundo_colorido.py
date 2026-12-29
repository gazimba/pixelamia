"""O fundo de cor viva em que as poses são desenhadas.

Em fundo branco, a lâmina clara, a camiseta e o vão entre o braço e o corpo têm a mesma cor, e o recorte erra. Uma cor que o personagem
não tem separa tudo.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from .ciclo import cores_de
from .liso import sem_fundo
from .reduzir import recortar

FUNDOS, BORDA, CINZA = (CONFIG[k] for k in ("fundos_da_pose", "borda_do_fundo", "fundo_sem_cor"))


def _recortado(desenho):
    rgb, figura = recortar(desenho)
    return Image.fromarray(np.dstack([rgb, figura.astype(np.uint8) * 255]))


def escolher(parado):
    """O fundo mais longe das cores do personagem."""
    cores = cores_de(_recortado(parado)).astype(float)
    return max(FUNDOS, key=lambda f: np.abs(cores - np.array(f["cor"])).max(-1).min())


def por(desenho, fundo, figura=None):
    """O desenho sobre o fundo colorido. figura: onde há desenho, se já se sabe; senão, o fundo claro é recortado."""
    recortado = _recortado(desenho) if figura is None and desenho.mode != "RGBA" else desenho.convert("RGBA")
    if figura is not None:
        recortado.putalpha(figura)
    quadro = Image.new("RGBA", desenho.size, tuple(fundo["cor"]))
    quadro.alpha_composite(recortado)
    return quadro.convert("RGB")


def no_pedido(pedido, fundo):
    """O pedido com o fundo colorido no lugar do branco."""
    return pedido.replace("white background", fundo["texto"])


def tirar(desenho):
    """O desenho sem o fundo, transparente também nos vãos e sem a cor dele na borda."""
    a = np.asarray(sem_fundo(desenho)).astype(np.float32)
    fundo = np.asarray(desenho.convert("RGB"))[:4, :4].reshape(-1, 3).mean(0)
    perto = ndimage.distance_transform_edt(a[..., 3] > 0) < BORDA
    if np.ptp(fundo) < CINZA:  # o modelo não pintou o fundo pedido: não há cor para tirar
        return Image.fromarray(a.astype(np.uint8))
    do_fundo = fundo > fundo.mean()  # no verde, só o verde; no magenta, o vermelho e o azul
    passa = np.maximum(a[..., :3][..., do_fundo].min(-1) - a[..., :3][..., ~do_fundo].max(-1), 0) * perto
    a[..., :3] -= passa[..., None] * do_fundo
    return Image.fromarray(a.round().astype(np.uint8))
