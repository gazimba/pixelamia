"""Capa vista de costas: veste o boneco cinza e confere se o desenho saiu com uma peça só."""
import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import CONFIG
from .cores import para_lab, para_rgb
from .reduzir import recortar

CFG = CONFIG["capa"]


def _do_matiz(lab, cor, croma, perto=CFG["cores_pelo_nome"]["matiz"]):
    alvo = para_lab(np.array([cor]))[0]
    volta = np.arctan2(lab[..., 2], lab[..., 1]) - np.arctan2(alvo[2], alvo[1])
    return (np.abs(np.angle(np.exp(1j * volta))) < perto) & (np.hypot(lab[..., 1], lab[..., 2]) > croma)


def viva(cor):
    lab = para_lab(np.array([cor]))[0]
    return bool(np.hypot(lab[1], lab[2]) > CFG["cor_viva"])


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
    onde = m & _do_matiz(lab, cor, c["croma"], c["matiz"]) & (lab[..., 0] > c["claridade"][0]) & (lab[..., 0] <= c["claridade"][1])
    onde[:int(topo + CFG["pano"]["abaixo_de"] * altura)] = False
    partes, _ = ndimage.label(ndimage.binary_opening(onde, iterations=c["fino"]))  # brilho no metal e sombra no couro são finos
    grandes = np.bincount(partes.ravel()) >= c["area"]
    grandes[0] = False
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


def sem_abas(frente, pano=None):
    """O desenho de frente sem as pontas da capa que aparecem dos lados das pernas.

    É ele que mostra ao modelo quem desenhar de costas: vendo as pontas, ele as repete atrás da capa que está na frente.
    Com o mapa do `pano`, só ele some, também entre as pernas: a espada e o escudo que passam ali ficam.
    """
    rgb, m = recortar(frente)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    tronco = np.nonzero(m[topo:int(topo + 0.3 * altura)].any(0))[0]
    meio = (tronco[0] + tronco[-1]) / 2
    saida = np.asarray(frente.convert("RGB")).copy()
    longe = np.abs(np.arange(m.shape[1]) - meio)
    if pano is not None:
        partes, _ = ndimage.label(m & ~pano)
        ciscos = np.bincount(partes.ravel()) < CFG["cisco"]
        abaixo = np.arange(m.shape[0])[:, None] > topo + CFG["pano"]["abaixo_de"] * altura
        saida[abaixo & (pano | (m & ciscos[partes]))] = 255
        return Image.fromarray(saida)
    for comeco, fim, metade in CFG["abas"]:
        faixa = np.s_[int(topo + comeco * altura):int(topo + fim * altura)]
        saida[faixa][:, longe > metade * altura] = 255
    return Image.fromarray(saida)


def _largura_na_frente(desenho, pedida):
    """Metade da largura da barra da capa no desenho de frente, em relação à altura do personagem."""
    m, pano = recortar(desenho)[1], onde_esta(desenho, pedida)
    linhas = np.nonzero(m.sum(1) > 3)[0]
    topo, altura = linhas[0], np.ptp(linhas)
    a, b = (int(topo + x * altura) for x in CFG["barra"])
    xs = np.nonzero(pano[a:b].any(0))[0]
    return min(CFG["largura_maxima"], np.ptp(xs) / 2 / altura) if len(xs) else 0


def _pregas(u, t, capuz):
    """Quanto cada ponto da capa clareia ou escurece. `u`: de -1 a 1 na largura; `t`: de 0, nos ombros, a 1, na barra."""
    luz = np.zeros(u.shape)
    for em_cima, embaixo, comeco, largura, tom in CFG["pregas"]:
        desce = np.clip((t - comeco) / (1 - comeco), 0, 1)
        centro = em_cima + (embaixo - em_cima) * desce ** 1.5  # cai reta e abre perto da barra
        luz[(t >= comeco) & (np.abs(u - centro) < largura * (0.25 + 0.75 * desce))] = tom
    for fundura, meia, tom in CFG["caimento"] if capuz else ():  # o modelo vê as curvas entre os ombros como capuz
        curva = fundura * (1 - (u / meia) ** 2)
        luz[(np.abs(u) < meia) & (np.abs(t - curva) < CFG["traco_do_caimento"] * (1 - np.abs(u) / meia))] = tom
    return luz


def _pano(altura, meia, cor, capuz):
    """A capa sozinha: cor e recorte de um pano preso nos ombros, com pregas e barra ondulada. `meia`: metade da largura da barra."""
    alto = int(altura * (1 + CFG["onda"]["altura"] * 2))
    y, x = np.mgrid[:alto, -int(meia * 1.05):int(meia * 1.05) + 1]
    t = y / altura
    lado = np.interp(t, *np.transpose(CFG["lateral"])) * meia
    u = x / lado
    onda = CFG["onda"]
    barra = 1 + onda["altura"] * (np.sin(u * onda["voltas"] * np.pi + onda["comeco"]) + onda["pontas"] * np.abs(u) ** 3)
    dentro = (np.abs(u) <= 1) & (t <= barra) & (t >= CFG["gola"] * (np.abs(u) ** 2))
    luz = _pregas(u, t / barra, capuz)[..., None]
    rgb = np.clip(np.array(cor) * (1 + np.minimum(luz, 0)) + np.maximum(luz, 0) * 255, 0, 255)
    rgb[dentro & ~ndimage.binary_erosion(dentro, iterations=CFG["contorno"])] = np.array(cor) * 0.3
    return Image.fromarray(np.dstack([rgb, dentro * 255]).astype(np.uint8), "RGBA")


def cor_do_pano(frente, pedida=None):
    """A cor em que a capa sai no boneco: a do desenho de frente ou, sem ele, cinza."""
    return (cor_na_frente(frente, pedida) if frente else None) or tuple(CFG["cinza"])


def vestir(boneco, frente=None, cor_pedida=None, capuz=False):
    """O boneco de costas com uma capa inteira por cima, dos ombros às canelas.

    Com o desenho de `frente`, ela tem a cor de lá e cobre toda a largura que aparece lá. Se fosse mais estreita, o modelo
    desenharia a sobra como outra capa, atrás do corpo.
    """
    ys, xs = np.nonzero(np.asarray(boneco.convert("L")) < 235)
    corpo, (ombros, barra) = np.ptp(ys), CFG["altura"]
    meia = max(np.ptp(xs) / 2 * CFG["abertura"], _largura_na_frente(frente, cor_pedida) * corpo if frente else 0)
    pano = _pano((barra - ombros) * corpo, meia, cor_do_pano(frente, cor_pedida), capuz)
    im = boneco.convert("RGB")
    im.paste(pano, (round((xs.min() + xs.max() - pano.width) / 2), int(ys.min() + ombros * corpo)), pano)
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
