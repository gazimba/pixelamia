"""O que é escrito para o modelo: estilos, temas, dicionário e grafos."""

import pytest
from PIL import Image

import instalar
from gerador import configuracao
from gerador.erros import ErroDePedido
from gerador.modelos import personagens, projetos
from gerador.servicos.motor import montar_filme, montar_grafo
from gerador.textos import temas


def test_grafo_encadeia_referencias():
    cfg = configuracao.CONFIG["motor"]
    g = montar_grafo(cfg, "x", 5, ["a.png", "b.png"])
    assert g["guia"]["inputs"]["positive"] == ["sim1", 0]
    assert g["sim1"]["inputs"]["conditioning"] == ["sim0", 0]
    ligados = {v[0] for no in g.values() for v in no["inputs"].values() if isinstance(v, list)}
    assert ligados <= set(g)


def test_grafo_do_filme():
    for fim in (None, "b.png"):
        g = montar_filme(personagens.CFG["filme"], "x", 1, "a.png", fim)
        assert ("end_image" in g["cena"]["inputs"]) == bool(fim)
        assert g.get("img_fim", {}).get("inputs", {}).get("image") == fim
        assert {v[0] for no in g.values() for v in no["inputs"].values() if isinstance(v, list)} <= set(g)
    assert {m for m, _ in instalar.MODELOS_PERSONAGENS} == set(personagens.modelos_do_filme())


def test_estilos_completos():
    assert len(projetos.estilos()) >= 4
    for e in projetos.estilos():
        assert set(projetos.CAMPOS) <= set(e) and e["angulo"] in configuracao.ANGULOS


def test_dicionario():
    from gerador.textos.dicionario import traduzir
    bau = "treasure chest with a curved lid"
    assert traduzir("Baú de madeira, com BAU velho") == f"{bau} de madeira, with {bau} velho"
    assert traduzir("poste de luz e postes") == "street lamp post and postes"
    assert traduzir("lampia\u0303o") == "old oil lantern"


def test_pedidos_de_personagem_sem_lacunas():
    for corpo in personagens.CORPOS:
        ficha = {"texto": "raposa {vista}", "corpo": corpo}
        for d in personagens.DESENHADAS:
            for t in (personagens.pedido_de_desenho(ficha, d, "x game prop", True), personagens.pedido_de_desenho(ficha, d, "x"),
                      personagens.pedido_de_filme(ficha, d, "walks", personagens.CFG["fundos_do_filme"][0])):
                assert t.count("{") == t.count("{vista}") <= 1 and "game prop" not in t


def test_movimento_muda_com_a_vista_e_com_a_arma():
    gente, bicho = {"texto": "guerreiro com uma espada", "corpo": "detalhado"}, {"texto": "raposa", "corpo": "quatro-patas"}
    andar = personagens.escolher_movimento(gente, "andar")
    assert "toward the viewer" in personagens.texto_na_vista(andar, "baixo")
    assert personagens.texto_na_vista(andar, "esquerda") == andar["texto"]
    for proprio in (personagens.escolher_movimento(bicho, "andar"), personagens.escolher_movimento(gente, "andar", "limps")):
        assert personagens.texto_na_vista(proprio, "baixo") == proprio["texto"]
    assert "slash" in personagens.escolher_movimento(gente, "atacar")["texto"]
    assert "slash" not in personagens.escolher_movimento(bicho, "atacar")["texto"]
    # solto no fim, o golpe de espada se completa; o de machado sairia duas vezes
    do_anao = personagens.escolher_movimento(gente | {"texto": "guerreiro com um machado"}, "atacar")
    assert personagens.termina_como_comeca("esquerda", do_anao)
    assert not personagens.termina_como_comeca("esquerda", personagens.escolher_movimento(gente, "atacar"))


def test_quem_tem_cajado_conjura_com_ele():
    com, sem = ({"texto": t, "corpo": "detalhado"} for t in ("maga com um cajado", "maga"))
    assert "long weapon" in personagens.escolher_movimento(com, "conjurar")["texto"]
    assert "free hand" in personagens.escolher_movimento(sem, "conjurar")["texto"]
    assert [personagens.escolher_movimento(f, "conjurar").get("ida_e_volta", False) for f in (com, sem)] == [True, False]
    assert "points at the left" in personagens.texto_na_vista(personagens.escolher_movimento(com, "conjurar"), "esquerda")


def test_golpe_sobe_devagar_e_bate_rapido():
    golpe = personagens.tempos(personagens.MOVIMENTOS["atacar"])
    assert len(golpe) == 8 and golpe[2] > 2 * golpe[3] and golpe[5] > 2 * golpe[4]
    assert personagens.tempos({"ms": 100, "quadros": 4}) == [100] * 4


def test_temas_misturam_com_um_principal():
    um, dois = temas.frase(["medieval"], "objeto"), temas.frase(["medieval", "futurista"], "objeto")
    assert "medieval" in um and "futuristic" not in um
    assert dois.index("medieval") < dois.index("futuristic") and temas.frase([], "personagem") == ""
    temas.conferir(["medieval", "futurista"])
    for ruim in (["medieval", "medieval"], ["x"], ["medieval", "atual", "mistico"]):
        with pytest.raises(ErroDePedido):
            temas.conferir(ruim)


