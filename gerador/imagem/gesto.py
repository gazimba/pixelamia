"""O gesto de conjurar com arma comprida: a ponta de cima vai para a frente e volta pelo mesmo caminho.

O vídeo às vezes gira a arma ao contrário e mostra o cabo. Aqui se confere, quadro a quadro, qual das duas pontas está na frente.
Vale para o personagem de lado, olhando para a esquerda, que começa com a arma em pé na frente do corpo.
"""
import numpy as np

from ..configuracao import CONFIG
from .basico import ponta_da_frente

CFG = CONFIG["gesto"]


def _cores_em(pixels, x, y, raio):
    p = pixels[max(0, y - raio):y + raio + 1, max(0, x - raio):x + raio + 1].reshape(-1, 4)
    return p[p[:, 3] > 127][:, :3].astype(float)


def _diferenca(a, b):
    """Distância média de cada cor à mais parecida do outro lado, nos dois sentidos."""
    d = np.linalg.norm(a[:, None] - b[None], axis=2)
    return (d.min(1).mean() + d.min(0).mean()) / 2


def _pontas_da_arma(parado, raio, altura):
    """As cores das duas pontas da arma em pé: a de cima e a de baixo."""
    y, x = np.nonzero(parado[..., 3] > 127)
    na_frente = x < x.min() + altura * CFG["largura_da_arma"]
    y, x = y[na_frente], x[na_frente]
    cima, baixo = y.min(), y.max()
    return (_cores_em(parado, int(np.median(x[y < cima + 2 * raio])), cima + raio, raio),
            _cores_em(parado, int(np.median(x[y > baixo - 2 * raio])), baixo - raio, raio))


def _altura(sprite):
    _, cima, _, baixo = sprite.getchannel("A").getbbox()
    return baixo - cima


def ponta_na_frente(sprites):
    """Para cada quadro, se o que está mais à frente é a ponta de cima da arma. O primeiro é o parado, com a arma em pé."""
    pixels, altura = [np.asarray(s) for s in sprites], _altura(sprites[0])
    raio = max(1, round(altura * CFG["raio_da_ponta"]))
    cima, baixo = _pontas_da_arma(pixels[0], raio, altura)
    certos = [True]
    for p, s in zip(pixels[1:], sprites[1:]):
        x, y = ponta_da_frente(s)
        cores = _cores_em(p, x + raio, y, raio)
        certos.append(len(cores) > 0 and bool(_diferenca(cores, cima) < _diferenca(cores, baixo)))
    return certos


def _ate_o_auge(sprites, certos):
    """Os quadros da ida, até a arma chegar mais longe com a ponta certa na frente. Sem gesto que se veja, não há ida."""
    frente = [ponta_da_frente(s)[0] if certo else np.inf for s, certo in zip(sprites, certos)]
    if frente[0] - min(frente) < CFG["avanco_minimo"] * _altura(sprites[0]):
        return []
    # parada na frente, a arma balança: vale a primeira vez que ela chega lá
    auge = next(k for k, x in enumerate(frente) if x <= min(frente) + CFG["balanco"] * _altura(sprites[0]))
    return list(zip(sprites, certos))[:auge + 1]


def _ir_e_voltar(ida, quantos):
    """A volta passa pelos mesmos quadros da ida e é mais curta."""
    indo = quantos // 2 + 1
    posicoes = [*np.linspace(0, len(ida) - 1, indo), *np.linspace(len(ida) - 1, 0, quantos - indo + 1)[1:]]
    return [ida[round(p)] for p in posicoes]


def ida_e_volta(sprites):
    """(quadros, deu certo). Usa a metade do vídeo em que a arma nunca virou; se as duas viraram, só os quadros bons."""
    certos = ponta_na_frente(sprites)
    # a segunda metade, de trás para a frente, também é uma ida
    metades = [_ate_o_auge(sprites, certos), _ate_o_auge([sprites[0], *sprites[:0:-1]], [True, *certos[:0:-1]])]
    metades = [m for m in metades if m]
    if not metades:
        return list(sprites), False
    inteira = next((m for m in metades if all(certo for _, certo in m)), None)
    ida = [s for s, certo in inteira or metades[0] if certo]
    return _ir_e_voltar(ida, len(sprites)), inteira is not None
