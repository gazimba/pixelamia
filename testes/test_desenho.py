"""Do desenho grande ao pixel art: redução, paleta e luz."""

import motor_falso
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps

from gerador.imagem import animar, armas, bonecos, capa, cores, grade, limpeza, rosto, vista
from gerador.imagem.reduzir import recortar, reduzir, reduzir_serie
from gerador.modelos import personagens


def test_reduzir_tamanho_fundo_e_contorno():
    im = reduzir(motor_falso.desenho(1), 64, 16, (10, 20, 30))
    a = np.asarray(im)
    assert max(im.size) == 64
    assert a[0, 0, 3] == 0 and set(np.unique(a[..., 3])) == {0, 255}
    # a borda puxa de leve para a cor de dentro
    assert ((np.abs(a[..., :3].astype(int) - (10, 20, 30)).max(-1) < 25) & (a[..., 3] > 0)).any()
    assert len(np.unique(a[a[..., 3] > 0][:, :3], axis=0)) <= 17


def test_reduzir_tira_sombra_e_recusa_vazio():
    im = motor_falso.desenho(1)
    com = im.copy()
    com.paste((224, 224, 225), (640, 900, 900, 960))
    assert abs(reduzir(com, 64).width - reduzir(im, 64).width) <= 1
    with pytest.raises(ValueError):
        reduzir(Image.new("RGB", (256, 256), "white"))


def test_serie_mantem_tamanho_e_paleta():
    qs = reduzir_serie([motor_falso.desenho(n) for n in (1, 2, 3)], 48, 16)
    assert len({q.size for q in qs}) == 1
    cores = {tuple(c) for q in qs for c in np.asarray(q).reshape(-1, 4) if c[3]}
    assert len(cores) <= 17


@pytest.mark.parametrize("px", [16, 24, 32, 48, 64, 80])
def test_tamanho_exato(px):
    for n in range(4):
        assert max(reduzir(motor_falso.desenho(n), px).size) == px
        assert max(reduzir(motor_falso.desenho(n).rotate(90), px).size) == px


@pytest.mark.parametrize("efeito", ["pulsar", "tremular", "correr", "holograma"])
def test_animar_so_mexe_na_luz(efeito):
    im = reduzir(motor_falso.desenho(1), 64)
    m = animar.achar_luz(im)
    assert m.any() and m.mean() < 0.4
    qs = animar.animar(im, efeito, m, 8, 0.8, 4, 6)
    assert len(qs) == 8 and all(q.size == (im.width + 12, im.height + 12) for q in qs)
    base = np.asarray(im)
    for q in qs:
        miolo = np.asarray(q)[6:-6, 6:-6]
        fixo = ~m & (base[..., 3] > 0)
        assert (miolo[fixo] == base[fixo]).all()
    assert len({q.tobytes() for q in qs}) > 1


