"""Transforma o que a pessoa pediu em trabalhos para o motor. É aqui que o pedido em inglês é montado."""
import io
import random
from functools import partial

from PIL import Image

from ..configuracao import ANGULOS, CONFIG, MOLDES
from ..erros import AgoraNao, ErroDePedido
from ..imagem import capa, grade
from ..imagem.basico import abrir_enviada, centralizar, desenhar_molde, encolher
from ..imagem.cores import intensidade
from ..modelos import objetos, personagens, projetos
from ..textos import temas
from ..textos.dicionario import traduzir
from .fila import Fila, Trabalho
from .motor import Motor, pasta_do_motor

motor = Motor(CONFIG["motor"])
fila = Fila(motor)
RETOQUE = CONFIG["retoque"]


def _semente():
    return random.randrange(2**31)


def _nos_estilos(projeto, estilos, temas_pedidos):
    """O projeto visto em cada estilo pedido; sem nenhum, no estilo dele mesmo. Confere também os temas."""
    temas.conferir(temas_pedidos)
    return [(e, projetos.com_estilo(projeto, e)) for e in dict.fromkeys(estilos)] or [(None, projeto)]


def _na_grade(sprite, pedido, folga=RETOQUE["folga"]):
    """Pede ao modelo uma versão melhor do sprite, pixel por pixel. Se nenhuma tentativa servir, devolve o próprio sprite."""
    grande = motor.enviar(grade.ampliar(sprite, folga), "pixelamia-retoque.png")
    for _ in range(RETOQUE["tentativas"]):
        novo = grade.ler(Image.open(io.BytesIO(motor.gerar(pedido, _semente(), [grande]))), sprite, folga)
        if novo is not sprite:
            return novo
    return sprite


def _retocar(sprite, pedido, cores):
    """Segundo passo: o modelo melhora o sprite já pequeno. É o que faz olhos e detalhes ficarem nítidos."""
    if not RETOQUE["ligado"] or cores < RETOQUE["cores_minimas"]:
        return sprite
    return _na_grade(sprite, RETOQUE[pedido])


def _retocar_cabeca(sprite, ficha, direcao, cores):
    """Terceiro passo, nos corpos de cabeça pequena: o rosto sozinho, bem maior, para os olhos aparecerem."""
    parte, regras = personagens.CORPOS[ficha["corpo"]].get("cabeca"), RETOQUE["cabeca"]
    if not (RETOQUE["ligado"] and parte) or direcao == "cima" or cores < RETOQUE["cores_minimas"]:
        return sprite
    caixa = grade.caixa_da_cabeca(sprite, parte)
    if caixa[3] < regras["altura_minima"]:
        return sprite
    pronto = sprite.copy()
    pronto.paste(_na_grade(sprite.crop(caixa), personagens.pedido_da_cabeca(ficha, direcao), regras["folga"]), caixa[:2])
    return pronto


# ---------- objetos ----------
def _desenhar_objeto(ident, proj, referencia, ficha):
    semente = _semente()
    enviadas = [motor.enviar(referencia)] if referencia is not None else []
    dado = motor.gerar(ficha["pedido"], semente, enviadas)
    projeto = projetos.com_estilo(projetos.ler(proj), ficha["estilo"])
    pequeno = _retocar(encolher(Image.open(io.BytesIO(dado)), ficha["px"], projeto), "objeto", projeto["cores"])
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
    partes = [traduzir(texto), temas.frase(temas_pedidos, "objeto"), *(projeto["toques"][t]["texto"] for t in toques)]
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
    return motor.gerar(personagens.pedido_de_detalhe(ficha), _semente(), [grande])


def _capa_inteira(gerar):
    """Repete o desenho de costas até a capa sair numa peça só. Se nenhum sair, fica o melhor."""
    melhor, nota = None, -1
    for _ in range(capa.CFG["tentativas"]):
        dado = gerar()
        agora = capa.inteira(Image.open(io.BytesIO(dado)))
        if agora > nota:
            melhor, nota = dado, agora
        if nota >= capa.CFG["inteira"]:
            break
    return melhor


