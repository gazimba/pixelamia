"""Cada pasta só pode usar as que estão abaixo dela no mapa (docs/arquitetura.md)."""
import ast
from pathlib import Path

import pytest

GERADOR = Path(__file__).parent.parent / "gerador"
PODE_USAR = {
    "rotas": {"servicos", "modelos", "imagem", "textos"},
    "servicos": {"modelos", "imagem", "textos"},
    "modelos": {"imagem", "textos"},
    "imagem": set(),
    "textos": set(),
}


def usadas(arquivo):
    """Pastas do programa que o arquivo importa com "from ..pasta"."""
    for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
        if isinstance(no, ast.ImportFrom) and no.level == 2:
            yield from [no.module.split(".")[0]] if no.module else [n.name for n in no.names]


@pytest.mark.parametrize("pasta", PODE_USAR)
def test_pasta_nao_usa_as_de_cima(pasta):
    arquivos = list((GERADOR / pasta).glob("*.py"))
    assert arquivos
    for a in arquivos:
        fora = {u for u in usadas(a) if (GERADOR / u).is_dir()} - PODE_USAR[pasta]
        assert not fora, f"{a.name} não deveria usar {fora}"
