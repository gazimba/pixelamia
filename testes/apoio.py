"""Funções que mais de um teste usa."""
import io
import time


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def esperar(api):
    for _ in range(300):
        s = api.get("/api/estado").json()
        if not s["trabalho"] and not s["na_fila"]:
            assert s["erro"] is None
            return
        time.sleep(0.1)
    raise AssertionError("a geração não terminou")
