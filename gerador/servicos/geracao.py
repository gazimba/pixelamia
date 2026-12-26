"""Transforma o que a pessoa pediu em trabalhos para o motor. É aqui que o pedido em inglês é montado."""
import io
import random
from functools import partial

from PIL import Image, ImageOps

from ..configuracao import ANGULOS, CONFIG, MOLDES
from ..erros import AgoraNao, ErroDePedido
from ..imagem import armas, capa, grade, vista
from ..imagem.basico import abrir_enviada, centralizar, desenhar_molde, encolher
from ..imagem.cores import intensidade
from ..modelos import objetos, personagens, projetos, vestiario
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


def _conferencia_das_costas(ficha, base):
    """De costas valem a roupa, a capa inteira e as armas no lugar. A nota é a da pior parte, em relação ao mínimo dela."""
    notas = [(partial(vista.vestido, frente=base), vista.CFG["vestido"])] if personagens.e_gente(ficha) else []
    if personagens.mostra_capa(ficha, "cima"):
        cor = capa.cor_do_pano(base, personagens.cor_da_capa(ficha))
        notas.append((partial(capa.inteira, cor=cor), capa.CFG["minimo"]))
    coisas = personagens.coisas_na_mao(ficha, "cima", base)
    if coisas:
        corpo = personagens.boneco_vestido(ficha, "cima", base)
        notas.append((partial(armas.aparecem, boneco=corpo, coisas=coisas), armas.CFG["minimo"]))
        guia, arma = personagens.boneco(ficha, "cima", base), personagens.arma_de_costas(ficha, base)
        notas.append((partial(armas.sem_sobra, guia=guia), 1 - armas.CFG["sobra"]["ate"]))
        notas.append((lambda desenho: max(armas.CFG["nota_da_repetida"], armas.uma_de_cada(desenho, corpo, coisas)), 1))
        if arma:
            recorte, lado = arma
            notas.append((partial(armas.braco_solto, boneco=corpo, guia=guia, arma=recorte, lado=lado), 1 - armas.CFG["vao"]["cheio"]))
            notas.append((partial(armas.so_o_escudo, guia=guia, lado=lado), 1 - armas.CFG["cabo_extra"]["tamanho"]))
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


def _conferencia(ficha, direcao, base):
    """O que conferir no desenho desta direção: (nota, ajustes), ou None quando não há o que conferir."""
    if direcao == "cima" and base is not None:
        return _conferencia_das_costas(ficha, base)
    if direcao not in (personagens.FRENTE, "cima") and base is not None:
        return _conferencia_do_lado(ficha, direcao, base)
    return None


def _abrir(dado):
    return Image.open(io.BytesIO(dado)).convert("RGB")


def _em_png(im):
    saida = io.BytesIO()
    im.save(saida, "PNG")
    return saida.getvalue()


def _desenho_grande(ficha, direcao, base, estilo):
    """Uma direção sobre o boneco cinza que fixa a pose. `base` é a imagem que mostra quem é o personagem."""
    referencias = [i for i in (personagens.quem_mostrar(ficha, direcao, base), personagens.boneco(ficha, direcao, base)) if i is not None]
    enviadas = [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate(referencias)]
    pedido = personagens.pedido_de_desenho(ficha, direcao, estilo, primeiro=base is None)

    def gerar():
        return motor.gerar(pedido, semente_nova(), enviadas)

    conferir = _conferencia(ficha, direcao, base)
    dado = _repetir(gerar, *conferir) if conferir else gerar()
    if base is not None:
        dado = _em_png(personagens.sem_repetidas(ficha, direcao, base, _abrir(dado)))
    return dado


def _armado_depois(proj, ficha, direcao, base, estilo):
    """Desenha a direção de mãos vazias e só então põe as armas e o escudo da frente. Assim o corpo vira de verdade."""
    livre = personagens.maos_vazias(proj, ficha["id"])
    if livre is None:
        dado = motor.gerar(personagens.pedido_sem_armas(ficha), semente_nova(), [motor.enviar(base)])
        personagens.guardar_maos_vazias(proj, ficha["id"], dado)
        livre = _abrir(dado)
    virado = _abrir(_desenho_grande(personagens.de_maos_vazias(ficha), direcao, livre, estilo))
    armada = personagens.armada_nesta_vista(direcao, base)
    enviadas = [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate((virado, armada))]
    pedido = personagens.pedido_de_armar(ficha, direcao)

    def gerar():
        return _da_mao_certa(ficha, direcao, base, motor.gerar(pedido, semente_nova(), enviadas))

    return _repetir(gerar, *_conferencia_do_armado(ficha, direcao, base))


def _conferencia_do_armado(ficha, direcao, base):
    """Armado depois, vale o mesmo do lado; de costas, a roupa e a arma inteira na mão certa."""
    if direcao != "cima":
        return _conferencia_do_lado(ficha, direcao, base)
    notas, arma = [(partial(vista.vestido, frente=base), vista.CFG["vestido"])], personagens.arma_no_corpo(ficha, base)
    if arma:
        boneco, recorte = arma
        notas.append((partial(armas.aparecem, boneco=boneco, coisas=recorte), armas.CFG["minimo"]))
    return _a_pior(notas, vista.CFG["tentativas"])


def _da_mao_certa(ficha, direcao, base, dado):
    """De costas, o modelo às vezes repete as mãos da frente. Espelhado, o desenho volta para as mãos certas."""
    if direcao != "cima":
        return dado
    desenho, (nota, _) = _abrir(dado), _conferencia_do_armado(ficha, direcao, base)
    espelhado = ImageOps.mirror(desenho)
    return _em_png(espelhado) if nota(espelhado) > nota(desenho) else dado


