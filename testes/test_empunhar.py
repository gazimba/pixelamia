"""Arma e escudo desenhados à parte e postos por trás do corpo visto de costas."""
import numpy as np
from PIL import Image, ImageDraw
from test_desenho import _guerreiro

from gerador.imagem import empunhar
from gerador.modelos import personagens
from gerador.servicos import geracao

FICHA = {"texto": "guerreiro de colete verde, espada de aço, escudo redondo", "corpo": "detalhado"}
AZUL, OCRE = (20, 40, 220), (200, 140, 20)


def _mago():
    """De frente, com um cajado em pé do lado esquerdo da tela, na ponta de um braço."""
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((412, 120, 612, 920), fill=(90, 40, 110))
    d.rectangle((320, 440, 420, 490), fill=(90, 40, 110))
    d.rectangle((306, 100, 330, 920), fill=(110, 70, 30))
    return im


def _em_pe(largura, cor, torta=0):
    im = Image.new("RGB", (1024, 1024), "white")
    ImageDraw.Draw(im).rectangle((512 - largura // 2, 100, 512 + largura // 2, 900), fill=cor)
    return im.rotate(torta, fillcolor="white")


def _onde(im, cor):
    return np.abs(np.asarray(im).astype(int) - cor).sum(2) < 60


def test_cajado_de_costas_fica_atras_do_punho():
    ficha, frente = {"texto": "mago, cajado de madeira", "corpo": "heroico"}, _mago()
    arma, pega, escudo = personagens.na_mao_de_costas(ficha, frente)
    assert escudo is None and pega.lado == 1 and pega.ponta[1] < -0.95 and personagens.braco_dobrado(ficha)
    corpo = personagens.boneco_vestido(ficha, "cima", frente, pega)
    assert empunhar.punho_no_lugar(corpo, pega, True) >= empunhar.CFG["punho"]["minimo"]
    punho = empunhar.achar_punho(corpo, pega, True)
    posta = empunhar.arma_na_mao(corpo.size, empunhar.recorte(_em_pe(40, AZUL, torta=20)), pega, punho, arma)
    tem = _onde(empunhar.por_tras(corpo, [posta]), AZUL)
    x, y = (round(v) for v in punho)
    assert not tem[y - 5:y + 5, x - 5:x + 5].any() and tem[:y - 60].any() and tem[y + 60:].any()
    assert abs(np.ptp(np.nonzero(tem.any(1))[0]) - pega.total) < 40 and np.ptp(np.nonzero(tem.any(0))[0]) < 120  # inteiro e em pé


def test_braco_que_nao_foi_ate_o_cabo_e_refeito():
    ficha, frente = {"texto": "mago, cajado de madeira", "corpo": "heroico"}, _mago()
    pega = personagens.na_mao_de_costas(ficha, frente)[1]
    de_braco_caido = personagens.boneco_vestido(personagens.de_maos_vazias(ficha), "cima", frente)
    assert empunhar.punho_no_lugar(de_braco_caido, pega, True) < empunhar.CFG["punho"]["minimo"]


def test_espada_segue_a_lamina_e_o_escudo_aparece_so_do_outro_lado():
    frente = _guerreiro()
    arma, pega, escudo = personagens.na_mao_de_costas(FICHA, frente)
    assert pega.lado == 1 and pega.ponta[0] > 0.5 and pega.ponta[1] > 0.5  # para baixo e para fora
    corpo = personagens.boneco_vestido(FICHA, "cima", frente, pega)
    peca = empunhar.escudo_no_braco(corpo.size, empunhar.recorte(_em_pe(800, OCRE)), escudo)
    tem = _onde(empunhar.por_tras(corpo, [peca]), OCRE)
    assert tem[:, :512].any() and not tem[:, 512:].any()


def test_peca_sozinha_nao_pode_ser_uma_pessoa():
    proporcao = personagens.pecas_sozinhas(FICHA)["arma"][1]
    assert empunhar.e_a_peca(_em_pe(60, AZUL), proporcao) == 1 > empunhar.e_a_peca(_em_pe(700, AZUL), proporcao)


def test_pedido_da_peca_cita_so_ela():
    pecas = personagens.pecas_sozinhas(FICHA | {"texto": "guerreiro com uma espada de aço e um escudo"})
    assert "steel sword" in pecas["arma"][0] and "shield" not in pecas["arma"][0]
    assert "shield" in pecas["escudo"][0] and "sword" not in pecas["escudo"][0]


def test_costas_armadas_nunca_mostram_a_arma_ao_modelo(tmp_path, monkeypatch):
    frente, pedidos, apoios = _mago(), [], {}
    ficha = {"id": "x", "texto": "mago, cajado de madeira", "corpo": "heroico"}
    monkeypatch.setattr(personagens, "apoio", lambda proj, ident, nome: apoios.get(nome))
    monkeypatch.setattr(personagens, "guardar_apoio", lambda proj, ident, nome, dado: apoios.update({nome: geracao._abrir(dado)}))
    monkeypatch.setattr(geracao.motor, "enviar", lambda im, nome="": nome)
    corpo = personagens.boneco_vestido(ficha, "cima", frente, personagens.na_mao_de_costas(ficha, frente)[1])

    def gerar(pedido, semente, refs=()):
        pedidos.append(pedido)
        return geracao._em_png(_em_pe(40, AZUL) if "only one object" in pedido else corpo)
    monkeypatch.setattr(geracao.motor, "gerar", gerar)
    for _ in range(2):
        pronto = geracao._abrir(geracao._costas_armadas("p", ficha, frente, "pixel art"))
        assert _onde(pronto, AZUL).any()
    de_costas = [p for p in pedidos if "closed fist" in p]
    assert de_costas and not any("staff" in p for p in de_costas)
    assert sum("only one object" in p for p in pedidos) == 1  # a peça fica guardada


def test_ombreira_que_some_de_costas_e_refeita():
    frente = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(frente)
    d.rectangle((420, 100, 604, 900), fill=(90, 40, 110))
    d.rectangle((380, 260, 644, 440), fill=(150, 150, 165))
    sem = frente.copy()
    ImageDraw.Draw(sem).rectangle((380, 260, 644, 440), fill=(90, 40, 110))
    assert geracao.vista.mesma_roupa(sem, frente) < geracao.vista.CFG["mesma_roupa"] < geracao.vista.mesma_roupa(frente, frente)
