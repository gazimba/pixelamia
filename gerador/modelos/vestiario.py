"""Vestiário: armas, escudos e chapéus que os personagens do projeto põem e tiram.

Em dados/projetos/<projeto>/vestiario/:
  vestiario.json        as peças, quem está com qual e os pontos acertados à mão
  <peça>-bruto.png      o desenho grande do objeto que virou peça
  <peça>.png            a peça no tamanho escolhido
  pontos-<personagem>.json   onde ficam a cabeça e as mãos em cada quadro. É refeito quando o personagem muda

O personagem não é alterado: ele vestido é montado na hora, a partir destas partes.
"""
import shutil
import threading
import time

import numpy as np
from PIL import Image, ImageOps

from ..configuracao import VESTIARIO as CFG
from ..erros import AgoraNao, ErroDePedido, NaoExiste
from ..imagem import ancoras
from ..imagem.animar import folha
from ..imagem.basico import em_png, encolher
from ..imagem.cena import recortar
from ..imagem.cores import INTENSIDADES, pintar
from ..imagem.pecas import ponta_para_cima, so_o_chapeu
from ..imagem.vestir import espelhar, girar, vestir
from ..textos.dicionario import cita
from . import objetos, personagens, projetos

PARTES = {p["id"]: p for p in CFG["partes"]}
ESPELHADAS = {d: v["espelho"] for d, v in personagens.DIRECOES.items() if "espelho" in v}
_trava = threading.RLock()


def raiz(proj):
    return projetos.pasta(proj) / "vestiario"


def _ler(proj):
    p = raiz(proj) / "vestiario.json"
    return projetos.ler_json(p) if p.exists() else {"pecas": [], "quem": {}}


def _gravar(proj, dados):
    projetos.gravar_json(raiz(proj) / "vestiario.json", dados)


def _peca(dados, ident):
    peca = next((p for p in dados["pecas"] if p["id"] == ident), None)
    if peca is None:
        raise NaoExiste("Essa peça não existe mais.")
    return peca


def _de(dados, personagem):
    """O que o personagem veste e os pontos dele que foram acertados à mão."""
    return dados["quem"].setdefault(personagem, {"veste": [], "pontos": {}})


# ---------- peças ----------
def _desenhar(proj, peca):
    """Refaz a peça no tamanho pedido, a partir do desenho grande."""
    projeto = projetos.com_estilo(projetos.ler(proj), peca["estilo"])
    with Image.open(raiz(proj) / f"{peca['id']}-bruto.png") as bruta:
        im = encolher(bruta, peca["px"], projeto)
    im = recortar(pintar([im], projeto["cores"], INTENSIDADES.get(peca["intensidade"]))[0])
    if peca["parte"] == "cabeca":
        im = so_o_chapeu(im, **CFG["so_o_chapeu"])
    elif cita(peca["nome"], CFG["laminas"]):
        im = ponta_para_cima(im)
    im.save(raiz(proj) / f"{peca['id']}.png")
    peca.update(largura=im.width, altura=im.height, versao=peca["versao"] + 1)


def _tamanho_sugerido(proj, parte):
    """Proporcional aos personagens do projeto: um chapéu, à cabeça deles; o resto, à altura."""
    p, elenco = PARTES[parte], personagens.listar(proj)
    if not elenco:
        raise AgoraNao("Crie um personagem antes de fazer a primeira peça.")
    if "tamanho" in p:
        return _px_permitido(round(float(np.median([f["px"] for f in elenco])) * p["tamanho"]))
    larguras = []
    for f in elenco:
        with Image.open(personagens.arquivo(proj, f["id"], personagens.FRENTE)) as im:
            larguras.append(ancoras.largura_da_cabeca(im))
    return _px_permitido(round(float(np.median(larguras)) * p["tamanho_pela_cabeca"]))


def _px_permitido(px):
    menor, maior = CFG["px"]
    return min(max(px, menor), maior)


