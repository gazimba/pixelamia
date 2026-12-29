"""Recorte do fundo e redução para pixel art de verdade (só numpy e Pillow)."""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter

from . import cores as tintas
from . import limpeza, rosto


def _varrer(r, livre):
    """Leva as sementes pela linha inteira, nos dois sentidos, parando nos bloqueios."""
    n = np.arange(r.shape[1])
    for v in (1, -1):
        rr, ll = r[:, ::v], livre[:, ::v]
        ult = np.maximum.accumulate(np.where(rr, n, -1), 1)
        blo = np.maximum.accumulate(np.where(~ll, n, -1), 1)
        r = ((ult > blo) & ll)[:, ::v]
    return r


def espalhar(sementes, livre):
    """Cresce as sementes por tudo o que está livre e encostado nelas."""
    r = sementes & livre
    while True:
        g = _varrer(_varrer(r, livre).T, livre.T).T
        if (g == r).all():
            return r
        r = g


def _encostado(fundo, traco, alcance):
    """O que fica até `alcance` px do fundo sem atravessar o traço escuro: do outro lado dele já é o personagem."""
    vizinhos = np.asarray(Image.fromarray(fundo.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(alcance * 2 + 1))) > 0
    return espalhar(fundo, vizinhos & ~traco)


def _manchas(livre):
    """Dá um número a cada mancha separada de `livre` (0 fora delas)."""
    r = np.where(livre, np.arange(1, livre.size + 1).reshape(livre.shape), 0)

    def por_linha(r, livre):
        # a coluna falsa separa o fim de uma linha do começo da outra
        solto = np.pad(livre, ((0, 0), (0, 1))).ravel()
        inicios = np.r_[0, np.flatnonzero(np.diff(solto)) + 1]
        maior = np.maximum.reduceat(np.pad(r, ((0, 0), (0, 1))).ravel(), inicios)
        return np.repeat(maior, np.diff(np.r_[inicios, solto.size])).reshape(livre.shape[0], -1)[:, :-1]

    while True:
        g = por_linha(por_linha(r, livre).T, livre.T).T
        if (g == r).all():
            return r
        r = g


def _vaos(dist, tol, traco, fundo):
    """Buracos com a cor do fundo (alça, espaço entre cabos, braço longe do corpo).

    Vale o que é todo cercado de traço: branco ao lado de outra cor é parte do desenho, como uma bota clara ou um brilho. Vale
    também o que tem quase só a cor exata do fundo: roupa e metal claros têm sombra.
    """
    liso = tintas.CFG["vao_liso"]
    livre = (dist < tol) & ~fundo
    manchas, vaos = _manchas(livre), np.zeros_like(fundo)
    quais, tamanhos = np.unique(manchas[livre & (dist < 14)], return_counts=True)
    for n in quais[tamanhos > 300]:
        ys, xs = np.nonzero(manchas == n)
        perto = np.s_[max(0, ys.min() - 5):ys.max() + 6, max(0, xs.min() - 5):xs.max() + 6]
        c = manchas[perto] == n
        volta = (np.asarray(Image.fromarray(c.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))) > 0) & ~c
        cercado = traco[perto][volta].mean()
        puro = (dist[perto][c] < liso["cor"]).mean() > liso["puro"]
        if cercado > (liso["cercado"] if puro else tintas.CFG["vao_cercado"]):
            vaos[perto] |= c
    return vaos


def recortar(img, tol=42):
    """Fundo claro e liso ligado à borda vira transparente, sem comer cor clara de dentro. Devolve as cores e o mapa da figura.

    Se o desenho já vier com transparência, é ela que diz onde fica o fundo.
    """
    rgb = img.convert("RGB")
    if img.mode == "RGBA" and img.getchannel("A").getextrema()[0] < 128:
        return np.asarray(rgb), np.asarray(img.getchannel("A")) > 127
    return _recortar(rgb.tobytes(), (rgb.height, rgb.width, 3), tol)


