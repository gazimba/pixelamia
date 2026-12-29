"""Transforma o que a pessoa pediu em trabalhos para o motor. É aqui que o pedido em inglês é montado."""
import io
import random
from functools import partial
from itertools import count

from PIL import Image

from ..configuracao import ANGULOS, CONFIG, MOLDES
from ..erros import AgoraNao, ErroDePedido
from ..imagem import (
    armas,
    capa,
    conferir,
    conferir_pose,
    empunhar,
    folha,
    fundo_colorido,
    grade,
    manequim,
    maos,
    punho,
    remendo,
    tamanho,
    vista,
)
from ..imagem.basico import abrir_enviada, centralizar, desenhar_molde, encolher
from ..imagem.cores import intensidade
from ..modelos import boneco3d, objetos, personagens, projetos, vestiario
from ..textos import temas
from ..textos.dicionario import traduzir
from .fila import Fila, Trabalho
from .motor import Motor, pasta_do_motor

motor = Motor(CONFIG["motor"])
fila = Fila(motor)
RETOQUE = CONFIG["retoque"]


def semente_nova():
    return random.randrange(2**31)


def _nos_estilos(projeto, estilos, temas_pedidos):
    """O projeto visto em cada estilo pedido; sem nenhum, no estilo dele mesmo. Confere também os temas."""
    temas.conferir(temas_pedidos)
    return [(e, projetos.com_estilo(projeto, e)) for e in dict.fromkeys(estilos)] or [(None, projeto)]


def _retocar(sprite, pedido, cores):
    """Segundo passo: o modelo melhora o sprite já pequeno, pixel por pixel. Se nenhuma tentativa servir, fica o próprio sprite."""
    if not RETOQUE["ligado"] or cores < RETOQUE["cores_minimas"]:
        return sprite
    grande = motor.enviar(grade.ampliar(sprite), "pixelamia-retoque.png")
    for _ in range(RETOQUE["tentativas"]):
        novo = grade.ler(Image.open(io.BytesIO(motor.gerar(RETOQUE[pedido], semente_nova(), [grande]))), sprite)
        if novo is not sprite:
            return novo
    return sprite


# ---------- objetos ----------
def _desenhar_objeto(ident, proj, referencia, ficha):
    semente = semente_nova()
    enviadas = [motor.enviar(referencia)] if referencia is not None else []
    dado = motor.gerar(ficha["pedido"], semente, enviadas)
    projeto = projetos.com_estilo(projetos.ler(proj), ficha["estilo"])
    pequeno = encolher(Image.open(io.BytesIO(dado)), ficha["px"], projeto)
    if RETOQUE["objetos"]:
        pequeno = _retocar(pequeno, "objeto", projeto["cores"])
    objetos.novo(proj, ident, dado, pequeno, semente=semente, **ficha)


def _por_objeto(proj, quantas, referencia, **ficha):
    fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_objeto, proj=proj, referencia=referencia, ficha=ficha)] * quantas))


def pedir_objeto(proj, texto, px, quantas, molde="livre", toques=(), temas_pedidos=(), estilos=(), imagem=None, tom=None):
    projeto = projetos.ler(proj)
    projetos.so_de_pixels(estilos)
    tom = intensidade(tom)["id"]
    angulo = ANGULOS[projeto["angulo"]]
    if molde not in MOLDES or any(not 0 <= t < len(projeto["toques"]) for t in toques):
        raise ErroDePedido("Opção desconhecida.")
    vistos = _nos_estilos(projeto, estilos, temas_pedidos)
    referencia, tipo = None, "texto"
    if imagem:
        referencia, tipo, molde = centralizar(abrir_enviada(imagem)), "imagem", "imagem"
    elif MOLDES[molde]["formas"] and angulo["moldes"]:
        referencia, tipo = desenhar_molde(MOLDES[molde]), "molde"
    # o objeto escrito vem sempre primeiro; tema e detalhes só mudam a aparência dele
    partes = [traduzir(texto), temas.frase(temas_pedidos, "objeto", texto), *(projeto["toques"][t]["texto"] for t in toques)]
    descricao = ", ".join(filter(None, partes))
    for estilo, visto in vistos:
        tracos = ", ".join([visto["estilo"], angulo["texto"], CONFIG["acabamento"]])
        pedido = CONFIG["pedidos"][tipo].replace("{estilo}", tracos).replace("{texto}", descricao)
        _por_objeto(proj, quantas, referencia, texto=texto, pedido=pedido, px=px, molde=molde, origem=None, estilo=estilo,
                    temas=list(temas_pedidos), intensidade=tom)


