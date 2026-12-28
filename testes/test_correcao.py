"""Corrigir só um pedaço: só a marca muda, e dá para voltar."""
import numpy as np
import pytest
from apoio import esperar, png
from PIL import Image

from gerador.imagem import remendo
from gerador.modelos import personagens
from gerador.servicos import geracao
from gerador.servicos.motor import montar_grafo

MARCA = [[0.5, 0.75, 0.05]]


@pytest.fixture
def boneco(api):
    p = api.post("/api/projetos", json={"nome": "t", "estilo": "rpg-16-bits"}).json()["id"]
    api.post(f"/api/p/{p}/personagens", json={"texto": "ferreiro", "corpo": "aventura", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(f"/api/p/{p}/personagens").json()[0]["id"]
    api.post(f"/api/p/{p}/personagens/{i}/direcoes", json={"direcoes": ["esquerda", "cima"]})
    esperar(api)
    return p, i, f"/api/p/{p}/personagens/{i}"


def _pontos(p, i, nome):
    return np.asarray(Image.open(personagens.pasta(p, i) / f"{nome}.png").convert("RGBA")).astype(int)


def _so_verde(pedido, semente, refs=(), tamanho=None, dentro=None):
    return png(Image.new("RGB", tamanho, (0, 255, 0)))


@pytest.mark.parametrize("direcao, base", [("baixo", "baixo"), ("esquerda", "esquerda"), ("direita", "esquerda")])
def test_muda_so_o_que_foi_marcado(api, boneco, monkeypatch, direcao, base):
    p, i, url = boneco
    antes = {n: _pontos(p, i, n) for n in (f"{base}-bruto", f"{base}-pequeno", direcao)}
    costas = _pontos(p, i, "cima")
    monkeypatch.setattr(geracao.motor, "gerar", _so_verde)
    marca = [[0.47, 0.6, 0.04]]
    assert api.post(url + "/correcao", json={"direcao": direcao, "marca": marca, "texto": "um cinto"}).json() == {"ok": True}
    esperar(api)
    for nome, era in antes.items():
        agora = _pontos(p, i, nome)
        mudou = np.abs(agora - era).max(-1) > 90
        assert 0.001 < mudou.mean() < 0.06, nome
    y, x = np.nonzero(mudou)  # na tela, a mudança fica onde a pessoa pintou
    n = agora.shape[0]
    assert abs(x.mean() / n - 0.47) < 0.02 and abs(y.mean() / n - 0.6) < 0.02
    assert np.array_equal(antes[direcao][:20], agora[:20])  # longe da marca, nem a cor muda
    assert np.array_equal(costas, _pontos(p, i, "cima"))


def test_desfaz_com_os_movimentos(api, boneco, monkeypatch):
    p, i, url = boneco
    api.post(url + "/movimento", json={"movimento": "andar", "direcoes": ["baixo"]})
    esperar(api)
    era, ficha = _pontos(p, i, "baixo"), api.get(url.rsplit("/", 1)[0]).json()[0]
    assert not ficha["desfaz"] and ficha["movimentos"]["andar"]["direcoes"] == ["baixo"]
    monkeypatch.setattr(geracao.motor, "gerar", _so_verde)
    api.post(url + "/correcao", json={"direcao": "baixo", "marca": MARCA, "texto": "um cinto"})
    esperar(api)
    ficha = api.get(url.rsplit("/", 1)[0]).json()[0]
    assert ficha["desfaz"] and not ficha["movimentos"]
    assert api.post(url + "/correcao/desfazer").status_code == 200
    de_volta = api.get(url.rsplit("/", 1)[0]).json()[0]
    assert de_volta["movimentos"]["andar"]["direcoes"] == ["baixo"] and de_volta["versao"] > ficha["versao"] and not de_volta["desfaz"]
    assert np.array_equal(era, _pontos(p, i, "baixo")) and (personagens.pasta(p, i) / "andar-baixo.png").exists()
    assert api.post(url + "/correcao/desfazer").status_code == 400


def test_recusa_marca_fora_do_desenho_e_direcao_que_falta(api, boneco):
    _, _, url = boneco
    assert api.post(url + "/correcao", json={"direcao": "baixo", "marca": [], "texto": "um cinto"}).status_code == 422
    assert api.post(url + "/correcao", json={"direcao": "nada", "marca": MARCA, "texto": "um cinto"}).status_code == 400


def test_so_o_corpo_e_tampado():
    desenho = Image.new("RGB", (400, 600), "white")
    desenho.paste((90, 60, 40), (150, 100, 250, 500))
    marca = remendo.pintar_marca(desenho.size, [(250, 300, 40)])
    caixa = remendo.em_volta(marca)
    (tampado, todo), (inteiro, livre) = remendo.preparar(desenho, marca, caixa)
    a = np.asarray(tampado).astype(int)
    assert tampado.size == inteiro.size == livre.size == (512, 512) and todo.size == (336, 512)
    assert tuple(a[256, 220]) == (255, 0, 255) and tuple(a[256, 290]) == (255, 255, 255)


def test_corpo_que_cresce_para_o_lado():
    antes, depois = Image.new("RGBA", (10, 20), "red"), Image.new("RGBA", (14, 20), "blue")
    pronto = remendo.juntar_sprites(antes, depois, [(0, 10, 4)], (-4, 0))
    assert pronto.size == (14, 20) and pronto.getpixel((1, 0))[3] == 0
    assert pronto.getpixel((1, 10)) == (0, 0, 255, 255) and pronto.getpixel((9, 10)) == (255, 0, 0, 255)


def test_margem_que_muda_de_lado_nao_aumenta_o_sprite():
    antes, depois = Image.new("RGBA", (12, 20)), Image.new("RGBA", (12, 20))
    antes.paste("red", (2, 1, 11, 19))
    depois.paste("blue", (1, 1, 10, 19))
    pronto = remendo.juntar_sprites(antes, depois, [(6, 10, 2)], (0, 0))
    assert pronto.size == antes.size and pronto.getbbox() == antes.getbbox()
    assert pronto.getpixel((6, 10)) == (0, 0, 255, 255) and pronto.getpixel((2, 10)) == (255, 0, 0, 255)


def test_motor_prende_o_que_esta_fora():
    cfg = geracao.motor.cfg
    g = montar_grafo(cfg, "x", 1, ["a.png"], (512, 512), ("inteiro.png", "onde.png"))
    assert g["desenho"]["inputs"]["latent_image"] == ["preso", 0] and g["onde"]["inputs"]["image"] == "onde.png"
    assert montar_grafo(cfg, "x", 1)["desenho"]["inputs"]["latent_image"] == ["tela", 0]
