"""A conferência dos quadros de um movimento filmado."""
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.imagem.conferir_movimento import confere, quadros_ruins
from gerador.servicos import geracao


def _boneco(rosto=(230, 190, 160), dx=0):
    im = Image.new("RGBA", (208, 208), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((92 + dx, 32, 116 + dx, 54), fill=(90, 50, 30, 255))
    d.rectangle((92 + dx, 40, 104 + dx, 54), fill=(*rosto, 255))
    d.rectangle((84, 54, 124, 191), fill=(40, 90, 95, 255))
    return im


def test_aponta_so_os_quadros_em_que_a_cabeca_mudou():
    sem_cabeca = _boneco()
    sem_cabeca.paste((0, 0, 0, 0), (0, 0, 208, 54))
    assert quadros_ruins([_boneco(), _boneco(dx=6), sem_cabeca, _boneco()], _boneco()) == [3]


def test_rolamento_fica_de_fora_porque_a_cabeca_gira():
    assert confere({"id": "andar"}) and not confere({"id": "rolar", "giros": 3})


def test_filma_de_novo_fica_com_o_melhor_e_avisa(api, monkeypatch):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "aventureiro de jaqueta", "corpo": "heroico", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(b).json()[0]["id"]
    api.post(f"{b}/{i}/direcoes", json={"direcoes": ["esquerda"]})
    esperar(api)
    respostas = iter([[2, 3, 4], [5]])
    monkeypatch.setattr(geracao.personagens.conferir_movimento, "quadros_ruins", lambda *_: next(respostas))
    api.post(f"{b}/{i}/movimento", json={"movimento": "respirar", "direcoes": ["esquerda"]})
    esperar(api)
    assert api.get(b).json()[0]["movimentos"]["respirar"]["olhar"] == {"esquerda": [5], "direita": [5]}
