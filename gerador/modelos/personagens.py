"""Personagens: um desenho por direção e os movimentos feitos a partir deles.

Cada personagem é uma pasta em dados/projetos/<projeto>/personagens/<id>/:
  ficha.json              o que é, tamanho, direções e movimentos prontos
  <direção>-bruto.png     desenho grande, como saiu do motor
  <direção>-pequeno.png   desenho reduzido e retocado, antes de escolher as cores
  <direção>.png           sprite parado, em uma tela quadrada comum a todas as direções
  <movimento>-<direção>.png   quadros lado a lado, na mesma tela
  antes/                  tudo como era antes da última correção de um pedaço, para dar para desfazer
"""
import io
import random
import re
import shutil
import time

import numpy as np
from PIL import Image, ImageOps

from ..configuracao import BONECO_3D, CONFIG, IDEIAS, VESTIARIO
from ..erros import AgoraNao, ErroDePedido, NaoExiste
from ..imagem import armas, bonecos, cabeca, capa, conferir_movimento, empunhar, liso, remendo
from ..imagem.animar import folha, gif
from ..imagem.basico import cor_do_contorno, ponta_da_frente
from ..imagem.ciclo import cambalhota, com_as_cores_de, cores_de, rolamento, sprites_do_filme
from ..imagem.cores import INTENSIDADES, intensidade, pintar, pintar_liso
from ..imagem.gesto import ida_e_volta, ir_e_voltar
from ..imagem.rastro import com_rastro
from ..imagem.reduzir import passo_para, passo_pela_area, recortar, reduzir, reduzir_serie
from ..imagem.um_braco import so_o_braco
from ..textos import temas
from ..textos.dicionario import cita, traduzir, trecho
from . import projetos

CFG = CONFIG["personagens"]
LANCANDO = "esquerda"  # a magia também voa para a esquerda
ANTES = "antes"  # a pasta com o personagem como era antes da última correção
FRENTE = "baixo"  # a primeira direção desenhada; as outras copiam o personagem dela
CORPOS = {c["id"]: c for c in CFG["corpos"]}
IGUAIS_NA_LINHA = ("corpo", "px", "estilo", "temas", "intensidade")
DIRECOES = {d["id"]: d for d in CFG["direcoes"]}
ESPELHOS = {d: v["espelho"] for d, v in DIRECOES.items() if "espelho" in v}
DESENHADAS = [d for d, v in DIRECOES.items() if "espelho" not in v]
DO_OUTRO_LADO = {"baixo": "cima", "cima": "baixo"}
COSTAS_VISTAS = {"baixo": "de_frente", "esquerda": "de_lado", "cima": "texto"}  # o que dizer da capa e da mochila
DA_FRENTE = ("maos-vazias", "arma", "escudo")  # os apoios que o programa desenha a partir da frente
MOVIMENTOS = {m["id"]: m for m in (*CFG["movimentos"], *BONECO_3D["gestos"])}


def desenhadas(pedidas):
    """Troca a direção espelhada pela que é desenhada de verdade, sem repetir."""
    if any(d not in DIRECOES for d in pedidas):
        raise ErroDePedido("Essa direção não existe.")
    return list(dict.fromkeys(DIRECOES[d].get("espelho", d) for d in pedidas))


def escolher_movimento(ficha, nome, texto=None):
    """Um movimento da lista, um já feito neste personagem ou um inventado, descrito em `texto`."""
    if nome in MOVIMENTOS:
        m = dict(MOVIMENTOS[nome])
        if "guia" in m and not ficha.get("maos_livres"):
            raise ErroDePedido("Esse gesto só funciona em personagens novos do corpo Realista.")
        if ficha["corpo"] in m.get("por_corpo", {}):
            m |= {"texto": m["por_corpo"][ficha["corpo"]], "por_vista": {}}
        arma = _arma(ficha) if e_gente(ficha) else None
        if arma and m["id"] == "atacar":
            m |= {"texto": arma["ataque"], "fim_livre": arma.get("fim_livre", False), "rastro": arma.get("corta", False),
                  "por_vista": arma.get("ataque_por_vista", {})}
        elif arma and m["id"] == "conjurar":
            m |= {"texto": arma.get("conjura", m["texto"]), "por_vista": arma.get("conjura_por_vista", {}),
                  "ida_e_volta": "conjura" in arma}
        elif "armado" in m and tem_coisas_na_mao(ficha):
            m |= {"texto": f"{m['texto']}, {m['armado']}",
                  "por_vista": {d: f"{t}, {m['armado']}" for d, t in m.get("por_vista", {}).items()}}
    elif texto:  # inventado: começa e termina parado
        m = CFG["movimento_inventado"] | {"id": projetos.apelido(nome, "movimento"), "nome": nome.strip()[:40]}
        if m["id"] in {*MOVIMENTOS, "parado", "bruto"}:
            raise ErroDePedido("Já existe um movimento com esse nome. Escolha outro.")
    elif nome in ficha["movimentos"]:
        m = {"id": nome} | ficha["movimentos"][nome]
    else:
        raise ErroDePedido("Descreva o movimento.")
    return m | ({"texto": texto.strip(), "por_vista": {}} if texto else {})


def texto_na_vista(movimento, direcao):
    """O texto do movimento para esta direção. O que a pessoa escreveu ou o que é próprio do corpo vale em todas."""
    return movimento.get("por_vista", {}).get(direcao, movimento["texto"])


def tempos(mov):
    """Quantos ms dura cada quadro. `ritmo` estica ou encurta cada um: a arma sobe devagar, bate rápido e para um instante."""
    ritmo = mov.get("ritmo", ())
    return [round(mov["ms"] * r) for r in (ritmo if len(ritmo) == mov["quadros"] else [1] * mov["quadros"])]


def modelos_do_filme():
    """Arquivos de vídeo que precisam existir na pasta models do motor."""
    f = CFG["filme"]
    return ["text_encoders/" + f["leitor_de_texto"], "vae/" + f["vae"]] + [
        p + f[k][i] for k in ("comeco", "fim") for i, p in ((0, "diffusion_models/"), (1, "loras/"))]


def tela_de(px):
    """Lado da tela do sprite: sobra espaço para o movimento e divide certo o quadro do vídeo."""
    c = CFG["filme"]
    lados = [lado for lado in (c["lado"], *c["outros_lados"]) if lado >= int(px * 1.25)]
    telas = [next(n for n in range(int(px * 1.25), lado + 1) if lado % n == 0) for lado in lados]
    # o quadro de sempre, a não ser que o personagem ficasse pequeno demais nele
    return telas[0] if telas[0] <= px * c["sobra_de_tela"] else min(telas)


def filme_de(sprite):
    """Os ajustes do vídeo, com o quadro em que cada pixel deste sprite vira um quadrado inteiro."""
    c = CFG["filme"]
    return c | {"lado": next((lado for lado in (c["lado"], *c["outros_lados"]) if lado % sprite.width == 0), c["lado"])}


# ---------- pedidos ----------
def montar(pedido, /, **partes):
    """Preenche o pedido. O texto da pessoa entra por último, para não ser confundido com uma lacuna."""
    for k, v in partes.items():
        pedido = pedido.replace("{" + k + "}", v)
    return pedido


def e_liso(ficha):
    """Se o estilo dele não é pixel art."""
    return projetos.do_estilo(ficha.get("estilo")).get("liso", False)


