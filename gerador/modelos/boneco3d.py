"""Personagens desenhados por cima do boneco 3D: ficam de mãos livres, e a arma do texto só aparece nos golpes.

O modelo de imagem segura mal uma arma de frente e de costas, mas acerta o corpo solto nas três vistas. Por isso o personagem é
guardado sem nada nas mãos, e as poses com alguma coisa (golpes, apontar o relógio) são desenhadas na hora do movimento.
"""
from ..configuracao import BONECO_3D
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


def ajustar(ficha, movimento):
    """O movimento com o jeito próprio da arma, quando ela tem um."""
    arma = _arma(ficha, movimento["id"])
    return movimento | ({"texto": arma["ataque"], "por_vista": {}} if arma and "ataque" in arma else {})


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


def com_relogio(ficha):
    return cita(ficha["texto"], CFG["relogio"]["palavras"])


def modelo_faz_o_relogio(ficha, direcao):
    """Se o relógio dele, visto desta direção, sai do modelo. Nas outras ele é uma peça pronta, posta depois no pulso certo."""
    return com_relogio(ficha) and direcao in CFG["relogio"]["com"]


def _atras(texto):
    """O que se vê deste personagem por trás: de cada assunto, o primeiro caso que serve para o texto dele."""
    casos = (next((c for c in assunto["casos"] if "palavras" not in c or cita(texto, c["palavras"])), None) for assunto in CFG["atras"])
    return ", ".join(c["texto"] for c in casos if c)


def pedido_em_pe(ficha, direcao, imagem_2=None):
    """O que dizer com o boneco em pé. `imagem_2`: o que ela mostra na primeira vista, "quem" ele é ou "como" desenhar.

    Sem dizer o que há atrás, o modelo desenha zíper e fivela nas costas.
    """
    relogio, aceso = CFG["relogio"], modelo_faz_o_relogio(ficha, direcao)
    ficha = ficha if aceso else personagens.de_maos_vazias(ficha, relogio["palavras"])
    return _pedido("em_pe", ficha, direcao, imagem_2=CFG["imagem_2"].get(imagem_2, ""), atras=_atras(traduzir(ficha["texto"])),
                   relogio=relogio["com"][direcao] if aceso else relogio["sem"])


def pedido_da_pose(ficha, direcao, pose_):
    return _pedido("com", ficha, direcao, faz=pose_["faz"][direcao], atras=_atras(traduzir(ficha["texto"])))
