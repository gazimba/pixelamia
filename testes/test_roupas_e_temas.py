"""Trocar a roupa, acertar o desenho das peças e escolher o quanto o tema pesa no pedido."""
import pytest
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.configuracao import CONFIG, VESTIARIO
from gerador.imagem.pecas import ponta_para_cima, so_o_chapeu
from gerador.modelos import personagens, projetos
from gerador.servicos import geracao
from gerador.textos import temas


def _corpo(gente):
    return next(c["id"] for c in CONFIG["personagens"]["corpos"] if personagens.e_gente({"corpo": c["id"]}) == gente)


def _criar(api, proj, corpo):
    api.post(f"/api/p/{proj}/personagens", json={"texto": "ferreiro de barba, camisa cinza", "corpo": corpo, "px": 64, "quantas": 1})
    esperar(api)
    return api.get(f"/api/p/{proj}/personagens").json()[0]


@pytest.fixture
def proj(api):
    return api.post("/api/projetos", json={"nome": "Jogo", "estilo": projetos.estilos()[0]["id"]}).json()["id"]


def test_roupa_nova_mantem_a_pessoa_e_as_direcoes(api, proj, monkeypatch):
    um = _criar(api, proj, _corpo(gente=True))
    api.post(f"/api/p/{proj}/personagens/{um['id']}/direcoes", json={"direcoes": ["cima"]})
    esperar(api)
    pedidos, gerar = [], geracao.motor.gerar
    monkeypatch.setattr(geracao.motor, "gerar", lambda *a: pedidos.append(a) or gerar(*a))
    api.post(f"/api/p/{proj}/vestiario/roupa", json={"personagens": [um["id"]], "texto": "armadura de aço"})
    esperar(api)
    novo, velho = api.get(f"/api/p/{proj}/personagens").json()
    assert novo["texto"] == "ferreiro de barba, armadura de aço" and novo["linha"] == velho["linha"]
    assert novo["direcoes"] == velho["direcoes"] == ["baixo", "cima"] and novo["px"] == velho["px"]
    assert velho["texto"] == um["texto"]
    assert "steel" in pedidos[0][0]
    costas = pedidos[-1][0]  # pode haver mais de uma tentativa
    assert "back view" in costas and "back plate" in costas  # as costas saem da frente nova, não do desenho antigo


def test_desenha_a_pessoa_segurando_as_pecas_escolhidas(api, proj, monkeypatch):
    um = _criar(api, proj, _corpo(gente=True))
    pecas = []
    for texto, parte in (("espada de aço em pé", "mao"), ("chapéu de couro", "cabeca")):
        api.post(f"/api/p/{proj}/gerar", json={"texto": texto, "px": 48, "quantas": 1})
        esperar(api)
        objeto = next(o for o in api.get(f"/api/p/{proj}/galeria").json() if o["texto"] == texto)
        pecas.append(api.post(f"/api/p/{proj}/vestiario/pecas", json={"objeto": objeto["id"], "parte": parte}).json()["id"])
    pedidos, gerar = [], geracao.motor.gerar
    monkeypatch.setattr(geracao.motor, "gerar", lambda *a: pedidos.append(a) or gerar(*a))
    rota, corpo = f"/api/p/{proj}/vestiario/roupa", {"personagens": [um["id"]], "pecas": pecas}
    assert api.post(rota, json=corpo).status_code == 200
    esperar(api)
    chapeu, espada = pedidos  # primeiro o que ela veste, de mãos vazias; depois a arma
    assert "brim" in chapeu[0] and "hands are empty" in chapeu[0] and "fist closed around" in espada[0]
    assert len(chapeu[2]) == len(espada[2]) == 2 and "Image 2" in espada[0]
    assert api.get(f"/api/p/{proj}/personagens").json()[0]["texto"].endswith("chapéu de couro, espada de aço")
    assert api.post(rota, json={"personagens": [um["id"]]}).status_code == 400
    assert api.post(rota, json=corpo | {"pecas": [pecas[0]] * 2}).status_code == 400


def test_de_lado_vira_de_maos_vazias_e_depois_ganha_as_armas(api, proj, monkeypatch):
    corpo = _corpo(gente=True)
    api.post(f"/api/p/{proj}/personagens", json={"texto": "guerreira ruiva, espada longa, escudo", "corpo": corpo, "px": 64, "quantas": 1})
    esperar(api)
    ident = api.get(f"/api/p/{proj}/personagens").json()[0]["id"]
    monkeypatch.setattr(geracao.vista, "virou", lambda desenho, frente: 1.0)
    pedidos, gerar = [], geracao.motor.gerar
    monkeypatch.setattr(geracao.motor, "gerar", lambda *a: pedidos.append(a[0]) or gerar(*a))
    for _ in range(2):
        api.post(f"/api/p/{proj}/personagens/{ident}/direcoes", json={"direcoes": ["esquerda"]})
        esperar(api)
    sem, virada, armada, *segunda = pedidos
    assert "both hands empty" in sem and "sword" not in virada and "shield on the near forearm" in armada
    assert len(segunda) == 2  # a frente de mãos vazias fica guardada


def test_bicho_nao_troca_de_roupa(api, proj):
    bicho = _criar(api, proj, _corpo(gente=False))
    r = api.post(f"/api/p/{proj}/vestiario/roupa", json={"personagens": [bicho["id"]], "texto": "armadura"})
    assert r.status_code == 400 and "gente" in r.json()["detail"]


def _chapeu(com_cabeca):
    im = Image.new("RGBA", (30, 30))
    d = ImageDraw.Draw(im)
    d.rectangle((10, 0, 19, 8), fill="blue")
    d.rectangle((0, 9, 29, 12), fill="blue")
    if com_cabeca:
        d.rectangle((9, 13, 20, 29), fill="pink")
    return im.crop(im.getbbox())


def test_chapeu_perde_a_cabeca_desenhada_embaixo():
    certo = _chapeu(com_cabeca=False)
    for im in (certo, _chapeu(com_cabeca=True)):
        assert so_o_chapeu(im, **VESTIARIO["so_o_chapeu"]).tobytes() == certo.tobytes()
    capacete = Image.new("RGBA", (20, 20), "gray")
    assert so_o_chapeu(capacete, **VESTIARIO["so_o_chapeu"]).size == (20, 20)


def test_espada_fica_com_a_ponta_para_cima():
    im = Image.new("RGBA", (11, 40))
    d = ImageDraw.Draw(im)
    d.rectangle((4, 0, 6, 39), fill="gray")
    d.rectangle((0, 30, 10, 31), fill="brown")
    assert ponta_para_cima(im) is im
    assert ponta_para_cima(im.rotate(180)).tobytes() == im.tobytes()


def test_tema_nao_troca_o_material_que_a_pessoa_pediu():
    for t in temas.TEMAS:
        assert temas.frase([t], "objeto", "mesa de pedra") != temas.frase([t], "objeto", "mesa") == temas.frase([t], "objeto")
        assert temas.frase([t], "personagem", "maga de roupa simples") != temas.frase([t], "personagem", "maga")
    assert "wood" not in temas.frase(["medieval"], "objeto", "PÃO")
