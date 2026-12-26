"""A paleta e o realce não podem inventar cor."""
import numpy as np

from gerador.imagem import cores


def test_cinza_nao_vira_verde_na_paleta():
    cinza = np.random.default_rng(1).integers(118, 129, (400, 1)) + np.random.default_rng(2).integers(-1, 2, (400, 3))
    tons = cores.paleta(cinza.astype(np.uint8), 8)
    assert np.hypot(tons[:, 1], tons[:, 2]).max() < 0.01


def test_cor_que_ja_e_viva_nao_ganha_mais_cor():
    desenho = np.array([[[200, 110, 40], [96, 104, 128]]], np.uint8)
    novo = cores.realcar(desenho, np.ones((1, 2), bool), cores.INTENSIDADES["vivo"] | {"detalhe": 0, "contraste": 1, "escurece": 0}, 1)
    croma = [np.hypot(*cores.para_lab(d)[0][:, 1:].T) for d in (desenho, novo)]
    assert abs(croma[1][0] - croma[0][0]) < 0.004 and croma[1][1] > croma[0][1] * 1.1
