"""Troca por inglês as palavras que o modelo entende errado em português. A lista fica em dicionario.json."""
import re
import unicodedata

from ..configuracao import PALAVRAS


def _sem_acento(t):
    # letra por letra, para o tamanho do texto não mudar
    return "".join(unicodedata.normalize("NFD", c)[0] for c in t).lower()


_TERMOS = {_sem_acento(k): v for k, v in PALAVRAS.items()}
_BUSCA = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _TERMOS), key=len, reverse=True)) + r")\b")


def cita(texto, palavras):
    """Diz se o texto fala de alguma das palavras, com ou sem acento."""
    return bool(set(re.findall(r"\w+", _sem_acento(texto))) & {_sem_acento(p) for p in palavras})


def trecho(texto, palavras):
    """O pedaço do texto, entre vírgulas ou "e", que fala de alguma das palavras. Vazio se nenhum falar."""
    return next((t for t in re.split(r"[,;.]|\b(?:e|and|com|with)\b", texto) if cita(t, palavras)), "")


def traduzir(texto):
    """"baú de madeira" -> "treasure chest with a curved lid de madeira". O resto do texto fica como está."""
    texto = unicodedata.normalize("NFC", texto)
    liso, saida, fim = _sem_acento(texto), [], 0
    for m in _BUSCA.finditer(liso):
        saida += [texto[fim:m.start()], _TERMOS[m.group()]]
        fim = m.end()
    return "".join(saida) + texto[fim:]