def nova_peca(proj, objeto, parte):
    """Um objeto do projeto vira peça de vestir. O objeto continua como estava."""
    if parte not in PARTES:
        raise ErroDePedido("Esse lugar do corpo não existe.")
    ficha, origem = objetos.ler(proj, objeto), objetos.arquivo(proj, objeto, "grande")
    with _trava:
        dados = _ler(proj)
        if sum(not p.get("descartada") for p in dados["pecas"]) >= CFG["pecas_max"]:
            raise ErroDePedido(f"O guarda-roupa guarda até {CFG['pecas_max']} peças.")
        ident = f"{int(time.time() * 1000)}-1"
        raiz(proj).mkdir(exist_ok=True)
        shutil.copyfile(origem, raiz(proj) / f"{ident}-bruto.png")
        peca = {"id": ident, "nome": ficha["texto"], "parte": parte, "objeto": objeto, "estilo": ficha.get("estilo"),
                "intensidade": ficha.get("intensidade"), "px": _tamanho_sugerido(proj, parte), "pega": PARTES[parte]["pega"], "giro": 0,
                "versao": 0}
        _desenhar(proj, peca)
        dados["pecas"].append(peca)
        _gravar(proj, dados)
    return peca


def mudar_peca(proj, ident, px=None, pega=None, giro=None):
    """`pega`: de 0 a 1 na largura e na altura da peça, onde ela encosta na mão ou no topo da cabeça."""
    with _trava:
        dados = _ler(proj)
        peca = _peca(dados, ident)
        if px is not None:
            peca["px"] = _px_permitido(px)
        if pega is not None:
            peca["pega"] = list(pega)
        if giro is not None:
            peca["giro"] = giro % 360
        _desenhar(proj, peca)
        _gravar(proj, dados)
    return peca


def descartar_peca(proj, ident, voltar=False):
    """Some do guarda-roupa e de quem estava com ela. Dá para desfazer."""
    with _trava:
        dados = _ler(proj)
        _peca(dados, ident)["descartada"] = not voltar
        _gravar(proj, dados)


def escolher(proj, idents):
    """As peças pedidas, uma por parte do corpo no máximo."""
    dados = _ler(proj)
    pecas = [_peca(dados, i) for i in idents]
    if len({p["parte"] for p in pecas}) < len(pecas):
        raise ErroDePedido("Escolha só uma peça para cada parte do corpo.")
    return pecas


def nome_no_personagem(peca):
    """O nome sem o jeito de posar do objeto: "espada em pé" faria a pessoa segurar a espada para cima."""
    nome = peca["nome"]
    for sobra in CFG["roupa"]["tirar_do_nome"]:
        nome = nome.replace(sobra, "")
    return nome


