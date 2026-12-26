"""Onde ficam a cabeça e a mão do personagem, parado e em cada quadro de um movimento.

No parado, a cabeça é o topo do desenho e a mão é a mancha de pele ao lado do corpo. Nos quadros, procura-se o mesmo pedaço
de desenho perto de onde ele estava, escolhendo o caminho mais parecido e com menos saltos do começo ao fim.
"""
import numpy as np

from ..configuracao import VESTIARIO
from .cores import para_lab

CFG = VESTIARIO["ancoras"]
VAZIO = 400.0  # diferença entre um pixel do desenho e o fundo transparente


def _pixels(sprite):
    p = np.asarray(sprite.convert("RGBA"))
    return p[..., :3].astype(float), p[..., 3] > 127


def _caixa(dentro):
    y, x = np.nonzero(dentro)
    return x.min(), y.min(), x.max() + 1, y.max() + 1


def tons_da_pele(frente):
    """As cores de pele mais comuns no rosto, em Lab. Vêm do desenho de frente e valem para todas as vistas."""
    rgb, dentro = _pixels(frente)
    _, cima, _, baixo = _caixa(dentro)
    c, cores = CFG["pele"], rgb[cima:round(cima + (baixo - cima) * CFG["pele"]["rosto_ate"])][
        dentro[cima:round(cima + (baixo - cima) * CFG["pele"]["rosto_ate"])]]
    cores, vezes = np.unique(cores, axis=0, return_counts=True)
    lab = para_lab(cores)
    tom, croma = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])), np.hypot(lab[:, 1], lab[:, 2])
    serve = (lab[:, 0] > c["luz_minima"]) & (tom > c["tom"][0]) & (tom < c["tom"][1]) & (croma > c["croma"][0]) & (croma < c["croma"][1])
    tons = lab[serve][np.argsort(-vezes[serve])[:c["quantos_tons"]]]
    # perto de um rosto claro, os tons escuros são da barba ou do couro
    return tons[tons[:, 0] > tons[:, 0].max() - c["mais_escuro_ate"]] if len(tons) else tons


def _pele(rgb, dentro, tons):
    """Onde há pele de um dos tons do rosto."""
    if not len(tons):
        return np.zeros_like(dentro)
    return dentro & (np.linalg.norm(para_lab(rgb)[:, :, None] - tons, axis=3).min(2) < CFG["pele"]["perto"])


def _manchas(m):
    """As manchas de pixels encostados, cada uma como (ys, xs)."""
    falta, achadas = m.copy(), []
    for y0, x0 in zip(*np.nonzero(m)):
        if not falta[y0, x0]:
            continue
        falta[y0, x0], fila, juntos = False, [(y0, x0)], []
        while fila:
            y, x = fila.pop()
            juntos.append((y, x))
            for v in range(max(0, y - 1), min(m.shape[0], y + 2)):
                for h in range(max(0, x - 1), min(m.shape[1], x + 2)):
                    if falta[v, h]:
                        falta[v, h] = False
                        fila.append((v, h))
        achadas.append(np.array(juntos).T)
    return achadas


def cabeca(sprite):
    """O ponto mais alto da cabeça, no meio dela."""
    _, dentro = _pixels(sprite)
    _, cima, _, baixo = _caixa(dentro)
    faixa = dentro[cima:cima + max(2, round((baixo - cima) * CFG["faixa_da_cabeca"]))]
    x = np.nonzero(faixa)[1]
    return round((x.min() + x.max()) / 2), int(cima)


def largura_da_cabeca(sprite):
    """A parte mais larga do alto do desenho, até a altura do rosto."""
    _, dentro = _pixels(sprite)
    _, cima, _, baixo = _caixa(dentro)
    x = np.nonzero(dentro[cima:round(cima + (baixo - cima) * CFG["ate_o_rosto"]) + 1])[1]
    return int(x.max() - x.min() + 1)


def _fim_do_braco(dentro, caixa, na_esquerda):
    """Onde termina o braço caído ao lado do corpo: a borda de fora volta de repente para a perna. None se ela não voltar."""
    (_, cima, _, baixo), c = caixa, CFG["mao"]
    alto = baixo - cima
    lado = dentro if na_esquerda else dentro[:, ::-1]
    linhas = range(round(cima + alto * c["faixa"][0]), round(cima + alto * c["faixa"][1]))
    borda = np.array([lado[y].argmax() if lado[y].any() else lado.shape[1] for y in linhas])
    saltos = np.flatnonzero(np.diff(borda) >= alto * c["braco"]["salto"])
    if not len(saltos):
        return None
    ponta = saltos[0]
    recuo = round(alto * c["braco"]["meio_da_mao"])
    y = linhas[max(0, ponta - recuo)]
    x = borda[max(0, ponta - 2 * recuo):ponta + 1].min() + recuo
    return np.array([x if na_esquerda else dentro.shape[1] - 1 - x, y])


