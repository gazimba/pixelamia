"""Confere o desenho de uma pose contra o boneco 3D em que ela foi feita.

O modelo às vezes inventa um terceiro braço, estica o corpo até a altura de quem está em pé ou esquece o escudo. Nos dois primeiros casos
sobra desenho longe do boneco; no último, aparece roupa onde devia estar a arma.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["conferir_pose"]


def _pequena(imagem):
    return imagem.convert("RGB").resize((CFG["lado"], CFG["lado"]))


def ajustar(desenho, guia, direcao, cores):
    """(o desenho, a nota): como veio ou posto no tamanho do boneco, o que for melhor."""
    desenho = desenho.convert("RGB")
    versoes = [desenho, *_no_tamanho(desenho, guia, direcao)]
    notas = [nota(d, guia, direcao, cores) for d in versoes]
    return versoes[notas.index(max(notas))], max(notas)


def nota(desenho, guia, direcao, cores):
    """De 0 a 1. `guia`: o nome da pose do boneco 3D. `cores`: as da roupa, por parte do corpo, com que ele foi pintado."""
    pequeno, arma = _pequena(desenho), np.asarray(_pequena(manequim.arma_na_pose(guia, direcao)))[..., 0] > 127
    escudo = ndimage.binary_erosion(arma, iterations=CFG["tapada"]["beira"])  # o miolo dele: a arma, que é fina, some
    fina = arma & ~ndimage.binary_dilation(escudo, iterations=2 * CFG["tapada"]["beira"])  # e só a arma: o escudo é bem maior do que ela
    return min(_silhueta(pequeno, _do_boneco(guia, direcao)), _tapada(pequeno, escudo, cores), _cabeca(pequeno, guia, direcao, cores),
               *(_visivel(pequeno, onde, guia, direcao, cores) for onde in (arma, escudo, fina)))


def _do_boneco(guia, direcao):
    return np.asarray(manequim.silhueta_da_pose(guia, direcao).resize((CFG["lado"], CFG["lado"]))) > 127


def _caixa(figura, vezes):
    return [round(v * vezes) for v in Image.fromarray(figura).getbbox()]


def _no_tamanho(desenho, guia, direcao):
    """O desenho do tamanho do boneco e no lugar dele, se o dele for outro: [] ou [o novo].

    O modelo às vezes acerta a pose, mas aumenta tudo para encher o quadro.
    """
    vezes = desenho.width / CFG["lado"]
    x0, y0, x1, y1 = _caixa(recortar(_pequena(desenho))[1], vezes)
    bx0, by0, bx1, by1 = _caixa(_do_boneco(guia, direcao), vezes)
    escala = (by1 - by0) / (y1 - y0)
    if abs(escala - 1) < CFG["mesmo_tamanho"]:
        return []
    quadro = Image.new("RGB", desenho.size, "white")
    menor = desenho.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * escala), by1 - by0), Image.LANCZOS)
    quadro.paste(menor, ((bx0 + bx1 - menor.width) // 2, by0))
    return [quadro]


def _silhueta(desenho, pedido):
    """Perde o maior pedaço do desenho longe do boneco e o que falta dele, em partes da área do boneco."""
    feito = recortar(desenho)[1]
    longe = feito & (ndimage.distance_transform_edt(~pedido) > CFG["folga"])
    manchas, _ = ndimage.label(longe)
    sobra = np.bincount(manchas[longe]).max(initial=0)
    falta = (pedido & (ndimage.distance_transform_edt(~feito) > CFG["falta"])).sum()
    return max(0.0, 1 - float((sobra + falta) / pedido.sum()))


def _visivel(desenho, onde, guia, direcao, cores):
    """1 quando a arma e o escudo aparecem no lugar deles: com as cores do boneco, ou pelo menos com cores que não são da roupa."""
    c = CFG["arma"]
    if onde.mean() < c["pouco"]:
        return 1.0
    boneco = _pequena(manequim.na_pose(guia, direcao, cores))
    aqui, no_boneco = (para_lab(np.asarray(im)[onde]) for im in (desenho, boneco))
    roupa = [*cores.values(), np.array([1.0, 0, 0])]  # e o branco do fundo
    peso = np.array([c["claridade"], 1, 1])
    igual = np.linalg.norm((aqui - no_boneco) * peso, axis=-1) < c["perto"]
    diferente = np.min([np.linalg.norm((aqui - cor) * peso, axis=-1) for cor in roupa], axis=0) > c["perto"]
    return min(1.0, float(max(igual.mean(), diferente.mean())) / c["visivel"])


def _tapada(desenho, miolo, cores):
    """1 quando a mão fica atrás do escudo. Na frente dele, a pele aparece no meio do escudo."""
    c = CFG["tapada"]
    if not miolo.any() or np.linalg.norm(cores["mao"][1:]) < c["cinza"]:  # a luva de aço tem a cor da beira do escudo
        return 1.0
    pele = np.linalg.norm(para_lab(np.asarray(desenho)[miolo]) - cores["mao"], axis=-1) < c["perto"]
    return max(0.0, 1 - float(pele.mean()) / c["maximo"])


def _cabeca(desenho, guia, direcao, cores):
    """1 quando a cabeça está no lugar dela e nada da roupa passa na frente: um braço erguido demais tapa o rosto."""
    c = CFG["cabeca"]
    if "braco" not in cores or np.linalg.norm(cores["cabeca"] - cores["braco"]) < 2 * c["perto"]:  # capuz ou elmo da cor da roupa
        return 1.0
    onde = Image.fromarray(manequim.parte_na_pose(guia, direcao, "cabeca")).resize(desenho.size)
    onde = ndimage.binary_erosion(np.asarray(onde), iterations=c["beira"])
    da_roupa = np.linalg.norm(para_lab(np.asarray(desenho)[onde]) - cores["braco"], axis=-1) < c["perto"]
    return 1 - float((da_roupa | ~recortar(desenho)[1][onde]).mean())