def desenho_grande(proj, peca):
    """O desenho grande da peça já acertado: a espada em pé e o chapéu sem a cabeça que às vezes vem junto."""
    with Image.open(raiz(proj) / f"{peca['id']}.png") as im:
        im = im.convert("RGBA")
    vezes = max(1, CFG["peca_grande_px"] // max(im.size))
    im = im.resize((im.width * vezes, im.height * vezes), Image.NEAREST)
    fundo = Image.new("RGB", (CFG["peca_grande_px"] + 2 * CFG["peca_grande_margem"],) * 2, "white")
    fundo.paste(im, ((fundo.width - im.width) // 2, (fundo.height - im.height) // 2), im)
    return fundo


def arquivo_da_peca(proj, ident):
    _peca(_ler(proj), ident)
    return raiz(proj) / f"{ident}.png"


# ---------- quem veste ----------
def _vestidas(dados, personagem):
    ids = _de(dados, personagem)["veste"]
    return [p for p in dados["pecas"] if p["id"] in ids and not p.get("descartada")]


def por(proj, lista, ident, ligada):
    """Veste ou tira a peça em cada personagem da lista. Cada parte do corpo leva uma peça só."""
    with _trava:
        dados = _ler(proj)
        parte = _peca(dados, ident)["parte"]
        for personagem in lista:
            personagens.ler(proj, personagem)
            de = _de(dados, personagem)
            de["veste"] = [i for i in de["veste"] if _peca(dados, i)["parte"] != parte] + [ident] * ligada
        _gravar(proj, dados)


def ver(proj):
    """Tudo que a tela mostra. `marca` muda quando a aparência do personagem vestido muda."""
    dados, elenco = _ler(proj), []
    for f in personagens.listar(proj):
        vestidas = _vestidas(dados, f["id"])
        marca = "-".join([str(f["versao"]), *(f"{p['id']}v{p['versao']}" for p in vestidas), str(_de(dados, f["id"]).get("mexida", 0))])
        elenco.append({k: f[k] for k in ("id", "texto", "tela", "px", "direcoes", "movimentos")}
                      | {"veste": [p["id"] for p in vestidas], "marca": marca})
    return {"pecas": [p for p in dados["pecas"] if not p.get("descartada")], "elenco": elenco}


# ---------- onde ficam a cabeça e as mãos ----------
def _pontos_parados(sprite, vista, tons, acertados):
    achar = {"cabeca": lambda: ancoras.cabeca(sprite), "mao": lambda: ancoras.mao(sprite, vista, tons),
             "outra_mao": lambda: ancoras.mao(sprite, vista, tons, "outra_mao")}
    return {ponto: tuple(acertados[ponto]) if ponto in acertados else achar[ponto]() for ponto in CFG["pontos"]}


def _achar_pontos(quadros, acertados):
    """{movimento: {vista: [pontos de cada quadro]}}, só das vistas que são desenhadas."""
    parados = quadros["parado"]
    tons = ancoras.tons_da_pele(parados[personagens.FRENTE][0])
    de_pe = {v: _pontos_parados(parados[v][0], v, tons, acertados.get(v, {})) for v in parados if v not in ESPELHADAS}
    achados = {"parado": {v: [p] for v, p in de_pe.items()}}
    for mov, vistas in quadros.items():
        if mov == "parado":
            continue
        achados[mov] = {}
        for v, tira in vistas.items():
            if v in ESPELHADAS:
                continue
            seguidos = {ponto: ancoras.seguir(parados[v][0], tira, onde, "cabeca" if ponto == "cabeca" else "mao",
                                              () if ponto == "cabeca" else tons) for ponto, onde in de_pe[v].items()}
            achados[mov][v] = [dict(zip(seguidos, juntos)) for juntos in zip(*seguidos.values())]
    return achados


def _pontos(proj, ficha, quadros, de):
    """Os pontos de todos os quadros. Procurar demora alguns segundos, então ficam guardados enquanto nada muda."""
    guardado, marca = raiz(proj) / f"pontos-{ficha['id']}.json", [ficha["versao"], de.get("mexida", 0)]
    with _trava:
        if guardado.exists() and (antes := projetos.ler_json(guardado))["marca"] == marca:
            return antes["pontos"]
        pontos = _achar_pontos(quadros, de["pontos"])
        projetos.gravar_json(guardado, {"marca": marca, "pontos": pontos})
    return pontos


def acertar_ponto(proj, personagem, vista, ponto, lugar):
    """A pessoa mostrou onde fica a mão ou a cabeça no personagem parado. Sem `lugar`, volta ao que é achado sozinho."""
    ficha = personagens.ler(proj, personagem)
    if ponto not in CFG["pontos"] or vista not in ficha["direcoes"]:
        raise ErroDePedido("Opção desconhecida.")
    if lugar and not all(0 <= n < ficha["tela"] for n in lugar):
        raise ErroDePedido("Clique dentro do personagem.")
    if vista in ESPELHADAS:
        vista, lugar = ESPELHADAS[vista], lugar and [ficha["tela"] - 1 - lugar[0], lugar[1]]
    with _trava:
        dados = _ler(proj)
        de = _de(dados, personagem)
        da_vista = de["pontos"].setdefault(vista, {})
        if lugar:
            da_vista[ponto] = list(lugar)
        else:
            da_vista.pop(ponto, None)
        de["mexida"] = de.get("mexida", 0) + 1
        _gravar(proj, dados)


# ---------- vestir ----------
def _prontas(proj, vestidas, vista):
    """As peças giradas e viradas para a vista, com o que é preciso para pôr no lugar."""
    com_escudo, prontas = any(p["parte"] == "escudo" for p in vestidas), []
    for p in sorted(vestidas, key=lambda p: list(PARTES).index(p["parte"])):
        parte = PARTES[p["parte"]]
        with Image.open(raiz(proj) / f"{p['id']}.png") as im:
            im = im.convert("RGBA")
        im, pega = girar(im, (p["pega"][0] * (im.width - 1), p["pega"][1] * (im.height - 1)), p["giro"])
        if vista == "cima" and CFG["virada_nas_costas"]:
            im, pega = espelhar(im, pega)
        escondida = p["parte"] == "mao" and com_escudo and vista in CFG["arma_atras_com_escudo"]
        prontas.append({"im": im, "pega": pega, "segue": parte["segue"], "atras": parte["camada"][vista] == "atras" or escondida,
                        "mao_por_cima": parte["mao_por_cima"]})
    return prontas


def _vestir_tudo(proj, personagem, so=None):
    """(ficha, quadros sem nada, vestidos, camadas, pontos). `so`: (movimento, direção), para montar uma tira só."""
    ficha, dados = personagens.ler(proj, personagem), _ler(proj)
    vestidas, quadros = _vestidas(dados, personagem), personagens.quadros_de_tudo(proj, ficha)
    ordem = sorted(vestidas, key=lambda p: list(PARTES).index(p["parte"]))
    if so and (so[0] not in quadros or so[1] not in quadros[so[0]]):
        raise NaoExiste("Essa imagem não existe.")
    if not vestidas:
        return ficha, quadros, quadros, {}, {}
    pontos = _pontos(proj, ficha, quadros, _de(dados, personagem))
    tons = ancoras.tons_da_pele(quadros["parado"][personagens.FRENTE][0])
    vestidos, camadas = {}, {p["id"]: {} for p in ordem}
    for mov, vistas in quadros.items():
        for direcao in vistas:
            if so and so != (mov, direcao):
                continue
            vista = ESPELHADAS.get(direcao, direcao)
            prontas = _prontas(proj, vestidas, vista)
            tira = [_um_quadro(q, prontas, onde, tons) for q, onde in zip(vistas[vista], pontos[mov][vista])]
            vira = ImageOps.mirror if direcao in ESPELHADAS else (lambda im: im)
            vestidos.setdefault(mov, {})[direcao] = [vira(v) for v, _ in tira]
            for n, p in enumerate(ordem):
                camadas[p["id"]].setdefault(mov, {})[direcao] = [vira(c[n]) for _, c in tira]
    return ficha, quadros, vestidos, camadas, pontos


def _um_quadro(quadro, prontas, onde, tons):
    return vestir(quadro, [p | {"ponto": onde[p["segue"]], "mao": ancoras.dedos(quadro, onde[p["segue"]], tons)
                                if p["mao_por_cima"] and not p["atras"] else None} for p in prontas])


def imagem(proj, personagem, nome):
    """A tira do personagem vestido. `nome`: "<direção>" ou "<movimento>-<direção>"."""
    movimento, _, direcao = nome.rpartition("-")
    so = (movimento or "parado", direcao)
    return em_png(folha(_vestir_tudo(proj, personagem, so)[2][so[0]][direcao]))


def pontos_parados(proj, personagem):
    """Onde estão a cabeça e as mãos em cada direção, para a tela mostrar."""
    ficha = personagens.ler(proj, personagem)
    achados = _pontos(proj, ficha, personagens.quadros_de_tudo(proj, ficha), _de(_ler(proj), personagem))["parado"]
    todos = {v: p[0] for v, p in achados.items()}
    for d, v in ESPELHADAS.items():
        if d in ficha["direcoes"] and v in todos:
            todos[d] = {ponto: [ficha["tela"] - 1 - x, y] for ponto, (x, y) in todos[v].items()}
    return todos


def salvar(proj, personagem, nome):
    """O personagem vestido, ele sem nada e cada peça em folhas que se encaixam: basta o jogo pôr uma em cima da outra."""
    raiz(proj).mkdir(exist_ok=True)
    ficha, sem_nada, vestidos, camadas, pontos = _vestir_tudo(proj, personagem)
    if not camadas:
        raise AgoraNao("Vista alguma peça antes de salvar.")
    s, nomes = projetos.pasta_dos_salvos(proj), {p["id"]: p for p in _ler(proj)["pecas"]}
    base, caixa = projetos.nome_livre(s, nome, "vestido"), personagens.caixa_comum([sem_nada, vestidos], ficha["tela"])
    info = personagens.guardar_folhas(ficha, vestidos, caixa, s, base, projetos.ler(proj)["fundo"])
    info["sem_as_pecas"] = personagens.guardar_folhas(ficha, sem_nada, caixa, s, f"{base}-base")["folhas"]
    info["pecas_por_cima"] = [
        {"nome": nomes[i]["nome"], "parte": nomes[i]["parte"],
         "folhas": personagens.guardar_folhas(ficha, c, caixa, s, f"{base}-{nomes[i]['parte']}")["folhas"]} for i, c in camadas.items()]
    info["pontos"] = {m: {v: [{k: [x - caixa[0], y - caixa[1]] for k, (x, y) in q.items()} for q in qs] for v, qs in vistas.items()}
                      for m, vistas in pontos.items()}
    projetos.gravar_json(s / f"{base}.json", info)
    return {"salvo": base}
