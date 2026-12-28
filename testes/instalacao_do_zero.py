"""Instala o motor de verdade em um computador limpo e confere se ele tem tudo o que a Pixelamia pede.

Uso: python testes/instalacao_do_zero.py

Roda no GitHub, em .github/workflows/instalacao.yml: lá não há placa de vídeo nem disco para todos os modelos. Por isso só o modelo
menor é baixado, os outros têm o endereço conferido e ganham um arquivo vazio no lugar, e o motor abre no processador.
"""
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import instalar  # noqa: E402
from gerador.configuracao import CONFIG  # noqa: E402
from gerador.modelos import personagens  # noqa: E402
from gerador.servicos.motor import montar_filme, montar_grafo  # noqa: E402

MOTOR, ESPERA_S = instalar.RAIZ / "motor", 300
MODELOS = instalar.MODELOS + instalar.MODELOS_PERSONAGENS


def conferir_enderecos():
    """Devolve o modelo menor, que será baixado de verdade."""
    tamanhos = {}
    for caminho, url in MODELOS:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "pixelamia"}), timeout=60) as r:
            tamanhos[caminho] = int(r.headers["Content-Length"])
        print(f"  {tamanhos[caminho] / 1e9:6.2f} GB  {caminho}")
        assert tamanhos[caminho] > 1e8, f"{caminho} está pequeno demais"
    return min(tamanhos, key=tamanhos.get)


def instalar_tudo(de_verdade):
    for caminho, _ in MODELOS:
        if caminho != de_verdade:
            arquivo = MOTOR / "models" / caminho
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.touch()
    instalar.video_gb = lambda: 12  # a máquina do GitHub não tem placa
    instalar.ESPACO_GB = instalar.ESPACO_PERSONAGENS_GB = 10
    sys.argv = ["instalar.py", "--personagens"]
    instalar.main()
    assert instalar.faltando(MOTOR, MODELOS) == []


def pecas_do_motor():
    """Abre o motor e pergunta que nós ele tem."""
    python = MOTOR / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    motor = subprocess.Popen([str(python), "main.py", "--cpu", "--preview-method", "none"], cwd=MOTOR)
    endereco = CONFIG["motor"]["endereco"]
    try:
        limite = time.time() + ESPERA_S
        while time.time() < limite and motor.poll() is None:
            try:
                return requests.get(f"{endereco}/object_info", timeout=30).json()
            except requests.RequestException:
                time.sleep(2)
        raise SystemExit("O motor não abriu.")
    finally:
        motor.terminate()


def conferir_pedidos(pecas):
    """Cada nó dos pedidos precisa existir, com as entradas que ele exige, e os arquivos precisam estar na lista dele."""
    desenho = montar_grafo(CONFIG["motor"], "teste", 1, ["a.png"], (512, 512), ("a.png", "b.png"))
    filme = personagens.CFG["filme"]
    for grafo in (desenho, montar_filme(filme, "teste", 1, "a.png"), montar_filme(filme, "teste", 1, "a.png", "b.png")):
        for no in grafo.values():
            assert no["class_type"] in pecas, f"o motor não tem {no['class_type']}"
            exige = pecas[no["class_type"]]["input"].get("required", {})
            assert set(exige) <= set(no["inputs"]), f"{no['class_type']} pede {set(exige) - set(no['inputs'])}"
            for nome, valor in no["inputs"].items():
                if str(valor).endswith(".safetensors"):
                    assert valor in str(exige[nome]), f"o motor não achou {valor}"


if __name__ == "__main__":
    instalar_tudo(conferir_enderecos())
    conferir_pedidos(pecas_do_motor())
    print("\n  A instalação do zero funciona.")