def pedir_mudanca(proj, ident, texto, quantas):
    """Versões novas de um objeto pronto, com só uma coisa diferente."""
    objeto = objetos.ler(proj, ident)
    _por_objeto(proj, quantas, objetos.abrir(proj, ident, "grande"), texto=texto,
                pedido=CONFIG["pedidos"]["mudar"].replace("{texto}", traduzir(texto)), px=objeto["px"], molde=objeto["molde"],
                origem=ident, estilo=objeto.get("estilo"), temas=objeto.get("temas", []), intensidade=objeto.get("intensidade"))


# ---------- personagens ----------
def _detalhar(ficha, pequeno):
    """Redesenha a frente com dobras, bolsos e costuras do tamanho certo para o sprite. As outras direções copiam deste desenho."""
    grande = motor.enviar(grade.ampliar(pequeno), "pixelamia-roupa.png")
    return motor.gerar(personagens.pedido_de_detalhe(ficha), semente_nova(), [grande])


def _repetir(gerar, nota, cfg):
    """Repete o desenho até a nota dele chegar ao mínimo. Se nenhum chegar, fica o melhor."""
    melhor, maior = None, -1
    for _ in range(cfg["tentativas"]):
        dado = gerar()
        agora = nota(Image.open(io.BytesIO(dado)))
        if agora > maior:
            melhor, maior = dado, agora
        if maior >= cfg["minimo"]:
            break
    return melhor


def _conferencia_das_costas(ficha, base, tambem=()):
    """De costas valem a roupa e a capa inteira. A nota é a da pior parte, em relação ao mínimo dela."""
    notas = [(partial(vista.vestido, frente=base), vista.CFG["vestido"])] if personagens.e_gente(ficha) else []
    notas += tambem
    if personagens.mostra_capa(ficha, "cima"):
        cor = capa.cor_do_pano(base, personagens.cor_da_capa(ficha))
        notas.append((partial(capa.inteira, cor=cor), capa.CFG["minimo"]))
    elif notas and not personagens.tem_coisas_na_mao(ficha):  # a capa cobre os ombros, e a arma esconde o braço
        notas.append((partial(vista.mesma_roupa, frente=base), vista.CFG["mesma_roupa"]))
    return _a_pior(notas, capa.CFG["tentativas"]) if notas else None


def _conferencia_do_lado(ficha, direcao, base):
    """De lado valem o corpo virado e uma arma só na frente dele."""
    notas = [(partial(vista.virou, frente=personagens.do_lado_certo(ficha, direcao, base)), vista.CFG["minimo"])]
    guia = personagens.boneco(ficha, direcao, base)
    if guia and personagens.tem_coisas_na_mao(ficha):
        ate = personagens.onde_comeca_o_corpo(ficha, direcao, base)
        notas.append((partial(armas.sem_sobra, guia=guia, ate=ate), 1 - armas.CFG["sobra"]["ate_de_lado"]))
    return _a_pior(notas, vista.CFG["tentativas"])


def _a_pior(notas, tentativas):
    """Nota de 0 a 1 do desenho, pela pior de várias. Cada uma vem com o mínimo dela."""
    return lambda desenho: min(1, *(nota(desenho) / minimo for nota, minimo in notas)), {"tentativas": tentativas, "minimo": 1}


def _conferencia(ficha, direcao, base, tambem=()):
    """O que conferir no desenho desta direção: (nota, ajustes), ou None quando não há o que conferir."""
    if direcao == "cima" and base is not None:
        return _conferencia_das_costas(ficha, base, tambem)
    if direcao not in (personagens.FRENTE, "cima") and base is not None:
        return _conferencia_do_lado(ficha, direcao, base)
    return None


def _abrir(dado):
    return Image.open(io.BytesIO(dado)).convert("RGB")


def _em_png(im):
    saida = io.BytesIO()
    im.save(saida, "PNG")
    return saida.getvalue()


def _enviar(imagens):
    return [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate(imagens) if im is not None]


def _desenho_grande(ficha, direcao, base, estilo, guia=None, pose="", tambem=(), como=None):
    """Uma direção sobre o boneco cinza que fixa a pose. `base` é a imagem que mostra quem é o personagem.

    `guia` e `pose`: outro boneco e o que ele faz, por escrito. `tambem`: mais conferências, como (nota, mínimo).
    `como`: uma imagem que mostra só o estilo do desenho.
    """
    guia = guia or personagens.boneco(ficha, direcao, base)
    enviadas = _enviar([personagens.quem_mostrar(ficha, direcao, base), guia, como])
    pedido = personagens.pedido_de_desenho(ficha, direcao, estilo, primeiro=base is None, pose=pose, no_estilo=como is not None)

    def gerar():
        return motor.gerar(pedido, semente_nova(), enviadas)

    conferir = _conferencia(ficha, direcao, base, tambem)
    return _repetir(gerar, *conferir) if conferir else gerar()


