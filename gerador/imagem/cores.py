"""Cores: paleta com degraus bem separados e contorno que acompanha a cor de dentro.

As contas são feitas em OKLab, um espaço em que distância igual parece diferença igual para o olho.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from ..erros import ErroDePedido

CFG = CONFIG["cores"]
INTENSIDADES = {i["id"]: i for i in CFG["intensidades"]}
_A = np.array([[.4122214708, .5363325363, .0514459929],
               [.2119034982, .6806995451, .1073969566],
               [.0883024619, .2817188376, .6299787005]])
_B = np.array([[.2104542553, .7936177850, -.0040720468],
               [1.9779984951, -2.4285922050, .4505937099],
               [.0259040371, .7827717662, -.8086757660]])
_AI, _BI = np.linalg.inv(_A), np.linalg.inv(_B)


def para_lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    return np.cbrt(c @ _A.T) @ _B.T


def para_rgb(lab):
    c = np.clip((lab @ _BI.T) ** 3 @ _AI.T, 0, 1)
    return np.round(np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255).astype(np.uint8)


def _d2(a, b):
    return ((a[:, None] - b[None]) ** 2).sum(-1)


def _d2_tom(a, b):
    """Como `_d2`, com o tom pesando mais que a claridade: pele clara não vira o branco da armadura."""
    peso = np.array([1, CFG["peso_do_tom"], CFG["peso_do_tom"]])
    return _d2(a * peso, b * peso)


def _juntar(tons, peso, n, perto):
    """Dos tons mais usados para os menos usados, fica só o que é diferente dos que já ficaram."""
    fica = []
    for j in np.argsort(-peso):
        if len(fica) < n and peso[j] > 0 and (not fica or _d2(tons[[j]], tons[fica]).min() > perto ** 2):
            fica.append(j)
    return tons[fica]


def paleta(rgb, n):
    """Até `n` tons em OKLab. Cor rara e viva (fogo, joia) ganha lugar; tons quase iguais viram um só."""
    rgb = rgb.reshape(-1, 3)
    c, grupo, quantos = np.unique(rgb >> 3, axis=0, return_inverse=True, return_counts=True)
    # a cor média de cada grupo, e não o meio da caixa, que pinta o cinza de verde ou de rosa
    media = np.stack([np.bincount(grupo.ravel(), rgb[:, k], len(c)) for k in range(3)], 1) / quantos[:, None]
    lab, peso = para_lab(media), np.sqrt(quantos)
    centros = [np.average(lab, axis=0, weights=quantos)]
    d = _d2_tom(lab, np.array(centros))[:, 0]
    while len(centros) < min(n, len(c)):
        centros.append(lab[(d * peso).argmax()])
        d = np.minimum(d, _d2_tom(lab, centros[-1][None])[:, 0])
    centros = np.array(centros)
    for _ in range(12):
        dono = _d2_tom(lab, centros).argmin(1)
        for j in np.unique(dono):
            q = dono == j
            centros[j] = np.average(lab[q], axis=0, weights=peso[q])
    dono = _d2_tom(lab, centros).argmin(1)
    for j in np.unique(dono):  # a média desbota: puxa cada tom para a cor que mais aparece no grupo
        q = np.nonzero(dono == j)[0]
        centros[j] = (centros[j] + 2 * lab[q[quantos[q].argmax()]]) / 3
    return _juntar(centros, np.bincount(dono, quantos, len(centros)), n, CFG["tons_iguais"])


def intensidade(ident=None):
    """Quanto as cores são puxadas: do opaco ao bem colorido. Sem escolha, vale a padrão."""
    if (ident or CFG["intensidade_padrao"]) not in INTENSIDADES:
        raise ErroDePedido("Essa opção de cor não existe.")
    return INTENSIDADES[ident or CFG["intensidade_padrao"]]


def realcar(rgb, m, i, passo):
    """Devolve ao desenho grande a cor e o contraste que se perdem na redução. `passo`: lado do pixel final."""
    lab = np.zeros(rgb.shape)
    lab[m] = para_lab(rgb[m])
    # detalhe: o que é mais escuro que a vizinhança escurece bem; o claro sobe pouco, para a pele não estourar
    raio, piso = passo * 1.3, max(.02, lab[m][:, 0].min(initial=1))  # nada fica mais preto que o contorno
    peso = np.maximum(ndimage.gaussian_filter(m.astype(np.float32), raio), 1e-3)
    d = lab[..., 0] - ndimage.gaussian_filter((lab[..., 0] * m).astype(np.float32), raio) / peso
    luz = lab[..., 0] + i["detalhe"] * np.where(d < 0, d, d * .35)
    z = luz - np.median(luz[m])
    lab[..., 0] = np.clip(luz - z + np.where(z < 0, z * i["contraste"], z) - i["escurece"], piso, .97)
    croma = np.hypot(lab[..., 1], lab[..., 2]) + 1e-6
    ganho = i["croma"]
    if ganho > 1:  # o que já nasce colorido, como a casca do pão, ganha menos cor
        ganho = 1 + (ganho - 1) * np.interp(croma, CFG["croma_que_basta"], (1, 0))
    alvo = np.minimum(croma * ganho, np.maximum(croma, CFG["croma_teto"]))
    lab[..., 1:] *= (alvo / croma)[..., None]
    novo = rgb.copy()
    novo[m] = para_rgb(lab[m])
    return novo


def abrir_escuros(tons, contorno):
    """Clareia o corpo escuro um pouco acima do contorno, para a forma não virar uma mancha preta."""
    k, r = para_lab(contorno), tons.copy()
    piso, teto = k[0], CFG["escuros_ate"]
    e = tons[:, 0] < teto
    if piso >= teto or not e.any():
        return r
    t = np.clip((tons[e, 0] - CFG["preto"]) / (teto - CFG["preto"]), 0, 1)
    r[e, 0] = piso + t ** .7 * (teto - piso)
    # cinza e preto puxam para a cor do contorno; cor viva continua como é
    cinza = np.clip(1 - np.hypot(tons[e, 1], tons[e, 2]) / .05, 0, 1)
    puxa = ((1 - t) * cinza * CFG["tinta_nos_escuros"])[:, None]
    r[e, 1:] = r[e, 1:] * (1 - puxa) + k[1:] * puxa
    return r


def contornar(sprites, contorno, n):
    """Pinta a borda de cada sprite: escura no corpo, e um tom mais fundo da própria cor onde há luz ou fogo."""
    k, bordas, alvos = para_lab(contorno), [], []
    for s in sprites:
        op = s[..., 3] > 0
        b = beirada(op)
        b &= np.any(_vizinhos(op & ~b), axis=0)  # parte fina, sem miolo, fica com a própria cor: senão vira um risco preto
        t = para_lab(s[b][:, :3])
        croma, matiz = np.hypot(t[:, 1], t[:, 2]), np.arctan2(t[:, 2], t[:, 1])
        luz = (t[:, 0] > CFG["luz_clara"]) & (croma > CFG["luz_viva"])
        quente = np.abs(matiz) < 2  # amarelo e laranja escurecem para o vermelho; ciano continua ciano
        m = np.where(luz & quente, matiz * .55, matiz)
        cr = np.where(luz, croma * .95, np.minimum(np.clip(croma - .02, 0, None) * .27, .03))
        lab = np.stack([np.where(luz, np.minimum(t[:, 0] * .72, .56), k[0]), cr * np.cos(m), cr * np.sin(m)], -1)
        lab[~luz, 1:] += (k[1:] * (1 - .4 * np.clip(croma / .1, 0, 1))[:, None])[~luz]
        bordas.append(b)
        alvos.append(lab)
    todos = np.concatenate(alvos)
    if not len(todos):
        return
    u, quantos = np.unique(np.round(todos, 3), axis=0, return_counts=True)
    tons = _juntar(u, quantos, n, CFG["tons_iguais"])
    for s, b, a in zip(sprites, bordas, alvos):
        s[b, :3] = para_rgb(tons)[_d2(a, tons).argmin(1)]


def quanto_mudou(agora, antes):
    """Que parte dos pixels trocou de cor de verdade. Ficar mais claro ou mais escuro não conta."""
    d = para_lab(agora) - para_lab(antes)
    return float((np.hypot(d[:, 1], d[:, 2]) > CFG["cor_trocada"]).mean())


def igualar_claridade(rgb, amostra, modelo):
    """Clareia ou escurece `rgb` até a média de `amostra` chegar na de `modelo`. Preto e branco ficam no lugar."""
    lab, luz, alvo = para_lab(rgb), np.clip(para_lab(amostra)[:, 0], 0, 1), para_lab(modelo)[:, 0].mean()
    menor, maior = .3, 3.
    for _ in range(20):
        curva = (menor + maior) / 2
        menor, maior = (curva, maior) if (luz ** curva).mean() > alvo else (menor, curva)
    antes = np.clip(lab[:, 0], 0, 1)
    lab[:, 0] = antes ** curva
    lab[:, 1:] *= np.clip(lab[:, 0] / np.maximum(antes, .05), 0, CFG["croma_ao_clarear"])[:, None]
    return para_rgb(lab)


def _vizinhos(a):
    """O mapa visto por cada um dos oito vizinhos."""
    p = np.pad(a, ((1, 1), (1, 1)) + ((0, 0),) * (a.ndim - 2))
    h, w = a.shape[:2]
    return [p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]


def beirada(op):
    """Pixels do sprite que encostam no fundo por cima, por baixo ou pelos lados."""
    p = np.pad(op, 1)
    return op & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])


def suavizar_borda(rgb, op):
    """Troca o contorno preto por um tom fundo da cor vizinha, mais claro no lado da luz (em cima e à esquerda)."""
    c, lab = CFG["borda"], np.zeros(rgb.shape)
    lab[op] = para_lab(rgb[op])
    b = beirada(op)
    dentro = op & ~b
    peso = sum(v.astype(float) for v in _vizinhos(dentro))
    media = sum(_vizinhos(lab * dentro[..., None])) / np.maximum(peso, 1)[..., None]
    p = np.pad(op, 1)
    na_luz = ~(p[:-2, 1:-1] & p[1:-1, :-2])
    troca = b & (peso > 0) & (lab[..., 0] < c["escura"]) & (media[..., 0] > lab[..., 0])
    quanto = np.where(na_luz, c["luz"], c["sombra"])[..., None]
    novo = lab + (media - lab) * quanto * np.array([1, c["cor"], c["cor"]])
    pronto = rgb.copy()
    pronto[troca] = para_rgb(novo[troca])
    return pronto


def pintar(sprites, n, i=None):
    """Dá aos sprites a intensidade pedida e uma paleta só, de até `n` cores."""
    prontos = [np.array(s.convert("RGBA")) for s in sprites]
    corpos = [a[..., 3] > 0 for a in prontos]
    if i:
        leve = i | {"detalhe": i["detalhe"] * CFG["detalhe_no_sprite"]}
        for a, m in zip(prontos, corpos):
            a[..., :3] = suavizar_borda(realcar(a[..., :3], m, leve, 1), m)
    tons = paleta(np.concatenate([a[m][:, :3] for a, m in zip(prontos, corpos)]), n)
    for a, m in zip(prontos, corpos):
        a[m, :3] = para_rgb(tons)[mais_perto(a[m][:, :3], tons)]
        a[~m] = 0
    return [Image.fromarray(a) for a in prontos]


def pintar_liso(sprite, i=None):
    """A intensidade pedida em um desenho que não é pixel art: sem paleta e sem mexer na borda."""
    if not i:
        return sprite
    a = np.array(sprite.convert("RGBA"))
    a[..., :3] = realcar(a[..., :3], a[..., 3] > 0, i, 1)
    return Image.fromarray(a)


def mais_perto(rgb, tons):
    """Índice do tom mais parecido com cada cor."""
    c, i = np.unique(rgb.reshape(-1, 3) >> 2, axis=0, return_inverse=True)
    return _d2_tom(para_lab(c * 4 + 2), tons).argmin(1)[i.ravel()]
