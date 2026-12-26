"""Vestiário: peças, quem veste o quê, ajustes e exportação."""
from fastapi import APIRouter, Response
from fastapi.responses import FileResponse

from ..configuracao import VESTIARIO
from ..modelos import vestiario
from ..servicos import geracao
from .formatos import AjusteDePeca, Nome, NovaPeca, Ponto, Roupa, Vestir

rotas = APIRouter()
RAIZ = "/api/p/{proj}/vestiario"


@rotas.get("/api/vestiario")
def opcoes():
    menor, maior = VESTIARIO["px"]
    return {"partes": [{k: p[k] for k in ("id", "nome", "segue")} for p in VESTIARIO["partes"]], "pontos": VESTIARIO["pontos"],
            "giro_passo": VESTIARIO["giro_passo"], "px": {"menor": menor, "maior": maior}}


@rotas.get(RAIZ)
def ver(proj: str):
    return vestiario.ver(proj)


@rotas.post(RAIZ + "/pecas")
def nova_peca(proj: str, p: NovaPeca):
    return vestiario.nova_peca(proj, p.objeto, p.parte)


@rotas.get(RAIZ + "/pecas/{ident}.png")
def desenho_da_peca(proj: str, ident: str):
    return FileResponse(vestiario.arquivo_da_peca(proj, ident))


@rotas.post(RAIZ + "/pecas/{ident}")
def mudar_peca(proj: str, ident: str, p: AjusteDePeca):
    return vestiario.mudar_peca(proj, ident, p.px, p.pega, p.giro)


@rotas.post(RAIZ + "/pecas/{ident}/descartar")
def descartar_peca(proj: str, ident: str, voltar: bool = False):
    vestiario.descartar_peca(proj, ident, voltar)
    return {"ok": True}


@rotas.post(RAIZ + "/vestir")
def vestir(proj: str, p: Vestir):
    vestiario.por(proj, p.personagens, p.peca, p.ligada)
    return {"ok": True}


@rotas.post(RAIZ + "/roupa")
def trocar_roupa(proj: str, p: Roupa):
    geracao.pedir_roupa(proj, p.personagens, p.texto, p.pecas)
    return {"ok": True}


@rotas.get(RAIZ + "/{personagem}/pontos")
def pontos(proj: str, personagem: str):
    return vestiario.pontos_parados(proj, personagem)


@rotas.post(RAIZ + "/{personagem}/pontos")
def acertar_ponto(proj: str, personagem: str, p: Ponto):
    vestiario.acertar_ponto(proj, personagem, p.vista, p.ponto, p.lugar)
    return {"ok": True}


@rotas.post(RAIZ + "/{personagem}/salvar")
def salvar(proj: str, personagem: str, p: Nome):
    return vestiario.salvar(proj, personagem, p.nome)


@rotas.get(RAIZ + "/{personagem}/{nome}.png")
def imagem(proj: str, personagem: str, nome: str):
    return Response(vestiario.imagem(proj, personagem, nome), media_type="image/png")