def _no_boneco_3d(ficha, direcao, base, estilo, como=None):
    """Uma direção de mãos livres, desenhada sobre o boneco 3D em pé.

    A frente nasce do boneco cinza. As outras nascem do boneco pintado com as cores dela, que entra sem mãos e sem botas: se o modelo
    as visse, desenharia as mesmas viradas para a frente.
    """
    frente, curto = direcao == personagens.FRENTE, False
    if frente:
        imagens, tom = [manequim.cinza(direcao), base or como], None
    else:
        inteira = manequim.em_pe(base, no_lugar=ficha.get("em_pe", False))
        cores = manequim.cores_da_roupa(inteira)
        boneco = manequim.vestido(direcao, cores, **manequim.medidas(inteira, cores, direcao))
        imagens, tom = [boneco, manequim.so_a_roupa(inteira, direcao)], maos.cor(inteira)
        curto = manequim.cabelo_curto(cores)
    pedido = boneco3d.pedido_em_pe(ficha, direcao, "quem" if frente and base else "como" if frente and como else None, curto)
    enviadas = _enviar(imagens)

    def gerar():
        dado = motor.gerar(pedido, semente_nova(), enviadas, manequim.TAMANHO)
        return _em_png(manequim.no_quadrado(maos.fechar(_abrir(dado), direcao, boneco3d.com_relogio(ficha), tom)))

    if frente:
        return gerar()
    return _repetir(gerar, lambda desenho: conferir.nota(manequim.em_pe(desenho), inteira, direcao), conferir.CFG | {"minimo": 1})


def _seguindo_a_folha(proj, ficha, direcao, base, estilo):
    """Redesenha a vista que a pessoa enviou. Não há boneco nem arma posta depois: a pose e tudo o que ele leva já estão nela."""
    de_frente = direcao == personagens.FRENTE
    enviada = base if de_frente else personagens.apoio(proj, ficha["id"], f"folha-{direcao}")
    referencias = _enviar([enviada] if de_frente else [enviada, base])
    pedido = personagens.pedido_de_seguir(ficha, direcao, estilo)
    return _repetir(lambda: motor.gerar(pedido, semente_nova(), referencias), partial(folha.seguiu, vista=enviada), folha.CFG)


def _de_maos_vazias(proj, ficha, base):
    """A frente sem nada nas mãos, desenhada uma vez por personagem."""
    livre = personagens.apoio(proj, ficha["id"], "maos-vazias")
    if livre is None:
        dado = motor.gerar(personagens.pedido_sem_armas(ficha), semente_nova(), [motor.enviar(base)])
        personagens.guardar_apoio(proj, ficha["id"], "maos-vazias", dado)
        livre = _abrir(dado)
    return livre


def _armado_depois(proj, ficha, direcao, base, estilo):
    """Desenha a direção de mãos vazias e só então põe as armas e o escudo da frente. Assim o corpo vira de verdade."""
    livre = _de_maos_vazias(proj, ficha, base)
    virado = _abrir(_desenho_grande(personagens.de_maos_vazias(ficha), direcao, livre, estilo))
    enviadas = _enviar([virado, base])
    pedido = personagens.pedido_de_armar(ficha, direcao)
    return _repetir(lambda: motor.gerar(pedido, semente_nova(), enviadas), *_conferencia_do_lado(ficha, direcao, base))


def _pecas_sozinhas(proj, ficha, base):
    """A arma inteira e o lado de dentro do escudo, desenhados à parte uma vez por personagem."""
    prontas = {}
    for nome, (pedido, proporcao) in personagens.pecas_sozinhas(ficha).items():
        im = personagens.apoio(proj, ficha["id"], nome)
        if im is None:
            enviada = motor.enviar(base)
            dado = _repetir(partial(lambda p, e: motor.gerar(p, semente_nova(), [e]), pedido, enviada),
                            partial(empunhar.e_a_peca, proporcao=proporcao), {"tentativas": empunhar.CFG["tentativas"], "minimo": 1})
            personagens.guardar_apoio(proj, ficha["id"], nome, dado)
            im = _abrir(dado)
        prontas[nome] = empunhar.recorte(im)
    return prontas


