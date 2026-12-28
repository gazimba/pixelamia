"""Olhos e boca de quem olha para a frente ou para o lado, desenhados de propósito no tamanho do sprite.

No desenho grande o olho é bonito, mas só tem uns poucos pixels do sprite: a redução comum corta ele no meio. Aqui o programa
acha os olhos no desenho grande e desenha cada um limpo, no lugar certo e com as cores dele.
"""
from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from .cores import para_lab, para_rgb

CFG = CONFIG["rosto"]


@dataclass
class Olhos:
    """Medidas em pixels do desenho grande: topo, começo de cada olho e tamanho deles. De lado, é um olho só."""
    y: float
    xs: tuple
    altura: float
    largura: float


def _soma(mapa):
    """Função que diz quanto do retângulo (y, x, altura, largura) o mapa ocupa, de 0 a 1."""
    t = np.pad(mapa.astype(float).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return lambda y, x, h, w: (t[y + h, x + w] - t[y, x + w] - t[y + h, x] + t[y, x]) / (h * w)


def _amostra(rgb, m, passo, parte):
    """A `parte` de cima da figura, onde fica a cabeça, com `pontos` amostras por pixel do sprite."""
    q = passo / CFG["pontos"]
    ys, xs = np.nonzero(m)
    y0, x0 = ys.min(), xs.min()
    linhas = (y0 + (np.arange(int(np.ptp(ys) * parte / q)) + 0.5) * q).astype(int)
    colunas = (x0 + (np.arange(int(np.ptp(xs) / q)) + 0.5) * q).astype(int)
    onde = np.ix_(linhas, colunas)
    return para_lab(rgb[onde].reshape(-1, 3)).reshape(len(linhas), len(colunas), 3), m[onde], y0, x0, q


def _mapas(lab, dentro, tom):
    """Onde há escuro, branco do olho e pele deste tom na cabeça, como funções de `_soma`."""
    luz, croma = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
    pele = (luz > tom["pele"][0]) & (luz < tom["pele"][1]) & (lab[..., 1] > 0.004) & (lab[..., 2] > 0.004) & (croma < 0.13)
    return [_soma(x & dentro) for x in (luz < tom["escuro"], (luz > 0.86) & (croma < 0.035), pele)]


def achar_olhos(rgb, m, passo, tom, parte=CFG["cabeca"]):
    """O par de olhos: duas janelas espelhadas, com escuro e branco dentro e pele embaixo e no meio. None se não houver."""
    lab, dentro, y0, x0, q = _amostra(rgb, m, passo, parte)
    escuro, branco, pele = _mapas(lab, dentro, tom)
    (h, w), p = CFG["janela"], CFG["pesos"]
    alto, largo = dentro.shape

    def serve(y, x):
        return CFG["escuro_minimo"] < escuro(y, x, h, w) < CFG["escuro_maximo"] and pele(y + h + 1, x, 5, w) > CFG["pele_embaixo"]

    melhor, nota = None, CFG["nota_minima"]
    for y in range(h, alto - h - 6):
        xs = [x for x in range(largo - w) if serve(y, x)]
        for x in xs:
            for x2 in xs:
                if not CFG["distancia"][0] <= x2 - x <= CFG["distancia"][1]:
                    continue
                entre = pele(y, x + w, h, x2 - x - w)
                if entre < CFG["pele_entre"]:
                    continue
                if min(branco(y, x, h, w), branco(y, x2, h, w)) < tom["branco"]:
                    continue
                a, b = lab[y:y + h, x:x + w], lab[y:y + h, x2:x2 + w][:, ::-1]
                agora = (p["escuro"] * min(escuro(y, x, h, w), escuro(y, x2, h, w)) + entre
                         + p["branco"] * min(0.35, branco(y, x, h, w) + branco(y, x2, h, w))
                         + p["embaixo"] * (pele(y + h + 1, x, 5, w) + pele(y + h + 1, x2, 5, w))
                         - p["diferenca"] * np.linalg.norm(a - b, axis=-1).mean())
                if agora > nota:
                    melhor, nota = Olhos(y0 + y * q, (x0 + x * q, x0 + x2 * q), h * q, w * q), agora
    return melhor


def achar_olho_de_lado(rgb, m, passo, tom, parte=CFG["cabeca"]):
    """O olho de quem olha para a esquerda: perto da frente do rosto, com pele embaixo e dos lados. None se não houver."""
    lab, dentro, y0, x0, q = _amostra(rgb, m, passo, parte)
    escuro, branco, pele = _mapas(lab, dentro, tom)
    c, p = CFG["perfil"], CFG["perfil"]["pesos"]
    h, w = c["janela"]
    alto, largo = dentro.shape
    y, x = np.meshgrid(np.arange(h, alto - h - 6), np.arange(4, largo - w - 8), indexing="ij")
    if not y.size:
        return None
    colunas = np.arange(largo)
    comeco = np.maximum.accumulate(np.where(dentro, -1, colunas), 1) + 1  # onde a figura começa: um cajado na frente não conta
    ate_a_frente = (x - comeco[y, x]) / CFG["pontos"]
    embaixo, atras, na_frente = pele(y + h + 1, x, 4, w), pele(y + 2, x + w + 1, h - 2, 6), pele(y + 2, x - 4, h - 2, 4)
    tem = escuro(y, x, h, w)
    nota = (p["escuro"] * tem + p["branco"] * np.minimum(0.3, branco(y, x, h, w)) + p["embaixo"] * embaixo + p["atras"] * atras
            + p["na_frente"] * na_frente - p["longe"] * ate_a_frente)
    serve = ((branco(y, x, h, w) >= tom["branco"]) & (tem > CFG["escuro_minimo"]) & (tem < CFG["escuro_maximo"])
             & (embaixo > CFG["pele_embaixo"]) & (atras + na_frente > c["pele_dos_lados"]) & (ate_a_frente < c["ate_a_frente"]))
    if not serve.any():
        return None
    j, i = np.unravel_index(np.where(serve, nota, -np.inf).argmax(), nota.shape)
    return Olhos(y0 + y[j, i] * q, (x0 + x[j, i] * q,), h * q, w * q)


def _lado_do_nariz(o):
    """De onde até onde olhar em cada olho: o canto de fora muitas vezes já é cabelo, e a cor dele viraria a da íris."""
    if len(o.xs) == 1:
        return [(int(o.xs[0]), int(o.xs[0] + o.largura))]
    sobra = o.largura * (1 - CFG["iris_para_dentro"])
    return [(int(o.xs[0] + sobra), int(o.xs[0] + o.largura)), (int(o.xs[1]), int(o.xs[1] + o.largura - sobra))]


def _tintas(rgb, o, passo, tom):
    """Cores tiradas do desenho: pele em volta do nariz, traço dos cílios e cor da íris."""
    fim, meio = int(o.y + o.altura), (o.xs[0] + o.xs[-1] + o.largura) / 2
    abaixo = np.median(rgb[fim + 3:int(fim + passo), int(o.xs[0]):int(o.xs[-1] + o.largura)].reshape(-1, 3), 0)
    olho = np.concatenate([rgb[int(o.y):fim, de:ate].reshape(-1, 3) for de, ate in _lado_do_nariz(o)])
    traco = np.percentile(olho[para_lab(olho)[:, 0] < tom["escuro"] + 0.03], 15, axis=0)
    pele = abaixo
    if len(o.xs) > 1:  # debaixo dos olhos pode haver bochecha rosada; em volta do nariz e da boca está o tom do rosto
        rosto = rgb[fim:int(fim + CFG["pele_ate"] * passo), int(meio - 3 * passo):int(meio + 3 * passo)].reshape(-1, 3)
        rosto = rosto[np.abs(rosto - abaixo).max(-1) < CFG["perto_da_pele"]]
        pele = np.median(rosto, 0) if len(rosto) else abaixo
    return pele, traco, _iris(rgb, o, pele)


def _iris(rgb, o, pele):
    """A cor viva no miolo dos olhos. O rosa e o roxo apagado ali são sombra da pele e cabelo."""
    c = CFG["iris"]
    y, fim = (int(o.y + o.altura * x) for x in c["altura"])
    olho = np.concatenate([rgb[y:fim, de:ate].reshape(-1, 3) for de, ate in _lado_do_nariz(o)])
    lab, lab_pele = para_lab(olho), para_lab(pele[None])[0]
    matiz, croma = np.arctan2(lab[:, 2], lab[:, 1]), np.hypot(lab[:, 1], lab[:, 2])
    da_sombra = (matiz > c["sombra"][0]) & (matiz < c["sombra"][1]) & ((matiz > c["roxo_ate"]) | (croma < c["roxo_vivo"]))
    longe = np.hypot(np.hypot(lab[:, 1] - lab_pele[1], lab[:, 2] - lab_pele[2]), (lab[:, 0] - lab_pele[0]) / 2) > c["longe_da_pele"]
    viva = olho[(lab[:, 0] > c["claridade"][0]) & (lab[:, 0] < c["claridade"][1]) & (croma > c["croma"]) & longe & ~da_sombra]
    return np.median(viva, 0) * c["tom"] if len(viva) >= c["pontos"] else np.array(c["sem_cor"], float)


def _boca(rgb, o, passo, pele, linha_do_sprite):
    """Linha do sprite onde a boca aparece no desenho, ou None (barba, máscara ou boca pequena demais)."""
    meio = (o.xs[0] + o.xs[-1] + o.largura) / 2
    base = o.y + o.altura
    for n in range(CFG["boca"]["ate"], CFG["boca"]["de"] - 1, -1):  # de baixo para cima: o nariz fica antes dela
        y = int(base + n * passo / 2)
        faixa = rgb[y:int(y + passo / 2), int(meio - passo):int(meio + passo)].astype(float)
        risco = (pele - faixa).mean(-1) > CFG["boca"]["risco"]
        volta = rgb[int(y + passo / 2):int(y + passo), int(meio - passo):int(meio + passo)].astype(float)
        if risco.any(0).mean() > CFG["boca"]["largura"] and np.abs(np.median(volta, (0, 1)) - pele).max() < CFG["perto_da_pele"]:
            return int(linha_do_sprite(y + passo / 4))
    return None


def _molde(altura):
    """Desenho do olho para um personagem com `altura` pixels, de fora para dentro do rosto (de lado, da frente para trás)."""
    return next(x for x in CFG["moldes"] if altura <= x["ate"])


class _Grade:
    """O sprite e o pedaço do desenho grande que virou cada pixel dele."""

    def __init__(self, sprite, rgb, origem, passo):
        self.pixels, self.rgb, self.origem, self.passo = np.asarray(sprite).copy(), rgb, origem, passo

    def linha(self, y):
        return (y - self.origem[0]) / self.passo + 1

    def coluna(self, x):
        return (x - self.origem[1]) / self.passo + 1

    def cabe(self, topo, esquerda, alto, largo):
        """Se o retângulo está todo dentro da figura."""
        a = self.pixels
        dentro = topo >= 1 and esquerda >= 1 and topo + alto < a.shape[0] and esquerda + largo < a.shape[1]
        return dentro and bool(a[topo:topo + alto, esquerda:esquerda + largo, 3].all())

    def limpar(self, quais, pele):
        """O que era pele no desenho e a redução deixou escuro ou branco volta a ser pele."""
        p = self.passo
        for j, i in quais:
            y, x = self.origem[0] + (j - 1) * p, self.origem[1] + (i - 1) * p
            pedaco = self.rgb[int(max(0, y)):int(y + p), int(max(0, x)):int(x + p)].reshape(-1, 3)
            if self.pixels[j, i, 3] and np.abs(np.median(pedaco, 0) - pele).max() < CFG["perto_da_pele"]:
                self.pixels[j, i, :3] = pele

    def tirar_claros(self, quais, pele):
        """Sobra do branco do olho em volta do que foi desenhado vira pele."""
        luz = para_lab(pele[None])[0, 0] + CFG["sobra_do_branco"]
        for j, i in quais:
            if self.pixels[j, i, 3] and para_lab(self.pixels[j, i, :3][None])[0, 0] > luz:
                self.pixels[j, i, :3] = pele


def _de_frente(g, o, molde, cores, medida):
    """Os dois olhos e a boca. Falso se eles não cabem na figura: o que foi achado não era um rosto."""
    linhas, pele = molde["linhas"], cores["pele"]
    alto, largo = len(linhas), len(linhas[0])
    centros = [g.coluna(x + o.largura / 2) for x in o.xs]
    vao = max(largo + 1, round(centros[1] - centros[0]))
    topo, esquerdo = round(g.linha(o.y + o.altura / 2) - alto / 2), round((sum(centros) - vao - largo) / 2)
    direito = esquerdo + vao
    if not g.cabe(topo, esquerdo, alto, vao + largo):
        return False
    g.limpar([(j, i) for j in range(topo, topo + alto) for i in range(esquerdo + largo, direito)]
             + [(topo + alto, i) for i in range(esquerdo - 1, direito + largo + 1)], pele)
    g.tirar_claros([(j, i) for j in range(topo, topo + alto + 2) for a in (esquerdo, direito) for i in range(a - 1, a + largo + 1)], pele)
    for j, linha in enumerate(linhas):
        for i, letra in enumerate(linha):
            g.pixels[topo + j, [esquerdo + i, direito + largo - 1 - i], :3] = cores[letra]
    boca = _boca(g.rgb, o, medida, pele, g.linha)
    if boca is not None and boca > topo + alto:
        x = round((sum(centros) - molde["boca"]) / 2)
        g.pixels[boca, x:x + molde["boca"], :3] = pele * CFG["boca"]["tom"]
    return True


def _de_lado(g, o, molde, cores, _):
    linhas = molde["perfil"]
    alto, largo = len(linhas), len(linhas[0])
    topo = round(g.linha(o.y + o.altura / 2) - alto / 2)
    esquerda = round(g.coluna(o.xs[0] + o.largura / 2) - largo / 2)
    if not g.cabe(topo, esquerda - 1, alto, largo + 1):
        return False
    g.limpar([(j, i) for j in range(topo, topo + alto + 1) for i in range(esquerda - 1, esquerda + largo + 1)], cores["pele"])
    for j, linha in enumerate(linhas):
        for i, letra in enumerate(linha):
            g.pixels[topo + j, esquerda + i, :3] = cores[letra]
    return True


VISTAS = {"frente": (achar_olhos, _de_frente), "lado": (achar_olho_de_lado, _de_lado)}


def corar(rgb, m, vista):
    """Pele tão clara que viraria o branco da roupa ganha um tom de pele. Só no rosto: cabelo branco e armadura ficam como estão."""
    if vista not in VISTAS:
        return rgb
    c, (ys, xs) = CFG["pele_palida"], np.nonzero(m)
    (de, ate), alto = c["meio"][vista], int(np.ptp(ys) * CFG["cabeca"])
    cabeca = np.s_[ys.min():ys.min() + alto, xs.min():xs.max() + 1]
    dentro, lab = m[cabeca], para_lab(rgb[cabeca])
    croma = np.hypot(lab[..., 1], lab[..., 2])
    palida = dentro & (lab[..., 0] > c["claridade"]) & (croma > c["croma"][0]) & (croma < c["croma"][1]) & (lab[..., 2] > c["amarelo"])
    rosada = dentro & (lab[..., 0] > 0.6) & (lab[..., 1] > 0.03) & (croma < 0.13)  # sombra e bochecha
    partes, n = ndimage.label(ndimage.binary_opening(palida, iterations=2))
    pele = np.zeros(dentro.shape, bool)
    colunas = np.nonzero(dentro[:alto // 2].any(0))[0]
    for i in range(1, n + 1):
        parte = partes == i
        y, x = (np.mean(v) for v in np.nonzero(parte))
        no_meio = de < (x - colunas[0]) / np.ptp(colunas) < ate and y > c["abaixo_de"] * alto
        if not no_meio or parte.sum() < c["area"] * np.ptp(ys) ** 2:
            continue
        volta = ndimage.binary_dilation(parte, iterations=6) & ~parte
        if rosada[volta].mean() > c["rosada"]:
            pele |= ndimage.binary_dilation(parte, iterations=4) & dentro & (lab[..., 0] > c["claridade"])
    if not pele.any():
        return rgb
    alvo, novo = np.array(c["vira"]), rgb.copy()
    lab[pele, 0] = alvo[0] + (lab[pele, 0] - np.median(lab[pele, 0])) * c["relevo"]
    lab[pele, 1:] = alvo[1:]
    novo[cabeca][pele] = para_rgb(lab[pele])
    return novo


def _mancha_de_pele(lab, dentro):
    """A maior mancha com cor de pele na cabeça do sprite. A pele clara vale antes, porque chapéu de couro tem a cor da escura."""
    c, croma = CFG["risco_fino"], np.hypot(lab[..., 1], lab[..., 2])
    for tom in CFG["tons_de_pele"]:
        de, ate = tom["pele"]
        pele = dentro & (lab[..., 0] > de) & (lab[..., 0] < ate) & (lab[..., 1] > 0.004) & (lab[..., 2] > 0.004) & (croma < c["croma"])
        partes, n = ndimage.label(pele)
        tamanhos = np.bincount(partes.ravel())[1:]
        if n and tamanhos.max() >= c["menor"]:
            return partes == tamanhos.argmax() + 1
    return np.zeros(dentro.shape, bool)


def _com_nariz_e_boca(sprite, rgb, origem, passo):
    """Nariz e boca são riscos mais finos que um pixel do sprite, e a cor que mais aparece ali é a pele. Aqui eles voltam."""
    c, a = CFG["risco_fino"], np.asarray(sprite).copy()
    alto = int(a.shape[0] * CFG["cabeca"])
    lab = para_lab(a[:alto, :, :3])
    pele = _mancha_de_pele(lab, a[:alto, :, 3] > 0)
    for j, i in np.argwhere(ndimage.binary_erosion(pele, np.ones((3, 3)))):
        if np.ptp(lab[j - 1:j + 2, i - 1:i + 2, 0]) > c["vizinhos"]:
            continue  # beirada da sombra ou do cabelo
        y, x = origem[0] + (j - 1) * passo, origem[1] + (i - 1) * passo
        pedaco = rgb[int(max(0, y)):int(y + passo), int(max(0, x)):int(x + passo)].reshape(-1, 3)
        escuro = para_lab(pedaco)[:, 0] < lab[j, i, 0] - c["mais_escuro"]
        if escuro.mean() > c["parte"]:
            a[j, i, :3] = np.median(pedaco[escuro], 0) * c["tom"]
    return Image.fromarray(a)


def _procurar(achar, rgb, m, altura, parte, alturas):
    """Cada par (ou olho, de lado) que pode ser o dele, com o tom da pele e a escala em que foi achado. O tom claro vale antes."""
    for tom in CFG["tons_de_pele"]:
        for de in alturas:
            o = achar(rgb, m, altura / de, tom, parte)
            if o:
                yield o, tom, altura / de


def desenhar(sprite, rgb, m, origem, passo, vista="frente", adulto=False):
    """O sprite com o rosto refeito, ou o próprio sprite se não achar os olhos. `vista`: "frente" ou "lado" (olhando para a esquerda).

    `origem`: (y, x) do desenho grande que caiu no pixel (1, 1) do sprite. `adulto`: a cabeça é pequena para a altura do corpo.
    """
    if vista not in VISTAS:  # de costas não há rosto
        return sprite
    achar, pintar = VISTAS[vista]
    altura, proprio = np.ptp(np.nonzero(m)[0]), sprite
    # os olhos são achados na mesma escala em qualquer tamanho de sprite
    parte, alturas = (CFG["adulto"]["cabeca"], CFG["adulto"]["alturas_de_medida"]) if adulto else (CFG["cabeca"], [CFG["altura_de_medida"]])
    if altura / passo > CFG["sem_molde_acima_de"]:  # cabe o rosto do próprio desenho, com nariz e expressão
        proprio = _com_nariz_e_boca(sprite, rgb, origem, passo)
        if not adulto:
            return proprio
    for o, tom, medida in _procurar(achar, rgb, m, altura, parte, alturas):
        pele, traco, iris = _tintas(rgb, o, medida, tom)
        cores = {"pele": pele, "P": pele, "T": traco, "I": iris, "B": np.multiply(CFG["branco"], tom["tom_do_branco"]),
                 "S": np.multiply(CFG["branco_na_sombra"], tom["tom_do_branco"])}
        g = _Grade(sprite, rgb, origem, passo)
        if pintar(g, o, _molde(altura / passo), cores, medida):
            return Image.fromarray(g.pixels)
    return proprio
