"""Arma e escudo desenhados à parte e postos por trás do corpo visto de costas."""
import numpy as np
from PIL import Image, ImageDraw
from test_desenho import _guerreiro

from gerador.imagem import armas, empunhar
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
    posta, na_frente = empunhar.arma_na_mao(corpo.size, empunhar.recorte(_em_pe(40, AZUL, torta=20)), pega, punho, arma)
    assert na_frente is None  # só a espada tem camada da frente
    tem = _onde(empunhar.em_camadas(corpo, [posta]), AZUL)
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
    peca = empunhar.escudo_no_braco(corpo, empunhar.recorte(_em_pe(800, OCRE)), escudo, armas.altura_de(frente))
    tem = _onde(empunhar.em_camadas(corpo, [peca]), OCRE)
    assert tem[:, :512].any() and not tem[:, 512:].any()


def _espada():
    """Em pé, com a ponta para cima: lâmina azul, guarda e cabo ocres."""
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((480, 80, 544, 700), fill=AZUL)
    d.rectangle((400, 700, 624, 740), fill=OCRE)
    d.rectangle((494, 740, 530, 940), fill=OCRE)
    return im


def test_cabo_da_espada_passa_atras_da_mao_e_a_guarda_na_frente():
    frente = _guerreiro()
    arma, pega, _ = personagens.na_mao_de_costas(FICHA, frente)
    corpo = personagens.boneco_vestido(FICHA, "cima", frente, pega)
    punho = empunhar.achar_punho(corpo, pega, False)
    inteira, na_frente = empunhar.arma_na_mao(corpo.size, empunhar.recorte(_espada()), pega, punho, arma, pela_guarda=True)
    pronto = empunhar.em_camadas(corpo, [inteira], [na_frente])
    x, y = (round(v) for v in punho)
    assert np.asarray(inteira)[y, x, 3] and not np.asarray(na_frente)[y, x, 3]  # a mão fecha no cabo
    guarda = np.asarray(na_frente)[..., 3] > 200
    assert guarda.any() and (np.asarray(pronto)[guarda] == np.asarray(na_frente)[guarda][:, :3]).all()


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


def test_cabo_do_machado_e_medido_ate_o_fim():
    ficha, frente = {"texto": "bárbaro, machado de guerra", "corpo": "heroico"}, Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(frente)
    d.rectangle((412, 120, 612, 920), fill=(90, 40, 110))
    d.rectangle((320, 440, 420, 490), fill=(90, 40, 110))
    d.rectangle((306, 130, 330, 740), fill=(110, 70, 30))
    d.rectangle((260, 130, 376, 230), fill=(90, 90, 110))
    pega = personagens.na_mao_de_costas(ficha, frente)[1]
    assert abs(pega.total - 610) < 40


def test_aco_que_volta_roxo_perde_a_tinta():
    def pessoa(roupa, braco):
        im = Image.new("RGB", (1024, 1024), "white")
        d = ImageDraw.Draw(im)
        d.rectangle((370, 100, 654, 900), fill=roupa)
        d.rectangle((370, 345, 654, 500), fill=braco)
        return im
    frente = pessoa((120, 122, 135), (100, 102, 115))
    limpa = np.asarray(geracao.vista.sem_tinta(pessoa((130, 116, 142), (110, 96, 122)), frente)).astype(int)
    assert np.ptp(limpa[260, 400]) < 18 and tuple(limpa[5, 5]) == (255, 255, 255)
    outra = pessoa((120, 122, 135), (170, 60, 50))
    assert geracao.vista.sem_tinta(outra, frente) is outra
