"""Bonecos de pose e ciclo tirado do vídeo."""

import motor_falso
import numpy as np
import pytest
from PIL import Image, ImageDraw

from gerador.imagem import bonecos, ciclo
from gerador.imagem.ciclo import cambalhota, para_pixels, sprites_do_filme
from gerador.imagem.efeitos import explosao
from gerador.modelos import personagens


@pytest.mark.parametrize("modelo", [bonecos.BIPEDE, bonecos.QUADRUPEDE])
def test_boneco_anda_em_laco(modelo):
    for d in bonecos.DIRECOES:
        qs = [np.asarray(c) for c, _ in bonecos.andar(modelo, d, 4, lado=256, altura_px=180, chao_px=225)]
        assert all((q[0] == 255).all() and (q < 250).any() for q in qs)
        assert not (qs[0] == qs[1]).all()
    fim, comeco = bonecos.pose(modelo, 1.0), bonecos.pose(modelo, 0.0)
    assert all(np.allclose(a[0], b[0]) and np.allclose(a[1], b[1]) for a, b in zip(fim, comeco))


def _parado(px=80):
    im = motor_falso.andando(0).resize((px, px), Image.NEAREST).convert("RGBA")
    a = np.array(im)
    a[(a[..., :3] == 255).all(-1)] = 0
    return Image.fromarray(a)


def test_filme_vira_ciclo_fechado():
    qs = [motor_falso.andando(n) for n in range(49)]
    s = sprites_do_filme(qs, _parado(), 8)
    assert len(s) == 8 and {q.size for q in s} == {(80, 80)}
    a = [np.asarray(q).astype(int) for q in s]
    passo = [np.abs(a[i] - a[(i + 1) % 8]).mean() for i in range(8)]
    assert max(passo) < 2.5 * np.median(passo)  # a emenda não salta mais que os outros quadros
    cores = {tuple(c) for q in a for c in q[q[..., 3] > 0][:, :3]}
    assert cores <= {tuple(c) for c in np.asarray(_parado()).reshape(-1, 4)[:, :3].astype(int)}
    with pytest.raises(ValueError):
        sprites_do_filme([Image.new("RGB", (640, 640), "white")] * 20, _parado())


def test_borda_nao_fica_clara():
    im = Image.new("RGB", (64, 64), "white")
    im.paste((40, 30, 50), (19, 19, 45, 45))  # não cai certinho na grade de 8
    s = para_pixels(im, 8, np.array([[40, 30, 50], [230, 220, 200]]))
    assert (s[s[..., 3] > 0][:, :3] == (40, 30, 50)).all() and s[..., 3].any()


def test_branco_do_personagem_troca_o_fundo():
    im = Image.new("RGBA", (40, 40))
    im.paste((250, 250, 250, 255), (10, 10, 30, 30))
    assert personagens.fundo_do_filme(im)["cor"] != [255, 255, 255]
    assert personagens.fundo_do_filme(_parado())["cor"] == [255, 255, 255]


@pytest.mark.parametrize("px", [32, 48, 64, 96, 128])
def test_tela_divide_o_video(px):
    n = personagens.tela_de(px)
    assert n >= px * 1.25 and personagens.CFG["filme"]["lado"] % n == 0


def test_acao_corta_a_parte_parada():
    qs = [motor_falso.andando(0)] * 20 + [motor_falso.andando(n) for n in range(12)] + [motor_falso.andando(0)] * 17
    s = sprites_do_filme(qs, _parado(), 8, repete=False)
    assert len({q.tobytes() for q in s}) >= 6


def test_ciclo_nao_poe_ponto_claro_na_borda():
    p = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(p)
    d.rectangle((4, 4, 11, 13), fill=(46, 34, 47, 255))
    d.rectangle((5, 5, 10, 12), fill=(90, 80, 100, 255))
    d.point((7, 7), fill=(250, 240, 230, 255))
    q = Image.new("RGB", p.size, (120, 200, 120))
    q.paste(p, (0, 0), p)
    q.putpixel((4, 9), (250, 240, 230))  # o vídeo clareou um ponto do contorno
    q = q.resize((128, 128), Image.NEAREST)
    s = ciclo.para_pixels(q, 8, ciclo.cores_de(p), da_borda=ciclo._cores_da_borda(p))
    assert tuple(s[9, 4]) == (46, 34, 47, 255) and tuple(s[7, 7, :3]) == (250, 240, 230)


def test_ciclo_tapa_cisco_claro_que_o_desenho_nao_tem():
    base = np.zeros((20, 20, 4), np.uint8)
    base[3:18, 3:18] = (60, 50, 70, 255)
    base[5, 5] = (250, 250, 250, 255)  # brilho do olho, que é do desenho
    s = base.copy()
    s[14:16, 12] = (250, 250, 250, 255)
    limpo = ciclo.tapar_ciscos(s, base)
    assert (limpo == base).all()


def test_cambalhota_gira_o_quadro_mais_baixo_sem_sair_do_chao():
    def em_pe(altura):
        im = Image.new("RGBA", (40, 40))
        im.paste((200, 40, 40, 255), (14, 36 - altura, 26, 36))
        im.putpixel((14, 36 - altura), (0, 0, 255, 255))
        return im
    s = cambalhota([em_pe(a) for a in (30, 30, 24, 18, 18, 24, 30, 30)])
    assert len(s) == 8 and [im.getbbox()[3] for im in s] == [36] * 8
    assert [im.getbbox()[3] - im.getbbox()[1] for im in s] == [30, 24, 18, 12, 18, 12, 24, 30]
    assert all(set(im.getdata()) <= {(0, 0, 0, 0), (200, 40, 40, 255), (0, 0, 255, 255)} for im in s)


def _fogo():
    im = Image.new("RGBA", (64, 64))
    d = ImageDraw.Draw(im)
    for r, cor in ((18, (60, 10, 40)), (15, (250, 40, 0)), (10, (250, 200, 0)), (5, (250, 250, 230))):
        d.ellipse((32 - r, 32 - r, 32 + r, 32 + r), fill=cor)
    return im


def test_explosao_abre_e_some_com_as_cores_do_desenho():
    fogo = _fogo()
    s = explosao(fogo, 8)
    cheios = [int((np.asarray(q)[..., 3] > 0).sum()) for q in s]
    assert len(s) == 8 and s[0] == fogo and min(cheios) > 0
    assert cheios[-1] < max(cheios) / 5
    assert {tuple(c) for q in s for c in ciclo.cores_de(q)} <= {tuple(c) for c in ciclo.cores_de(fogo)}


def test_brilho_que_tinge_o_quadro_volta_as_cores_do_desenho():
    base = np.asarray(_parado().convert("RGBA"))
    cores = base[base[..., 3] > 0][:, :3].astype(np.float32)
    tons = ciclo.tons_de(cores)
    rosado = np.clip(cores * [1.2, 1, 1.1] + [45, 10, 25], 0, 255)
    volta = ciclo.igualar_tons(rosado, tons)
    assert np.abs(volta - cores).mean() < np.abs(rosado - cores).mean() / 3
    assert np.allclose(ciclo.igualar_tons(cores + 5, tons), cores + 5)


def test_magia_no_ar_fica_sem_sombra():
    base = np.asarray(_fogo()).copy()
    com = base.copy()
    com[49:51, 10:54] = (60, 10, 40, 255)
    sem = ciclo.tirar_sombra(com, base)
    assert not sem[49:51, :22, 3].any() and (sem[:47] == base[:47]).all()
