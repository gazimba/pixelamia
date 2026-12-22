"""Testes sem placa de vídeo. Rode com: python -m pytest"""
import json
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import motor_falso
from gerador import animar, bonecos, projetos, servidor
from gerador.motor import montar_grafo
from gerador.reduzir import reduzir, reduzir_serie


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    monkeypatch.setattr(servidor.motor, "vivo", lambda: True)
    monkeypatch.setattr(servidor.motor, "enviar", lambda im, nome="": "ref.png")
    monkeypatch.setattr(servidor.motor, "gerar", lambda pedido, semente, refs=(): _png(motor_falso.desenho(semente)))
    if not any(t.name == "trabalho" for t in threading.enumerate()):
        threading.Thread(target=servidor.trabalhar, daemon=True, name="trabalho").start()
    return TestClient(servidor.app, base_url=f"http://127.0.0.1:{servidor.CONFIG['porta']}")


def _png(im):
    import io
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


def test_reduzir_tamanho_fundo_e_contorno():
    im = reduzir(motor_falso.desenho(1), 64, 16, (10, 20, 30))
    a = np.asarray(im)
    assert max(im.size) == 64
    assert a[0, 0, 3] == 0 and set(np.unique(a[..., 3])) == {0, 255}
    assert ((a[..., :3] == (10, 20, 30)).all(-1) & (a[..., 3] > 0)).any()
    assert len(np.unique(a[a[..., 3] > 0][:, :3], axis=0)) <= 17


def test_reduzir_tira_sombra_e_recusa_vazio():
    im = motor_falso.desenho(1)
    com = im.copy()
    com.paste((224, 224, 225), (640, 900, 900, 960))
    assert abs(reduzir(com, 64).width - reduzir(im, 64).width) <= 1
    with pytest.raises(ValueError):
        reduzir(Image.new("RGB", (256, 256), "white"))


@pytest.mark.parametrize("efeito", ["pulsar", "tremular", "correr", "holograma"])
def test_animar_so_mexe_na_luz(efeito):
    im = reduzir(motor_falso.desenho(1), 64)
    m = animar.achar_luz(im)
    assert m.any() and m.mean() < 0.4
    qs = animar.animar(im, efeito, m, 8, 0.8, 4, 6)
    assert len(qs) == 8 and all(q.size == (im.width + 12, im.height + 12) for q in qs)
    base = np.asarray(im)
    for q in qs:
        miolo = np.asarray(q)[6:-6, 6:-6]
        fixo = ~m & (base[..., 3] > 0)
        assert (miolo[fixo] == base[fixo]).all()
    assert len({q.tobytes() for q in qs}) > 1


def test_animar_por_cor_clicada_e_sem_area():
    im = reduzir(motor_falso.desenho(1), 64)
    meio = (im.width // 2, im.height // 2)
    m = animar.achar_cores(im, [meio])
    assert m[meio[1], meio[0]]
    with pytest.raises(ValueError):
        animar.animar(im, "pulsar", np.zeros_like(m))


def test_grafo_encadeia_referencias():
    cfg = servidor.CONFIG["motor"]
    g = montar_grafo(cfg, "x", 5, ["a.png", "b.png"])
    assert g["guia"]["inputs"]["positive"] == ["sim1", 0]
    assert g["sim1"]["inputs"]["conditioning"] == ["sim0", 0]
    ligados = {v[0] for no in g.values() for v in no["inputs"].values() if isinstance(v, list)}
    assert ligados <= set(g)


def test_estilos_completos():
    assert len(projetos.estilos()) >= 4
    for e in projetos.estilos():
        assert set(projetos.CAMPOS) <= set(e) and e["angulo"] in servidor.ANGULOS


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
    assert api.post(f"{b}/tamanho/{i}", json={"px": 32}).json()["animacao"] is None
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


def test_serie_mantem_tamanho_e_paleta():
    qs = reduzir_serie([motor_falso.desenho(n) for n in (1, 2, 3)], 48, 16)
    assert len({q.size for q in qs}) == 1
    cores = {tuple(c) for q in qs for c in np.asarray(q).reshape(-1, 4) if c[3]}
    assert len(cores) <= 17


@pytest.mark.parametrize("modelo", [bonecos.BIPEDE, bonecos.QUADRUPEDE])
def test_boneco_anda_em_laco(modelo):
    for d in bonecos.DIRECOES:
        qs = [np.asarray(c) for c, _ in bonecos.andar(modelo, d, 4, lado=256, altura_px=180, chao_px=225)]
        assert all((q[0] == 255).all() and (q < 250).any() for q in qs)
        assert not (qs[0] == qs[1]).all()
    fim, comeco = bonecos.pose(modelo, 1.0), bonecos.pose(modelo, 0.0)
    assert all(np.allclose(a[0], b[0]) and np.allclose(a[1], b[1]) for a, b in zip(fim, comeco))


@pytest.mark.parametrize("px", [16, 24, 32, 48, 64, 80])
def test_tamanho_exato(px):
    for n in range(4):
        assert max(reduzir(motor_falso.desenho(n), px).size) == px
        assert max(reduzir(motor_falso.desenho(n).rotate(90), px).size) == px
