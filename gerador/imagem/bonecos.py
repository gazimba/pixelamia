"""Bonecos 3D feitos de bolas, que fazem o movimento para o motor desenhar o personagem por cima.

Não precisa de programa 3D: cada boneco é uma lista de ossos, e cada osso vira uma fila de esferas.
Eixos: x = direita do personagem, y = frente, z = cima. Medidas em unidades da altura do corpo.
"""
import math

import numpy as np
from PIL import Image

DIRECOES = {"baixo": 0, "direita": 90, "cima": 180, "esquerda": 270}

BIPEDE = dict(tipo="bipede", perna=0.36, quadril=0.075, passo=0.17, levanta=0.10, tronco=0.25, ombro=0.135, braco=0.30,
              cabeca=0.17, grossura=0.062, balanco=0.02)
ADULTO = BIPEDE | dict(perna=0.45, quadril=0.07, passo=0.19, tronco=0.29, ombro=0.125, braco=0.38, cabeca=0.105, grossura=0.05)
AVENTURA = BIPEDE | dict(perna=0.38, quadril=0.085, tronco=0.27, ombro=0.155, braco=0.33, cabeca=0.165, grossura=0.066)
HEROI = BIPEDE | dict(perna=0.46, quadril=0.08, passo=0.19, tronco=0.28, ombro=0.138, braco=0.39, cabeca=0.09,
                     grossura=0.056, folga=0.93)
QUADRUPEDE = dict(tipo="quadrupede", perna=0.29, quadril=0.14, passo=0.15, levanta=0.09, tronco=0.40, cabeca=0.22,
                  grossura=0.062, balanco=0.015, focinho=0.13, focinho_desce=0.3, orelha=0.20, cauda=0.44, cauda_lado=0.0)


def _junta(a, b, comprimento, dobra):
    """Joelho ou cotovelo entre a e b, dobrando para o lado `dobra`."""
    a, b = np.array(a, float), np.array(b, float)
    v = b - a
    d = min(np.linalg.norm(v), comprimento * 0.999)
    fora = np.array(dobra, float)
    fora -= v * (fora @ v) / max(v @ v, 1e-9)
    n = np.linalg.norm(fora)
    return a + v / 2 + (fora / n if n else fora) * math.sqrt(max((comprimento / 2) ** 2 - (d / 2) ** 2, 0))


def _pe(fase, passo, levanta):
    """Posição do pé no ciclo: metade no chão indo para trás, metade no ar indo para a frente."""
    f = fase % 1
    if f < 0.5:
        return passo * (1 - 4 * f), 0.0
    t = (f - 0.5) * 2
    return passo * (-math.cos(math.pi * t)), levanta * math.sin(math.pi * t)


def pose(m, fase, parado=False, mao_em=None, abre=True):
    """Ossos da pose: lista de (ponto a, ponto b, raio em a, raio em b, tom de cinza).

    `mao_em`: (x, z) de uma mão erguida; o braço desse lado dobra até lá.
    `abre`: com o cotovelo para baixo e o antebraço à mostra, ou caído, com o cotovelo para trás.
    """
    passo, levanta = (0, 0) if parado else (m["passo"], m["levanta"])
    g, ossos = m["grossura"], []
    sobe = 0 if parado else -m["balanco"] * math.cos(4 * math.pi * fase)
    def osso(a, b, ra, rb=None, tom=0.7):
        ossos.append((np.array(a, float), np.array(b, float), ra, ra if rb is None else rb, tom))

    def perna(x, y, z, f, dobra, tom):
        dy, dz = _pe(f, passo, levanta)
        pe = (x, y + dy, g * 0.8 + dz)
        j = _junta((x, y, z), pe, m["perna"] * (1.0 if parado and m["tipo"] == "quadrupede" else m.get("folga", 1.06)), dobra)
        osso((x, y, z), j, g * 1.15, g, tom)
        osso(j, pe, g, g * 0.85, tom)
        osso(pe, (x, pe[1] + g * 1.1, g * 0.75 + dz), g * 0.9, g * 0.8, tom - 0.1)

    z = m["perna"] + sobe
    if m["tipo"] == "bipede":
        q, o, alto = m["quadril"], m["ombro"], z + m["tronco"]
        perna(-q, 0, z, fase, (0, 1, 0), 0.55)
        perna(q, 0, z, fase + 0.5, (0, 1, 0), 0.62)
        osso((0, 0, z + 0.02), (0, 0, alto - 0.03), g * 1.75, g * 1.9, 0.75)
        for lado, f in ((-1, fase + 0.5), (1, fase)):
            dy = 0 if parado else _pe(f, passo * 0.8, 0)[0]
            ombro, mao = (lado * o, 0, alto - 0.03), (lado * (o + 0.03), dy, alto - m["braco"] + abs(dy) * 0.35)
            dobra = (0, -1, 0)
            if mao_em and mao_em[0] * lado > 0:
                mao, dobra = (mao_em[0], 0, mao_em[1]), (0, -0.3, -1) if abre else dobra
            j = _junta(ombro, mao, m["braco"] * 1.03, dobra)
            osso(ombro, j, g * 0.85, g * 0.75, 0.66)
            osso(j, mao, g * 0.75, g * 0.8, 0.66)
        c = m["cabeca"]
        osso((0, 0.01, alto + c * 0.85), (0, 0.02, alto + c * 1.0), c, c, 0.86)
        osso((0, c * 0.98, alto + c * 0.72), (0, c * 1.02, alto + c * 0.72), c * 0.14, tom=0.95)
    else:
        q, t, c = m["quadril"], m["tronco"] / 2, m["cabeca"]
        for x, y, f, tom in ((-q, t, fase, 0.55), (q, t, fase + 0.5, 0.62), (-q, -t, fase + 0.55, 0.52), (q, -t, fase + 0.05, 0.58)):
            perna(x, y, z, f, (0, -1, 0) if y > 0 else (0, 1, 0), tom)
        osso((0, -t, z + 0.04), (0, t, z + 0.07), g * 2.15, g * 2.35, 0.72)
        cy, cz = t + c * 0.75, z + 0.10 + c * 0.95 + sobe
        osso((0, t, z + 0.08), (0, cy, cz), g * 1.8, g * 1.9, 0.74)
        osso((0, cy - 0.02, cz), (0, cy + 0.02, cz), c, c, 0.84)
        fy, fz = cy + c * 0.7, cz - c * 0.3
        osso((0, fy, fz), (0, fy + m["focinho"], fz - c * m["focinho_desce"]), c * 0.42, c * 0.26, 0.92)
        base = cz + c * 0.6
        for lado in (-1, 1):
            osso((lado * c * 0.62, cy - 0.02, base), (lado * c * 0.88, cy - 0.03, base + m["orelha"]), c * 0.34, c * 0.06, 0.8)
        vai = 0 if parado else 0.05 * math.sin(2 * math.pi * fase)
        lado = m["cauda_lado"]
        meio = (vai + lado * 0.6, -t - m["cauda"] * 0.45, z + 0.16)
        osso((0, -t, z + 0.06), meio, g * 0.8, g * 1.3, 0.66)
        osso(meio, (vai * 2 + lado, -t - m["cauda"] * 0.62, z + 0.16 + m["cauda"] * 0.6), g * 1.7, g * 0.4, 0.78)
    return ossos


