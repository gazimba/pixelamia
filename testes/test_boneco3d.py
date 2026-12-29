"""Personagens de mãos livres sobre o boneco 3D, armas só nos golpes, gestos e o estilo que não é pixel art."""
import numpy as np
import pytest
from apoio import esperar
from PIL import Image, ImageDraw
from scipy import ndimage

from gerador.configuracao import BONECO_3D
from gerador.erros import ErroDePedido
from gerador.imagem import liso, manequim, maos
from gerador.imagem.cores import para_lab
from gerador.modelos import boneco3d, personagens, projetos
from gerador.servicos import geracao

GUERREIRA = {"texto": "guerreira ruiva com espada e escudo, botas marrons", "corpo": "heroico", "maos_livres": True}


def _criar(api, **mais):
    proj = api.post("/api/projetos", json={"nome": "T", "estilo": "rpg-16-bits"}).json()["id"]
    api.post(f"/api/p/{proj}/personagens", json={"texto": GUERREIRA["texto"], "corpo": "heroico", "px": 160, "quantas": 1} | mais)
    esperar(api)
    return proj, personagens.listar(proj)[0]


@pytest.fixture
def pedidos(api, monkeypatch):
    """Guarda o que foi pedido ao motor, desenhos e vídeos."""
    feitos, gerar, filmar = [], geracao.motor.gerar, geracao.motor.filmar
    monkeypatch.setattr(geracao.motor, "gerar", lambda p, *x, **k: feitos.append(p) or gerar(p, *x, **k))
    monkeypatch.setattr(geracao.motor, "filmar", lambda c, p, *x, **k: feitos.append(p) or filmar(c, p, *x, **k))
    return feitos


CORES = {"cabeca": (90, 50, 34), "tronco": (40, 130, 140), "braco": (40, 130, 140), "pulso": (232, 176, 144), "mao": (120, 70, 40),
         "coxa": (80, 84, 90), "canela": (80, 84, 90), "cano": (125, 69, 38), "pe": (125, 69, 38)}


def test_ha_um_boneco_para_cada_pose_e_direcao():
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()}
    for direcao in personagens.DESENHADAS:
        assert manequim.cinza(direcao).size == manequim.TAMANHO
        for nome in {*(a["guia"] for a in BONECO_3D["armas"]), *(g["guia"] for g in BONECO_3D["gestos"])}:
            assert manequim.na_pose(nome, direcao, cores).size == manequim.TAMANHO_DA_POSE


def test_o_boneco_de_costas_veste_as_cores_da_frente():
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()}
    achadas = manequim.cores_da_roupa(manequim.vestido("baixo", cores))
    for nome in ("tronco", "mao", "coxa", "pe"):
        assert np.abs(achadas[nome] - cores[nome]).max() < 0.08
    costas = np.asarray(manequim.vestido("cima", cores))
    assert (costas[..., 2].astype(int) - costas[..., 0] > 60).sum() > 40_000  # a jaqueta azul


def test_a_frente_que_serve_de_modelo_nao_tem_maos_e_para_as_costas_nem_pes():
    frente, escala = manequim.cinza("baixo"), manequim.CFG["escala_da_roupa"]
    roupa = np.asarray(manequim.so_a_roupa(frente, "esquerda"))
    for lado in (0, 1):
        ys, xs = np.nonzero(manequim.onde_fica_a_mao("baixo", lado))
        assert (roupa[int(ys.mean() * escala), int(xs.mean() * escala)] == 255).all()
    assert manequim.so_a_roupa(frente, "cima").height < (frente.height - 100) * escala < len(roupa)
    quadril = np.s_[int(800 * escala), int(330 * escala):int(440 * escala)]  # a barra da roupa fica: só as mãos saem
    assert (roupa[quadril] < 230).any()
    meio = np.s_[int(400 * escala):int(700 * escala), int(370 * escala):int(400 * escala)]
    assert roupa[meio].mean() < 230 and (np.asarray(manequim.so_a_roupa(frente, "cima"))[meio] == 255).all()


