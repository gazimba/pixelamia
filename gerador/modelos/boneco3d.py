"""Personagens desenhados por cima do boneco 3D: ficam de mãos livres, e a arma do texto só aparece nos golpes.

O modelo de imagem segura mal uma arma de frente e de costas, mas acerta o corpo solto nas três vistas. Por isso o personagem é
guardado sem nada nas mãos, e as poses com alguma coisa (golpes, apontar o relógio) são desenhadas na hora do movimento.
"""
from ..configuracao import BONECO_3D
from ..imagem import guias
from ..textos.dicionario import cita, traduzir
from . import personagens

CFG = BONECO_3D
LIVRE = "livre"
PALAVRAS = [p for a in CFG["armas"] for p in a["palavras"]]


def serve_para(corpo):
    return personagens.CORPOS[corpo].get("boneco_3d", False)


def para_desenhar(ficha):
    """A ficha sem as armas no texto, se ele for de mãos livres."""
    return personagens.de_maos_vazias(ficha, PALAVRAS) if ficha.get("maos_livres") else ficha


def usa(ficha):
    """Se as direções saem do boneco 3D. Ele não tem capa: quem usa uma segue pelo boneco que a veste."""
    return ficha.get("maos_livres", False) and not personagens.mostra_capa(ficha, "cima")


def guia(direcao, nome=LIVRE):
    return guias.abrir(nome, direcao)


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
    return {"guia": arma["guia"], "faz": dict.fromkeys(personagens.DESENHADAS, CFG["faz_arma"]), "no_fim": False} if arma else None


def _pedido(qual, ficha, **partes):
    return personagens.montar(CFG["pedidos"][qual], **partes, tipo=personagens.CORPOS[ficha["corpo"]]["tipo"],
                              copia=personagens.copia(ficha), texto=traduzir(ficha["texto"]))


def pedido_de_vestir(ficha, direcao):
    return _pedido("vestir", ficha, vista=f"{personagens.vista_de(ficha, direcao)}; {CFG['maos_livres']}")


def pedido_da_pose(ficha, direcao, pose_):
    vista = personagens.DIRECOES[direcao]["desenho"]
    return _pedido("com", ficha, vista=vista, faz=pose_["faz"][direcao])
