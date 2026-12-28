"""Abre o programa: primeiro a tela de abertura, depois o resto, que demora mais para carregar."""
import sys
import urllib.request
import webbrowser

from .abertura import TelaDeAbertura, escutar
from .configuracao import CONFIG


def ja_aberta(url):
    try:
        with urllib.request.urlopen(url + "/api/estado", timeout=2):
            return True
    except OSError:
        return False


def main():
    url = f"http://127.0.0.1:{CONFIG['porta']}"
    abrir_navegador = "--sem-navegador" not in sys.argv
    try:
        escuta = escutar(CONFIG["porta"])
    except OSError:
        if not ja_aberta(url):
            sys.exit(f"\n  Outro programa está usando a porta {CONFIG['porta']}. Feche ele e abra a Pixelamia de novo.\n")
        if abrir_navegador:
            webbrowser.open(url)
        return
    with TelaDeAbertura(escuta) as tela:
        if abrir_navegador:
            webbrowser.open(url)
        tela.etapa = "Carregando as ferramentas de desenho…"
        from .imagem import vestir  # noqa: F401
        tela.etapa = "Preparando as telas…"
        from .servidor import atender
    atender(escuta, url)


if __name__ == "__main__":
    main()
