"""Confere o desenho de uma pose contra o boneco 3D em que ela foi feita.

O modelo às vezes inventa um terceiro braço, estica o corpo até a altura de quem está em pé ou esquece o escudo. Nos dois primeiros casos
sobra desenho longe do boneco; no último, aparece roupa onde devia estar a arma. O braço a mais em cima do corpo aparece pela mão.
"""
from functools import lru_cache

import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .cores import para_lab
from .reduzir import no_branco, recortar

CFG = CONFIG["conferir_pose"]


def _pequena(imagem):
    return no_branco(imagem).resize((CFG["lado"], CFG["lado"]))


def ajustar(desenho, guia, direcao, cores):
    """(o desenho, a nota): como veio ou posto no tamanho do boneco, o que for melhor."""
    versoes, notas = [desenho], [nota(desenho, guia, direcao, cores)]
    if notas[0] < CFG["minimo"]:
        versoes += _no_tamanho(desenho, guia, direcao)
        notas += [nota(d, guia, direcao, cores) for d in versoes[1:]]
    return versoes[notas.index(max(notas))], max(notas)


def nota(desenho, guia, direcao, cores):
    """De 0 a 1. `guia`: o nome da pose do boneco 3D. `cores`: as da roupa, por parte do corpo, com que ele foi pintado."""
    pequeno, arma = _pequena(desenho), np.asarray(_pequena(manequim.arma_na_pose(guia, direcao)))[..., 0] > 127
    escudo = ndimage.binary_erosion(arma, iterations=CFG["tapada"]["beira"])  # o miolo dele: a arma, que é fina, some
    em_volta = ndimage.binary_dilation(escudo, iterations=2 * CFG["tapada"]["beira"])
    # sem o escudo, para ele não passar pela arma fina
    sem_escudo = Image.fromarray(np.where(em_volta[..., None], 255, np.asarray(pequeno)).astype(np.uint8))
    figura = recortar(desenho.resize(pequeno.size))[1]
    return min(_silhueta(figura, _do_boneco(guia, direcao)), _tapada(pequeno, escudo, cores),
               _cabeca(pequeno, figura, guia, direcao, cores),
               _maos(pequeno, guia, direcao, cores),
               *(_visivel(onde, parte, guia, direcao, cores)
                 for onde, parte in ((pequeno, arma), (pequeno, escudo), (sem_escudo, arma & ~em_volta))))


@lru_cache(maxsize=4)
def _pintado(guia, direcao, cores):
    """As cores do boneco na pose, reduzido. cores: em pares (parte, cor)."""
    return para_lab(np.asarray(_pequena(manequim.na_pose(guia, direcao, {parte: np.array(cor) for parte, cor in cores}))))


@lru_cache(maxsize=4)
def _do_boneco(guia, direcao):
    return np.asarray(manequim.silhueta_da_pose(guia, direcao).resize((CFG["lado"], CFG["lado"]))) > 127


def _caixa(figura, vezes):
    return [round(v * vezes) for v in Image.fromarray(figura).getbbox()]


