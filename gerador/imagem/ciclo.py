"""Transforma os quadros de um vídeo em um ciclo de sprites: pixels de verdade, cores do desenho original e volta sem salto."""
import numpy as np
from PIL import Image
from scipy import ndimage


def _perto(cores, paleta):
    """Índice da cor da paleta mais parecida, com o verde pesando mais, como no olho."""
    p = np.array([0.55, 0.77, 0.45])
    a, b = cores.astype(np.float32) * p, paleta.astype(np.float32) * p
    return ((a[:, None] - b[None]) ** 2).sum(-1).argmin(1)


def para_pixels(quadro, celula, paleta, parecido=62, da_borda=None, tons=None):
    """Quadro ampliado -> sprite na grade original, com as cores do desenho e fundo transparente.

    da_borda: cores que o desenho original tem no contorno. A borda só usa essas, para não piscar ponto claro nela.
    tons: os `tons_de` do desenho original, para desfazer a mudança de cor que um brilho forte causa no vídeo todo.
    """
    a = np.asarray(quadro.convert("RGB")).astype(np.float32)
    # a cor do fundo sai dos cantos de cima, porque o vídeo muda um pouco o tom
    fundo = np.median(np.concatenate([a[:celula * 2, :celula * 2], a[:celula * 2, -celula * 2:]]).reshape(-1, 3), axis=0)
    n, m = a.shape[0] // celula, a.shape[1] // celula
    folga = max(1, celula // 8)  # ignora a borda da célula, onde o vídeo borra
    blocos = a[:n * celula, :m * celula].reshape(n, celula, m, celula, 3)[:, folga:celula - folga, :, folga:celula - folga]
    blocos = blocos.transpose(0, 2, 1, 3, 4).reshape(n, m, -1, 3)
    dist = np.abs(blocos - fundo).max(-1)
    cheios = (dist >= parecido).sum(-1)  # pontos de cada célula que não são fundo
    figura = cheios > dist.shape[-1] / 2
    g = np.median(blocos, axis=2)
    # na borda a cor sai dos pontos mais longe do fundo, para o contorno não clarear
    na_borda = figura & ndimage.binary_dilation(~figura, np.ones((3, 3)))
    if na_borda.any():
        ordem = np.argsort(-dist[na_borda], axis=-1)
        qual = np.take_along_axis(ordem, (cheios[na_borda] * 3 // 10)[:, None], axis=1)
        g[na_borda] = np.take_along_axis(blocos[na_borda], qual[..., None], axis=1)[:, 0]
    # buraco fechado parecido com o fundo só é parte do desenho se o desenho tem essa cor (branco do olho)
    if (np.abs(paleta.astype(float) - fundo).max(-1) < parecido).any():
        r, _ = ndimage.label(~figura)
        borda = np.unique(np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]]))
        dentro = (r > 0) & ~np.isin(r, borda)
        figura |= dentro
    r, q = ndimage.label(figura, np.ones((3, 3)))
    if q > 1:  # tira ciscos soltos; faíscas perto do corpo ficam
        tam = ndimage.sum(figura, r, range(1, q + 1))
        corpo = ndimage.binary_dilation(r == 1 + int(tam.argmax()), iterations=4)
        for i, t in enumerate(tam):
            if i == tam.argmax():
                continue
            parte = r == i + 1
            alt, larg = parte.any(1).sum(), parte.any(0).sum()
            linha_do_chao = alt <= 2 and larg >= 6
            if t < 3 or linha_do_chao or not (corpo & parte).any():
                figura[parte] = False
    if tons is not None and figura.any():
        g[figura] = igualar_tons(g[figura], tons)
    s = np.zeros((n, m, 4), np.uint8)
    s[figura, :3] = paleta[_perto(g[figura], paleta)]
    s[figura, 3] = 255
    if da_borda is not None and len(da_borda):
        b = _borda(figura)
        s[b, :3] = da_borda[_perto(g[b], da_borda)]
    return s


FAIXAS = np.linspace(0.05, 0.95, 19)


def tons_de(cores):
    """Como o claro e o escuro se espalham em cada canal de cor."""
    return np.quantile(cores.astype(np.float32), FAIXAS, axis=0)


def igualar_tons(cores, tons, limite=16):
    """Devolve as cores ao tom do desenho original se o quadro inteiro mudou mais que `limite`; andar e atacar ficam abaixo.

    Vale a mudança do meio, não a média: uma lâmina que brilha muda só os claros, e o resto não deve ser tingido por ela.
    """
    agora = tons_de(cores)
    if np.abs(np.median(agora - tons, axis=0)).max() <= limite:
        return cores
    return np.stack([np.interp(cores[:, c], np.maximum.accumulate(agora[:, c]) + np.arange(len(FAIXAS)) * 1e-3, tons[:, c])
                     for c in range(3)], axis=1)


