"""Luz animada por código: o desenho não treme e a repetição é perfeita.

Todas as funções recebem o sprite RGBA já reduzido.
"""
import math
import random

import numpy as np
from PIL import Image


def achar_luz(img):
    """Palpite inicial: cores vivas e claras, mais o branco encostado nelas. Luz ciano, verde-água ou azul tem preferência."""
    a = np.asarray(img.convert("RGBA")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    maior, menor = a[..., :3].max(-1), a[..., :3].min(-1)
    opaco = a[..., 3] > 0
    fria = opaco & (g > r + 18) & (b > r + 18) & (((maior > 140) & (maior - menor > 60)) | (maior > 200))
    quente = opaco & (r >= g) & (g >= b) & (maior > 240) & (g > 150) & (maior - menor > 90)
    # reflexo de sol em pedra e madeira também é quente: só vale se não houver luz fria
    luz = fria if fria.sum() >= 8 else quente
    return luz | (opaco & (menor > 205) & _crescer(luz, 3))


def achar_cores(img, pontos, tolerancia=48):
    """Área que brilha a partir das cores clicadas pela pessoa."""
    a = np.asarray(img.convert("RGBA")).astype(int)
    m = np.zeros(a.shape[:2], bool)
    for x, y in pontos:
        if 0 <= y < a.shape[0] and 0 <= x < a.shape[1] and a[y, x, 3]:
            m |= np.sqrt(((a[..., :3] - a[y, x, :3]) ** 2).sum(-1)) <= tolerancia
    return m & (a[..., 3] > 0)


def _crescer(m, n=1):
    for _ in range(n):
        e = m.copy()
        e[1:] |= m[:-1]
        e[:-1] |= m[1:]
        e[:, 1:] |= m[:, :-1]
        e[:, :-1] |= m[:, 1:]
        m = e
    return m


def _caminho(m):
    """Distância de cada pixel até a ponta do seu pedaço, andando por dentro da área."""
    d = np.full(m.shape, -1)
    for y, x in np.argwhere(m):
        if d[y, x] >= 0:
            continue
        fila, d[y, x] = [(y, x)], 0
        for cy, cx in fila:
            for ny in (cy - 1, cy, cy + 1):
                for nx in (cx - 1, cx, cx + 1):
                    if 0 <= ny < m.shape[0] and 0 <= nx < m.shape[1] and m[ny, nx] and d[ny, nx] < 0:
                        d[ny, nx] = d[cy, cx] + 1
                        fila.append((ny, nx))
    return d


def _niveis(efeito, m, n):
    """Lista de n mapas de brilho, de 0 (apagado) a 1 (aceso)."""
    um = np.ones(m.shape)
    if efeito == "pulsar":
        return [um * (0.5 + 0.5 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    if efeito == "tremular":
        sorte = random.Random(7)
        return [um * sorte.choice([1, 1, 0.8, 0.6, 0.15]) for _ in range(n)]
    if efeito == "correr":
        d, volta = _caminho(m), 2 * n
        return [np.clip(1.15 - ((k * volta / n - d) % volta) / 6, 0, 1) for k in range(n)]
    if efeito == "holograma":
        y = np.arange(m.shape[0])[:, None] * np.ones(m.shape)
        falha = [0.75 if k == n - 2 else 1 for k in range(n)]
        return [np.where((y - k) % n < 2, 1.0, 0.45) * falha[k] for k in range(n)]
    raise ValueError(f"Efeito desconhecido: {efeito}")


def animar(img, efeito, m, quadros=8, forca=0.8, degraus=4, halo=6):
    """Devolve a lista de quadros RGBA. Com halo, cada quadro ganha `halo` px de folga em cada lado."""
    if not m.any():
        raise ValueError("Nada para acender. Clique na parte do desenho que deve brilhar.")
    a = np.asarray(img.convert("RGBA")).astype(float)
    saida = []
    p = halo
    grande = np.pad(m, p)
    aneis, dentro = [], grande
    for _ in range(p):
        fora = _crescer(dentro)
        aneis.append(fora & ~dentro)
        dentro = fora
    cor = a[m][:, :3]
    vivas = cor[np.argsort(cor.max(1) - cor.min(1))[-max(1, len(cor) // 4):]].mean(0)
    for f in _niveis(efeito, m, quadros):
        f = np.round(f * (degraus - 1)) / (degraus - 1)
        q = np.pad(a, ((p, p), (p, p), (0, 0)))
        v = f[m][:, None]
        escuro = cor * (1 - 0.45 * forca)
        claro = cor + (255 - cor) * 0.42 * forca
        q[grande, :3] = np.where(v < 0.5, escuro + (cor - escuro) * v * 2, cor + (claro - cor) * (v - 0.5) * 2)
        media = float(f[m].mean())
        for i, anel in enumerate(aneis):
            livre = anel & (q[..., 3] == 0)
            q[livre, :3] = vivas
            q[livre, 3] = 255 * (0.34 if i < p / 2 else 0.16) * forca * (0.2 + 0.8 * media)
        saida.append(Image.fromarray(np.clip(np.round(q), 0, 255).astype(np.uint8)))
    return saida


def folha(quadros):
    """Quadros lado a lado, em uma linha."""
    w, h = quadros[0].size
    f = Image.new("RGBA", (w * len(quadros), h))
    for i, q in enumerate(quadros):
        f.paste(q, (i * w, 0))
    return f


def gif(quadros, ms, fundo, escala=4):
    """GIF de prévia, sobre a cor de fundo do projeto (GIF não tem meia transparência). `ms`: um tempo só ou um para cada quadro."""
    saida = []
    for q in quadros:
        t = Image.new("RGBA", q.size, fundo)
        t.alpha_composite(q)
        saida.append(t.convert("RGB").resize((q.width * escala, q.height * escala), Image.NEAREST))
    return saida, dict(save_all=True, append_images=saida[1:], duration=ms, loop=0)