def test_animar_por_cor_clicada_e_sem_area():
    im = reduzir(motor_falso.desenho(1), 64)
    meio = (im.width // 2, im.height // 2)
    m = animar.achar_cores(im, [meio])
    assert m[meio[1], meio[0]]
    with pytest.raises(ValueError):
        animar.animar(im, "pulsar", np.zeros_like(m))


def test_borda_do_fogo_fica_vermelha_e_a_do_corpo_escura():
    im = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(im).rectangle((60, 60, 199, 340), fill=(70, 70, 80))
    ImageDraw.Draw(im).rectangle((200, 60, 340, 340), fill=(255, 160, 30))
    a = np.asarray(reduzir(im, 32, 32, (46, 34, 47))).astype(int)
    y, x = np.nonzero(a[..., 3])
    m = (y.min() + y.max()) // 2
    corpo, fogo = a[m, x.min(), :3], a[m, x.max(), :3]
    assert corpo.max() < 70 and fogo[0] > 120 and fogo[0] > fogo[1] * 2


def test_intensidade_vai_do_opaco_ao_colorido():
    def croma(tom):
        a = np.asarray(cores.pintar([reduzir(motor_falso.desenho(1), 48)], 32, cores.INTENSIDADES[tom])[0])
        lab = cores.para_lab(a[a[..., 3] > 0][:, :3])
        return np.hypot(lab[:, 1], lab[:, 2]).mean()

    assert croma("opaco") < croma("natural") < croma("vivo") < croma("intenso")


def test_retoque_le_cada_pixel_no_lugar_e_recusa_outra_silhueta():
    s = reduzir(motor_falso.desenho(1), 48)
    grande = grade.ampliar(s)
    volta = grade.ler(grande, s)
    antes, depois = np.asarray(s), np.asarray(volta)
    assert (antes[..., 3] == depois[..., 3]).mean() > 0.99
    assert np.abs(antes.astype(int) - depois).max(-1).mean() < 1
    assert grade.ler(motor_falso.andando(3, 1024), s) is s


def test_retoque_escuro_e_clareado_e_troca_de_cor_e_recusada():
    s = reduzir(motor_falso.desenho(1), 64)
    grande = grade.ampliar(s)
    escuro = grade.ler(grande.point(lambda v: v if v > 238 else v // 2), s)
    corpo = np.asarray(s)[..., 3] > 0
    luz = [cores.para_lab(np.asarray(x)[corpo][:, :3])[:, 0].mean() for x in (s, escuro)]
    assert escuro is not s and abs(luz[0] - luz[1]) < 0.03
    assert grade.ler(Image.merge("RGB", grande.split()[::-1]), s) is s


def test_bota_branca_nao_some_e_vao_da_alca_some():
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((300, 100, 700, 500), outline="black", width=24)  # alça: branco todo cercado de traço
    d.rectangle((300, 400, 700, 900), fill=(230, 160, 90), outline="black", width=24)
    d.rectangle((324, 700, 500, 876), fill="white")  # bota: branco encostado em outra cor
    _, m = recortar(im)
    assert m[800, 400] and not m[250, 500]


def test_capa_inteira_e_reconhecida():
    boneco = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "cima")[0]
    vestido = capa.vestir(boneco)
    aberta = vestido.copy()
    ImageDraw.Draw(aberta).rectangle((430, 500, 594, 800), fill=(200, 60, 60))  # roupa no meio, capa só dos lados
    assert capa.inteira(vestido, capa.CFG["cinza"]) > capa.CFG["minimo"] > capa.inteira(aberta, capa.CFG["cinza"])


def test_parte_fina_nao_vira_risco_preto_e_borda_fica_mais_clara():
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((499, 100, 523, 800), fill=(200, 120, 60))  # poste com um ou dois pixels de largura no sprite
    d.rectangle((300, 780, 724, 960), fill=(200, 120, 60))
    s = reduzir(im, 64)
    a = np.asarray(s)
    assert (a[10:30, :, 0].max(1) > 120).all()
    b = np.asarray(cores.pintar([s], 32, cores.intensidade("natural"))[0])
    borda = cores.beirada(a[..., 3] > 0)
    assert b[borda][:, :3].mean() > a[borda][:, :3].mean()


def _retrato(olhos=True):
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((400, 400, 624, 916), fill=(40, 90, 140), outline="black", width=12)
    d.rectangle((400, 100, 624, 400), fill=(245, 200, 170), outline="black", width=12)
    for x, brilho in ((452, 452), (538, 562)) if olhos else ():
        d.rectangle((x, 215, x + 34, 248), fill=(20, 24, 40))
        d.rectangle((brilho, 224, brilho + 10, 248), fill="white")
    return im


@pytest.mark.parametrize("px, linhas, por_olho", [(48, 1, 1), (64, 1, 1), (104, 2, 1)])
def test_olhos_saem_limpos_e_iguais_dos_dois_lados(px, linhas, por_olho):
    s = np.asarray(reduzir(_retrato(), px, vista="frente")).astype(int)
    ys, xs = np.nonzero((s[..., :3] == rosto.CFG["branco"]).all(-1) & (s[..., 3] > 0))
    assert len(ys) == 2 * linhas * por_olho and len(set(ys)) == linhas
    a, b = xs.min(), xs.max()
    for y in set(ys):
        assert (s[y, a:a + 3] == s[y, b - 2:b + 1][::-1]).all() and s[y, a + 1].sum() < 600


def test_sem_olhos_o_desenho_fica_como_estava():
    assert reduzir(_retrato(False), 64, vista="frente").tobytes() == reduzir(_retrato(False), 64).tobytes()


def test_olho_de_lado_sai_limpo_e_perto_da_frente_do_rosto():
    im = _retrato(False)
    ImageDraw.Draw(im).rectangle((440, 215, 474, 248), fill=(20, 24, 40))
    ImageDraw.Draw(im).rectangle((464, 226, 474, 248), fill="white")
    s = np.asarray(reduzir(im, 64, vista="lado")).astype(int)
    ys, xs = np.nonzero((s[..., :3] == rosto.CFG["branco"]).all(-1) & (s[..., 3] > 0))
    assert len(ys) == 1 and xs[0] < s.shape[1] / 2
    assert s[ys[0] - 1, xs[0] - 1:xs[0] + 1].sum(-1).max() < 400 and s[ys[0] + 1, xs[0], :3].sum() > 550


def test_lado_igual_a_frente_e_reconhecido():
    pose = bonecos.pose(bonecos.AVENTURA, 0, True)
    frente, lado = (bonecos.desenhar(pose, d)[0] for d in ("baixo", "esquerda"))
    assert vista.virou(frente, frente) < vista.CFG["minimo"] < vista.virou(lado, frente)


def test_olhos_em_pele_escura():
    a = np.asarray(_retrato()).copy()
    a[(a == (245, 200, 170)).all(-1)] = (100, 62, 48)
    s = np.asarray(reduzir(Image.fromarray(a), 64, vista="frente")).astype(int)
    branco = np.multiply(rosto.CFG["branco"], rosto.CFG["tons_de_pele"][1]["tom_do_branco"]).astype(int)
    assert (s[..., :3] == branco).all(-1).sum() == 2


def test_capa_de_costas_usa_a_cor_da_frente():
    frente = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "baixo")[0].convert("RGB")
    ImageDraw.Draw(frente).rectangle((380, 450, 644, 860), fill=(40, 110, 200))
    cor = capa.cor_na_frente(frente)
    larga = frente.copy()
    ImageDraw.Draw(larga).rectangle((300, 700, 724, 860), fill=cor)
    assert np.abs(np.array(cor) - (40, 110, 200)).max() < 8
    costas = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "cima")[0]
    assert capa.vestir(costas, frente).getpixel((512, 600)) == cor
    estreita, aberta = (np.nonzero((np.asarray(capa.vestir(costas, f))[720] == cor).all(-1))[0] for f in (frente, larga))
    assert np.ptp(aberta) > np.ptp(estreita)


