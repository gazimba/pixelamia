"""Limpeza de personagens: fecha buraquinhos do fundo e tira pixels claros soltos, que no sprite viram pontos brancos."""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

from ..configuracao import CONFIG
from .cores import para_lab

CFG = CONFIG["limpeza"]


def fechar_vaos(rgb, m, manchas):
    """Pinta com a cor do traço os vãos pequenos entre o braço e o corpo, onde aparece o fundo do desenho.

    Só abaixo da cabeça, para não apagar o branco dos olhos. `manchas`: função que numera pedaços separados.
    """
    c = CFG["vaos"]
    linhas = np.nonzero(m.sum(1) > 3)[0]
    if not len(linhas):
        return rgb
    fundo = np.median(rgb[~m], 0) if (~m).any() else np.array([255, 255, 255])
    longe = np.sqrt(((rgb.astype(float) - fundo) ** 2).sum(-1))
    livre = m & (longe < c["perto_do_fundo"])
    livre[:int(linhas[0] + np.ptp(linhas) * c["abaixo_de"])] = False
    escuro = rgb @ [0.299, 0.587, 0.114] < c["traco_escuro"]
    numeros, saida = manchas(livre), rgb.copy()
    quais, tamanhos = np.unique(numeros[livre], return_counts=True)
    for n in quais[tamanhos >= c["menor"]]:
        ys, xs = np.nonzero(numeros == n)
        perto = np.s_[max(0, ys.min() - 5):ys.max() + 6, max(0, xs.min() - 5):xs.max() + 6]
        vao = numeros[perto] == n
        cheio = np.asarray(Image.fromarray(vao.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))) > 0
        volta = cheio & ~vao
        if escuro[perto][volta].mean() > c["cercado"] and (longe[perto][vao] < 14).mean() > c["puro"]:
            # leva junto a beirada borrada, que também sairia clara
            saida[perto][cheio & (longe[perto] < 150)] = np.median(rgb[perto][volta & escuro[perto]], 0)
    return saida


def tirar_soltos(sprite):
    """Troca pela cor do vizinho mais próxima cada pixel diferente de todos os vizinhos, se ele for claro e sem cor ou se estiver
    no meio de uma área lisa."""
    c, a = CFG["soltos"], np.asarray(sprite).copy()
    dentro = np.pad(a[..., 3] > 0, 1)
    lab = np.zeros((*dentro.shape, 3))
    lab[dentro] = para_lab(np.pad(a, ((1, 1), (1, 1), (0, 0)))[dentro][:, :3])
    claros = (lab[..., 0] > c["claro"]) & (np.hypot(lab[..., 1], lab[..., 2]) < c["sem_cor"])
    for y, x in np.argwhere(dentro):
        volta = [(y + j, x + i) for j in (-1, 0, 1) for i in (-1, 0, 1) if (j or i) and dentro[y + j, x + i]]
        if not volta:
            continue
        vizinhos = np.array([lab[p] for p in volta])
        longe = np.linalg.norm(vizinhos - lab[y, x], axis=-1)
        if longe.min() <= c["diferente"]:
            continue
        iguais = np.linalg.norm(vizinhos - np.median(vizinhos, 0), axis=-1) < c["diferente"]
        if (claros[y, x] and longe.min() > c["parecido"]) or iguais.sum() >= c["area_lisa"]:
            j, i = volta[int(np.argmin(longe))]
            a[y - 1, x - 1] = np.asarray(sprite)[j - 1, i - 1]
    return Image.fromarray(a)


def tirar_pontos_escuros(sprite):
    """Apaga riscos e rebites que viraram pontinhos escuros no meio de uma parte clara. Só serve de costas: de frente seriam olhos."""
    c, a = CFG["pontos_escuros"], np.asarray(sprite).copy()
    dentro, luz = a[..., 3] > 0, np.zeros(a.shape[:2])
    luz[dentro] = para_lab(a[dentro][:, :3])[:, 0]
    todos = np.ones((3, 3), bool)
    pontos, n = ndimage.label(dentro & (luz < c["escuro"]), todos)
    for ponto in (pontos == i for i in range(1, n + 1)):
        volta = ndimage.binary_dilation(ponto, todos) & ~ponto
        if ponto.sum() > c["maior"] or not dentro[volta].all() or luz[volta].min() < c["claro"]:
            continue
        cores, quantos = np.unique(a[volta], axis=0, return_counts=True)
        a[ponto] = cores[quantos.argmax()]
    return Image.fromarray(a)