def figura_por_alto(img):
    """Onde há desenho, medido numa cópia pequena: bem mais rápido do que recortar, e basta quando a borda não importa."""
    lado = tintas.CFG["lado_por_alto"]
    return np.asarray(Image.fromarray(recortar(img.resize((lado, lado)))[1]).resize(img.size))


def no_branco(img):
    """O desenho sobre fundo branco, que é como as contas o esperam."""
    if img.mode != "RGBA":
        return img.convert("RGB")
    quadro = Image.new("RGB", img.size, "white")
    quadro.paste(img, mask=img.getchannel("A"))
    return quadro


@lru_cache(maxsize=4)
def _recortar(pixels, formato, tol):
    """O recorte de verdade. Guarda os últimos, porque várias contas olham para o mesmo desenho; por isso, só dá para ler."""
    a = np.frombuffer(pixels, np.uint8).reshape(formato).astype(int)
    borda = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    dist = np.sqrt(((a - np.median(borda, 0)) ** 2).sum(-1))
    s = np.zeros(dist.shape, bool)
    s[0] = s[-1] = s[:, 0] = s[:, -1] = True
    liso = fundo = espalhar(s, dist < tol)
    # sombra no chão: cinza claro e neutro encostado no fundo, sem traço escuro no meio
    sombra = (np.ptp(a, axis=-1) < 9) & (a.min(-1) > 200) & ~fundo
    traco = a @ [0.299, 0.587, 0.114] < tintas.CFG["traco_escuro"]
    s = espalhar(_encostado(fundo, traco, 2) & sombra, sombra)
    if s.sum() > 300:
        fundo = fundo | s
    fundo = fundo | _sombra_do_chao(a, fundo, traco)
    fundo = fundo & ~_presa_no_desenho(fundo & ~liso, fundo)
    fundo = espalhar(fundo, fundo | (dist < tol))  # sem a sombra, o vão entre as pernas se liga ao resto
    rgb, m = a.astype(np.uint8), ~(fundo | _vaos(dist, tol, traco, fundo))
    rgb.flags.writeable = m.flags.writeable = False
    return rgb, m


def _presa_no_desenho(mancha, fundo):
    """O que parece sombra mas tem desenho logo acima e logo abaixo, como o anel claro de uma lança: apagar partiria a peça."""
    c, fica, figura = tintas.CFG["sombra_presa"], np.zeros_like(mancha), ~fundo & ~mancha
    manchas, folga = _manchas(mancha), c["folga"]
    quais, tamanhos = np.unique(manchas[mancha], return_counts=True)
    for n in quais[tamanhos > c["menor"]]:
        ys, xs = np.nonzero(manchas == n)
        colunas = slice(xs.min(), xs.max() + 1)
        acima = figura[max(0, ys.min() - folga):ys.min() + 1, colunas].any(0).mean()
        abaixo = figura[ys.max():ys.max() + folga + 1, colunas].any(0).mean()
        if min(acima, abaixo) > c["dos_dois_lados"]:
            fica |= manchas == n
    return fica


def _sombra_do_chao(a, fundo, traco):
    """Mancha clara e desbotada nos pés, encostada no fundo sem traço escuro no meio."""
    linhas = np.nonzero((~fundo).sum(1) > 3)[0]
    if not len(linhas):
        return np.zeros_like(fundo)
    pes = np.zeros_like(fundo)
    pes[int(linhas[-1] - (linhas[-1] - linhas[0]) * tintas.CFG["sombra_altura"]):] = True
    lab = np.zeros(a.shape)
    onde = pes & ~fundo
    lab[onde] = tintas.para_lab(a[onde])
    clara = onde & (lab[..., 0] > tintas.CFG["sombra_clara"]) & (np.hypot(lab[..., 1], lab[..., 2]) < tintas.CFG["sombra_desbotada"])
    perto = _encostado(fundo, traco, 4)

    def filtro(x, f):
        return np.asarray(Image.fromarray(x.astype(np.uint8) * 255).filter(f)) > 0

    # fina a mancha antes de espalhar, para não vazar para a roupa por uma falha do traço
    s = espalhar(perto & clara, filtro(clara, ImageFilter.MinFilter(7)) | (perto & clara))
    if s.sum() < 300:
        return np.zeros_like(fundo)
    # leva junto a beirada borrada da mancha, sem entrar no traço
    return s | (_encostado(s, traco, 3) & onde & (lab[..., 0] > tintas.CFG["sombra_clara"] - 0.12))