def test_vao_do_braco_e_ponto_claro_somem():
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((300, 100, 724, 960), fill=(90, 60, 150), outline="black", width=12)
    d.rectangle((400, 600, 430, 616), fill="white", outline="black", width=6)  # vão pequeno entre o braço e o corpo
    s = np.asarray(reduzir(im, 104, vista="costas")).astype(int)
    assert not (s[..., :3].min(-1) > 150).any()
    solto = Image.new("RGBA", (9, 9), (90, 60, 150, 255))
    solto.putpixel((4, 4), (240, 240, 240, 255))
    assert limpeza.tirar_soltos(solto).getpixel((4, 4)) == (90, 60, 150, 255)


def test_pontinhos_escuros_somem_das_costas_claras():
    costas = Image.new("RGBA", (12, 12), (190, 197, 190, 255))
    for p in ((4, 4), (5, 4), *((8, y) for y in range(12))):  # um rebite de dois pixels e um vinco comprido
        costas.putpixel(p, (46, 34, 47, 255))
    limpas = limpeza.tirar_pontos_escuros(costas)
    assert limpas.getpixel((4, 4)) == limpas.getpixel((5, 4)) == (190, 197, 190, 255)
    assert limpas.getpixel((8, 6)) == (46, 34, 47, 255)


def test_cor_forte_nao_passa_do_contorno():
    a = np.full((20, 20, 3), 200, np.uint8)
    a[10, 10] = 46, 34, 47
    novo = cores.realcar(a, np.ones((20, 20), bool), cores.intensidade(), 1)
    assert np.abs(novo[10, 10].astype(int) - (46, 34, 47)).max() <= 3


