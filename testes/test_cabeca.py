"""A cabeça maior do adulto em pixel art: só ela cresce, e a marca da correção volta para o lugar certo."""
import numpy as np
import pytest
from apoio import esperar, png
from PIL import Image, ImageDraw

from gerador.imagem import cabeca
from gerador.modelos import personagens
from gerador.servicos import geracao


def _adulto():
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((400, 260, 624, 950), fill=(40, 90, 140))
    d.ellipse((460, 80, 564, 222), fill=(245, 200, 170))
    d.rectangle((490, 215, 534, 262), fill=(245, 200, 170))
    return im


def test_so_a_cabeca_cresce():
    antes, depois = _adulto(), cabeca.aumentar(_adulto(), 1.4, "frente")
    subida = depois.height - antes.height
    pele = [np.nonzero((np.asarray(im) == (245, 200, 170)).all(-1)) for im in (antes, depois)]
    larguras = [np.ptp(x) + 1 for _, x in pele]
    assert larguras[1] == pytest.approx(larguras[0] * 1.4, abs=3) and subida > 50
    assert np.array_equal(np.asarray(antes)[255:], np.asarray(depois)[255 + subida:])


@pytest.mark.parametrize("x, y", [(512, 150), (480, 120), (512, 700), (300, 200)])
def test_a_marca_volta_para_o_desenho_original(x, y):
    im = _adulto()
    ImageDraw.Draw(im).ellipse((x - 8, y - 8, x + 8, y + 8), fill=(255, 0, 255))
    ys, xs = np.nonzero((np.asarray(cabeca.aumentar(im, 1.4, "frente")) == (255, 0, 255)).all(-1))
    de_x, de_y, raio = cabeca.no_original([(xs.mean(), ys.mean(), np.ptp(xs) / 2)], 1.4, "frente")[0]
    assert (de_x, de_y) == pytest.approx((x, y), abs=2) and raio == pytest.approx(8, abs=2)


@pytest.fixture
def adulto(api):
    p = api.post("/api/projetos", json={"nome": "t", "estilo": "rpg-16-bits"}).json()["id"]

    def criar(estilo):
        api.post(f"/api/p/{p}/personagens", json={"texto": "ferreiro", "corpo": "heroico", "px": 160, "quantas": 1, "estilos": [estilo]})
        esperar(api)
        return p, api.get(f"/api/p/{p}/personagens").json()[0]
    return criar


def test_vale_no_pixel_art_e_nao_no_moderno(adulto):
    assert adulto("rpg-16-bits")[1]["cabeca"] > 1 and "cabeca" not in adulto("moderno")[1]


def test_corrigir_o_rosto_muda_so_a_marca(api, adulto, monkeypatch):
    p, ficha = adulto("rpg-16-bits")
    pasta = personagens.pasta(p, ficha["id"])
    antes = np.asarray(Image.open(pasta / "baixo.png").convert("RGBA")).astype(int)
    caixa = Image.open(pasta / "baixo.png").getbbox()
    n = antes.shape[0]
    x, y = (caixa[0] + caixa[2]) / 2 / n, (caixa[1] + 18) / n
    monkeypatch.setattr(geracao.motor, "gerar", lambda *a, **k: png(Image.new("RGB", (512, 512), (0, 255, 0))))
    api.post(f"/api/p/{p}/personagens/{ficha['id']}/correcao", json={"direcao": "baixo", "marca": [[x, y, 0.03]], "texto": "um olho"})
    esperar(api)
    depois = np.asarray(Image.open(pasta / "baixo.png").convert("RGBA")).astype(int)
    ys, xs = np.nonzero(np.abs(depois - antes).max(-1) > 90)
    assert len(ys) and abs(xs.mean() / n - x) < 0.02 and abs(ys.mean() / n - y) < 0.02