def copia(ficha):
    """Como o desenho deve ser feito, para a cópia não sair em outro traço."""
    return projetos.do_estilo(ficha.get("estilo")).get("copia", CFG["copia"])


def _nas_costas(ficha, direcao):
    """O que o personagem leva nas costas, só quando elas aparecem."""
    return [x for x in CFG["nas_costas"] if direcao == "cima" and cita(ficha["texto"], x["palavras"])]


def _carrega(ficha, direcao):
    """Mochila e capa iguais em todas as direções: o que ele leva aparece e, se não leva nada, as costas ficam lisas."""
    c, leva = CFG["costas_vazias"], [x for x in CFG["nas_costas"] if cita(ficha["texto"], x["palavras"])]
    if leva:
        textos = [x[COSTAS_VISTAS[direcao]] for x in leva if COSTAS_VISTAS[direcao] in x]
        if mostra_capa(ficha, direcao):
            textos += [x["capuz"]["com" if _de_capuz(ficha) else "sem"] for x in leva if x.get("capa")]
        return textos
    vazias = e_gente(ficha) and not cita(ficha["texto"], c["menos"])
    return [c["texto"][direcao]] if vazias else []


def _na_mao(ficha, direcao):
    """Como a arma e o escudo aparecem nesta direção, se ele tiver."""
    chave = {"lado": "de_lado", "costas": "de_costas"}.get(DIRECOES[direcao].get("rosto"), "texto")
    return [x[chave] for x in _segura(ficha)]


def _na_cabeca(ficha):
    return [x["texto"] for x in CFG["na_cabeca"] if e_gente(ficha) and cita(ficha["texto"], x["palavras"])]


def _costas(ficha, direcao):
    """Como cada roupa é por trás. Sem isso o motor repete o peitoral e a fivela da frente."""
    if direcao != "cima" or not e_gente(ficha):
        return []
    return [x["texto"] for x in CFG["de_costas_por_material"] if cita(ficha["texto"], x["palavras"])][:1]


def _segura(ficha):
    """O que ele leva nas mãos. Quem usa duas armas iguais fica com o que o texto diz."""
    return [x for x in CFG["na_mao"] if cita(ficha["texto"], x["palavras"]) and not cita(ficha["texto"], x.get("menos", []))]


def _olhos(ficha):
    """Sem uma cor de olhos no texto, o modelo escolhe roxo ou laranja: pede uma comum."""
    c = CFG["olhos"]
    pede = e_gente(ficha) and not cita(ficha["texto"], c["palavras"])
    return c["texto"] if pede else ""


def mostra_capa(ficha, direcao):
    return e_gente(ficha) and any(x.get("capa") for x in _nas_costas(ficha, direcao))


def _de_capuz(ficha):
    return any(cita(ficha["texto"], x["capuz"]["palavras"]) for x in CFG["nas_costas"] if x.get("capa"))


def cor_da_capa(ficha):
    """A cor que o texto dá à capa, como referência de matiz. None se ele não disser."""
    texto = trecho(ficha["texto"], [p for x in CFG["nas_costas"] if x.get("capa") for p in x["palavras"]])
    return next((c["cor"] for c in capa.CFG["cores_pelo_nome"]["lista"] if cita(texto, c["palavras"])), None)


def _boneco_cinza(ficha, direcao, mao_em=None, abre=True):
    c = CORPOS[ficha["corpo"]]
    m = getattr(bonecos, c["boneco"]) | c.get("ajuste", {}).get(direcao, {})
    ossos = bonecos.pose(m, 0, True, mao_em, abre)
    return bonecos.desenhar(ossos, direcao, c.get("giro", {}).get(direcao, 0), escala=c.get("escala", 1.0))[0]


def _do_tamanho_certo(ficha, direcao, frente):
    im = _boneco_cinza(ficha, direcao)
    return armas.do_tamanho_de(im, frente) if frente and e_gente(ficha) else im


def _mao_no_desenho(ficha, frente):
    """A mão que segura a arma no desenho de `frente` espelhado. None se ele não tiver arma."""
    coisas, arma = _coisas(ficha, frente), _arma(ficha)
    return armas.achar_mao(frente, coisas, arma.get("mao_ate", 1)) if coisas and arma else None


def _arma(ficha):
    """A primeira coisa que ele segura pelo cabo; o escudo fica no braço."""
    return next((x for x in _segura(ficha) if not x.get("no_braco")), None)


def _de_braco_dobrado(ficha, direcao, frente, mao):
    """O boneco de costas com o braço dobrado até a arma: o antebraço dele aparece e cobre o cabo."""
    x, y = armas.no_boneco(_boneco_cinza(ficha, direcao), frente, mao.x, mao.y)
    mao_em = bonecos.ponto_de_costas(x, y, escala=CORPOS[ficha["corpo"]].get("escala", 1.0))
    return armas.do_tamanho_de(_boneco_cinza(ficha, direcao, mao_em, not _arma(ficha).get("junto_do_corpo")), frente)


def _boneco_de_lado(ficha, direcao, frente):
    """O boneco virado, com a capa caindo atrás das costas, a arma na mão da frente e o escudo no braço de perto."""
    im, coisas = _do_tamanho_certo(ficha, direcao, frente), _coisas(ficha, frente)
    if mostra_capa(ficha, "cima"):
        im = capa.vestir_de_lado(im, frente, cor_da_capa(ficha))
    if coisas:
        im = armas.ao_lado(im, ImageOps.mirror(coisas) if _espelha_de_lado(ficha, coisas) else coisas)
    return im


def _espelha_de_lado(ficha, coisas):
    """A única arma ficaria atrás do corpo: espelhado, ela vai para a frente dele."""
    return len(_segura(ficha)) == 1 and armas.atras_de_quem_vira(coisas)


def e_gente(ficha):
    return CORPOS[ficha["corpo"]]["tipo"] == "character"


def tem_coisas_na_mao(ficha):
    return e_gente(ficha) and bool(_segura(ficha))


def arma_depois(ficha, direcao):
    """Se nesta direção ele é desenhado de mãos vazias e só depois ganha as armas. Vendo-as antes, o modelo não vira o corpo."""
    return tem_coisas_na_mao(ficha) and direcao in CFG["armar_depois"]


def de_maos_vazias(ficha, mais=()):
    """A mesma ficha, com o texto sem as armas e o escudo. `mais`: outras palavras que saem."""
    armas_e_escudo = [*mais, *(p for x in CFG["na_mao"] for p in x["palavras"])]
    quem, *resto = ficha["texto"].split(",")
    pedacos = re.split(r"\b(?=(?:com|segurando|empunhando|e)\b)", quem)  # cada um leva junto a palavra que o liga ao anterior
    quem = " ".join(p.strip() for p in pedacos if not cita(p, armas_e_escudo))
    return ficha | {"texto": ", ".join([quem, *(r.strip() for r in resto if not cita(r, armas_e_escudo))])}


def onde_comeca_o_corpo(ficha, direcao, frente):
    """Primeira coluna do boneco sem nada na mão."""
    return int(np.nonzero(armas.corpo(_do_tamanho_certo(ficha, direcao, frente)).any(0))[0][0])


def _virado(ficha, direcao):
    return e_gente(ficha) and DIRECOES[direcao].get("rosto") == "lado"


