# 1. Luz e forma

![A mesma bola com luz sem direção, com luz de cima à esquerda, e com a cor girando entre sombra e luz](luz-e-cor.png)

## Luz

- **Decida de onde vem a luz antes de tudo.** Ela define onde ficam a sombra, o brilho e as cores. O mais comum é vir de cima.
- **Sombreie a forma, não a borda.** Escurecer em volta e clarear no meio é o defeito chamado *travesseiro* (*pillow shading*): a peça parece uma almofada.
- **Use toda a escala**, do escuro ao claro. Pouco contraste é o erro mais comum de quem começa.
- **Uma parte faz sombra na outra.** A sombra do queixo no pescoço, da franja na testa e do braço no corpo separa as peças sem precisar de linha.
- **Superfície plana não leva degradê.** Telhado e parede ficam de um tom só; a virada para outra face é que muda de tom.

## Manchas e sujeira

- **Pense em manchas de pixels, não em pixels soltos.** Um pixel sozinho parece sujeira. As exceções são brilho, olho e detalhe pequeno e essencial.
- **Evite degraus paralelos** (*banding*): duas faixas com o mesmo recorte, uma encostada na outra, mostram a grade e engrossam a linha.
- **Junte os detalhes em ilhas** e deixe áreas calmas em volta. Detalhe espalhado por igual vira ruído.

## Contorno

- **Use um tom escuro da cor do próprio material.** O preto acinzenta as cores vizinhas.
- **Mais escuro na sombra, menos escuro na luz.** O contorno ainda precisa ser mais escuro que o desenho e que o fundo do jogo.
- **Por dentro, só onde faz falta.** Cabelo escuro sobre rosto claro já se separa sozinho. Cabeça e pescoço da mesma cor precisam de linha ou sombra.
- **Linha interna fina:** um só tom mais escuro que a área, ou interrompida, aparecendo só perto da sombra.

![Contorno preto e, ao lado, contorno com a cor de cada material](contorno.png)

## Bordas mais suaves

Há três jeitos de suavizar. Tente nesta ordem:

1. **Acertar o degrau.** Em uma curva, os trechos devem crescer ou diminuir aos poucos, como 1, 1, 2, 3. Um salto como 5, 2, 1, 2, 1 deixa um calombo.
2. **Colorir o contorno**, como na imagem acima.
3. **Tom do meio** (*anti-aliasing*), pouco e à mão:
   - só por dentro do desenho. Na borda de fora, ele aparece como um halo quando o fundo muda;
   - quanto mais longo o trecho da linha, mais longo o tom do meio;
   - com uma cor que já existe no sprite;
   - em sprite pequeno, costuma virar sujeira.

Borrar a borda ou usar transparência parcial não é suavizar: o sprite deixa de ser pixel art.

## Na Pixelamia

| Técnica | Onde |
| --- | --- |
| Direção da luz | `estilo` em `estilos/*.json`; para personagens, `personagens.trocas_no_estilo` em `ajustes/config.json` |
| Contraste e detalhe | `cores.intensidades`, em `ajustes/config.json` |
| Cor do contorno | `contorno` em `estilos/*.json`, `contornar()` e `suavizar_borda()` em `imagem/cores.py`, com os valores em `cores.borda` |
| Degrau e traço fino | `imagem/reduzir.py`: a grade se encaixa onde mistura menos cores |

O pedido de "luz dramática" já foi testado: escurece o personagem inteiro. Peça a sombra no lugar certo, como "sombra debaixo do queixo", em vez de mais contraste em tudo.

## Fontes

- [The Pixel Art Tutorial, Pixel Joint (cópia)](https://gwern.net/doc/www/pixeljoint.com/ddfba8b00ecdc232df4936b61575ca99d5aba345.html): manchas, degraus, travesseiro e contraste
- [Anti-Aliasing Fundamentals, Pixel Parmesan](https://pixelparmesan.com/anti-aliasing-fundamentals-for-pixel-artists)
- Lospec: [Pixel Art Outlines](https://lospec.com/articles/pixel-art-outlines/) e [Using Color](https://lospec.com/articles/pixel-art-outlines-part-2-using-color)
- Slynyrd: [Texture](https://www.slynyrd.com/blog/2018/2/15/pixelblog-2-texture) e [Light and Shadow](https://www.slynyrd.com/blog/2018/6/15/pixelblog-6-light-and-shadow)
- [Pixel art tutorial, Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm): forma, contorno e áreas de descanso