def _costas_armadas(proj, ficha, base, estilo):
    """De costas, o corpo é desenhado de punho fechado no lugar certo, e a arma e o escudo entram em camadas.

    Vendo a mão da frente, o modelo repete os dedos nas costas; por isso ele nunca vê o personagem de costas com a arma.
    """
    arma, pega, escudo = personagens.na_mao_de_costas(ficha, base)
    if not pega and not escudo:
        return _desenho_grande(ficha, "cima", base, estilo)
    livre, atras, na_frente = _de_maos_vazias(proj, ficha, base), [], ()
    guia, pose, tambem, dobrado = None, "", (), bool(pega) and personagens.braco_dobrado(ficha)
    if pega:
        guia = personagens.boneco_vestido(ficha, "cima", base, pega)
        pose = personagens.CFG["punho_de_costas"]["dobrado" if dobrado else "caido"]
        tambem = [(partial(empunhar.punho_no_lugar, pega=pega, dobrado=dobrado), empunhar.CFG["punho"]["minimo"])]
    costas = _abrir(_desenho_grande(personagens.de_maos_vazias(ficha), "cima", livre, estilo, guia, pose, tambem))
    costas = vista.sem_tinta(costas, base)
    sozinhas = _pecas_sozinhas(proj, ficha, base)
    if escudo:
        atras.append(empunhar.escudo_no_braco(costas, sozinhas["escudo"], escudo, armas.altura_de(base)))
    if pega:
        mao = empunhar.achar_punho(costas, pega, dobrado)
        cabo, lamina = empunhar.arma_na_mao(costas.size, sozinhas["arma"], pega, mao, arma, pela_guarda=not dobrado)
        if dobrado:
            atras.append(cabo)
        else:
            costas, antebraco, fechada = punho.fechar(costas, mao, pega)
            na_frente = [cabo, antebraco, fechada, lamina]
    return _em_png(empunhar.em_camadas(costas, atras, na_frente))


def _desenho_da_direcao(proj, ficha, direcao, base, estilo, como):
    """O desenho grande, pelo caminho que serve para este personagem."""
    if personagens.segue_a_folha(ficha, direcao):
        return _seguindo_a_folha(proj, ficha, direcao, base, estilo)
    if boneco3d.usa(ficha):
        return _no_boneco_3d(ficha, direcao, base, estilo, como)
    if base is not None and direcao != personagens.FRENTE and personagens.arma_depois(ficha, direcao):
        armar = _costas_armadas if direcao == "cima" else partial(_armado_depois, direcao=direcao)
        return armar(proj, ficha, base=base, estilo=estilo)
    return _desenho_grande(ficha, direcao, base, estilo, como=como)


def _desenhar(proj, ficha, direcao, base, como=None):
    """Desenho grande e sprite de uma direção. `como`: imagem que mostra só o estilo."""
    projeto = projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))
    dado = _desenho_da_direcao(proj, boneco3d.para_desenhar(ficha), direcao, base, projeto["estilo"], como)
    pequeno = personagens.pequeno(proj, ficha, direcao, dado)
    if personagens.e_liso(ficha):
        return dado, pequeno
    if direcao == personagens.FRENTE and personagens.CORPOS[ficha["corpo"]].get("mais_detalhe"):
        dado = _detalhar(ficha, pequeno)
        ficha.pop("passo")  # o desenho é outro: a escala sai dele
        pequeno = personagens.pequeno(proj, ficha, direcao, dado)
    return dado, _retocar_personagem(ficha, direcao, pequeno, projeto)


def _retocar_personagem(ficha, direcao, pequeno, projeto):
    if personagens.e_liso(ficha) or not personagens.CORPOS[ficha["corpo"]].get("retoque", True):
        return pequeno
    return _retocar(pequeno, "de_costas" if direcao == "cima" else "personagem", projeto["cores"])


def _desenhar_frente(ident, proj, ficha, imagem, vistas=None, como=None):
    """`vistas`: as outras direções da folha enviada, que ficam guardadas para quando forem pedidas."""
    ficha = dict(ficha)  # cada tentativa tem a sua escala
    personagens.novo(proj, ident, ficha, *_desenhar(proj, ficha, personagens.FRENTE, imagem, como))
    for direcao, im in (vistas or {}).items():
        personagens.guardar_apoio(proj, ident, f"folha-{direcao}", _em_png(im))


def _desenhar_direcao(_, proj, ident, direcao):
    ficha = personagens.ler(proj, ident)
    with Image.open(personagens.pasta(proj, ident) / f"{personagens.FRENTE}-bruto.png") as frente:
        base = frente.convert("RGB")
    dado, pequeno = _desenhar(proj, ficha, direcao, base)
    avisos = []
    if boneco3d.usa(ficha):
        avisos = conferir.avisos(manequim.em_pe(_abrir(dado)), manequim.em_pe(base, no_lugar=ficha.get("em_pe", False)), direcao)
    personagens.por_direcao(proj, ident, direcao, dado, pequeno, avisos)


