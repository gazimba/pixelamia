"""Personagens desenhados por cima do boneco 3D: ficam de mãos livres, e a arma do texto só aparece nos golpes.

O modelo de imagem segura mal uma arma de frente e de costas, mas acerta o corpo solto nas três vistas. Por isso o personagem é
guardado sem nada nas mãos, e as poses com alguma coisa (golpes, apontar o relógio) são desenhadas na hora do movimento.
"""
from ..configuracao import BONECO_3D
from ..textos.dicionario import cita, traduzir, trecho
from . import personagens

CFG = BONECO_3D
PALAVRAS = [p for a in CFG["armas"] for p in a["palavras"]]


def serve_para(corpo):
    return personagens.CORPOS[corpo].get("boneco_3d", False)


def para_desenhar(ficha):
    """A ficha sem as armas no texto, se ele for de mãos livres."""
    return personagens.de_maos_vazias(ficha, PALAVRAS) if ficha.get("maos_livres") else ficha


def usa(ficha):
    """Se as direções saem do boneco 3D. Ele não tem capa: quem usa uma segue pelo boneco que a veste."""
    return ficha.get("maos_livres", False) and not personagens.mostra_capa(ficha, "cima")


def _arma(ficha, movimento):
    """A arma que ele pega neste movimento, ou None."""
    if not ficha.get("maos_livres"):
        return None
    return next((a for a in CFG["armas"] if movimento in a["nos"] and cita(ficha["texto"], a["palavras"])
                 and ("tambem" not in a or cita(ficha["texto"], a["tambem"]))), None)


def para_mover(ficha, movimento):
    """A ficha que conta como ele faz este movimento: com a arma nos golpes e sem ela no resto."""
    return ficha if _arma(ficha, movimento) else para_desenhar(ficha)


def _quadro_a_quadro(ficha, nome):
    """O começo do nome dos guias, quando este movimento é desenhado pose por pose em vez de filmado. None quando não é."""
    cfg, arma = CFG["quadro_a_quadro"]["movimentos"].get(nome), _arma(ficha, nome)
    if not cfg or not usa(ficha) or not ficha.get("em_pe") or (nome == "atacar" and not (arma and arma.get("golpe"))):
        return None
    com = arma.get("guia_no_golpe", arma["guia"]) if arma else "-relogio" if cfg.get("guia_com_relogio") and com_relogio(ficha) else ""
    return ("cabeca-" if "cabeca" in ficha else "") + cfg["guia"] + com


def ajustar(ficha, movimento):
    """O movimento com o jeito próprio da arma, quando ela tem um, e com o tempo de cada pose, quando ele é desenhado."""
    guia = _quadro_a_quadro(ficha, movimento["id"])
    if guia:
        c = CFG["quadro_a_quadro"]["movimentos"][movimento["id"]]
        tempo = {k: c[k] for k in ("ordem", "ms", "ritmo", "folga")}
        return movimento | tempo | {"guias": guia, "quadros": len(c["ordem"])}
    arma = _arma(ficha, movimento["id"]) or {}
    return movimento | ({"texto": arma["ataque"], "por_vista": {}} if "ataque" in arma else {})


def pose(ficha, movimento):
    """O que desenhar antes do vídeo: {guia, faz, no_fim}. None quando ele começa e acaba parado."""
    if "guia" in movimento:
        return {"guia": movimento["guia"], "faz": movimento["faz"], "no_fim": True}
    arma = _arma(ficha, movimento["id"])
    if not arma:
        return None
    return {"guia": arma["guia"], "faz": dict.fromkeys(personagens.DESENHADAS, CFG["faz_arma"]), "no_fim": False}


def _pedido(qual, ficha, direcao, **partes):
    return personagens.montar(CFG["pedidos"][qual][direcao], **partes, tipo=personagens.CORPOS[ficha["corpo"]]["tipo"],
                              estilo=personagens.copia(ficha), texto=traduzir(ficha["texto"]))


def _na_vista(textos, direcao):
    return textos.get(direcao, textos["todas"])


