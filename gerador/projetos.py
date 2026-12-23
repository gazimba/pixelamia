"""Projetos: cada um guarda o próprio estilo, galeria, salvos e personagem de comparação."""
import json
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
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


def com_estilo(projeto, estilo_id):
    """O projeto desenhado em outro estilo: muda o traço, as cores e o contorno; o ângulo e o resto ficam."""
    if not estilo_id:
        return projeto
    e = next((e for e in estilos() if e["id"] == estilo_id), None)
    if e is None:
        raise KeyError(estilo_id)
    return projeto | {k: e[k] for k in ("estilo", "contorno", "cores")}


def listar():
    itens = [ler_json(p) | {"id": p.parent.name} for p in PROJETOS.glob("*/projeto.json") if NOME.match(p.parent.name)]
    return sorted(itens, key=lambda p: p["nome"].lower())


def pasta(ident):
    p = PROJETOS / ident
    if not NOME.match(ident) or not (p / "projeto.json").exists():
        raise KeyError(ident)
    return p


def ler(ident):
    return ler_json(pasta(ident) / "projeto.json") | {"id": ident}


def criar(nome, estilo_id):
    modelo = next((e for e in estilos() if e["id"] == estilo_id), None)
    if modelo is None:
        raise KeyError(estilo_id)
    base, n = apelido(nome, "projeto")[:44], 1
    ident = base
    while (PROJETOS / ident).exists():
        n += 1
        ident = f"{base}-{n}"
    gravar_json(PROJETOS / ident / "projeto.json", {c: modelo[c] for c in CAMPOS if c != "nome"} | {"nome": nome})
    return ler(ident)


def mudar(ident, novos):
    p = pasta(ident) / "projeto.json"
    gravar_json(p, ler_json(p) | {k: v for k, v in novos.items() if k in CAMPOS and v is not None})
    return ler(ident)
