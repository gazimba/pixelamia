"""Instalador da Pixelamia. Baixa o motor (ComfyUI) e os modelos para a pasta do programa.

  python instalar.py                          pergunta o que instalar
  python instalar.py --comfyui D:\\ComfyUI     usa um ComfyUI que você já tem (com .venv dentro dele)
  python instalar.py --personagens            baixa também o que faz os personagens se moverem (mais 38 GB)
  python instalar.py --conferir               só mostra o que falta

Pode ser fechado e aberto de novo: o que já foi baixado é aproveitado. Usa só a biblioteca padrão.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VERSAO_MOTOR = "v0.33.0"
MOTOR = f"https://github.com/comfyanonymous/ComfyUI/archive/refs/tags/{VERSAO_MOTOR}.zip"
TORCH = "https://download.pytorch.org/whl/cu130"
HF = "https://huggingface.co"
MODELOS = [
    ("diffusion_models/flux-2-klein-4b-fp8.safetensors",
     f"{HF}/black-forest-labs/FLUX.2-klein-4b-fp8/resolve/main/flux-2-klein-4b-fp8.safetensors"),
    ("text_encoders/qwen_3_4b.safetensors",
     f"{HF}/Comfy-Org/flux2-klein-4B/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors"),
    ("vae/flux2-vae.safetensors",
     f"{HF}/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors"),
]
ESPACO_GB = 25
WAN1, WAN2 = (f"{HF}/Comfy-Org/{r}/resolve/main/split_files/" for r in ("Wan_2.1_ComfyUI_repackaged", "Wan_2.2_ComfyUI_Repackaged"))
MODELOS_PERSONAGENS = [
    (m, base + m) for base, m in (
        (WAN1, "text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
        (WAN2, "vae/wan_2.1_vae.safetensors"),
        (WAN2, "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"),
        (WAN2, "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"),
        (WAN2, "diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"),
        (WAN2, "diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"),
    )
]
ESPACO_PERSONAGENS_GB = 42
VIDEO_MINIMO_GB, MEMORIA_PERSONAGENS_GB = 8, 32


def parar(texto):
    print("\n  " + texto + "\n")
    sys.exit(1)


def rodar(*comando, pasta=None):
    print("  >", " ".join(map(str, comando)))
    if subprocess.run([str(c) for c in comando], cwd=pasta).returncode:
        parar("Esse passo falhou. O motivo está nas linhas acima. Depois de resolver, abra o instalador de novo.")


def baixar(url, destino, tentativas=6):
    """Baixa com retomada: continua o arquivo .parte de onde parou."""
    if destino.exists():
        print("  já baixado:", destino.name)
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    parte = destino.with_name(destino.name + ".parte")
    ja = parte.stat().st_size if parte.exists() else 0
    pedido = urllib.request.Request(url, headers={"User-Agent": "pixelamia"} | ({"Range": f"bytes={ja}-"} if ja else {}))
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            if ja and r.status != 206:
                ja = 0  # o servidor não retomou: começa de novo
            tamanho = int(r.headers.get("Content-Length", 0))
            total = ja + tamanho if tamanho else 0  # 0: o servidor não disse
            with open(parte, "ab" if ja else "wb") as f:
                while bloco := r.read(4 << 20):
                    f.write(bloco)
                    ja += len(bloco)
                    de = f" de {total / 1e9:.2f}" if total else ""
                    print(f"\r  {destino.name}: {ja / 1e9:.2f}{de} GB", end="", flush=True)
            print()
    except urllib.error.HTTPError as e:
        if e.code != 416:  # 416: o arquivo .parte já estava inteiro
            parar(f"Não consegui baixar {destino.name} (erro {e.code}).")
        total = ja
    except OSError as e:
        if tentativas > 1:
            print(f"\n  A conexão caiu ({e}). Continuando em 10 segundos.")
            time.sleep(10)
            return baixar(url, destino, tentativas - 1)
        parar(f"A internet caiu no meio de {destino.name} ({e}). Abra o instalador de novo para continuar.")
    if total and ja != total:
        parar(f"{destino.name} veio incompleto. Abra o instalador de novo para continuar.")
    parte.replace(destino)


def por_motor(motor):
    """Baixa o ComfyUI em .zip, para não precisar do Git. O que já está na pasta (modelos) fica."""
    pacote, aberto = motor.with_name("motor-baixado.zip"), motor.with_name("motor-baixado")
    baixar(MOTOR, pacote)
    shutil.rmtree(aberto, ignore_errors=True)
    try:
        with zipfile.ZipFile(pacote) as z:
            z.extractall(aberto)
    except zipfile.BadZipFile:
        pacote.unlink()
        parar("O motor veio com defeito. Abra o instalador de novo para baixar outra vez.")
    shutil.copytree(next(aberto.iterdir()), motor, dirs_exist_ok=True)
    shutil.rmtree(aberto, ignore_errors=True)
    pacote.unlink()


def video_gb():
    """Memória da maior placa NVIDIA, em GB. Zero se não houver nenhuma."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        return max((int(n) / 1024 for n in r.stdout.split() if n.isdigit()), default=0)
    except OSError:
        return 0


