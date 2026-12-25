"""Magias: desenhos-chave, fases e o recorte pela claridade."""
import json

import motor_falso
import numpy as np
import pytest
from apoio import esperar, png
from PIL import Image

from gerador.erros import ErroDePedido
from gerador.imagem import brilho
from gerador.imagem.basico import ponta_da_frente
from gerador.modelos import magias
from gerador.servicos import geracao


def test_ajustes_combinam():
    for t in magias.CFG["tipos"]:
        desenhos = {d["id"] for d in t["desenhos"]}
        fases = {f["id"] for f in t["fases"]}
        assert t["principal"] in desenhos and "parada" not in fases and t["gesto"]["segura_ate"] in fases
        for f in t["fases"]:
            assert {f["de"], f["ate"]} <= desenhos and f["quadros"] == sorted(f["quadros"])
            assert not f["repete"] or f["de"] == f["ate"]
    assert all(magias.LADO % t["px"] == 0 for t in magias.CFG["tamanhos"])


def test_pedido_sem_lacuna_e_com_o_texto():
    fogo = {"texto": "bola de fogo", "tipo": "projetil"}
    pedidos = [magias.pedido_de_desenho(fogo, d["id"], ["red"]) for d in magias.TIPOS["projetil"]["desenhos"] if "momento" in d]
    pedidos += [magias.pedido_de_filme(fogo, f["id"]) for f in magias.TIPOS["projetil"]["fases"]]
    assert all("{" not in p and "black background" in p for p in pedidos)
    assert "fireball" in magias.pedido_de_desenho(fogo, "voo") and "fireball" in magias.pedido_de_desenho(fogo, "estouro")
    assert "Colors: red" in magias.pedido_de_desenho(fogo, "estouro", ["red"])
    for errado in (magias.fase, magias.desenho):
        with pytest.raises(ErroDePedido):
            errado(fogo, "nada")


def test_so_o_que_brilha_fica_e_nas_cores_dadas():
    im = motor_falso.magia(0, 640)
    cores = brilho.paleta([im], 128, 8, 40)
    s = np.asarray(brilho.para_sprite(im, 128, cores, 40))
    assert s.shape == (128, 128, 4) and s[64, 64, 3] == 255 and not s[0, 0].any()
    assert {tuple(int(v) for v in c) for c in s[s[..., 3] > 0][:, :3]} <= set(cores)


def test_desenho_fica_no_centro_com_o_tamanho_pedido():
    im = Image.new("RGB", (1024, 1024), (9, 5, 12))
    im.paste((250, 90, 20), (30, 50, 230, 150))
    x0, y0, x1, y1 = brilho.no_centro(im, 640, 0.5, 28).getbbox()
    assert (x0, x1) == (160, 480) and (y0, y1) == (240, 400)
    with pytest.raises(ValueError):
        brilho.no_centro(Image.new("RGB", (64, 64)), 640, 0.5, 28)


def test_cores_do_principal_passam_para_os_outros():
    fogo = motor_falso.magia(0, 640)
    assert brilho.nomes_das_cores(fogo, magias.CFG["nomes_das_cores"], 40) == ["pale yellow", "orange", "crimson"]
    cinza = Image.new("RGB", (640, 640))
    cinza.paste((90, 90, 90), (200, 200, 440, 440))
    r, g, b = brilho.no_tom(cinza, fogo, 40).getpixel((320, 320))
    assert r > 1.5 * g and r > 1.5 * b
    assert brilho.no_tom(cinza, fogo, 40).getpixel((5, 5)) == (0, 0, 0)


def test_faiscas_sao_poucas_e_da_cor_da_magia():
    fogo = motor_falso.magia(0, 640)
    com, sem = (np.asarray(brilho.faiscas(fogo, 640, 5, 40, 3, e, 10, 0.3)) for e in (5, 0))
    assert com[320, 320].any() and 0 < (sem.max(-1) > 0).mean() < 0.01
    assert {tuple(c) for c in sem.reshape(-1, 3)[sem.reshape(-1, 3).any(-1)]} <= {tuple(c) for c in np.asarray(fogo).reshape(-1, 3)}


def test_fase_acaba_quando_a_magia_se_desfaz():
    quadros = [motor_falso.magia(0, 640, n) for n in range(49)]
    fim = brilho.onde_acaba(quadros, 64, 0.3, 40)
    assert 24 < fim < 48 and brilho.onde_acaba(quadros[:20], 64, 0.3, 40) == 19


def _projeto(api):
    return api.post("/api/projetos", json={"nome": "Jogo", "estilo": "fofo"}).json()["id"]


