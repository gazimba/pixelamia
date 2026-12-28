"""Junta as rotas em um programa que atende só este computador (127.0.0.1)."""
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .configuracao import CONFIG
from .erros import ErroDePedido
from .rotas import biblioteca, cenas, geral, magias, objetos, personagens, projetos, vestiario
from .servicos.geracao import fila, motor

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
for parte in (geral, projetos, objetos, personagens, magias, vestiario, cenas, biblioteca):
    app.include_router(parte.rotas)


@app.exception_handler(ErroDePedido)
async def explicar(_: Request, erro: ErroDePedido):
    return JSONResponse({"detail": str(erro)}, erro.codigo)


@app.middleware("http")
async def so_daqui(req: Request, seguir):
    """Recusa pedidos vindos de outros sites abertos no navegador."""
    casa = {f"127.0.0.1:{CONFIG['porta']}", f"localhost:{CONFIG['porta']}"}
    origem = req.headers.get("origin")
    if req.headers.get("host") not in casa or (origem and origem.split("//")[-1] not in casa):
        return JSONResponse({"detail": "Acesso recusado."}, 403)
    r = await seguir(req)
    # as imagens de personagens, magias, cenas e do vestiário trazem a versão no endereço, então podem ficar guardadas
    com_versao = any(x in req.url.path for x in ("/personagens/", "/magias/", "/cenas/", "/vestiario/")) and "v" in req.query_params
    guardar = com_versao and req.url.path.endswith(".png") and r.status_code == 200
    r.headers["Cache-Control"] = "private, max-age=86400" if guardar else "no-store"
    return r


def atender(escuta, url):
    """Atende na porta já aberta pela tela de abertura, até a janela ser fechada."""
    fila.iniciar()
    print(f"\n  Pixelamia aberta em {url}\n  Feche esta janela para encerrar tudo.\n", flush=True)
    try:
        uvicorn.Server(uvicorn.Config(app, log_level="warning")).run(sockets=[escuta])
    except KeyboardInterrupt:
        pass
    finally:
        motor.desligar()
