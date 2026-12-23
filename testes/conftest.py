"""Programa inteiro com um motor de mentira: os testes rodam sem placa de vídeo. Use: python -m pytest"""
import threading

import motor_falso
import pytest
from apoio import png
from fastapi.testclient import TestClient

from gerador import configuracao, servidor
from gerador.modelos import personagens, projetos
from gerador.servicos import geracao


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    monkeypatch.setattr(geracao.motor, "vivo", lambda: True)
    monkeypatch.setattr(geracao.motor, "enviar", lambda im, nome="": "ref.png")
    monkeypatch.setattr(geracao.motor, "gerar", lambda pedido, semente, refs=(): png(motor_falso.desenho(semente)))
    monkeypatch.setattr(geracao.motor, "filmar", lambda *a, **k: [png(motor_falso.andando(n)) for n in range(49)])
    monkeypatch.setattr(geracao, "pasta_do_motor", lambda: tmp_path / "motor")
    for m in personagens.modelos_do_filme():
        (tmp_path / "motor" / "models" / m).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "motor" / "models" / m).touch()
    if not any(t.name == "fila" for t in threading.enumerate()):
        geracao.fila.iniciar()
    return TestClient(servidor.app, base_url=f"http://127.0.0.1:{configuracao.CONFIG['porta']}")
