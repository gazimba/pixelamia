"""Ligação com o motor de imagem: abre o ComfyUI, monta o pedido e busca o resultado."""
import io
import json
import os
import subprocess
import time
from pathlib import Path

import requests

from ..configuracao import RAIZ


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


def _no(tipo, **entradas):
    return {"class_type": tipo, "inputs": entradas}


def montar_grafo(cfg, pedido, semente, referencias=(), tamanho=None, dentro=None):
    """Pedido no formato da API do ComfyUI para o FLUX.2 Klein.

    A versão rápida usa cfg 1 e poucos passos. Para a completa, cfg traz "cfg" e "passos_referencia" maiores.
    "complemento" é opcional: [arquivo, força]. `tamanho`: largura e altura; sem ele, sai um quadrado.
    `dentro`: (desenho, máscara) para mudar só a parte clara da máscara. O desenho precisa ter o `tamanho` pedido.
    """
    largura, altura = tamanho or (cfg["lado"], cfg["lado"])
    passos = cfg["passos_referencia"] if referencias else cfg["passos_texto"]
    g = {
        "modelo": _no("UNETLoader", unet_name=cfg["modelo"], weight_dtype="default"),
        "leitor": _no("CLIPLoader", clip_name=cfg["leitor_de_texto"], type="flux2", device="default"),
        "vae": _no("VAELoader", vae_name=cfg["vae"]),
        "sim": _no("CLIPTextEncode", clip=["leitor", 0], text=pedido),
        "nao": _no("ConditioningZeroOut", conditioning=["sim", 0]),
    }
    forca, modelo = cfg.get("cfg", 1.0), ["modelo", 0]
    if forca > 1:
        g["nao"] = _no("CLIPTextEncode", clip=["leitor", 0], text="")
    if cfg.get("complemento"):
        arquivo, peso = cfg["complemento"]
        g["complemento"] = _no("LoraLoaderModelOnly", model=modelo, lora_name=arquivo, strength_model=peso)
        modelo = ["complemento", 0]
    sim, nao = ["sim", 0], ["nao", 0]
    for i, nome in enumerate(referencias):
        g[f"img{i}"] = _no("LoadImage", image=nome)
        g[f"lat{i}"] = _no("VAEEncode", pixels=[f"img{i}", 0], vae=["vae", 0])
        g[f"sim{i}"] = _no("ReferenceLatent", conditioning=sim, latent=[f"lat{i}", 0])
        g[f"nao{i}"] = _no("ReferenceLatent", conditioning=nao, latent=[f"lat{i}", 0])
        sim, nao = [f"sim{i}", 0], [f"nao{i}", 0]
    g |= {
        "ruido": _no("RandomNoise", noise_seed=semente),
        "metodo": _no("KSamplerSelect", sampler_name="euler"),
        "passos": _no("Flux2Scheduler", steps=passos, width=largura, height=altura),
        "tela": _no("EmptyFlux2LatentImage", width=largura, height=altura, batch_size=1),
        "guia": _no("CFGGuider", model=modelo, positive=sim, negative=nao, cfg=forca),
        "desenho": _no("SamplerCustomAdvanced", noise=["ruido", 0], guider=["guia", 0], sampler=["metodo", 0],
                      sigmas=["passos", 0], latent_image=["tela", 0]),
        "imagem": _no("VAEDecode", samples=["desenho", 0], vae=["vae", 0]),
        # PreviewImage guarda na pasta temporária do ComfyUI, que ele mesmo limpa ao abrir
        "saida": _no("PreviewImage", images=["imagem", 0]),
    }
    if dentro:
        g["inteiro"], g["onde"] = _no("LoadImage", image=dentro[0]), _no("LoadImageMask", image=dentro[1], channel="red")
        g["pronto"] = _no("VAEEncode", pixels=["inteiro", 0], vae=["vae", 0])
        g["preso"] = _no("SetLatentNoiseMask", samples=["pronto", 0], mask=["onde", 0])
        g["desenho"]["inputs"]["latent_image"] = ["preso", 0]
    return g