def _corrigir(_, proj, ident, direcao, desenho, circulos, pedido):
    """Redesenha só a parte marcada. `desenho` é o que a pessoa via quando marcou."""
    if personagens.brutos(proj, ident).get(direcao) != desenho:
        raise ValueError("O desenho mudou enquanto o pedido esperava. Marque a parte de novo.")
    marca = remendo.pintar_marca(desenho.size, personagens.no_desenho_original(proj, ident, direcao, circulos))
    caixa = remendo.em_volta(marca)
    para_olhar, dentro = remendo.preparar(desenho, marca, caixa)
    dado = motor.gerar(pedido, semente_nova(), _enviar(para_olhar), dentro[0].size,
                       [motor.enviar(im, f"pixelamia-{nome}.png") for im, nome in zip(dentro, ("inteiro", "onde"))])
    personagens.corrigir(proj, ident, direcao, _em_png(remendo.juntar(desenho, _abrir(dado), marca, caixa)), circulos)


def _vestir(proj, ficha, frente, roupa, pecas):
    """A frente da pessoa com a roupa e as peças. Sem nada para pôr, é a própria frente."""
    if not roupa and not pecas:
        return _em_png(frente)
    nomes = [vestiario.nome_no_personagem(p) for p in pecas]
    imagens = [frente, *(vestiario.desenho_grande(proj, p) for p in pecas)]
    enviadas = _enviar(imagens)
    return motor.gerar(personagens.pedido_de_roupa(ficha, ", ".join(filter(None, [roupa, *nomes])), nomes), semente_nova(), enviadas)


def _trocar_roupa(novo, proj, ident, roupa, pecas):
    """Outro personagem, com o rosto e a pose do primeiro, vestindo a roupa nova e segurando as peças escolhidas.

    Primeiro a roupa e o chapéu, de mãos vazias; depois as armas. As outras direções saem da frente nova, pelo mesmo caminho
    de um personagem comum.
    """
    de = personagens.ler(proj, ident)
    na_mao = [p for p in pecas if p["parte"] != "cabeca"]
    no_corpo = [p for p in pecas if p["parte"] == "cabeca"]
    nomes = [vestiario.nome_no_personagem(p) for p in (*no_corpo, *na_mao)]
    ficha, projeto = personagens.de_roupa_nova(de, roupa, nomes), projetos.com_estilo(projetos.ler(proj), de["estilo"])
    vestida = personagens.de_roupa_nova(de, roupa, nomes[:len(no_corpo)])
    livre = _vestir(proj, vestida, personagens.brutos(proj, ident)[personagens.FRENTE], roupa, no_corpo)
    dado = _vestir(proj, ficha, _abrir(livre), "", na_mao)
    pequeno = personagens.pequeno(proj, ficha, personagens.FRENTE, dado)
    personagens.novo(proj, novo, ficha, dado, _retocar_personagem(ficha, personagens.FRENTE, pequeno, projeto))
    if na_mao and not personagens.tem_coisas_na_mao(vestida):
        personagens.guardar_apoio(proj, novo, "maos-vazias", livre)
    for direcao in personagens.brutos(proj, ident):
        if direcao != personagens.FRENTE:
            _desenhar_direcao(None, proj, novo, direcao)


def _desenhar_poses(proj, ficha, direcao, movimento):
    """Os desenhos das poses que o vídeo não sabe fazer, como o meio de um rolamento."""
    poses = personagens.poses_de(ficha, movimento, direcao)
    brutos = personagens.brutos(proj, ficha["id"])
    feitas = []
    for pose in poses:
        vista_dela = personagens.vista_da_pose(direcao, pose)
        mostrar = personagens.quem_mostrar_na_pose(ficha, vista_dela, brutos, pose)
        enviadas = _enviar(mostrar)
        feitas.append(motor.gerar(personagens.pedido_de_pose(ficha, vista_dela, pose), semente_nova(), enviadas))
    return feitas


