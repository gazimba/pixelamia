"""Cenas: itens do projeto colocados juntos, como uma mesa com livros e uma vela.

Cada cena é uma pasta em dados/projetos/<projeto>/cenas/<id>/:
  ficha.json     o nome, o tamanho e as peças, de trás para a frente
  <imagem>.png   o desenho de uma peça, copiado do item. Peças iguais usam o mesmo arquivo
  pronta.png     tudo junto

A cópia do desenho deixa a cena inteira mesmo se o item for mudado, descartado ou se ela for para outro projeto.
"""
import hashlib
import time

from PIL import Image

from ..configuracao import CENAS as CFG
from ..erros import AgoraNao, ErroDePedido, NaoExiste
from ..imagem.basico import em_png
from ..imagem.cena import juntar, recortar
from . import magias, objetos, personagens, projetos

MODELOS = {"objetos": objetos, "personagens": personagens, "magias": magias}
PARADO = {"objetos": "", "personagens": personagens.FRENTE, "magias": "parada"}  # a imagem de cada tipo que vai para a cena
PRONTA = "pronta"


def raiz(proj):
    return projetos.pasta(proj) / "cenas"


def pasta(proj, ident):
    p = raiz(proj) / ident
    if not projetos.NOME.match(ident) or not (p / "ficha.json").exists():
        raise NaoExiste("Essa cena não existe mais.")
    return p


def ler(proj, ident):
    return projetos.ler_json(pasta(proj, ident) / "ficha.json")


def listar(proj):
    projetos.pasta(proj)
    return projetos.listar_fichas(raiz(proj).glob("*/ficha.json"))


def arquivo(proj, ident, nome):
    """Caminho da cena pronta ou do desenho de uma peça."""
    p = pasta(proj, ident) / f"{nome}.png"
    if not projetos.NOME.match(nome) or not p.exists():
        raise NaoExiste("Essa imagem não existe.")
    return p


def _abrir(proj, ident, nome):
    with Image.open(arquivo(proj, ident, nome)) as im:
        return im.convert("RGBA")


def _gravar(proj, ficha):
    projetos.gravar_json(raiz(proj) / ficha["id"] / "ficha.json", ficha)


def _refazer(proj, ficha, pecas):
    """Guarda as peças e junta tudo de novo."""
    if len(pecas) > CFG["pecas_max"]:
        raise ErroDePedido(f"Uma cena pode ter até {CFG['pecas_max']} peças.")
    ficha = ficha | {"pecas": pecas, "versao": ficha["versao"] + 1, "salvo": None}
    desenhos = [(_abrir(proj, ficha["id"], p["imagem"]), p["x"], p["y"], p["espelhada"]) for p in pecas]
    juntar((ficha["largura"], ficha["altura"]), desenhos).save(raiz(proj) / ficha["id"] / f"{PRONTA}.png")
    _gravar(proj, ficha)
    return ficha


def _desenho_do_item(proj, tipo, ident):
    """O nome e o desenho parado do item, sem sobra em volta."""
    if tipo not in MODELOS:
        raise ErroDePedido("Esse item não pode ir para uma cena.")
    modelo = MODELOS[tipo]
    with Image.open(modelo.arquivo(proj, ident, PARADO[tipo])) as im:
        return modelo.ler(proj, ident)["texto"], recortar(im)


def _peca(proj, ficha, nome, im, x, y):
    """Copia o desenho para a cena. O nome do arquivo vem do conteúdo, então o mesmo desenho nunca é guardado duas vezes."""
    dado = em_png(im)
    imagem = hashlib.sha256(dado).hexdigest()[:16]
    (raiz(proj) / ficha["id"] / f"{imagem}.png").write_bytes(dado)
    return {"imagem": imagem, "nome": nome, "largura": im.width, "altura": im.height, "x": round(x), "y": round(y), "espelhada": False}


def _pes(peca):
    return peca["x"] + peca["largura"] / 2, peca["y"] + peca["altura"]


def lugar_livre(ficha, largura, altura):
    """Onde pôr uma peça nova: em cima da base (a mesa), ao lado dela se for grande, ou no chão se a cena está vazia."""
    pecas, lado = ficha["pecas"], CFG["ao_lado"]
    base = next((p for p in pecas if p["imagem"] == ficha["base"]), None)
    if base is None:
        lugares = [(ficha["largura"] * a, ficha["altura"] * b) for a, b in CFG["lugares_no_chao"]]
    elif largura >= base["largura"] * lado["largura_a_partir_de"] or altura >= base["altura"] * lado["altura_a_partir_de"]:
        meio, chao = _pes(base)
        longe = base["largura"] / 2 + lado["distancia"] + largura / 2
        lugares = [(meio + longe, chao), (meio - longe, chao)]
    else:
        lugares = [(base["x"] + base["largura"] * a, base["y"] + base["altura"] * b) for a, b in CFG["lugares_em_cima"]]
    ocupados, perto = [_pes(p) for p in pecas], CFG["lugar_ocupado_px"]
    livre = next((li for li in lugares if all(abs(li[0] - o[0]) > perto or abs(li[1] - o[1]) > perto for o in ocupados)),
                 lugares[len(pecas) % len(lugares)])
    return _dentro(ficha, livre[0] - largura / 2, livre[1] - altura, largura, altura)