def montar_filme(cfg, pedido, semente, inicio, fim=None):
    """Pedido para o Wan 2.2: um vídeo curto que começa no desenho `inicio` e, se houver, termina no desenho `fim`."""
    passos, meio, lado = cfg["passos"], cfg["passos"] // 2, cfg["lado"]
    g = {
        "leitor": _no("CLIPLoader", clip_name=cfg["leitor_de_texto"], type="wan", device="default"),
        "vae": _no("VAELoader", vae_name=cfg["vae"]),
        "sim": _no("CLIPTextEncode", clip=["leitor", 0], text=pedido),
        "nao": _no("ConditioningZeroOut", conditioning=["sim", 0]),  # com cfg 1 o pedido negativo não conta
        "img": _no("LoadImage", image=inicio),
    }
    for k in ("comeco", "fim"):
        g[k] = _no("UNETLoader", unet_name=cfg[k][0], weight_dtype="default")
        g[k + "_rapido"] = _no("LoraLoaderModelOnly", model=[k, 0], lora_name=cfg[k][1], strength_model=1.0)
        g[k + "_pronto"] = _no("ModelSamplingSD3", model=[k + "_rapido", 0], shift=5.0)
    comum = dict(positive=["sim", 0], negative=["nao", 0], vae=["vae", 0], width=lado, height=lado, length=cfg["quadros"],
                 batch_size=1, start_image=["img", 0])
    if fim:
        g["img_fim"] = _no("LoadImage", image=fim)
        g["cena"] = _no("WanFirstLastFrameToVideo", end_image=["img_fim", 0], **comum)
    else:
        g["cena"] = _no("WanImageToVideo", **comum)
    passo = dict(steps=passos, cfg=1.0, sampler_name="euler", scheduler="simple", noise_seed=semente,
                 positive=["cena", 0], negative=["cena", 1])
    g["parte1"] = _no("KSamplerAdvanced", model=["comeco_pronto", 0], add_noise="enable", latent_image=["cena", 2],
                     start_at_step=0, end_at_step=meio, return_with_leftover_noise="enable", **passo)
    g["parte2"] = _no("KSamplerAdvanced", model=["fim_pronto", 0], add_noise="disable", latent_image=["parte1", 0],
                     start_at_step=meio, end_at_step=10000, return_with_leftover_noise="disable", **passo)
    g["imagem"] = _no("VAEDecode", samples=["parte2", 0], vae=["vae", 0])
    g["saida"] = _no("PreviewImage", images=["imagem", 0])
    return g


class Motor:
    def __init__(self, cfg):
        self.cfg, self.url, self.processo = cfg, cfg["endereco"], None
        self.usando = None  # "desenho" ou "filme": o que está na memória

    def vivo(self):
        try:
            return requests.get(f"{self.url}/system_stats", timeout=3).ok
        except requests.RequestException:
            return False

    def caiu(self):
        """Com a memória cheia o motor demora a responder. Só caiu mesmo se o processo dele acabou."""
        if self.processo:
            return self.processo.poll() is not None
        return not self.vivo()

    def ligar(self):
        if self.processo and self.processo.poll() is None:
            limite = time.time() + self.cfg["espera_abrir_s"]
            while time.time() < limite and not self.caiu():
                if self.vivo():
                    return
                time.sleep(1.5)
            self.desligar()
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
        self.processo = self.usando = None

    def enviar(self, imagem, nome="pixelamia-referencia.png"):
        b = io.BytesIO()
        imagem.save(b, "PNG")
        r = requests.post(f"{self.url}/upload/image", files={"image": (nome, b.getvalue(), "image/png")},
                          data={"overwrite": "true"}, timeout=60)
        r.raise_for_status()
        return r.json()["name"]

    def executar(self, grafo, limite_s):
        """Manda um pedido, espera e devolve as imagens da saída, em bytes."""
        r = requests.post(f"{self.url}/prompt", json={"prompt": grafo}, timeout=60)
        if not r.ok:
            raise ErroMotor(f"O motor recusou o pedido: {r.text[:300]}")
        ident, limite = r.json()["prompt_id"], time.time() + limite_s
        while time.time() < limite:
            try:
                pronto = requests.get(f"{self.url}/history/{ident}", timeout=30).json().get(ident)
            except (requests.RequestException, ValueError):
                if self.caiu():
                    raise ErroMotor("O motor de imagem caiu no meio. Feche outros programas pesados e tente de novo.")
                time.sleep(2)
                continue
            if pronto:
                imagens = pronto.get("outputs", {}).get("saida", {}).get("images")
                if not imagens:
                    raise ErroMotor("O motor não conseguiu desenhar. O motivo está no arquivo motor.log.")
                return [self._baixar(i) for i in imagens]
            time.sleep(0.4)
        requests.post(f"{self.url}/interrupt", timeout=10)
        raise ErroMotor("Demorou demais e foi cancelado.")

    def _baixar(self, i):
        r = requests.get(f"{self.url}/view", timeout=60, params={
            "filename": i["filename"], "subfolder": i.get("subfolder", ""), "type": i.get("type", "output")})
        r.raise_for_status()
        return r.content

    def _usar(self, qual):
        """Os modelos de desenho e de vídeo não cabem juntos: libera um antes de usar o outro."""
        if self.usando not in (None, qual):
            requests.post(f"{self.url}/free", json={"unload_models": True, "free_memory": True}, timeout=60)
            time.sleep(2)
        self.usando = qual

    def gerar(self, pedido, semente, referencias=(), tamanho=None, dentro=None):
        """Devolve o PNG grande, em bytes. `referencias` e `dentro` são nomes devolvidos por enviar()."""
        self._usar("desenho")
        return self.executar(montar_grafo(self.cfg, pedido, semente, referencias, tamanho, dentro), self.cfg["espera_imagem_s"])[0]

    def filmar(self, cfg, pedido, semente, inicio, fim=None):
        """Devolve os quadros do vídeo, em PNG."""
        self._usar("filme")
        return self.executar(montar_filme(cfg, pedido, semente, inicio, fim), cfg["espera_s"])