def memoria_gb():
    """Memória do computador, em GB. Zero se não der para saber."""
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    import ctypes
    quanto = ctypes.c_ulonglong(0)
    ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(quanto))
    return quanto.value / 2**20


def avisos(video, memoria, personagens):
    """O que pode dar errado neste computador. Só avisa: não impede de instalar."""
    lista = []
    if video < VIDEO_MINIMO_GB - 0.5:  # placas de 8 GB informam um pouco menos
        lista.append(f"Sua placa tem {video:.0f} GB de vídeo. Abaixo de {VIDEO_MINIMO_GB} GB pode ficar lento ou não funcionar.")
    if personagens and 0 < memoria < MEMORIA_PERSONAGENS_GB - 1:
        lista.append(f"Seu computador tem {memoria:.0f} GB de memória. Os movimentos foram testados com {MEMORIA_PERSONAGENS_GB} GB.")
    return lista


def quer_personagens():
    print("\n  O que você quer instalar?\n")
    print("  1. Desenhos: objetos e personagens parados, em todas as direções (cerca de 15 GB)")
    print("  2. Tudo: desenhos, movimentos dos personagens e magias (cerca de 53 GB)\n")
    while (resposta := input("  Digite 1 ou 2 e aperte Enter: ").strip()) not in ("1", "2"):
        pass
    return resposta == "2"


def faltando(motor, modelos=MODELOS):
    python = motor / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    falta = [] if (motor / "main.py").exists() else ["ComfyUI"]
    falta += [] if python.exists() else ["ambiente do ComfyUI (.venv)"]
    return falta + [m for m, _ in modelos if not (motor / "models" / m).exists()]


def main():
    ap = argparse.ArgumentParser(description="Instala o motor e os modelos da Pixelamia.")
    ap.add_argument("--comfyui", type=Path, help="pasta de um ComfyUI já instalado")
    ap.add_argument("--conferir", action="store_true", help="só mostra o que falta")
    ap.add_argument("--personagens", action="store_true", help="baixa também o modelo que anima personagens")
    op = ap.parse_args()
    if not (op.personagens or op.conferir) and sys.stdin.isatty():
        op.personagens = quer_personagens()
    modelos = MODELOS + (MODELOS_PERSONAGENS if op.personagens else [])

    local = RAIZ / "local.json"
    if op.comfyui:
        motor = op.comfyui.resolve()
        if not (motor / "main.py").exists():
            parar(f"Não achei o ComfyUI em {motor}.")
        local.write_text(json.dumps({"comfyui": str(motor)}, indent=1), encoding="utf-8")
    elif local.exists():
        motor = Path(json.loads(local.read_text(encoding="utf-8"))["comfyui"])
    else:
        motor = RAIZ / "motor"

    falta = faltando(motor, modelos)
    if op.conferir or not falta:
        print("  Falta: " + ", ".join(falta) if falta else "  Tudo instalado.")
        sys.exit(1 if falta else 0)

    video = video_gb()
    if not video:
        parar(f"Não achei uma placa NVIDIA. O gerador precisa de uma, com {VIDEO_MINIMO_GB} GB de vídeo ou mais, e do driver dela.")
    for aviso in avisos(video, memoria_gb(), op.personagens):
        print("\n  Atenção: " + aviso)
    precisa = (ESPACO_GB if len(faltando(motor)) else 0) + (ESPACO_PERSONAGENS_GB if op.personagens else 0)
    if shutil.disk_usage(RAIZ).free < precisa * 1e9:
        parar(f"Falta espaço no disco. Libere pelo menos {precisa} GB.")

    print("\n1 de 3: motor de imagem (ComfyUI)")
    if not (motor / "main.py").exists():
        por_motor(motor)
    print("\n2 de 3: componentes do motor (cerca de 3 GB)")
    pronto = motor / ".venv" / "pixelamia.ok"
    if not pronto.exists() and not op.comfyui:
        rodar(sys.executable, "-m", "venv", motor / ".venv")
        python = motor / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        rodar(python, "-m", "pip", "install", "torch", "torchvision", "torchaudio", "--index-url", TORCH)
        rodar(python, "-m", "pip", "install", "-r", motor / "requirements.txt")
        pronto.write_text("ok")
    print(f"\n3 de 3: modelos (cerca de {50 if op.personagens else 12} GB)")
    for caminho, url in modelos:
        baixar(url, motor / "models" / caminho)
    print("\n  Pronto! Abra a Pixelamia pelo arquivo Abrir.bat.\n")


if __name__ == "__main__":
    main()
