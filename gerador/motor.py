"""Ligação com o motor de imagem: abre o ComfyUI, monta o pedido e busca o resultado."""
import io
import json
import os
import subprocess
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent


class ErroMotor(RuntimeError):
    """Falha com mensagem pronta para mostrar na tela."""


def pasta_do_motor():
    """A pasta do ComfyUI: a indicada em local.json ou a criada pelo instalador."""
    local = RAIZ / "local.json"
    if local.exists():
        pasta = json.loads(local.read_text(encoding="utf-8")).get("comfyui")
        if pasta:
            return Path(pasta)
    return RAIZ / "motor"


def montar_grafo(cfg, pedido, semente, referencias=()):
    """Pedido no formato da API do ComfyUI para o FLUX.2 Klein.

    A versão rápida usa cfg 1 e poucos passos. Para a completa, cfg traz "cfg" e "passos_referencia" maiores.
    "complemento" é opcional: [arquivo, força].
    """
    lado = cfg["lado"]
    passos = cfg["passos_referencia"] if referencias else cfg["passos_texto"]
    no = lambda tipo, **entradas: {"class_type": tipo, "inputs": entradas}
    g = {
        "modelo": no("UNETLoader", unet_name=cfg["modelo"], weight_dtype="default"),
        "leitor": no("CLIPLoader", clip_name=cfg["leitor_de_texto"], type="flux2", device="default"),
        "vae": no("VAELoader", vae_name=cfg["vae"]),
        "sim": no("CLIPTextEncode", clip=["leitor", 0], text=pedido),
        "nao": no("ConditioningZeroOut", conditioning=["sim", 0]),
    }
    forca, modelo = cfg.get("cfg", 1.0), ["modelo", 0]
    if forca > 1:
        g["nao"] = no("CLIPTextEncode", clip=["leitor", 0], text="")
    if cfg.get("complemento"):
        arquivo, peso = cfg["complemento"]
        g["complemento"] = no("LoraLoaderModelOnly", model=modelo, lora_name=arquivo, strength_model=peso)
        modelo = ["complemento", 0]
    sim, nao = ["sim", 0], ["nao", 0]
    for i, nome in enumerate(referencias):
        g[f"img{i}"] = no("LoadImage", image=nome)
        g[f"lat{i}"] = no("VAEEncode", pixels=[f"img{i}", 0], vae=["vae", 0])
        g[f"sim{i}"] = no("ReferenceLatent", conditioning=sim, latent=[f"lat{i}", 0])
        g[f"nao{i}"] = no("ReferenceLatent", conditioning=nao, latent=[f"lat{i}", 0])
        sim, nao = [f"sim{i}", 0], [f"nao{i}", 0]
    g |= {
        "ruido": no("RandomNoise", noise_seed=semente),
        "metodo": no("KSamplerSelect", sampler_name="euler"),
        "passos": no("Flux2Scheduler", steps=passos, width=lado, height=lado),
        "tela": no("EmptyFlux2LatentImage", width=lado, height=lado, batch_size=1),
        "guia": no("CFGGuider", model=modelo, positive=sim, negative=nao, cfg=forca),
        "desenho": no("SamplerCustomAdvanced", noise=["ruido", 0], guider=["guia", 0], sampler=["metodo", 0],
                      sigmas=["passos", 0], latent_image=["tela", 0]),
        "imagem": no("VAEDecode", samples=["desenho", 0], vae=["vae", 0]),
        # PreviewImage guarda na pasta temporária do ComfyUI, que ele mesmo limpa ao abrir
        "saida": no("PreviewImage", images=["imagem", 0]),
    }
    return g


class Motor:
    def __init__(self, cfg):
        self.cfg, self.url, self.processo = cfg, cfg["endereco"], None

    def vivo(self):
        try:
            return requests.get(f"{self.url}/system_stats", timeout=3).ok
        except requests.RequestException:
            return False

    def ligar(self):
        if self.vivo():
            return
        pasta = pasta_do_motor()
        python = pasta / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not python.exists():
            raise ErroMotor("O motor de imagem não está instalado. Rode o Instalar.bat.")
        with open(RAIZ / "motor.log", "ab") as log:
            # mesma janela do programa: fechar a janela fecha também o motor
            self.processo = subprocess.Popen(
                [str(python), "main.py", "--reserve-vram", str(self.cfg["reserva_video_gb"]), "--preview-method", "none"],
                cwd=pasta, stdout=log, stderr=subprocess.STDOUT)
        limite = time.time() + self.cfg["espera_abrir_s"]
        while time.time() < limite:
            if self.vivo():
                return
            if self.processo.poll() is not None:
                break
            time.sleep(1.5)
        self.desligar()
        raise ErroMotor("O motor de imagem não abriu. O motivo está no arquivo motor.log.")

    def desligar(self):
        """Fecha só o motor que este programa abriu."""
        if self.processo and self.processo.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.processo.pid)], capture_output=True)
            else:
                self.processo.terminate()
            self.processo.wait(timeout=20)
        self.processo = None

    def enviar(self, imagem, nome="gerador-pixel-referencia.png"):
        b = io.BytesIO()
        imagem.save(b, "PNG")
        r = requests.post(f"{self.url}/upload/image", files={"image": (nome, b.getvalue(), "image/png")},
                          data={"overwrite": "true"}, timeout=60)
        r.raise_for_status()
        return r.json()["name"]

    def gerar(self, pedido, semente, referencias=()):
        """Devolve o PNG grande, em bytes. `referencias` são nomes devolvidos por enviar()."""
        r = requests.post(f"{self.url}/prompt", json={"prompt": montar_grafo(self.cfg, pedido, semente, referencias)}, timeout=30)
        if not r.ok:
            raise ErroMotor(f"O motor recusou o pedido: {r.text[:300]}")
        ident, limite = r.json()["prompt_id"], time.time() + self.cfg["espera_imagem_s"]
        while time.time() < limite:
            pronto = requests.get(f"{self.url}/history/{ident}", timeout=30).json().get(ident)
            if pronto:
                imagens = pronto.get("outputs", {}).get("saida", {}).get("images")
                if not imagens:
                    raise ErroMotor("O motor não conseguiu desenhar. O motivo está no arquivo motor.log.")
                i = imagens[0]
                r = requests.get(f"{self.url}/view", timeout=60, params={
                    "filename": i["filename"], "subfolder": i.get("subfolder", ""), "type": i.get("type", "output")})
                r.raise_for_status()
                return r.content
            time.sleep(0.4)
        requests.post(f"{self.url}/interrupt", timeout=10)
        raise ErroMotor("A imagem demorou demais e foi cancelada.")
