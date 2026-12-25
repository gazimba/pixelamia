# 5. Estilos

Um estilo é a soma de cinco escolhas: **tamanho, número de cores, contorno, sombra e textura**. Mude uma e o estilo muda. O que dá identidade a um jogo é usar as mesmas escolhas em tudo.

| Estilo | Tamanho | Cores por sprite | Contorno | Sombra | Já existe? |
| --- | --- | --- | --- | --- | --- |
| Portátil antigo | 16 px | 4, da mesma família | Escuro | 1 tom | Não |
| Retrô 8 bits | 16 a 32 px | 4 a 8 | Preto ou nenhum | 1 tom, chapada | Sim |
| RPG 16 bits | 32 a 64 px | 16 a 40 | Escuro com cor | 3 a 4 tons | Sim |
| Fofo | 32 a 48 px | 16 a 24 | Colorido e quente | 2 tons, suave | Sim |
| Sombrio | 48 a 96 px | 24 a 32 | Quase preto | Fria, com pouca luz | Sim |
| Moderno detalhado | 64 a 128 px | 40 a 64 | Só em parte | 4 a 5 tons, luz de recorte | Não |
| Sem contorno | 32 a 64 px | 16 a 32 | Nenhum | Formas separadas pela claridade | Não |
| Uma cor só (1 bit) | 16 a 32 px | 2 | Pela inversão de claro e escuro | Pontilhada | Não |

Os números são pontos de partida nossos, não limites oficiais.

## Pontilhado

O pontilhado (*dithering*) mistura duas cores em xadrez para parecer uma terceira. Use pouco, para terminar a borda de uma sombra. Em sprite pequeno ou animado ele treme. Combina com 1 bit, portátil antigo e cenário grande.

## Escrever um estilo novo

O texto do arquivo em `estilos/` deve responder às cinco escolhas:

```
[época ou gênero] pixel art game prop, [formas], [N tones per material],
[como são as cores], [contorno], [direção da luz]
```

- Escreva o que **quer ver**, com nomes de coisas visíveis. "Bonito" e "detalhado" dizem pouco.
- Diga a cor da sombra e a da luz.
- Não use nome de jogo, estúdio ou artista.
- Teste com três pedidos bem diferentes: um personagem, um objeto de metal e uma planta. Se um deles sair em outro estilo, o texto ainda está vago.
- `cores` até 16 desliga o retoque (`retoque.cores_minimas` é 17).

## Fontes

- [Developing Style, Slynyrd](https://www.slynyrd.com/blog/2018/7/14/pixelblog-7-developing-style)
- [Pixel art, Wikipedia](https://en.wikipedia.org/wiki/Pixel_art): paletas dos aparelhos antigos
- [Textures and Dithering, OpenGameArt](https://opengameart.org/content/chapter-7-textures-and-dithering)