def _no_tamanho(desenho, guia, direcao):
    """O desenho do tamanho do boneco e no lugar dele, ou um pouco para os lados, se o dele for outro: [] ou os novos.

    O modelo às vezes acerta a pose, mas aumenta tudo para encher o quadro. Nas poses baixas, ele dobra menos os joelhos.
    """
    vezes = desenho.width / CFG["lado"]
    x0, y0, x1, y1 = _caixa(recortar(desenho.resize((CFG["lado"],) * 2))[1], vezes)
    bx0, by0, bx1, by1 = _caixa(_do_boneco(guia, direcao), vezes)
    novos = []
    for altura in (round((by1 - by0) * v) for v in CFG["alturas"]):
        escala = altura / (y1 - y0)
        if abs(escala - 1) < CFG["mesmo_tamanho"]:
            continue
        menor = desenho.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * escala), altura), Image.LANCZOS)
        for lado in CFG["para_os_lados"]:
            novos.append(Image.new(desenho.mode, desenho.size, (255, 255, 255, 0)[:len(desenho.getbands())]))
            novos[-1].paste(menor, ((bx0 + bx1 - menor.width) // 2 + round(lado * desenho.width), by1 - altura))
    return novos


def _silhueta(feito, pedido):
    """Perde o maior pedaço do desenho longe do boneco e o que falta dele, em partes da área do boneco."""
    longe = feito & (ndimage.distance_transform_edt(~pedido) > CFG["folga"])
    manchas, _ = ndimage.label(longe)
    sobra = np.bincount(manchas[longe]).max(initial=0)
    falta = (pedido & (ndimage.distance_transform_edt(~feito) > CFG["falta"])).sum()
    return max(0.0, 1 - float((sobra + falta) / pedido.sum()))


def _visivel(desenho, onde, guia, direcao, cores):
    """1 quando a arma e o escudo aparecem no lugar deles ou logo ao lado."""
    c = CFG["arma"]
    if onde.mean() < c["pouco"]:
        return 1.0
    no_boneco = _pintado(guia, direcao, tuple((parte, tuple(map(float, cor))) for parte, cor in cores.items()))[onde]
    feito, roupa = para_lab(np.asarray(desenho)), [*cores.values(), np.array([1.0, 0, 0])]  # e o branco do fundo
    no_lugar = _da_arma(feito[onde], no_boneco, roupa) / c["visivel"]
    ao_lado = (_da_arma(feito[np.roll(onde, (dy, dx), (0, 1))], no_boneco, roupa) for dy in c["desvios"] for dx in c["desvios"])
    return min(1.0, max(no_lugar, max(ao_lado) / c["visivel_ao_lado"]))


def _da_arma(aqui, no_boneco, roupa):
    """A parte com as cores do boneco ou, pelo menos, com cores que não são da roupa."""
    c = CFG["arma"]
    peso = np.array([c["claridade"], 1, 1])
    igual = np.linalg.norm((aqui - no_boneco) * peso, axis=-1) < c["perto"]
    diferente = np.min([np.linalg.norm((aqui - cor) * peso, axis=-1) for cor in roupa], axis=0) > c["perto"]
    return float(max(igual.mean(), diferente.mean()))


def _tapada(desenho, miolo, cores):
    """1 quando a mão fica atrás do escudo. Na frente dele, a pele aparece no meio do escudo."""
    c = CFG["tapada"]
    if not miolo.any() or "mao" not in cores or np.linalg.norm(cores["mao"][1:]) < c["cinza"]:  # a luva de aço tem a cor da beira do escudo
        return 1.0
    pele = np.linalg.norm(para_lab(np.asarray(desenho)[miolo]) - cores["mao"], axis=-1) < c["perto"]
    return max(0.0, 1 - float(pele.mean()) / c["maximo"])


def um_relogio_so(desenho, onde, cores, obrigatorio=False):
    """Falso quando há duas telas acesas, quando a única está longe de `onde`, o pulso do boneco que leva o relógio, ou quando
    falta a que é obrigatória."""
    c = CFG["relogio"]
    if min(cor[2] for cor in cores.values()) < c["roupa_azul"] or not onde.any():  # em roupa azul, a tela não se distingue
        return True
    acesas = telas(desenho)
    longe = ndimage.distance_transform_edt(~np.asarray(Image.fromarray(onde).resize((c["lado"],) * 2)))
    return obrigatorio <= len(acesas) < 2 and all(np.median(longe[t]) < c["longe"] for t in acesas)


def telas(desenho):
    """Onde há telas acesas, uma por mapa."""
    c = CFG["relogio"]
    lab = para_lab(np.asarray(no_branco(desenho.resize((c["lado"],) * 2, Image.LANCZOS))))
    tela = (lab[..., 0] > c["clara"]) & (lab[..., 1] < c["vermelha"]) & (lab[..., 2] < c["azul"])
    manchas, quantas = ndimage.label(ndimage.binary_dilation(tela, iterations=c["junta"]))
    return [t for t in (tela & (manchas == n) for n in range(1, quantas + 1)) if t.sum() > c["menor"]]


def _maos(desenho, guia, direcao, cores):
    """0 quando há uma mão onde o boneco não tem nenhuma. Por cima do corpo, só a cor mostra o braço a mais."""
    c = CFG["mao"]
    if "mao" not in cores:  # nem de frente ela aparece
        return 1.0
    peso = np.array([c["claridade"], 1, 1])
    da_roupa = [np.linalg.norm((cores[p] - cores["mao"]) * peso) for p in c["roupa"] if p in cores]
    if np.linalg.norm(cores["mao"][1:]) < CFG["tapada"]["cinza"] or min(da_roupa, default=1) < 2 * c["perto"]:  # luva da cor da roupa
        return 1.0
    lab = para_lab(np.asarray(desenho))
    pele = (np.linalg.norm((lab - cores["mao"]) * peso, axis=-1) < c["perto"]) & (lab[..., 0] > c["clara"])
    longe = ndimage.distance_transform_edt(~_reduzida(guia, direcao, c["partes"], desenho.size))
    manchas, quantas = ndimage.label(ndimage.binary_opening(pele, iterations=2))
    numeros = range(1, quantas + 1)
    grandes = ndimage.sum(pele, manchas, numeros) > c["menor"]
    if not quantas or (grandes & (ndimage.median(longe, manchas, numeros) > c["longe"])).any():
        return float(not quantas)
    return float(_quantas_maos(manchas, guia, direcao) <= max(1, _pedacos(_reduzida(guia, direcao, ["mao"], desenho.size))))


def _reduzida(guia, direcao, partes, tamanho):
    onde = np.any([manequim.parte_na_pose(guia, direcao, parte) for parte in partes], axis=0)
    return np.asarray(Image.fromarray(onde).resize(tamanho))


def _pedacos(onde):
    """Quantas manchas há, contando como uma só as que a arma ou os dedos separaram por pouco."""
    c = CFG["mao"]
    juntas, quantas = ndimage.label(ndimage.binary_dilation(onde, iterations=c["junta"]))
    return int((ndimage.sum(onde, juntas, range(1, quantas + 1)) > c["pedaco"]).sum()) if quantas else 0


def _quantas_maos(manchas, guia, direcao):
    """As manchas de pele que ficam mais perto da mão do boneco que do resto do corpo: duas onde há uma mão são um braço a mais.

    A pele do pulso não conta: o relógio a separa da mão."""
    da_mao, do_resto = (ndimage.distance_transform_edt(~_reduzida(guia, direcao, partes, manchas.shape[::-1]))
                        for partes in (["mao"], ["pulso", "antebraco", "cabeca", "nuca"]))
    numeros = np.arange(1, manchas.max() + 1)
    da_mao, do_resto = (ndimage.median(longe, manchas, numeros) for longe in (da_mao, do_resto))
    return _pedacos(np.isin(manchas, numeros[da_mao < do_resto]))


def _cabeca(desenho, figura, guia, direcao, cores):
    """1 quando a cabeça está no lugar dela e nada da roupa passa na frente: um braço erguido demais tapa o rosto."""
    c = CFG["cabeca"]
    if not {"braco", "cabeca"} <= cores.keys():
        return 1.0
    if np.linalg.norm(cores["cabeca"] - cores["braco"]) < 2 * c["perto"]:  # capuz ou elmo da cor da roupa
        return 1.0
    onde = Image.fromarray(manequim.parte_na_pose(guia, direcao, "cabeca")).resize(desenho.size)
    onde = ndimage.binary_erosion(np.asarray(onde), iterations=c["beira"])
    da_roupa = np.linalg.norm(para_lab(np.asarray(desenho)[onde]) - cores["braco"], axis=-1) < c["perto"]
    return 1 - float((da_roupa | ~figura[onde]).mean())
