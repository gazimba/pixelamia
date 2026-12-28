"""O escudo desenhado à parte e posto por cima da pose, no lugar exato em que o boneco 3D o segura.

De lado, o escudo passa na frente da mão. O modelo insiste em desenhá-la por cima dele; aqui ela fica atrás, como no 3D.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

from ..configuracao import CONFIG
from . import manequim
from .reduzir import recortar

CFG = CONFIG["escudo_na_frente"]


def _onde(guia, direcao):
    """O disco do escudo na pose. A arma, que é fina, some ao afinar a máscara."""
    segura = np.asarray(manequim.arma_na_pose(guia, direcao)) > 127
    regioes, _ = ndimage.label(ndimage.binary_opening(segura, iterations=CFG["mais_largo_que_a_arma"]))
    return regioes == np.argmax(np.bincount(regioes[regioes > 0]))


def molde(guia, direcao):
    """O escudo do boneco 3D sozinho, de frente e redondo, para o modelo desenhar por cima."""
    onde = _onde(guia, direcao)
    cores = np.where(onde[..., None], np.asarray(manequim.na_pose(guia, direcao, {})), 255).astype(np.uint8)
    lado, folga = CFG["lado"], CFG["folga"]
    disco = Image.fromarray(cores).crop(Image.fromarray(onde).getbbox()).resize((lado - 2 * folga,) * 2, Image.LANCZOS)
    quadro = Image.new("RGB", (lado, lado), "white")
    quadro.paste(disco, (folga, folga))
    return quadro


def por(desenho, escudo, guia, direcao):
    """A pose com o escudo por cima, achatado e inclinado como o do boneco 3D."""
    cor, figura = recortar(escudo)
    figura = ndimage.binary_erosion(figura, iterations=CFG["beira"])  # a beira vem misturada com o fundo branco
    ys, xs = np.nonzero(figura)
    dele = np.array([(xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2])
    raio = np.array([np.ptp(xs), np.ptp(ys)]) / 2
    ys, xs = np.nonzero(_onde(guia, direcao))
    centro = np.array([xs.mean(), ys.mean()])
    # num disco cheio, a raiz da covariância é a metade do que leva o círculo de raio 1 até ele, sem girar o desenho
    valores, eixos = np.linalg.eigh(np.cov(np.stack([xs, ys])))
    leva = eixos @ np.diag(2 * np.sqrt(valores) * CFG["maior"]) @ eixos.T
    volta = np.diag(raio) @ np.linalg.inv(leva)
    comeco = dele - volta @ centro
    coeficientes = (*volta[0], comeco[0], *volta[1], comeco[1])
    mascara = Image.fromarray(figura.astype(np.uint8) * 255)
    posto, onde = (im.transform(desenho.size, Image.AFFINE, coeficientes, Image.BICUBIC) for im in (Image.fromarray(cor), mascara))
    pronto = desenho.convert("RGB")
    pronto.paste(CFG["traco"]["cor"], mask=onde.filter(ImageFilter.MaxFilter(CFG["traco"]["largura"])))
    pronto.paste(posto, mask=onde)
    return pronto