def test_pele_clara_nao_vira_o_branco_da_armadura():
    armadura, pele_na_sombra = [246, 244, 232], [242, 212, 176]
    tons = cores.para_lab(np.array([armadura, pele_na_sombra]))
    assert cores.mais_perto(np.array([[253, 231, 202]], np.uint8), tons)[0] == 1


def _guerreiro():
    """Figura de frente com escudo à direita, espada à esquerda e as pontas de uma capa azul."""
    im = Image.new("RGB", (512, 512), "white")
    d = ImageDraw.Draw(im)
    d.polygon([(200, 200), (312, 200), (360, 420), (152, 420)], fill=(40, 90, 200))
    d.rectangle((206, 60, 306, 460), fill=(70, 80, 50))  # cor clara seria sombra do chão
    d.ellipse((330, 210, 430, 340), fill=(120, 70, 40))
    d.polygon([(206, 280), (206, 300), (90, 420), (80, 405)], fill=(90, 100, 140))
    return im.resize((1024, 1024), Image.NEAREST)


def _repete_a_espada(desenho, coisas):
    """Desenha a espada também do lado do escudo, como o modelo às vezes faz."""
    espada = coisas.crop((512, 0, 1024, 1024)).transpose(Image.FLIP_LEFT_RIGHT)
    desenho.paste(espada, (0, 0), espada)


def test_escudo_e_espada_trocam_de_lado_de_costas():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    frente = _guerreiro()
    coisas = personagens.coisas_na_mao(ficha, "cima", frente)
    tem = np.asarray(coisas)[..., 3] > 0
    assert tem[500:600, 160:360].any() and tem[760:820, 820:860].any() and not tem[:, 410:614].any()
    corpo = personagens.boneco_vestido(ficha, "cima", frente)
    assert armas.aparecem(armas.por_atras(corpo, coisas), corpo, coisas) > armas.CFG["minimo"] > armas.aparecem(corpo, corpo, coisas)
    assert personagens.coisas_na_mao(ficha | {"texto": "guerreiro de capa azul"}, "cima", frente) is None


def test_referencia_de_costas_perde_a_capa_e_guarda_o_escudo():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    vista_de_costas = np.asarray(personagens.quem_mostrar(ficha, "cima", _guerreiro()))
    assert tuple(vista_de_costas[830, 1024 - 708]) == (255, 255, 255) and tuple(vista_de_costas[550, 1024 - 800]) == (120, 70, 40)


def test_espada_repetida_de_costas_some():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    frente = _guerreiro()
    coisas = personagens.coisas_na_mao(ficha, "cima", frente)
    certo = armas.por_atras(personagens.boneco_vestido(ficha, "cima", frente), coisas)
    repetida = certo.copy()
    _repete_a_espada(repetida, coisas)
    limpo = np.asarray(personagens.sem_repetidas(ficha, "cima", frente, repetida))
    ponta = int(np.nonzero(np.asarray(coisas)[790, 512:, 3])[0].mean()) + 512
    assert tuple(limpo[790, 1023 - ponta]) == (255, 255, 255) and tuple(limpo[790, ponta]) == (90, 100, 140)
    assert personagens.sem_repetidas(ficha, "cima", frente, certo) is certo


