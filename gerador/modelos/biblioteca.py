"""Biblioteca: objetos, personagens, magias e cenas do projeto em um lugar só, com pastas e favoritos.

Os itens continuam onde sempre estiveram. Em dados/projetos/<projeto>/biblioteca.json fica só a arrumação:
  pastas   os nomes, na ordem em que foram criados
  itens    "<tipo>/<id>": a pasta e se é favorito
"""
import threading
import time

from ..erros import ErroDePedido
from . import cenas, magias, objetos, personagens, projetos

TIPOS = {"objetos": objetos, "personagens": personagens, "magias": magias, "cenas": cenas}
RESERVADOS = ("tudo", "favoritos", "sem pasta")  # nomes que a tela já usa
_trava = threading.Lock()  # dois pedidos juntos não podem apagar a arrumação um do outro


def _caminho(proj):
    return projetos.pasta(proj) / "biblioteca.json"


def _ler(proj):
    p = _caminho(proj)
    return projetos.ler_json(p) if p.exists() else {"pastas": [], "itens": {}}


def _gravar(proj, arrumacao):
    projetos.gravar_json(_caminho(proj), arrumacao)


def _chave(tipo, ident):
    return f"{tipo}/{ident}"


def _modelo(tipo):
    if tipo not in TIPOS:
        raise ErroDePedido("Esse tipo de item não existe.")
    return TIPOS[tipo]


def _conferir(proj, itens):
    for tipo, ident in itens:
        _modelo(tipo).ler(proj, ident)


def _mesmo(a, b):
    return a.casefold() == b.casefold()


def _achar_pasta(arrumacao, nome):
    achada = next((p for p in arrumacao["pastas"] if _mesmo(p, nome)), None)
    if achada is None:
        raise ErroDePedido("Essa pasta não existe mais.")
    return achada


def _nome_novo(arrumacao, nome, menos=None):
    """O nome sem espaços sobrando, se ainda não for de outra pasta."""
    nome = " ".join(nome.split())
    if not nome:
        raise ErroDePedido("Dê um nome à pasta.")
    if nome.casefold() in RESERVADOS or any(_mesmo(p, nome) for p in arrumacao["pastas"] if p != menos):
        raise ErroDePedido(f'Já existe uma pasta "{nome}".')
    return nome


def _anotar(arrumacao, itens, **dados):
    for item in itens:
        chave = _chave(*item)
        arrumacao["itens"][chave] = arrumacao["itens"].get(chave, {}) | dados


def _para_a_tela(tipo, ficha, anotado):
    return {"tipo": tipo, "id": ficha["id"], "texto": ficha["texto"], "criado": ficha["criado"], "versao": ficha.get("versao", 1),
            "animado": bool(ficha.get("animacao") or ficha.get("movimentos") or ficha.get("fases")), "salvo": bool(ficha.get("salvo")),
            "liso": ficha.get("liso", False), "direcoes": ficha.get("direcoes", []),
            "pasta": anotado.get("pasta"), "favorito": anotado.get("favorito", False)}


def ver(proj):
    """As pastas e todos os itens do projeto, dos mais novos para os mais velhos."""
    arrumacao = _ler(proj)
    itens = [_para_a_tela(tipo, f, arrumacao["itens"].get(_chave(tipo, f["id"]), {})) for tipo, m in TIPOS.items() for f in m.listar(proj)]
    return {"pastas": arrumacao["pastas"], "itens": sorted(itens, key=lambda i: i["criado"], reverse=True)}


def criar_pasta(proj, nome):
    with _trava:
        arrumacao = _ler(proj)
        nome = _nome_novo(arrumacao, nome)
        arrumacao["pastas"].append(nome)
        _gravar(proj, arrumacao)
    return nome


def renomear_pasta(proj, nome, novo):
    with _trava:
        arrumacao = _ler(proj)
        antiga = _achar_pasta(arrumacao, nome)
        novo = _nome_novo(arrumacao, novo, menos=antiga)
        arrumacao["pastas"] = [novo if p == antiga else p for p in arrumacao["pastas"]]
        for anotado in arrumacao["itens"].values():
            if anotado.get("pasta") == antiga:
                anotado["pasta"] = novo
        _gravar(proj, arrumacao)
    return novo


def apagar_pasta(proj, nome):
    """Tira só a pasta. Os itens que estavam nela ficam sem pasta."""
    with _trava:
        arrumacao = _ler(proj)
        antiga = _achar_pasta(arrumacao, nome)
        arrumacao["pastas"].remove(antiga)
        for anotado in arrumacao["itens"].values():
            if anotado.get("pasta") == antiga:
                anotado["pasta"] = None
        _gravar(proj, arrumacao)


def mover(proj, itens, nome):
    """Põe os itens na pasta. Sem nome, tira da pasta em que estiverem."""
    with _trava:
        _conferir(proj, itens)
        arrumacao = _ler(proj)
        _anotar(arrumacao, itens, pasta=_achar_pasta(arrumacao, nome) if nome else None)
        _gravar(proj, arrumacao)


def favoritar(proj, itens, ligado):
    with _trava:
        _conferir(proj, itens)
        arrumacao = _ler(proj)
        _anotar(arrumacao, itens, favorito=ligado)
        _gravar(proj, arrumacao)


def copiar(proj, itens, destino):
    """Copia os itens para outro projeto, em uma pasta de mesmo nome. Os daqui não mudam."""
    projetos.pasta(destino)
    if destino == proj:
        raise ErroDePedido("Escolha outro projeto para receber a cópia.")
    with _trava:
        _conferir(proj, itens)
        origem, arrumacao, agora = _ler(proj)["itens"], _ler(destino), int(time.time() * 1000)
        for n, (tipo, ident) in enumerate(itens, 1):
            novo = f"{agora}-{n}"
            _modelo(tipo).copiar(proj, ident, destino, novo)
            nome = origem.get(_chave(tipo, ident), {}).get("pasta")
            if nome:
                existente = next((p for p in arrumacao["pastas"] if _mesmo(p, nome)), None)
                if existente is None:
                    arrumacao["pastas"].append(nome)
                _anotar(arrumacao, [(tipo, novo)], pasta=existente or nome)
        _gravar(destino, arrumacao)