def _encaixe(rgb, m, caixa, passo):
    """Quanto deslocar a grade para as células misturarem menos cores: traço fino e olho saem nítidos."""
    rgb, m, passo = rgb[::2, ::2], m[::2, ::2], passo / 2  # metade dos pontos basta para medir
    y0, y1, x0, x1 = (c / 2 for c in caixa)
    lab = np.zeros(rgb.shape)
    lab[m] = tintas.para_lab(rgb[m])
    v = np.concatenate([lab, (lab ** 2).sum(-1, keepdims=True), m[..., None]], -1) * m[..., None]
    n, melhor = tintas.CFG["encaixes"], (np.inf, 0, 0)
    for dy in range(n):
        for dx in range(n):
            oy, ox = (dy / n - 0.5) * passo, (dx / n - 0.5) * passo
            ys, xs = [np.unique(np.clip(np.arange(i0 + o - passo, i1 + 2 * passo, passo).astype(int), 0, t - 1))
                      for i0, i1, o, t in ((y0, y1, oy, m.shape[0]), (x0, x1, ox, m.shape[1]))]
            s = np.add.reduceat(np.add.reduceat(v, ys, 0), xs, 1)
            q = np.maximum(s[..., 4], 1)
            erro = (s[..., 3] - (s[..., :3] ** 2).sum(-1) / q).sum()
            melhor = min(melhor, (erro, oy, ox))
    return melhor[1] * 2, melhor[2] * 2


def _faixa(origem, n, passo):
    """Pedaço do desenho grande que vira o pixel `n - 1` do pequeno."""
    return slice(int(max(0, origem + (n - 1) * passo)), int(max(0, origem + n * passo)))


def _celulas(rgb, m, caixa, passo, pal, cores_de, peso_escuro):
    """Desenha um sprite: cada célula de `passo` px vira a cor que mais aparece nela."""
    y0, y1, x0, x1 = caixa
    h, w = int(np.ceil((y1 - y0) / passo - 1e-6)) + 2, int(np.ceil((x1 - x0) / passo - 1e-6)) + 2
    ind = np.full(m.shape, -1)
    if m.any():
        ind[m] = cores_de(rgb[m])
    escura = pal @ [0.299, 0.587, 0.114] < 48
    idx = np.full((h, w), -1)
    for j in range(h):
        for i in range(w):
            b = ind[_faixa(y0, j, passo), _faixa(x0, i, passo)].ravel()
            if b.size == 0 or (b >= 0).mean() < 0.5:
                continue
            c = np.bincount(b[b >= 0], minlength=len(pal))
            esc = np.where(escura, c, 0)
            idx[j, i] = esc.argmax() if esc.sum() >= peso_escuro * c.sum() else c.argmax()
    # pedaços soltos: os minúsculos saem, e os pequenos só ficam perto do corpo (faísca sim, sujeira não)
    resto, op, partes = idx >= 0, np.zeros(idx.shape, bool), []
    while resto.any():
        s = np.zeros_like(op)
        s[tuple(np.argwhere(resto)[0])] = True
        c = espalhar(s, resto)
        resto &= ~c
        partes.append(c)
    if partes:
        corpo = max(partes, key=lambda c: c.sum())
        perto = np.asarray(Image.fromarray(corpo.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(11))) > 0
        for c in partes:
            if c.sum() >= 12 and (c.sum() >= corpo.sum() * 0.06 or (c & perto).any()):
                op |= c
    out = np.zeros((h, w, 4), np.uint8)
    out[op, :3] = pal[idx[op]]
    out[op, 3] = 255
    return out