def _na_pose_3d(proj, ficha, direcao, pose):
    """O sprite dele na pose do boneco 3D, com o corpo no mesmo lugar do parado."""
    frente = manequim.em_pe(personagens.brutos(proj, ficha["id"])[personagens.FRENTE], no_lugar=ficha.get("em_pe", False))
    boneco = manequim.na_pose(pose["guia"], direcao, manequim.cores_da_roupa(frente))
    enviadas = _enviar([boneco, manequim.so_a_roupa(frente, direcao)])
    dado = motor.gerar(boneco3d.pedido_da_pose(ficha, direcao, pose), semente_nova(), enviadas, manequim.TAMANHO_DA_POSE)
    dado = _em_png(manequim.no_quadrado(_abrir(dado)))
    return personagens.no_lugar_do_parado(proj, ficha["id"], direcao, dado)


def _desenhar_movimento(_, proj, ident, direcao, movimento):
    """Um movimento sem vídeo: cada pose do boneco 3D vira um desenho, e nenhum quadro sai borrado nem com o corpo virado."""
    ficha, brutos = boneco3d.para_mover(personagens.ler(proj, ident), movimento["id"]), personagens.brutos(proj, ident)
    folga, semente = movimento["folga"], semente_nova()
    cores = manequim.cores_da_roupa(manequim.em_pe(brutos[personagens.FRENTE], no_lugar=True))
    com_a_cabeca = personagens.para_reduzir(ficha, direcao, manequim.no_quadrado(manequim.em_pe(brutos[direcao])))
    modelo = manequim.no_quadrado(manequim.sem_as_maos(manequim.em_pe(brutos[direcao]), direcao))
    fundo, ancora, com_tela = fundo_colorido.escolher(modelo), None, False
    with Image.open(personagens.pasta(proj, ident) / f"{direcao}.png") as im:
        sprites, ruins = [im.convert("RGBA")], []  # na ordem dos quadros, o 0 é o desenho parado
    for n, (guia, pedido) in enumerate(boneco3d.poses_desenhadas(ficha, direcao, movimento), 1):
        boneco = manequim.na_pose(guia, direcao, cores)
        relogio = (manequim.pulso_do_relogio(guia, direcao), cores, com_tela) if boneco3d.mostra_relogio(ficha, movimento) else None
        if boneco3d.precisa_da_pulseira(ficha, movimento):
            boneco = manequim.com_pulseira(boneco, guia, direcao)
        boneco = fundo_colorido.por(boneco, fundo, manequim.silhueta_da_pose(guia, direcao))
        parado = fundo_colorido.por(manequim.no_quadro_da_pose(modelo, folga, boneco.size), fundo)
        desenho, certa = _melhor_pose(fundo_colorido.no_pedido(pedido, fundo), (boneco, parado, ancora), (guia, direcao, cores),
                                      semente, relogio)
        igual = tamanho.igualar(desenho, com_a_cabeca, manequim.meio_da_cabeca(guia, direcao))
        if certa and not ancora:  # o primeiro quadro certo mostra a roupa aos outros: com o parado, a bolsa e a bota mudam
            ancora = fundo_colorido.por(igual, fundo)
            # de frente e de costas, só a beira da tela aparece, e ela pode sumir num quadro certo
            com_tela = direcao == "esquerda" and len(conferir_pose.telas(ancora)) == 1
        sprites.append(personagens.pose_no_lugar(proj, ident, direcao, _em_png(igual), folga))
        ruins += [] if certa else [i for i, pose in enumerate(movimento["ordem"], 1) if pose == n]
    personagens.por_quadros(proj, ident, direcao, movimento, [sprites[n] for n in movimento["ordem"]], sorted(ruins))


def _melhor_pose(pedido, imagens, pose, semente, relogio=None):
    """Desenha a pose de novo enquanto ela fugir do boneco, até o limite: (o melhor desenho, sem fundo, se ele está certo).

    pose: (o guia do boneco 3D, a direção, as cores da roupa), com que o desenho é conferido. imagens: o que o modelo vê, em fundo
    colorido: o boneco, o parado e o primeiro quadro certo, se já houver um. Este mantém a roupa igual, mas puxa a pose para a dele; por
    isso, nas últimas tentativas, quem aparece é o parado. relogio: o que um_relogio_so pede, se ele usa um.
    Todas as poses começam da mesma semente, para a roupa mudar pouco de um quadro para o outro.
    """
    sementes, inteiro = count(semente), imagens[0].size
    menor = (conferir_pose.CFG["lado_do_desenho"],) * 2  # o tempo cresce muito com o quadro, e o sprite é bem menor do que ele
    boneco, *quem = _enviar([im.resize(menor, Image.LANCZOS) for im in imagens if im])

    melhor = None
    for n in range(conferir_pose.CFG["tentativas"]):
        enviadas = [boneco, quem[-1] if n < conferir_pose.CFG["com_a_mesma_roupa"] else quem[0]]
        desenho = _abrir(motor.gerar(pedido, next(sementes), enviadas, menor)).resize(inteiro, Image.LANCZOS)
        desenho, nota = conferir_pose.ajustar(fundo_colorido.tirar(desenho), *pose)
        if relogio is not None and not conferir_pose.um_relogio_so(desenho, *relogio):
            nota *= conferir_pose.CFG["relogio"]["desconto"]
        if melhor is None or nota > melhor[1]:
            melhor = desenho, nota
        if nota >= conferir_pose.CFG["minimo"]:
            break
    return melhor[0], melhor[1] >= conferir_pose.CFG["serve"]


