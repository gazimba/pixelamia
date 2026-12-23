"""Testes sem placa de vídeo. Rode com: python -m pytest"""
import json
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import instalar
import motor_falso
from gerador import animar, bonecos, ciclo, personagens, projetos, servidor, temas
from gerador.ciclo import para_pixels, sprites_do_filme
from gerador.motor import montar_filme, montar_grafo
from gerador.reduzir import reduzir, reduzir_serie


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    monkeypatch.setattr(servidor.motor, "vivo", lambda: True)
    monkeypatch.setattr(servidor.motor, "enviar", lambda im, nome="": "ref.png")
    monkeypatch.setattr(servidor.motor, "gerar", lambda pedido, semente, refs=(): _png(motor_falso.desenho(semente)))
    monkeypatch.setattr(servidor.motor, "filmar", lambda *a, **k: [_png(motor_falso.andando(n)) for n in range(49)])
    monkeypatch.setattr(servidor, "pasta_do_motor", lambda: tmp_path / "motor")
    for m in personagens.modelos_do_filme():
        (tmp_path / "motor" / "models" / m).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "motor" / "models" / m).touch()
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
    assert ((np.abs(a[..., :3].astype(int) - (10, 20, 30)).max(-1) < 25) & (a[..., 3] > 0)).any()  # a borda puxa de leve para a cor de dentro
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


def _parado(px=80):
    im = motor_falso.andando(0).resize((px, px), Image.NEAREST).convert("RGBA")
    a = np.array(im)
    a[(a[..., :3] == 255).all(-1)] = 0
    return Image.fromarray(a)


def test_filme_vira_ciclo_fechado():
    qs = [motor_falso.andando(n) for n in range(49)]
    s = sprites_do_filme(qs, _parado(), 8)
    assert len(s) == 8 and {q.size for q in s} == {(80, 80)}
    a = [np.asarray(q).astype(int) for q in s]
    passo = [np.abs(a[i] - a[(i + 1) % 8]).mean() for i in range(8)]
    assert max(passo) < 2.5 * np.median(passo)  # a emenda não salta mais que os outros quadros
    cores = {tuple(c) for q in a for c in q[q[..., 3] > 0][:, :3]}
    assert cores <= {tuple(c) for c in np.asarray(_parado()).reshape(-1, 4)[:, :3].astype(int)}
    with pytest.raises(ValueError):
        sprites_do_filme([Image.new("RGB", (640, 640), "white")] * 20, _parado())


def test_borda_nao_fica_clara():
    im = Image.new("RGB", (64, 64), "white")
    im.paste((40, 30, 50), (19, 19, 45, 45))  # não cai certinho na grade de 8
    s = para_pixels(im, 8, np.array([[40, 30, 50], [230, 220, 200]]))
    assert (s[s[..., 3] > 0][:, :3] == (40, 30, 50)).all() and s[..., 3].any()


def test_branco_do_personagem_troca_o_fundo():
    im = Image.new("RGBA", (40, 40))
    im.paste((250, 250, 250, 255), (10, 10, 30, 30))
    assert personagens.fundo_do_filme(im)["cor"] != [255, 255, 255]
    assert personagens.fundo_do_filme(_parado())["cor"] == [255, 255, 255]


@pytest.mark.parametrize("px", [32, 48, 64, 96, 128])
def test_tela_divide_o_video(px):
    n = personagens.tela_de(px)
    assert n >= px * 1.25 and personagens.CFG["filme"]["lado"] % n == 0


def test_grafo_do_filme():
    for volta in (False, True):
        g = montar_filme(personagens.CFG["filme"], "x", 1, "a.png", volta)
        assert ("end_image" in g["cena"]["inputs"]) == volta
        assert {v[0] for no in g.values() for v in no["inputs"].values() if isinstance(v, list)} <= set(g)
    assert {m for m, _ in instalar.MODELOS_PERSONAGENS} == set(personagens.modelos_do_filme())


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
    api.post(f"{b}/{i}/movimento", json={"movimento": "andar", "direcoes": ["baixo", "esquerda", "cima"]})
    api.post(f"{b}/{i}/movimento", json={"movimento": "Dançar", "texto": "dances", "direcoes": ["baixo"]})
    esperar(api)
    f = personagens.ler(p, i)
    assert f["movimentos"]["andar"]["direcoes"] == ["baixo", "esquerda", "direita", "cima"]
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


def test_dicionario():
    from gerador.dicionario import traduzir
    assert traduzir("Baú de madeira, com BAU velho") == "treasure chest with a curved lid de madeira, com treasure chest with a curved lid velho"
    assert traduzir("poste de luz e postes") == "street lamp post e postes"
    assert traduzir("lampia\u0303o") == "old oil lantern"


