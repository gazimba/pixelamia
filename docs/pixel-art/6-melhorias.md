# 6. O que mudar na Pixelamia

O que foi medido em 23/12/2026, o que já mudou e o que falta.

## O que medimos

Estes números são de antes das mudanças da tabela seguinte. Vale medir de novo.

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

## O que aconteceu com cada ideia

Situação em 24/12/2026.

| Ideia | Resultado |
| --- | --- |
| Contorno no tom de cada cor, depois do retoque | Feito em `suavizar_borda()`, com os valores em `cores.borda` |
| Retocar só a cabeça, ampliada | Testado e retirado: os olhos ficavam claros, mas a pessoa mudava |
| Desenhar olhos e boca por código, no tamanho do sprite | Feito em `imagem/rosto.py` |
| Pedir tons do meio no retoque | Testado: não ficou melhor que o pedido de hoje |
| Reduzir direto do desenho grande, sem retoque | Feito nos humanos: o retoque estragava rosto e roupa |
| Sprite maior, para caber mais detalhe | Feito: corpo Detalhado, de 104 px |
| Dobras na capa de costas | Feito, com o caimento já no boneco (`imagem/capa.py`) |
| Tempo por quadro no ataque | Feito, em `ritmo` |
| Entre as tentativas, ficar com a menos lisa | Falta testar |
| Contorno nos estilos sombrio e retrô, que pedem borda quase preta | Falta conferir |

![Antes e depois do contorno com a cor do material](contorno.png)

O contorno melhora a borda, mas **não cria detalhe**. O detalhe veio de um desenho grande melhor e de mais pixels no sprite.

## O que já não deu certo

- "Luz dramática" no retoque: escurece tudo.
- Sombra no rosto feita por código: mancha o nariz.
- Sombra em volta de cada mancha lisa feita por código: vira linha dentro da capa, o defeito dos degraus paralelos.
- Tom do meio automático nos cantos: quase não se nota em 64 px.
- Arma, escudo e chapéu encaixados por cima de um personagem pronto: servem para provar, mas não parecem segurados. A pessoa precisa ser desenhada já com eles.
- Trocar a roupa editando cada direção em separado: de costas saem o peitoral e a fivela da frente. As outras direções têm que nascer da frente nova.
- Mostrar a frente com a arma ao pedir as costas: o modelo repete a mão da frente, com os dedos à vista. De costas a ordem é outra: primeiro o braço e o punho, depois a arma, que passa por trás.
