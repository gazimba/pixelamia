"""Pedidos de magia: primeiro o desenho principal, depois os outros desenhos-chave e um vídeo curto entre cada par deles."""
import io
from functools import partial

from PIL import Image

from ..erros import ErroDePedido
from ..imagem.brilho import fundo_escuro
from ..modelos import magias, personagens, projetos
from .fila import Trabalho
from .geracao import exigir_video, fila, motor, semente_nova
from .motor import ErroMotor


def _desenhar(ficha, qual, referencia=None):
    """Um desenho-chave. Se o motor ignorar o fundo preto, tenta de novo."""
    enviadas = [motor.enviar(referencia, "pixelamia-magia.png")] if referencia is not None else []
    pedido = magias.pedido_de_desenho(ficha, qual, bool(enviadas))
    for _ in range(magias.CFG["tentativas_do_fundo"]):
        im = Image.open(io.BytesIO(motor.gerar(pedido, semente_nova(), enviadas))).convert("RGB")
        if fundo_escuro(im, magias.CFG["brilho_minimo"]):
            return im
    raise ErroMotor("O desenho saiu com cenário atrás da magia. Tente de novo ou descreva de outro jeito.")


def _criar(ident, proj, ficha):
    magias.novo(proj, ident, ficha, _desenhar(ficha, magias.principal(ficha)))


def _desenhar_chave(_, proj, ident, qual):
    ficha = magias.ler(proj, ident)
    referencia = magias.chave(proj, ident, magias.principal(ficha)) if magias.CFG["copiar_o_principal"] else None
    magias.por_desenho(proj, ident, qual, _desenhar(ficha, qual, referencia))


def _filmar(_, proj, ident, qual):
    ficha = magias.ler(proj, ident)
    f = magias.fase(ficha, qual)
    inicio, fim = (motor.enviar(magias.chave(proj, ident, f[x]), f"pixelamia-{x}.png") for x in ("de", "ate"))
    quadros = motor.filmar(personagens.CFG["filme"], magias.pedido_de_filme(ficha, qual), semente_nova(), inicio, fim)
    magias.por_fase(proj, ident, qual, quadros)


def pedir_magia(proj, texto, tipo, px, quantas):
    projetos.ler(proj)
    magias.conferir(tipo, px)
    ficha = {"texto": texto, "tipo": tipo, "px": px}
    fila.por(Trabalho(proj, texto, [partial(_criar, proj=proj, ficha=ficha)] * quantas))


def pedir_fases(proj, ident, fases):
    """Anima as fases. Os desenhos que faltarem são feitos antes, em um trabalho à parte: os dois modelos não cabem juntos na placa."""
    ficha = magias.ler(proj, ident)
    fases = list(dict.fromkeys(fases))
    faltam = magias.desenhos_que_faltam(ficha, fases)
    exigir_video()
    if faltam:
        fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_chave, proj=proj, ident=ident, qual=x) for x in faltam]))
    nomes = ", ".join(magias.fase(ficha, f)["nome"].lower() for f in fases)
    fila.por(Trabalho(proj, f"{ficha['texto']}: {nomes}", [partial(_filmar, proj=proj, ident=ident, qual=f) for f in fases], filme=True))


def pedir_desenhos(proj, ident, desenhos):
    """Refaz desenhos-chave que saíram ruins. As fases que usavam os antigos precisam ser animadas de novo."""
    ficha = magias.ler(proj, ident)
    if magias.principal(ficha) in desenhos:
        raise ErroDePedido("Esse é o desenho que define a magia. Para mudar, crie outra.")
    quais = [magias.desenho(ficha, x)["id"] for x in dict.fromkeys(desenhos)]
    fila.por(Trabalho(proj, ficha["texto"], [partial(_desenhar_chave, proj=proj, ident=ident, qual=x) for x in quais]))