def boneco_vestido(ficha, direcao, frente, punho=None):
    """Boneco cinza que fixa a pose, já de capa quando ela aparece, na cor que ela tem no desenho de `frente`.

    `punho`: onde fica a mão da arma, se já foi medido.
    """
    if punho is None and direcao == "cima" and frente:
        punho = _de_costas(ficha, frente)[1]
    solto = _do_tamanho_certo(ficha, direcao, frente)
    im = _de_braco_dobrado(ficha, direcao, frente, punho) if punho else solto
    if not mostra_capa(ficha, direcao):
        return im
    vestido = capa.vestir(solto, frente, cor_da_capa(ficha), _de_capuz(ficha))  # medida pelo braço dobrado, a capa alargaria
    pano = (np.asarray(vestido) != np.asarray(solto)).any(2)
    return Image.composite(vestido, im, Image.fromarray(pano))


def boneco(ficha, direcao, frente=None):
    """O guia que o modelo segue: o boneco vestido e, de lado, com as armas e o escudo no lugar. None no corpo livre."""
    if not CORPOS[ficha["corpo"]]["boneco"]:
        return None
    if frente and _virado(ficha, direcao):
        return _boneco_de_lado(ficha, direcao, frente)
    return boneco_vestido(ficha, direcao, frente)


def _de_costas(ficha, frente):
    """(coisas na mão, mão da arma). Sem arma, a mão é None.

    Machado e lança vão para longe do corpo; a espada, curta de cabo, fica onde está.
    """
    coisas, mao = _coisas(ficha, frente), _mao_no_desenho(ficha, frente)
    if not mao or _arma(ficha).get("junto_do_corpo"):
        return coisas, mao
    return armas.afastar(armas.so_a_arma(coisas, mao, _arma(ficha).get("cabo_liso", False)), mao)


def na_mao_de_costas(ficha, frente):
    """(recorte da arma, a pega dela, recorte do escudo) medidos na frente e já do lado das costas. None no que ele não tiver."""
    coisas, mao = _de_costas(ficha, frente)
    escudo = empunhar.so_o_escudo(coisas, mao) if coisas and any(x.get("no_braco") for x in _segura(ficha)) else None
    if not mao:
        return None, None, escudo
    arma = armas.so_a_arma(coisas, mao)
    if not braco_dobrado(ficha):
        return arma, empunhar.pega_da_espada(arma, mao), escudo
    abaixo = empunhar.cabo_abaixo_da_mao(ImageOps.mirror(frente), _mao_no_desenho(ficha, frente))
    return arma, empunhar.pega_do_cabo(arma, mao, abaixo), escudo


def braco_dobrado(ficha):
    """Se de costas o braço da arma dobra para o lado. O da espada fica caído."""
    return not _arma(ficha).get("junto_do_corpo")


def _coisas(ficha, frente):
    if not e_gente(ficha) or not _segura(ficha):
        return None
    return armas.seguradas(frente, len(_segura(ficha)), _pano(ficha, frente))


def _pano(ficha, frente):
    return capa.onde_esta(frente, cor_da_capa(ficha)) if mostra_capa(ficha, "cima") else None


def _sem_a_capa(ficha, frente):
    """O desenho de frente sem a capa que aparece atrás do corpo."""
    m, coisas = _boneco_cinza(ficha, "baixo"), _coisas(ficha, frente)
    na_mao = np.asarray(coisas)[:, ::-1, 3] > 0 if coisas else np.zeros(frente.size[::-1], bool)
    return capa.sem_abas(frente, armas.corpo(m.resize(frente.size)), na_mao, _pano(ficha, frente))


def quem_mostrar(ficha, direcao, frente):
    """A imagem que diz ao modelo quem é o personagem nesta direção.

    De costas ela vai espelhada: o que está na mão esquerda de quem olha passa para a direita, como acontece de verdade.
    De lado também, se a arma for ficar atrás do corpo: vendo-a ali, o modelo não vira o personagem.
    A capa some das duas: quem mostra onde ela cai é o boneco.
    """
    if not frente or direcao == FRENTE or not e_gente(ficha):
        return frente
    quem = do_lado_certo(ficha, direcao, frente)
    if mostra_capa(ficha, "cima"):
        limpa = _sem_a_capa(ficha, frente)
        quem = limpa if quem is frente else ImageOps.mirror(limpa)
    return quem


def do_lado_certo(ficha, direcao, frente):
    """O desenho de frente inteiro, espelhado quando a direção pede."""
    if direcao == "cima":
        return ImageOps.mirror(frente)
    coisas = _coisas(ficha, frente) if _virado(ficha, direcao) else None
    return ImageOps.mirror(frente) if coisas and _espelha_de_lado(ficha, coisas) else frente


def vista_de(ficha, direcao):
    """Como a pessoa vê o personagem: arma comprida inteira e, de costas, onde ficam a capa e a mochila, se ele tiver."""
    vista = DIRECOES[direcao]["desenho"]
    return "; ".join([vista, *_carrega(ficha, direcao), *_costas(ficha, direcao), *_na_cabeca(ficha), *_na_mao(ficha, direcao)])


def _estilo_de_personagem(estilo):
    for de, para in CFG["trocas_no_estilo"].items():
        estilo = estilo.replace(de, para)
    return f"{estilo}, {CFG['acabamento']}"


def segue_a_folha(ficha, direcao):
    """Se a pessoa enviou o personagem visto desta direção."""
    return direcao in ficha.get("folha", ())


def pedido_de_seguir(ficha, direcao, estilo):
    """Redesenhar a vista enviada como ela é."""
    qual = CFG["pedidos"]["seguir"][FRENTE if direcao == FRENTE else "outra"]
    return montar(qual, vista=DIRECOES[direcao]["desenho"], estilo=_estilo_de_personagem(estilo), copia=copia(ficha),
                   tipo=CORPOS[ficha["corpo"]]["tipo"], texto=traduzir(ficha["texto"]))


def pedido_de_desenho(ficha, direcao, estilo, primeiro=False, pose="", no_estilo=False):
    """`pose`: o que o boneco faz de diferente nesta direção, por escrito. `no_estilo`: se uma imagem mostra o estilo."""
    c = CORPOS[ficha["corpo"]]
    qual = ("primeiro" if primeiro else "direcao") + ("" if c["boneco"] else "_livre") + ("_no_estilo" if no_estilo else "")
    estilo = _estilo_de_personagem(estilo)
    descricao = [traduzir(ficha["texto"])]
    if primeiro:
        descricao += [_olhos(ficha), temas.frase(ficha.get("temas", ()), "personagem", ficha["texto"])]
    # "copia": o estilo de um redesenho vem da imagem; descrever outro muda o personagem
    vista = "; ".join(filter(None, [vista_de(ficha, direcao), pose]))
    return montar(CFG["pedidos"][qual], vista=vista, corpo=c["texto"], modelo=c["modelo"], estilo=estilo,
                   copia=copia(ficha), tipo=c["tipo"], texto=", ".join(filter(None, descricao)))


def pedido_sem_armas(ficha):
    return montar(CFG["pedidos"]["desarmar"], tipo=CORPOS[ficha["corpo"]]["tipo"], copia=copia(ficha))


