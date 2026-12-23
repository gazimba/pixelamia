"""Projetos, seus ajustes e o personagem que serve para comparar tamanhos."""
import os

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse

from ..erros import ErroDePedido
from ..imagem.basico import abrir_enviada, boneco_neutro, em_png
from ..modelos import projetos
from .formatos import Ajustes, Enviada, NovoProjeto

rotas = APIRouter()


@rotas.get("/api/projetos")
def listar():
    return projetos.listar()


@rotas.post("/api/projetos")
def criar(p: NovoProjeto):
    return projetos.criar(p.nome.strip() or "Projeto", p.estilo)


@rotas.post("/api/p/{proj}/ajustes")
def ajustar(proj: str, p: Ajustes):
    return projetos.mudar(proj, p.model_dump())


@rotas.get("/api/p/{proj}/personagem.png")
def personagem_de_comparacao(proj: str):
    p = projetos.pasta(proj) / "personagem.png"
    return FileResponse(p) if p.exists() else Response(em_png(boneco_neutro()), media_type="image/png")


@rotas.post("/api/p/{proj}/personagem")
def trocar_personagem_de_comparacao(proj: str, p: Enviada):
    destino = projetos.pasta(proj) / "personagem.png"
    if p.imagem is None:
        destino.unlink(missing_ok=True)
        return {"ok": True}
    im = abrir_enviada(p.imagem)
    if max(im.size) > 256:
        raise ErroDePedido("Use o personagem no tamanho real do jogo, com até 256 px.")
    im.crop(im.getbbox() or (0, 0, *im.size)).save(destino)
    return {"ok": True}


@rotas.post("/api/p/{proj}/abrir-pasta")
def abrir_pasta_dos_salvos(proj: str):
    s = projetos.pasta_dos_salvos(proj)
    if os.name == "nt":
        os.startfile(s)
    return {"pasta": str(s)}
