"""Personagens desenhados por cima do boneco 3D: ficam de mãos livres, e a arma do texto só aparece nos golpes.

O modelo de imagem segura mal uma arma de frente e de costas, mas acerta o corpo solto nas três vistas. Por isso o personagem é
guardado sem nada nas mãos, e as poses com alguma coisa (golpes, apontar o relógio) são desenhadas na hora do movimento.
"""
from ..configuracao import BONECO_3D
from ..imagem import manequim
from ..textos.dicionario import cita, traduzir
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
    com = arma["guia"] if arma else "-relogio" if com_relogio(ficha) else ""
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


def _mao_tapada(direcao, movimento):
    """Como pedir a vista em que o escudo passa na frente da mão que o segura. None nas outras."""
    if movimento["guias"].endswith("escudo"):
        return CFG["quadro_a_quadro"]["movimentos"][movimento["id"]]["mao_tapada"].get(direcao)
    return None


def escudo_na_frente(ficha, direcao, movimento):
    """(o guia de onde sai o escudo, o pedido) quando ele é desenhado à parte e posto por cima. None quando não é."""
    if not _mao_tapada(direcao, movimento):
        return None
    pedido = CFG["quadro_a_quadro"]["escudo_sozinho"]
    pedido = personagens.montar(pedido, nome=personagens.nome_do_escudo(ficha), estilo=personagens.copia(ficha))
    return f"{movimento['guias']}-1", pedido


def parado_para_as_poses(desenho, direcao, movimento):
    """O personagem parado que serve de modelo da roupa. Sem a mão que o escudo tapa: o modelo a desenharia por cima dele."""
    if not _mao_tapada(direcao, movimento):
        return desenho
    return manequim.no_quadrado(manequim.sem_as_maos(manequim.em_pe(desenho), direcao))


def poses_desenhadas(ficha, direcao, movimento):
    """O que desenhar em um movimento feito quadro a quadro: [(o guia do boneco 3D, o pedido)], na ordem das poses."""
    c, corpo = CFG["quadro_a_quadro"], personagens.CORPOS[ficha["corpo"]]
    este, guias, tapada = c["movimentos"][movimento["id"]], movimento["guias"], _mao_tapada(direcao, movimento)
    texto = _sem_relogio(ficha["texto"]) if tapada else ficha["texto"]
    sempre = {"tipo": corpo["tipo"], "texto": traduzir(texto), "vista": c["vista"][direcao], "estilo": personagens.copia(ficha)}
    prontas = []
    for n, p in enumerate(este["poses"], 1):
        outro_braco = este["com_escudo"].get(direcao, "") if guias.endswith("escudo") else p.get("outro_braco", "")
        relogio = este["com_relogio"] if guias.endswith("relogio") else ""
        maos = tapada or personagens.montar(este["maos"], tipo=corpo["tipo"], outro_braco=outro_braco, relogio=relogio)
        prontas.append((f"{guias}-{n}", personagens.montar(c["pedido"], faz=p["faz"], maos=maos, **sempre)))
    return prontas


def _sem_relogio(texto):
    return ",".join(parte for parte in texto.split(",") if not cita(parte, CFG["relogio"]))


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