def _nome_no_texto(ficha, coisa):
    """Como a pessoa descreveu a arma ou o escudo, sem o resto do personagem."""
    quem, *resto = ficha["texto"].split(",")
    partes = [*re.split(r"\b(?:com|segurando|empunhando|e)\b", quem), *resto]
    outras = [p for x in CFG["na_mao"] if x is not coisa for p in x["palavras"]]
    dela = next(p for p in partes if cita(p, coisa["palavras"]))
    if cita(dela, outras):
        dela = next(p for p in re.split(r"\b(?:com|e)\b", dela) if cita(p, coisa["palavras"]))
    return traduzir(re.sub(r"^(?:uma?|[oa])\s", "", dela.strip())).replace(" com ", " with ")


def nome_do_escudo(ficha):
    """O escudo como a pessoa o descreveu, em inglês."""
    return _nome_no_texto(ficha, next(x for x in _segura(ficha) if x.get("no_braco")))


def pecas_sozinhas(ficha):
    """O que desenhar à parte para as costas: {nome do arquivo: (pedido, largura e altura aceitas)}."""
    return {("escudo" if x.get("no_braco") else "arma"): (montar(CFG["pedidos"]["sozinha"], tipo=CORPOS[ficha["corpo"]]["tipo"],
                                                                  como=x["sozinha"]["texto"], nome=_nome_no_texto(ficha, x)),
                                                          x["sozinha"]["proporcao"])
            for x in (_arma(ficha), next((x for x in _segura(ficha) if x.get("no_braco")), None)) if x}


def pedido_de_armar(ficha, direcao):
    return montar(CFG["pedidos"]["armar"], tipo=CORPOS[ficha["corpo"]]["tipo"], vista=DIRECOES[direcao]["desenho"], copia=copia(ficha),
                   equipamento="; ".join(x["posto"][direcao] for x in _segura(ficha)))


def de_roupa_nova(ficha, roupa, pecas=()):
    """A ficha da mesma pessoa com outra roupa e as peças. Da roupa velha não fica nada: só o começo do texto, que diz quem ela é."""
    antes = ficha["texto"].split(",")[0].strip() if roupa else ficha["texto"].replace(f", {IDEIAS['para_vestir']}", "")
    nova = {k: ficha.get(k) for k in (*IGUAIS_NA_LINHA, "passo")} | {"texto": ", ".join(filter(None, [antes, roupa, *pecas])),
                                                                      "linha": linha_de(ficha)}
    # com uma arma escolhida no guarda-roupa, ela aparece sempre; sem arma, a pessoa continua de mãos livres
    return nova if tem_coisas_na_mao(nova) else nova | {k: ficha[k] for k in ("maos_livres", "em_pe") if k in ficha}


def pedido_de_roupa(nova, roupa, pecas=()):
    """`nova`: a ficha já com a roupa no texto. `pecas`: nomes das peças do guarda-roupa, cujos desenhos vão da imagem 2 em diante."""
    c = VESTIARIO["roupa"]
    mostradas = [montar(c["peca"], numero=str(n), nome=traduzir(p)) for n, p in enumerate(pecas, 2)]
    detalhes = [*mostradas, *_na_cabeca(nova), *(_na_mao(nova, FRENTE) or [c["maos_vazias"]])]
    return montar(c["pedido"], tipo=CORPOS[nova["corpo"]]["tipo"], detalhes=". ".join(detalhes), roupa=traduzir(roupa))


def vista_da_pose(direcao, pose):
    """A direção em que a pose é desenhada. No meio do giro ele está de cabeça para baixo: de frente vemos as costas, e vice-versa."""
    return DO_OUTRO_LADO.get(direcao) if pose.get("do_outro_lado") else direcao


def poses_de(ficha, movimento, direcao):
    """As poses desenhadas à parte para esta direção. Só para gente: os textos falam de mãos, joelhos e botas."""
    return [p for p in movimento.get("poses", []) if vista_da_pose(direcao, p) in p["texto"]] if e_gente(ficha) else []


def _so_as_costas(direcao, pose):
    """De costas, o desenho da frente atrapalha nas poses em que ela não aparece."""
    return DIRECOES[direcao].get("rosto") == "costas" and pose.get("so_as_costas", False)


def quem_mostrar_na_pose(ficha, direcao, brutos, pose):
    """Os desenhos que dizem ao modelo quem é o personagem: a frente e a própria direção (ou as costas, se for de frente)."""
    outra = brutos.get(DIRECOES[direcao]["na_pose"]["com"])
    if outra and _so_as_costas(direcao, pose):
        return [outra]
    return [do_lado_certo(ficha, direcao, brutos[FRENTE]), *([outra] if outra else [])]


def _na_mao_na_pose(ficha, direcao):
    lados = DIRECOES[direcao]["na_pose"]
    textos = [x["na_pose"] + lados.get("escudo" if x.get("no_braco") else "arma", "") for x in _segura(ficha)]
    return "; ".join(textos) or CFG["pedidos"]["pose_sem_nada"]


def pedido_de_pose(ficha, direcao, pose):
    c, partes = CORPOS[ficha["corpo"]], CFG["pedidos"]["pose_uma" if _so_as_costas(direcao, pose) else "pose_duas"]
    return montar(CFG["pedidos"]["pose"], **partes, na_mao=_na_mao_na_pose(ficha, direcao), tipo=c["tipo"], copia=copia(ficha),
                   outra=DIRECOES[direcao]["na_pose"]["texto"], pose=pose["texto"][direcao], texto=traduzir(ficha["texto"]))


def pedido_de_detalhe(ficha):
    return montar(CFG["pedidos"]["mais_detalhe"], texto=traduzir(ficha["texto"]))


def fundo_do_filme(sprite):
    """Branco, a não ser que o personagem tenha branco: aí usa a cor mais longe das dele."""
    cores = cores_de(sprite).astype(float)

    def longe(f):
        return np.abs(cores - np.array(f["cor"])).max(-1).min()

    fundos = CFG["fundos_do_filme"]
    return fundos[0] if longe(fundos[0]) >= 75 else max(fundos, key=longe)


def comeco_do_filme(sprite, fundo):
    t = Image.new("RGB", sprite.size, tuple(fundo["cor"]))
    t.paste(sprite, (0, 0), sprite)
    k = filme_de(sprite)["lado"] // sprite.width
    return t.resize((sprite.width * k, sprite.height * k), Image.NEAREST)


def pedido_de_filme(ficha, direcao, texto, fundo):
    # de costas, descrever óculos ou rosto faz o personagem se virar no meio do vídeo: vai só o tipo dele
    v, tipo = DIRECOES[direcao], CORPOS[ficha["corpo"]]["tipo"]
    descricao = v["descricao"].replace("{tipo}", tipo) if "descricao" in v else traduzir(ficha["texto"])
    pedido = projetos.do_estilo(ficha.get("estilo")).get("filme", CFG["pedidos"]["filme"])
    return montar(pedido, vista=v["filme"], movimento=texto, fundo=fundo["texto"], tipo=tipo, texto=descricao)


def termina_como_comeca(direcao, movimento):
    """Prende o último quadro ao primeiro, para o personagem não acabar em outra pose nem virado."""
    return DIRECOES[direcao].get("volta", False) or not any(movimento.get(x) for x in ("repete", "fim_livre"))


# ---------- arquivos ----------
def raiz(proj):
    return projetos.pasta(proj) / "personagens"


