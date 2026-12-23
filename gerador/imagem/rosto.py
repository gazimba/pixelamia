"""Olhos e boca de quem olha para a frente, desenhados de propósito no tamanho do sprite.

No desenho grande o olho é bonito, mas só tem uns poucos pixels do sprite: a redução comum corta ele no meio. Aqui o programa
acha o par de olhos no desenho grande e desenha cada um limpo, no lugar certo e com as cores dele.
"""
from dataclasses import dataclass

import numpy as np
from PIL import Image

from ..configuracao import CONFIG
from .cores import para_lab

CFG = CONFIG["rosto"]


@dataclass
class Olhos:
    """Medidas em pixels do desenho grande: topo, começo de cada olho e tamanho deles."""
    y: float
    esquerdo: float
    direito: float
    altura: float
    largura: float


def _soma(mapa):
    """Função que diz quanto do retângulo (y, x, altura, largura) o mapa ocupa, de 0 a 1."""
    t = np.pad(mapa.astype(float).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return lambda y, x, h, w: (t[y + h, x + w] - t[y, x + w] - t[y + h, x] + t[y, x]) / (h * w)


def _amostra(rgb, m, passo):
    """A parte da figura onde fica a cabeça, com `pontos` amostras por pixel do sprite."""
    q = passo / CFG["pontos"]
    ys, xs = np.nonzero(m)
    y0, x0 = ys.min(), xs.min()
    linhas = (y0 + (np.arange(int(np.ptp(ys) * CFG["cabeca"] / q)) + 0.5) * q).astype(int)
    colunas = (x0 + (np.arange(int(np.ptp(xs) / q)) + 0.5) * q).astype(int)
    onde = np.ix_(linhas, colunas)
    return para_lab(rgb[onde].reshape(-1, 3)).reshape(len(linhas), len(colunas), 3), m[onde], y0, x0, q


def achar_olhos(rgb, m, passo):
    """O par de olhos: duas janelas espelhadas, com escuro e branco dentro e pele embaixo e no meio. None se não houver."""
    lab, dentro, y0, x0, q = _amostra(rgb, m, passo)
    luz, croma = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
    escuro = _soma((luz < CFG["escuro"]) & dentro)
    branco = _soma((luz > 0.86) & (croma < 0.035) & dentro)
    pele = _soma((luz > 0.62) & (lab[..., 1] > 0.004) & (lab[..., 2] > 0.004) & (croma < 0.13) & dentro)
    (h, w), p = CFG["janela"], CFG["pesos"]
    alto, largo = luz.shape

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
                a, b = lab[y:y + h, x:x + w], lab[y:y + h, x2:x2 + w][:, ::-1]
                agora = (p["escuro"] * min(escuro(y, x, h, w), escuro(y, x2, h, w)) + entre
                         + p["branco"] * min(0.35, branco(y, x, h, w) + branco(y, x2, h, w))
                         + p["embaixo"] * (pele(y + h + 1, x, 5, w) + pele(y + h + 1, x2, 5, w))
                         - p["diferenca"] * np.linalg.norm(a - b, axis=-1).mean())
                if agora > nota:
                    melhor, nota = Olhos(y0 + y * q, x0 + x * q, x0 + x2 * q, h * q, w * q), agora
    return melhor


def _tintas(rgb, o, passo):
    """Cores tiradas do desenho: pele logo abaixo dos olhos, traço dos cílios e cor da íris."""
    y, fim = int(o.y), int(o.y + o.altura)
    pele = np.median(rgb[fim + 3:int(fim + passo), int(o.esquerdo):int(o.direito + o.largura)].reshape(-1, 3), 0)
    olho = np.concatenate([rgb[y:fim, int(x):int(x + o.largura)].reshape(-1, 3) for x in (o.esquerdo, o.direito)])
    lab, lab_pele = para_lab(olho), para_lab(pele[None])[0]
    tom = np.arctan2(lab[:, 2], lab[:, 1]) - np.arctan2(lab_pele[2], lab_pele[1])
    escuro = olho[lab[:, 0] < CFG["escuro"] + 0.03]
    quais = (lab[:, 0] > 0.2) & (lab[:, 0] < 0.6) & (np.abs(tom) > 0.6)
    iris, croma = olho[quais], np.hypot(lab[quais, 1], lab[quais, 2])
    # a parte mais viva: a média puxaria para o preto da pupila
    iris = np.median(iris[croma >= np.quantile(croma, CFG["iris_viva"])] if len(iris) > 40 else escuro, 0)
    return pele, np.percentile(escuro, 15, axis=0), np.clip(iris * CFG["brilho_da_iris"] + 12, 0, 255)


def _boca(rgb, o, passo, pele, celula):
    """Linha do sprite onde a boca aparece no desenho, ou None (barba, máscara ou boca pequena demais)."""
    meio = (o.esquerdo + o.direito + o.largura) / 2
    base = o.y + o.altura
    for n in range(CFG["boca"]["ate"], CFG["boca"]["de"] - 1, -1):  # de baixo para cima: o nariz fica antes dela
        y = int(base + n * passo / 2)
        faixa = rgb[y:int(y + passo / 2), int(meio - passo):int(meio + passo)].astype(float)
        risco = (pele - faixa).mean(-1) > CFG["boca"]["risco"]
        volta = rgb[int(y + passo / 2):int(y + passo), int(meio - passo):int(meio + passo)].astype(float)
        if risco.any(0).mean() > CFG["boca"]["largura"] and np.abs(np.median(volta, (0, 1)) - pele).max() < CFG["perto_da_pele"]:
            return int(celula(y + passo / 4))
    return None


def _molde(altura):
    """Desenho do olho para um personagem com `altura` pixels, de fora para dentro do rosto."""
    return next(x for x in CFG["moldes"] if altura <= x["ate"])


def desenhar(sprite, rgb, m, origem, passo):
    """O sprite com os olhos e a boca refeitos, ou o próprio sprite se não achar o par de olhos.

    `origem`: (y, x) do desenho grande que caiu no pixel (1, 1) do sprite.
    """
    altura = np.ptp(np.nonzero(m)[0])
    medida = altura / CFG["altura_de_medida"]  # os olhos são achados na mesma escala em qualquer tamanho de sprite
    o = achar_olhos(rgb, m, medida)
    if o is None:
        return sprite
    a = np.asarray(sprite).copy()
    pele, traco, iris = _tintas(rgb, o, medida)
    tintas = {"T": traco, "I": iris, "B": CFG["branco"], "S": CFG["branco_na_sombra"]}
    molde = _molde(altura / passo)
    linhas, largo = molde["linhas"], len(molde["linhas"][0])
    alto = len(linhas)

    def pedaco(j, i):
        y, x = origem[0] + (j - 1) * passo, origem[1] + (i - 1) * passo
        return rgb[int(max(0, y)):int(y + passo), int(max(0, x)):int(x + passo)].reshape(-1, 3)

    centro_y = (o.y + o.altura / 2 - origem[0]) / passo + 1
    centros = [(x + o.largura / 2 - origem[1]) / passo + 1 for x in (o.esquerdo, o.direito)]
    vao = max(largo + 1, round(centros[1] - centros[0]))
    topo, esquerdo = round(centro_y - alto / 2), round((sum(centros) - vao - largo) / 2)
    direito = esquerdo + vao
    if topo < 1 or esquerdo < 1 or direito + largo >= a.shape[1]:
        return sprite
    # o que era pele no desenho e a redução deixou escuro ou branco volta a ser pele
    limpar = [(j, i) for j in range(topo, topo + alto) for i in range(esquerdo + largo, direito)]
    limpar += [(topo + alto, i) for i in range(esquerdo - 1, direito + largo + 1)]
    for j, i in limpar:
        if a[j, i, 3] and np.abs(np.median(pedaco(j, i), 0) - pele).max() < CFG["perto_da_pele"]:
            a[j, i, :3] = pele
    for j, linha in enumerate(linhas):
        for i, letra in enumerate(linha):
            a[topo + j, [esquerdo + i, direito + largo - 1 - i], :3] = tintas[letra]
    boca = _boca(rgb, o, medida, pele, lambda y: (y - origem[0]) / passo + 1)
    if boca is not None and boca > topo + alto:
        x = round((sum(centros) - molde["boca"]) / 2)
        a[boca, x:x + molde["boca"], :3] = pele * CFG["boca"]["tom"]
    return Image.fromarray(a)
