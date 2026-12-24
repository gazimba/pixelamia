"""O que o personagem segura, visto de costas: sai do desenho de frente, espelhado, e entra no boneco que o modelo segue."""
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from ..configuracao import CONFIG
from .reduzir import recortar

CFG = CONFIG["armas"]


def corpo(boneco):
    """Onde está o boneco cinza na tela."""
    return np.asarray(boneco.convert("L")) < CFG["fundo"]


def _altura(m):
    """Primeira e última linha da figura perto do meio da tela, onde só há corpo: um cajado mais alto que ele não conta."""
    meio, perto = m.shape[1] // 2, int(m.shape[1] * CFG["meio"])
    linhas = np.nonzero(m[:, meio - perto:meio + perto].any(1))[0]
    return (linhas[0], linhas[-1]) if len(linhas) else (0, m.shape[0])  # desenho sem figura no meio


def _encaixe(boneco, frente):
    """(escala, primeira linha do boneco, primeira linha do personagem) para um ficar do tamanho do outro."""
    (a0, a1), (b0, b1) = _altura(corpo(boneco)), _altura(recortar(frente)[1])
    return (b1 - b0) / (a1 - a0), a0, b0


def do_tamanho_de(boneco, frente):
    """O boneco na altura e no lugar em que o personagem saiu de frente, para as coisas na mão caírem no lugar."""
    escala, a0, b0 = _encaixe(boneco, frente)
    maior = boneco.convert("RGB").resize([round(n * escala) for n in boneco.size], Image.LANCZOS)
    tela = Image.new("RGB", boneco.size, "white")
    tela.paste(maior, ((tela.width - maior.width) // 2, round(b0 - a0 * escala)))
    return tela


def _perna_aberta(m, fora):
    """O que continua, sem falha, do corpo para fora em cada linha: nas linhas de baixo, é perna ou bota de quem pisa largo."""
    esquerda, direita = (np.nonzero(~fora)[0][i] for i in (0, -1))
    perna = np.zeros(m.shape, bool)
    perna[:, :esquerda] = np.logical_and.accumulate(m[:, :esquerda][:, ::-1], 1)[:, ::-1]
    perna[:, direita + 1:] = np.logical_and.accumulate(m[:, direita + 1:], 1)
    return perna


def seguradas(frente, quantas, pano=None):
    """Recorte do que está longe do corpo no desenho de `frente`, já do lado em que aparece de costas.

    `quantas`: valem as maiores entre as que vão além de manga e ombreira.
    `pano`: onde está a capa, que não conta como coisa na mão.
    """
    rgb, m = recortar(frente)
    topo, base = _altura(m)
    longe = np.abs(np.arange(m.shape[1]) - m.shape[1] / 2) / (base - topo)
    fora = m & (longe > CFG["do_corpo"])
    if pano is not None:
        fora &= ~pano
    embaixo = int(topo + CFG["pernas"]["abaixo_de"] * (base - topo))
    fora[embaixo:] &= ~(_perna_aberta(m[embaixo:], longe > CFG["do_corpo"]) & (longe < CFG["pernas"]["ate"]))
    miolo = ndimage.binary_opening(fora, iterations=CFG["fino"])  # contorno e fiapo de cabelo somem aqui
    fora = ndimage.binary_closing(miolo, iterations=CFG["fino"] * 2) & m | miolo
    em_pe = ndimage.binary_opening(fora, np.ones((CFG["em_pe"], 1)))  # perto do chão, cabo e lâmina são altos; retalho de capa, não
    fora[embaixo:] &= em_pe[embaixo:]
    partes, n = ndimage.label(fora)
    alcance = ndimage.maximum(np.broadcast_to(longe, m.shape), partes, range(1, n + 1)) if n else np.zeros(0)
    area = np.bincount(partes.ravel(), minlength=n + 1)[1:] * (alcance > CFG["alcance"])
    fica = np.isin(partes, [i + 1 for i in np.argsort(-area)[:quantas] if area[i]])
    return ImageOps.mirror(Image.fromarray(np.dstack([rgb, fica * 255]).astype(np.uint8), "RGBA"))


def atras_de_quem_vira(coisas):
    """Se, com ele virado para a esquerda, a única coisa na mão ficaria atrás do corpo. `coisas`: vistas de costas, ao contrário."""
    xs = np.nonzero(np.asarray(coisas)[..., 3])[1]
    return bool(len(xs)) and xs.mean() < coisas.width / 2


def ao_lado(boneco, coisas):
    """O boneco virado para a esquerda com o escudo no braço de perto, por cima do corpo, e a arma na mão da frente.

    Sem isso o modelo deixa o corpo de frente, para as duas coisas caberem onde estavam.
    """
    im, c = boneco.convert("RGB"), CFG["de_lado"]
    ys, xs = np.nonzero(corpo(im))
    altura, solta = np.ptp(ys), ImageOps.mirror(coisas)
    metade = solta.width // 2
    arma, escudo = solta.crop((0, 0, metade, solta.height)), solta.crop((metade, 0, solta.width, solta.height))
    for coisa, lugar, ponto in ((arma, xs.min() + c["arma"] * altura, 2), (escudo, xs.mean() + c["escudo"] * altura, 1)):
        caixa = coisa.getbbox()
        if caixa:  # `ponto`: a arma encosta na mão pela ponta de dentro; o escudo, pelo meio
            coisa = coisa.crop(caixa)
            im.paste(coisa, (round(lugar - coisa.width * ponto / 2), caixa[1]), coisa)
    return im


def por_atras(boneco, coisas):
    """O boneco com as coisas na mão atrás dele: de costas, o braço e a capa ficam na frente do escudo."""
    im = boneco.convert("RGB")
    im.paste(coisas, mask=Image.fromarray(_a_mostra(boneco, coisas).astype(np.uint8) * 255))
    return im


def achar_mao(frente, coisas, ate_do_cabo=1):
    """(x, y, altura da figura) da mão que segura a arma, vista de costas: onde o cabo engrossa, na altura dos braços.

    `ate_do_cabo`: parte da arma, a partir do corpo, em que a mão pode estar; na espada, só o punho.
    """
    c = CFG["mao"]
    topo, base = _altura(recortar(frente)[1])
    altura, tem = base - topo, np.asarray(coisas)[..., 3] > 0
    meio_da_tela = tem.shape[1] // 2
    if tem[:, meio_da_tela:].any():  # com arma e escudo, o escudo fica do outro lado
        tem[:, :meio_da_tela] = False
    ys, xs = np.nonzero(tem)
    if not len(xs):
        return None
    meio = np.array([xs.mean(), ys.mean()])
    eixo = np.linalg.svd(np.cov(np.array([xs, ys])))[0][:, 0]
    longo = ((np.array([xs, ys]).T - meio) @ eixo).round().astype(int)
    grosso = np.bincount(longo - longo.min()).astype(float)
    grosso = ndimage.gaussian_filter1d(grosso, c["alisa"] * altura, mode="constant")
    pontos = meio + (np.arange(len(grosso)) + longo.min())[:, None] * eixo
    braco = (pontos[:, 1] > topo + c["entre"][0] * altura) & (pontos[:, 1] < topo + c["entre"][1] * altura)
    do_corpo = np.arange(len(grosso)) / len(grosso)
    if abs(pontos[0, 0] - meio_da_tela) > abs(pontos[-1, 0] - meio_da_tela):
        do_corpo = 1 - do_corpo
    braco &= do_corpo <= ate_do_cabo
    braco &= np.abs(pontos[:, 0] - meio_da_tela) < c["ate"] * altura
    if not braco.any():
        return None
    x, y = pontos[np.argmax(np.where(braco, grosso, -1))]
    return float(x), float(y), float(altura)


def so_o_cabo(im, mao):
    """A imagem sem o que passa do punho para fora do corpo: de frente é a pulseira; de costas ela ficaria solta depois da mão."""
    c, (x, y, altura) = CFG["mao"], mao
    linhas, colunas = np.ogrid[:im.height, :im.width]
    fora = (colunas - x) * np.sign(x - im.width / 2)
    solta = (np.abs(linhas - y) < c["pulseira"][1] * altura) & (fora > c["raio"] * altura) & (fora < c["pulseira"][0] * altura)
    nada = Image.new(im.mode, im.size, (255,) * 3 + (0,) * (len(im.mode) - 3))
    return Image.composite(nada, im, Image.fromarray(solta))


def no_boneco(boneco, frente, x, y):
    """O ponto (x, y) da tela no boneco antes de `do_tamanho_de`."""
    escala, a0, b0 = _encaixe(boneco, frente)
    return (x - boneco.width / 2) / escala + boneco.width / 2, (y - b0) / escala + a0


def sem_dedos(desenho, mao):
    """O desenho com a mão da arma lisa, da cor dela: vendo os dedos de frente, o modelo os repete nas costas."""
    x, y, altura = mao
    rgb, m = recortar(desenho)
    linhas, colunas = np.ogrid[:m.shape[0], :m.shape[1]]
    onde = m & (np.hypot(colunas - x, linhas - y) < CFG["mao"]["raio"] * altura)
    if not onde.any():
        return desenho
    saida = np.asarray(desenho.convert("RGB")).copy()
    saida[onde] = np.median(rgb[onde], 0)
    return Image.fromarray(saida)


def _a_mostra(boneco, coisas):
    return (np.asarray(coisas)[..., 3] > 0) & ~corpo(boneco)


def aparecem(desenho, boneco, coisas):
    """De 0 a 1, quanto das coisas que o boneco não cobre foi mesmo desenhado no lugar."""
    onde = _a_mostra(boneco, coisas)
    return float(recortar(desenho)[1][onde].mean()) if onde.any() else 1.0


def sem_sobra(desenho, guia, ate=None):
    """De 0 a 1: perde pontos o desenho com um pedaço grande longe do guia, como outra arma ou a capa voando.

    `ate`: olhar só as colunas antes dessa. De lado, na frente do corpo só deve haver a arma.
    """
    c, m = CFG["sobra"], recortar(desenho)[1].copy()
    if ate is not None:
        m[:, ate:] = False
    fora = ndimage.binary_opening(m & ~ndimage.binary_dilation(corpo(guia), iterations=c["folga"]), iterations=CFG["fino"])
    partes, n = ndimage.label(fora)
    return 1 - float(np.bincount(partes.ravel())[1:].max() / recortar(desenho)[1].sum()) if n else 1.0


def _repetidas(desenho, boneco, coisas):
    """Onde uma arma aparece também do lado em que estava de frente, e só ali: fora do corpo e longe da arma certa."""
    certas = np.asarray(coisas)[..., 3] > 0
    fica = ndimage.binary_dilation(certas | corpo(boneco), iterations=CFG["folga_das_certas"])
    m, apaga = recortar(desenho)[1], np.zeros(certas.shape, bool)
    lugares, n = ndimage.label(certas[:, ::-1])
    for i in range(1, n + 1):
        lugar = lugares == i
        vazio = lugar & ~fica
        if vazio.any() and m[vazio].mean() > CFG["repetida"]:
            apaga |= ndimage.binary_dilation(lugar, iterations=CFG["folga"]) & ~fica
    return apaga


def uma_de_cada(desenho, boneco, coisas):
    """1 se nenhuma arma se repete, 0 se alguma se repete."""
    return float(not _repetidas(desenho, boneco, coisas).any())


def sem_repetidas(desenho, boneco, coisas):
    """Apaga a arma repetida. Perto da certa pode ficar um resto: melhor é o desenho que já sai sem ela."""
    apaga, m = _repetidas(desenho, boneco, coisas), recortar(desenho)[1]
    if not apaga.any():
        return desenho
    partes, _ = ndimage.label(m & ~apaga)
    rgb = np.asarray(desenho.convert("RGB")).copy()
    rgb[apaga | (m & (np.bincount(partes.ravel()) < CFG["solto"])[partes])] = 255
    return Image.fromarray(rgb)