def test_a_tranca_que_cai_no_peito_nao_vai_para_as_costas():
    """O modelo copiava as tranças para as costas; o adorno da cor do cabelo, longe da cabeça, continua."""
    cores = {nome: para_lab(np.array(cor)) for nome, cor in (CORES | {"cabeca": (200, 40, 30)}).items()}
    frente, escala = manequim.vestido("baixo", cores), manequim.CFG["escala_da_roupa"]
    caneta = ImageDraw.Draw(frente)
    caneta.ellipse((345, 180, 423, 330), fill=(240, 190, 160))  # o rosto
    caneta.rectangle((272, 200, 340, 230), fill=(200, 40, 30))
    for y in range(230, 640, 40):  # as voltas da trança, separadas pelo traço
        caneta.ellipse((272, y, 302, y + 36), fill=(200, 40, 30))
    caneta.rectangle((250, 760, 290, 790), fill=(200, 40, 30))
    vermelho = np.asarray(manequim.so_a_roupa(frente, "cima")).astype(int)
    vermelho = vermelho[..., 0] - vermelho[..., 1] > 100
    assert not vermelho[int(300 * escala):int(700 * escala)].any()
    assert vermelho[int(765 * escala):int(785 * escala)].any()


def test_a_joelheira_da_frente_nao_vai_para_as_costas_mas_a_saia_comprida_fica():
    calca, saia = manequim.cinza("baixo"), manequim.cinza("baixo")
    ImageDraw.Draw(calca).rectangle((290, 680, 480, 1070), fill=(70, 90, 80))  # bufante, junta as pernas até o joelho
    ImageDraw.Draw(saia).rectangle((250, 680, 520, 1300), fill=(40, 60, 140))
    da_calca, da_saia = (manequim.so_a_roupa(f, "cima").height / manequim.CFG["escala_da_roupa"] for f in (calca, saia))
    assert da_calca < 1000 and da_saia > 1200


def test_personagem_antigo_fica_do_tamanho_do_boneco():
    antigo = Image.new("RGB", (1024, 1024), "white")
    ImageDraw.Draw(antigo).rectangle((450, 300, 570, 800), fill=(60, 90, 140))
    figura = (np.asarray(manequim.em_pe(antigo, no_lugar=False)).min(-1) < 200).any(1)
    assert abs(np.ptp(np.nonzero(figura)[0]) - 1380) < 15


@pytest.mark.parametrize("texto, tem, nao_tem", [
    ("maga de túnica longa azul", "long garment", "trousers"), ("cavaleiro de armadura de aço", "back plate", "trousers"),
    ("menino de jaqueta com capuz", "hood hanging down", "robe")])
def test_o_pedido_das_costas_diz_o_que_se_ve_atras(texto, tem, nao_tem):
    ficha = {"texto": texto, "corpo": "heroico", "maos_livres": True}
    pedido = boneco3d.pedido_em_pe(ficha, "cima")
    assert tem in pedido and nao_tem not in pedido and "no watch" in pedido and "{" not in pedido
    com_relogio = ficha | {"texto": texto + ", relógio de pulso"}
    assert "wristwatch" not in boneco3d.pedido_em_pe(com_relogio, "cima")


@pytest.mark.parametrize("texto, guia", [
    ("guerreira com espada e escudo", "espada-escudo"), ("cavaleiro com espada longa", "espada-longa"), ("ladino, adaga", "espada"),
    ("bárbaro com machado de guerra", "machado-grande"), ("anão, machado", "machado"), ("guarda com lança", "lanca"),
    ("maga com cajado", "cajado"), ("soldado com metralhadora", "metralhadora"), ("padeiro", None)])
def test_o_golpe_usa_a_arma_do_texto(texto, guia):
    ficha = {"texto": texto, "corpo": "heroico", "maos_livres": True}
    pose = boneco3d.pose(ficha, personagens.escolher_movimento(ficha, "atacar"))
    assert (pose and pose["guia"]) == guia
    assert boneco3d.pose(ficha, personagens.escolher_movimento(ficha, "andar")) is None