def pasta(proj, ident):
    p = raiz(proj) / ident
    if not projetos.NOME.match(ident) or not (p / "ficha.json").exists():
        raise NaoExiste("Esse personagem não existe mais.")
    return p


def ler(proj, ident):
    return projetos.ler_json(pasta(proj, ident) / "ficha.json")


def brutos(proj, ident):
    """Os desenhos grandes que existem, por direção."""
    d = pasta(proj, ident)
    return {x: Image.open(d / f"{x}-bruto.png").convert("RGB") for x in DESENHADAS if (d / f"{x}-bruto.png").exists()}


def apoio(proj, ident, nome):
    """Um desenho que serve de base para outros ("maos-vazias", "arma", "escudo", "folha-cima"), se já foi feito."""
    arquivo = pasta(proj, ident) / f"{nome}.png"
    return Image.open(arquivo).convert("RGB") if arquivo.exists() else None


def guardar_apoio(proj, ident, nome, dado):
    (pasta(proj, ident) / f"{nome}.png").write_bytes(dado)


def gravar(proj, ficha):
    projetos.gravar_json(raiz(proj) / ficha["id"] / "ficha.json", ficha)


def listar(proj):
    projetos.pasta(proj)
    return [_para_a_tela(f) for f in projetos.listar_fichas(raiz(proj).glob("*/ficha.json"))]


def linha_de(ficha):
    """Personagens da mesma linha têm o mesmo valor: o id do primeiro deles."""
    return ficha.get("linha") or ficha["id"]


def ideias(proj, ident, sorte=random):
    """Algumas frases para começar uma linha, do tema do personagem. Evita as que já foram usadas no projeto."""
    ficha = ler(proj, ident)
    # sem tema, sorteia um só, para as ideias combinarem entre si
    temas_dele = [t for t in ficha.get("temas") or () if t in IDEIAS["gente"]] or [sorte.choice(list(IDEIAS["gente"]))]
    todas = [i for t in temas_dele for i in IDEIAS["gente"][t]] if e_gente(ficha) else IDEIAS["bicho"]
    usadas = [f["texto"] for f in listar(proj)]
    novas = [i for i in todas if not any(u.startswith(i) for u in usadas)] or todas
    return sorte.sample(novas, min(IDEIAS["por_vez"], len(novas)))


def _para_a_tela(ficha):
    """A ficha com o que a tela precisa saber e não fica gravado."""
    return ficha | {"linha": linha_de(ficha), "gente": e_gente(ficha), "liso": e_liso(ficha),
                    "desfaz": ficha.get("corrigido") == ficha["versao"],
                    "cortam": [m for m in ficha["movimentos"] if corta(ficha, m)]}


def _na_tela(sprite, n):
    """Pés perto do fundo e corpo no meio, igual em todas as direções."""
    a = np.asarray(sprite)
    y, x = np.nonzero(a[..., 3])
    s = sprite.crop((x.min(), y.min(), x.max() + 1, y.max() + 1))
    t = Image.new("RGBA", (n, n))
    t.paste(s, ((n - s.width) // 2, n - s.height - max(1, n // 12)))
    return t


def pequeno(proj, ficha, direcao, dado):
    """Reduz o desenho de uma direção. Todas usam a escala da frente, guardada na ficha."""
    j = projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))
    bruto = _para_reduzir(ficha, direcao, Image.open(io.BytesIO(dado)).convert("RGB"))
    ficha["passo"] = ficha.get("passo") or passo_para(bruto, ficha["px"])
    if e_liso(ficha):
        return liso.encolher(bruto, ficha["passo"])
    vista = DIRECOES[direcao].get("rosto") if CORPOS[ficha["corpo"]].get("rosto") else None
    return reduzir(bruto, ficha["px"], j["cores"], cor_do_contorno(j), CFG["peso_do_traco"], ficha["passo"], vista, "cabeca" in ficha)


def _para_reduzir(ficha, direcao, bruto):
    """O desenho grande como ele vira sprite: no adulto em pixel art, com a cabeça maior."""
    return cabeca.aumentar(bruto, ficha["cabeca"], DIRECOES[direcao]["rosto"]) if "cabeca" in ficha else bruto


def com_cabeca_no_pixel(ficha):
    """A ficha de um personagem novo, com o quanto a cabeça cresce ao virar pixel art. Só o boneco 3D diz onde ela está."""
    vezes = CORPOS[ficha["corpo"]].get("cabeca_no_pixel")
    return ficha | {"cabeca": vezes} if vezes and not e_liso(ficha) else ficha


def _canto(ficha, direcao, bruto):
    """Coluna e linha em que o personagem começa no desenho que é reduzido."""
    figura = recortar(_para_reduzir(ficha, direcao, bruto))[1]
    return np.array([np.nonzero(figura.sum(eixo) > 3)[0][0] for eixo in (0, 1)])


def no_lugar_do_parado(proj, ident, direcao, dado):
    """Outro desenho grande da mesma direção, como sprite e com o corpo no mesmo ponto da tela que o do parado."""
    ficha = ler(proj, ident)
    canto = _canto(ficha, direcao, Image.open(io.BytesIO(dado)).convert("RGB"))
    return _por_no_lugar(proj, ficha, direcao, pequeno(proj, ficha, direcao, dado), canto)


def pose_no_lugar(proj, ident, direcao, dado, folga):
    """Uma pose desenhada sobre o boneco 3D como sprite, com os pés onde o parado os tem.

    folga: quantos pontos o desenho tem a mais à esquerda e em cima, para caber a arma. No adulto em pixel art o boneco já vem
    com a cabeça maior, porque nele ela sai do lugar em que o aumento de sempre a procura.
    """
    ficha = ler(proj, ident)
    como_veio = {k: v for k, v in ficha.items() if k != "cabeca"}
    canto = _canto(como_veio, direcao, Image.open(io.BytesIO(dado)).convert("RGB")) - folga
    canto[1] += cabeca.subida(ficha["cabeca"]) if "cabeca" in ficha else 0
    return _por_no_lugar(proj, ficha, direcao, pequeno(proj, como_veio, direcao, dado), canto)


def _por_no_lugar(proj, ficha, direcao, sprite, canto):
    """Pinta o sprite com as cores do personagem e o põe na tela. `canto`: onde ele começa, em pontos do desenho grande."""
    d = pasta(proj, ficha["id"])
    parado = Image.open(d / f"{direcao}.png").convert("RGBA")
    antes = _canto(ficha, direcao, Image.open(d / f"{direcao}-bruto.png").convert("RGB"))
    andou = np.round((canto - antes) / ficha["passo"]).astype(int)
    sprite = _pintados(proj, ficha, [sprite])[0]
    tela = Image.new("RGBA", parado.size)
    tela.paste(sprite.crop(sprite.getbbox()), tuple(int(v) for v in np.array(parado.getbbox()[:2]) + andou))
    return tela


