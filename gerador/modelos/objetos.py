"""Objetos de um projeto. Cada um tem, em dados/projetos/<projeto>/galeria/:
  <id>.json         o pedido, o tamanho e a animação
  <id>-bruto.png    desenho grande, como saiu do motor
  <id>-pequeno-<px>.png   objeto reduzido e retocado, antes de escolher as cores
  <id>.png          objeto pronto
  <id>-folha.png    quadros da animação, lado a lado
"""
import re
import shutil
import time

from PIL import Image

from ..configuracao import CONFIG
from ..erros import ErroDePedido, NaoExiste
from ..imagem import animar as luz
from ..imagem.basico import encolher
from ..imagem.cores import INTENSIDADES, pintar
from . import projetos

ANIM = CONFIG["animacao"]
ID = re.compile(r"^\d{13}-\d{1,3}$")
FINAIS = {"": "", "grande": "-bruto", "folha": "-folha"}


def pasta(proj):
    g = projetos.pasta(proj) / "galeria"
    g.mkdir(exist_ok=True)
    return g


def ler(proj, ident):
    p = pasta(proj) / f"{ident}.json"
    if not ID.match(ident) or not p.exists():
        raise NaoExiste("Essa imagem não existe mais.")
    return projetos.ler_json(p)


def gravar(proj, objeto):
    projetos.gravar_json(pasta(proj) / f"{objeto['id']}.json", objeto)
    return objeto


def listar(proj):
    return projetos.listar_fichas(pasta(proj).glob("*.json"))


def arquivo(proj, ident, tipo=""):
    """Caminho da imagem. `tipo`: vazio, "grande" ou "folha"."""
    ler(proj, ident)
    if tipo not in FINAIS or not (p := pasta(proj) / f"{ident}{FINAIS[tipo]}.png").exists():
        raise NaoExiste("Essa imagem não existe.")
    return p


def abrir(proj, ident, tipo=""):
    with Image.open(arquivo(proj, ident, tipo)) as im:
        return im.convert("RGB" if tipo == "grande" else "RGBA")


def _reduzir(proj, objeto):
    """Refaz o objeto pequeno a partir do desenho grande."""
    projeto = projetos.com_estilo(projetos.ler(proj), objeto.get("estilo"))
    pequeno = pasta(proj) / f"{objeto['id']}-pequeno-{objeto['px']}.png"
    if not pequeno.exists():
        with Image.open(pasta(proj) / f"{objeto['id']}-bruto.png") as bruta:
            encolher(bruta, objeto["px"], projeto).save(pequeno)
    with Image.open(pequeno) as im:
        im = pintar([im], projeto["cores"], INTENSIDADES.get(objeto.get("intensidade")))[0]
    im.save(pasta(proj) / f"{objeto['id']}.png")
    # os pontos clicados não valem no desenho novo
    objeto.update(largura=im.width, altura=im.height, salvo=None, animacao=None)
    return gravar(proj, objeto)


def novo(proj, ident, dado, pequeno, **ficha):
    """Guarda um desenho recém-saído do motor e a versão pequena dele."""
    (pasta(proj) / f"{ident}-bruto.png").write_bytes(dado)
    pequeno.save(pasta(proj) / f"{ident}-pequeno-{ficha['px']}.png")
    return _reduzir(proj, ficha | {"id": ident, "criado": time.time()})


def mudar_aparencia(proj, ident, px, tom=None):
    """Outro tamanho ou outra intensidade de cor, a partir do mesmo desenho grande."""
    objeto = ler(proj, ident)
    return _reduzir(proj, objeto | {"px": px, "intensidade": tom or objeto.get("intensidade")})


def animar(proj, ident, efeito, velocidade, forca, halo=True, pontos=()):
    """Acende a luz do objeto. `pontos`: onde a pessoa clicou; sem nenhum, a luz é achada sozinha."""
    objeto = ler(proj, ident)
    ms = next((v["ms"] for v in ANIM["velocidades"] if v["id"] == velocidade), None)
    valor = next((f["valor"] for f in ANIM["forcas"] if f["id"] == forca), None)
    if ms is None or valor is None or efeito not in {e["id"] for e in ANIM["efeitos"]}:
        raise ErroDePedido("Opção desconhecida.")
    im = abrir(proj, ident)
    area = luz.achar_cores(im, pontos) if pontos else luz.achar_luz(im)
    folga = ANIM["halo_px"] if halo else 0
    try:
        quadros = luz.animar(im, efeito, area, ANIM["quadros"], valor, ANIM["degraus"], folga)
    except ValueError as e:
        raise ErroDePedido(str(e))
    luz.folha(quadros).save(pasta(proj) / f"{ident}-folha.png")
    return gravar(proj, objeto | {"salvo": None, "animacao": {
        "efeito": efeito, "velocidade": velocidade, "forca": forca, "halo": halo, "pontos": list(pontos), "quadros": len(quadros),
        "ms": ms, "folga": folga, "largura": quadros[0].width, "altura": quadros[0].height, "versao": int(time.time() * 1000)}})


def parar(proj, ident):
    return gravar(proj, ler(proj, ident) | {"animacao": None, "salvo": None})


def salvar(proj, ident, nome):
    """Copia o objeto para a pasta dos salvos, com folha, GIF e medidas se ele for animado."""
    objeto, s = ler(proj, ident), projetos.pasta_dos_salvos(proj)
    nome = projetos.nome_livre(s, nome, "objeto")
    abrir(proj, ident).save(s / f"{nome}.png")
    a = objeto.get("animacao")
    if a:
        tira = abrir(proj, ident, "folha")
        tira.save(s / f"{nome}-folha.png")
        quadros = [tira.crop((i * a["largura"], 0, (i + 1) * a["largura"], a["altura"])) for i in range(a["quadros"])]
        partes, opcoes = luz.gif(quadros, a["ms"], projetos.ler(proj)["fundo"])
        partes[0].save(s / f"{nome}.gif", **opcoes)
        projetos.gravar_json(s / f"{nome}-folha.json", {
            "imagem": f"{nome}-folha.png", "quadros": a["quadros"], "largura": a["largura"], "altura": a["altura"],
            "ms_por_quadro": a["ms"], "folga_em_volta": a["folga"]})
    return gravar(proj, objeto | {"salvo": f"{nome}.png"})


def descartar(proj, ident, voltar=False):
    """Some da galeria, mas os arquivos ficam, para dar para desfazer."""
    return gravar(proj, ler(proj, ident) | {"descartado": not voltar})


def copiar(proj, ident, destino, novo_ident):
    """Leva o objeto, com o desenho grande e a animação, para outro projeto."""
    objeto = ler(proj, ident)
    for p in [arquivo(proj, ident), *pasta(proj).glob(f"{ident}-*.png")]:
        shutil.copyfile(p, pasta(destino) / (novo_ident + p.name[len(ident):]))
    gravar(destino, projetos.ficha_copiada(objeto, novo_ident))