def _filmar_direcao(_, proj, ident, direcao, movimento):
    ficha = boneco3d.para_mover(personagens.ler(proj, ident), movimento["id"])
    with Image.open(personagens.pasta(proj, ident) / f"{direcao}.png") as im:
        comeco, fim = im.convert("RGBA"), None
    pose = boneco3d.pose(ficha, movimento)
    if pose:
        na_pose = _na_pose_3d(proj, ficha, direcao, pose)
        comeco, fim = (comeco, na_pose) if pose["no_fim"] else (na_pose, None)
    poses = _desenhar_poses(proj, ficha, direcao, movimento)
    fundo = personagens.fundo_do_filme(comeco)
    inicio = motor.enviar(personagens.comeco_do_filme(comeco, fundo), "pixelamia-inicio.png")
    pedido = personagens.pedido_de_filme(ficha, direcao, personagens.texto_na_vista(movimento, direcao), fundo)
    ultimo = inicio if personagens.termina_como_comeca(direcao, movimento) else None
    if fim:
        ultimo = motor.enviar(personagens.comeco_do_filme(fim, fundo), "pixelamia-fim.png")
    filmar = partial(motor.filmar, personagens.filme_de(comeco), pedido, inicio=inicio, fim=ultimo)
    quadros, ruins = _melhor_filme(filmar, partial(personagens.conferir_filme, proj, ident, direcao, movimento, comeco=comeco, fim=fim))
    personagens.por_movimento(proj, ident, direcao, movimento, quadros, poses, comeco, fim, ruins)


def _melhor_filme(filmar, conferir):
    """Filma de novo enquanto houver quadro errado, até o limite, e fica com o vídeo que tem menos: (quadros, os errados)."""
    melhor = None
    for _ in range(CONFIG["gesto"]["tentativas"]):
        quadros = filmar(semente=semente_nova())
        ruins, gesto_certo = conferir(quadros)
        if melhor is None or (not gesto_certo, len(ruins)) < melhor[0]:
            melhor = (not gesto_certo, len(ruins)), quadros, ruins
        if gesto_certo and not ruins:
            break
    return melhor[1:]


def ler_folha(imagem):
    """Os desenhos que há na imagem enviada e a direção mais provável de cada um."""
    desenhos = folha.separar(abrir_enviada(imagem))
    return list(zip(desenhos, folha.palpites(desenhos)))


def _vistas_da_folha(enviadas):
    vistas = {d: abrir_enviada(im) for d, im in enviadas.items()}
    if any(d not in personagens.DIRECOES for d in vistas):
        raise ErroDePedido("Essa direção não existe.")
    if personagens.FRENTE not in vistas:
        raise ErroDePedido("Marque qual dos desenhos é o de frente.")
    if set(vistas) >= {"esquerda", "direita"}:
        vistas.pop("direita")  # é o espelho da esquerda
    return folha.para_desenhar(vistas, personagens.ESPELHOS)


def pedir_personagem(proj, texto, corpo, px, quantas, temas_pedidos=(), estilos=(), imagem=None, tom=None, vistas=None, como=None):
    """`imagem`: quem é o personagem, de frente. `vistas`: a folha dele, {direção: imagem}. `como`: imagem que mostra só o estilo."""
    projeto = projetos.ler(proj)
    tom = intensidade(tom)["id"]
    if corpo not in personagens.CORPOS:
        raise ErroDePedido("Esse tipo de corpo não existe.")
    if como and (imagem or vistas):
        raise ErroDePedido("Escolha uma só: a imagem do personagem ou a imagem de estilo.")
    vistas = _vistas_da_folha(vistas) if vistas else {}
    da_folha = {"folha": list(vistas)} if vistas else {}
    base = vistas.pop(personagens.FRENTE, None) or (centralizar(abrir_enviada(imagem)) if imagem else None)
    como = centralizar(abrir_enviada(como)) if como else None
    for estilo, _ in _nos_estilos(projeto, estilos, temas_pedidos):
        px_dele = projetos.do_estilo(estilo).get("px", px)
        ficha = {"texto": texto, "corpo": corpo, "px": px_dele, "estilo": estilo, "temas": list(temas_pedidos),
                 "intensidade": tom} | da_folha
        _por_personagem(proj, ficha, base, quantas, vistas, como)


