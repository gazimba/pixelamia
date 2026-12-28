"""Caminhos completos pela mesma porta que a tela usa, com motor de mentira."""
import json

import numpy as np
import pytest
from apoio import esperar
from PIL import Image

from gerador.modelos import personagens
from gerador.servicos import geracao


def test_caminho_completo(api, tmp_path):
    p = api.post("/api/projetos", json={"nome": "Meu Jogo é Ótimo", "estilo": "fofo"}).json()
    assert p["id"] == "meu-jogo-e-otimo"
    b = f"/api/p/{p['id']}"
    assert api.post(b + "/ajustes", json={"angulo": "isometrico", "contorno": "", "cores": 12}).json()["contorno"] == ""
    assert api.post(b + "/gerar", json={"texto": "poste", "px": 48, "quantas": 2, "toques": [0], "molde": "poste"}).status_code == 200
    esperar(api)
    itens = api.get(b + "/galeria").json()
    assert len(itens) == 2 and "isometric" in itens[0]["pedido"] and "moss" in itens[0]["pedido"]
    i = itens[0]["id"]
    m = api.post(f"{b}/animar/{i}", json={"efeito": "pulsar", "velocidade": "normal", "forca": "forte"}).json()
    assert m["animacao"]["quadros"] == 8
    for _ in range(2):
        m = api.post(f"{b}/salvar/{i}", json={"nome": "../../Pôste"}).json()
    assert m["salvo"] == "poste-v2.png"
    salvos = tmp_path / p["id"] / "salvos"
    assert {x.name for x in salvos.iterdir()} == {f"poste-v{n}{f}" for n in (1, 2) for f in (".png", "-folha.png", "-folha.json", ".gif")}
    d = json.loads((salvos / "poste-v1-folha.json").read_text(encoding="utf-8"))
    assert Image.open(salvos / "poste-v1-folha.png").size == (d["largura"] * 8, d["altura"])
    assert api.post(f"{b}/aparencia/{i}", json={"px": 32, "intensidade": "opaco"}).json()["animacao"] is None
    api.post(f"{b}/mudar/{i}", json={"texto": "de metal", "quantas": 1})
    esperar(api)
    assert api.get(b + "/galeria").json()[0]["origem"] == i
    api.post(f"{b}/descartar/{i}")
    assert len(api.get(b + "/galeria").json()) == 2


def test_recusas(api):
    assert api.get("/api/projetos", headers={"host": "mau.example"}).status_code == 403
    assert api.post("/api/cancelar", headers={"origin": "http://mau.example"}).status_code == 403
    assert api.get("/api/p/..%2f..%2fx/galeria").status_code == 404
    assert api.get("/api/p/nada/galeria").status_code == 404
    p = api.post("/api/projetos", json={"nome": "x", "estilo": "fofo"}).json()["id"]
    assert api.post(f"/api/p/{p}/ajustes", json={"fundo": "red;x"}).status_code == 422
    assert api.post(f"/api/p/{p}/gerar", json={"texto": "ab", "px": 32, "quantas": 1, "imagem": "lixo"}).status_code == 400


@pytest.mark.parametrize("corpo", ["cabecudo", "livre"])
def test_personagem_completo(api, tmp_path, corpo):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    assert api.post(b, json={"texto": "heroína de capa", "corpo": corpo, "px": 48, "quantas": 2}).status_code == 200
    esperar(api)
    fichas = api.get(b).json()
    assert len(fichas) == 2 and fichas[0]["direcoes"] == ["baixo"]
    i = fichas[0]["id"]
    assert api.post(f"{b}/{i}/movimento", json={"movimento": "andar", "direcoes": ["cima"]}).status_code == 400
    api.post(f"{b}/{i}/direcoes", json={"direcoes": ["esquerda", "direita", "cima"]})
    esperar(api)
    f = personagens.ler(p, i)
    assert f["direcoes"] == ["baixo", "esquerda", "direita", "cima"] and f["versao"] == 3
    assert api.post(f"{b}/{i}/cores", json={"intensidade": "x"}).status_code == 400
    assert api.post(f"{b}/{i}/cores", json={"intensidade": "opaco"}).json()["intensidade"] == "opaco"
    api.post(f"{b}/{i}/movimento", json={"movimento": "andar", "direcoes": ["baixo", "esquerda", "cima"]})
    api.post(f"{b}/{i}/movimento", json={"movimento": "Dançar", "texto": "dances", "direcoes": ["baixo"]})
    esperar(api)
    f = personagens.ler(p, i)
    assert f["movimentos"]["andar"]["direcoes"] == ["baixo", "esquerda", "direita", "cima"]
    assert api.post(f"{b}/{i}/cores", json={"intensidade": "vivo"}).status_code == 409
    assert f["movimentos"]["dancar"]["direcoes"] == ["baixo"]
    assert api.get(f"{b}/{i}/andar-direita.png").status_code == 200 and api.get(f"{b}/{i}/ficha.png").status_code == 404
    e, d = (np.asarray(Image.open(tmp_path / p / "personagens" / i / f"{x}.png")) for x in ("esquerda", "direita"))
    assert (e[:, ::-1] == d).all()
    f = api.post(f"{b}/{i}/salvar", json={"nome": "Heroína"}).json()
    assert f["salvo"] == "heroina-v1"
    s = tmp_path / p / "salvos"
    info = json.loads((s / "heroina-v1.json").read_text(encoding="utf-8"))
    assert set(info["folhas"]) == {"parado", "andar", "dancar"}
    assert Image.open(s / "heroina-v1-andar.png").size == (info["largura"] * 8, info["altura"] * 4)
    assert (s / "heroina-v1-andar.gif").exists()
    api.post(f"{b}/{i}/direcoes", json={"direcoes": ["esquerda"]})
    esperar(api)
    assert personagens.ler(p, i)["movimentos"]["andar"]["direcoes"] == ["baixo", "cima"]


