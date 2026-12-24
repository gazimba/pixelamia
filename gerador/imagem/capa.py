"""Capa vista de costas: veste o boneco cinza e confere se o desenho saiu com uma peça só."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from ..configuracao import CONFIG
from .cores import para_lab, para_rgb
from .reduzir import recortar

CFG = CONFIG["capa"]


def _do_matiz(lab, cor, croma, perto=CFG["cores_pelo_nome"]["matiz"], na_sombra=0):
    """Pixels do matiz de `cor`. `na_sombra`: quanto a mais aceitar para o lado do azul e do roxo, para onde vai a cor na sombra."""
    alvo = para_lab(np.array([cor]))[0]
    matiz = np.arctan2(alvo[2], alvo[1])
    volta = np.angle(np.exp(1j * (np.arctan2(lab[..., 2], lab[..., 1]) - matiz)))
    volta *= np.sign(np.angle(np.exp(1j * (CFG["pano"]["matiz_da_sombra"] - matiz)))) or 1
    return (volta > -perto) & (volta < perto + na_sombra) & (np.hypot(lab[..., 1], lab[..., 2]) > croma)


def onde_esta(frente, pedida=None):
    """Mapa do pano da capa, forro incluído, no desenho de frente."""
    rgb, m = recortar(frente)
    cor, lab = cor_na_frente(frente, pedida), para_lab(rgb)
    if not cor:
        return np.zeros(m.shape, bool)
    pano = np.logical_or(*(_manchas_de_pano(lab, m, cor, CFG["pano"][parte]) for parte in ("luz", "forro")))
    return ndimage.binary_dilation(pano, iterations=CFG["beira_do_pano"]) & m


def _manchas_de_pano(lab, m, cor, c):
    """As manchas grandes, na parte de baixo da figura, com o matiz da capa e a claridade desta parte do pano."""
    topo, altura = _de_cima_a_baixo(m)
    escuro, claro = c["claridade"]
    onde = m & _do_matiz(lab, cor, c["croma"], c["matiz"], c["na_sombra"]) & (lab[..., 0] > escuro) & (lab[..., 0] <= claro)
    onde[:int(topo + CFG["pano"]["abaixo_de"] * altura)] = False
    partes, _ = ndimage.label(ndimage.binary_opening(onde, iterations=c["fino"]))  # brilho no metal e sombra no couro são finos
    grandes = np.bincount(partes.ravel()) >= c["area"]
    grandes[0] = False
    chao = np.zeros(len(grandes))
    np.maximum.at(chao, partes.ravel(), np.repeat(np.arange(m.shape[0]), m.shape[1]))
    grandes &= chao > topo + CFG["pano"]["desce_ate"] * altura  # escudo da cor da capa não chega às canelas
    return grandes[partes]


def _de_cima_a_baixo(m):
    """Primeira linha da figura e a altura dela."""
    linhas = np.nonzero(m.sum(1) > 3)[0]
    return linhas[0], np.ptp(linhas)


def _pontos_do_matiz(rgb, m, cor):
    """Pixels da figura, abaixo da cintura, com o matiz pedido: um escudo ou uma espada na frente da capa não contam."""
    c, linhas = CFG["cores_pelo_nome"], np.nonzero(m.sum(1) > 3)[0]
    comeco, fim = (int(linhas[0] + x * np.ptp(linhas)) for x in CFG["cor_da_frente"]["faixa"])
    pontos = rgb[comeco:fim][m[comeco:fim]]
    return pontos[_do_matiz(para_lab(pontos), cor, c["croma"])]


def cor_na_frente(desenho, pedida=None):
    """Cor da capa no desenho de frente, onde ela aparece dos dois lados das pernas. `pedida`: a cor que o texto deu a ela."""
    rgb, m = recortar(desenho)
    if pedida:
        pontos = _pontos_do_matiz(rgb, m, pedida)
        if len(pontos) >= CFG["cores_pelo_nome"]["minimo_de_pontos"]:
            return _do_lado_de_fora(_tom_claro(pontos))
    c, linhas = CFG["cor_da_frente"], np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    perto, longe = (int(x * np.ptp(np.nonzero(m.any(0))[0])) for x in c["beirada"])  # o começo é o contorno
    pontos = []
    for y in range(int(topo + c["faixa"][0] * altura), int(topo + c["faixa"][1] * altura), 2):
        xs = np.nonzero(m[y])[0]
        if len(xs) > 2 * longe:
            pontos += [rgb[y, xs[0] + perto:xs[0] + longe], rgb[y, xs[-1] - longe:xs[-1] - perto]]
    if not pontos:
        return None
    return _tom_claro(np.concatenate(pontos))


def _do_lado_de_fora(cor):
    """Se de frente só o forro escuro aparece, clareia: de costas se vê o lado que pega luz."""
    lab, claro = para_lab(np.array([cor])), CFG["cor_da_frente"]["escuro"]
    if lab[0, 0] >= claro:
        return cor
    lab[0] *= claro / lab[0, 0]
    return tuple(int(v) for v in para_rgb(lab)[0])


def _tom_claro(pontos):
    """A cor que mais aparece fora da sombra: o forro, por dentro, é mais escuro."""
    lab = para_lab(pontos)
    claros = lab[:, 0] > min(CFG["cor_da_frente"]["escuro"], np.quantile(lab[:, 0], CFG["cor_da_frente"]["mais_claros"]))
    pontos, lab = pontos[claros], lab[claros]
    meio = np.median(lab, 0)
    iguais = np.hypot(lab[:, 1] - meio[1], lab[:, 2] - meio[2]) < CFG["tinta"]
    return tuple(int(v) for v in np.median(pontos[iguais] if iguais.any() else pontos, 0))


def sem_abas(frente, corpo, coisas, pano):
    """O desenho de frente sem a parte da capa que aparece atrás do corpo, da cintura para baixo.

    É ele que mostra ao modelo quem desenhar de costas: vendo a capa ali, ele a repete atrás da que está na frente.
    Somem o `pano` que passa de trás do `corpo` do boneco e o escuro do forro em volta dele. As `coisas` na mão ficam.
    """
    c, (rgb, m) = CFG["abas"], recortar(frente)
    topo, altura = _de_cima_a_baixo(m)
    miolo, fica = ndimage.binary_erosion(corpo, iterations=c["miolo_do_corpo"]), ndimage.binary_dilation(corpo, iterations=c["folga"])
    partes, n = ndimage.label(pano)
    # retalho todo em cima do corpo é roupa da cor da capa: saiote, joelheira
    de_fora = np.r_[0, ndimage.mean(~miolo, partes, range(1, n + 1))] > c["de_fora"]
    linha = (np.arange(m.shape[0])[:, None] - topo) / altura
    embaixo = linha > CFG["pano"]["abaixo_de"]
    forro = ~fica & (para_lab(rgb)[..., 0] < c["escuro"]) & (linha < c["escuro_ate"])  # nas botas, o escuro é delas
    atras = de_fora[partes] & ~miolo & (linha < c["pano_ate"])
    apaga = embaixo & ~coisas & (atras | forro)
    fica |= coisas
    partes, _ = ndimage.label(m & ~apaga)
    solto = (np.bincount(partes.ravel()) < c["cisco"])[partes]
    saida = rgb.copy()
    saida[apaga | (embaixo & ~fica & (solto | ~m))] = 255
    return Image.fromarray(saida)


def _tamanho_na_frente(desenho, pedida):
    """Metade da largura da barra da capa e a altura em que ela termina, no desenho de frente, em relação à altura do personagem."""
    m, pano = recortar(desenho)[1], onde_esta(desenho, pedida)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    a, b = (int(topo + x * altura) for x in CFG["barra"])
    xs = np.nonzero(pano[a:b].any(0))[0]
    if not len(xs):
        return 0, CFG["altura"][1]
    fim = np.nonzero(pano.sum(1) > CFG["pontas_soltas"])[0]
    barra = np.clip((fim[-1] - topo) / altura, *CFG["comprimento"]) if len(fim) else CFG["altura"][1]
    return min(CFG["largura_maxima"], np.ptp(xs) / 2 / altura), float(barra)


def _pregas(u, t, caimento):
    """Quanto cada ponto da capa clareia ou escurece. `u`: de -1 a 1 na largura; `t`: de 0, nos ombros, a 1, na barra."""
    luz = np.zeros(u.shape)
    for em_cima, embaixo, comeco, largura, tom in CFG["pregas"]:
        desce = np.clip((t - comeco) / (1 - comeco), 0, 1)
        centro = em_cima + (embaixo - em_cima) * desce ** 1.5  # cai reta e abre perto da barra
        luz[(t >= comeco) & (np.abs(u - centro) < largura * (0.25 + 0.75 * desce))] = tom
    for fundura, meia, tom in caimento:  # o pano cede entre os ombros, em curvas
        curva = fundura * (1 - (u / meia) ** 2)
        luz[(np.abs(u) < meia) & (np.abs(t - curva) < CFG["traco_do_caimento"] * (1 - np.abs(u) / meia))] = tom
    return luz


def _pano(altura, meia, cor, caimento):
    """A capa sozinha: cor e recorte de um pano preso nos ombros, com pregas e barra ondulada. `meia`: metade da largura da barra."""
    alto = int(altura * (1 + CFG["onda"]["altura"] * 2))
    y, x = np.mgrid[:alto, -int(meia * 1.05):int(meia * 1.05) + 1]
    t = y / altura
    lado = np.interp(t, *np.transpose(CFG["lateral"])) * meia
    u = x / lado
    onda = CFG["onda"]
    barra = 1 + onda["altura"] * (np.sin(u * onda["voltas"] * np.pi + onda["comeco"]) + onda["pontas"] * np.abs(u) ** 3)
    dentro = (np.abs(u) <= 1) & (t <= barra) & (t >= CFG["gola"] * (np.abs(u) ** 2))
    luz = _pregas(u, t / barra, caimento)[..., None]
    rgb = np.clip(np.array(cor) * (1 + np.minimum(luz, 0)) + np.maximum(luz, 0) * 255, 0, 255)
    rgb[dentro & ~ndimage.binary_erosion(dentro, iterations=CFG["contorno"])] = np.array(cor) * 0.3
    return Image.fromarray(np.dstack([rgb, dentro * 255]).astype(np.uint8), "RGBA")


def cor_do_pano(frente, pedida=None):
    """A cor em que a capa sai no boneco: a do desenho de frente ou, sem ele, cinza."""
    return (cor_na_frente(frente, pedida) if frente else None) or tuple(CFG["cinza"])


def vestir(boneco, frente=None, cor_pedida=None, capuz=False):
    """O boneco de costas com uma capa inteira por cima, dos ombros às canelas.

    Com o desenho de `frente`, ela tem a cor, a largura e o comprimento de lá. Se fosse menor, o modelo
    desenharia a sobra como outra capa, atrás do corpo. Duas curvas fundas entre os ombros viram um `capuz` caído.
    """
    ys, xs = np.nonzero(np.asarray(boneco.convert("L")) < 235)
    corpo, (ombros, barra) = np.ptp(ys), CFG["altura"]
    largura, barra = _tamanho_na_frente(frente, cor_pedida) if frente else (0, barra)
    meia = max(np.ptp(xs) / 2 * CFG["abertura"], largura * corpo)
    pano = _pano((barra - ombros) * corpo, meia, cor_do_pano(frente, cor_pedida), CFG["caimento"]["com_capuz" if capuz else "sem_capuz"])
    im = boneco.convert("RGB")
    im.paste(pano, (round((xs.min() + xs.max() - pano.width) / 2), int(ys.min() + ombros * corpo)), pano)
    return im


def vestir_de_lado(boneco, frente, cor_pedida=None):
    """O boneco virado para a esquerda com a capa caindo dos ombros, atrás das costas."""
    c = CFG["de_lado"]
    ys, xs = np.nonzero(np.asarray(boneco.convert("L")) < 235)
    altura, cor = np.ptp(ys), np.array(cor_do_pano(frente, cor_pedida))

    def na_tela(pontos):
        return [(xs.mean() + x * altura, ys.min() + y * altura) for x, y in pontos]

    im = boneco.convert("RGB")
    d, contorno = ImageDraw.Draw(im), tuple(int(v) for v in cor * 0.3)
    d.polygon(na_tela(c["pano"]), fill=tuple(int(v) for v in cor), outline=contorno, width=CFG["contorno"])
    for prega in c["pregas"]:
        d.line(na_tela(prega), fill=tuple(int(v) for v in cor * c["tom_da_prega"]), width=int(c["traco"] * altura), joint="curve")
    return im


def _mesmo_pano(lab, cor):
    """Pixels da cor da capa, na luz ou na sombra das pregas: a sombra muda a claridade e a força da cor, não o matiz."""
    croma = np.hypot(cor[1], cor[2])
    if croma > CFG["cinza_ate"]:
        a, b = cor[1:] / croma
        tinta = (np.abs(lab[..., 1] * b - lab[..., 2] * a) < CFG["tinta"]) & (lab[..., 1] * a + lab[..., 2] * b > croma / 3)
    else:
        tinta = np.hypot(lab[..., 1] - cor[1], lab[..., 2] - cor[2]) < CFG["tinta"]
    return tinta & (np.abs(lab[..., 0] - cor[0]) < CFG["claridade"])


def inteira(desenho, cor):
    """De 0 a 1, quanto do meio da figura, entre a cintura e as canelas, tem a tinta da capa. Perna ou cinto à mostra abaixam.

    `cor`: a que a capa tem no boneco. Sem ela, uma roupa lisa passaria por capa.
    """
    rgb, m = recortar(desenho)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    faixa = np.s_[int(topo + CFG["faixa"][0] * altura):int(topo + CFG["faixa"][1] * altura):4, ::4]
    m, lab = m[faixa], para_lab(rgb[faixa].reshape(-1, 3)).reshape(*m[faixa].shape, 3)
    meio, lado = m.shape[1] // 2, int(CFG["miolo"] * altura / 4)  # braços, espada e escudo ficam fora da conta
    m, lab = m[:, meio - lado:meio + lado], lab[:, meio - lado:meio + lado]
    cor = para_lab(np.array([cor]))[0]
    return float(((_mesmo_pano(lab, cor) & m).sum(1) / np.maximum(1, m.sum(1))).mean())