def _bracos(c, este, outro_braco):
    """Quantos braços aparecem e o que faz o que não segura a arma. `outro_braco` é None quando o corpo o esconde: falar em
    dois braços ou em mão escondida faz o modelo desenhar a segunda."""
    return este["dois_bracos"].replace("{outro_braco}", outro_braco) if outro_braco else c["um_braco"]


def poses_desenhadas(ficha, direcao, movimento):
    """O que desenhar em um movimento feito quadro a quadro: [(o guia do boneco 3D, o pedido)], na ordem das poses."""
    c, corpo = CFG["quadro_a_quadro"], personagens.CORPOS[ficha["corpo"]]
    este, guias = c["movimentos"][movimento["id"]], movimento["guias"]
    # a arma, o escudo e o relógio entram só em `maos`: repetidos, saem em dobro
    texto = traduzir(personagens.de_maos_vazias(para_desenhar(ficha), CFG["relogio"])["texto"])
    sempre = {"tipo": corpo["tipo"], "texto": texto, "vista": c["vista"][direcao], "estilo": personagens.copia(ficha)}
    if "{arma}" in este["maos"]:
        sempre["arma"] = personagens.nome_da_arma(ficha)
    sempre["qual_relogio"] = traduzir(trecho(ficha["texto"], CFG["relogio"]).strip()) or c["relogio_comum"]
    relogio = _na_vista(este["com_relogio"], direcao) if com_relogio(ficha) and "com_relogio" in este else ""
    prontas = []
    for n, p in enumerate(este["poses"], 1):
        outro_braco = este["com_escudo"][direcao] if guias.endswith("escudo") else _na_vista(p["outro_braco"], direcao)
        pedido = c["pedido"].replace("{maos}", este["maos"]).replace("{bracos}", _bracos(c, este, outro_braco))
        pedido = pedido.replace("{faz}", _na_vista(p["faz"], direcao))
        prontas.append((f"{guias}-{n}", personagens.montar(pedido, relogio=relogio, **sempre)))
    return prontas


def mostra_relogio(ficha, movimento):
    """Se há um relógio nas poses deste movimento, do texto dele ou do próprio gesto."""
    return com_relogio(ficha) or movimento["guias"].endswith("relogio")


def precisa_da_pulseira(ficha, movimento):
    """Se o relógio dele tem de ser pintado no boneco: alguns guias já vêm com um."""
    return com_relogio(ficha) and not movimento["guias"].endswith("relogio")


def com_relogio(ficha):
    return cita(ficha["texto"], CFG["relogio"])


def _atras(texto, cabelo_curto=False):
    """O que se vê deste personagem por trás: de cada assunto, o primeiro caso que serve para o texto dele."""
    casos = (next((c for c in assunto["casos"] if "palavras" not in c or cita(texto, c["palavras"])), None) for assunto in CFG["atras"])
    return ", ".join(c.get("curto", c["texto"]) if cabelo_curto else c["texto"] for c in casos if c)


def pedido_em_pe(ficha, direcao, imagem_2=None, cabelo_curto=False):
    """O que dizer com o boneco em pé. `imagem_2`: o que ela mostra na primeira vista, "quem" ele é ou "como" desenhar.

    Sem dizer o que há atrás, o modelo desenha zíper e fivela nas costas. O relógio fica fora do texto: ele é uma peça pronta, posta
    depois no pulso certo. `cabelo_curto`: medido na frente, porque o texto da pessoa quase nunca diz o comprimento.
    """
    ficha = personagens.de_maos_vazias(ficha, CFG["relogio"])
    return _pedido("em_pe", ficha, direcao, imagem_2=CFG["imagem_2"].get(imagem_2, ""),
                   atras=_atras(traduzir(ficha["texto"]), cabelo_curto))


def pedido_da_pose(ficha, direcao, pose_):
    return _pedido("com", ficha, direcao, faz=pose_["faz"][direcao], atras=_atras(traduzir(ficha["texto"])))