def test_fora_do_golpe_o_texto_nao_fala_da_arma():
    assert boneco3d.para_desenhar(GUERREIRA)["texto"] == "guerreira ruiva, botas marrons"
    assert boneco3d.para_mover(GUERREIRA, "atacar") is GUERREIRA
    assert "espada" not in boneco3d.para_mover(GUERREIRA, "andar")["texto"]
    antiga = {k: v for k, v in GUERREIRA.items() if k != "maos_livres"}
    assert boneco3d.para_desenhar(antiga) is antiga and boneco3d.pose(antiga, {"id": "atacar"}) is None


def test_quem_usa_capa_fica_no_boneco_que_a_veste():
    assert boneco3d.usa(GUERREIRA) and not boneco3d.usa(GUERREIRA | {"texto": "rei de capa vermelha"})


def test_direcoes_e_golpe_no_programa(api, pedidos, monkeypatch):
    monkeypatch.setattr(geracao.conferir_pose, "ajustar", lambda desenho, *_: (desenho, 1))
    proj, p = _criar(api)
    assert p["maos_livres"]
    api.post(f"/api/p/{proj}/personagens/{p['id']}/direcoes", json={"direcoes": ["esquerda", "cima"]})
    esperar(api)
    assert all("sword" not in x and "espada" not in x and "{" not in x for x in pedidos)
    assert any("seen from behind" in x for x in pedidos)
    pedidos.clear()
    for movimento in ("atacar", "apontar-relogio", "andar"):
        r = api.post(f"/api/p/{proj}/personagens/{p['id']}/movimento", json={"movimento": movimento, "direcoes": ["esquerda"]})
        assert r.status_code == 200
    esperar(api)
    desenhos = [x for x in pedidos if x.startswith("Finish image 1")]
    golpe, gesto, andar = desenhos[:4], desenhos[4:6], desenhos[6:]
    assert all("The weapon, one sword, is held" in x for x in golpe) and all("smartwatch" in x and "sword" not in x for x in gesto)
    assert len(andar) == 8 and all("walks" in x and "sword" not in x for x in andar)
    feitos = personagens.ler(proj, p["id"])["movimentos"]
    assert feitos["atacar"]["quadros"] == len(feitos["atacar"]["tempos"]) == 5
    assert set(feitos) == {"atacar", "apontar-relogio", "andar"} and feitos["apontar-relogio"]["direcoes"] == ["esquerda", "direita"]


@pytest.mark.parametrize("ficha, nome, guias", [
    ({}, "atacar", "golpe-espada"), ({"cabeca": 1.45}, "atacar", "cabeca-golpe-espada"),
    ({"texto": "anão, machado"}, "atacar", "golpe-machado"), ({"texto": "guarda com lança"}, "atacar", None),
    ({"texto": "rei de capa vermelha, espada"}, "atacar", None), ({"em_pe": False}, "atacar", None),
    ({}, "andar", "andar"), ({"texto": "menino, relógio de pulso", "cabeca": 1.45}, "andar", "cabeca-andar-relogio"),
    ({}, "apontar-relogio", "aponta-relogio"), ({"cabeca": 1.45}, "apontar-celular", "cabeca-aponta-celular"),
    ({}, "correr", "correr"), ({"texto": "menino, relógio de pulso", "cabeca": 1.45}, "correr", "cabeca-correr-relogio"),
    ({}, "pular", None)])
def test_movimento_desenhado_pose_por_pose(ficha, nome, guias):
    ficha = GUERREIRA | {"em_pe": True} | ficha
    movimento = boneco3d.ajustar(ficha, personagens.escolher_movimento(ficha, nome))
    assert movimento.get("guias") == guias
    if guias:
        cores = {"tronco": np.array([0.5, 0, 0])}
        for direcao in personagens.DESENHADAS:
            poses = boneco3d.poses_desenhadas(ficha, direcao, movimento)
            assert len(poses) == max(movimento["ordem"]) and all("{" not in pedido for _, pedido in poses)
            assert len({manequim.na_pose(g, direcao, cores).size for g, _ in poses}) == 1


