"""O boneco 3D em pé, pintado com as cores da roupa do personagem.

O modelo copia o que vê: com a frente pronta ao lado de um boneco cinza, ele desenha a frente de novo e vira só a cabeça. Pintado, o
boneco de costas já diz onde fica cada roupa, e a frente entra sem as mãos e sem as botas, para mostrar só o estilo e os tecidos.
"""
from functools import lru_cache

import numpy as np
from PIL import Image
from scipy import ndimage

from ..configuracao import AQUI, CONFIG
from .cores import para_lab, para_rgb
from .reduzir import recortar

CFG = CONFIG["manequim"]
GUIAS = AQUI / "ajustes" / "guias"
PARTES = {nome: n for n, nome in enumerate(
    ("cabeca", "tronco", "braco", "antebraco", "mao", "coxa", "canela", "pe", "cano", "sola", "pulso", "nuca"), start=1)}
# a perna de baixo da calça e o cano da bota ficam na sombra: com o mesmo tom, vale a cor da parte vizinha
VIZINHAS = {"antebraco": "braco", "pulso": "antebraco", "canela": "coxa", "cano": "pe"}
CINZA = 185  # o tom do boneco onde a luz bate de frente
FRENTE = "baixo"
TAMANHO = tuple(CFG["tamanho"])  # um quadro alto: cada mão ganha pontos, e o modelo acerta para que lado ela está virada
TAMANHO_DA_POSE = tuple(CFG["tamanho_da_pose"])  # quadrado, para caber a arma; o corpo tem o mesmo tamanho depois de `no_quadrado`


@lru_cache(maxsize=16)
def _ler(nome, modo):
    with Image.open(GUIAS / f"{nome}.png") as im:
        a = np.asarray(im.convert(modo))
    a.flags.writeable = False
    return a


def partes(direcao):
    """O número da parte do corpo em cada ponto, do boneco em pé."""
    return _ler(f"corpo-{direcao}-partes", "L")


def cinza(direcao):
    """O boneco sem cor, em fundo branco: serve para a primeira vista, quando ainda não há personagem."""
    return _no_branco(_ler(f"corpo-{direcao}", "RGBA"))


def _no_branco(*camadas):
    inteiro = Image.new("RGBA", camadas[0].shape[1::-1], "white")
    for camada in camadas:
        inteiro.alpha_composite(Image.fromarray(camada))
    return inteiro.convert("RGB")


