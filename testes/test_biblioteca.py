"""Biblioteca: pastas, favoritos e cópia entre projetos."""
import motor_falso
import pytest
from apoio import png

from gerador.erros import ErroDePedido, NaoExiste
from gerador.modelos import biblioteca, magias, objetos, personagens, projetos


@pytest.fixture
def proj(tmp_path, monkeypatch):
    """Um projeto com um item de cada tipo e outro projeto vazio, para receber cópias."""
    monkeypatch.setattr(projetos, "PROJETOS", tmp_path)
    estilo = projetos.estilos()[0]["id"]
    ident = projetos.criar("Fazenda", estilo)["id"]
    projetos.criar("Castelo", estilo)
    bruto = motor_falso.desenho(1)
    objetos.novo(ident, "1700000000001-1", png(bruto), bruto.convert("RGBA").resize((32, 32)), texto="balde", px=32)
    objetos.novo(ident, "1700000000001-10", png(bruto), bruto.convert("RGBA").resize((32, 32)), texto="poste", px=32)
    for m, texto, extra in ((personagens, "maga", {"corpo": "aventura", "direcoes": ["baixo"], "movimentos": {}, "salvo": "maga-v1"}),
                            (magias, "bola de fogo", {"fases": {"voar": {}}, "salvo": None})):
        d = m.raiz(ident) / f"1700000000002-{len(texto)}"
        projetos.gravar_json(d / "ficha.json", {"id": d.name, "texto": texto, "criado": 1700000002, "versao": 3} | extra)
        (d / "desenho.png").write_bytes(png(bruto))
    return ident


def _itens(proj):
    return {i["texto"]: i for i in biblioteca.ver(proj)["itens"]}


def _par(item):
    return item["tipo"], item["id"]


def test_junta_os_tres_tipos_sem_arrumar_nada(proj):
    itens = _itens(proj)
    assert {i["tipo"] for i in itens.values()} == {"objetos", "personagens", "magias"} and len(itens) == 4
    assert itens["bola de fogo"]["animado"] and not itens["maga"]["animado"]
    assert itens["maga"]["direcoes"] == ["baixo"] and not itens["maga"]["liso"]
    assert not any(i["pasta"] or i["favorito"] for i in itens.values())


def test_mover_favoritar_renomear_e_apagar_a_pasta(proj):
    balde, maga = (_par(_itens(proj)[t]) for t in ("balde", "maga"))
    assert biblioteca.criar_pasta(proj, "  Cenário   do começo ") == "Cenário do começo"
    biblioteca.favoritar(proj, [balde], True)
    biblioteca.mover(proj, [balde, maga], "Cenário do começo")
    assert _itens(proj)["balde"]["favorito"]  # mover não tira dos favoritos
    biblioteca.renomear_pasta(proj, "Cenário do começo", "cenário do Começo")  # só trocar maiúsculas pode
    biblioteca.renomear_pasta(proj, "cenário do Começo", "Vila")
    assert _itens(proj)["maga"]["pasta"] == "Vila" and biblioteca.ver(proj)["pastas"] == ["Vila"]
    biblioteca.mover(proj, [maga], None)
    assert _itens(proj)["maga"]["pasta"] is None
    biblioteca.apagar_pasta(proj, "Vila")
    depois = _itens(proj)
    assert len(depois) == 4 and depois["balde"]["pasta"] is None and depois["balde"]["favorito"]


def test_recusa_nome_repetido_reservado_e_o_que_nao_existe(proj):
    biblioteca.criar_pasta(proj, "Armas")
    for nome in ("armas", "Favoritos", "   "):
        with pytest.raises(ErroDePedido):
            biblioteca.criar_pasta(proj, nome)
    balde = _par(_itens(proj)["balde"])
    for errado in (lambda: biblioteca.mover(proj, [balde], "Nada"), lambda: biblioteca.copiar(proj, [balde], proj),
                   lambda: biblioteca.favoritar(proj, [("projetos", balde[1])], True)):
        with pytest.raises(ErroDePedido):
            errado()
    with pytest.raises(NaoExiste):
        biblioteca.favoritar(proj, [("objetos", "1700000000009-1")], True)
    assert not any(i["favorito"] for i in _itens(proj).values())


def test_copia_inteira_para_outro_projeto(proj):
    antes = _itens(proj)
    biblioteca.criar_pasta(proj, "Vila")
    biblioteca.criar_pasta("castelo", "vila")
    biblioteca.mover(proj, [_par(antes["balde"])], "Vila")
    biblioteca.copiar(proj, [_par(antes[t]) for t in ("balde", "maga", "bola de fogo")], "castelo")
    la = _itens("castelo")
    assert set(la) == {"balde", "maga", "bola de fogo"} and biblioteca.ver("castelo")["pastas"] == ["vila"]
    assert la["balde"]["pasta"] == "vila" and la["maga"]["pasta"] is None
    assert not {i["id"] for i in la.values()} & {i["id"] for i in antes.values()}
    assert antes["maga"]["salvo"] and not la["maga"]["salvo"]  # ainda não foi salvo no projeto novo
    objetos.mudar_aparencia("castelo", la["balde"]["id"], 24)  # o desenho grande foi junto
    assert len(list(objetos.pasta("castelo").glob("*.json"))) == 1  # "…-1" não leva os arquivos de "…-10"
    assert (magias.pasta("castelo", la["bola de fogo"]["id"]) / "desenho.png").exists()
    assert _itens(proj).keys() == antes.keys()


def test_rotas(api):
    base = "/api/p/" + api.post("/api/projetos", json={"nome": "Jogo", "estilo": projetos.estilos()[0]["id"]}).json()["id"] + "/biblioteca"
    assert api.get("/biblioteca").status_code == 200
    assert api.post(base + "/pastas", json={"nome": "Armas"}).json() == {"nome": "Armas"}
    assert api.post(base + "/pastas/renomear", json={"nome": "Armas", "novo": "Escudos"}).json() == {"nome": "Escudos"}
    assert api.get(base).json() == {"pastas": ["Escudos"], "itens": []}
    assert api.post(base + "/mover", json={"itens": [{"tipo": "objetos", "id": "../x"}], "pasta": "Escudos"}).status_code == 404
    assert api.post(base + "/favoritos", json={"itens": [], "ligado": True}).status_code == 422
    assert api.post(base + "/pastas/apagar", json={"nome": "Escudos"}).json() == {"ok": True}
