"""Magias: criar, animar as fases, refazer e salvar."""
from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..modelos import magias, personagens
from ..servicos import geracao, magia
from .formatos import DesenhosDeMagia, Fases, Nome, NovaMagia

rotas = APIRouter()
RAIZ = "/api/p/{proj}/magias"


@rotas.get("/api/magias")
def opcoes():
    c = magias.CFG
    tipos = [{"id": t["id"], "nome": t["nome"], "dica": t["dica"], "principal": t["principal"], "gesto": t["gesto"],
              "desenhos": [{"id": d["id"], "nome": d["nome"]} for d in t["desenhos"]],
              "fases": [{k: f[k] for k in ("id", "nome", "de", "ate", "repete")} for f in t["fases"]]} for t in c["tipos"]]
    return {"tentativas_padrao": c["tentativas_padrao"], "tamanhos": c["tamanhos"], "px_padrao": c["px_padrao"], "tipos": tipos,
            "video_pronto": geracao.video_pronto()}


@rotas.get(RAIZ)
def listar(proj: str):
    return magias.listar(proj)


@rotas.get("/api/p/{proj}/quem-lanca")
def quem_lanca(proj: str):
    return personagens.quem_lanca(proj)


@rotas.post(RAIZ)
def criar(proj: str, p: NovaMagia):
    magia.pedir_magia(proj, p.texto, p.tipo, p.px, p.quantas)
    return {"ok": True}


@rotas.get(RAIZ + "/{ident}/{arquivo}.png")
def imagem(proj: str, ident: str, arquivo: str):
    return FileResponse(magias.arquivo(proj, ident, arquivo))


@rotas.post(RAIZ + "/{ident}/fases")
def animar(proj: str, ident: str, p: Fases):
    magia.pedir_fases(proj, ident, p.fases)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/desenhos")
def refazer_desenhos(proj: str, ident: str, p: DesenhosDeMagia):
    magia.pedir_desenhos(proj, ident, p.desenhos)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/salvar")
def salvar(proj: str, ident: str, p: Nome):
    return magias.salvar(proj, ident, p.nome)


@rotas.post(RAIZ + "/{ident}/descartar")
def descartar(proj: str, ident: str, voltar: bool = False):
    magias.descartar(proj, ident, voltar)
    return {"ok": True}
