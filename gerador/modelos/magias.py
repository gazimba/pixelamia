"""Magias: poucos desenhos-chave (faísca, voo, estouro...) e as fases animadas entre um desenho e outro.

Cada magia é uma pasta em dados/projetos/<projeto>/magias/<id>/:
  ficha.json           o que é, tipo, tamanho, desenhos e fases prontos
  <desenho>-chave.png  desenho grande sobre fundo preto, onde um vídeo começa ou termina
  parada.png           o desenho principal, já em pixels
  <fase>.png           quadros da fase, lado a lado
"""
import io
import time

from PIL import Image

from ..configuracao import CONFIG, MAGIAS
from ..erros import ErroDePedido, NaoExiste
from ..imagem import brilho
from ..imagem.animar import folha, gif
from ..textos.dicionario import traduzir
from . import projetos

CFG = MAGIAS
TIPOS = {t["id"]: t for t in CFG["tipos"]}
LADO = CONFIG["personagens"]["filme"]["lado"]  # o quadro do vídeo


def _por_id(ficha, lista, ident, aviso):
    achado = next((x for x in TIPOS[ficha["tipo"]][lista] if x["id"] == ident), None)
    if achado is None:
        raise ErroDePedido(aviso)
    return achado


def fase(ficha, ident):
    return _por_id(ficha, "fases", ident, "Essa fase não existe neste tipo de magia.")


def desenho(ficha, ident):
    return _por_id(ficha, "desenhos", ident, "Esse desenho não existe neste tipo de magia.")


def principal(ficha):
    return TIPOS[ficha["tipo"]]["principal"]


def conferir(tipo, px):
    if tipo not in TIPOS:
        raise ErroDePedido("Esse tipo de magia não existe.")
    if px not in {t["px"] for t in CFG["tamanhos"]}:
        raise ErroDePedido("Esse tamanho não serve para magia.")


def desenhos_que_faltam(ficha, fases):
    """Os desenhos-chave de que essas fases precisam e que ainda não foram feitos."""
    usados = [x for f in fases for x in (fase(ficha, f)["de"], fase(ficha, f)["ate"])]
    return [x for x in dict.fromkeys(usados) if x not in ficha["desenhos"]]


# ---------- pedidos ----------
def pedido_de_desenho(ficha, ident, cores=()):
    """`cores`: as do desenho principal, para os outros desenhos combinarem com ele."""
    p = CFG["pedidos"]["principal" if ident == principal(ficha) else "outro"].replace("{momento}", desenho(ficha, ident)["momento"])
    p = p.replace("{acabamento}", CFG["acabamento"]).replace("{cores}", ", ".join(cores))
    return p.replace("{texto}", traduzir(ficha["texto"]))


def pedido_de_filme(ficha, ident):
    """Com `sem_nome` a fase não diz qual é a magia: citar "lança de gelo" fazia a lança aparecer no meio da névoa."""
    f = fase(ficha, ident)
    assunto = "" if f.get("sem_nome") else CFG["pedidos"]["assunto"].replace("{texto}", traduzir(ficha["texto"]))
    return CFG["pedidos"]["filme"].replace("{assunto}", assunto).replace("{movimento}", f["texto"])


# ---------- arquivos ----------
def raiz(proj):
    return projetos.pasta(proj) / "magias"


def pasta(proj, ident):
    p = raiz(proj) / ident
    if not projetos.NOME.match(ident) or not (p / "ficha.json").exists():
        raise NaoExiste("Essa magia não existe mais.")
    return p


def ler(proj, ident):
    return projetos.ler_json(pasta(proj, ident) / "ficha.json")


def _gravar(proj, ficha):
    projetos.gravar_json(raiz(proj) / ficha["id"] / "ficha.json", ficha)


def listar(proj):
    projetos.pasta(proj)
    return projetos.listar_fichas(raiz(proj).glob("*/ficha.json"))


def chave(proj, ident, qual):
    with Image.open(pasta(proj, ident) / f"{qual}-chave.png") as im:
        return im.convert("RGB")


def cores_do_principal(proj, ident):
    return brilho.nomes_das_cores(chave(proj, ident, principal(ler(proj, ident))), CFG["nomes_das_cores"], CFG["brilho_minimo"])


def _guardar_chave(proj, ficha, qual, bruto):
    d = desenho(ficha, qual)
    im = brilho.no_centro(bruto, LADO, d["ocupa"], CFG["brilho_do_fundo"])
    if "no_tom" in d:
        im = brilho.no_tom(im, chave(proj, ficha["id"], principal(ficha)), CFG["brilho_minimo"], d["no_tom"])
    im.save(raiz(proj) / ficha["id"] / f"{qual}-chave.png")
    return im


def _cores(imagens, px):
    return brilho.paleta(imagens, px, CFG["cores"], CFG["brilho_minimo"])


def novo(proj, ident, pedido, bruto):
    """Cria a magia com o desenho principal. `pedido` traz texto, tipo e px."""
    (raiz(proj) / ident).mkdir(parents=True, exist_ok=True)
    ficha = pedido | {"id": ident, "criado": time.time(), "versao": 1, "desenhos": [principal(pedido)], "fases": {}, "salvo": None}
    im = _guardar_chave(proj, ficha, principal(ficha), bruto)
    brilho.para_sprite(im, ficha["px"], _cores([im], ficha["px"]), CFG["brilho_minimo"]).save(raiz(proj) / ident / "parada.png")
    _gravar(proj, ficha)


def por_desenho(proj, ident, qual, bruto):
    """Guarda um desenho-chave feito pelo motor."""
    ficha = ler(proj, ident)
    _guardar_chave(proj, ficha, qual, bruto)
    _trocou(proj, ficha, qual)


