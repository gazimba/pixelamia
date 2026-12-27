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
    ("cabeca", "tronco", "braco", "antebraco", "mao", "coxa", "canela", "pe", "cano", "sola", "pulso"), start=1)}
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


def _cor_do_cabelo(rgb, figura, cabeca):
    """O que há em cima e dos lados da testa, que é o que se vê de costas: cabelo, capuz ou elmo. Careca, sobra a pele."""
    c, meio = CFG["cabelo"], cabeca.shape[1] / 2
    linhas, colunas = np.mgrid[:cabeca.shape[0], :cabeca.shape[1]]
    topo, alto = np.nonzero(cabeca.any(1))[0][0], np.ptp(np.nonzero(cabeca.any(1))[0])
    longe, descida = np.abs(colunas - meio) / alto, (linhas - topo) / alto
    pele = cor_que_mais_aparece(rgb[figura & (longe < c["rosto"][0]) & (descida > c["rosto"][1]) & (descida < c["rosto"][2])])
    em_volta = rgb[figura & (longe < c["ate_o_lado"]) & (descida < c["ate_em_baixo"])]
    if pele is None:
        return cor_que_mais_aparece(em_volta)
    lab = para_lab(em_volta)
    diferente = (np.hypot(*(lab - pele)[:, 1:].T) > CFG["mesmo_tom"]) | (np.abs(lab[:, 0] - pele[0]) > c["claridade"])
    outra = em_volta[diferente & (lab[:, 0] > c["traco"])]
    return cor_que_mais_aparece(outra) if len(outra) > len(em_volta) * c["pouco"] else pele


def cores_da_roupa(frente):
    """A cor de cada parte do corpo no desenho de frente, em Lab. `frente` tem o tamanho do boneco."""
    rgb, figura = recortar(frente)
    partes = _ler(f"corpo-{FRENTE}-partes", "L")
    onde = {nome: partes == n for nome, n in PARTES.items()}
    # o meio do peito pode ser a camisa por baixo do casaco; dos lados está a roupa que dá a volta nas costas
    largura = partes.shape[1]
    onde["tronco"] &= np.abs(np.arange(largura) - largura / 2) > CFG["meio_do_peito"] * largura
    achadas = {nome: cor_que_mais_aparece(rgb[m & figura]) for nome, m in onde.items()}
    achadas["cabeca"] = _cor_do_cabelo(rgb, figura, onde["cabeca"])
    cores = {nome: cor for nome, cor in achadas.items() if cor is not None}
    for nome, vizinha in VIZINHAS.items():
        if nome in cores and vizinha in cores and _mesmo_tom(cores[nome], cores[vizinha], CFG["sombra"]):
            cores[nome] = cores[vizinha]
    return cores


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


def pintar(cores, boneco, partes):
    """O boneco RGBA com a cor de cada parte e a luz e a sombra do 3D."""
    luz = boneco[..., :3].mean(-1, keepdims=True) / CINZA
    tinta = np.full((*partes.shape, 3), CINZA, float)
    for nome, cor in cores.items():
        tinta[partes == PARTES[nome]] = para_rgb(cor)
    cheia = partes > 0
    return np.dstack([np.where(cheia[..., None], tinta * luz, boneco[..., :3]).clip(0, 255), boneco[..., 3]]).astype(np.uint8)


def vestido(direcao, cores, relogio=False, bota=None):
    """O boneco colorido nesta direção, em fundo branco. `bota`: a linha onde o cano começa, de `alto_da_bota`."""
    partes = _ler(f"corpo-{direcao}-partes", "L")
    if bota:
        linhas, perna = np.arange(len(partes))[:, None], np.isin(partes, [PARTES[p] for p in ("canela", "cano")])
        partes = np.where(perna, np.where(linhas < bota, PARTES["canela"], PARTES["pe"]), partes)
    corpo = pintar(cores, _ler(f"corpo-{direcao}", "RGBA"), partes)
    if bota:
        corpo[perna & (np.abs(linhas - bota) <= CFG["cano"]["traco"])] = (*CFG["cano"]["cor"], 255)
    return _no_branco(corpo, *([_ler(f"corpo-{direcao}-relogio", "RGBA")] if relogio else []))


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


def so_a_roupa(frente, direcao):
    """A frente sem o que o modelo copiaria virado para o lado errado: as mãos, os pés e, para as costas, o rosto e o meio do peito."""
    partes = _ler(f"corpo-{FRENTE}-partes", "L")
    a, meio = np.array(frente), partes.shape[1] // 2
    for lado in (0, 1):
        y0, y1, x0, x1 = janela_da_mao(FRENTE, lado, CFG["folga_da_mao"])
        a[y0:y1, x0:x1] = 255
    pes = np.nonzero((partes == PARTES["pe"]).any(1))[0][0]
    if direcao == "cima":  # gola, zíper e fivela ficam nesta faixa; o cabelo em volta do rosto continua
        cabeca = np.nonzero((partes == PARTES["cabeca"]).any(1))[0]
        cintura = np.nonzero((partes == PARTES["coxa"]).any(1))[0][0]
        testa, no_peito, embaixo = CFG["rosto_e_peito"]
        for linhas, faixa in ((np.s_[round(cabeca[0] + testa * np.ptp(cabeca)):cintura], no_peito), (np.s_[cintura:], embaixo)):
            largura = round(faixa * partes.shape[1])
            a[linhas, meio - largura:meio + largura] = 255
    roupa = Image.fromarray(a[:pes - CFG["folga_do_pe"]])
    # menor que o boneco, ela mostra os tecidos sem servir de molde para a pose, e o desenho sai mais rápido
    return roupa.resize([round(lado * CFG["escala_da_roupa"]) for lado in roupa.size], Image.LANCZOS)


def no_quadrado(desenho):
    """O desenho alto no quadrado que o resto do programa usa."""
    lado = CONFIG["motor"]["lado"]
    pequeno = desenho.resize((round(desenho.width * lado / desenho.height), lado), Image.LANCZOS)
    quadro = Image.new("RGB", (lado, lado), "white")
    quadro.paste(pequeno, ((lado - pequeno.width) // 2, 0))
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