def _borda(figura):
    """Pontos do desenho que encostam no vazio por um dos quatro lados."""
    return figura & ndimage.binary_dilation(~np.pad(figura, 1))[1:-1, 1:-1]


def _cores_da_borda(sprite, minimo=0.02):
    """As cores que o contorno do desenho usa de verdade; as raras ficam de fora."""
    a = np.asarray(sprite.convert("RGBA"))
    c, n = np.unique(a[_borda(a[..., 3] > 127)][:, :3], axis=0, return_counts=True)
    return c[n >= n.sum() * minimo]


def tapar_ciscos(s, base, maior=3, claro=60, alcance=4):
    """Troca pela cor em volta os pontinhos claros que o vídeo inventou e o desenho `base` não tem ali perto."""
    luz = (s[..., :3] @ np.array([0.299, 0.587, 0.114])).astype(np.float32)
    cheio, r = s[..., 3] > 0, s.copy()
    for cor in np.unique(s[cheio][:, :3], axis=0):
        if np.ptp(cor.astype(int)) > 90:
            continue  # cor viva (fogo, runa) se mexe mesmo
        igual = cheio & (s[..., :3] == cor).all(-1)
        no_desenho = ndimage.binary_dilation((base[..., 3] > 0) & (base[..., :3] == cor).all(-1), np.ones((3, 3)), iterations=alcance)
        partes, q = ndimage.label(igual & ~no_desenho, np.ones((3, 3)))
        for i, caixa in enumerate(ndimage.find_objects(partes), 1):
            caixa = tuple(slice(max(0, c.start - 1), c.stop + 1) for c in caixa)
            parte = partes[caixa] == i
            volta = ndimage.binary_dilation(parte, np.ones((3, 3))) & ~parte
            dentro = volta & cheio[caixa]
            if parte.sum() > maior or (igual[caixa] & volta).any() or dentro.sum() < volta.sum() * 0.6:
                continue
            if luz[caixa][parte].mean() - np.median(luz[caixa][dentro]) >= claro:
                c, n = np.unique(s[caixa][dentro], axis=0, return_counts=True)
                r[caixa][parte] = c[n.argmax()]
    return r


def cores_de(sprite, maximo=64):
    """As cores do desenho original, das mais usadas para as menos usadas."""
    a = np.asarray(sprite.convert("RGBA"))
    c, n = np.unique(a[a[..., 3] > 127][:, :3], axis=0, return_counts=True)
    if len(c) > maximo:
        im = Image.fromarray(a[a[..., 3] > 127][None, :, :3]).quantize(maximo, method=Image.Quantize.MEDIANCUT).convert("RGB")
        c = np.unique(np.asarray(im)[0], axis=0)
    else:
        c = c[n.argsort()[::-1]]
    return c


def meio(s, altura_do_corpo=0.55):
    """Centro da parte de cima do corpo, que não balança como as pernas."""
    y, x = np.nonzero(s[..., 3])
    return float(np.median(x[y <= y.min() + (y.max() - y.min()) * altura_do_corpo]))


def _passeio(sprites, alvo):
    """Quantas colunas cada quadro precisa andar para o corpo ficar em `alvo`."""
    # suaviza, para o corpo não tremer de um quadro para o outro
    lisos = ndimage.gaussian_filter1d([meio(s) for s in sprites], 2.0, mode="nearest")
    return [int(round(alvo - m)) for m in lisos]