@pytest.mark.parametrize("nome", ["atacar", "andar", "correr", "apontar-relogio", "apontar-celular"])
def test_o_relogio_e_citado_uma_vez_so(nome):
    ficha = GUERREIRA | {"em_pe": True, "texto": "menino, relógio de pulso preto, espada"}
    movimento = boneco3d.ajustar(ficha, personagens.escolher_movimento(ficha, nome))
    pedidos = [pedido for d in personagens.DESENHADAS for _, pedido in boneco3d.poses_desenhadas(ficha, d, movimento)]
    assert all(pedido.count("wristwatch") == 1 for pedido in pedidos)


def test_gesto_so_para_quem_tem_as_maos_livres():
    with pytest.raises(ErroDePedido):
        personagens.escolher_movimento({"texto": "raposa", "corpo": "quatro-patas", "movimentos": {}}, "apontar-relogio")


def test_estilo_moderno_nao_vira_pixel(api, pedidos):
    proj, p = _criar(api, estilos=["moderno"])
    assert p["liso"] and p["px"] == 512 and p["tela"] == 640
    assert not any("16-bit" in x for x in pedidos)
    with Image.open(personagens.arquivo(proj, p["id"], "baixo")) as im:
        assert im.size == (640, 640) and len(np.unique(np.asarray(im)[..., 3])) > 10  # borda macia
    api.post(f"/api/p/{proj}/personagens/{p['id']}/movimento", json={"movimento": "andar", "direcoes": ["baixo"]})
    esperar(api)
    with Image.open(personagens.arquivo(proj, p["id"], "andar-baixo")) as im:
        assert im.size == (640 * 8, 640)
    assert "Pixel art" not in pedidos[-1]
    assert api.post(f"/api/p/{proj}/personagens/{p['id']}/salvar", json={"nome": "Heroi"}).status_code == 200


def test_estilo_moderno_so_em_personagens(api):
    assert api.post("/api/projetos", json={"nome": "T", "estilo": "moderno"}).status_code == 400
    proj = projetos.criar("T", "rpg-16-bits")["id"]
    r = api.post(f"/api/p/{proj}/gerar", json={"texto": "poste", "px": 48, "quantas": 1, "estilos": ["moderno"]})
    assert r.status_code == 400


def test_liso_tira_ciscos_e_nao_deixa_borda_branca():
    im = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((100, 60, 300, 360), fill=(40, 90, 120))
    d.rectangle((20, 20, 23, 23), fill=(40, 40, 40))
    a = np.asarray(liso.encolher(im, 2))
    assert a.shape[:2] == (150, 100) or abs(a.shape[0] - 150) <= 1
    assert a[a[..., 3] > 20][:, :3].max() < 160


def test_a_pose_fica_no_lugar_do_parado(api):
    proj, p = _criar(api)
    bruto = (personagens.pasta(proj, p["id"]) / "baixo-bruto.png").read_bytes()
    parado = Image.open(personagens.arquivo(proj, p["id"], "baixo"))
    assert personagens.no_lugar_do_parado(proj, p["id"], "baixo", bruto).getbbox() == parado.getbbox()


def test_roupa_nova_continua_no_boneco_3d_se_nao_houver_arma():
    ficha = {"texto": "aventureira, camisa azul", "corpo": "heroico", "maos_livres": True, "em_pe": True, "id": "a"}
    assert boneco3d.usa(personagens.de_roupa_nova(ficha, "casaco vermelho"))
    assert not boneco3d.usa(personagens.de_roupa_nova(ficha, "", ["espada de aço"]))


def test_de_costas_a_mao_vira_um_punho_e_o_resto_do_corpo_nao_muda():
    direcao = "cima"
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()}
    antes = manequim.vestido(direcao, cores)
    depois = maos.fechar(antes, direcao)
    a, b = np.asarray(antes).astype(int), np.asarray(depois).astype(int)
    mudou = np.abs(a - b).max(-1) > 12
    assert mudou.any() and np.nonzero(mudou.any(1))[0][0] > 700 and not mudou[950:].any()
    for lado in (0, 1):
        onde = manequim.onde_fica_a_mao(direcao, lado)
        assert np.abs(np.median(b[onde], 0) - CORES["mao"]).max() < 60


