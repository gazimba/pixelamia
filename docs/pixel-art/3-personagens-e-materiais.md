# 3. Personagens e materiais

## Corpo

- **Cabeça grande ajuda.** Em sprite pequeno, ela costuma ter de um terço a metade da altura, para o rosto caber. Proporção realista em tamanho pequeno vira boneco de palito.
- **Exagere o que define o personagem:** o cabelo, a capa, a ferramenta. Corte o que o olho não consegue ver.
- **Ninguém fica reto como um poste.** Incline a perna, desloque o quadril, dê um gesto à mão.
- **Primeiro o corpo, depois o equipamento.**

## Rosto

É para onde o olho vai primeiro.

- **Olhos na metade da altura da cabeça**, com cerca de um olho de distância entre eles.
- **Nariz:** de frente, quase não aparece. De lado, um pixel para fora.
- **Dentes e pupila** viram sujeira em sprite pequeno. O brilho do olho vale mais.
- **Sombra debaixo do queixo:** faz o rosto saltar do corpo.
- **Sombra debaixo da franja:** assenta o cabelo na cabeça.
- **Três tons de pele.** O do meio não deve tomar o rosto todo.

Para um rosto de 64 px, esta é a receita que sugerimos: tom médio na maior parte, sombra na testa sob a franja e na lateral longe da luz, luz na bochecha do lado da luz, olho com um pixel escuro, um colorido e um claro.

## Cabelo

1. Marque o sentido das mechas, saindo do alto da cabeça.
2. Preencha com uma cor só.
3. Ponha a sombra entre as mechas e atrás da orelha.
4. Faça o brilho em **grupos de riscos** que seguem as mechas, não fio por fio.

De costas, o cabelo é uma área grande. Sem mechas, vira um capacete liso.

## Materiais

O que diferencia um material do outro é, principalmente, o **brilho**.

| Material | Como fazer | O que escrever no pedido |
| --- | --- | --- |
| Tecido | Zonas claras e escuras formando dobras; quase sem brilho | `matte cloth, soft folds in three tones` |
| Couro | Parecido com o tecido, com brilho curto nas quinas | `worn leather, small warm highlights on the edges` |
| Aço | Do quase preto ao quase branco, com poucos tons no meio; sempre com um pouco de cor | `polished steel, sharp bright highlight next to a dark blue shadow` |
| Ouro e cobre | Brilho forte, sombra bem escura e avermelhada | `gold trim, bright yellow highlight, red-brown shadow` |
| Madeira | Riscos no sentido do veio, alguns nós; sem brilho | `wood grain lines, a few knots, matte` |
| Pedra | Faces grandes de tons diferentes, poucas rachaduras | `large flat facets, few cracks` |
| Vidro e cristal | Transparente, com um brilho grande e luz vindo de dentro | `translucent crystal, one large highlight, inner glow` |
| Pelo | Grupos de pontas na borda e na virada da luz, não em tudo | `fur in clustered tufts along the edges` |

Os textos em inglês são sugestões nossas e ainda não foram comparados na placa.

## Na Pixelamia

- `personagens.corpos` guarda a proporção e o texto do rosto de cada corpo.
- `personagens.pedidos.mais_detalhe` põe dobras e bolsos na roupa. Pedir detalhe demais já trocou a armadura de um personagem, então o pedido repete o que não pode mudar.
- `imagem/rosto.py` acha os olhos no desenho grande e desenha olhos e boca de propósito, no tamanho do sprite.
- Os corpos Proporcional, Esguio e Detalhado não usam o retoque: ele trocava rosto, barba e cor do cabelo.
- Pôr sombra na testa e no queixo por código **não funcionou** no nosso teste: criou manchas no nariz. Essa parte precisa vir do desenho.

## Fontes

- [Eight Ways to Improve Your Pixel Art Characters, Innkeep](https://www.moddb.com/games/innkeep/tutorials/eight-ways-to-improve-your-pixel-art-characters)
- Slynyrd: [Top Down Character Sprites](https://www.slynyrd.com/blog/2019/10/21/pixelblog-22-top-down-character-sprites), [Human Anatomy](https://www.slynyrd.com/blog/2019/5/21/pixelblog-17-human-anatomy) e [Anime Faces and Hair](https://www.slynyrd.com/blog/2020/7/28/pixelblog-29-anime-faces-and-hair)
- Through the Magnifying Glass: [parte 2](https://www.moddb.com/games/wyv-and-keep-temple-of-the-lost-idol/tutorials/through-the-magnifying-glass-part-two) e [parte 3](https://www.moddb.com/tutorials/through-the-magnifying-glass-part-three)
- [Textures and Dithering, OpenGameArt](https://opengameart.org/content/chapter-7-textures-and-dithering): madeira, metal, vidro e pelo