def _desenhar(proj, ficha, direcao, base):
    """Desenho grande e sprite de uma direção."""
    projeto = projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))
    if base is not None and direcao != personagens.FRENTE and personagens.arma_depois(ficha, direcao):
        dado = _armado_depois(proj, ficha, direcao, base, projeto["estilo"])
    else:
        dado = _desenho_grande(ficha, direcao, base, projeto["estilo"])
    pequeno = personagens.pequeno(proj, ficha, direcao, dado)
    if direcao == personagens.FRENTE and personagens.CORPOS[ficha["corpo"]].get("mais_detalhe"):
        dado = _detalhar(ficha, pequeno)
        ficha.pop("passo")  # o desenho é outro: a escala sai dele
        pequeno = personagens.pequeno(proj, ficha, direcao, dado)
    return dado, _retocar_personagem(ficha, direcao, pequeno, projeto)


def _retocar_personagem(ficha, direcao, pequeno, projeto):
    if not personagens.CORPOS[ficha["corpo"]].get("retoque", True):
        return pequeno
    return _retocar(pequeno, "de_costas" if direcao == "cima" else "personagem", projeto["cores"])


def _desenhar_frente(ident, proj, ficha, imagem):
    ficha = dict(ficha)  # cada tentativa tem a sua escala
    personagens.novo(proj, ident, ficha, *_desenhar(proj, ficha, personagens.FRENTE, imagem))


def _desenhar_direcao(_, proj, ident, direcao):
    ficha = personagens.ler(proj, ident)
    with Image.open(personagens.pasta(proj, ident) / f"{personagens.FRENTE}-bruto.png") as frente:
        base = frente.convert("RGB")
    personagens.por_direcao(proj, ident, direcao, *_desenhar(proj, ficha, direcao, base))


def _vestir(proj, ficha, frente, roupa, pecas):
    """A frente da pessoa com a roupa e as peças. Sem nada para pôr, é a própria frente."""
    if not roupa and not pecas:
        return _em_png(frente)
    nomes = [vestiario.nome_no_personagem(p) for p in pecas]
    imagens = [frente, *(vestiario.desenho_grande(proj, p) for p in pecas)]
    enviadas = [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate(imagens)]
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
        personagens.guardar_maos_vazias(proj, novo, livre)
    for direcao in personagens.brutos(proj, ident):
        if direcao != personagens.FRENTE:
            _desenhar_direcao(None, proj, novo, direcao)


def _desenhar_poses(proj, ficha, direcao, movimento):
    """Os desenhos das poses que o vídeo não sabe fazer, como o meio de um rolamento."""
    poses = personagens.poses_de(ficha, movimento)
    if not poses:
        return []
    brutos = personagens.brutos(proj, ficha["id"])
    feitas = []
    for pose in poses:
        mostrar = personagens.quem_mostrar_na_pose(ficha, direcao, brutos, pose)
        enviadas = [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate(mostrar)]
        feitas.append(motor.gerar(personagens.pedido_de_pose(ficha, direcao, pose), semente_nova(), enviadas))
    return feitas


def _filmar_direcao(_, proj, ident, direcao, movimento):
    ficha = personagens.ler(proj, ident)
    with Image.open(personagens.pasta(proj, ident) / f"{direcao}.png") as im:
        sprite = im.convert("RGBA")
    poses = _desenhar_poses(proj, ficha, direcao, movimento)
    fundo = personagens.fundo_do_filme(sprite)
    inicio = motor.enviar(personagens.comeco_do_filme(sprite, fundo), "pixelamia-inicio.png")
    pedido = personagens.pedido_de_filme(ficha, direcao, personagens.texto_na_vista(movimento, direcao), fundo)
    fim = inicio if personagens.termina_como_comeca(direcao, movimento) else None
    for _ in range(CONFIG["gesto"]["tentativas"]):
        quadros = motor.filmar(personagens.filme_de(sprite), pedido, semente_nova(), inicio, fim=fim)
        if personagens.gesto_certo(proj, ident, direcao, movimento, quadros):
            break
    personagens.por_movimento(proj, ident, direcao, movimento, quadros, poses)


def pedir_personagem(proj, texto, corpo, px, quantas, temas_pedidos=(), estilos=(), imagem=None, tom=None):
    projeto = projetos.ler(proj)
    tom = intensidade(tom)["id"]
    if corpo not in personagens.CORPOS:
        raise ErroDePedido("Esse tipo de corpo não existe.")
    base = centralizar(abrir_enviada(imagem)) if imagem else None
    for estilo, _ in _nos_estilos(projeto, estilos, temas_pedidos):
        ficha = {"texto": texto, "corpo": corpo, "px": px, "estilo": estilo, "temas": list(temas_pedidos),
                 "intensidade": tom}
        _por_personagem(proj, ficha, base, quantas)


def _por_personagem(proj, ficha, imagem, quantas):
    fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_frente, proj=proj, ficha=ficha, imagem=imagem)] * quantas))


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


def video_pronto():
    modelos = pasta_do_motor() / "models"
    return all((modelos / m).exists() for m in personagens.modelos_do_filme())


def exigir_video():
    if not video_pronto():
        raise AgoraNao('Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".')


def pedir_movimento(proj, ident, nome, direcoes, texto=None):
    ficha = personagens.ler(proj, ident)
    movimento = personagens.escolher_movimento(ficha, nome, texto)
    quais = personagens.desenhadas(direcoes)
    if any(d not in ficha["direcoes"] for d in quais):
        raise ErroDePedido("Crie essa direção antes de animar.")
    exigir_video()
    passos = [partial(_filmar_direcao, proj=proj, ident=ident, direcao=d, movimento=movimento) for d in quais]
    fila.por(Trabalho(proj, f"{movimento['nome']}: {ficha['texto']}", passos, filme=True))