@pytest.mark.parametrize("tipo", magias.TIPOS)
def test_magia_completa(api, tmp_path, tipo):
    p = _projeto(api)
    b, t = f"/api/p/{p}/magias", magias.TIPOS[tipo]
    fases = [f["id"] for f in t["fases"]]
    assert api.post(b, json={"texto": "bola de fogo", "tipo": tipo, "px": 64, "quantas": 2}).status_code == 200
    esperar(api)
    fichas = api.get(b).json()
    assert len(fichas) == 2 and fichas[0]["desenhos"] == [t["principal"]]
    i = fichas[0]["id"]
    assert Image.open(tmp_path / p / "magias" / i / "parada.png").size == (64, 64)
    assert api.post(f"{b}/{i}/fases", json={"fases": fases}).status_code == 200
    esperar(api)
    f = magias.ler(p, i)
    assert set(f["fases"]) == set(fases) and len(f["desenhos"]) == len(t["desenhos"])
    assert api.get(f"{b}/{i}/{fases[0]}.png").status_code == 200 and api.get(f"{b}/{i}/ficha.png").status_code == 404
    salvo = api.post(f"{b}/{i}/salvar", json={"nome": "Fogo"}).json()["salvo"]
    s = tmp_path / p / "salvos"
    info = json.loads((s / f"{salvo}.json").read_text(encoding="utf-8"))
    for x in info["folhas"].values():
        assert Image.open(s / x["imagem"]).size == (64 * x["quadros"], 64)
    assert (s / f"{salvo}.gif").exists()
    # trocar um desenho derruba só as fases que saíam dele, e o principal não troca
    assert api.post(f"{b}/{i}/desenhos", json={"desenhos": [t["principal"]]}).status_code == 400
    api.post(f"{b}/{i}/desenhos", json={"desenhos": ["faisca"]})
    esperar(api)
    assert set(magias.ler(p, i)["fases"]) == set(fases[1:])


def test_recusas_de_magia(api):
    b = f"/api/p/{_projeto(api)}/magias"
    pedido = {"texto": "bola de fogo", "tipo": "projetil", "px": 128, "quantas": 1}
    for errado in ({"tipo": "x"}, {"px": 100}):
        assert api.post(b, json=pedido | errado).status_code == 400
    assert api.post(b + "/nada/fases", json={"fases": ["voar"]}).status_code == 404


def test_cenario_no_lugar_do_fundo_preto_e_refeito(api, monkeypatch):
    saidas = [Image.new("RGB", (1024, 1024), (90, 120, 200)), motor_falso.magia(1)]
    monkeypatch.setattr(geracao.motor, "gerar", lambda *_: png(saidas.pop(0)))
    b = f"/api/p/{_projeto(api)}/magias"
    api.post(b, json={"texto": "bola de fogo", "tipo": "projetil", "px": 128, "quantas": 1})
    esperar(api)
    assert not saidas and len(api.get(b).json()) == 1


def test_quem_lanca_e_quem_ja_conjura_de_lado(api):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "maga com um cajado", "corpo": "detalhado", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(b).json()[0]["id"]
    assert api.get(f"/api/p/{p}/quem-lanca").json() == []
    api.post(f"{b}/{i}/direcoes", json={"direcoes": ["esquerda"]})
    esperar(api)
    api.post(f"{b}/{i}/movimento", json={"movimento": "conjurar", "direcoes": ["esquerda"]})
    esperar(api)
    quem, = api.get(f"/api/p/{p}/quem-lanca").json()
    assert quem["id"] == i and len(quem["tempos"]) == 8 and 0 <= quem["quadro"] < 8
    assert all(0 <= v < quem["tela"] for v in quem["ponta"])
    assert api.get(f"{b}/{i}/{quem['imagem']}.png").status_code == 200


def test_ponta_da_frente_e_o_ponto_mais_a_esquerda():
    im = Image.new("RGBA", (40, 40))
    im.paste((90, 60, 40, 255), (20, 5, 30, 38))
    im.paste((90, 60, 40, 255), (8, 14, 20, 17))
    assert ponta_da_frente(im) == (8, 15)


def test_so_quem_mostra_a_magia_cita_o_nome_dela():
    ficha = {"texto": "lança de gelo", "tipo": "projetil"}
    citam = {f["id"] for f in magias.TIPOS["projetil"]["fases"] if "ice" in magias.pedido_de_filme(ficha, f["id"])}
    assert citam == {"voar"}
    assert "ice" not in magias.pedido_de_desenho(ficha, "carregada", ["cyan"]).split()
