"""Troca por inglês as palavras que o modelo entende errado em português. A lista fica em dicionario.json."""
import json
import re
import unicodedata
from pathlib import Path

_PALAVRAS = json.loads((Path(__file__).resolve().parent / "dicionario.json").read_text(encoding="utf-8"))


def _sem_acento(t):
    # letra por letra, para o tamanho do texto não mudar
    return "".join(unicodedata.normalize("NFD", c)[0] for c in t).lower()


_TERMOS = {_sem_acento(k): v for k, v in _PALAVRAS.items()}
_BUSCA = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _TERMOS), key=len, reverse=True)) + r")\b")


def traduzir(texto):
    """"baú de madeira" -> "treasure chest with a curved lid de madeira". O resto do texto fica como está."""
    texto = unicodedata.normalize("NFC", texto)
    liso, saida, fim = _sem_acento(texto), [], 0
    for m in _BUSCA.finditer(liso):
        saida += [texto[fim:m.start()], _TERMOS[m.group()]]
        fim = m.end()
    return "".join(saida) + texto[fim:]
