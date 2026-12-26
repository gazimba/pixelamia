"""Temas (medieval, futurista...): um ou dois por pedido. Com dois, o primeiro manda e o segundo entra como detalhe."""
from ..configuracao import TEMAS as CFG
from ..erros import ErroDePedido
from .dicionario import cita

TEMAS = {t["id"]: t for t in CFG["temas"]}


def conferir(ids):
    if len(ids) > CFG["maximo"] or len(set(ids)) != len(ids) or any(i not in TEMAS for i in ids):
        raise ErroDePedido(f"Escolha até {CFG['maximo']} temas da lista.")


def _texto(tema, para, pedido):
    """O tema inteiro ou só o ar dele, quando o pedido já diz do que a coisa é feita ou que a roupa é simples."""
    palavras, leve = ("material_proprio", "leve") if para == "objeto" else ("roupa_simples", "roupa_leve")
    return CFG[leve].replace("{leve}", tema["leve"]) if cita(pedido, CFG[palavras]) else tema[para]


def frase(ids, para, pedido=""):
    """Descrição em inglês dos temas. `para`: "objeto" ou "personagem". `pedido`: o que a pessoa escreveu."""
    textos = [_texto(TEMAS[i], para, pedido) for i in ids]
    if not textos:
        return CFG["nenhum"] if para == "objeto" else ""
    # o segundo tema de um objeto é só um toque: inteiro, os dois disputam e o objeto some no meio dos enfeites
    segundo = TEMAS[ids[-1]].get("acento", textos[-1]) if para == "objeto" else textos[-1]
    return CFG["sozinho" if len(textos) == 1 else "misturado"].replace("{a}", textos[0]).replace("{b}", segundo)
