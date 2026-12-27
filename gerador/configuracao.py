"""Lê os arquivos de ajustes/ uma vez só. Quem precisa de um valor ajustável importa daqui."""
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def _ler(nome):
    return json.loads((AQUI / "ajustes" / nome).read_text(encoding="utf-8"))


CONFIG = _ler("config.json")
ANGULOS = {a["id"]: a for a in CONFIG["angulos"]}
MOLDES = {m["id"]: m for m in _ler("moldes.json")}
BONECO_3D = _ler("boneco_3d.json")
MAGIAS = _ler("magias.json")
CENAS = _ler("cenas.json")
VESTIARIO = _ler("vestiario.json")
TEMAS = _ler("temas.json")
IDEIAS = _ler("ideias.json")
PALAVRAS = _ler("dicionario.json")