def _dentro(ficha, x, y, largura, altura):
    """O meio da peça nunca sai da cena, para sempre dar para pegá-la de volta."""
    return (round(min(max(x, -largura / 2), ficha["largura"] - largura / 2)),
            round(min(max(y, -altura / 2), ficha["altura"] - altura / 2)))


def _nova(proj, ident, nome, tamanho, base=None):
    ficha = {"id": ident, "texto": nome[:CFG["nome_max"]].strip(), "largura": tamanho[0], "altura": tamanho[1], "criado": time.time(),
             "versao": 0, "base": None, "pecas": [], "salvo": None}
    _gravar(proj, ficha)
    pecas = []
    if base is not None:
        m = CFG["margem"]
        pecas = [_peca(proj, ficha, nome, base, m["lado"], m["cima"])]
        ficha["base"] = pecas[0]["imagem"]
    return _refazer(proj, ficha, pecas)


def criar(proj, itens):
    """Uma cena para cada item, que vira a base dela. Sem itens, uma cena só com o chão."""
    if len(itens) > CFG["cenas_por_vez"]:
        raise ErroDePedido(f"Comece até {CFG['cenas_por_vez']} cenas por vez.")
    desenhos, agora, m = [_desenho_do_item(proj, *i) for i in itens], int(time.time() * 1000), CFG["margem"]
    if not desenhos:
        return [_nova(proj, f"{agora}-1", "cena vazia", CFG["chao"])]
    return [_nova(proj, f"{agora}-{n}", nome, (im.width + 2 * m["lado"], im.height + m["cima"] + m["baixo"]), im)
            for n, (nome, im) in enumerate(desenhos, 1)]


def colocar(proj, cenas, itens):
    """Põe os mesmos itens em todas as cenas escolhidas."""
    desenhos, fichas = [_desenho_do_item(proj, *i) for i in itens], [ler(proj, c) for c in cenas]
    if any(len(f["pecas"]) + len(itens) > CFG["pecas_max"] for f in fichas):
        raise ErroDePedido(f"Uma cena pode ter até {CFG['pecas_max']} peças.")
    prontas = []
    for ficha in fichas:
        for nome, im in desenhos:
            ficha["pecas"].append(_peca(proj, ficha, nome, im, *lugar_livre(ficha, im.width, im.height)))
        prontas.append(_refazer(proj, ficha, ficha["pecas"]))
    return prontas


def arrumar(proj, ident, pecas):
    """Troca as peças pelas da tela: outra ordem, outro lugar, espelhadas ou com alguma a menos."""
    ficha, arrumadas = ler(proj, ident), []
    for p in pecas:
        with Image.open(arquivo(proj, ident, p["imagem"])) as im:
            largura, altura = im.size
        x, y = _dentro(ficha, p["x"], p["y"], largura, altura)
        arrumadas.append({"imagem": p["imagem"], "nome": p["nome"], "largura": largura, "altura": altura, "x": x, "y": y,
                          "espelhada": p["espelhada"]})
    return _refazer(proj, ficha, arrumadas)


def renomear(proj, ident, nome):
    ficha = ler(proj, ident) | {"texto": nome}
    _gravar(proj, ficha)
    return ficha


def salvar(proj, ident, nome):
    """Copia a cena para a pasta dos salvos: a imagem inteira, sem sobra em volta, e cada peça separada com o lugar dela."""
    ficha = ler(proj, ident)
    pronta = _abrir(proj, ident, PRONTA)
    area = pronta.getbbox()
    if area is None:
        raise AgoraNao("Coloque alguma coisa na cena antes de salvar.")
    s = projetos.pasta_dos_salvos(proj)
    nome = projetos.nome_livre(s, nome, "cena")
    pronta.crop(area).save(s / f"{nome}.png")
    numero = {imagem: n for n, imagem in enumerate(dict.fromkeys(p["imagem"] for p in ficha["pecas"]), 1)}
    for imagem, n in numero.items():
        _abrir(proj, ident, imagem).save(s / f"{nome}-peca-{n}.png")
    projetos.gravar_json(s / f"{nome}-pecas.json", {
        "imagem": f"{nome}.png", "largura": area[2] - area[0], "altura": area[3] - area[1],
        "pecas_de_tras_para_a_frente": [
            {"nome": p["nome"], "imagem": f"{nome}-peca-{numero[p['imagem']]}.png", "x": p["x"] - area[0], "y": p["y"] - area[1],
             "espelhada": p["espelhada"]} for p in ficha["pecas"]]})
    ficha["salvo"] = f"{nome}.png"
    _gravar(proj, ficha)
    return ficha


def descartar(proj, ident, voltar=False):
    """Some da lista, mas os arquivos ficam, para dar para desfazer."""
    _gravar(proj, ler(proj, ident) | {"descartado": not voltar})


def copiar(proj, ident, destino, novo_ident):
    """Leva a cena, com os desenhos das peças, para outro projeto."""
    projetos.copiar_pasta(pasta(proj, ident), raiz(destino), novo_ident)