def mao(sprite, vista, tons, qual="mao"):
    """O meio de uma das mãos: "mao" segura a arma, "outra_mao" o escudo. Sem pele à vista, o lugar onde ela costuma ficar."""
    rgb, dentro = _pixels(sprite)
    caixa = esq, cima, dir_, baixo = _caixa(dentro)
    alto, largo, c = baixo - cima, dir_ - esq, CFG["mao"]
    onde = c["lugar"][qual][vista]
    alvo = np.array([esq + largo * onde[0], cima + alto * onde[1]])
    pele = _pele(rgb, dentro, tons)
    ponta = _fim_do_braco(dentro, caixa, onde[0] < 0.5) if vista in c["braco"]["vistas"] else None
    if ponta is not None:
        alvo = ponta
        y, x = np.indices(dentro.shape)
        pele &= np.hypot(x - alvo[0], y - alvo[1]) <= alto * c["braco"]["perto"]  # sem isto, um braço nu puxaria a mão para o cotovelo
    pele[:round(cima + alto * c["faixa"][0])] = False
    pele[round(cima + alto * c["faixa"][1]):] = False
    minimo, melhor, menor = c["area_minima"] * alto ** 2, alvo, c["longe"] * alto
    for y, x in _manchas(pele):
        meio = np.array([x.mean(), y.mean()])
        d = np.linalg.norm(meio - alvo)
        if len(y) >= minimo and d < menor:
            melhor, menor = meio, d
    return round(melhor[0]), round(melhor[1])


def _diferencas(modelo, quadro, ponto, raio, busca):
    """O quanto cada lugar em volta do ponto é diferente do pedaço do modelo, em uma grade de (2*busca+1) de lado."""
    (cor, tem), (cor2, tem2), (x, y), folga = modelo, quadro, ponto, raio + busca
    def recorte(a, r, fundo):
        cheio = np.pad(a, [(folga, folga), (folga, folga)] + [(0, 0)] * (a.ndim - 2), constant_values=fundo)
        return cheio[y + folga - r:y + folga + r + 1, x + folga - r:x + folga + r + 1]
    a, ma = recorte(cor, raio, 0), recorte(tem, raio, False)
    b, mb = recorte(cor2, folga, 0), recorte(tem2, folga, False)
    lado, saida = 2 * raio + 1, np.empty((2 * busca + 1,) * 2)
    for i in range(2 * busca + 1):
        for j in range(2 * busca + 1):
            bb, mm = b[i:i + lado, j:j + lado], mb[i:i + lado, j:j + lado]
            d = np.minimum(np.linalg.norm(a - bb, axis=2), VAZIO)
            saida[i, j] = np.where(ma & mm, d, np.where(ma | mm, VAZIO, 0)).mean()
    return saida


def _melhor_caminho(custos, salto):
    """Um lugar por quadro, somando a diferença do desenho e o tamanho dos saltos."""
    lado = custos[0].shape[0]
    pos = np.stack(np.meshgrid(range(lado), range(lado), indexing="ij"), -1).reshape(-1, 2)
    pulo = salto * np.linalg.norm(pos[:, None] - pos[None], axis=2)
    total, veio = custos[0].ravel(), []
    for c in custos[1:]:
        soma = total[:, None] + pulo
        veio.append(soma.argmin(0))
        total = soma.min(0) + c.ravel()
    caminho = [int(total.argmin())]
    for v in reversed(veio):
        caminho.append(int(v[caminho[-1]]))
    return [pos[k] for k in caminho[::-1]]


def _so_de_mao(quadro, tons, ponto, busca, adiante):
    """De 0 a 2 em cada lugar da grade: quanto falta para o miolo ser de pele, mais quanta pele continua dali para baixo.

    A mão é a ponta do braço. Um lugar com pele em volta e mais pele adiante é o antebraço.
    """
    pele, (x, y), folga = _pele(*quadro, tons).astype(float), ponto, busca + 1 + adiante
    m = np.pad(pele, folga)[y:y + 2 * folga + 1, x:x + 2 * folga + 1]

    def miolo(dv, dh):
        ini, lado = adiante, 2 * busca + 1
        return sum(m[1 + ini + v + dv:1 + ini + v + dv + lado, 1 + ini + h + dh:1 + ini + h + dh + lado]
                   for v in (-1, 0, 1) for h in (-1, 0, 1)) / 9
    # em diagonal a distância é a mesma, por isso 0,7
    torto = round(adiante * 0.7)
    continua = np.max([miolo(adiante, 0), miolo(torto, torto), miolo(torto, -torto)], axis=0)
    return 1 - miolo(0, 0) + continua


def seguir(parado, quadros, ponto, parte, tons=()):
    """O ponto em cada quadro. `parte`: "cabeca" ou "mao", que têm tamanhos e alcances próprios. Com `tons`, prefere onde há pele."""
    c, modelo = CFG["seguir"][parte], _pixels(parado)
    _, cima, _, baixo = _caixa(modelo[1])
    alto = baixo - cima
    raio, busca = max(2, round(alto * c["raio"])), max(3, round(alto * c["alcance"]))
    desce = round(alto * c["desce"])  # o topo da cabeça fica na borda: olha-se um pouco para dentro do desenho
    centro = ponto[0], ponto[1] + desce
    quadros = [_pixels(q) for q in quadros]
    custos = [_diferencas(modelo, q, centro, raio, busca) for q in quadros]
    if len(tons):
        custos = [k + c["sem_pele"] * _so_de_mao(q, tons, centro, busca, round(alto * c["adiante"])) for k, q in zip(custos, quadros)]
    return [(int(ponto[0] + j - busca), int(ponto[1] + i - busca)) for i, j in _melhor_caminho(custos, c["salto"])]


def dedos(sprite, ponto, tons):
    """Os pixels de pele em volta da mão, que ficam por cima do cabo da arma."""
    rgb, dentro = _pixels(sprite)
    _, cima, _, baixo = _caixa(dentro)
    y, x = np.indices(dentro.shape)
    return _pele(rgb, dentro, tons) & (np.hypot(x - ponto[0], y - ponto[1]) <= max(2, (baixo - cima) * VESTIARIO["raio_da_mao"]))
