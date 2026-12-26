"""O gesto de conjurar: a ponta de cima da arma vai para a frente e a volta repete a ida."""
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.imagem.gesto import ida_e_volta, ponta_na_frente
from gerador.servicos import geracao

LUZ, MADEIRA, ROUPA = (255, 220, 90, 255), (90, 50, 30, 255), (110, 60, 160, 255)


def _boneco(luz, pe):
    """Corpo parado e uma arma comprida que vai da ponta acesa `luz` até o `pe`, em (x, y)."""
    im = Image.new("RGBA", (160, 160))
    d = ImageDraw.Draw(im)
    d.rectangle((75, 50, 100, 145), ROUPA)
    d.line((*luz, *pe), MADEIRA, 3)
    d.rectangle((luz[0] - 6, luz[1] - 6, luz[0] + 6, luz[1] + 6), LUZ)
    return im


PARADO = _boneco((62, 50), (62, 145))
CERTOS = [_boneco((45, 50), (75, 130)), _boneco((25, 65), (95, 105)), _boneco((15, 85), (110, 85))]
VIRADO = _boneco((110, 60), (15, 90))


def test_reconhece_a_ponta_que_esta_na_frente():
    assert ponta_na_frente([PARADO, *CERTOS, VIRADO]) == [True, True, True, True, False]


def test_a_volta_repete_a_ida_e_esconde_os_quadros_virados():
    s, certo = ida_e_volta([PARADO, *CERTOS, VIRADO, VIRADO, VIRADO, PARADO])
    assert certo and len(s) == 8 and s[0] == s[-1] == PARADO and s[4] == CERTOS[-1]
    assert VIRADO not in s


def test_a_arma_nao_balanca_parada_na_frente():
    um_pouco_mais = _boneco((13, 100), (110, 70))
    s, certo = ida_e_volta([PARADO, *CERTOS, um_pouco_mais, CERTOS[-1], CERTOS[0], PARADO])
    assert certo and s[4] == CERTOS[-1] and um_pouco_mais not in s


def test_usa_a_segunda_metade_quando_so_ela_esta_certa():
    s, certo = ida_e_volta([PARADO, VIRADO, VIRADO, VIRADO, *CERTOS[::-1], PARADO])
    assert certo and s[4] == CERTOS[-1] and VIRADO not in s


def test_pede_outro_video_quando_a_arma_so_vira_ou_nem_sai_do_lugar():
    for ruim in (VIRADO, PARADO):
        assert not ida_e_volta([PARADO, *[ruim] * 6, PARADO])[1]
    s, certo = ida_e_volta([PARADO, VIRADO, VIRADO, CERTOS[-1], CERTOS[-1], VIRADO, VIRADO, PARADO])
    assert not certo and VIRADO not in s


def test_filma_de_novo_quando_a_arma_vira(api, monkeypatch):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "maga com um cajado", "corpo": "detalhado", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(b).json()[0]["id"]
    api.post(f"{b}/{i}/direcoes", json={"direcoes": ["esquerda"]})
    esperar(api)
    respostas, filmar, filmes = iter([False, True]), geracao.motor.filmar, []
    monkeypatch.setattr(geracao.motor, "filmar", lambda *a, **k: filmes.append(1) or filmar(*a, **k))
    monkeypatch.setattr(geracao.personagens, "gesto_certo", lambda *_: next(respostas))
    api.post(f"{b}/{i}/movimento", json={"movimento": "conjurar", "direcoes": ["esquerda"]})
    esperar(api)
    assert len(filmes) == 2
