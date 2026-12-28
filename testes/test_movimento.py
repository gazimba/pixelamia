"""Bonecos de pose e ciclo tirado do vídeo."""

import motor_falso
import numpy as np
import pytest
from apoio import esperar
from PIL import Image, ImageDraw

from gerador.imagem import bonecos, ciclo
from gerador.imagem.ciclo import cambalhota, para_pixels, rolamento, sprites_do_filme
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


def test_ciclo_nao_emenda_o_passo_com_a_pose_parada():
    """O escudo ainda gira quando ele começa a andar. O trecho é o passo inteiro, de 22 quadros, e não um pedaço que recomeça num pulo."""
    quadros = []
    for k in range(33):
        q = np.zeros((40, 40, 4), np.uint8)
        q[8:24, 12:20] = (90, 90, 200, 255)
        escudo = round(4 + max(0, 1 - k / 20) * 15)
        q[8:26, 20:20 + escudo] = (240, 220, 200, 255)
        passo = round(4 * np.sin(2 * np.pi * (k - 2) / 22)) if k > 2 else 0
        q[24:36, 10 + passo:15 + passo] = (120, 70, 40, 255)
        q[24:36, 18 - passo:23 - passo] = (60, 30, 20, 255)
        quadros.append(q)
    assert ciclo.achar_volta(quadros)[1] == 22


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


@pytest.mark.parametrize("px", [32, 48, 64, 96, 128, 160, 192])
def test_tela_divide_o_video(px):
    n = personagens.tela_de(px)
    assert n >= px * 1.25 and personagens.filme_de(Image.new("L", (n, n)))["lado"] % n == 0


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


def _de_pe(altura, cor):
    """Um corpo com a cabeça de outra cor, em cima."""
    im = Image.new("RGBA", (40, 40))
    im.paste(cor, (14, 36 - altura, 26, 36))
    im.paste((0, 0, 255, 255), (14, 36 - altura, 26, 38 - altura))
    return im


def test_rolamento_passa_pelas_poses_no_mesmo_chao():
    vermelho, poses = (200, 40, 40, 255), [_de_pe(a, (40, 160, 60, 255)) for a in (20, 15, 21)]
    s = rolamento([_de_pe(a, vermelho) for a in (30, 28, 24, 18, 18, 22, 26, 30)], poses)
    assert [im.getbbox()[3] for im in s] == [36] * 8
    assert [im.getbbox()[3] - im.getbbox()[1] for im in s] == [30, 18, 20, 15, 21, 18, 22, 30]


def test_so_gente_tem_poses_desenhadas():
    rolar, gente = personagens.MOVIMENTOS["rolar"], {"corpo": "detalhado", "texto": "guerreira com uma espada"}
    assert [len(personagens.poses_de(gente, rolar, d)) for d in ("baixo", "esquerda", "cima")] == [1, 3, 1]
    assert not personagens.poses_de({"corpo": "quatro-patas"}, rolar, "esquerda")
    for d in personagens.DESENHADAS:
        for pose in personagens.poses_de(gente, rolar, d):
            v = personagens.vista_da_pose(d, pose)
            assert (v == d) == (d == "esquerda")
            pedido = personagens.pedido_de_pose(gente, v, pose)
            assert "{" not in pedido and pose["texto"][v] in pedido
            assert "gripping the handle of the only sword" in pedido and "both hands on the ground" not in pedido
            assert "gripping" not in personagens.pedido_de_pose({"corpo": "detalhado", "texto": "monge"}, v, pose)
            assert ("image 2" in pedido) == (v != "cima")
            assert ("weapon is on the right side" in pedido) == (v == "cima")


def test_rolar_desenha_as_poses_e_poe_no_meio_do_video(api):
    p = api.post("/api/projetos", json={"nome": "Jogo", "estilo": "rpg-16-bits"}).json()["id"]
    b = f"/api/p/{p}/personagens"
    api.post(b, json={"texto": "guerreira com uma espada", "corpo": "detalhado", "px": 64, "quantas": 1})
    esperar(api)
    i = api.get(b).json()[0]["id"]
    api.post(f"{b}/{i}/movimento", json={"movimento": "rolar", "direcoes": ["baixo"]})
    esperar(api)
    ficha = api.get(b).json()[0]
    assert ficha["movimentos"]["rolar"]["direcoes"] == ["baixo"]
    quadros = personagens._quadros(personagens.pasta(p, i) / "rolar-baixo.png", ficha["tela"])
    parado = np.count_nonzero(np.asarray(Image.open(personagens.pasta(p, i) / "baixo.png"))[..., 3])
    areas = [np.count_nonzero(np.asarray(q)[..., 3]) for q in quadros]
    assert len(quadros) == 8 and all(abs(a / parado - alvo) < 0.1 for a, alvo in zip(areas[2:3], (0.56,)))


def test_brilho_que_tinge_o_quadro_volta_as_cores_do_desenho():
    base = np.asarray(_parado().convert("RGBA"))
    cores = base[base[..., 3] > 0][:, :3].astype(np.float32)
    tons = ciclo.tons_de(cores)
    rosado = np.clip(cores * [1.2, 1, 1.1] + [45, 10, 25], 0, 255)
    volta = ciclo.igualar_tons(rosado, tons)
    assert np.abs(volta - cores).mean() < np.abs(rosado - cores).mean() / 3
    assert np.allclose(ciclo.igualar_tons(cores + 5, tons), cores + 5)


def test_lamina_que_brilha_nao_tinge_o_quadro():
    cores = np.repeat(np.linspace(20, 200, 100), 3).reshape(-1, 3).astype(np.float32)
    brilho = cores.copy()
    brilho[70:] = 255
    assert np.allclose(ciclo.igualar_tons(brilho, ciclo.tons_de(cores)), brilho)
