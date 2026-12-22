"""Tela local do Gerador Pixel. Atende só este computador (127.0.0.1)."""
import base64
import binascii
import io
import json
import os
import queue
import random
import re
import sys
import threading
import time
import webbrowser
from pathlib import Path

import requests
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image, ImageColor, ImageDraw
from pydantic import BaseModel, Field

from . import animar as luz
from . import projetos
from .motor import ErroMotor, Motor
from .reduzir import reduzir

AQUI = Path(__file__).resolve().parent
CONFIG = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
MOLDES = {m["id"]: m for m in json.loads((AQUI / "moldes.json").read_text(encoding="utf-8"))}
ANGULOS = {a["id"]: a for a in CONFIG["angulos"]}
ANIM = CONFIG["animacao"]
CINZAS = {"escuro": (110, 110, 116), "medio": (150, 150, 156), "claro": (190, 190, 196)}
ID = re.compile(r"^\d{13}-\d{1,3}$")

motor = Motor(CONFIG["motor"])
fila: "queue.Queue[dict]" = queue.Queue()
trava = threading.Lock()
estado = {"motor": "desligado", "trabalho": None, "erro": None, "cancelar": False}


# ---------- imagens ----------
def desenhar_molde(molde):
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    traco = dict(outline=(46, 34, 47), width=10)
    for tipo, tom, pontos in molde["formas"]:
        cor = CINZAS[tom]
        if tipo == "poligono":
            d.polygon([tuple(p) for p in pontos], fill=cor, **traco)
        elif tipo == "oval":
            d.ellipse(pontos, fill=cor, **traco)
        elif tipo == "redonda":
            d.rounded_rectangle(pontos, 60, fill=cor, **traco)
        else:
            d.rectangle(pontos, fill=cor, **traco)
    return im


def boneco():
    """Silhueta neutra de 64 px, para comparar tamanhos quando o projeto não tem personagem."""
    im = Image.new("RGBA", (28, 64))
    d = ImageDraw.Draw(im)
    linha, corpo, claro = (46, 40, 56), (128, 122, 146), (164, 158, 182)
    d.rounded_rectangle((3, 22, 24, 46), 4, fill=corpo, outline=linha)
    d.rectangle((7, 44, 12, 62), fill=corpo, outline=linha)
    d.rectangle((15, 44, 20, 62), fill=corpo, outline=linha)
    d.ellipse((4, 1, 23, 22), fill=claro, outline=linha)
    return im


def abrir_enviada(dado):
    try:
        im = Image.open(io.BytesIO(base64.b64decode(dado.split(",", 1)[-1], validate=True)))
        if im.width * im.height > 40_000_000:
            raise ValueError
        return im.convert("RGBA")
    except (ValueError, OSError, binascii.Error, Image.DecompressionBombError):
        raise HTTPException(400, "Não consegui abrir essa imagem. Use PNG, JPG ou WEBP.")