def _desenhar(proj, ficha, direcao, base):
    """Desenho grande e sprite de uma direção, sobre o boneco cinza que fixa a pose. `base` é a imagem que mostra quem é o personagem."""
    projeto = projetos.com_estilo(projetos.ler(proj), ficha.get("estilo"))
    estilo = projeto["estilo"]
    referencias = [i for i in (base, personagens.boneco(ficha, direcao)) if i is not None]
    enviadas = [motor.enviar(im, f"pixelamia-{k}.png") for k, im in enumerate(referencias)]
    pedido = personagens.pedido_de_desenho(ficha, direcao, estilo, primeiro=base is None)

    def gerar():
        return motor.gerar(pedido, _semente(), enviadas)

    dado = _capa_inteira(gerar) if personagens.mostra_capa(ficha, direcao) else gerar()
    pequeno = personagens.pequeno(proj, ficha, dado)
    if direcao == personagens.FRENTE and personagens.CORPOS[ficha["corpo"]].get("mais_detalhe"):
        dado = _detalhar(ficha, pequeno)
        ficha.pop("passo")  # o desenho é outro: a escala sai dele
        pequeno = personagens.pequeno(proj, ficha, dado)
    pequeno = _retocar(pequeno, "de_costas" if direcao == "cima" else "personagem", projeto["cores"])
    return dado, _retocar_cabeca(pequeno, ficha, direcao, projeto["cores"])


def _desenhar_frente(ident, proj, ficha, imagem):
    ficha = dict(ficha)  # cada tentativa tem a sua escala
    personagens.novo(proj, ident, ficha, *_desenhar(proj, ficha, personagens.FRENTE, imagem))


def _desenhar_direcao(_, proj, ident, direcao):
    ficha = personagens.ler(proj, ident)
    with Image.open(personagens.pasta(proj, ident) / f"{personagens.FRENTE}-bruto.png") as frente:
        base = frente.convert("RGB")
    personagens.por_direcao(proj, ident, direcao, *_desenhar(proj, ficha, direcao, base))


def _filmar_direcao(_, proj, ident, direcao, movimento):
    ficha = personagens.ler(proj, ident)
    with Image.open(personagens.pasta(proj, ident) / f"{direcao}.png") as im:
        sprite = im.convert("RGBA")
    fundo = personagens.fundo_do_filme(sprite)
    inicio = motor.enviar(personagens.comeco_do_filme(sprite, fundo), "pixelamia-inicio.png")
    pedido = personagens.pedido_de_filme(ficha, direcao, movimento["texto"], fundo)
    quadros = motor.filmar(personagens.CFG["filme"], pedido, _semente(), inicio,
                           volta=personagens.termina_como_comeca(direcao, movimento))
    personagens.por_movimento(proj, ident, direcao, movimento, quadros)


def pedir_personagem(proj, texto, corpo, px, quantas, temas_pedidos=(), estilos=(), imagem=None, tom=None):
    projeto = projetos.ler(proj)
    tom = intensidade(tom)["id"]
    if corpo not in personagens.CORPOS:
        raise ErroDePedido("Esse tipo de corpo não existe.")
    base = centralizar(abrir_enviada(imagem)) if imagem else None
    for estilo, _ in _nos_estilos(projeto, estilos, temas_pedidos):
        ficha = {"texto": texto, "corpo": corpo, "px": px, "estilo": estilo, "temas": list(temas_pedidos),
                 "intensidade": tom}
        fila.por(Trabalho(proj, texto, [partial(_desenhar_frente, proj=proj, ficha=ficha, imagem=base)] * quantas))


def pedir_direcoes(proj, ident, direcoes):
    ficha = personagens.ler(proj, ident)
    quais = [d for d in personagens.desenhadas(direcoes) if d != personagens.FRENTE]
    if not quais:
        raise ErroDePedido("A frente é o desenho original. Para mudar, crie outro personagem.")
    fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_direcao, proj=proj, ident=ident, direcao=d) for d in quais]))


def video_pronto():
    modelos = pasta_do_motor() / "models"
    return all((modelos / m).exists() for m in personagens.modelos_do_filme())


def pedir_movimento(proj, ident, nome, direcoes, texto=None):
    ficha = personagens.ler(proj, ident)
    movimento = personagens.escolher_movimento(ficha, nome, texto)
    quais = personagens.desenhadas(direcoes)
    if any(d not in ficha["direcoes"] for d in quais):
        raise ErroDePedido("Crie essa direção antes de animar.")
    if not video_pronto():
        raise AgoraNao('Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".')
    passos = [partial(_filmar_direcao, proj=proj, ident=ident, direcao=d, movimento=movimento) for d in quais]
    fila.por(Trabalho(proj, f"{movimento['nome']}: {ficha['texto']}", passos, filme=True))