def test_rosto_quase_branco_ganha_tom_de_pele():
    im = Image.new("RGB", (400, 1000), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((100, 20, 300, 960), fill=(150, 150, 165))
    d.rectangle((100, 20, 300, 260), fill=(225, 160, 135))
    d.ellipse((130, 90, 270, 250), fill=(254, 246, 236))
    d.rectangle((140, 400, 260, 600), fill=(254, 246, 236))  # roupa clara fica clara
    rgb, m = recortar(im)
    novo = rosto.corar(rgb, m, "frente")
    assert novo[170, 200, 2] < 225 and (novo[500, 200] == rgb[500, 200]).all()
    assert rosto.corar(rgb, m, "costas") is rgb


def test_perna_aberta_nao_vai_junto_com_o_escudo():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    frente = _guerreiro()
    ImageDraw.Draw(frente).polygon([(560, 660), (612, 660), (740, 920), (640, 920)], fill=(150, 150, 150))
    tem = np.asarray(personagens.coisas_na_mao(ficha, "cima", frente))[..., 3] > 0
    assert tem[500:600, 160:360].any() and tem[760:820, 820:860].any() and not tem[860:, :500].any()


def test_arma_que_ficaria_atras_vai_para_a_frente_de_lado():
    ficha = {"texto": "guerreiro com um machado", "corpo": "detalhado"}
    a_frente = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(a_frente)
    d.rectangle((420, 100, 604, 940), fill=(120, 90, 80))
    d.rectangle((200, 150, 230, 800), fill=(90, 60, 40))
    atras = ImageOps.mirror(a_frente)
    assert personagens.quem_mostrar(ficha, "esquerda", a_frente) is a_frente
    assert personagens.quem_mostrar(ficha, "esquerda", atras).tobytes() == a_frente.tobytes()


def test_capa_de_costas_tem_o_comprimento_da_frente():
    def barra(ate):
        frente = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "baixo")[0].convert("RGB")
        ImageDraw.Draw(frente).rectangle((300, 450, 724, ate), fill=(40, 110, 200))
        costas = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "cima")[0]
        azul = np.asarray(capa.vestir(costas, frente, (50, 100, 200))).astype(int)
        return np.nonzero((azul[..., 2] > azul[..., 0] + 60).any(1))[0][-1]
    assert barra(860) > barra(790) + 20


def test_iris_nao_pega_o_roxo_do_cabelo():
    im = np.full((60, 60, 3), (240, 205, 180), np.uint8)
    im[20:40, 5:9] = im[20:40, 51:55] = (110, 70, 100)  # cabelo na sombra
    im[20:26, 5:25] = im[20:26, 35:55] = (20, 16, 24)
    im[28:38, 12:20] = im[28:38, 40:48] = (170, 104, 50)
    iris = rosto._iris(im, rosto.Olhos(20, (5, 35), 20, 20), np.array([240, 205, 180]))
    assert iris[0] > iris[1] > iris[2] + 20


def test_de_lado_o_escudo_vai_para_cima_do_corpo():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    guia = np.asarray(personagens.boneco(ficha, "esquerda", _guerreiro())).astype(int)
    escudo = np.nonzero(np.abs(guia - (120, 70, 40)).max(-1) < 6)
    espada = np.nonzero(np.abs(guia - (90, 100, 140)).max(-1) < 6)
    assert abs(escudo[1].mean() - 512) < 90 and espada[1].mean() < escudo[1].min()


def test_capa_so_tem_curvas_de_capuz_se_houver_capuz():
    costas = bonecos.desenhar(bonecos.pose(bonecos.AVENTURA, 0, True), "cima")[0]
    com, sem = (np.asarray(capa.vestir(costas, capuz=x)).astype(int) for x in (True, False))
    assert np.abs(com - sem).max(-1).any()


def test_de_lado_a_capa_cai_atras_das_costas():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    guia = np.asarray(personagens.boneco(ficha, "esquerda", _guerreiro())).astype(int)
    azul = np.nonzero(np.abs(guia - (40, 90, 200)).max(-1) < 6)
    assert len(azul[1]) > 5000 and np.median(azul[1]) > 540


