"""Pixel art de coisas que brilham sobre fundo preto. Aqui quem separa a magia do fundo é a claridade, não o contorno."""
import numpy as np
from PIL import Image


def _claridade(a):
    return a[..., :3].max(-1)


def fundo_escuro(img, limite):
    """Se a borda do desenho é mesmo preta. Às vezes o motor ignora o pedido e pinta um cenário."""
    a = np.asarray(img.convert("RGB"))
    borda = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    return float((_claridade(borda) > limite).mean()) < 0.1


def no_centro(img, lado, ocupa, limite):
    """O desenho no meio de um quadrado preto, com o lado maior ocupando `ocupa` dele: é onde o vídeo começa ou termina."""
    a = np.asarray(img.convert("RGB")).copy()
    a[_claridade(a) <= limite] = 0
    y, x = np.nonzero(_claridade(a))
    if not len(y):
        raise ValueError("O desenho da magia saiu vazio. Gere de novo.")
    s = Image.fromarray(a[y.min():y.max() + 1, x.min():x.max() + 1])
    k = lado * ocupa / max(s.size)
    s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.NEAREST)
    t = Image.new("RGB", (lado, lado))
    t.paste(s, ((lado - s.width) // 2, (lado - s.height) // 2))
    return t


def _reduzir(img, n):
    """Cada pixel é a cor do meio da célula dele: some o borrado do vídeo e o traço fica firme."""
    a, c = np.asarray(img.convert("RGB")), img.width // n
    return np.median(a[:n * c, :n * c].reshape(n, c, n, c, 3).transpose(0, 2, 1, 3, 4).reshape(n, n, -1, 3), axis=2).astype(np.uint8)


def paleta(imagens, n, cores, minimo):
    """As `cores` que resumem os desenhos-chave. Todas as fases usam as mesmas, para nada piscar entre elas."""
    pequenos = [_reduzir(i, n) for i in imagens]
    tudo = np.concatenate([p[_claridade(p) > minimo] for p in pequenos])
    q = Image.fromarray(tudo[None]).quantize(cores, method=Image.Quantize.MEDIANCUT)
    return [tuple(int(v) for v in c) for c in np.unique(np.asarray(q.convert("RGB")).reshape(-1, 3), axis=0)]


def _redondo(n):
    """O que passa da borda some em curva, em vez de aparecer cortado reto."""
    y, x = np.mgrid[:n, :n] - (n - 1) / 2
    return np.hypot(x, y) < n / 2 - 1


def onde_acaba(quadros, n, resta, minimo):
    """Em que quadro a magia já se desfez: o primeiro, depois do maior, com só `resta` do tamanho dele.

    Daí em diante o vídeo costuma juntar tudo de novo, para chegar ao desenho final. Se ela nunca se desfaz, vale o vídeo inteiro.
    """
    cheios = np.array([(_claridade(_reduzir(q, n)) > minimo).sum() for q in quadros])
    maior = int(cheios.argmax())
    depois = np.nonzero(cheios[maior:] <= cheios[maior] * resta)[0]
    return maior + int(depois[0]) if len(depois) else len(quadros) - 1


def para_sprite(img, n, cores, minimo):
    """Quadro do vídeo ou desenho-chave -> sprite de `n` px, só com as cores dadas e fundo transparente."""
    p = _reduzir(img, n)
    base = Image.new("P", (1, 1))
    lista = np.array(cores, np.uint8)
    base.putpalette(np.concatenate([lista, np.repeat(lista[-1:], 256 - len(lista), axis=0)]).tobytes())
    q = np.asarray(Image.fromarray(p).quantize(palette=base, dither=Image.Dither.NONE).convert("RGB"))
    visivel = (_claridade(p) > minimo) & _redondo(n)
    return Image.fromarray(np.dstack([q * visivel[..., None], np.where(visivel, 255, 0)]).astype(np.uint8))
