"""O rastro da arma no golpe."""
import math

import numpy as np
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.imagem.rastro import com_rastro
from gerador.modelos import personagens

BRANCO = (250, 253, 255, 255)


def _golpe(angulos, comprimento=60):
    """Um corpo parado e uma vara presa no ombro, em cada ângulo (90 é para cima e 180 para a esquerda)."""
    quadros = []
    for a in angulos:
        im = Image.new("RGBA", (160, 160))
        d = ImageDraw.Draw(im)
        d.rectangle((68, 50, 92, 150), fill=(120, 80, 60, 255))
        r = math.radians(a)
        d.line((80, 82, 80 + comprimento * math.cos(r), 82 - comprimento * math.sin(r)), fill=(90, 90, 100, 255), width=3)
        quadros.append(im)
    return quadros


def _tem_rastro(quadros):
    return [bool((np.asarray(q) == BRANCO).all(-1).any()) for q in quadros]


def test_rastro_sai_so_quando_a_arma_desce():
    antes = _golpe([215, 130, 80, 75, 195, 197, 210, 215])
    depois = com_rastro(antes)
    assert _tem_rastro(depois) == [False] * 4 + [True] + [False] * 3
    assert depois[5] != antes[5] and depois[6] == antes[6]  # um quadro depois sobram só pedaços
    cheio = np.asarray(antes[4])[..., 3] > 0
    assert (np.asarray(depois[4])[cheio] == np.asarray(antes[4])[cheio]).all()  # o personagem fica por cima


def test_levantar_a_arma_nao_deixa_rastro():
    subindo = _golpe([215, 190, 140, 90, 80, 80, 80, 80])
    assert com_rastro(subindo) == subindo


def test_barra_da_capa_balancando_nao_e_golpe():
    quadros = _golpe([215, 150, 90, 5, 5, 90, 150, 215])
    for q in quadros[3:5]:  # a espada passa por trás da cabeça e a capa abre embaixo
        ImageDraw.Draw(q).polygon([(80, 82), (50, 118), (68, 118)], fill=(40, 90, 50, 255))
    assert _tem_rastro(com_rastro(quadros))[3:5] == [False, False]


def test_golpe_que_acaba_no_ultimo_quadro_ainda_se_desfaz():
    assert _tem_rastro(com_rastro(_golpe([215, 130, 80, 75, 75, 80, 165, 205]))) == [False] * 6 + [True, False]


def test_de_costas_o_rastro_fica_do_outro_lado():
    certo = _golpe([215, 130, 80, 75, 195, 197, 210, 215])
    virado = [q.transpose(Image.FLIP_LEFT_RIGHT) for q in certo]
    assert com_rastro(virado, espelhado=True) == [q.transpose(Image.FLIP_LEFT_RIGHT) for q in com_rastro(certo)]


def test_so_arma_que_corta_tem_rastro():
    def golpe(texto):
        return personagens.escolher_movimento({"texto": texto, "corpo": "detalhado"}, "atacar").get("rastro", False)
    assert golpe("guerreira com uma espada") and golpe("anão com um machado")
    assert not golpe("maga com um cajado") and not golpe("ferreiro")


def test_por_e_tirar_o_rastro_de_um_golpe_pronto(api, tmp_path):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "guerreira com uma espada", "corpo": "detalhado", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(b).json()[0]["id"]
    api.post(f"{b}/{i}/movimento", json={"movimento": "atacar", "direcoes": ["baixo"]})
    esperar(api)
    ficha = api.get(b).json()[0]
    assert ficha["cortam"] == ["atacar"] and ficha["movimentos"]["atacar"]["rastro"] is True
    d = tmp_path / p / "personagens" / i
    (d / "atacar-baixo-limpo.png").unlink()  # como um golpe feito antes de o rastro existir
    antes = Image.open(d / "atacar-baixo.png").convert("RGBA")
    for ligado in (True, False):
        assert api.post(f"{b}/{i}/rastro", json={"movimento": "atacar", "ligado": ligado}).status_code == 200
        assert api.get(b).json()[0]["movimentos"]["atacar"]["rastro"] is ligado
    assert Image.open(d / "atacar-baixo.png").convert("RGBA") == antes
    assert api.get(f"{b}/{i}/atacar-baixo-limpo.png").status_code == 404
    assert api.post(f"{b}/{i}/rastro", json={"movimento": "andar", "ligado": True}).status_code == 400


def test_golpe_de_costas_tem_texto_proprio():
    golpe = personagens.escolher_movimento({"texto": "guerreira com uma espada", "corpo": "detalhado"}, "atacar")
    assert "from behind" in personagens.texto_na_vista(golpe, "cima") and "from behind" not in personagens.texto_na_vista(golpe, "esquerda")
    meu = personagens.escolher_movimento({"texto": "guerreira com uma espada", "corpo": "detalhado"}, "atacar", "gira a espada")
    assert personagens.texto_na_vista(meu, "cima") == "gira a espada"
