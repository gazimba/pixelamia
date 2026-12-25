"""Vestiário: achar a mão e a cabeça, encaixar a peça e guardar tudo separado."""
import numpy as np
import pytest
from apoio import png
from PIL import Image, ImageDraw

from gerador.erros import AgoraNao, ErroDePedido, NaoExiste
from gerador.imagem import ancoras
from gerador.imagem.vestir import espelhar, girar
from gerador.modelos import objetos, personagens, projetos, vestiario

PELE, ROUPA, CABELO, CALCA = (236, 188, 150), (40, 120, 130), (90, 60, 50), (90, 90, 110)
MAOS = {"baixo": ((25, 48), (54, 48)), "cima": ((25, 48), (54, 48)), "esquerda": ((38, 48),)}


def _boneco(vista="baixo", dx=0, dy=0, braco=0):
    """Um boneco de 80 px de tela com mãos de 5 px. `dx` e `dy` mexem o corpo todo; `braco`, só as mãos."""
    im = Image.new("RGBA", (80, 80))
    d = ImageDraw.Draw(im)
    d.rectangle((28 + dx, 8 + dy, 51 + dx, 28 + dy), fill=CABELO)
    d.rectangle((38 + dx, 10 + dy, 40 + dx, 12 + dy), fill=(240, 200, 60))  # um enfeite, para a cabeça não ser toda igual
    if vista != "cima":
        d.rectangle((31 + dx, 14 + dy, 48 + dx, 27 + dy), fill=PELE)
    d.rectangle((28 + dx, 29 + dy, 51 + dx, 50 + dy), fill=ROUPA)
    d.rectangle((30 + dx, 51 + dy, 49 + dx, 70), fill=CALCA)
    for x, y in MAOS[vista]:
        d.rectangle((x - 2 + dx + braco, y - 2 + dy, x + 2 + dx + braco, y + 2 + dy), fill=PELE)
    return im


PASSOS = [(0, 0, 0), (1, -1, 2), (0, 0, 4), (-1, -1, 1), (0, 0, -3), (1, 0, -2)]


@pytest.fixture
def proj(tmp_path, monkeypatch):
    """Um personagem que anda de frente e uma espada feita de um objeto do projeto."""
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    ident = projetos.criar("Fazenda", projetos.estilos()[0]["id"])["id"]
    d = personagens.raiz(ident) / "heroi"
    projetos.gravar_json(d / "ficha.json", {
        "id": "heroi", "texto": "herói", "criado": 1, "versao": 1, "px": 64, "tela": 80, "corpo": "aventura", "salvo": None,
        "direcoes": ["baixo", "esquerda", "direita", "cima"],
        "movimentos": {"andar": {"nome": "Andar", "quadros": len(PASSOS), "ms": 90, "repete": True, "direcoes": ["baixo"]}}})
    for v in MAOS:
        _boneco(v).save(d / f"{v}.png")
    personagens.ImageOps.mirror(_boneco("esquerda")).save(d / "direita.png")
    tira = Image.new("RGBA", (80 * len(PASSOS), 80))
    for n, p in enumerate(PASSOS):
        tira.paste(_boneco("baixo", *p), (80 * n, 0))
    tira.save(d / "andar-baixo.png")
    bruta = Image.new("RGB", (512, 512), "white")
    ImageDraw.Draw(bruta).rectangle((226, 40, 286, 470), fill=(120, 60, 200))
    objetos.novo(ident, "1700000000001-1", png(bruta), bruta.convert("RGBA").resize((32, 32)), texto="espada", px=32)
    return ident


def _abrir(dado):
    import io
    return Image.open(io.BytesIO(dado)).convert("RGBA")


def _roxo(im):
    p = np.asarray(im).astype(int)
    y, x = np.nonzero((p[..., 3] > 0) & (p[..., 2] > p[..., 1] + 60))
    return x, y


def test_acha_e_segue_a_mao_e_a_cabeca():
    parado, quadros = _boneco(), [_boneco("baixo", *p) for p in PASSOS]
    tons = ancoras.tons_da_pele(parado)
    assert ancoras.mao(parado, "baixo", tons) == (25, 48) and ancoras.mao(parado, "baixo", tons, "outra_mao") == (54, 48)
    assert ancoras.mao(_boneco("cima"), "cima", tons) == (54, 48)  # de costas, a mão da arma troca de lado
    assert ancoras.seguir(parado, quadros, (25, 48), "mao", tons) == [(25 + dx + b, 48 + dy) for dx, dy, b in PASSOS]
    topo = ancoras.cabeca(parado)
    assert ancoras.seguir(parado, quadros, topo, "cabeca") == [(topo[0] + dx, topo[1] + dy) for dx, dy, _ in PASSOS]


def test_girar_segura_no_mesmo_ponto_e_nao_cria_cor():
    im = Image.new("RGBA", (5, 21), (120, 60, 200, 255))
    im.putpixel((2, 18), (255, 0, 0, 255))
    for graus in (0, 45, 90, 180, 270):
        nova, (x, y) = girar(im, (2, 18), graus)
        assert nova.getpixel((round(x), round(y))) == (255, 0, 0, 255)
        assert len(nova.getcolors()) <= 3
    assert girar(im, (2, 18), 90)[0].size == (21, 5)
    assert espelhar(im, (0, 3))[1] == (4, 3)


