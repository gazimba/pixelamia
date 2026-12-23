"""Objetos: gerar, mudar, animar a luz e salvar."""
from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..modelos import objetos
from ..servicos import geracao
from .formatos import Animacao, Aparencia, Mudanca, Nome, NovoObjeto

rotas = APIRouter(prefix="/api/p/{proj}")


@rotas.get("/galeria")
def listar(proj: str):
    return objetos.listar(proj)


@rotas.get("/imagem/{ident}.png")
def imagem(proj: str, ident: str, tipo: str = ""):
    return FileResponse(objetos.arquivo(proj, ident, tipo))


@rotas.post("/gerar")
def gerar(proj: str, p: NovoObjeto):
    geracao.pedir_objeto(proj, p.texto, p.px, p.quantas, p.molde, p.toques, p.temas, p.estilos, p.imagem, p.intensidade)
    return {"ok": True}


@rotas.post("/mudar/{ident}")
def mudar(proj: str, ident: str, p: Mudanca):
    geracao.pedir_mudanca(proj, ident, p.texto, p.quantas)
    return {"ok": True}


@rotas.post("/aparencia/{ident}")
def mudar_aparencia(proj: str, ident: str, p: Aparencia):
    return objetos.mudar_aparencia(proj, ident, p.px, p.intensidade)


@rotas.post("/animar/{ident}")
def animar(proj: str, ident: str, p: Animacao):
    return objetos.animar(proj, ident, p.efeito, p.velocidade, p.forca, p.halo, p.pontos)


@rotas.post("/parar/{ident}")
def parar(proj: str, ident: str):
    return objetos.parar(proj, ident)


@rotas.post("/salvar/{ident}")
def salvar(proj: str, ident: str, p: Nome):
    return objetos.salvar(proj, ident, p.nome)


@rotas.post("/descartar/{ident}")
def descartar(proj: str, ident: str, voltar: bool = False):
    objetos.descartar(proj, ident, voltar)
    return {"ok": True}