def _pose_pequena(proj, ficha, dado, pose):
    """Reduz o desenho de uma pose até ocupar "tamanho" vezes a área do personagem parado de frente, com as cores dele.

    Vale a área porque um corpo enrolado ou deitado muda de altura e de largura, mas ocupa quase o mesmo tanto.
    """
    d, bruto = pasta(proj, ficha["id"]), Image.open(io.BytesIO(dado)).convert("RGB")
    parados = {x: Image.open(d / f"{x}.png").convert("RGBA") for x in DESENHADAS if (d / f"{x}.png").exists()}
    cheio = np.count_nonzero(np.asarray(parados[FRENTE])[..., 3])
    area = cheio * pose["tamanho"]
    bruto = bruto.transpose(Image.Transpose.ROTATE_180) if pose.get("do_outro_lado") else bruto
    if e_liso(ficha):
        return liso.encolher(bruto, passo_pela_area(bruto, area))
    # muitas cores aqui, porque a escolha final é entre as do personagem
    sprite = reduzir(bruto, ficha["px"], CFG["cores_da_pose"], None, CFG["peso_do_traco"], passo_pela_area(bruto, area))
    return com_as_cores_de(sprite, np.unique(np.concatenate([cores_de(p) for p in parados.values()]), axis=0))


def _completar_pequenos(proj, ficha, d, tem):
    """Personagens de versões antigas só têm o desenho grande: faz os pequenos que faltam, todos na mesma escala."""
    if all((d / f"{x}-pequeno.png").exists() for x in tem):
        return
    j = projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))
    brutos = [Image.open(d / f"{x}-bruto.png").convert("RGB") for x in tem]
    ficha["passo"] = max(passo_para(b, ficha["px"]) or 0 for b in brutos)
    for x, s in zip(tem, reduzir_serie(brutos, ficha["px"], j["cores"], cor_do_contorno(j), CFG["peso_do_traco"])):
        s.save(d / f"{x}-pequeno.png")


def _pintados(proj, ficha, pequenos):
    """Os sprites na intensidade de cor do personagem e, na pixel art, com uma paleta só."""
    tom = INTENSIDADES.get(ficha.get("intensidade"))
    if e_liso(ficha):
        # o padrão existe para repor a cor que se perde ao virar pixel: aqui ela não se perdeu
        return [pintar_liso(s, None if tom == intensidade(None) else tom) for s in pequenos]
    return pintar(pequenos, projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))["cores"], tom)


def _guardar_parado(d, direcao, sprite):
    sprite.save(d / f"{direcao}.png")
    for outra, v in DIRECOES.items():
        if v.get("espelho") == direcao:
            ImageOps.mirror(sprite).save(d / f"{outra}.png")


def _refazer_sprites(proj, ficha):
    """Pinta todas as direções juntas, para terem as mesmas cores."""
    d = raiz(proj) / ficha["id"]
    tem = [x for x in DESENHADAS if (d / f"{x}-bruto.png").exists()]
    _completar_pequenos(proj, ficha, d, tem)
    pequenos = [Image.open(d / f"{x}-pequeno.png") for x in tem]
    for x, s in zip(tem, _pintados(proj, ficha, pequenos)):
        _guardar_parado(d, x, _na_tela(s, ficha["tela"]))
    ficha["direcoes"] = [x for x, v in DIRECOES.items() if v.get("espelho", x) in tem]


def novo(proj, ident, pedido, dado, sprite):
    """Cria o personagem com o desenho de frente. `pedido` traz texto, corpo, px, estilo e temas."""
    d = raiz(proj) / ident
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{FRENTE}-bruto.png").write_bytes(dado)
    sprite.save(d / f"{FRENTE}-pequeno.png")
    ficha = pedido | {"id": ident, "tela": tela_de(pedido["px"]), "criado": time.time(), "versao": 1, "direcoes": [], "movimentos": {},
                      "salvo": None}
    _refazer_sprites(proj, ficha)
    gravar(proj, ficha)
    return ficha


def mudar_cores(proj, ident, tom):
    """Outra intensidade de cor, a partir dos mesmos desenhos grandes."""
    ficha = ler(proj, ident)
    if ficha["movimentos"]:
        raise AgoraNao("Este personagem já tem movimentos com as cores de agora. Escolha as cores antes de animar.")
    ficha.update(intensidade=intensidade(tom)["id"], versao=ficha["versao"] + 1, salvo=None)
    _refazer_sprites(proj, ficha)
    gravar(proj, ficha)
    return ficha


def por_direcao(proj, ident, direcao, dado, sprite, avisos=()):
    """Guarda o desenho novo de uma direção. Os movimentos feitos com o antigo saem. `avisos`: o que a conferência achou nele."""
    ficha, d = ler(proj, ident), pasta(proj, ident)
    (d / f"{direcao}-bruto.png").write_bytes(dado)
    sprite.save(d / f"{direcao}-pequeno.png")
    _refazer_sprites(proj, ficha)
    for m in list(ficha["movimentos"].values()):
        m["direcoes"] = [x for x in m["direcoes"] if DIRECOES[x].get("espelho", x) != direcao]
    ficha["movimentos"] = {k: m for k, m in ficha["movimentos"].items() if m["direcoes"]}
    outros = {d: a for d, a in ficha.get("avisos", {}).items() if DIRECOES[d].get("espelho", d) != direcao}
    ficha["avisos"] = outros | {d: avisos for d in ficha["direcoes"] if avisos and DIRECOES[d].get("espelho", d) == direcao}
    ficha.update(versao=ficha["versao"] + 1, salvo=None)
    gravar(proj, ficha)


def marca_no_desenho(proj, ident, direcao, circulos):
    """A direção que foi desenhada e os círculos pintados na tela no lugar certo do desenho que vira sprite."""
    ficha, d = ler(proj, ident), pasta(proj, ident)
    if direcao not in ficha["direcoes"]:
        raise ErroDePedido("Crie essa direção antes de corrigir.")
    if "passo" not in ficha:  # de uma versão antiga
        _completar_pequenos(proj, ficha, d, [x for x in DESENHADAS if x in ficha["direcoes"]])
        gravar(proj, ficha)
    base = ESPELHOS.get(direcao, direcao)
    if base != direcao:
        circulos = [(1 - x, y, raio) for x, y, raio in circulos]
    canto, corpo = _canto(ficha, base, brutos(proj, ident)[base]), Image.open(d / f"{base}.png").convert("RGBA").getbbox()
    n, passo = ficha["tela"], ficha["passo"]
    return base, [tuple(float(v) for v in (canto[0] + (x * n - corpo[0]) * passo, canto[1] + (y * n - corpo[1]) * passo, raio * n * passo))
                  for x, y, raio in circulos]


def no_desenho_original(proj, ident, direcao, circulos):
    """Os mesmos círculos no desenho grande guardado, que tem a cabeça do tamanho natural."""
    ficha = ler(proj, ident)
    return cabeca.no_original(circulos, ficha["cabeca"], DIRECOES[direcao]["rosto"]) if "cabeca" in ficha else circulos


def _so_o_pedaco(proj, ficha, direcao, dado, circulos):
    """O sprite reduzido e o pintado, com só o pedaço novo. Refazer a escolha das cores mudaria pixels longe da marca."""
    d, passo = pasta(proj, ficha["id"]), ficha["passo"]
    antes, tela = (Image.open(d / f"{direcao}{x}.png").convert("RGBA") for x in ("-pequeno", ""))
    depois = pequeno(proj, ficha, direcao, dado)
    outras = [Image.open(d / f"{x}-pequeno.png") for x in DESENHADAS if x != direcao and (d / f"{x}-pequeno.png").exists()]
    caixa, canto = antes.getbbox(), _canto(ficha, direcao, brutos(proj, ficha["id"])[direcao])
    pintado = Image.new("RGBA", antes.size)
    pintado.paste(tela.crop(tela.getbbox()), caixa[:2])
    no_sprite = [((x - canto[0]) / passo + caixa[0], (y - canto[1]) / passo + caixa[1], raio / passo + 1) for x, y, raio in circulos]
    andou = np.round((_canto(ficha, direcao, Image.open(io.BytesIO(dado))) - canto) / passo)
    return [remendo.juntar_sprites(era, novo_, no_sprite, andou)
            for era, novo_ in ((antes, depois), (pintado, _pintados(proj, ficha, [*outras, depois])[-1]))]


