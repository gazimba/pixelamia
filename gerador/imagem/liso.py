"""Os estilos que não são pixel art: o desenho só é recortado e diminuído, com a borda macia."""
import numpy as np
from PIL import Image, ImageChops
from scipy import ndimage

from ..configuracao import CONFIG
from .ciclo import escolher_quadros, meio
from .cores import para_lab, para_rgb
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


def _casa(ab):
    """Em que quadradinho do mapa de tons cada cor cai."""
    lado = round(1 / CFG["tom"])
    return tuple(np.moveaxis(np.clip(((ab + 0.5) / CFG["tom"]).astype(int), 0, lado - 1), -1, 0)), lado


def _tons_de(desenhos):
    """O mapa de tons dos desenhos parados: quais existem e, para cada um que não existe, o mais perto que existe."""
    a = np.concatenate([(x := np.asarray(d.convert("RGBA")))[x[..., 3] > CFG["cheio"]][:, :3] for d in desenhos])
    onde, lado = _casa(para_lab(a)[:, 1:])
    quantos = np.zeros((lado, lado))
    np.add.at(quantos, onde, 1)
    existe = ndimage.binary_dilation(quantos > CFG["raro"], TUDO_EM_VOLTA)
    return existe, np.stack(ndimage.distance_transform_edt(~existe, return_distances=False, return_indices=True), -1)


def _nos_tons(sprite, tons):
    """(o sprite só com tons do desenho parado, quanto dele precisou mudar). O vídeo tinge as peças com o contrário da cor do fundo."""
    existe, perto = tons
    a = np.asarray(sprite).copy()
    figura = a[..., 3] > 0
    lab = para_lab(a[figura][:, :3])
    onde, _ = _casa(lab[:, 1:])
    estranho = ~existe[onde]
    lab[estranho, 1:] = (perto[onde][estranho] + 0.5) * CFG["tom"] - 0.5
    cor = a[figura]
    cor[estranho, :3] = para_rgb(lab[estranho])
    a[figura] = cor
    return Image.fromarray(a), float(estranho.mean()) if len(estranho) else 0.0


def _mais_limpo(escolhidos, sujeira):
    """Troca cada quadro pelo vizinho que saiu mais nítido: o vídeo guarda um em cada quatro com mais detalhe. Nenhum se repete."""
    perto, ultimo, antes, novos = CFG["vizinhos"], len(sujeira), -1, []
    for (n, andou), (depois, _) in zip(escolhidos, [*escolhidos[1:], (ultimo, 0)]):
        livres = range(max(antes + 1, n - perto), min(depois, n + perto + 1))
        antes = min(livres, key=sujeira.__getitem__, default=n)
        novos.append((antes, andou))
    return novos


def do_filme(quadros, parado, quantos=8, repete=True, tambem=None):
    """Como `ciclo.sprites_do_filme`, sem grade nem paleta. A escolha dos quadros é feita em miniaturas, para ser rápida."""
    tons = _tons_de([parado, tambem] if tambem else [parado])
    inteiros, sujeira = zip(*(_nos_tons(_sem_fundo(q).resize(parado.size, Image.LANCZOS), tons) for q in quadros))
    lado = CFG["miniatura"]
    pequenos = [np.asarray(q.resize((lado, lado), Image.BILINEAR)) for q in inteiros]
    if not all((p[..., 3] > 127).any() for p in pequenos):
        raise ValueError("O personagem sumiu no meio do vídeo. Gere de novo.")
    alvo = meio(np.asarray(parado.resize((lado, lado), Image.BILINEAR)))
    escolhidos = _mais_limpo(escolher_quadros(pequenos, alvo, quantos, repete), sujeira)
    vezes = parado.width / lado
    return [ImageChops.offset(inteiros[n], round(andou * vezes), 0) for n, andou in escolhidos]
