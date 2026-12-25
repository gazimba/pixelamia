# 2. Cores

Toda cor tem três medidas: **matiz** (qual cor é), **saturação** (viva ou apagada) e **claridade**. Em pixel art, a claridade manda: acerte primeiro o claro e o escuro.

## Degraus de cor

Um degrau (*ramp*) é a fila de tons de um material, do escuro ao claro.

- **Gire a matiz junto com a claridade.** A sombra anda para o azul ou roxo e a luz anda para o amarelo. Só somar preto e branco deixa a cor morta. O terceiro exemplo da [imagem da página 1](1-luz-e-forma.md) mostra a diferença.
- **Quanto girar:** a paleta de estudo do Slynyrd usa 9 tons e 20° entre eles, o que o autor considera o máximo. Em degraus curtos, de 3 a 5 tons, comece com menos.
- **Saturação mais alta no meio** e mais baixa nas pontas. Muito viva e muito clara ao mesmo tempo cansa a vista.
- **Ordene pela claridade.** Uma sombra mais clara que a luz quebra a forma, mesmo com a cor certa.
- **Divida tons entre materiais.** Os mais escuros e os mais claros podem ser os mesmos em todo o sprite. Isso gasta menos cores e une o desenho.

## Quantas cores

- Os consoles de 16 bits trabalhavam em geral com paletas de 16 cores, com uma reservada para o transparente.
- Menos cores dão unidade. Cor demais atrapalha mais do que ajuda.
- **Medido por nós:** reduzimos um sprite de referência de 64 px, muito detalhado, de 81 para 40 e depois 32 cores (somando as quatro direções), com o próprio código da Pixelamia. Quase nada se perdeu. Em 24, os meios-tons começaram a sumir. Por isso, 40 cores bastam no estilo RPG 16 bits; aumentar esse número não cria detalhe.

## Harmonia

- **Uma cor principal, uma de apoio e uma de destaque.** O destaque é pequeno e vivo: cachecol, joia, luz mágica.
- **Áreas grandes mais apagadas, detalhes pequenos mais vivos.**
- **Quente contra frio:** luz quente com sombra fria, ou o contrário. A diferença pode ser pequena.
- **Cores vizinhas** (verde, azul-petróleo, azul) dão calma. **Cores opostas** (azul e laranja) dão destaque; use uma muito mais que a outra.
- **O fundo muda a cor.** Confira o sprite sobre a grama ou o chão do jogo, não sobre branco.

## Pontos de partida

São sugestões nossas, para pedir em inglês no texto do estilo.

| Material | Sombra | Meio | Luz |
| --- | --- | --- | --- |
| Pele clara | roxo-avermelhado | laranja-claro | amarelo-claro |
| Pele escura | vinho | marrom-avermelhado | laranja |
| Folha | azul-petróleo | verde | verde-amarelado |
| Couro | vinho | marrom | laranja-queimado |
| Aço | azul-escuro | azul-acinzentado | branco-azulado |
| Ouro | marrom-avermelhado | laranja | amarelo-claro |
| Tecido branco | lilás-acinzentado | creme | branco |

O cinza puro quase nunca aparece: até o aço leva um pouco de cor.

## Na Pixelamia

- As contas já são feitas em **OKLab**, em que distância igual parece diferença igual para o olho.
- `cores` em `estilos/*.json` é o limite por personagem, somando todas as direções.
- `cores.intensidades` vai do opaco ao bem colorido.
- `abrir_escuros()`, em `imagem/cores.py`, puxa o escuro sem cor para o tom do contorno.
- Para girar a matiz, peça no texto do estilo: `shadows shift to cool purple, highlights shift to warm yellow`. Em personagens, `trocas_no_estilo` já pede sombra mais fria.

## Fontes

- [Color Palettes, Slynyrd](https://www.slynyrd.com/blog/2018/1/10/pixelblog-1-color-palettes)
- [Some insights about pixel art color ramps, OpenGameArt](https://lpc.opengameart.org/node/20643)
- [How to start making pixel art 6, Pixel Grimoire](https://medium.com/pixel-grimoire/how-to-start-making-pixel-art-6-a74f562a4056)
- [Pixel art tutorial, Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm): cores da pele
- [Optimizing 16-Bit Pixel Art, Mega Cat Studios](https://megacatstudios.com/blogs/retro-development/optimizing-16-bit-pixel-art-for-classic-consoles)
