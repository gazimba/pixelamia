"""Vários personagens da mesma linha."""
import random

from apoio import esperar

from gerador.configuracao import CONFIG, IDEIAS
from gerador.modelos import personagens, projetos
from gerador.servicos import geracao
from gerador.textos import temas


def _primeiro(api, **mais):
    proj = api.post("/api/projetos", json={"nome": "Jogo", "estilo": projetos.estilos()[0]["id"]}).json()["id"]
    corpo = next(c["id"] for c in CONFIG["personagens"]["corpos"] if personagens.e_gente({"corpo": c["id"]}))
    pedido = {"texto": "guerreira ruiva", "corpo": corpo, "px": 64, "quantas": 1, "temas": ["medieval"]}
    api.post(f"/api/p/{proj}/personagens", json=pedido | mais)
    esperar(api)
    return proj, api.get(f"/api/p/{proj}/personagens").json()[0]


def test_a_linha_tem_tudo_igual_menos_a_pessoa(api, monkeypatch):
    proj, um = _primeiro(api)
    pedidos, gerar = [], geracao.motor.gerar
    monkeypatch.setattr(geracao.motor, "gerar", lambda pedido, *a: pedidos.append(pedido) or gerar(pedido, *a))
    r = api.post(f"/api/p/{proj}/personagens/{um['id']}/linha", json={"textos": ["mago idoso", " arqueira "], "comum": "detalhes dourados"})
    assert r.json() == {"ok": True}
    esperar(api)
    todos = api.get(f"/api/p/{proj}/personagens").json()
    assert {t["texto"] for t in todos} == {"guerreira ruiva", "mago idoso, detalhes dourados", "arqueira, detalhes dourados"}
    for campo in ("linha", *personagens.IGUAIS_NA_LINHA):
        assert all(t[campo] == um[campo] for t in todos), campo
    assert len(pedidos) >= 2 and any("detalhes dourados" in p and "wizard" in p for p in pedidos)
    # quem nasce de um deles continua na mesma linha
    neto = next(t for t in todos if t["id"] != um["id"])
    api.post(f"/api/p/{proj}/personagens/{neto['id']}/linha", json={"textos": ["monge"]})
    esperar(api)
    assert {t["linha"] for t in api.get(f"/api/p/{proj}/personagens").json()} == {um["id"]}
    assert api.post(f"/api/p/{proj}/personagens/{um['id']}/linha", json={"textos": []}).status_code == 422


def test_ideias_do_tema_sem_repetir(api):
    proj, um = _primeiro(api, texto=IDEIAS["gente"]["medieval"][0])
    for n in range(20):
        ideias = personagens.ideias(proj, um["id"], random.Random(n))
        assert len(set(ideias)) == IDEIAS["por_vez"] and set(ideias) <= set(IDEIAS["gente"]["medieval"][1:])
    assert set(IDEIAS["gente"]) == set(temas.TEMAS)