def test_pedidos_de_personagem_sem_lacunas():
    for corpo in personagens.CORPOS:
        ficha = {"texto": "raposa {vista}", "corpo": corpo}
        for d in personagens.DESENHADAS:
            for t in (personagens.pedido_de_desenho(ficha, d, "x game prop", True), personagens.pedido_de_desenho(ficha, d, "x"),
                      personagens.pedido_de_filme(ficha, d, "walks", personagens.CFG["fundos_do_filme"][0])):
                assert t.count("{") == t.count("{vista}") <= 1 and "game prop" not in t


def test_acao_corta_a_parte_parada():
    qs = [motor_falso.andando(0)] * 20 + [motor_falso.andando(n) for n in range(12)] + [motor_falso.andando(0)] * 17
    s = sprites_do_filme(qs, _parado(), 8, repete=False)
    assert len({q.tobytes() for q in s}) >= 6


def test_borda_do_fogo_fica_vermelha_e_a_do_corpo_escura():
    im = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(im).rectangle((60, 60, 199, 340), fill=(70, 70, 80))
    ImageDraw.Draw(im).rectangle((200, 60, 340, 340), fill=(255, 160, 30))
    a = np.asarray(reduzir(im, 32, 32, (46, 34, 47))).astype(int)
    y, x = np.nonzero(a[..., 3])
    m = (y.min() + y.max()) // 2
    corpo, fogo = a[m, x.min(), :3], a[m, x.max(), :3]
    assert corpo.max() < 70 and fogo[0] > 120 and fogo[0] > fogo[1] * 2


def test_ciclo_nao_poe_ponto_claro_na_borda():
    p = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(p)
    d.rectangle((4, 4, 11, 13), fill=(46, 34, 47, 255))
    d.rectangle((5, 5, 10, 12), fill=(90, 80, 100, 255))
    d.point((7, 7), fill=(250, 240, 230, 255))
    q = Image.new("RGB", p.size, (120, 200, 120))
    q.paste(p, (0, 0), p)
    q.putpixel((4, 9), (250, 240, 230))  # o vídeo clareou um ponto do contorno
    q = q.resize((128, 128), Image.NEAREST)
    s = ciclo.para_pixels(q, 8, ciclo.cores_de(p), da_borda=ciclo._cores_da_borda(p))
    assert tuple(s[9, 4]) == (46, 34, 47, 255) and tuple(s[7, 7, :3]) == (250, 240, 230)


def test_ciclo_tapa_cisco_claro_que_o_desenho_nao_tem():
    base = np.zeros((20, 20, 4), np.uint8)
    base[3:18, 3:18] = (60, 50, 70, 255)
    base[5, 5] = (250, 250, 250, 255)  # brilho do olho, que é do desenho
    s = base.copy()
    s[14:16, 12] = (250, 250, 250, 255)
    limpo = ciclo.tapar_ciscos(s, base)
    assert (limpo == base).all()


def test_temas_misturam_com_um_principal():
    um, dois = temas.frase(["medieval"], "objeto"), temas.frase(["medieval", "futurista"], "objeto")
    assert "medieval" in um and "futuristic" not in um
    assert dois.index("medieval") < dois.index("futuristic") and temas.frase([], "objeto") == ""
    assert temas.validos(["medieval", "futurista"]) and not temas.validos(["medieval", "medieval"]) and not temas.validos(["x"])


def test_outro_estilo_troca_traco_e_cores_sem_mudar_o_projeto():
    j = {"estilo": "a", "contorno": "#000000", "cores": 99, "angulo": "lado"}
    outro = projetos.com_estilo(j, "retro-8-bits")
    assert outro["cores"] == 8 and outro["angulo"] == "lado" and j["cores"] == 99 and projetos.com_estilo(j, None) is j


def test_gera_em_varios_estilos_com_temas(api):
    b = f"/api/p/{api.post('/api/projetos', json={'nome': 'Estilos', 'estilo': 'fofo'}).json()['id']}"
    pedido = {"texto": "banco", "px": 48, "quantas": 1, "temas": ["medieval", "futurista"], "estilos": ["sombrio", "retro-8-bits"]}
    assert api.post(b + "/gerar", json=pedido).status_code == 200
    esperar(api)
    itens = api.get(b + "/galeria").json()
    assert {i["estilo"] for i in itens} == {"sombrio", "retro-8-bits"} and all("futuristic" in i["pedido"] for i in itens)
    assert api.post(b + "/gerar", json=pedido | {"estilos": ["nada"]}).status_code == 400
    assert api.post(b + "/gerar", json=pedido | {"temas": ["medieval", "atual", "mistico"]}).status_code == 400
