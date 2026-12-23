"""Temas (medieval, futurista...): um ou dois por pedido. Com dois, o primeiro manda e o segundo entra como detalhe."""
import json
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parent / "temas.json").read_text(encoding="utf-8"))
TEMAS = {t["id"]: t for t in CFG["temas"]}


def validos(ids):
    return len(ids) <= CFG["maximo"] and len(set(ids)) == len(ids) and all(i in TEMAS for i in ids)


def frase(ids, para):
    """Descrição em inglês dos temas. `para`: "objeto" ou "personagem"."""
    textos = [TEMAS[i][para] for i in ids]
    if not textos:
        return ""
    return CFG["sozinho" if len(textos) == 1 else "misturado"].replace("{a}", textos[0]).replace("{b}", textos[-1])
