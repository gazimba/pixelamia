"""Os estilos que não são pixel art: o desenho só é recortado e diminuído, com a borda macia."""
import numpy as np
from PIL import Image, ImageChops
from scipy import ndimage

from ..configuracao import CONFIG
from .ciclo import escolher_quadros, meio
from .reduzir import recortar

CFG = CONFIG["liso"]
TUDO_EM_VOLTA = np.ones((3, 3))


def _sem_ciscos(figura):
    """Só as partes que contam: um ponto solto no fundo não é do personagem."""
    partes, quantas = ndimage.label(figura, TUDO_EM_VOLTA)
    if quantas < 2:
        return figura
    tamanhos = ndimage.sum(figura, partes, range(quantas + 1))
    return figura & (tamanhos >= tamanhos.max() * CFG["cisco"])[partes]


def encolher(desenho, passo):
    """O personagem recortado do fundo claro, com `passo` pontos do desenho virando um."""
    rgb, figura = recortar(desenho)
    figura = _sem_ciscos(figura)
    if not figura.any():
        raise ValueError("A imagem saiu vazia. Gere de novo.")
    inteiro = Image.fromarray(np.dstack([rgb, figura.astype(np.uint8) * 255]))
    inteiro = inteiro.crop(inteiro.getchannel("A").getbbox())
    tamanho = [max(1, round(lado / passo)) for lado in inteiro.size]
    # com a cor já multiplicada pela transparência, o branco do fundo não vaza para a borda
    return inteiro.convert("RGBa").resize(tamanho, Image.LANCZOS).convert("RGBA")


def _sem_fundo(quadro):
    """Um quadro do vídeo com o fundo de cor lisa transparente e a borda sem a cor dele."""
    a = np.asarray(quadro.convert("RGB")).astype(np.float32)
    fundo = np.median(np.concatenate([a[:4, :4], a[:4, -4:]]).reshape(-1, 3), axis=0)
    de, ate = CFG["fundo"]
    longe = np.abs(a - fundo).max(-1)
    manchas, _ = ndimage.label(longe < ate)
    # com fundo colorido, o vão entre as pernas também é fundo; com fundo branco, pode ser roupa branca
    de_fora = manchas > 0 if np.ptp(fundo) > ate else np.isin(manchas, np.unique(np.concatenate(
        [manchas[0], manchas[-1], manchas[:, 0], manchas[:, -1]]))) & (manchas > 0)
    cheio = np.where(de_fora, np.clip((longe - de) / (ate - de), 0, 1), 1)
    figura = _sem_ciscos(cheio > 0)
    cheio = (cheio * figura)[..., None]
    cor = np.clip((a - (1 - cheio) * fundo) / np.maximum(cheio, 0.05), 0, 255)
    return Image.fromarray(np.dstack([cor, cheio * 255]).round().astype(np.uint8))


def do_filme(quadros, parado, quantos=8, repete=True):
    """Como `ciclo.sprites_do_filme`, sem grade nem paleta. A escolha dos quadros é feita em miniaturas, para ser rápida."""
    inteiros = [_sem_fundo(q).resize(parado.size, Image.LANCZOS) for q in quadros]
    lado = CFG["miniatura"]
    pequenos = [np.asarray(q.resize((lado, lado), Image.BILINEAR)) for q in inteiros]
    if not all((p[..., 3] > 127).any() for p in pequenos):
        raise ValueError("O personagem sumiu no meio do vídeo. Gere de novo.")
    alvo = meio(np.asarray(parado.resize((lado, lado), Image.BILINEAR)))
    escolhidos = escolher_quadros(pequenos, alvo, quantos, repete)
    vezes = parado.width / lado
    return [ImageChops.offset(inteiros[n], round(andou * vezes), 0) for n, andou in escolhidos]