def corrigir(proj, ident, direcao, dado, circulos):
    """Troca o desenho de uma direção pelo que teve um pedaço corrigido e guarda tudo como era, para dar para desfazer."""
    ficha, d = ler(proj, ident), pasta(proj, ident)
    antes, pixels = d / ANTES, not e_liso(ficha)
    sprite, pintado = _so_o_pedaco(proj, ficha, direcao, dado, circulos) if pixels else (pequeno(proj, ficha, direcao, dado), None)
    shutil.rmtree(antes, ignore_errors=True)
    shutil.copytree(d, antes, ignore=shutil.ignore_patterns(ANTES, "*.tmp"))
    por_direcao(proj, ident, direcao, dado, sprite)
    ficha = ler(proj, ident)
    if pixels:
        for x in ficha["direcoes"]:
            shutil.copyfile(antes / f"{x}.png", d / f"{x}.png")
        _guardar_parado(d, direcao, _na_tela(pintado, ficha["tela"]))
    if direcao == FRENTE:
        for nome in DA_FRENTE:
            (d / f"{nome}.png").unlink(missing_ok=True)
    gravar(proj, ficha | {"corrigido": ficha["versao"]})


def desfazer_correcao(proj, ident):
    """Volta tudo, com os movimentos, ao que era antes da última correção."""
    ficha, d = ler(proj, ident), pasta(proj, ident)
    if ficha.get("corrigido") != ficha["versao"]:
        raise ErroDePedido("Não dá mais para desfazer: o personagem mudou depois da correção.")
    velha = projetos.ler_json(d / ANTES / "ficha.json")
    for f in d.glob("*.png"):
        f.unlink()
    for f in (d / ANTES).glob("*.png"):
        shutil.copyfile(f, d / f.name)
    gravar(proj, velha | {"versao": ficha["versao"] + 1})


def gesto_certo(proj, ident, direcao, mov, quadros, comeco=None):
    """Se a arma foi para a frente pela ponta certa. Só é conferido de lado, em quem conjura com arma comprida."""
    return not _confere_gesto(direcao, mov) or ida_e_volta(_do_filme(proj, ident, direcao, mov, quadros, comeco))[1]


def conferir_filme(proj, ident, direcao, mov, quadros, comeco=None, fim=None):
    """(os quadros em que a cabeça saiu errada, contados a partir de 1; se o gesto da arma está certo)."""
    ruins = []
    if ler(proj, ident).get("em_pe") and conferir_movimento.confere(mov):
        parado = comeco or Image.open(pasta(proj, ident) / f"{direcao}.png").convert("RGBA")
        ruins = conferir_movimento.quadros_ruins(_do_filme(proj, ident, direcao, mov, quadros, comeco, fim), parado)
    return ruins, gesto_certo(proj, ident, direcao, mov, quadros, comeco)


def _confere_gesto(direcao, mov):
    return mov.get("ida_e_volta") and DIRECOES[direcao].get("rosto") == "lado"


def _do_filme(proj, ident, direcao, mov, quadros, comeco=None, fim=None):
    """Os sprites do vídeo. Com `fim`, que é a pose em que o vídeo acaba, o movimento vai até ela e volta pelo mesmo caminho."""
    parado = comeco or Image.open(pasta(proj, ident) / f"{direcao}.png").convert("RGBA")
    abertos = [Image.open(io.BytesIO(q)).convert("RGB") for q in quadros]
    quantos = mov["quadros"] * (2 if fim else 1)
    if e_liso(ler(proj, ident)):
        s = liso.do_filme(abertos, parado, quantos, mov["repete"], fim)
    else:
        s = sprites_do_filme(abertos, parado, quantos, mov["repete"], tambem=fim)
    if not fim:
        return s
    s = [*s, fim]
    if "lado" in mov:
        s = [so_o_braco(q, parado, direcao, mov["lado"][direcao]) for q in s]
    return ir_e_voltar(s, mov["quadros"])


def por_movimento(proj, ident, direcao, mov, quadros, poses=(), comeco=None, fim=None, ruins=()):
    """Transforma o vídeo em sprites. `mov` traz id, nome, repete, quadros, ms e texto.

    poses: os desenhos grandes das poses do movimento, na ordem de `mov["poses"]`, para o que o vídeo não sabe fazer.
    comeco e fim: os sprites em que o vídeo começou e acabou, quando não são o parado.
    ruins: os quadros que a conferência recusou, para a tela avisar.
    """
    ficha = ler(proj, ident)
    d = pasta(proj, ident)
    s = _do_filme(proj, ident, direcao, mov, quadros, comeco, fim)
    if mov.get("fim_livre") and not termina_como_comeca(direcao, mov):
        s[-1] = comeco or Image.open(d / f"{direcao}.png").convert("RGBA")  # o vídeo acabou em outra pose: fecha com o desenho parado
    if _confere_gesto(direcao, mov):
        s, _ = ida_e_volta(s)
    if poses:
        s = rolamento(s, [_pose_pequena(proj, ficha, dado, p) for p, dado in zip(poses_de(ficha, mov, direcao), poses)])
    elif mov.get("giros") and DIRECOES[direcao].get("rosto") == "lado":
        s = cambalhota(s, mov["giros"])
    _guardar_movimento(proj, ficha, direcao, mov, s, ruins)


def por_quadros(proj, ident, direcao, mov, quadros, ruins=()):
    """Guarda um movimento que já veio pronto, quadro a quadro. `ruins`: os que a conferência recusou."""
    _guardar_movimento(proj, ler(proj, ident), direcao, mov, quadros, ruins)


def _guardar_movimento(proj, ficha, direcao, mov, s, ruins=()):
    d = pasta(proj, ficha["id"])
    if "rastro" in mov and not e_liso(ficha):
        folha(s).save(_limpo(d, mov["id"], direcao))
        s = _com_rastro(s, direcao) if mov["rastro"] else s
    _gravar_tira(d, mov["id"], direcao, s)
    espelhos = {direcao} | {outra for outra, v in DIRECOES.items() if v.get("espelho") == direcao}
    prontas = set(espelhos)
    velho = ficha["movimentos"].get(mov["id"], {})
    prontas |= set(velho.get("direcoes", ())) if velho.get("quadros") == mov["quadros"] else set()
    ficha["movimentos"][mov["id"]] = {k: mov[k] for k in ("nome", "quadros", "ms", "texto", "repete")} | {
        "tempos": tempos(mov), "direcoes": [x for x in DIRECOES if x in prontas]}
    olhar = {d: q for d, q in velho.get("olhar", {}).items() if d in prontas - espelhos} | {d: list(ruins) for d in espelhos if ruins}
    if olhar:
        ficha["movimentos"][mov["id"]]["olhar"] = olhar
    if "rastro" in mov and not e_liso(ficha):
        ficha["movimentos"][mov["id"]]["rastro"] = mov["rastro"]
    ficha.update(versao=ficha["versao"] + 1, salvo=None)
    gravar(proj, ficha)


