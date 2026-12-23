# 6. O que mudar na Pixelamia

Conclusões de 23/12/2026, com o que foi medido e o que ainda é hipótese.

## O que medimos

Comparamos nove sprites da Pixelamia de 64 px (herói, ferreiro e cavaleiro, de frente, de lado e de costas) com um herói de referência do mesmo tamanho, muito detalhado. É uma amostra pequena: mostra a direção, não uma média.

| Medida | Pixelamia | Referência |
| --- | --- | --- |
| Vizinhos com a mesma cor, de frente | 35 a 39% | 27% |
| Vizinhos com a mesma cor, de lado | 42 a 46% | 30% |
| Vizinhos com a mesma cor, de costas | 59 a 69% | 45% |
| Parte do rosto, de frente, em um tom só de pele | 53 a 66% | 38% |
| Cor mais comum do contorno | quase preto, até (4, 4, 4) | ameixa (13, 1, 24) |

O que isso diz:

- **Faltam meios-tons dentro de cada material.** De costas é pior: cabelo e capa ficam lisos.
- **Não é falta de cores na paleta.** A referência, reduzida a 40 e a 32 cores pelo nosso código, continuou quase igual (ver [Cores](2-cores.md)).
- **Não é sujeira.** A referência tem até mais pixels soltos que os nossos. Limpar pixels não nos aproxima dela.
- **O contorno escolhido se perdia no retoque.** `reduzir()` pinta a borda com a cor do estilo, mas `_retocar()` devolve o desenho com a borda que o modelo quis. Isso já foi corrigido em `suavizar_borda()`; a tabela é de antes da correção.

## Em ordem

| | Mudança | Onde | Placa? | Situação |
| --- | --- | --- | --- | --- |
| 1 | Contorno no tom de cada cor, **depois** do retoque | `suavizar_borda()` em `imagem/cores.py` | Não | Feito |
| 2 | Retocar só a cabeça, ampliada, e colar de volta | `servicos/geracao.py` e `imagem/grade.py` | Sim | Hipótese: hoje cada pixel de um sprite de 64 ocupa 13 na imagem grande; só a cabeça permitiria 16 ou mais |
| 3 | Pedir o tom do meio e o lugar da sombra, em vez de "mais contraste" | `retoque` em `ajustes/config.json` | Sim | Hipótese |
| 4 | Pedido próprio para as costas: mechas no cabelo, dobras na capa | `retoque.de_costas` | Sim | Hipótese |
| 5 | Entre as tentativas, ficar com a menos lisa | `servicos/geracao.py`, com a medida acima | Não para medir | Hipótese |
| 6 | Tempo por quadro no ataque | `personagens.movimentos` | Não | Regra conhecida, falta fazer |

### 1. Contorno depois do retoque

![Antes e depois do contorno com a cor do material](contorno.png)

- O traço escuro de fora vira um tom fundo da cor vizinha, menos escuro em cima e à esquerda.
- Os valores ficam em `cores.borda`, no `ajustes/config.json`.
- Vale para todos os estilos. Falta conferir o sombrio e o retrô, que pedem borda quase preta.

Isso melhora a borda. **Não cria detalhe**: para isso são os itens 2 a 4.

### 3 e 4. Textos para comparar

Trocar "richer shading and contrast" e "dark outline" por:

```
Smooth shading with three or four close tones in every material, no large flat areas.
Soft shadow under the hair fringe and under the chin, warm light on the cheek.
Outline in a dark shade of each material's own color, never pure black.
```

Para as costas:

```
Hair in separate locks with shadows between them and a band of grouped highlights.
Cloth with a few long soft folds from the shoulders down, three close tones.
```

Compare com a mesma semente e o mesmo sprite de entrada, uma mudança por vez.

## O que já não deu certo

- "Luz dramática" no retoque: escurece tudo.
- Sombra no rosto feita por conta: mancha o nariz.
- Sombra em volta de cada mancha lisa feita por conta: vira linha dentro da capa, o defeito dos degraus paralelos.
- Tom do meio automático nos cantos: quase não se nota em 64 px.