def test_pedaco_grande_longe_do_guia_perde_pontos():
    ficha = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}
    guia = personagens.boneco(ficha, "cima", _guerreiro())
    voando = guia.copy()
    ImageDraw.Draw(voando).polygon([(420, 560), (40, 700), (40, 860), (420, 860)], fill=(40, 90, 200))
    minimo = 1 - armas.CFG["sobra"]["ate"]
    assert armas.sem_sobra(voando, guia) < minimo < armas.sem_sobra(guia, guia)


def test_arma_repetida_de_costas_ou_na_frente_do_corpo_e_recusada():
    ficha, frente = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}, _guerreiro()
    coisas, corpo = personagens.coisas_na_mao(ficha, "cima", frente), personagens.boneco_vestido(ficha, "cima", frente)
    costas = armas.por_atras(corpo, coisas)
    com_duas = costas.copy()
    _repete_a_espada(com_duas, coisas)
    assert armas.uma_de_cada(costas, corpo, coisas) == 1 and armas.uma_de_cada(com_duas, corpo, coisas) == 0

    lado, ate = personagens.boneco(ficha, "esquerda", frente), personagens.onde_comeca_o_corpo(ficha, "esquerda", frente)
    outra = lado.copy()
    ImageDraw.Draw(outra).polygon([(ate, 500), (ate, 540), (ate - 260, 260), (ate - 240, 230)], fill=(90, 100, 140))
    minimo = 1 - armas.CFG["sobra"]["ate_de_lado"]
    assert armas.sem_sobra(outra, lado, ate) < minimo <= armas.sem_sobra(lado, lado, ate)


def test_segundo_escudo_atras_do_braco_e_cabo_sobrando_sao_recusados():
    ficha, frente = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}, _guerreiro()
    corpo, guia = personagens.boneco_vestido(ficha, "cima", frente), personagens.boneco(ficha, "cima", frente)
    arma, lado = personagens.arma_de_costas(ficha, frente)
    com_outro = guia.copy()
    ImageDraw.Draw(com_outro).rectangle((512, 560, 860, 830), fill=(120, 70, 40))  # o vão entre a capa e a espada
    cheio = 1 - armas.CFG["vao"]["cheio"]
    assert armas.braco_solto(com_outro, corpo, guia, arma, lado) < cheio <= armas.braco_solto(guia, corpo, guia, arma, lado)

    com_cabo, beira = guia.copy(), int(np.nonzero(armas.corpo(guia).any(0))[0][0 if lado > 0 else -1])
    ImageDraw.Draw(com_cabo).rectangle((beira - 60, 400, beira + 60, 450), fill=(90, 60, 40))
    tamanho = 1 - armas.CFG["cabo_extra"]["tamanho"]
    assert armas.so_o_escudo(com_cabo, guia, lado) < tamanho <= armas.so_o_escudo(guia, guia, lado)


def test_de_costas_o_braco_abre_ate_a_arma_que_fica_atras_dele():
    ficha, frente = {"texto": "ferreiro com um martelo", "corpo": "detalhado"}, Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(frente)
    d.rectangle((412, 120, 612, 920), fill=(70, 80, 50))
    d.rectangle((330, 200, 350, 600), fill=(90, 60, 40))
    d.rectangle((300, 180, 380, 240), fill=(90, 100, 140))
    d.ellipse((308, 460, 372, 524), fill=(210, 140, 110))
    guia, coisas = np.asarray(personagens.boneco(ficha, "cima", frente)).astype(int), personagens.coisas_na_mao(ficha, "cima", frente)
    cabo = np.nonzero(np.asarray(coisas)[420, :, 3])[0].mean()
    assert abs(cabo - (512 + armas.CFG["mao"]["longe"] * 800)) < 15  # antes estava a 172 do meio
    braco = guia[492, 640:int(cabo)]
    assert (np.ptp(braco, -1) == 0).all() and (braco < armas.CFG["fundo"]).mean() > 0.6  # só o braço cinza, que cobre o cabo
    assert np.ptp(guia[420, int(cabo)]) > 0
    quem = np.asarray(personagens.quem_mostrar(ficha, "cima", frente))
    assert (quem[:, 690:] == 255).all() and (quem[500, 512] != 255).any()  # sem a arma de frente


