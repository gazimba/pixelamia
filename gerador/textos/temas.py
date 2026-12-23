"""Temas (medieval, futurista...): um ou dois por pedido. Com dois, o primeiro manda e o segundo entra como detalhe."""
from ..configuracao import TEMAS as CFG
from ..erros import ErroDePedido

TEMAS = {t["id"]: t for t in CFG["temas"]}


def conferir(ids):
    if len(ids) > CFG["maximo"] or len(set(ids)) != len(ids) or any(i not in TEMAS for i in ids):
        raise ErroDePedido(f"Escolha até {CFG['maximo']} temas da lista.")


def frase(ids, para):
    """Descrição em inglês dos temas. `para`: "objeto" ou "personagem"."""
    textos = [TEMAS[i][para] for i in ids]
    if not textos:
        return CFG["nenhum"] if para == "objeto" else ""
    return CFG["sozinho" if len(textos) == 1 else "misturado"].replace("{a}", textos[0]).replace("{b}", textos[-1])
