"""Fila de trabalhos: o motor faz um por vez, em segundo plano, e a tela pergunta como está."""
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ..erros import AgoraNao
from .motor import ErroMotor


@dataclass
class Trabalho:
    """Um pedido da tela. Cada passo é uma função que recebe o número único da imagem que vai fazer."""
    projeto: str
    texto: str
    passos: list[Callable[[str], None]]
    filme: bool = False
    feitas: int = 0
    inicio: float = field(default_factory=time.time)

    def resumo(self):
        return {"projeto": self.projeto, "texto": self.texto, "feitas": self.feitas, "total": len(self.passos),
                "inicio": self.inicio, "filme": self.filme}


class Fila:
    def __init__(self, motor):
        self.motor = motor
        self.estado_do_motor = "desligado"
        self.erro = None
        self._atual = None
        self._cancelar = False
        self._espera = queue.Queue()
        self._ultimo = 0
        self._trava = threading.Lock()

    # ---------- o que a tela pede ----------
    def por(self, trabalho):
        with self._trava:
            self._ultimo = max(self._ultimo + 1, int(time.time() * 1000))
            self._espera.put((self._ultimo, trabalho))

    def estado(self):
        atual = self._atual
        return {"motor": self.estado_do_motor, "trabalho": atual.resumo() if atual else None, "erro": self.erro,
                "cancelando": self._cancelar, "na_fila": self._espera.qsize()}

    def cancelar(self):
        """Esvazia a espera e para o trabalho atual depois da imagem que está sendo feita."""
        self._cancelar = True
        while True:
            try:
                self._espera.get_nowait()
                self._espera.task_done()
            except queue.Empty:
                return

    def desligar_motor(self):
        if self._atual or self._espera.qsize():
            raise AgoraNao("Espere a geração terminar ou cancele antes de desligar.")
        self.motor.desligar()
        self.estado_do_motor = "ligado" if self.motor.vivo() else "desligado"

    # ---------- segundo plano ----------
    def iniciar(self):
        threading.Thread(target=self._trabalhar, daemon=True, name="fila").start()

    def _trabalhar(self):
        while True:
            numero, trabalho = self._espera.get()
            trabalho.inicio = time.time()
            self.erro, self._cancelar, self._atual = None, False, trabalho
            try:
                self._fazer(numero, trabalho)
            except (ErroMotor, ValueError) as e:
                self.erro = str(e)
            except Exception as e:  # o programa segue de pé e mostra o motivo
                print("ERRO", type(e).__name__, e, flush=True)
                self.erro = ("O motor de imagem caiu no meio da geração. Tente de novo." if self.motor.caiu() else
                             "Algo deu errado: " + str(e)[:200])
            finally:
                if self.motor.caiu():
                    self.motor.desligar()
                    self.estado_do_motor = "desligado"
                self._atual = None
                self._espera.task_done()

    def _fazer(self, numero, trabalho):
        self.estado_do_motor = "ligado" if self.motor.vivo() else "ligando"
        self.motor.ligar()
        self.estado_do_motor = "ligado"
        for n, passo in enumerate(trabalho.passos, 1):
            if self._cancelar:
                return
            passo(f"{numero}-{n}")
            trabalho.feitas = n
