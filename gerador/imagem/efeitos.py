"""Magias animadas por código, com as cores do próprio desenho: não gastam a placa e saem sempre limpas."""
import math
import random

import numpy as np
from PIL import Image


def _camadas(sprite, quantas):
    """Cores do desenho, da mais escura (contorno) à mais clara (miolo). De cada faixa de claridade fica a mais viva e usada."""
    a = np.asarray(sprite.convert("RGBA"))
    cores, usos = np.unique(a[a[..., 3] > 127][:, :3], axis=0, return_counts=True)
    luz = cores @ np.array([0.299, 0.587, 0.114])
    nota = np.sqrt(usos) * (30 + np.ptp(cores.astype(float), axis=1))
    faixas = np.linspace(luz.min(), luz.max(), quantas - 1)  # as pontas são o contorno e o miolo
    meio = [int(np.where((luz >= de) & (luz <= ate), nota, -1).argmax()) for de, ate in zip(faixas, faixas[1:])]
    return cores[[int(luz.argmin()), *meio, int(luz.argmax())]]


def explosao(sprite, quadros=8, nuvens=12, faiscas=14, camadas=5, semente=7):
    """O desenho estoura em nuvens redondas que se abrem, escurecem e somem, com faíscas voando para fora."""
    sorte, lado = random.Random(semente), sprite.width
    x0, y0, x1, y1 = sprite.getbbox()
    cx, cy, alcance = (x0 + x1) / 2, (y0 + y1) / 2, lado * 0.46
    cores = _camadas(sprite, camadas)
    y, x = np.mgrid[:lado, :sprite.height] + 0.5

    def disco(px, py, r):
        return (x - px) ** 2 + (y - py) ** 2 <= r * r

    bolas = [(2 * math.pi * k / nuvens + sorte.uniform(-0.25, 0.25), sorte.uniform(0.45, 1), sorte.uniform(0.7, 1))
             for k in range(nuvens)]
    pontos = [(sorte.uniform(0, 2 * math.pi), sorte.uniform(0.75, 1), sorte.choice((1, 2))) for _ in range(faiscas)]
    saida = [sprite]
    for k in range(1, quadros):
        t = k / quadros
        aberto = 1 - (1 - t) ** 2.5  # abre depressa e vai parando
        tamanho = alcance * 0.42 * (1 - max(0, t - 0.25) / 0.72)
        frio = max(0, t - 0.2) * camadas  # o miolo claro encolhe primeiro
        s = np.zeros((sprite.height, lado, 4), np.uint8)
        # de fora para dentro, todas as nuvens juntas: elas se fundem em uma forma só
        for c, cor in enumerate(cores):
            encolhe = c * (1.4 + frio * 0.45)
            for ang, longe, grande in bolas:
                d = (alcance - tamanho) * aberto * longe
                r = tamanho * grande - encolhe
                if r > 0.7:
                    s[disco(cx + d * math.cos(ang), cy + d * math.sin(ang), r)] = (*cor, 255)
            if k <= 2 and tamanho - encolhe > 0:  # clarão no centro
                s[disco(cx, cy, tamanho * 1.3 - encolhe)] = (*cor, 255)
        for i, (ang, longe, lado_do_ponto) in enumerate(pontos):
            if t < 0.2 or (t > 0.7 and i % 2):
                continue
            px, py = (int(c + alcance * aberto * longe * f(ang)) for c, f in ((cx, math.cos), (cy, math.sin)))
            maior = lado_do_ponto if t < 0.75 else 1
            s[max(0, py):max(0, py + maior), max(0, px):max(0, px + maior)] = (*cores[-2 if t < 0.6 else camadas // 2], 255)
        saida.append(Image.fromarray(s))
    return saida


POR_CODIGO = {"explosao": explosao}
