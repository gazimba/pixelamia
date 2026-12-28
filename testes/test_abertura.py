"""A tela de abertura atende enquanto o programa carrega e entrega a mesma porta para ele."""
import json
import socket
import urllib.error
import urllib.request

import pytest

from gerador.abertura import TelaDeAbertura, escutar


def _pedir(porta, caminho):
    with urllib.request.urlopen(f"http://127.0.0.1:{porta}{caminho}", timeout=5) as r:
        return r.headers["Content-Type"], r.read()


def test_mostra_a_abertura_e_entrega_a_porta():
    escuta = escutar(0)
    porta = escuta.getsockname()[1]
    assert escuta.proto == socket.IPPROTO_TCP  # sem isso, cada resposta do programa atrasa uns 40 ms
    with escuta:
        with TelaDeAbertura(escuta) as tela:
            tela.etapa = "Preparando as telas…"
            assert json.loads(_pedir(porta, "/api/estado")[1]) == {"motor": "abrindo", "etapa": "Preparando as telas…"}
            assert b'class="abertura"' in _pedir(porta, "/oficina")[1]
            assert _pedir(porta, "/web/pocao.png")[0] == "image/png"
            with pytest.raises(urllib.error.HTTPError):
                _pedir(porta, "/api/projetos")
            with pytest.raises(OSError):
                escutar(porta)
        # quem chega na troca espera na fila, em vez de ver uma página de erro
        with socket.create_connection(("127.0.0.1", porta), timeout=5):
            escuta.settimeout(5)
            escuta.accept()[0].close()


def test_icone_em_todas_as_telas(api):
    r = api.get("/favicon.ico")
    assert r.status_code == 200 and r.content[:4] == b"\0\0\1\0"