def cor_que_mais_aparece(rgb):
    """O tom que mais aparece, na claridade média dele. A média de tudo misturaria a roupa com o traço e com a pele."""
    if len(rgb) < CFG["menor_amostra"]:
        return None
    lab = para_lab(rgb[::max(1, len(rgb) // CFG["amostra"])])
    sem_traco = lab[lab[:, 0] > CFG["traco"]]
    lab = sem_traco if len(sem_traco) > len(lab) * CFG["roupa_preta"] else lab
    perto = ((lab[:, None, 1:] - lab[None, :, 1:]) ** 2).sum(-1) < CFG["mesmo_tom"] ** 2
    tom = lab[perto[perto.sum(1).argmax()]]
    return np.array([np.percentile(tom[:, 0], CFG["claridade"]), *np.median(tom[:, 1:], 0)])


def _mesmo_tom(a, b, claridade=np.inf):
    return np.hypot(*(a - b)[1:]) < CFG["mesmo_tom"] and abs(a[0] - b[0]) < claridade


def _perto(lab, cor):
    return np.hypot(lab[..., 1] - cor[1], lab[..., 2] - cor[2]) < CFG["mesmo_tom"]


def _cabelo_e_nuca(rgb, figura, cabeca):
    """O que há em cima e dos lados da testa, que é o que se vê de costas: cabelo, capuz ou elmo. Careca, sobra a pele.

    A nuca é da cor da pele, a não ser que o cabelo desça pelos lados do pescoço.
    """
    c, meio = CFG["cabelo"], cabeca.shape[1] / 2
    linhas, colunas = np.mgrid[:cabeca.shape[0], :cabeca.shape[1]]
    topo, alto = np.nonzero(cabeca.any(1))[0][0], np.ptp(np.nonzero(cabeca.any(1))[0])
    longe, descida = np.abs(colunas - meio) / alto, (linhas - topo) / alto
    pele = cor_que_mais_aparece(rgb[figura & (longe < c["rosto"][0]) & (descida > c["rosto"][1]) & (descida < c["rosto"][2])])
    em_volta = rgb[figura & (longe < c["ate_o_lado"]) & (descida < c["ate_em_baixo"])]
    if pele is None:
        return (cor_que_mais_aparece(em_volta),) * 2
    lab = para_lab(em_volta)
    diferente = (np.hypot(*(lab - pele)[:, 1:].T) > CFG["mesmo_tom"]) | (np.abs(lab[:, 0] - pele[0]) > c["claridade"])
    outra = em_volta[diferente & (lab[:, 0] > c["traco"])]
    cabelo = cor_que_mais_aparece(outra) if len(outra) > len(em_volta) * c["pouco"] else None
    if cabelo is None:
        return pele, pele
    ao_lado = (longe > c["pescoco"][0]) & (longe < c["pescoco"][1]) & (descida > c["pescoco"][2]) & (descida < c["pescoco"][3])
    no_pescoco = para_lab(rgb[ao_lado])
    comprido = (_perto(no_pescoco, cabelo) & (np.abs(no_pescoco[:, 0] - cabelo[0]) < c["claridade"])).mean() > c["comprido"]
    return cabelo, cabelo if comprido else pele


def cores_da_roupa(frente):
    """A cor de cada parte do corpo no desenho de frente, em Lab. `frente` tem o tamanho do boneco."""
    rgb, figura = recortar(frente)
    partes = _ler(f"corpo-{FRENTE}-partes", "L")
    onde = {nome: partes == n for nome, n in PARTES.items()}
    # o meio do peito pode ser a camisa por baixo do casaco; dos lados está a roupa que dá a volta nas costas
    largura = partes.shape[1]
    onde["tronco"] &= np.abs(np.arange(largura) - largura / 2) > CFG["meio_do_peito"] * largura
    achadas = {nome: cor_que_mais_aparece(rgb[m & figura]) for nome, m in onde.items()}
    achadas["cabeca"], achadas["nuca"] = _cabelo_e_nuca(rgb, figura, onde["cabeca"])
    cores = {nome: cor for nome, cor in achadas.items() if cor is not None}
    for nome, vizinha in VIZINHAS.items():
        if nome in cores and vizinha in cores and _mesmo_tom(cores[nome], cores[vizinha], CFG["sombra"]):
            cores[nome] = cores[vizinha]
    return cores


def cabelo_curto(cores):
    """A nuca aparece: a cor dela é a da pele, e não a do cabelo."""
    return "nuca" in cores and not np.allclose(cores["nuca"], cores["cabeca"])


def alto_da_bota(frente, cores):
    """A linha em que o cano da bota começa no desenho de frente, ou None. É o risco mais alto, de lado a lado da perna, que tem a cor
    da bota logo embaixo. Com a calça da mesma cor, só ele separa as duas."""
    if "pe" not in cores:
        return None
    c, partes, lab = CFG["cano"], _ler(f"corpo-{FRENTE}-partes", "L"), para_lab(np.asarray(frente))
    perna = np.isin(partes, [PARTES[p] for p in ("canela", "cano")])
    miolo = ndimage.binary_erosion(perna, structure=np.ones((1, c["beira"])))
    risco = ndimage.binary_dilation(lab[..., 0] < c["risco"], structure=np.ones((c["curva"], 1)))
    da_bota = ndimage.uniform_filter1d((_perto(lab, cores["pe"]) | (lab[..., 0] < c["risco"])).astype(float), c["curva"], axis=0)
    da_bota = np.roll(da_bota, -2 * c["curva"], 0) > 0.5  # olha um pouco abaixo do risco
    meio = partes.shape[1] // 2

    def cheias(mascara, lado):
        return (mascara & miolo)[:, lado].sum(1) / np.maximum(miolo[:, lado].sum(1), 1) > c["de_lado_a_lado"]

    linhas = np.nonzero(np.all([cheias(m, lado) for m in (risco, da_bota) for lado in (np.s_[:meio], np.s_[meio:])], axis=0))[0]
    return int(linhas[0]) + c["curva"] // 2 if len(linhas) else None


def barra_da_roupa(frente, cores):
    """A linha em que a jaqueta ou o colete acaba, por cima da calça, ou None: ela acaba na cintura ou as duas têm a mesma cor."""
    if not {"tronco", "coxa"} <= set(cores) or _mesmo_tom(cores["tronco"], cores["coxa"], CFG["sombra"]):
        return None
    c, partes, lab = CFG["barra"], _ler(f"corpo-{FRENTE}-partes", "L"), para_lab(np.asarray(frente))
    # o meio pode ser a camisa por baixo, e nas beiras estão as mãos
    longe = np.abs(np.arange(partes.shape[1]) - partes.shape[1] / 2)
    lab = lab[:, (longe > c["de"]) & (longe < c["ate"])]

    def quanto(nome):
        return (_perto(lab, cores[nome]) & (np.abs(lab[..., 0] - cores[nome][0]) < c["claridade"])).mean(1)

    cintura = np.nonzero((partes == PARTES["coxa"]).any(1))[0][0]
    calca = np.nonzero(ndimage.uniform_filter1d(quanto("coxa") - quanto("tronco"), c["liso"])[cintura:] > 0)[0]
    return int(cintura + calca[0]) if len(calca) and calca[0] > c["menor"] else None


def friso(frente, cores, bota=None):
    """A cor do friso da roupa e as juntas que ele contorna: {"cor", "onde": nomes de `JUNTAS`}. None se não houver.

    O modelo só repete o friso onde o vê, e nas referências a frente vai sem as mãos e sem as pernas de baixo.
    """
    c, partes = CFG["friso"], _ler(f"corpo-{FRENTE}-partes", "L")
    rgb, figura = recortar(frente)
    lab, conhecidas = para_lab(rgb), [cores[p] for p in ("tronco", "coxa", "canela", "pe", "mao") if p in cores]
    croma = np.hypot(lab[..., 1], lab[..., 2])
    outra = figura & (lab[..., 0] > c["claridade"]) & (croma > c["croma"]) & ~np.any([_perto(lab, cor) for cor in conhecidas], axis=0)
    no_corpo = outra & np.isin(partes, [PARTES[p] for p in ("tronco", "coxa", "canela", "cano", "pe")])
    cor = cor_que_mais_aparece(rgb[no_corpo])
    if cor is None:
        return None
    igual, onde = outra & _perto(lab, cor), []
    for junta, (linha, membro) in _juntas(partes, bota).items():
        perto = membro & (np.abs(np.arange(len(partes))[:, None] - linha) < c["perto"])
        larguras = (igual & perto).sum(1) / np.maximum(perto.sum(1), 1)
        if np.sort(larguras)[-c["grosso"]:].mean() > c["largura"]:
            onde.append(junta)
    return {"cor": cor, "onde": onde} if onde else None


def _juntas(partes, bota=None):
    """Onde um friso costuma dar a volta: a linha e a parte do corpo de cada junta."""
    def do(*nomes):
        return np.isin(partes, [PARTES[p] for p in nomes])

    achadas = {"pulso": (np.nonzero(do("mao").any(1))[0][0], do("pulso", "antebraco", "mao")),
               "tornozelo": (np.nonzero(do("pe").any(1))[0][0], do("pe", "cano"))}
    return achadas | ({"bota": (bota, do("canela", "cano"))} if bota else {})


def medidas(frente, cores, direcao):
    """O que `vestido` copia do desenho de frente, para as três vistas combinarem."""
    pernas = largura_das_pernas(frente)
    if pernas is None:  # debaixo de uma roupa comprida não dá para saber onde a bota começa
        return {}
    # de lado as pernas têm outra largura
    bota = alto_da_bota(frente, cores)
    return {"bota": bota, "friso": friso(frente, cores, bota), "barra": barra_da_roupa(frente, cores),
            "pernas": pernas if direcao == "cima" else None}


def pintar(cores, boneco, partes):
    """O boneco RGBA com a cor de cada parte e a luz e a sombra do 3D."""
    luz = boneco[..., :3].mean(-1, keepdims=True) / CINZA
    tinta = np.full((*partes.shape, 3), CINZA, float)
    for nome, cor in cores.items():
        tinta[partes == PARTES[nome]] = para_rgb(cor)
    cheia = partes > 0
    return np.dstack([np.where(cheia[..., None], tinta * luz, boneco[..., :3]).clip(0, 255), boneco[..., 3]]).astype(np.uint8)


def largura_das_pernas(frente):
    """Quantos pontos cada perna tem de largura, linha por linha, contando a calça e a bota. None se uma roupa comprida as une."""
    figura, partes = recortar(frente)[1], _ler(f"corpo-{FRENTE}-partes", "L")
    c, meio = CFG["pernas"], partes.shape[1] // 2
    fim = np.nonzero((partes == PARTES["cano"]).any(1))[0][-1]
    comeco = np.nonzero((partes == PARTES["coxa"]).any(1) & (partes[:, meio] == 0))[0][0] + c["folga"]
    if figura[comeco:fim, meio].mean() > c["juntas"]:
        return None
    larguras = np.zeros(len(partes))
    larguras[comeco:fim] = ndimage.gaussian_filter1d(figura[comeco:fim, meio - c["ate"]:meio + c["ate"]].sum(1) / 2, c["liso"])
    larguras[fim:fim + c["no_pe"]] = larguras[fim - 1]  # o cano entra um pouco no pé
    return larguras


def _engrossar(corpo, partes, larguras):
    """As pernas do boneco com a largura das do desenho: a calça e a bota são mais largas do que a perna."""
    corpo, partes, meio, c = corpo.copy(), partes.copy(), partes.shape[1] // 2, CFG["pernas"]
    perna = np.isin(partes, [PARTES[p] for p in ("coxa", "canela", "cano", "pe")])
    x, linhas = np.arange(meio), np.nonzero(larguras)[0]
    # entre as duas pernas sempre sobra uma fresta
    lados = ((np.s_[:meio], x < meio - c["entre"]), (np.s_[meio:], x >= c["entre"]))
    for y in linhas:
        aos_poucos = min(1, (y - linhas[0]) / c["aos_poucos"])
        for lado, cabe in lados:
            xs = np.nonzero(perna[y, lado])[0]
            if not len(xs):
                continue
            quanto = 1 + (np.clip(larguras[y] / len(xs), 1, c["maximo"]) - 1) * aos_poucos
            centro = (xs[0] + xs[-1]) / 2
            de_onde = np.round(centro + (x - centro) / quanto).astype(int)
            nova = cabe & (de_onde >= xs[0]) & (de_onde <= xs[-1])
            for camada in (corpo, partes):
                camada[y, lado][nova] = camada[y, lado][de_onde[nova]]
    return corpo, partes


def _com_friso(corpo, partes, linha, membro, cor):
    """Uma faixa da cor do friso em volta do membro, entre dois traços."""
    longe, (faixa, traco) = np.abs(np.arange(len(partes))[:, None] - linha), CFG["friso"]["faixa"]
    corpo[membro & (longe <= faixa + traco)] = (*CFG["cano"]["cor"], 255)
    corpo[membro & (longe <= faixa)] = (*para_rgb(cor).round().astype(int), 255)


def vestido(direcao, cores, bota=None, pernas=None, barra=None, friso=None):
    """O boneco colorido nesta direção, em fundo branco.

    `bota`: a linha onde o cano começa, de `alto_da_bota`. `pernas`: a largura delas, de `largura_das_pernas`. `barra`: a linha onde a
    roupa de cima acaba, de `barra_da_roupa`. `friso`: a cor e as juntas, da função `friso`.
    """
    boneco, partes = _ler(f"corpo-{direcao}", "RGBA"), _ler(f"corpo-{direcao}-partes", "L")
    if pernas is not None:
        boneco, partes = _engrossar(boneco, partes, pernas)
    if direcao == "cima" and "nuca" in cores:
        cabeca = partes == PARTES["cabeca"]
        topo, base = np.nonzero(cabeca.any(1))[0][[0, -1]]
        partes = np.where(cabeca & (np.arange(len(partes))[:, None] > topo + (base - topo) * CFG["cabelo"]["nuca"]), PARTES["nuca"], partes)
    linhas, riscos, juntas = np.arange(len(partes))[:, None], [], _juntas(partes, bota)
    if barra:
        quadril = partes == PARTES["coxa"]
        partes = np.where(quadril & (linhas < barra), PARTES["tronco"], partes)
        riscos.append((quadril, barra))
    if bota:
        perna = np.isin(partes, [PARTES[p] for p in ("canela", "cano")])
        partes = np.where(perna, np.where(linhas < bota, PARTES["canela"], PARTES["pe"]), partes)
        riscos.append((perna, bota))
    corpo = pintar(cores, boneco, partes)
    for parte, linha in riscos:
        corpo[parte & (np.abs(linhas - linha) <= CFG["cano"]["traco"])] = (*CFG["cano"]["cor"], 255)
    for junta in friso["onde"] if friso else ():
        _com_friso(corpo, partes, *juntas[junta], friso["cor"])
    return _no_branco(corpo)


def onde_fica_a_mao(direcao, lado):
    """A mão do boneco em pé: a da esquerda (0) ou a da direita (1) da imagem."""
    mao = _ler(f"corpo-{direcao}-partes", "L") == PARTES["mao"]
    colunas = np.arange(mao.shape[1]) >= mao.shape[1] // 2
    return mao & (colunas == bool(lado))


def janela_da_mao(direcao, lado, folga):
    """Linhas e colunas em volta dela: quanto a mais dos lados, em cima e embaixo."""
    ys, xs = np.nonzero(onde_fica_a_mao(direcao, lado))
    return ys.min() - folga[1], ys.max() + folga[2], max(0, xs.min() - folga[0]), xs.max() + folga[0]


def na_pose(nome, direcao, cores):
    """O boneco colorido fazendo algo com os braços, já com o que ele segura."""
    return _no_branco(pintar(cores, _ler(f"{nome}-{direcao}", "RGBA"), _ler(f"{nome}-{direcao}-partes", "L")))


def pulso_do_relogio(nome, direcao):
    """Onde vai o relógio: no pulso da mão livre ou, de lado, no da arma, que é o que aparece inteiro. Vazio se nenhum aparece."""
    if "relogio" in nome:  # o guia já vem com ele
        return np.asarray(arma_na_pose(nome, direcao)) > 127
    pulsos, quantos = ndimage.label(parte_na_pose(nome, direcao, "pulso"))
    if not quantos:
        return pulsos > 0
    da_arma = ndimage.distance_transform_edt(np.asarray(arma_na_pose(nome, direcao)) < 128)
    maiores = sorted(range(1, quantos + 1), key=lambda n: (pulsos == n).sum())[-2:]
    perto, *longe = sorted(maiores, key=lambda n: da_arma[pulsos == n].min())
    ate_a_mao = ndimage.distance_transform_edt(~parte_na_pose(nome, direcao, "mao"))
    pulso = pulsos == (perto if direcao == "esquerda" or not longe else longe[0])
    return pulso & (ate_a_mao < ate_a_mao[pulso].min() + CFG["pulseira"]["largura"])


def com_pulseira(boneco, nome, direcao):
    """O mesmo boneco com um relógio pintado num pulso só. Dito só no texto, o relógio sai nos dois pulsos."""
    a, c, pulso = np.array(boneco), CFG["pulseira"], pulso_do_relogio(nome, direcao)
    a[pulso] = c["cor"]
    a[ndimage.binary_erosion(pulso, iterations=c["beira"])] = c["tela"]
    return Image.fromarray(a)


def parte_na_pose(nome, direcao, parte):
    """Onde aparece uma parte do corpo do boneco, pelo nome dela."""
    return _ler(f"{nome}-{direcao}-partes", "L") == PARTES[parte]


def meio_da_cabeca(nome, direcao):
    """A coluna em que fica o meio da cabeça do boneco."""
    return float(np.nonzero(parte_na_pose(nome, direcao, "cabeca").any(0))[0].mean())


def silhueta_da_pose(nome, direcao):
    """Onde há boneco, com o que ele segura."""
    return Image.fromarray(_ler(f"{nome}-{direcao}", "RGBA")[..., 3])


def corpo_na_pose(nome, direcao):
    """Onde há corpo do boneco, sem o que ele segura."""
    return _ler(f"{nome}-{direcao}-partes", "L") > 0


def na_altura_da_pose(figura, nome, direcao):
    """O personagem recortado, da altura e no lugar do boneco: mostrado mais alto, o modelo não abaixa o corpo nas poses baixas."""
    x0, y0, x1, y1 = Image.fromarray(corpo_na_pose(nome, direcao)).getbbox()
    recorte = figura.crop(figura.getchannel("A").point(lambda v: 255 * (v > 127)).getbbox())
    vezes = (y1 - y0) / recorte.height
    recorte = recorte.resize((round(recorte.width * vezes), y1 - y0), Image.LANCZOS)
    quadro = Image.new("RGBA", figura.size)
    quadro.paste(recorte, ((x0 + x1 - recorte.width) // 2, y0))
    return quadro


def arma_na_pose(nome, direcao):
    """Onde fica o que o boneco segura: o que aparece na foto e não é parte do corpo."""
    return Image.fromarray(np.where(corpo_na_pose(nome, direcao), 0, np.asarray(silhueta_da_pose(nome, direcao))))


def sem_as_maos(em_pe, direcao):
    """O desenho em pé sem as mãos, que o modelo copiaria além das que estão na pose. De lado, some a faixa toda na altura
    delas: a mão de trás aparece na frente da perna e muda de lugar de um desenho para outro."""
    a = np.array(em_pe)
    for lado in (0, 1):
        if onde_fica_a_mao(direcao, lado).any():
            y0, y1, x0, x1 = janela_da_mao(direcao, lado, CFG["folga_da_mao"])
            a[y0:y1, slice(None) if direcao == "esquerda" else slice(x0, x1)] = 255
    return Image.fromarray(a)


def _cabelo_no_peito(frente):
    """Trança, mecha ou barba que cai na frente da roupa: o que tem a cor do cabelo e sai da cabeça, abaixo do queixo."""
    rgb, figura = recortar(frente)
    cabelo = cores_da_roupa(frente).get("cabeca")
    if cabelo is None:
        return np.zeros(figura.shape, bool)
    lab, cabeca = para_lab(rgb), _ler(f"corpo-{FRENTE}-partes", "L") == PARTES["cabeca"]
    igual = figura & _perto(lab, cabelo) & (np.abs(lab[..., 0] - cabelo[0]) < CFG["cabelo"]["claridade"])
    igual = ndimage.binary_opening(igual, iterations=2)  # a beira do desenho fica cinza e se confunde com cabelo branco
    # o traço e o laço separam as voltas da trança: engrossar junta de novo, e o adorno da mesma cor longe da cabeça fica de fora
    regioes, _ = ndimage.label(ndimage.binary_dilation(igual, iterations=CFG["cabelo"]["juntar"]))
    na_cabeca = np.unique(regioes[cabeca & igual])
    solto = np.isin(regioes, na_cabeca[na_cabeca > 0])
    linhas = np.nonzero(cabeca.any(1))[0]
    solto[: round(linhas[0] + CFG["cabelo"]["nuca"] * np.ptp(linhas))] = False
    return solto


def so_a_roupa(frente, direcao):
    """A frente sem o que o modelo copiaria virado para o lado errado: as mãos e, para as costas, os pés, o rosto, o meio do
    corpo (gola, zíper, pontas do cinto) e o cabelo que cai no peito."""
    partes = _ler(f"corpo-{FRENTE}-partes", "L")
    a, meio = np.array(sem_as_maos(frente, FRENTE)), partes.shape[1] // 2
    fim = len(a)
    if direcao == "cima":  # gola, zíper e fivela ficam nesta faixa; o cabelo em volta do rosto continua
        cabeca = np.nonzero((partes == PARTES["cabeca"]).any(1))[0]
        cintura = np.nonzero((partes == PARTES["coxa"]).any(1))[0][0]
        testa, com_transpasse, embaixo = CFG["rosto_e_peito"]
        # a túnica comprida costuma cruzar no peito; em outras roupas a faixa larga apagaria a couraça e as tranças
        no_peito = com_transpasse if largura_das_pernas(frente) is None else embaixo
        for linhas, faixa in ((np.s_[round(cabeca[0] + testa * np.ptp(cabeca)):cintura], no_peito), (np.s_[cintura:], embaixo)):
            largura = round(faixa * partes.shape[1])
            a[linhas, meio - largura:meio + largura] = 255
        a[_cabelo_no_peito(frente)] = 255
        fim = np.nonzero((partes == PARTES["pe"]).any(1))[0][0] - CFG["folga_do_pe"]
        canela = np.nonzero((partes == PARTES["canela"]).any(1))[0]
        if not recortar(frente)[1][canela[len(canela) // 2]:canela[-1], meio].any():
            fim = canela[0] - CFG["folga_do_joelho"]  # joelheira e cadarço só existem na frente. A saia comprida tapa o meio e fica
    roupa = Image.fromarray(a[:fim])
    # menor que o boneco, ela mostra os tecidos sem servir de molde para a pose, e o desenho sai mais rápido
    return roupa.resize([round(lado * CFG["escala_da_roupa"]) for lado in roupa.size], Image.LANCZOS)


def no_quadrado(desenho):
    """O desenho alto no quadrado que o resto do programa usa."""
    lado = CONFIG["motor"]["lado"]
    pequeno = desenho.resize((round(desenho.width * lado / desenho.height), lado), Image.LANCZOS)
    quadro = Image.new("RGB", (lado, lado), "white")
    quadro.paste(pequeno, ((lado - pequeno.width) // 2, 0))
    return quadro


def no_quadro_da_pose(quadrado, folga, tamanho):
    """O desenho parado no quadro das poses, que nos golpes é maior, no mesmo lugar e tamanho em que o corpo está nelas."""
    quadro = Image.new("RGB", tamanho, "white")
    quadro.paste(quadrado, tuple(folga))
    return quadro


def em_pe(quadrado, no_lugar=True):
    """O caminho de volta de `no_quadrado`. `no_lugar`: se o personagem já está do tamanho do boneco; senão, é posto nele."""
    largura, altura = TAMANHO
    inteiro = Image.new("RGB", TAMANHO, "white")
    if no_lugar:
        grande = quadrado.resize((altura, altura), Image.LANCZOS)
        inteiro.paste(grande, ((largura - altura) // 2, 0))
        return inteiro
    figura = recortar(quadrado)[1]
    ys, xs = np.nonzero(figura)
    corpo = quadrado.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    chao = int(np.nonzero(_ler(f"corpo-{FRENTE}-partes", "L").any(1))[0][-1])
    alto = chao - CFG["topo"]
    corpo = corpo.resize((round(corpo.width * alto / corpo.height), alto), Image.LANCZOS)
    inteiro.paste(corpo, ((largura - corpo.width) // 2, CFG["topo"]))
    return inteiro
