# 4. Movimento e efeitos

## Ataque

Um golpe tem quatro partes. Poucos quadros e rápidos respondem melhor ao jogador.

1. **Preparo:** o corpo recua. Mais tempo aqui dá mais peso, mas atrasa a resposta.
2. **Golpe:** o maior salto do movimento, com o rastro da arma.
3. **Fim do golpe:** braço esticado, parado um pouco mais que os outros quadros. Sem rastro.
4. **Volta** à pose inicial.

Tempos usados pelo Slynyrd em ataques de 6 quadros, em milissegundos:

| Arma | Quadros | Total |
| --- | --- | --- |
| Espada | 100, 50, 50, 50, 100, 50 | 400 |
| Lança | 200, 50, 50, 50, 150, 50 | 550 |
| Martelo | 250, 50, 50, 50, 300, 100 | 800 |

O segredo é o **tempo desigual**. Com todos os quadros iguais, o golpe perde força.

**Rastro da espada:** uma lua crescente larga na frente e fina no fim, que segue o arco do braço e dura 1 ou 2 quadros. Pixel solto estraga a fluidez.

## Outros movimentos de RPG

As contagens são propostas nossas para começar, não regra de uma fonte.

| Movimento | Quadros | Cuidado |
| --- | --- | --- |
| Rolar | 6 a 8 | O corpo vira uma bola compacta no meio; pés no chão no primeiro e no último |
| Lançar magia | 6 a 8 | Preparo longo com a luz crescendo na mão; soltar em 1 quadro |
| Levar dano | 2 a 3 | Recuo rápido, um quadro todo claro |
| Cair | 6 a 8 | O último quadro fica parado e não volta |
| Atirar | 4 a 6 | Preparo parado, tranco de 1 ou 2 pixels para trás |

## Efeitos

Faça o efeito em uma **folha separada** do personagem. Assim a mesma bola de fogo serve para todos, e trocar a cor cria outro elemento.

- **Contorno:** luz, fogo e plasma não levam contorno escuro. Se tiver, é da própria cor.
- **Do centro para fora:** quase branco, cor viva, cor escura.
- **Comece rápido e desacelere.**
- **Desfaça em pedaços**, cada vez menores, em vez de deixar transparente.

**Explosão:** clarão branco, círculos que crescem rápido e viram anéis, bolas de fogo do amarelo ao vermelho, fumaça cinza que sobe devagar. O escuro vai comendo as bolas por dentro.

**Magia lançada**, em três folhas: *preparo* na mão, *voo* em ciclo curto e *impacto*.

| Elemento | Forma | Cores, do centro para fora |
| --- | --- | --- |
| Fogo | Línguas para cima, pontas que se soltam | branco, amarelo, laranja, vermelho |
| Água | Gotas e arcos redondos | branco, azul-claro, azul |
| Planta | Folhas girando, cipós | amarelo-claro, verde, petróleo |
| Terra | Pedras com faces retas, poeira | creme, ocre, marrom |
| Vento | Espirais finas, poucas linhas | branco, verde-água claro |
| Raio | Linha quebrada que muda a cada quadro | branco, amarelo, roxo |

A tabela é uma proposta nossa.

**Vento em tecido:** no exemplo do Slynyrd, os pontos da onda ficam a 12 px um do outro e andam 2 px por quadro, em um ciclo de 6 quadros. A onda nasce pequena e cresce até a ponta.

## Na Pixelamia

- `ritmo`, em `personagens.movimentos` (`ajustes/config.json`), multiplica o tempo de cada quadro. "Atacar" e "Conjurar" já usam.
- "Rolar" junta vídeo e desenho: o vídeo dá o abaixar e o levantar, e o meio do giro são três desenhos próprios (mergulho, bola e pés para cima), pedidos em `poses` (`ajustes/config.json`). Virar ou achatar o mesmo desenho por código ficou estranho. Bichos ainda usam o giro por código (`cambalhota`, em `imagem/ciclo.py`).
- Magias têm folha e tela próprias. Fases, cores e tempos ficam em `ajustes/magias.json`; o fundo preto é separado pela claridade, em `imagem/brilho.py`.
- Faísca, começo e fim da magia saem por código. O modelo desenha o voo, o estouro e a fumaça.

## Fontes

- Slynyrd: [Melee Attacks](https://www.slynyrd.com/blog/2018/9/8/pixelblog-9-melee-attacks), [Top Down Character Attack Animation](https://www.slynyrd.com/blog/2025/5/23/pixelblog-56-top-down-character-attack-animation), [Shmup Design](https://www.slynyrd.com/blog/2020/12/14/pixelblog-31-shmup-sprite-design) (explosões) e [Wind Effects](https://www.slynyrd.com/blog/2021/7/16/pixelblog-33-wind-effects)
- [Slash Shape Fundamentals, Jason Tomlee](https://jasontomlee.itch.io/slashfx/devlog/629732/tutorial-2-slash-shape-fundamentals)
