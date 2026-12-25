"""Biblioteca: pastas, favoritos e cópia entre projetos."""
from fastapi import APIRouter

from ..modelos import biblioteca
from .formatos import Copia, Favoritos, MudancaDePasta, NomeDePasta, TrocaDeNome

rotas = APIRouter()
RAIZ = "/api/p/{proj}/biblioteca"


@rotas.get(RAIZ)
def ver(proj: str):
    return biblioteca.ver(proj)


@rotas.post(RAIZ + "/pastas")
def criar_pasta(proj: str, p: NomeDePasta):
    return {"nome": biblioteca.criar_pasta(proj, p.nome)}


@rotas.post(RAIZ + "/pastas/renomear")
def renomear_pasta(proj: str, p: TrocaDeNome):
    return {"nome": biblioteca.renomear_pasta(proj, p.nome, p.novo)}


@rotas.post(RAIZ + "/pastas/apagar")
def apagar_pasta(proj: str, p: NomeDePasta):
    biblioteca.apagar_pasta(proj, p.nome)
    return {"ok": True}


@rotas.post(RAIZ + "/mover")
def mover(proj: str, p: MudancaDePasta):
    biblioteca.mover(proj, p.pares(), p.pasta)
    return {"ok": True}


@rotas.post(RAIZ + "/favoritos")
def favoritar(proj: str, p: Favoritos):
    biblioteca.favoritar(proj, p.pares(), p.ligado)
    return {"ok": True}


@rotas.post(RAIZ + "/copiar")
def copiar(proj: str, p: Copia):
    biblioteca.copiar(proj, p.pares(), p.destino)
    return {"ok": True}