def test_costas_nuas_de_quem_esta_vestido_sao_recusadas():
    vestido = _guerreiro()
    nu = vestido.copy()
    ImageDraw.Draw(nu).rectangle((412, 200, 612, 700), fill=(240, 180, 160))
    assert vista.vestido(vestido, vestido) == 1 and vista.vestido(nu, nu) == 1  # sem camisa de frente, pode sem camisa de costas
    assert vista.vestido(nu, vestido) < vista.CFG["vestido"]


def test_pulseira_nao_sobra_depois_da_mao():
    im, mao = Image.new("RGBA", (1024, 1024), (90, 60, 40, 255)), armas.Mao(700.0, 500.0, 100.0, 800.0, (0.0, 1.0), 1)
    limpa = np.asarray(armas.so_a_arma(im, mao, cabo_liso=True))[..., 3]
    assert limpa[500, 700] and not limpa[500, 760] and not limpa[500, 640] and limpa[250, 760] and limpa[500, 300]


def test_escudo_que_some_de_costas_e_recusado_mesmo_com_a_arma_certa():
    ficha, frente = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}, _guerreiro()
    corpo, coisas = personagens.boneco_vestido(ficha, "cima", frente), personagens.coisas_na_mao(ficha, "cima", frente)
    sem_escudo = np.asarray(coisas).copy()
    sem_escudo[:, :512, 3] = 0
    assert armas.aparecem(armas.por_atras(corpo, Image.fromarray(sem_escudo)), corpo, coisas) < armas.CFG["minimo"]


def test_anel_claro_perto_do_chao_nao_parte_a_lanca():
    im = Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((412, 120, 612, 920), fill=(70, 80, 50))
    d.rectangle((730, 60, 756, 920), fill=(60, 35, 25))
    d.rectangle((735, 860, 756, 885), fill=(200, 196, 185))  # encosta no fundo pela direita, sem traço escuro
    assert recortar(im)[1][872, 735:754].all()
    d.rectangle((640, 890, 720, 925), fill=(200, 198, 196))  # sombra solta no chão continua saindo
    assert not recortar(im)[1][905, 660:700].any()


def test_cabo_do_machado_continua_abaixo_da_mao():
    ficha, frente = {"texto": "ferreiro com um martelo", "corpo": "detalhado"}, Image.new("RGB", (1024, 1024), "white")
    d = ImageDraw.Draw(frente)
    d.rectangle((412, 120, 612, 920), fill=(70, 80, 50))
    d.rectangle((330, 200, 350, 510), fill=(90, 60, 40))  # o cabo acaba na mão
    d.rectangle((300, 180, 380, 240), fill=(90, 100, 140))
    d.ellipse((308, 460, 372, 524), fill=(210, 140, 110))
    coisas = np.asarray(personagens.coisas_na_mao(ficha, "cima", frente))
    assert (coisas[560, 640:, 3] > 0).sum() > 10 and not (coisas[720, 640:, 3] > 0).any()


def test_espada_e_escudo_trocados_de_lado_nao_sao_cortados():
    ficha, frente = {"texto": "guerreiro de capa azul, com uma espada e um escudo", "corpo": "detalhado"}, _guerreiro()
    corpo, coisas = personagens.boneco_vestido(ficha, "cima", frente), personagens.coisas_na_mao(ficha, "cima", frente)
    trocado = armas.por_atras(corpo, coisas.transpose(Image.FLIP_LEFT_RIGHT))
    assert armas.aparecem(trocado, corpo, coisas) < armas.CFG["minimo"]
    assert armas.sem_repetidas(trocado, corpo, coisas) is trocado