def achar_volta(sprites, menor=8, maior=30, pular=3, quantos=8, pulo=0.3):
    """Trecho (início, tamanho) em que o quadro depois do fim é quase igual ao primeiro.

    `pulo`: quanto pesa a emenda ser maior que a passagem comum entre dois dos `quantos` quadros, que é quando se vê o recomeço.
    """
    v = np.stack([s.astype(np.float32) for s in sprites])
    v[..., 3] *= 1.5
    pernas = np.linspace(0.6, 1.8, v.shape[1])[None, :, None, None]  # as pernas dizem onde está o passo
    v = (v * pernas).reshape(len(v), -1)
    n2 = (v ** 2).sum(1)
    d = np.sqrt(np.clip(n2[:, None] + n2[None] - 2 * (v @ v.T), 0, None) / v.shape[1])
    melhor = None
    for p in range(menor, min(maior, len(v) - pular - 2) + 1):
        for i in range(pular, len(v) - p - 1):
            costura = (d[i, i + p] + d[i + 1, i + p + 1]) / 2
            meio = d[i, i + p // 4: i + p - p // 4 + 1].max()  # precisa ter passo no meio
            passo = np.mean([d[i + round(k * p / quantos), i + round((k + 1) * p / quantos)] for k in range(quantos - 1)])
            nota = costura / max(meio, 1e-3) + 0.004 * p + pulo * max(0, costura / max(passo, 1e-3) - 1)
            if melhor is None or nota < melhor[0]:
                melhor = (nota, i, p)
    if melhor is None:
        raise ValueError("O vídeo saiu curto demais para fechar o ciclo.")
    return melhor[1], melhor[2]


def _agitado(sprites, minimo=0.22):
    """Começo e fim da parte com movimento, para não gastar quadros com o personagem parado."""
    v = np.stack([s.astype(np.float32) for s in sprites]).reshape(len(sprites), -1)
    d = np.sqrt(((v - v[0]) ** 2).mean(-1))
    mexe = np.nonzero(d > d.max() * minimo)[0]
    if d.max() < 1 or not len(mexe):
        return 0, len(sprites) - 1
    return max(0, int(mexe[0]) - 1), min(len(sprites) - 1, int(mexe[-1]) + 1)


def escolher_quadros(s, alvo, quantos=8, repete=True, **limites):
    """Quais quadros viram o movimento: [(número, colunas que ele anda para o corpo ficar em `alvo`)].

    repete=True procura um trecho que se repete (andar, correr). False usa o vídeo inteiro (atacar, pular).
    """
    if repete:
        andar = _passeio(s, alvo)
        inicio, tamanho = achar_volta([np.roll(q, d, axis=1) for q, d in zip(s, andar)], quantos=quantos, **limites)
    else:
        andar, (inicio, fim) = [0] * len(s), _agitado(s)
        tamanho = fim - inicio
    quais = [inicio + round(k * tamanho / quantos) for k in range(quantos)]
    return [(n, andar[n]) for n in quais]


def sprites_do_filme(quadros, parado, quantos=8, repete=True, tambem=None, **limites):
    """Quadros do vídeo -> `quantos` sprites do tamanho de `parado`, o desenho que deu início ao vídeo.

    tambem: outro sprite cujas cores valem, quando no fim do vídeo aparece algo que o parado não tem.
    """
    base = np.asarray(parado.convert("RGBA"))
    paleta, celula = cores_de(parado), quadros[0].width // parado.width
    if tambem is not None:
        paleta = np.unique(np.concatenate([paleta, cores_de(tambem)]), axis=0)
    borda = _cores_da_borda(parado)
    tons = tons_de(base[base[..., 3] > 0][:, :3])
    s = [para_pixels(q, celula, paleta, da_borda=borda, tons=tons) for q in quadros]
    s = [tapar_ciscos(q, base) for q in s]
    if not all(q[..., 3].any() for q in s):
        raise ValueError("O personagem sumiu no meio do vídeo. Gere de novo.")
    return [Image.fromarray(np.roll(s[n], andou, axis=1)) for n, andou in escolher_quadros(s, meio(base), quantos, repete, **limites)]


def _altura(im):
    _, y0, _, y1 = im.getbbox()
    return y1 - y0


def _mais_baixo(sprites):
    return int(np.argmin([_altura(im) for im in sprites]))


def _entre(sprites, de, ate, quantos):
    return [sprites[i] for i in np.linspace(de, ate, quantos).round().astype(int)]


def _no_chao(desenho, como):
    """O desenho recortado em uma tela igual à de `como`, no mesmo chão e no mesmo meio."""
    x0, _, x1, chao = como.getbbox()
    tela = Image.new("RGBA", como.size)
    tela.paste(desenho, ((x0 + x1 - desenho.width) // 2, chao - desenho.height))
    return tela


def cambalhota(sprites, giros=3):
    """Um rolamento a partir de quadros em que ele só se abaixa e levanta: o quadro mais baixo gira de lado a lado no chão.

    Gira de 90 em 90 graus, que não borra nenhum pixel, para o lado esquerdo, que é para onde ele olha.
    """
    baixo, n = _mais_baixo(sprites), len(sprites)
    depois = (n - giros - 1) // 2
    encolhido = sprites[baixo]
    corpo = encolhido.crop(encolhido.getbbox())
    girando = [_no_chao(corpo.rotate(90 * k, expand=True), encolhido) for k in range(1, giros + 1)]
    return _entre(sprites, 0, baixo, n - giros - depois) + girando + _entre(sprites, baixo, n - 1, depois + 1)[1:]


def rolamento(sprites, poses):
    """Um rolamento com desenhos próprios para o giro: ele se abaixa, passa pelas `poses`, volta agachado e se levanta."""
    baixo, n = _mais_baixo(sprites), len(sprites)
    girando = [_no_chao(p.crop(p.getbbox()), sprites[0]) for p in poses]
    return [sprites[0], sprites[baixo], *girando, *_entre(sprites, baixo, n - 1, n - 2 - len(poses))]


def com_as_cores_de(sprite, paleta):
    """Troca cada cor pela mais parecida da paleta."""
    a = np.asarray(sprite.convert("RGBA")).copy()
    cheio = a[..., 3] > 0
    a[cheio, :3] = paleta[_perto(a[cheio][:, :3], paleta)]
    return Image.fromarray(a)
