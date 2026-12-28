"""Projetos: cada um guarda o próprio estilo, galeria, salvos e personagem de comparação."""
import json
import re
import shutil
import time
import unicodedata

from ..configuracao import ANGULOS, RAIZ
from ..erros import ErroDePedido, NaoExiste

ESTILOS = RAIZ / "estilos"
PROJETOS = RAIZ / "dados" / "projetos"
NOME = re.compile(r"^[a-z0-9][a-z0-9-]{0,49}$")
CAMPOS = ("nome", "estilo", "angulo", "contorno", "cores", "fundo", "tamanhos", "toques")


def apelido(texto, padrao="objeto"):
    """Nome seguro para arquivo: minúsculas, sem acento, com hífen."""
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50].strip("-") or padrao


def ler_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def gravar_json(p, dado):
    """Grava em arquivo temporário e troca, para nunca deixar um JSON pela metade."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dado, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def estilos():
    return [{"id": p.stem} | ler_json(p) for p in sorted(ESTILOS.glob("*.json"))]


def _estilo(ident):
    e = next((e for e in estilos() if e["id"] == ident), None)
    if e is None:
        raise ErroDePedido("Esse estilo não existe.")
    return e


def do_estilo(estilo_id):
    """Tudo o que o estilo pedido diz; vazio quando vale o do projeto."""
    return _estilo(estilo_id) if estilo_id else {}


def com_estilo(projeto, estilo_id):
    """O projeto desenhado em outro estilo: muda o traço, as cores e o contorno; o ângulo e o resto ficam."""
    if not estilo_id:
        return projeto
    return projeto | {k: v for k, v in _estilo(estilo_id).items() if k in ("estilo", "contorno", "cores")}


def listar():
    itens = [ler_json(p) | {"id": p.parent.name} for p in PROJETOS.glob("*/projeto.json") if NOME.match(p.parent.name)]
    return sorted(itens, key=lambda p: p["nome"].lower())


def pasta(ident):
    p = PROJETOS / ident
    if not NOME.match(ident) or not (p / "projeto.json").exists():
        raise NaoExiste("Esse projeto não existe.")
    return p


def pasta_dos_salvos(ident):
    s = pasta(ident) / "salvos"
    s.mkdir(exist_ok=True)
    return s


def nome_livre(pasta_, nome, padrao):
    """"Poste" -> "poste-v1", ou o próximo número que ainda não foi usado em nenhum arquivo da pasta."""
    base, n = apelido(nome, padrao), 1
    while any(pasta_.glob(f"{base}-v{n}.*")) or any(pasta_.glob(f"{base}-v{n}-*")):
        n += 1
    return f"{base}-v{n}"


def listar_fichas(caminhos):
    """Lê as fichas que não foram descartadas, das mais novas para as mais velhas. Arquivo estragado fica de fora."""
    itens = []
    for p in caminhos:
        try:
            f = ler_json(p)
        except (OSError, ValueError):
            continue
        if not f.get("descartado"):
            itens.append(f)
    return sorted(itens, key=lambda f: f["criado"], reverse=True)


def ficha_copiada(ficha, ident):
    """A ficha de um item copiado para outro projeto: item novo, que ainda não foi salvo lá."""
    return ficha | {"id": ident, "criado": time.time(), "salvo": None}


def copiar_pasta(origem, destino, ident):
    """Copia um item que tem pasta própria. A ficha vai por último, para o item só aparecer quando estiver inteiro."""
    shutil.copytree(origem, destino / ident, ignore=shutil.ignore_patterns("ficha.json", "antes", "*.tmp"))
    gravar_json(destino / ident / "ficha.json", ficha_copiada(ler_json(origem / "ficha.json"), ident))


def ler(ident):
    return ler_json(pasta(ident) / "projeto.json") | {"id": ident}


def so_de_pixels(estilos_pedidos):
    """Recusa os estilos lisos onde só pixel art serve."""
    if any(do_estilo(e).get("liso") for e in estilos_pedidos):
        raise ErroDePedido("Esse estilo, por enquanto, só funciona em personagens.")


def criar(nome, estilo_id):
    so_de_pixels([estilo_id])
    modelo = _estilo(estilo_id)
    base, n = apelido(nome, "projeto")[:44], 1
    ident = base
    while (PROJETOS / ident).exists():
        n += 1
        ident = f"{base}-{n}"
    gravar_json(PROJETOS / ident / "projeto.json", {c: modelo[c] for c in CAMPOS if c != "nome"} | {"nome": nome})
    return ler(ident)


def mudar(ident, novos):
    if novos.get("angulo") is not None and novos["angulo"] not in ANGULOS:
        raise ErroDePedido("Esse ângulo não existe.")
    p = pasta(ident) / "projeto.json"
    gravar_json(p, ler_json(p) | {k: v for k, v in novos.items() if k in CAMPOS and v is not None})
    return ler(ident)