def _por_personagem(proj, ficha, imagem, quantas, vistas=None, como=None):
    if boneco3d.serve_para(ficha["corpo"]) and "folha" not in ficha:
        ficha = ficha | {"maos_livres": True, "em_pe": True}
        ficha = personagens.com_cabeca_no_pixel(ficha) if boneco3d.usa(ficha) else ficha
    passo = partial(_desenhar_frente, proj=proj, ficha=ficha, imagem=imagem, vistas=vistas, como=como)
    fila.por(Trabalho(proj, ficha["texto"], [passo] * quantas))


def pedir_linha(proj, ident, textos, comum, quantas):
    """Personagens novos com o mesmo corpo, tamanho, estilo, temas e cores de outro. `comum`: o que todos têm igual."""
    modelo = personagens.ler(proj, ident)
    iguais = {k: modelo.get(k) for k in personagens.IGUAIS_NA_LINHA} | {"linha": personagens.linha_de(modelo)}
    for texto in textos:
        _por_personagem(proj, iguais | {"texto": ", ".join(filter(None, [texto, comum]))}, None, quantas)


def pedir_roupa(proj, idents, roupa, pecas=()):
    """Uma cópia de cada personagem com a roupa nova e as peças do guarda-roupa, em todas as direções que ele já tem."""
    if any(not personagens.e_gente(personagens.ler(proj, i)) for i in idents):
        raise ErroDePedido("Só dá para trocar a roupa de gente. Desmarque os bichos.")
    escolhidas = vestiario.escolher(proj, pecas)
    if not roupa and not escolhidas:
        raise ErroDePedido("Escreva como é a roupa ou escolha uma peça.")
    nome = ", ".join(filter(None, [roupa, *(p["nome"] for p in escolhidas)]))
    passos = [partial(_trocar_roupa, proj=proj, ident=i, roupa=roupa, pecas=escolhidas) for i in idents]
    fila.por(Trabalho(proj, "Vestir: " + nome, passos))


def pedir_direcoes(proj, ident, direcoes):
    ficha = personagens.ler(proj, ident)
    quais = [d for d in personagens.desenhadas(direcoes) if d != personagens.FRENTE]
    if not quais:
        raise ErroDePedido("A frente é o desenho original. Para mudar, crie outro personagem.")
    fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_direcao, proj=proj, ident=ident, direcao=d) for d in quais]))


def pedir_correcao(proj, ident, direcao, circulos, texto):
    """`circulos`: a parte pintada na tela, em (x, y, raio), com o lado da tela valendo 1."""
    ficha = personagens.ler(proj, ident)
    base, no_desenho = personagens.marca_no_desenho(proj, ident, direcao, circulos)
    desenho = personagens.brutos(proj, ident)[base]
    if not remendo.pintar_marca(desenho.size, personagens.no_desenho_original(proj, ident, base, no_desenho)).getbbox():
        raise ErroDePedido("Pinte por cima da parte que quer mudar.")
    pedido = personagens.montar(remendo.CFG["pedido"], texto=traduzir(texto))
    fila.por(Trabalho(proj, "Corrigir: " + ficha["texto"], [partial(
        _corrigir, proj=proj, ident=ident, direcao=base, desenho=desenho, circulos=no_desenho, pedido=pedido)]))


def video_pronto():
    modelos = pasta_do_motor() / "models"
    return all((modelos / m).exists() for m in personagens.modelos_do_filme())


def exigir_video():
    if not video_pronto():
        raise AgoraNao('Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".')


def pedir_movimento(proj, ident, nome, direcoes, texto=None):
    ficha = personagens.ler(proj, ident)
    movimento = boneco3d.ajustar(ficha, personagens.escolher_movimento(boneco3d.para_mover(ficha, nome), nome, texto))
    quais = personagens.desenhadas(direcoes)
    if any(d not in ficha["direcoes"] for d in quais):
        raise ErroDePedido("Crie essa direção antes de animar.")
    desenhado = "guias" in movimento
    if not desenhado:
        exigir_video()
    fazer = _desenhar_movimento if desenhado else _filmar_direcao
    passos = [partial(fazer, proj=proj, ident=ident, direcao=d, movimento=movimento) for d in quais]
    fila.por(Trabalho(proj, f"{movimento['nome']}: {ficha['texto']}", passos, filme=not desenhado))
