"""Motor de mentira, para testar sem placa de vídeo: fala como o ComfyUI e devolve desenhos simples.

Uso: python testes/motor_falso.py   (porta 8188)
"""
import io
import json
import math
import random
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import Response
from PIL import Image, ImageDraw

app = FastAPI()
pedidos, pausa = {}, 0.3


def desenho(semente, tamanho=None):
    """`tamanho`: largura e altura de um quadro alto, com o mesmo desenho no meio."""
    s = random.Random(semente)
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    x = s.randint(380, 440)
    d.rectangle((x, 300, 1024 - x, 880), fill=(120, 84, 60), outline=(46, 34, 47), width=14)
    d.rectangle((x - 50, 840, 1074 - x, 930), fill=(130, 126, 140), outline=(46, 34, 47), width=14)
    d.ellipse((x - 20, 120, 1044 - x, 330), fill=(60, 230, 220), outline=(46, 34, 47), width=14)
    d.ellipse((470, 170, 550, 250), fill=(240, 255, 252))
    if not tamanho:
        return im
    sobra = (tamanho[1] - tamanho[0]) // 2
    return im.resize((tamanho[1],) * 2).crop((sobra, 0, sobra + tamanho[0], tamanho[1]))


def andando(fase, lado=640):
    """Quadro de um boneco andando no lugar, com passo de 16 quadros."""
    im = Image.new("RGB", (lado, lado), "white")
    d = ImageDraw.Draw(im)
    v, meio = 60 * math.sin(2 * math.pi * fase / 16), lado // 2
    d.line((meio, 380, meio - v, 580), fill=(60, 40, 90), width=48)
    d.line((meio, 380, meio + v, 580), fill=(120, 84, 60), width=48)
    d.rectangle((meio - 70, 200, meio + 70, 400), fill=(60, 110, 190), outline=(46, 34, 47), width=10)
    d.ellipse((meio - 90, 60, meio + 90, 230), fill=(240, 190, 150), outline=(46, 34, 47), width=10)
    return im


def magia(semente, lado=1024, fase=24):
    """Bola que brilha no fundo preto: cresce até o meio do vídeo e se desfaz."""
    im = Image.new("RGB", (lado, lado))
    d, r = ImageDraw.Draw(im), round(lado * (0.05 + 0.35 * math.sin(math.pi * fase / 48))) + semente % 9
    for parte, cor in ((1, (120, 20, 30)), (0.75, (240, 90, 20)), (0.4, (255, 240, 200))):
        d.ellipse([lado // 2 - r * parte] * 2 + [lado // 2 + r * parte] * 2, fill=cor)
    return im


def e_magia(pedido):
    return "solid black background" in pedido


@app.get("/system_stats")
def vivo():
    return {}


@app.post("/upload/image")
async def enviar(req: Request):
    await req.body()
    return {"name": "referencia.png"}


@app.post("/prompt")
async def pedir(req: Request):
    ident = str(len(pedidos))
    pedidos[ident] = ((await req.json())["prompt"], time.time())
    return {"prompt_id": ident}


@app.get("/history/{ident}")
def historia(ident: str):
    if time.time() - pedidos[ident][1] < pausa:
        return {}
    quantas = 49 if "cena" in pedidos[ident][0] else 1
    return {ident: {"outputs": {"saida": {"images": [{"filename": f"{ident}-{n}"} for n in range(quantas)]}}}}


@app.post("/free")
def liberar():
    return {}


@app.get("/view")
def ver(filename: str):
    ident, n = filename.split("-")
    g = pedidos[ident][0]
    b = io.BytesIO()
    if e_magia(json.dumps(g)):
        im = magia(0, 640, int(n)) if "cena" in g else magia(g["ruido"]["inputs"]["noise_seed"])
    else:
        tela = g.get("tela", {}).get("inputs")
        if "cena" in g:
            im = andando(int(n)).resize((g["cena"]["inputs"]["width"],) * 2, 0)
        else:
            im = desenho(g["ruido"]["inputs"]["noise_seed"], (tela["width"], tela["height"]))
    im.save(b, "PNG")
    return Response(b.getvalue(), media_type="image/png")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8188, log_level="warning")