def _gravar_tira(d, mov, direcao, quadros):
    folha(quadros).save(d / f"{mov}-{direcao}.png")
    for outra, v in DIRECOES.items():
        if v.get("espelho") == direcao:
            folha([ImageOps.mirror(q) for q in quadros]).save(d / f"{mov}-{outra}.png")


def _limpo(d, mov, direcao):
    """Os quadros sem o rastro, para poder tirar e pôr sem animar de novo."""
    return d / f"{mov}-{direcao}-limpo.png"


def _com_rastro(quadros, direcao):
    return com_rastro(quadros, espelhado=DIRECOES[direcao].get("rosto") == "costas")  # de costas a arma fica do outro lado


def mudar_rastro(proj, ident, mov, ligado):
    """Põe ou tira o rastro da arma em um golpe pronto. Vale também para os feitos antes de o rastro existir."""
    ficha, d = ler(proj, ident), pasta(proj, ident)
    feito = ficha["movimentos"].get(mov)
    if not feito or not corta(ficha, mov):
        raise ErroDePedido("Só um golpe pronto, de espada, machado ou martelo, pode ter rastro.")
    for x in [x for x in feito["direcoes"] if x in DESENHADAS]:
        limpo = _limpo(d, mov, x)
        if not limpo.exists():
            shutil.copyfile(d / f"{mov}-{x}.png", limpo)
        quadros = _quadros(limpo, ficha["tela"])
        _gravar_tira(d, mov, x, _com_rastro(quadros, x) if ligado else quadros)
    feito["rastro"] = ligado
    ficha.update(versao=ficha["versao"] + 1, salvo=None)
    gravar(proj, ficha)
    return ficha


def quem_lanca(proj):
    """Quem já sabe conjurar de lado: o quadro em que o gesto chega mais à frente e a ponta dele, de onde a magia sai."""
    achados = []
    for ficha in listar(proj):
        feito = ficha["movimentos"].get("conjurar")
        if not feito or LANCANDO not in feito["direcoes"]:
            continue
        imagem = f"conjurar-{LANCANDO}"
        pontas = [ponta_da_frente(q) for q in _quadros(pasta(proj, ficha["id"]) / f"{imagem}.png", ficha["tela"])]
        quadro = min(range(len(pontas)), key=lambda k: pontas[k][0])
        achados.append({"id": ficha["id"], "nome": ficha["texto"], "versao": ficha["versao"], "tela": ficha["tela"], "imagem": imagem,
                        "tempos": feito.get("tempos") or [feito["ms"]] * feito["quadros"], "quadro": quadro, "ponta": pontas[quadro]})
    return achados


def corta(ficha, mov):
    """Se este movimento é um golpe de arma que deixa rastro."""
    arma = _arma(ficha) if e_gente(ficha) else None
    return mov == "atacar" and not e_liso(ficha) and bool(arma and arma.get("corta"))


def _quadros(arquivo_da_tira, n):
    with Image.open(arquivo_da_tira) as t:
        t = t.convert("RGBA")
        return [t.crop((i * n, 0, (i + 1) * n, n)) for i in range(t.width // n)]


def _tiras(d, ficha, mov):
    return {x: _quadros(d / f"{mov}-{x}.png", ficha["tela"]) for x in ficha["movimentos"][mov]["direcoes"]}


def quadros_de_tudo(proj, ficha):
    """{"parado" ou movimento: {direção: quadros}}"""
    d = pasta(proj, ficha["id"])
    parado = {x: [Image.open(d / f"{x}.png").convert("RGBA")] for x in ficha["direcoes"]}
    return {"parado": parado} | {m: _tiras(d, ficha, m) for m in ficha["movimentos"]}


def caixa_comum(conjuntos, tela):
    """O corte que serve para todos os quadros, igual dos dois lados, para o centro não mudar ao virar."""
    y, x = np.nonzero(np.any([np.asarray(q)[..., 3] > 0 for c in conjuntos for t in c.values() for qs in t.values() for q in qs], axis=0))
    borda = min(x.min(), tela - 1 - x.max())
    return int(borda), int(y.min()), int(tela - borda), int(y.max()) + 1


def guardar_folhas(ficha, conjuntos, caixa, destino, base, fundo=None):
    """Uma folha por movimento, com uma linha por direção. Com `fundo`, também um GIF. Devolve as medidas para o jogo."""
    larg, alt = caixa[2] - caixa[0], caixa[3] - caixa[1]
    info = {"largura": larg, "altura": alt, "folhas": {}}
    for m, linhas in conjuntos.items():
        colunas = max(len(t) for t in linhas.values())
        f = Image.new("RGBA", (larg * colunas, alt * len(linhas)))
        for j, t in enumerate(linhas.values()):
            for i, q in enumerate(t):
                f.paste(q.crop(caixa), (i * larg, j * alt))
        f.save(destino / f"{base}-{m}.png")
        mov = ficha["movimentos"].get(m)
        info["folhas"][m] = {"imagem": f"{base}-{m}.png", "linhas": list(linhas), "quadros": colunas,
                             "ms_por_quadro": mov["ms"] if mov else 0,
                             "ms_de_cada_quadro": mov.get("tempos", tempos(mov)) if mov else [0], "repete": bool(mov and mov["repete"])}
        if mov and fundo:
            lado = [Image.new("RGBA", (larg * len(linhas), alt)) for _ in range(colunas)]
            for j, t in enumerate(linhas.values()):
                for i, q in enumerate(t):
                    lado[i].paste(q.crop(caixa), (j * larg, 0))
            partes, opcoes = gif(lado, mov.get("tempos", tempos(mov)), fundo, 1 if e_liso(ficha) else 4)
            partes[0].save(destino / f"{base}-{m}.gif", **opcoes)
    return info


def salvar(proj, ident, nome):
    """Folhas prontas para o jogo: uma linha por direção, todas com o mesmo corte e os pés no mesmo lugar."""
    ficha, s = ler(proj, ident), projetos.pasta_dos_salvos(proj)
    base, conjuntos = projetos.nome_livre(s, nome, "personagem"), quadros_de_tudo(proj, ficha)
    info = guardar_folhas(ficha, conjuntos, caixa_comum([conjuntos], ficha["tela"]), s, base, projetos.ler(proj)["fundo"])
    projetos.gravar_json(s / f"{base}.json", info)
    ficha["salvo"] = base
    gravar(proj, ficha)
    return ficha


def arquivo(proj, ident, nome):
    """Caminho de "<direção>" ou "<movimento>-<direção>"."""
    p, (movimento, _, direcao) = pasta(proj, ident) / f"{nome}.png", nome.rpartition("-")
    if direcao not in DIRECOES or (movimento and not projetos.NOME.match(movimento)) or not p.exists():
        raise NaoExiste("Essa imagem não existe.")
    return p


def descartar(proj, ident, voltar=False):
    """Some da lista, mas os arquivos ficam, para dar para desfazer."""
    gravar(proj, ler(proj, ident) | {"descartado": not voltar})


def copiar(proj, ident, destino, novo_ident):
    """Leva o personagem, com direções e movimentos, para outro projeto."""
    projetos.copiar_pasta(pasta(proj, ident), raiz(destino), novo_ident)
