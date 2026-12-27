"""Personagens de mãos livres sobre o boneco 3D, armas só nos golpes, gestos e o estilo que não é pixel art."""
import numpy as np
import pytest
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.configuracao import BONECO_3D
from gerador.erros import ErroDePedido
from gerador.imagem import guias, liso
from gerador.modelos import boneco3d, personagens, projetos
from gerador.servicos import geracao

GUERREIRA = {"texto": "guerreira ruiva com espada e escudo, botas marrons", "corpo": "heroico", "maos_livres": True}


def _criar(api, **mais):
    proj = api.post("/api/projetos", json={"nome": "T", "estilo": "rpg-16-bits"}).json()["id"]
    api.post(f"/api/p/{proj}/personagens", json={"texto": GUERREIRA["texto"], "corpo": "heroico", "px": 160, "quantas": 1} | mais)
    esperar(api)
    return proj, personagens.listar(proj)[0]


@pytest.fixture
def pedidos(api, monkeypatch):
    """Guarda o que foi pedido ao motor, desenhos e vídeos."""
    feitos, gerar, filmar = [], geracao.motor.gerar, geracao.motor.filmar
    monkeypatch.setattr(geracao.motor, "gerar", lambda p, *x, **k: feitos.append(p) or gerar(p, *x, **k))
    monkeypatch.setattr(geracao.motor, "filmar", lambda c, p, *x, **k: feitos.append(p) or filmar(c, p, *x, **k))
    return feitos


def test_ha_um_guia_para_cada_pose_e_direcao():
    nomes = {boneco3d.LIVRE, *(a["guia"] for a in BONECO_3D["armas"]), *(g["guia"] for g in BONECO_3D["gestos"])}
    for nome in nomes:
        for direcao in personagens.DESENHADAS:
            assert guias.abrir(nome, direcao).size == (1024, 1024)


@pytest.mark.parametrize("texto, guia", [
    ("guerreira com espada e escudo", "espada-escudo"), ("cavaleiro com espada longa", "espada-longa"), ("ladino, adaga", "espada"),
    ("bárbaro com machado de guerra", "machado-grande"), ("anão, machado", "machado"), ("guarda com lança", "lanca"),
    ("maga com cajado", "cajado"), ("soldado com metralhadora", "metralhadora"), ("padeiro", None)])
def test_o_golpe_usa_a_arma_do_texto(texto, guia):
    ficha = {"texto": texto, "corpo": "heroico", "maos_livres": True}
    pose = boneco3d.pose(ficha, personagens.escolher_movimento(ficha, "atacar"))
    assert (pose and pose["guia"]) == guia
    assert boneco3d.pose(ficha, personagens.escolher_movimento(ficha, "andar")) is None


def test_fora_do_golpe_o_texto_nao_fala_da_arma():
    assert boneco3d.para_desenhar(GUERREIRA)["texto"] == "guerreira ruiva, botas marrons"
    assert boneco3d.para_mover(GUERREIRA, "atacar") is GUERREIRA
    assert "espada" not in boneco3d.para_mover(GUERREIRA, "andar")["texto"]
    antiga = {k: v for k, v in GUERREIRA.items() if k != "maos_livres"}
    assert boneco3d.para_desenhar(antiga) is antiga and boneco3d.pose(antiga, {"id": "atacar"}) is None


def test_quem_usa_capa_fica_no_boneco_que_a_veste():
    assert boneco3d.usa(GUERREIRA) and not boneco3d.usa(GUERREIRA | {"texto": "rei de capa vermelha"})


def test_direcoes_e_golpe_no_programa(api, pedidos):
    proj, p = _criar(api)
    assert p["maos_livres"]
    api.post(f"/api/p/{proj}/personagens/{p['id']}/direcoes", json={"direcoes": ["esquerda", "cima"]})
    esperar(api)
    assert all("sword" not in x and "espada" not in x and "{" not in x for x in pedidos)
    assert any(x.startswith("Dress the gray mannequin") for x in pedidos)
    pedidos.clear()
    for movimento in ("atacar", "apontar-relogio", "andar"):
        r = api.post(f"/api/p/{proj}/personagens/{p['id']}/movimento", json={"movimento": movimento, "direcoes": ["esquerda"]})
        assert r.status_code == 200
    esperar(api)
    golpe, gesto = [x for x in pedidos if x.startswith("Dress")]
    assert "holds the weapon" in golpe and "smartwatch" in gesto
    feitos = personagens.ler(proj, p["id"])["movimentos"]
    assert set(feitos) == {"atacar", "apontar-relogio", "andar"} and feitos["apontar-relogio"]["direcoes"] == ["esquerda", "direita"]


def test_gesto_so_para_quem_tem_as_maos_livres():
    with pytest.raises(ErroDePedido):
        personagens.escolher_movimento({"texto": "raposa", "corpo": "quatro-patas", "movimentos": {}}, "apontar-relogio")


def test_estilo_moderno_nao_vira_pixel(api, pedidos):
    proj, p = _criar(api, estilos=["moderno"])
    assert p["liso"] and p["px"] == 512 and p["tela"] == 640
    assert not any("16-bit" in x for x in pedidos)
    with Image.open(personagens.arquivo(proj, p["id"], "baixo")) as im:
        assert im.size == (640, 640) and len(np.unique(np.asarray(im)[..., 3])) > 10  # borda macia
    api.post(f"/api/p/{proj}/personagens/{p['id']}/movimento", json={"movimento": "andar", "direcoes": ["baixo"]})
    esperar(api)
    with Image.open(personagens.arquivo(proj, p["id"], "andar-baixo")) as im:
        assert im.size == (640 * 8, 640)
    assert "Pixel art" not in pedidos[-1]
    assert api.post(f"/api/p/{proj}/personagens/{p['id']}/salvar", json={"nome": "Heroi"}).status_code == 200


def test_estilo_moderno_so_em_personagens(api):
    assert api.post("/api/projetos", json={"nome": "T", "estilo": "moderno"}).status_code == 400
    proj = projetos.criar("T", "rpg-16-bits")["id"]
    r = api.post(f"/api/p/{proj}/gerar", json={"texto": "poste", "px": 48, "quantas": 1, "estilos": ["moderno"]})
    assert r.status_code == 400


def test_liso_tira_ciscos_e_nao_deixa_borda_branca():
    im = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((100, 60, 300, 360), fill=(40, 90, 120))
    d.rectangle((20, 20, 23, 23), fill=(40, 40, 40))
    a = np.asarray(liso.encolher(im, 2))
    assert a.shape[:2] == (150, 100) or abs(a.shape[0] - 150) <= 1
    assert a[a[..., 3] > 20][:, :3].max() < 160


def test_a_pose_fica_no_lugar_do_parado(api):
    proj, p = _criar(api)
    bruto = (personagens.pasta(proj, p["id"]) / "baixo-bruto.png").read_bytes()
    parado = Image.open(personagens.arquivo(proj, p["id"], "baixo"))
    assert personagens.no_lugar_do_parado(proj, p["id"], "baixo", bruto).getbbox() == parado.getbbox()