def por_codigo(proj, ident, qual, semente):
    """Faz na hora, sem o motor, um desenho-chave que é só faíscas."""
    ficha = ler(proj, ident)
    im = brilho.faiscas(chave(proj, ident, principal(ficha)), LADO, LADO // ficha["px"], CFG["brilho_minimo"], semente,
                        **desenho(ficha, qual)["por_codigo"])
    im.save(pasta(proj, ident) / f"{qual}-chave.png")
    _trocou(proj, ficha, qual)


def _trocou(proj, ficha, qual):
    """As fases que saíram do desenho antigo saem também."""
    ficha["desenhos"] = list(dict.fromkeys([*ficha["desenhos"], qual]))
    ficha["fases"] = {f: v for f, v in ficha["fases"].items() if qual not in (fase(ficha, f)["de"], fase(ficha, f)["ate"])}
    _mudou(proj, ficha)


def _quais(f, fim):
    """Os quadros da fase, encolhidos para caber em um vídeo que termina em `fim`."""
    return [round(k * fim / f["quadros"][-1]) if "acaba_em" in f else min(k, fim) for k in f["quadros"]]


def por_fase(proj, ident, qual, quadros):
    """Transforma o vídeo de uma fase em sprites, com as cores de todos os desenhos-chave que já existem."""
    ficha, f = ler(proj, ident), fase(ler(proj, ident), qual)
    # as cores ficam na ficha: refazer uma fase depois não pode mudar o tom dela em relação às outras
    if not ficha["fases"] or "cores" not in ficha:
        ficha["cores"] = _cores([chave(proj, ident, x) for x in ficha["desenhos"]], ficha["px"])
    abertos = [Image.open(io.BytesIO(q)).convert("RGB") for q in quadros]
    fim = brilho.onde_acaba(abertos, ficha["px"], f["acaba_em"], CFG["brilho_minimo"]) if "acaba_em" in f else len(abertos) - 1
    s = [brilho.para_sprite(abertos[k], ficha["px"], ficha["cores"], CFG["brilho_minimo"]) for k in _quais(f, fim)]
    folha(s).save(pasta(proj, ident) / f"{qual}.png")
    ficha["fases"][qual] = {"nome": f["nome"], "quadros": len(s), "ms": f["ms"], "repete": f["repete"],
                             "entra_antes": f.get("entra_antes", 0)}
    _mudou(proj, ficha)


def _mudou(proj, ficha):
    ficha.update(versao=ficha["versao"] + 1, salvo=None)
    _gravar(proj, ficha)


def _tira(proj, ficha, qual):
    n = ficha["px"]
    with Image.open(pasta(proj, ficha["id"]) / f"{qual}.png") as t:
        return [t.convert("RGBA").crop((i * n, 0, (i + 1) * n, n)) for i in range(t.width // n)]


def _inteira(fases):
    """A magia do começo ao fim. A fase com `entra_antes` aparece por trás dos últimos quadros da anterior. Devolve quadros e tempos."""
    tudo, tempos = [], []
    for quadros, feita in fases:
        juntos = min(feita["entra_antes"], len(tudo))
        for k, q in enumerate(quadros[:juntos], len(tudo) - juntos):
            tudo[k] = Image.alpha_composite(q, tudo[k])
        tudo += quadros[juntos:]
        tempos += [feita["ms"]] * len(quadros[juntos:])
    return tudo, tempos


def salvar(proj, ident, nome):
    """Uma folha por fase, um JSON com os tempos e um GIF com a magia inteira."""
    ficha, s = ler(proj, ident), projetos.pasta_dos_salvos(proj)
    base = projetos.nome_livre(s, nome, "magia")
    prontas = [f for f in TIPOS[ficha["tipo"]]["fases"] if f["id"] in ficha["fases"]]
    info = {"largura": ficha["px"], "altura": ficha["px"], "tipo": ficha["tipo"], "folhas": {}}
    abertas = []
    for f in prontas:
        quadros, feita = _tira(proj, ficha, f["id"]), ficha["fases"][f["id"]]
        folha(quadros).save(s / f"{base}-{f['id']}.png")
        info["folhas"][f["id"]] = {"imagem": f"{base}-{f['id']}.png", "quadros": feita["quadros"], "ms_por_quadro": feita["ms"],
                                   "repete": feita["repete"], "entra_antes": feita["entra_antes"]}
        abertas.append((quadros, feita))
    with Image.open(pasta(proj, ident) / "parada.png") as parada:
        parada.save(s / f"{base}-parada.png")
    if abertas:
        tudo, tempos = _inteira(abertas)
        partes, opcoes = gif(tudo, tempos, projetos.ler(proj)["fundo"], escala=2)
        partes[0].save(s / f"{base}.gif", **opcoes)
    projetos.gravar_json(s / f"{base}.json", info)
    ficha["salvo"] = base
    _gravar(proj, ficha)
    return ficha


def arquivo(proj, ident, nome):
    """Caminho de "parada" ou de uma fase."""
    p = pasta(proj, ident) / f"{nome}.png"
    if not projetos.NOME.match(nome) or not p.exists():
        raise NaoExiste("Essa imagem não existe.")
    return p


def descartar(proj, ident, voltar=False):
    """Some da lista, mas os arquivos ficam, para dar para desfazer."""
    _gravar(proj, ler(proj, ident) | {"descartado": not voltar})


def copiar(proj, ident, destino, novo_ident):
    """Leva a magia, com todas as fases, para outro projeto."""
    projetos.copiar_pasta(pasta(proj, ident), raiz(destino), novo_ident)