def test_sem_modelo_de_video_avisa(api, tmp_path):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "fofo"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "gato", "corpo": "livre", "px": 32, "quantas": 1})
    esperar(api)
    (tmp_path / "motor" / "models" / personagens.modelos_do_filme()[0]).unlink()
    assert api.get("/api/personagens").json()["video_pronto"] is False
    r = api.post(f"{b}/{api.get(b).json()[0]['id']}/movimento", json={"movimento": "andar", "direcoes": ["baixo"]})
    assert r.status_code == 409 and "Instalar personagens" in r.json()["detail"]


def test_gera_em_varios_estilos_com_temas(api):
    b = f"/api/p/{api.post('/api/projetos', json={'nome': 'Estilos', 'estilo': 'fofo'}).json()['id']}"
    pedido = {"texto": "banco", "px": 48, "quantas": 1, "temas": ["medieval", "futurista"], "estilos": ["sombrio", "retro-8-bits"]}
    assert api.post(b + "/gerar", json=pedido).status_code == 200
    esperar(api)
    itens = api.get(b + "/galeria").json()
    assert {i["estilo"] for i in itens} == {"sombrio", "retro-8-bits"} and all("futuristic" in i["pedido"] for i in itens)
    assert api.post(b + "/gerar", json=pedido | {"estilos": ["nada"]}).status_code == 400
    assert api.post(b + "/gerar", json=pedido | {"temas": ["medieval", "atual", "mistico"]}).status_code == 400


@pytest.mark.parametrize("corpo, retocado", [("aventura", False), ("adulto", False), ("detalhado", False), ("cabecudo", True)])
def test_humanos_detalhados_nao_passam_pelo_retoque(api, monkeypatch, corpo, retocado):
    pedidos, gerar = [], geracao.motor.gerar

    def anotar(pedido, *resto):
        pedidos.append(pedido)
        return gerar(pedido, *resto)

    monkeypatch.setattr(geracao.motor, "gerar", anotar)
    b = f"/api/p/{api.post('/api/projetos', json={'nome': 'Rosto', 'estilo': 'rpg-16-bits'}).json()['id']}/personagens"
    api.post(b, json={"texto": "ferreiro", "corpo": corpo, "px": 64, "quantas": 1})
    esperar(api)
    assert (geracao.RETOQUE["personagem"] in pedidos) is retocado


def test_objeto_nao_passa_pelo_retoque(api, monkeypatch):
    proj = api.post("/api/projetos", json={"nome": "Mercado", "estilo": "rpg-16-bits"}).json()["id"]
    pedidos, gerar = [], geracao.motor.gerar
    monkeypatch.setattr(geracao.motor, "gerar", lambda pedido, *resto: pedidos.append(pedido) or gerar(pedido, *resto))
    api.post(f"/api/p/{proj}/gerar", json={"texto": "pão redondo", "px": 24, "quantas": 1})
    esperar(api)
    assert len(pedidos) == 1 and "loaf of bread round" in pedidos[0]


def test_cada_corpo_e_cada_magia_tem_desenho(api):
    ids = [x["id"] for x in api.get("/api/personagens").json()["corpos"] + api.get("/api/magias").json()["tipos"]]
    for ident in ids:
        r = api.get(f"/web/icone-{ident}.png")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png", ident


@pytest.mark.parametrize("tela", ["/", "/objetos", "/personagens", "/oficina", "/magias", "/vestiario", "/montar", "/biblioteca"])
def test_toda_tela_do_menu_abre(api, tela):
    r = api.get(tela)
    assert r.status_code == 200 and 'id="menu"' in r.text