def test_de_frente_a_mao_do_desenho_fica():
    antes = manequim.vestido("baixo", {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()})
    assert np.array_equal(np.asarray(antes), np.asarray(maos.fechar(antes, "baixo")))


def test_sem_mao_a_vista_o_desenho_fica_como_esta():
    vazio = Image.new("RGB", manequim.TAMANHO, "white")
    ImageDraw.Draw(vazio).rectangle((250, 100, 520, 1400), fill=(60, 90, 140))
    assert maos.fechar(vazio, "cima") is vazio
    assert maos.fechar(vazio, "esquerda") is vazio


@pytest.mark.parametrize(("direcao", "com", "sem"), [("baixo", 1, 0), ("cima", 0, 1), ("esquerda", 1, None)])
def test_o_relogio_fica_so_no_braco_esquerdo_dele(direcao, com, sem):
    desenho = manequim.vestido(direcao, {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()})
    sem_relogio, pronto = (np.asarray(maos.fechar(desenho, direcao, r)).astype(int) for r in (False, True))
    mudou = np.abs(pronto - sem_relogio).max(-1) > 20
    y0, y1, x0, x1 = manequim.janela_da_mao(direcao, com, [30, 60, 0])
    assert mudou[y0:y1, x0:x1].sum() > 500
    if sem is not None:
        y0, y1, x0, x1 = manequim.janela_da_mao(direcao, sem, [30, 60, 0])
        assert not mudou[y0:y1, x0:x1].any()


def test_a_tela_do_relogio_olha_para_fora_e_so_aparece_inteira_de_lado():
    """Com a palma na coxa, de frente e de costas só se vê a beirada da tela, no lado de fora do pulso."""
    cores, azul = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()} | {"braco": para_lab(np.array((90, 90, 90)))}, {}
    for direcao in ("baixo", "cima", "esquerda"):
        desenho = manequim.vestido(direcao, cores)
        antes, pronto = (np.asarray(maos.fechar(desenho, direcao, r)).astype(int) for r in (False, True))
        tela = (pronto[..., 2] - pronto[..., 0] > 70) & (np.abs(pronto - antes).max(-1) > 20)
        mao = manequim.onde_fica_a_mao(direcao, 0 if direcao == "cima" else 1)
        azul[direcao] = tela.sum(), np.nonzero(tela)[1].mean(), np.nonzero(mao)[1].mean()
    assert max(azul["baixo"][0], azul["cima"][0]) < azul["esquerda"][0] / 3
    assert azul["baixo"][1] > azul["baixo"][2] + 10 and azul["cima"][1] < azul["cima"][2] - 10


def test_quem_tem_cabelo_curto_na_frente_tem_a_nuca_a_mostra_nas_costas():
    ficha = {"texto": "cavaleiro de armadura de aço, cabelo loiro", "corpo": "heroico", "maos_livres": True}
    curto, comprido = (boneco3d.pedido_em_pe(ficha, "cima", cabelo_curto=c) for c in (True, False))
    assert "bare skin on the back of the neck" in curto and "bare skin" not in comprido
    loiro, pele = para_lab(np.array((230, 200, 110))), para_lab(np.array((240, 190, 160)))
    assert manequim.cabelo_curto({"cabeca": loiro, "nuca": pele}) and not manequim.cabelo_curto({"cabeca": loiro, "nuca": loiro})


def test_a_bota_comeca_na_mesma_altura_mesmo_com_a_calca_da_mesma_cor():
    marrom = dict.fromkeys(("coxa", "canela", "cano", "pe"), para_lab(np.array([110, 78, 50])))
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()} | marrom
    frente = manequim.vestido("baixo", cores, bota=1120)
    assert abs(manequim.alto_da_bota(frente, manequim.cores_da_roupa(frente)) - 1120) < 12
    assert manequim.alto_da_bota(manequim.vestido("baixo", cores), cores) is None


