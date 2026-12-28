"""Mostra a tela de abertura no navegador enquanto o resto do programa carrega. Usa só a biblioteca padrão, para aparecer logo."""
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .configuracao import AQUI

WEB = AQUI / "web"
TIPOS = {".css": "text/css", ".png": "image/png", ".ico": "image/x-icon"}


def escutar(porta):
    """Reserva a porta do programa. Dá erro se ela já estiver em uso."""
    # sem dizer que é TCP, o servidor não liga o envio imediato e cada resposta atrasa uns 40 ms
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    try:
        # no Windows, reaproveitar endereço deixaria dois programas na mesma porta
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if os.name == "nt" else socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", porta))
        s.listen(128)
    except OSError:
        s.close()
        raise
    return s


class TelaDeAbertura:
    """Atende a porta só enquanto o programa carrega. Depois a mesma porta passa para ele, sem o navegador ficar sem resposta."""

    def __init__(self, escuta):
        self.etapa = "Abrindo a Pixelamia…"
        self._servidor = ThreadingHTTPServer(escuta.getsockname(), _Atendente, bind_and_activate=False)
        self._servidor.socket.close()
        self._servidor.socket, self._servidor.tela = escuta, self

    def __enter__(self):
        threading.Thread(target=self._servidor.serve_forever, args=(0.05,), daemon=True, name="abertura").start()
        return self

    def __exit__(self, *_):
        self._servidor.shutdown()  # para de atender, mas deixa a porta aberta


class _Atendente(BaseHTTPRequestHandler):
    def do_GET(self):
        caminho = self.path.split("?")[0]
        arquivo = WEB / caminho.rsplit("/", 1)[-1]
        if caminho == "/api/estado":
            self._responder(json.dumps({"motor": "abrindo", "etapa": self.server.tela.etapa}).encode(), "application/json")
        elif caminho.startswith("/api/"):
            self.send_error(503)
        elif caminho.startswith("/web/") and arquivo.suffix in TIPOS and arquivo.is_file():
            self._responder(arquivo.read_bytes(), TIPOS[arquivo.suffix])
        else:
            self._responder((WEB / "abertura.html").read_bytes(), "text/html; charset=utf-8")

    def _responder(self, dado, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dado)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(dado)

    def log_message(self, *_):
        """Sem uma linha na janela para cada pedido."""
