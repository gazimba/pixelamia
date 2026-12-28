"""Personagens: criar, desenhar as direções, animar e salvar."""
import base64

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..configuracao import IDEIAS
from ..imagem.basico import em_png
from ..modelos import personagens
from ..servicos import geracao
from .formatos import Cores, Correcao, Direcoes, Enviada, Linha, Movimento, Nome, NovoPersonagem, Rastro

rotas = APIRouter()
RAIZ = "/api/p/{proj}/personagens"


@rotas.get("/api/personagens")
def opcoes():
    c = personagens.CFG
    return {"tentativas_padrao": c["tentativas_padrao"], "tamanhos": c["tamanhos"], "movimentos": list(personagens.MOVIMENTOS.values()),
            "corpos": [{"id": x["id"], "nome": x["nome"], "px": x.get("px", c["px_padrao"])} for x in c["corpos"]],
            "direcoes": [{"id": x["id"], "nome": x["nome"], "espelho": x.get("espelho")} for x in c["direcoes"]],
            "exemplos": c["exemplos"], "para_vestir": IDEIAS["para_vestir"], "video_pronto": geracao.video_pronto()}


@rotas.get(RAIZ)
def listar(proj: str):
    return personagens.listar(proj)


@rotas.post(RAIZ)
def criar(proj: str, p: NovoPersonagem):
    geracao.pedir_personagem(proj, p.texto, p.corpo, p.px, p.quantas, p.temas, p.estilos, p.imagem, p.intensidade,
                             p.vistas, p.como)
    return {"ok": True}


@rotas.post("/api/folha")
def ler_folha(p: Enviada):
    return [{"vista": vista, "imagem": "data:image/png;base64," + base64.b64encode(em_png(im)).decode()}
            for im, vista in geracao.ler_folha(p.imagem)]


@rotas.get(RAIZ + "/{ident}/{arquivo}.png")
def imagem(proj: str, ident: str, arquivo: str):
    return FileResponse(personagens.arquivo(proj, ident, arquivo))


@rotas.post(RAIZ + "/{ident}/direcoes")
def desenhar_direcoes(proj: str, ident: str, p: Direcoes):
    geracao.pedir_direcoes(proj, ident, p.direcoes)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/correcao")
def corrigir(proj: str, ident: str, p: Correcao):
    geracao.pedir_correcao(proj, ident, p.direcao, p.marca, p.texto)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/correcao/desfazer")
def desfazer_correcao(proj: str, ident: str):
    personagens.desfazer_correcao(proj, ident)
    return {"ok": True}


@rotas.get(RAIZ + "/{ident}/ideias")
def ideias(proj: str, ident: str):
    return personagens.ideias(proj, ident)


@rotas.post(RAIZ + "/{ident}/linha")
def criar_linha(proj: str, ident: str, p: Linha):
    geracao.pedir_linha(proj, ident, p.textos, p.comum, p.quantas)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/cores")
def mudar_cores(proj: str, ident: str, p: Cores):
    return personagens.mudar_cores(proj, ident, p.intensidade)


@rotas.post(RAIZ + "/{ident}/movimento")
def animar(proj: str, ident: str, p: Movimento):
    geracao.pedir_movimento(proj, ident, p.movimento, p.direcoes, p.texto)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/rastro")
def mudar_rastro(proj: str, ident: str, p: Rastro):
    personagens.mudar_rastro(proj, ident, p.movimento, p.ligado)
    return {"ok": True}


@rotas.post(RAIZ + "/{ident}/salvar")
def salvar(proj: str, ident: str, p: Nome):
    return personagens.salvar(proj, ident, p.nome)


@rotas.post(RAIZ + "/{ident}/descartar")
def descartar(proj: str, ident: str, voltar: bool = False):
    personagens.descartar(proj, ident, voltar)
    return {"ok": True}