def test_outro_estilo_troca_traco_e_cores_sem_mudar_o_projeto():
    j = {"estilo": "a", "contorno": "#000000", "cores": 99, "angulo": "lado"}
    outro = projetos.com_estilo(j, "retro-8-bits")
    assert outro["cores"] == 8 and outro["angulo"] == "lado" and j["cores"] == 99 and projetos.com_estilo(j, None) is j


def test_capa_e_mochila_so_entram_nas_costas_de_quem_usa():
    def pedido(texto, direcao="cima"):
        return personagens.pedido_de_desenho({"texto": texto, "corpo": "aventura"}, direcao, "estilo")

    assert "the cape has" in pedido("guerreira de capa verde") and "the backpack is" not in pedido("guerreira de capa verde")
    assert "the backpack is" in pedido("herói com mochila") and "the cape has" not in pedido("escapamento")
    assert "the cape has" not in pedido("guerreira de capa verde", "esquerda")


def test_arma_comprida_aparece_inteira_em_todas_as_direcoes():
    for d in personagens.DESENHADAS:
        com, sem = (personagens.pedido_de_desenho({"texto": t, "corpo": "detalhado"}, d, "x") for t in ("maga com cajado", "maga"))
        assert "from its top to its bottom tip" in com and "bottom tip" not in sem
        assert ("near hand" in com) == (d == "esquerda")
    assert "wizard staff" not in com and "gem on top" in com


def test_costas_combinam_com_a_frente():
    def pedido(texto, d):
        return personagens.pedido_de_desenho({"texto": texto, "corpo": "detalhado"}, d, "x", d == "baixo")
    assert "two straps" in pedido("menino com mochila", "baixo") and "backpack is drawn" in pedido("menino com mochila", "cima")
    assert "shoulders are free" in pedido("menino", "baixo") and "plain back" in pedido("menino", "cima")
    assert "plain back" not in pedido("anjo de asas brancas", "cima") and "back is flat" not in pedido("menino com capa", "esquerda")


def test_cor_dos_olhos_so_e_pedida_quando_falta():
    ficha = {"texto": "menino de jaqueta", "corpo": "detalhado"}
    comum = personagens.CFG["olhos"]["texto"]
    assert comum in personagens.pedido_de_desenho(ficha, "baixo", "x", True)
    assert comum not in personagens.pedido_de_desenho(ficha, "cima", "x")
    assert comum not in personagens.pedido_de_desenho(ficha | {"texto": "menino de olhos verdes"}, "baixo", "x", True)


def test_mochila_de_lado_fica_atras_dele():
    ficha = {"texto": "menino com mochila", "corpo": "detalhado"}
    assert "behind him" in personagens.pedido_de_desenho(ficha, "esquerda", "x")


def test_manto_e_roupa_e_nao_capa():
    assert personagens.mostra_capa({"texto": "cavaleiro de capa azul", "corpo": "detalhado"}, "cima")
    assert not personagens.mostra_capa({"texto": "curandeira de manto branco", "corpo": "detalhado"}, "cima")


def test_de_costas_o_que_esta_na_mao_troca_de_lado():
    frente = Image.new("RGB", (8, 8), "white")
    frente.putpixel((1, 4), (0, 0, 0))
    ficha = {"texto": "mago com cajado", "corpo": "detalhado"}
    assert personagens.quem_mostrar(ficha, "cima", frente).getpixel((6, 4)) == (0, 0, 0)
    assert personagens.quem_mostrar(ficha, "esquerda", frente).getpixel((1, 4)) == (0, 0, 0)


def test_cor_da_capa_vem_do_trecho_que_fala_dela():
    azul = personagens.cor_da_capa({"texto": "capa azul"})
    assert azul and personagens.cor_da_capa({"texto": "knight in white armor, red hair, long blue cape on his back, a sword"}) == azul
    assert personagens.cor_da_capa({"texto": "cavaleiro de cabelo vermelho e capa comprida"}) is None


def test_capuz_de_costas_so_quando_o_texto_pede():
    com, sem = (personagens.pedido_de_desenho({"texto": t, "corpo": "detalhado"}, "cima", "x")
                for t in ("arqueiro de capa verde com capuz", "arqueiro de capa verde"))
    assert "hood rests folded" in com and "nothing is folded" in sem and "nothing is folded" not in com


def test_machado_fica_em_pe_com_a_lamina_em_cima():
    for direcao in personagens.DESENHADAS:
        machado, espada = (personagens.pedido_de_desenho({"texto": t, "corpo": "detalhado"}, direcao, "x")
                           for t in ("guerreira com um machado", "guerreira com uma espada"))
        assert "upper end" in machado and "upper end" not in espada


@pytest.mark.parametrize("nome", ["andar", "correr"])
def test_quem_anda_armado_nao_balanca_a_arma(nome):
    ficha = {"corpo": "heroico", "movimentos": {}, "texto": "guerreira"}
    armada = personagens.escolher_movimento(ficha | {"texto": "guerreira, espada de aço"}, nome)
    solta = personagens.escolher_movimento(ficha, nome)
    for direcao in ("baixo", "esquerda", "cima"):
        assert "full length" in personagens.texto_na_vista(armada, direcao)
        assert "full length" not in personagens.texto_na_vista(solta, direcao)