def test_as_pernas_de_costas_tem_a_largura_da_calca():
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()}
    fina, larga = (manequim.vestido("cima", cores, pernas=p) for p in (None, np.where(np.arange(1536) // 200 == 5, 105.0, 0)))
    pontos = [(np.asarray(d).min(-1) < 250)[1150].sum() for d in (fina, larga)]
    assert pontos[0] < 180 and abs(pontos[1] - 210) < 8
    saia = manequim.vestido("baixo", cores)
    ImageDraw.Draw(saia).rectangle((250, 800, 520, 1300), fill=(60, 90, 140))
    assert manequim.largura_das_pernas(saia) is None


def test_a_nuca_aparece_em_quem_tem_cabelo_curto():
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()} | {"nuca": para_lab(np.array([240, 200, 170]))}
    costas = np.asarray(manequim.vestido("cima", cores)).astype(int)
    assert np.abs(costas[310, 384] - [240, 200, 170]).max() < 60 and np.abs(costas[200, 384] - costas[310, 384]).max() > 60


def test_a_mao_clara_e_achada_ao_lado_da_manga_oliva_e_da_calca_marrom():
    roupa = {"mao": [250, 232, 214], "antebraco": [146, 144, 104], "braco": [146, 144, 104], "coxa": [100, 66, 48]}
    cores = {nome: para_lab(np.array(roupa.get(nome, cor))) for nome, cor in CORES.items()}
    costas = manequim.vestido("cima", cores)
    assert maos.fechar(costas, "cima") is not costas


@pytest.mark.parametrize("direcao", ["baixo", "cima", "esquerda"])
def test_cada_mao_do_boneco_e_um_pedaco_so(direcao):
    y0, y1, x0, x1 = manequim.janela_da_mao(direcao, 1, [0, 0, 0])
    assert y1 - y0 < 130 and x1 - x0 < 90


def test_a_barra_da_jaqueta_fica_na_mesma_altura_de_costas():
    cores = {nome: para_lab(np.array(cor)) for nome, cor in CORES.items()}
    frente = manequim.vestido("baixo", cores, barra=770)
    assert abs(manequim.barra_da_roupa(frente, cores) - 770) < 10
    assert manequim.barra_da_roupa(manequim.vestido("baixo", cores), cores) is None
    costas = manequim.vestido("cima", cores, **manequim.medidas(frente, cores, "cima"))
    r, _, b = np.asarray(costas)[740, 384].astype(int)
    assert b - r > 40


@pytest.mark.parametrize("arma", ["espada", "machado", "espada-longa", "machado-grande"])
@pytest.mark.parametrize("comeco", ["", "cabeca-"])
def test_poses_do_golpe_olham_para_o_lado_certo_e_o_relogio_fica_no_pulso_esquerdo(arma, comeco):
    meio = lambda onde: np.nonzero(onde.any(0))[0].mean()  # noqa: E731
    for n in range(1, 5):
        nome = f"{comeco}golpe-{arma}-{n}"
        cabeca = {d: manequim.meio_da_cabeca(nome, d) for d in ("baixo", "cima")}
        arma_dela = np.argwhere(np.asarray(manequim.arma_na_pose(nome, "esquerda")) > 127)  # de cima para baixo
        assert (arma_dela[0][1] > arma_dela[-1][1]) == (n == 2), f"{nome}: só no preparo a arma se inclina para trás"
        assert meio(manequim.pulso_do_relogio(nome, "baixo")) > cabeca["baixo"], nome
        assert meio(manequim.pulso_do_relogio(nome, "cima")) < cabeca["cima"], nome
        # de lado, a arma fica na mão de lá: o relógio, no pulso de cá, está longe dela
        da_arma = ndimage.distance_transform_edt(np.asarray(manequim.arma_na_pose(nome, "esquerda")) <= 127)
        assert da_arma[manequim.pulso_do_relogio(nome, "esquerda")].min() > 60, nome