def desenhar(ossos, direcao, giro=0, inclinacao=24, lado=1024, altura_px=720, chao_px=900, escala=1.0):
    """Devolve (boneco cinza sombreado em fundo branco, mapa de profundidade: claro = perto).

    direcao: para onde o personagem olha na tela. giro: graus a mais, para a vista de três quartos.
    """
    a, i = math.radians(DIRECOES[direcao] + giro), math.radians(inclinacao)
    # baixo = olhando para a câmera; direita = olhando para a direita da tela
    ca, sa, ci, si = math.cos(a), math.sin(a), math.cos(i), math.sin(i)
    k = altura_px * escala
    prof = np.full((lado, lado), -np.inf)
    luz, cinza = np.zeros((lado, lado)), np.zeros((lado, lado))
    sol = np.array([-0.45, 0.65, 0.62])
    sol /= np.linalg.norm(sol)
    for p, q, ra, rb, tom in ossos:
        n = max(2, int(np.linalg.norm(q - p) * k / 5))
        for t in np.linspace(0, 1, n):
            x, y, z = p + (q - p) * t
            r = (ra + (rb - ra) * t) * k
            tx = -x * ca + y * sa
            perto = x * sa + y * ca
            cx, cy = lado / 2 + tx * k, chao_px - (z * ci - perto * si) * k
            fundo = (perto * ci + z * si) * k
            x0, x1, y0, y1 = max(0, int(cx - r)), min(lado, int(cx + r) + 2), max(0, int(cy - r)), min(lado, int(cy + r) + 2)
            if x0 >= x1 or y0 >= y1:
                continue
            gx, gy = (np.arange(x0, x1) - cx) / r, (np.arange(y0, y1)[:, None] - cy) / r
            h = 1 - gx ** 2 - gy ** 2
            nz = np.sqrt(np.clip(h, 0, None))
            d = fundo + nz * r
            ver = (h > 0) & (d > prof[y0:y1, x0:x1])
            prof[y0:y1, x0:x1][ver] = d[ver]
            luz[y0:y1, x0:x1][ver] = (gx * sol[0] - gy * sol[1] + nz * sol[2])[ver]
            cinza[y0:y1, x0:x1][ver] = tom
    m = np.isfinite(prof)
    cor = np.full((lado, lado), 255.0)
    cor[m] = 255 * cinza[m] * (0.62 + 0.38 * np.clip(luz[m], 0, 1))
    mapa = np.zeros((lado, lado))
    if m.any():
        lo, hi = prof[m].min(), prof[m].max()
        mapa[m] = 60 + 195 * (prof[m] - lo) / max(hi - lo, 1)
    def img(x):
        return Image.fromarray(np.clip(x, 0, 255).astype(np.uint8)).convert("RGB")
    return img(cor), img(mapa)


def ponto_de_costas(x, y, inclinacao=24, lado=1024, altura_px=720, chao_px=900, escala=1.0):
    """O (x, z) do boneco que `desenhar` põe no ponto (x, y) da tela, visto de costas."""
    k = altura_px * escala
    return (x - lado / 2) / k, (chao_px - y) / (k * math.cos(math.radians(inclinacao)))


def andar(m, direcao, quadros=8, **camera):
    """Quadros do ciclo de andar, na mesma escala e com o chão na mesma linha."""
    return [desenhar(pose(m, k / quadros), direcao, **camera) for k in range(quadros)]
