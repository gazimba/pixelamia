"""Imagens de referência: a folha com várias vistas e a imagem usada só como estilo."""
import base64

import numpy as np
from apoio import esperar, png
from PIL import Image, ImageDraw

from gerador.imagem import folha
from gerador.modelos import personagens
from gerador.servicos import geracao

VERDE, AZUL, ROXO = (40, 120, 60), (40, 60, 150), (110, 50, 130)


def _pessoa(d, x, cor, olha=0):
    d.ellipse((x - 30, 60, x + 30, 120), fill=cor)
    d.rectangle((x - 40, 120, x + 40, 260), fill=cor)
    d.rectangle((x - 25, 260, x + 25, 340), fill=cor)
    d.rectangle((x - 25 + min(0, olha), 340, x + 25 + max(0, olha), 360), fill=cor)


def _folha(olha=-30):
    im = Image.new("RGB", (900, 480), "white")
    d = ImageDraw.Draw(im)
    for x, cor, para in ((150, VERDE, 0), (450, AZUL, olha), (750, ROXO, 0)):
        _pessoa(d, x, cor, para)
        d.rectangle((x - 20, 400, x + 20, 415), fill=(30, 30, 30))  # letreiro embaixo
    d.rectangle((205, 100, 215, 130), fill=VERDE)  # pedaço solto, fora do corpo
    return im


def _dado(im):
    return "data:image/png;base64," + base64.b64encode(png(im)).decode()


def test_separa_os_desenhos_e_deixa_o_letreiro_de_fora():
    desenhos = folha.separar(_folha())
    assert len(desenhos) == 3
    assert [np.asarray(d)[150, d.width // 2, :3].tolist() for d in desenhos] == [list(c) for c in (VERDE, AZUL, ROXO)]
    assert max(d.height for d in desenhos) < 320


def test_reconhece_para_que_lado_a_pessoa_olha():
    assert folha.palpites(folha.separar(_folha(-30))) == ["baixo", "esquerda", "cima"]
    assert folha.palpites(folha.separar(_folha(30))) == ["baixo", "direita", "cima"]
    assert folha.separar(Image.new("RGB", (200, 200), "white")) == []


def test_vistas_ficam_na_mesma_escala_e_a_direita_vira_esquerda():
    baixa = Image.new("RGBA", (40, 100), (*AZUL, 255))
    alta = Image.new("RGBA", (40, 200), (*VERDE, 255))
    baixa.paste((*ROXO, 255), (0, 0, 20, 100))
    prontas = folha.para_desenhar({"baixo": alta, "direita": baixa}, personagens.ESPELHOS)
    assert set(prontas) == {"baixo", "esquerda"}
    altura = {d: np.ptp(np.nonzero((np.asarray(im) < 250).any(2).any(1))[0]) for d, im in prontas.items()}
    assert abs(altura["baixo"] / altura["esquerda"] - 2) < 0.05
    meio = np.asarray(prontas["esquerda"])[900]
    assert np.abs(meio[512 - 60] - np.array(AZUL)).max() < 12  # espelhada


def test_desenho_que_muda_a_pose_nao_segue_a_folha():
    v = folha.para_desenhar(dict(zip(("baixo", "esquerda", "cima"), folha.separar(_folha()))), {})
    deitado = v["baixo"].rotate(90, fillcolor="white")
    assert folha.seguiu(v["baixo"], v["baixo"]) == 1 > folha.CFG["minimo"] > folha.seguiu(deitado, v["baixo"])


def _espionar(monkeypatch, resposta):
    """Anota cada pedido ao motor e as imagens que foram com ele."""
    feitos = []

    def gerar(pedido, semente, refs=()):
        feitos.append((pedido, refs))
        return png(resposta(refs))
    monkeypatch.setattr(geracao.motor, "enviar", lambda im, nome="": im)
    monkeypatch.setattr(geracao.motor, "gerar", gerar)
    return feitos


def test_cada_direcao_segue_a_vista_dela(api, monkeypatch):
    p = api.post("/api/projetos", json={"nome": "f", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    achadas = api.post("/api/folha", json={"imagem": _dado(_folha())}).json()
    feitos = _espionar(monkeypatch, lambda refs: refs[0])
    pedido = {"texto": "guerreira com espada e escudo", "corpo": "heroico", "px": 160, "quantas": 1}
    assert api.post(b, json=pedido | {"vistas": {a["vista"]: a["imagem"] for a in achadas}}).status_code == 200
    esperar(api)
    ident = api.get(b).json()[0]["id"]
    assert api.post(f"{b}/{ident}/direcoes", json={"direcoes": ["esquerda", "cima"]}).status_code == 200
    esperar(api)
    assert [len(refs) for _, refs in feitos] == [1, 2, 2]  # sem boneco e sem desenhar a arma à parte
    cores = [refs[0].getpixel((512, 600)) for _, refs in feitos]
    assert all(np.abs(np.subtract(c, certa)).max() < 12 for c, certa in zip(cores, (VERDE, AZUL, ROXO)))
    assert "back view" in feitos[2][0] and not any("{" in texto for texto, _ in feitos)


def test_imagem_de_estilo_vai_depois_do_boneco(api, monkeypatch):
    p = api.post("/api/projetos", json={"nome": "e", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    feitos = _espionar(monkeypatch, lambda refs: refs[-1])
    pedido = {"texto": "mago de manto azul", "px": 64, "quantas": 1, "como": _dado(_folha())}
    for corpo, imagens in (("cabecudo", 2), ("livre", 1)):
        assert api.post(b, json=pedido | {"corpo": corpo}).status_code == 200
        esperar(api)
        texto, refs = feitos[0]  # depois vem o retoque
        feitos.clear()
        assert len(refs) == imagens and f"same art style as image {imagens}" in texto and "{" not in texto


def test_recusa_folha_sem_frente_e_duas_imagens_ao_mesmo_tempo(api):
    p = api.post("/api/projetos", json={"nome": "r", "estilo": "fofo"}).json()["id"]
    b, im = f"/api/p/{p}/personagens", _dado(_folha())
    pedido = {"texto": "mago", "corpo": "cabecudo", "px": 64, "quantas": 1}
    for errado in ({"vistas": {"cima": im}}, {"vistas": {"baixo": im, "torto": im}}, {"imagem": im, "como": im}):
        assert api.post(b, json=pedido | errado).status_code == 400
    assert api.post("/api/folha", json={"imagem": "lixo"}).status_code == 400