def test_a_peca_acompanha_a_mao_e_os_dedos_ficam_por_cima(proj):
    espada = vestiario.nova_peca(proj, "1700000000001-1", "mao")
    vestiario.por(proj, ["heroi"], espada["id"], True)
    tira = _abrir(vestiario.imagem(proj, "heroi", "andar-baixo"))
    for n, (dx, dy, b) in enumerate(PASSOS):
        q = tira.crop((80 * n, 0, 80 * n + 80, 80))
        x, y = _roxo(q)
        assert abs((x.min() + x.max()) / 2 - (25 + dx + b)) <= 1 and y.min() < 40
        assert q.getpixel((25 + dx + b, 48 + dy))[:3] == PELE
    lado, outro = (_abrir(vestiario.imagem(proj, "heroi", v)) for v in ("esquerda", "direita"))
    assert personagens.ImageOps.mirror(lado).tobytes() == outro.tobytes()
    assert np.median(_roxo(_abrir(vestiario.imagem(proj, "heroi", "cima")))[0]) > 50


def test_uma_peca_por_parte_e_o_personagem_nao_muda(proj):
    antes = (personagens.pasta(proj, "heroi") / "baixo.png").read_bytes()
    a, b, chapeu = (vestiario.nova_peca(proj, "1700000000001-1", p)["id"] for p in ("mao", "mao", "cabeca"))
    for i in (a, chapeu, b):
        vestiario.por(proj, ["heroi"], i, True)
    marca = vestiario.ver(proj)["elenco"][0]["marca"]
    assert set(vestiario.ver(proj)["elenco"][0]["veste"]) == {b, chapeu}
    vestiario.mudar_peca(proj, b, px=20, giro=-30)
    assert vestiario.ver(proj)["elenco"][0]["marca"] != marca
    vestiario.descartar_peca(proj, b)
    assert vestiario.ver(proj)["elenco"][0]["veste"] == [chapeu]
    vestiario.descartar_peca(proj, b, voltar=True)
    assert set(vestiario.ver(proj)["elenco"][0]["veste"]) == {b, chapeu}
    assert (personagens.pasta(proj, "heroi") / "baixo.png").read_bytes() == antes


def test_ponto_acertado_a_mao(proj):
    vestiario.acertar_ponto(proj, "heroi", "direita", "mao", (50, 40))
    pontos = vestiario.pontos_parados(proj, "heroi")
    assert list(pontos["direita"]["mao"]) == [50, 40] and list(pontos["esquerda"]["mao"]) == [29, 40]
    vestiario.acertar_ponto(proj, "heroi", "esquerda", "mao", None)
    assert list(vestiario.pontos_parados(proj, "heroi")["esquerda"]["mao"]) == [38, 48]
    with pytest.raises(ErroDePedido):
        vestiario.acertar_ponto(proj, "heroi", "baixo", "mao", (80, 0))


def test_salva_camadas_que_se_encaixam(proj):
    with pytest.raises(AgoraNao):
        vestiario.salvar(proj, "heroi", "nada")
    for parte in ("mao", "cabeca"):
        vestiario.por(proj, ["heroi"], vestiario.nova_peca(proj, "1700000000001-1", parte)["id"], True)
    base = vestiario.salvar(proj, "heroi", "Herói armado")["salvo"]
    s = projetos.pasta_dos_salvos(proj)
    info = projetos.ler_json(s / f"{base}.json")
    for mov in ("parado", "andar"):
        junto = Image.open(s / info["sem_as_pecas"][mov]["imagem"]).convert("RGBA")
        for p in info["pecas_por_cima"]:
            junto.alpha_composite(Image.open(s / p["folhas"][mov]["imagem"]).convert("RGBA"))
        assert junto.tobytes() == Image.open(s / info["folhas"][mov]["imagem"]).convert("RGBA").tobytes()
    assert len(info["pontos"]["andar"]["baixo"]) == len(PASSOS)


def test_recusas(proj):
    with pytest.raises(ErroDePedido):
        vestiario.nova_peca(proj, "1700000000001-1", "pe")
    with pytest.raises(NaoExiste):
        vestiario.por(proj, ["heroi"], "nada", True)
    with pytest.raises(NaoExiste):
        vestiario.imagem(proj, "heroi", "andar-cima")


def test_rotas(api):
    base = "/api/p/" + api.post("/api/projetos", json={"nome": "Jogo", "estilo": projetos.estilos()[0]["id"]}).json()["id"] + "/vestiario"
    assert api.get("/vestiario").status_code == 200
    assert {p["id"] for p in api.get("/api/vestiario").json()["partes"]} == set(vestiario.PARTES)
    assert api.get(base).json() == {"pecas": [], "elenco": []}
    assert api.post(base + "/pecas", json={"objeto": "x", "parte": "mao"}).status_code == 404
    assert api.post(base + "/vestir", json={"personagens": [], "peca": "x", "ligada": True}).status_code == 422
