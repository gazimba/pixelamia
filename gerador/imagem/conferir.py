"""Confere uma vista desenhada pelo boneco 3D contra a frente do mesmo personagem.

O boneco diz onde cada parte do corpo tem de estar, e a frente diz de que cor ela é. Assim dá para ver, sem outro modelo, o que mais dá
errado: rosto nas costas, roupa que troca de cor, mancha de cor estranha, algo a mais do lado do corpo e braço que falta.
Dedo torto ele não vê.
"""
import numpy as np
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim, vista
from .cores import para_lab
from .reduzir import recortar

CFG = CONFIG["conferir"]
PARTES = manequim.PARTES


def _onde(direcao):
    return manequim.partes(direcao)


def _maior(mascara, pontos):
    """A máscara com `pontos` a mais para cada lado. A soma acumulada custa o mesmo para qualquer folga; um filtro de imagem, não."""
    for _ in range(2):
        soma = np.pad(mascara, ((pontos + 1, pontos), (0, 0))).cumsum(axis=0)
        mascara = (soma[2 * pontos + 1:] - soma[:-2 * pontos - 1] > 0).T
    return mascara


def _no_meio_da_cabeca(desenho, direcao, linhas, colunas):
    """O pedaço do desenho em que fica o rosto, com as medidas em partes da cabeça do boneco."""
    ys, xs = np.nonzero(_onde(direcao) == PARTES["cabeca"])
    return np.asarray(desenho)[slice(*(int(ys.min() + p * np.ptp(ys)) for p in linhas)),
                               slice(*(int((xs.min() + xs.max()) / 2 + p * np.ptp(xs)) for p in colunas))]


def _rosto(desenho, frente, direcao):
    """De costas, a parte do meio da cabeça que tem a cor da pele do rosto. Careca, a cabeça toda é pele e não dá para saber."""
    if direcao != "cima":
        return 0.0
    c, cabelo = CFG["rosto"], manequim.cores_da_roupa(frente).get("cabeca")
    pele = manequim.cor_que_mais_aparece(_no_meio_da_cabeca(frente, manequim.FRENTE, c["linhas"], c["colunas"]).reshape(-1, 3))
    # o tom pesa mais que a claridade: cabelo branco é tão claro quanto a pele
    peso = np.array([c["claridade"], 1, 1])
    if cabelo is None or pele is None or np.linalg.norm((pele - cabelo) * peso) < c["careca"]:
        return 0.0
    lab = para_lab(_no_meio_da_cabeca(desenho, direcao, c["linhas"], c["colunas"]))
    da_pele, do_cabelo = (np.linalg.norm((lab - cor) * peso, axis=-1) for cor in (pele, cabelo))
    return float(((da_pele < do_cabelo) & (da_pele < c["perto"])).mean())


def _troca_de_cor(desenho, frente, direcao):
    """A maior mudança de tom entre as partes da roupa que aparecem nas duas vistas."""
    c, piores = CFG["cor"], [0.0]
    (rgb, m), (rgb_f, m_f) = recortar(desenho), recortar(frente)
    for grupo in c["partes"]:
        numeros = [PARTES[p] for p in grupo]
        a = manequim.cor_que_mais_aparece(rgb[m & np.isin(_onde(direcao), numeros)])
        b = manequim.cor_que_mais_aparece(rgb_f[m_f & np.isin(_onde(manequim.FRENTE), numeros)])
        if a is not None and b is not None:
            # a mesma cor pode ser a segunda da parte, como o aço por cima do pano: vale a que estiver mais perto
            lab = para_lab(rgb[m & np.isin(_onde(direcao), numeros)][::c["passo"]])
            tem = (np.hypot(*(lab - b)[:, 1:].T) < c["perto"]).mean()
            piores.append(float(np.hypot(*(a - b)[1:])) if tem < c["pouco"] else 0.0)
    return max(piores)


def _sobra(desenho, frente, direcao):
    """O que há fora do corpo e da roupa, em relação ao tamanho do corpo."""
    m = recortar(desenho)[1]
    cabe = _maior(_onde(direcao) > 0, CFG["sobra"]["folga"][direcao])
    if direcao == "cima":
        cabe |= _maior(recortar(frente)[1][:, ::-1], CFG["sobra"]["da_frente"])
    return float((m & ~cabe).sum() / max(1, m.sum()))


def _falta(desenho, _, direcao):
    """Quanto do braço e da perna do boneco ficou vazio, na parte pior."""
    m, onde = recortar(desenho)[1], _onde(direcao)
    meio = np.arange(m.shape[1]) >= m.shape[1] // 2
    vazios = [0.0]
    for grupo in CFG["falta"]["partes"]:
        membro = np.isin(onde, [PARTES[p] for p in grupo])
        for lado in (membro & meio, membro & ~meio):
            if lado.sum() > CFG["falta"]["menor"]:
                vazios.append(float(1 - (m & lado).sum() / lado.sum()))
    return max(vazios)


def _tons(desenho):
    """O tom de cada ponto da figura, em quadradinhos do mapa de cores, e quais têm cor de verdade."""
    c = CFG["mancha"]
    rgb, m = (x[::c["passo"], ::c["passo"]] for x in recortar(desenho))
    ab = para_lab(rgb)[..., 1:]
    return tuple(np.moveaxis(((ab + 0.5) / c["tom"]).astype(int), -1, 0)), m, np.hypot(*np.moveaxis(ab, -1, 0)) > c["cinza"]


def _mancha(desenho, frente, _):
    """O tamanho da maior mancha de uma cor que não existe na frente."""
    c, lado = CFG["mancha"], round(1 / CFG["mancha"]["tom"])
    tons, m, _cor = _tons(frente)
    quantos = np.zeros((lado, lado))
    np.add.at(quantos, tuple(t[m] for t in tons), 1)
    existe = ndimage.maximum_filter(quantos > c["raro"], 3)
    tons, m, cor = _tons(desenho)
    manchas, quantas = ndimage.label(ndimage.binary_opening(m & cor & ~existe[tons]), np.ones((3, 3)))
    return float(max(np.bincount(manchas.ravel())[1:])) if quantas else 0.0


def _parado_de_frente(desenho, frente, direcao):
    """De lado, quanto a silhueta continua igual à da frente."""
    return 1 - vista.virou(desenho, frente) if direcao == "esquerda" else 0.0


MEDIDAS = {"rosto": _rosto, "cor": _troca_de_cor, "sobra": _sobra, "falta": _falta, "virar": _parado_de_frente, "mancha": _mancha}


def medir(desenho, frente, direcao):
    """Cada medida dividida pelo limite dela: acima de 1 é erro. Os dois desenhos têm o tamanho do boneco."""
    return {nome: conta(desenho, frente, direcao) / CFG[nome]["limite"][direcao] for nome, conta in MEDIDAS.items()}


def nota(desenho, frente, direcao):
    """De 0 a 1: chega a 1 quando nenhuma medida passa do limite."""
    return 1 / max(1, *medir(desenho, frente, direcao).values())


def avisos(desenho, frente, direcao):
    """O que a pessoa precisa olhar neste desenho, em frases curtas."""
    return [CFG[nome]["aviso"] for nome, valor in medir(desenho, frente, direcao).items() if valor > 1]
