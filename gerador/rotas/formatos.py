"""O que a tela pode mandar em cada pedido, com os limites de cada campo."""
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from ..configuracao import CONFIG

COR = r"^#[0-9a-fA-F]{6}$"
Descricao = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=600)]
DescricaoCurta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
Quantas = Annotated[int, Field(ge=1, le=CONFIG["tentativas_max"])]
Px = Annotated[int, Field(ge=8, le=256)]
Fracao = Annotated[float, Field(ge=0, le=1)]
Raio = Annotated[float, Field(gt=0, le=0.5)]
Imagem = Annotated[str | None, Field(max_length=30_000_000)]


class NovoProjeto(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    estilo: str


class Toque(BaseModel):
    nome: str = Field(min_length=1, max_length=40)
    texto: str = Field(min_length=1, max_length=200)


class Ajustes(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=60)
    estilo: str | None = Field(None, min_length=2, max_length=1500)
    angulo: str | None = None
    contorno: str | None = Field(None, pattern=r"^(#[0-9a-fA-F]{6})?$")
    cores: int | None = Field(None, ge=4, le=128)
    fundo: str | None = Field(None, pattern=COR)
    toques: list[Toque] | None = Field(None, max_length=40)


class _Desenho(BaseModel):
    """O que objetos e personagens têm em comum."""
    texto: Descricao
    quantas: Quantas
    temas: list[str] = []
    estilos: list[str] = Field([], max_length=20)
    imagem: Imagem = None
    intensidade: str | None = None


class NovoObjeto(_Desenho):
    px: Px
    molde: str = "livre"
    toques: list[int] = []


class NovoPersonagem(_Desenho):
    px: int = Field(ge=16, le=192)
    corpo: str
    vistas: dict[str, Imagem] = Field({}, max_length=4)
    como: Imagem = None


class Linha(BaseModel):
    """Vários personagens parecidos com um que já existe."""
    textos: list[DescricaoCurta] = Field(min_length=1, max_length=20)
    comum: Annotated[str, StringConstraints(strip_whitespace=True, max_length=290)] = ""
    quantas: Quantas = 1


class Mudanca(BaseModel):
    texto: Descricao
    quantas: Quantas


class Aparencia(BaseModel):
    px: Px
    intensidade: str | None = None


class Cores(BaseModel):
    intensidade: str


class Nome(BaseModel):
    nome: str = Field(min_length=1, max_length=60)


class Enviada(BaseModel):
    imagem: Imagem = None


class Animacao(BaseModel):
    efeito: str
    velocidade: str
    forca: str
    halo: bool = True
    pontos: list[tuple[int, int]] = Field([], max_length=60)


class Direcoes(BaseModel):
    direcoes: list[str] = Field(min_length=1, max_length=8)


class Correcao(BaseModel):
    """A parte pintada, em círculos (x, y, raio) com o lado da tela valendo 1, e o que deve aparecer nela."""
    direcao: str
    marca: list[tuple[Fracao, Fracao, Raio]] = Field(min_length=1, max_length=3000)
    texto: DescricaoCurta


class NovaMagia(BaseModel):
    texto: Descricao
    quantas: Quantas
    tipo: str
    px: Px


class Fases(BaseModel):
    fases: list[str] = Field(min_length=1, max_length=8)


class DesenhosDeMagia(BaseModel):
    desenhos: list[str] = Field(min_length=1, max_length=8)


class Rastro(BaseModel):
    movimento: str
    ligado: bool


class Movimento(Direcoes):
    movimento: str
    texto: str | None = Field(None, min_length=2, max_length=300)


class NomeDePasta(BaseModel):
    nome: str = Field(min_length=1, max_length=40)


class TrocaDeNome(NomeDePasta):
    novo: str = Field(min_length=1, max_length=40)


class Item(BaseModel):
    tipo: str
    id: str


class _Itens(BaseModel):
    """Os itens marcados na biblioteca ou em Montar cena."""
    itens: list[Item] = Field(min_length=1, max_length=500)

    def pares(self):
        return list(dict.fromkeys((i.tipo, i.id) for i in self.itens))


class MudancaDePasta(_Itens):
    pasta: str | None = Field(None, max_length=40)


class Favoritos(_Itens):
    ligado: bool


class Copia(_Itens):
    destino: str


class NovasCenas(_Itens):
    itens: list[Item] = Field([], max_length=500)


class Colocacao(_Itens):
    cenas: list[str] = Field(min_length=1, max_length=500)


class Peca(BaseModel):
    imagem: str
    nome: str = Field(max_length=600)
    x: int = Field(ge=-10_000, le=10_000)
    y: int = Field(ge=-10_000, le=10_000)
    espelhada: bool = False


class Pecas(BaseModel):
    pecas: list[Peca] = Field(max_length=500)


DeZeroAUm = Annotated[float, Field(ge=0, le=1)]


class NovaPeca(BaseModel):
    objeto: str
    parte: str


class AjusteDePeca(BaseModel):
    px: Px | None = None
    pega: tuple[DeZeroAUm, DeZeroAUm] | None = None
    giro: int | None = Field(None, ge=-360, le=360)


class Vestir(BaseModel):
    personagens: list[str] = Field(min_length=1, max_length=500)
    peca: str
    ligada: bool


class Roupa(BaseModel):
    personagens: list[str] = Field(min_length=1, max_length=50)
    texto: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    pecas: list[str] = Field([], max_length=5)


class Ponto(BaseModel):
    vista: str
    ponto: str
    lugar: tuple[int, int] | None = None
