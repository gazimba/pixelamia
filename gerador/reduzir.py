"""Recorte do fundo e redução para pixel art de verdade (só numpy e Pillow)."""
import numpy as np
from PIL import Image, ImageFilter


def _varrer(r, livre):
    """Leva as sementes pela linha inteira, nos dois sentidos, parando nos bloqueios."""
    n = np.arange(r.shape[1])
    for v in (1, -1):
        rr, ll = r[:, ::v], livre[:, ::v]
        ult = np.maximum.accumulate(np.where(rr, n, -1), 1)
        blo = np.maximum.accumulate(np.where(~ll, n, -1), 1)
        r = ((ult > blo) & ll)[:, ::v]
    return r


def _espalhar(sementes, livre):
    r = sementes & livre
    while True:
        g = _varrer(_varrer(r, livre).T, livre.T).T
        if (g == r).all():
            return r
        r = g


def recortar(img, tol=42):
    """Fundo claro e liso ligado à borda vira transparente, sem comer cor clara de dentro."""
    a = np.asarray(img.convert("RGB")).astype(int)
    borda = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    dist = np.sqrt(((a - np.median(borda, 0)) ** 2).sum(-1))
    s = np.zeros(dist.shape, bool); s[0] = s[-1] = s[:, 0] = s[:, -1] = True
    fundo = _espalhar(s, dist < tol)
    # vãos fechados (entre cabos, por exemplo) com exatamente a cor do fundo também saem
    resto = (dist < 14) & ~fundo
    miolo = np.asarray(Image.fromarray(resto.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(7))) > 0  # ignora pontinhos
    while miolo.any():
        s = np.zeros(dist.shape, bool); s[np.unravel_index(miolo.argmax(), miolo.shape)] = True
        c = _espalhar(s, resto); miolo &= ~c
        if c.sum() > 300:
            c = _espalhar(c, (dist < tol) & ~fundo)
            # só é vão se em volta houver traço escuro; em volta de luz é brilho, e fica
            g = (np.asarray(Image.fromarray(c.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(21))) > 0) & ~c
            if np.median(a[g] @ [0.299, 0.587, 0.114]) < 110:
                fundo |= c
    # sombra no chão: cinza claro e neutro encostado no fundo, sem traço escuro no meio
    sombra = (np.ptp(a, axis=-1) < 9) & (a.min(-1) > 200) & ~fundo
    perto = np.asarray(Image.fromarray(fundo.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 0
    s = _espalhar(perto & sombra, sombra)
    if s.sum() > 300:
        fundo |= s
    return a.astype(np.uint8), ~fundo


def reduzir(img, maior=64, cores=32, contorno=(46, 34, 47), peso_escuro=0.34):
    """Imagem grande em fundo claro -> sprite RGBA com `maior` px no lado maior.

    contorno: cor RGB do traço em volta do objeto, ou None para não desenhar.
    """
    rgb, m = recortar(img)
    if not m.any():
        raise ValueError("A imagem saiu vazia. Gere de novo.")
    ys, xs = np.where(m.sum(1) > 3)[0], np.where(m.sum(0) > 3)[0]
    if not len(ys) or not len(xs):
        raise ValueError("A imagem saiu vazia. Gere de novo.")
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    passo = max(y1 - y0, x1 - x0) / (maior - 2)
    h, w = int(np.ceil((y1 - y0) / passo)) + 2, int(np.ceil((x1 - x0) / passo)) + 2
    # paleta única tirada do desenho grande, antes de misturar cores
    vis = Image.fromarray(rgb[m][None])
    q = vis.quantize(cores, method=Image.Quantize.MEDIANCUT, kmeans=3)
    pal = np.array(q.getpalette()[: cores * 3]).reshape(-1, 3)
    pal = pal[: len(q.getcolors())]
    ind = np.full(m.shape, -1); ind[m] = np.asarray(q)[0]
    luz = pal @ [0.299, 0.587, 0.114]
    escura = luz < 48
    fora = np.zeros((h, w), bool); idx = np.full((h, w), -1)
    for j in range(h):
        for i in range(w):
            b = ind[int(max(0, y0 + (j - 1) * passo)):int(max(0, y0 + j * passo)), int(max(0, x0 + (i - 1) * passo)):int(max(0, x0 + i * passo))].ravel()
            if b.size == 0 or (b >= 0).mean() < 0.5:
                continue
            c = np.bincount(b[b >= 0], minlength=len(pal))
            esc = np.where(escura, c, 0)
            idx[j, i] = esc.argmax() if esc.sum() >= peso_escuro * c.sum() else c.argmax()
    op = idx >= 0
    # ilhas pequenas soltas saem
    resto, melhor = op.copy(), np.zeros_like(op)
    while resto.any():
        s = np.zeros_like(op); s[tuple(np.argwhere(resto)[0])] = True
        c = _espalhar(s, resto); resto &= ~c
        if c.sum() >= 12:
            melhor |= c
    op = melhor
    out = np.zeros((h, w, 4), np.uint8)
    out[op, :3] = pal[idx[op]]; out[op, 3] = 255
    if contorno is not None:
        p = np.pad(op, 1)
        viz = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        borda = op & ~viz
        cor = out[..., :3].astype(int)
        brilho = (cor.max(-1) > 170) & (cor.max(-1) - cor.min(-1) > 90)  # luz ciano/fogo não ganha contorno
        out[borda & ~brilho, :3] = contorno
    return Image.fromarray(out)

