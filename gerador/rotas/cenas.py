"""Montar cena: criar, colocar itens, arrumar e salvar."""
from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..modelos import cenas
from .formatos import Colocacao, Nome, NovasCenas, Pecas

rotas = APIRouter()
RAIZ = "/api/p/{proj}/cenas"


@rotas.get(RAIZ)
def listar(proj: str):
    return cenas.listar(proj)


@rotas.post(RAIZ)
def criar(proj: str, p: NovasCenas):
    return cenas.criar(proj, p.pares())


@rotas.post(RAIZ + "/colocar")
def colocar(proj: str, p: Colocacao):
    return cenas.colocar(proj, list(dict.fromkeys(p.cenas)), p.pares())


@rotas.get(RAIZ + "/{ident}/{arquivo}.png")
def imagem(proj: str, ident: str, arquivo: str):
    return FileResponse(cenas.arquivo(proj, ident, arquivo))


@rotas.post(RAIZ + "/{ident}/pecas")
def arrumar(proj: str, ident: str, p: Pecas):
    return cenas.arrumar(proj, ident, [x.model_dump() for x in p.pecas])


@rotas.post(RAIZ + "/{ident}/nome")
def renomear(proj: str, ident: str, p: Nome):
    return cenas.renomear(proj, ident, p.nome)


@rotas.post(RAIZ + "/{ident}/salvar")
def salvar(proj: str, ident: str, p: Nome):
    return cenas.salvar(proj, ident, p.nome)


@rotas.post(RAIZ + "/{ident}/descartar")
def descartar(proj: str, ident: str, voltar: bool = False):
    cenas.descartar(proj, ident, voltar)
    return {"ok": True}
