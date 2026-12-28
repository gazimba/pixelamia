"""Páginas, opções da tela e estado do motor."""
from fastapi import APIRouter, Response
from fastapi.responses import FileResponse

from ..configuracao import ANGULOS, AQUI, CONFIG, MOLDES
from ..erros import NaoExiste
from ..imagem import cores
from ..imagem.basico import desenhar_molde, em_png
from ..modelos import projetos
from ..servicos.geracao import fila
from ..textos import temas

rotas = APIRouter()
WEB = AQUI / "web"
ARQUIVOS = {p.name for p in WEB.iterdir() if p.suffix in (".css", ".js", ".png")}


def _so(item, *campos):
    return {c: item[c] for c in campos}


@rotas.get("/")
def pagina_de_inicio():
    return FileResponse(WEB / "index.html")


@rotas.get("/objetos")
def pagina_dos_objetos():
    return FileResponse(WEB / "objetos.html")


@rotas.get("/personagens")
def pagina_dos_personagens():
    return FileResponse(WEB / "personagens.html")


@rotas.get("/oficina")
def pagina_da_oficina():
    return FileResponse(WEB / "oficina.html")


@rotas.get("/magias")
def pagina_das_magias():
    return FileResponse(WEB / "magias.html")


@rotas.get("/vestiario")
def pagina_do_vestiario():
    return FileResponse(WEB / "vestiario.html")


@rotas.get("/montar")
def pagina_de_montar_cena():
    return FileResponse(WEB / "montar.html")


@rotas.get("/biblioteca")
def pagina_da_biblioteca():
    return FileResponse(WEB / "biblioteca.html")


@rotas.get("/favicon.ico")
def icone():
    """O navegador pede este endereço sozinho, em todas as telas."""
    return FileResponse(WEB / "pixelamia.ico")


@rotas.get("/web/{arquivo}")
def arquivo_da_tela(arquivo: str):
    if arquivo not in ARQUIVOS:
        raise NaoExiste("Esse arquivo não existe.")
    return FileResponse(WEB / arquivo)


@rotas.get("/api/config")
def opcoes():
    return _so(CONFIG, "tentativas_padrao", "tentativas_max") | {
        "angulos": [_so(a, "id", "nome", "moldes") for a in ANGULOS.values()],
        "moldes": [_so(m, "id", "nome") for m in MOLDES.values()],
        "estilos": [_so(e, "id", "nome", "descricao") | {"liso": e.get("liso", False), "px": e.get("px")} for e in projetos.estilos()],
        "temas": [_so(t, "id", "nome") for t in temas.TEMAS.values()], "temas_max": temas.CFG["maximo"],
        "intensidades": [_so(i, "id", "nome") for i in cores.CFG["intensidades"]], "intensidade_padrao": cores.CFG["intensidade_padrao"],
        "animacao": _so(CONFIG["animacao"], "efeitos", "velocidades", "forcas")}


@rotas.get("/api/molde/{ident}.png")
def ver_molde(ident: str):
    if ident not in MOLDES:
        raise NaoExiste("Esse molde não existe.")
    return Response(em_png(desenhar_molde(MOLDES[ident]).resize((128, 128))), media_type="image/png")


@rotas.get("/api/estado")
def estado():
    return fila.estado()


@rotas.post("/api/cancelar")
def cancelar():
    fila.cancelar()
    return {"ok": True}


@rotas.post("/api/desligar")
def desligar():
    fila.desligar_motor()
    return {"motor": fila.estado_do_motor}
