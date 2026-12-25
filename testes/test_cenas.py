"""Montar cena: colocar itens, arrumar, salvar e levar para outro projeto."""
import motor_falso
import pytest
from apoio import png
from PIL import Image

from gerador.erros import AgoraNao, ErroDePedido, NaoExiste
from gerador.imagem.cena import juntar, recortar
from gerador.modelos import biblioteca, cenas, objetos, projetos


@pytest.fixture
def proj(tmp_path, monkeypatch):
    """Um projeto com duas mesas grandes e uma vela pequena."""
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    estilo = projetos.estilos()[0]["id"]
    ident = projetos.criar("Taverna", estilo)["id"]
    projetos.criar("Castelo", estilo)
    bruto = motor_falso.desenho(1)
    for n, (nome, px) in enumerate((("mesa", 64), ("mesa redonda", 48), ("vela", 12)), 1):
        objetos.novo(ident, f"1700000000001-{n}", png(bruto), Image.new("RGBA", (px, px), (200, 60 * n, 40, 255)), texto=nome, px=px)
    return ident


def _item(n):
    return "objetos", f"1700000000001-{n}"


def _peca(p, **novo):
    return {k: p[k] for k in ("imagem", "nome", "x", "y", "espelhada")} | novo


def test_o_mesmo_item_entra_em_todas_as_mesas(proj):
    mesas = cenas.criar(proj, [_item(1), _item(2)])
    assert [m["texto"] for m in mesas] == ["mesa", "mesa redonda"] and len({m["id"] for m in mesas}) == 2
    for ficha in cenas.colocar(proj, [m["id"] for m in mesas], [_item(3), _item(3)]):
        mesa, *velas = ficha["pecas"]
        assert (velas[0]["x"], velas[0]["y"]) != (velas[1]["x"], velas[1]["y"]) and velas[0]["imagem"] == velas[1]["imagem"]
        for v in velas:
            assert mesa["x"] <= v["x"] and v["x"] + v["largura"] <= mesa["x"] + mesa["largura"]
            assert mesa["y"] < v["y"] + v["altura"] < mesa["y"] + mesa["altura"]


def test_peca_grande_vai_para_o_lado_da_base(proj):
    mesa = cenas.criar(proj, [_item(1)])[0]
    base, outra = cenas.colocar(proj, [mesa["id"]], [_item(2)])[0]["pecas"]
    assert outra["x"] >= base["x"] + base["largura"] and outra["y"] + outra["altura"] == base["y"] + base["altura"]


def test_arrumar_guarda_ordem_espelho_e_nao_deixa_fugir(proj):
    c = cenas.criar(proj, [_item(1)])[0]
    mesa, vela = cenas.colocar(proj, [c["id"]], [_item(3)])[0]["pecas"]
    depois = cenas.arrumar(proj, c["id"], [_peca(vela, x=9000, y=-9000, espelhada=True), _peca(mesa)])
    assert [p["nome"] for p in depois["pecas"]] == ["vela", "mesa"] and depois["pecas"][0]["espelhada"]
    assert depois["pecas"][0]["x"] + 6 == depois["largura"] and depois["pecas"][0]["y"] == -6
    nova = cenas.colocar(proj, [c["id"]], [_item(3)])[0]["pecas"][-1]  # a mesa continua sendo a base, mesmo sem ser a primeira
    assert mesa["x"] <= nova["x"] <= mesa["x"] + mesa["largura"]
    with pytest.raises(NaoExiste):
        cenas.arrumar(proj, c["id"], [_peca(vela, imagem="../ficha")])


def test_salva_a_cena_e_as_pecas_no_lugar(proj):
    c = cenas.criar(proj, [_item(1)])[0]
    cenas.colocar(proj, [c["id"]], [_item(3)])
    cenas.salvar(proj, c["id"], "Mesa com vela")
    s = projetos.pasta_dos_salvos(proj)
    dados = projetos.ler_json(s / "mesa-com-vela-v1-pecas.json")
    refeita = juntar((dados["largura"], dados["altura"]), [
        (Image.open(s / p["imagem"]), p["x"], p["y"], p["espelhada"]) for p in dados["pecas_de_tras_para_a_frente"]])
    assert refeita.tobytes() == Image.open(s / dados["imagem"]).convert("RGBA").tobytes()
    vazia = cenas.criar(proj, [])[0]
    with pytest.raises(AgoraNao):
        cenas.salvar(proj, vazia["id"], "nada")
    with pytest.raises(ErroDePedido):
        cenas.colocar(proj, [vazia["id"]], [("cenas", c["id"])])


def test_vai_inteira_para_outro_projeto_e_nao_depende_do_item(proj):
    c = cenas.criar(proj, [_item(1)])[0]
    objetos.descartar(proj, _item(1)[1])
    biblioteca.copiar(proj, [("cenas", c["id"])], "castelo")
    la = cenas.listar("castelo")[0]
    assert cenas.arrumar("castelo", la["id"], [_peca(p) for p in la["pecas"]])["pecas"] == c["pecas"]


def test_recortar_e_juntar():
    im = Image.new("RGBA", (10, 10))
    im.putpixel((3, 4), (255, 0, 0, 255))
    im.putpixel((4, 4), (0, 0, 255, 255))
    peca = recortar(im)
    assert peca.size == (2, 1) and recortar(Image.new("RGBA", (5, 5))).size == (1, 1)
    tela = juntar((4, 4), [(peca, 1, 1, True), (peca, 3, 3, False)])
    assert tela.getpixel((1, 1))[:3] == (0, 0, 255) and tela.getpixel((3, 3))[:3] == (255, 0, 0)


def test_rotas(api):
    base = "/api/p/" + api.post("/api/projetos", json={"nome": "Jogo", "estilo": projetos.estilos()[0]["id"]}).json()["id"] + "/cenas"
    assert api.get("/montar").status_code == 200
    ident = api.post(base, json={"itens": []}).json()[0]["id"]
    assert api.get(f"{base}/{ident}/pronta.png?v=1").headers["cache-control"] == "private, max-age=86400"
    assert api.post(f"{base}/{ident}/nome", json={"nome": "Praça"}).json()["texto"] == "Praça"
    assert api.post(base + "/colocar", json={"cenas": [], "itens": []}).status_code == 422
    api.post(f"{base}/{ident}/descartar", json={})
    assert api.get(base).json() == []