def centralizar(im):
    """Imagem enviada, em fundo branco de 1024, do jeito que o motor espera."""
    k = 900 / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.NEAREST if k > 3 else Image.LANCZOS)
    fundo = Image.new("RGBA", (1024, 1024), "white")
    fundo.alpha_composite(im, ((1024 - im.width) // 2, (1024 - im.height) // 2))
    return fundo.convert("RGB")


def encolher(bruta, px, projeto):
    contorno = ImageColor.getrgb(projeto["contorno"]) if projeto["contorno"] else None
    return reduzir(bruta, px, projeto["cores"], contorno)


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return Response(b.getvalue(), media_type="image/png")


# ---------- projetos e galeria ----------
def pasta(proj):
    try:
        return projetos.pasta(proj)
    except KeyError:
        raise HTTPException(404, "Esse projeto não existe.")


def galeria_de(proj):
    g = pasta(proj) / "galeria"
    g.mkdir(exist_ok=True)
    return g


def ler(proj, ident):
    p = galeria_de(proj) / f"{ident}.json"
    if not ID.match(ident) or not p.exists():
        raise HTTPException(404, "Essa imagem não existe mais.")
    return projetos.ler_json(p)


def gravar(proj, meta):
    projetos.gravar_json(galeria_de(proj) / f"{meta['id']}.json", meta)


# ---------- trabalho em segundo plano ----------
def gerar_uma(t, n):
    semente = random.randrange(2**31)
    if t["referencia"] is not None and "enviada" not in t:
        t["enviada"] = [motor.enviar(t["referencia"])]
    dado = motor.gerar(t["pedido"], semente, t.get("enviada", ()))
    projeto, g = projetos.ler(t["projeto"]), galeria_de(t["projeto"])
    ident = f"{t['id']}-{n}"
    (g / f"{ident}-bruto.png").write_bytes(dado)
    im = encolher(Image.open(io.BytesIO(dado)), t["px"], projeto)
    im.save(g / f"{ident}.png")
    gravar(t["projeto"], {
        "id": ident, "texto": t["texto"], "px": t["px"], "largura": im.width, "altura": im.height, "molde": t["molde"],
        "origem": t["origem"], "semente": semente, "pedido": t["pedido"], "criado": time.time(), "salvo": None, "animacao": None})


def trabalhar():
    while True:
        t = fila.get()
        estado.update(erro=None, cancelar=False, trabalho={
            "projeto": t["projeto"], "texto": t["texto"], "feitas": 0, "total": t["quantas"], "inicio": time.time()})
        try:
            estado["motor"] = "ligado" if motor.vivo() else "ligando"
            motor.ligar()
            estado["motor"] = "ligado"
            for n in range(t["quantas"]):
                if estado["cancelar"]:
                    break
                gerar_uma(t, n + 1)
                estado["trabalho"]["feitas"] = n + 1
        except (ErroMotor, ValueError) as e:
            estado["erro"] = str(e)
        except Exception as e:  # o programa segue de pé e mostra o motivo
            print("ERRO", type(e).__name__, e, flush=True)
            estado["erro"] = ("Algo deu errado: " + str(e)[:200] if motor.vivo() else
                              "O motor de imagem caiu no meio da geração. Clique em Gerar para tentar de novo.")
        finally:
            if not motor.vivo():
                motor.desligar()
                estado["motor"] = "desligado"
            estado["trabalho"] = None
            fila.task_done()


def enfileirar(**t):
    with trava:
        time.sleep(0.002)  # garante número único
        fila.put({"id": str(int(time.time() * 1000)), **t})
    return {"ok": True}


# ---------- rotas ----------
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def so_daqui(req: Request, seguir):
    """Recusa pedidos vindos de outros sites abertos no navegador."""
    casa = {f"127.0.0.1:{CONFIG['porta']}", f"localhost:{CONFIG['porta']}"}
    origem = req.headers.get("origin")
    if req.headers.get("host") not in casa or (origem and origem.split("//")[-1] not in casa):
        return JSONResponse({"detail": "Acesso recusado."}, 403)
    r = await seguir(req)
    r.headers["Cache-Control"] = "no-store"
    return r


COR = r"^#[0-9a-fA-F]{6}$"
Texto = Field(min_length=2, max_length=600)
Quantas = Field(ge=1, le=CONFIG["tentativas_max"])


class NovoProjeto(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    estilo: str


class Toque(BaseModel):
    nome: str = Field(min_length=1, max_length=40)
    texto: str = Field(min_length=1, max_length=200)


class Ajustes(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=60)
    estilo: str | None = Field(None, min_length=2, max_length=1500)
    angulo: str | None = None
    contorno: str | None = Field(None, pattern=r"^(#[0-9a-fA-F]{6})?$")
    cores: int | None = Field(None, ge=4, le=128)
    fundo: str | None = Field(None, pattern=COR)
    toques: list[Toque] | None = Field(None, max_length=40)


class Pedido(BaseModel):
    texto: str = Texto
    px: int = Field(ge=8, le=256)
    quantas: int = Quantas
    molde: str = "livre"
    toques: list[int] = []
    imagem: str | None = Field(None, max_length=30_000_000)


class Mudanca(BaseModel):
    texto: str = Texto
    quantas: int = Quantas


class Tamanho(BaseModel):
    px: int = Field(ge=8, le=256)


class Nome(BaseModel):
    nome: str = Field(min_length=1, max_length=60)


class Enviada(BaseModel):
    imagem: str | None = Field(None, max_length=30_000_000)


class Animacao(BaseModel):
    efeito: str
    velocidade: str
    forca: str
    halo: bool = True
    pontos: list[tuple[int, int]] = Field([], max_length=60)


@app.get("/")
def pagina():
    return FileResponse(AQUI / "web" / "index.html")


@app.get("/api/config")
def config():
    return {
        "tentativas_padrao": CONFIG["tentativas_padrao"], "tentativas_max": CONFIG["tentativas_max"],
        "angulos": [{k: a[k] for k in ("id", "nome", "moldes")} for a in CONFIG["angulos"]],
        "moldes": [{"id": m["id"], "nome": m["nome"]} for m in MOLDES.values()],
        "estilos": [{k: e[k] for k in ("id", "nome", "descricao")} for e in projetos.estilos()],
        "animacao": {k: ANIM[k] for k in ("efeitos", "velocidades", "forcas")}}


@app.get("/api/molde/{ident}.png")
def molde(ident: str):
    if ident not in MOLDES:
        raise HTTPException(404)
    return png(desenhar_molde(MOLDES[ident]).resize((128, 128), Image.LANCZOS))


@app.get("/api/estado")
def ver_estado():
    return {"motor": estado["motor"], "trabalho": estado["trabalho"], "erro": estado["erro"],
            "cancelando": estado["cancelar"], "na_fila": fila.qsize()}


@app.post("/api/cancelar")
def cancelar():
    estado["cancelar"] = True
    while True:
        try:
            fila.get_nowait()
            fila.task_done()
        except queue.Empty:
            return {"ok": True}


@app.post("/api/desligar")
def desligar():
    if estado["trabalho"] or fila.qsize():
        raise HTTPException(409, "Espere a geração terminar ou cancele antes de desligar.")
    motor.desligar()
    estado["motor"] = "ligado" if motor.vivo() else "desligado"
    return {"motor": estado["motor"]}


@app.get("/api/projetos")
def ver_projetos():
    return projetos.listar()


@app.post("/api/projetos")
def novo_projeto(p: NovoProjeto):
    try:
        return projetos.criar(p.nome.strip() or "Projeto", p.estilo)
    except KeyError:
        raise HTTPException(400, "Esse estilo não existe.")


@app.post("/api/p/{proj}/ajustes")
def ajustar(proj: str, a: Ajustes):
    pasta(proj)
    if a.angulo is not None and a.angulo not in ANGULOS:
        raise HTTPException(400, "Esse ângulo não existe.")
    return projetos.mudar(proj, a.model_dump())


@app.get("/api/p/{proj}/personagem.png")
def personagem(proj: str):
    p = pasta(proj) / "personagem.png"
    return FileResponse(p) if p.exists() else png(boneco())


@app.post("/api/p/{proj}/personagem")
def trocar_personagem(proj: str, e: Enviada):
    p = pasta(proj) / "personagem.png"
    if e.imagem is None:
        p.unlink(missing_ok=True)
    else:
        im = abrir_enviada(e.imagem)
        if max(im.size) > 256:
            raise HTTPException(400, "Use o personagem no tamanho real do jogo, com até 256 px.")
        im.crop(im.getbbox() or (0, 0, *im.size)).save(p)
    return {"ok": True}


@app.get("/api/p/{proj}/galeria")
def galeria(proj: str):
    itens = []
    for p in galeria_de(proj).glob("*.json"):
        try:
            m = projetos.ler_json(p)
        except (OSError, ValueError):
            continue
        if not m.get("descartado"):
            itens.append(m)
    return sorted(itens, key=lambda m: m["criado"], reverse=True)


@app.get("/api/p/{proj}/imagem/{ident}.png")
def imagem(proj: str, ident: str, tipo: str = ""):
    ler(proj, ident)
    fim = {"": "", "grande": "-bruto", "folha": "-folha"}.get(tipo)
    p = galeria_de(proj) / f"{ident}{fim}.png"
    if fim is None or not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


@app.post("/api/p/{proj}/gerar")
def gerar(proj: str, p: Pedido):
    pasta(proj)
    j = projetos.ler(proj)
    angulo = ANGULOS[j["angulo"]]
    if p.molde not in MOLDES or any(not 0 <= t < len(j["toques"]) for t in p.toques):
        raise HTTPException(400, "Opção desconhecida.")
    texto = ", ".join([p.texto.strip()] + [j["toques"][t]["texto"] for t in p.toques])
    ref, tipo = None, "texto"
    if p.imagem:
        ref, tipo = centralizar(abrir_enviada(p.imagem)), "imagem"
    elif MOLDES[p.molde]["formas"] and angulo["moldes"]:
        ref, tipo = desenhar_molde(MOLDES[p.molde]), "molde"
    estilo = ", ".join([j["estilo"], angulo["texto"], CONFIG["acabamento"]])
    pedido = CONFIG["pedidos"][tipo].replace("{estilo}", estilo).replace("{texto}", texto)
    return enfileirar(projeto=proj, texto=p.texto.strip(), pedido=pedido, px=p.px, quantas=p.quantas, referencia=ref,
                      molde="imagem" if p.imagem else p.molde, origem=None)


@app.post("/api/p/{proj}/mudar/{ident}")
def mudar(proj: str, ident: str, p: Mudanca):
    m = ler(proj, ident)
    with Image.open(galeria_de(proj) / f"{ident}-bruto.png") as im:
        ref = im.convert("RGB")
    return enfileirar(projeto=proj, texto=p.texto.strip(), pedido=CONFIG["pedidos"]["mudar"].replace("{texto}", p.texto.strip()),
                      px=m["px"], quantas=p.quantas, referencia=ref, molde=m["molde"], origem=ident)


@app.post("/api/p/{proj}/tamanho/{ident}")
def tamanho(proj: str, ident: str, p: Tamanho):
    m, g = ler(proj, ident), galeria_de(proj)
    im = encolher(Image.open(g / f"{ident}-bruto.png"), p.px, projetos.ler(proj))
    im.save(g / f"{ident}.png")
    # os pontos clicados não valem no tamanho novo
    m.update(px=p.px, largura=im.width, altura=im.height, salvo=None, animacao=None)
    gravar(proj, m)
    return m


@app.post("/api/p/{proj}/animar/{ident}")
def animar(proj: str, ident: str, p: Animacao):
    m, g = ler(proj, ident), galeria_de(proj)
    ms = next((v["ms"] for v in ANIM["velocidades"] if v["id"] == p.velocidade), None)
    forca = next((f["valor"] for f in ANIM["forcas"] if f["id"] == p.forca), None)
    if ms is None or forca is None or p.efeito not in {e["id"] for e in ANIM["efeitos"]}:
        raise HTTPException(400, "Opção desconhecida.")
    im = Image.open(g / f"{ident}.png").convert("RGBA")
    area = luz.achar_cores(im, p.pontos) if p.pontos else luz.achar_luz(im)
    halo = ANIM["halo_px"] if p.halo else 0
    try:
        quadros = luz.animar(im, p.efeito, area, ANIM["quadros"], forca, ANIM["degraus"], halo)
    except ValueError as e:
        raise HTTPException(400, str(e))
    luz.folha(quadros).save(g / f"{ident}-folha.png")
    m.update(salvo=None, animacao=p.model_dump() | {
        "quadros": len(quadros), "ms": ms, "folga": halo, "largura": quadros[0].width, "altura": quadros[0].height,
        "versao": int(time.time() * 1000)})
    gravar(proj, m)
    return m


@app.post("/api/p/{proj}/parar/{ident}")
def parar(proj: str, ident: str):
    m = ler(proj, ident)
    m.update(animacao=None, salvo=None)
    gravar(proj, m)
    return m


@app.post("/api/p/{proj}/salvar/{ident}")
def salvar(proj: str, ident: str, p: Nome):
    m, g, s = ler(proj, ident), galeria_de(proj), pasta(proj) / "salvos"
    s.mkdir(exist_ok=True)
    base, n = projetos.apelido(p.nome), 1
    while any(s.glob(f"{base}-v{n}.*")) or any(s.glob(f"{base}-v{n}-*")):
        n += 1
    nome = f"{base}-v{n}"
    (s / f"{nome}.png").write_bytes((g / f"{ident}.png").read_bytes())
    a = m.get("animacao")
    if a:
        tira = Image.open(g / f"{ident}-folha.png").convert("RGBA")
        tira.save(s / f"{nome}-folha.png")
        quadros = [tira.crop((i * a["largura"], 0, (i + 1) * a["largura"], a["altura"])) for i in range(a["quadros"])]
        partes, opcoes = luz.gif(quadros, a["ms"], projetos.ler(proj)["fundo"])
        partes[0].save(s / f"{nome}.gif", **opcoes)
        projetos.gravar_json(s / f"{nome}-folha.json", {
            "imagem": f"{nome}-folha.png", "quadros": a["quadros"], "largura": a["largura"], "altura": a["altura"],
            "ms_por_quadro": a["ms"], "folga_em_volta": a["folga"]})
    m["salvo"] = f"{nome}.png"
    gravar(proj, m)
    return m


@app.post("/api/p/{proj}/descartar/{ident}")
def descartar(proj: str, ident: str, voltar: bool = False):
    m = ler(proj, ident)
    m["descartado"] = not voltar
    gravar(proj, m)
    return {"ok": True}


@app.post("/api/p/{proj}/abrir-pasta")
def abrir_pasta(proj: str):
    s = pasta(proj) / "salvos"
    s.mkdir(exist_ok=True)
    if os.name == "nt":
        os.startfile(s)
    return {"pasta": str(s)}


def main():
    url = f"http://127.0.0.1:{CONFIG['porta']}"
    try:
        if requests.get(url + "/api/estado", timeout=2).ok:
            webbrowser.open(url)  # já estava aberto
            return
    except requests.RequestException:
        pass
    threading.Thread(target=trabalhar, daemon=True).start()
    if "--sem-navegador" not in sys.argv:
        threading.Timer(1.5, webbrowser.open, [url]).start()
    print(f"\n  Gerador Pixel aberto em {url}\n  Feche esta janela para encerrar tudo.\n", flush=True)
    try:
        uvicorn.run(app, host="127.0.0.1", port=CONFIG["porta"], log_level="warning")
    finally:
        motor.desligar()