def _lado(m):
    y, x = np.where(m.sum(1) > 3)[0], np.where(m.sum(0) > 3)[0]
    return max(np.ptp(y), np.ptp(x)) + 1 if len(y) and len(x) else 0


def passo_para(img, maior):
    """Quantos pixels do desenho viram um do sprite, para ele ter `maior` px. Serve para as outras direções usarem o mesmo."""
    return float(_lado(recortar(img)[1]) / (maior - 2)) or None


def passo_pela_area(img, pixels):
    """Quantos pixels do desenho viram um do sprite, para ele ficar com uns `pixels` pixels cheios."""
    cheio = np.count_nonzero(recortar(img)[1])
    if not cheio:
        raise ValueError("A imagem saiu vazia. Gere de novo.")
    return float(np.sqrt(cheio / pixels))


def reduzir_serie(imagens, maior=64, cores=32, contorno=(46, 34, 47), peso_escuro=0.34, passo=None, vista=None, adulto=False):
    """Quadros de uma animação: mesma escala, mesma paleta e mesma caixa, para nada pular entre eles.

    passo: quantos pixels do desenho viram um do sprite; sem ele, é o que faz caber em `maior`.
    vista: "frente", "lado" ou "costas" limpa pontos brancos de uma pessoa virada assim e refaz os olhos dela.
    adulto: a cabeça é pequena para a altura do corpo.
    """
    partes = [recortar(i) for i in imagens]
    if vista:
        partes = [(rosto.corar(limpeza.fechar_vaos(rgb, p, _manchas), p, vista), p) for rgb, p in partes]
    m = np.any([p[1] for p in partes], axis=0)
    ys, xs = np.where(m.sum(1) > 3)[0], np.where(m.sum(0) > 3)[0]
    if not len(ys) or not len(xs):
        raise ValueError("A imagem saiu vazia. Gere de novo.")
    caixa = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    # escala pelo quadro mais alto ou largo, para o personagem parado e andando terem o mesmo tamanho
    passo = passo or max(_lado(p) for _, p in partes) / (maior - 2)
    # paleta única tirada dos desenhos grandes, antes de misturar cores; parte dela fica para o contorno
    da_borda = max(1, cores // 5) if contorno is not None else 0
    tons = tintas.paleta(np.concatenate([rgb[p] for rgb, p in partes]), cores - da_borda)
    pal = tintas.para_rgb(tons if contorno is None else tintas.abrir_escuros(tons, contorno))
    sprites, origens = [], []
    for rgb, p in partes:
        dy, dx = _encaixe(rgb, p, caixa, passo)
        movida = caixa[0] + dy, caixa[1] + dy, caixa[2] + dx, caixa[3] + dx
        origens.append((movida[0], movida[2]))
        sprites.append(_celulas(rgb, p, movida, passo, pal, lambda px: tintas.mais_perto(px, tons), peso_escuro))
    if contorno is not None:
        tintas.contornar(sprites, contorno, da_borda)
    prontos = [Image.fromarray(s) for s in sprites]
    if vista:
        prontos = [rosto.desenhar(limpeza.tirar_soltos(s), *parte, origem, passo, vista, adulto)
                   for s, parte, origem in zip(prontos, partes, origens)]
    if vista == "costas":
        prontos = [limpeza.tirar_pontos_escuros(s) for s in prontos]
    return prontos


def reduzir(img, maior=64, cores=32, contorno=(46, 34, 47), peso_escuro=0.34, passo=None, vista=None, adulto=False):
    """Imagem grande em fundo claro -> sprite RGBA com `maior` px no lado maior.

    contorno: cor RGB do traço em volta do objeto, ou None para não desenhar.
    """
    return reduzir_serie([img], maior, cores, contorno, peso_escuro, passo, vista, adulto)[0]
