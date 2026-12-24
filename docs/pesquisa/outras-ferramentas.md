# O que outras ferramentas de pixel art fazem, e o que serve para a Pixelamia

Pesquisa de 23/12/2026. Lemos sites, documentação, termos de uso, artigos e código aberto. **Não usamos as ferramentas pagas nem geramos imagens nelas**, então aqui não há nota de qualidade nossa sobre elas. Funções e preços mudam: confira a fonte antes de decidir algo.

Como ler as marcas:

- **[Documentado]**: está escrito pelo autor da ferramenta, na página, nos termos ou no código. Não quer dizer que testamos.
- **[Medido aqui]**: conferimos no código da Pixelamia, sem placa de vídeo.
- **[Relato]**: alguém de fora observou ou testou. Pode estar errado.
- **[Suposição]**: conclusão nossa. Precisa de teste.

## Resumo

1. Ninguém conta como o PixelLab desenha. Copiar "o segredo" não é possível, mas projetos abertos que usam **os mesmos modelos que nós** publicaram o que funcionou.
2. Três testes têm boa chance de melhorar os personagens: acertar o tamanho da célula no retoque, experimentar o xpixel-flux2 na redução e tirar o acelerador do começo do vídeo nos ataques.
3. Magia não funciona hoje do jeito que o vídeo é lido: a Pixelamia apaga o que se afasta do corpo e troca as cores do efeito. O caminho é fazer o efeito **separado** do personagem.
4. Gerar um grupo de personagens parecidos cabe no que já temos, porque o modelo aceita até quatro imagens de referência.

## Atualização de 24/12/2026

O texto abaixo retrata a versão `a69f0da`. De lá para cá:

- **O teste 1 não ajudou.** No teste do dia 23/12, o retoque com 16 px por pixel puxou a pele para o amarelo e perdeu para o retoque antigo com a claridade corrigida. Depois, os corpos Proporcional e Esguio ficaram melhores sem retoque nenhum.
- **Magias, ritmo por quadro e rolamento já existem** no programa. O rolamento de lado é girado por código.
- **As quatro opções de grupo** (mesma turma, outro gênero, um por tema e outra versão) foram aprovadas como ponto de partida. Ainda não foram construídas.
- **Os testes 2 e 3** (xpixel-flux2 e começo do vídeo sem acelerador) seguem como ideias. Não temos registro de que tenham sido feitos.

## PixelLab

### O que ele oferece [Documentado]

| Função | Como funciona para quem usa |
| --- | --- |
| Personagem em 4 ou 8 direções | Por texto, por imagem ou copiando o estilo de outro personagem pronto. Proporções prontas (chibi, cartoon, estilizado, realista, heroico) |
| Várias imagens no mesmo estilo | Envia imagens de referência e recebe um lote: até 16 de 64 px ou 64 de 32 px por vez |
| Estado do personagem | O mesmo personagem com uma mudança ("de armadura vermelha", "sentado", "pose de luta"), aplicada em todas as direções |
| Trocar a roupa de uma animação | Uma imagem da roupa e de 2 a 15 quadros prontos |
| Equipamento em camadas (experimental) | Peças separadas por direção e quadro: cabeça, cabelo, tronco, pés, costas e outras |
| Animar por texto | De 4 a 16 quadros. O primeiro é sempre o desenho original |
| Animar por esqueleto | Pontos do corpo por quadro, com modelos prontos. Dá para congelar alguns quadros e refazer outros |
| Pose de começo e de fim | Uma imagem marca de onde o movimento sai e outra para onde vai, uma direção por vez |
| Corrigir um pedaço | Pinta a área e só ela é refeita |
| Paleta travada | Todos os quadros usam só as cores escolhidas |

### Ataques, rolamentos e magias

- **[Documentado]** Há golpes prontos, como soco, chute e combinação de dois socos. Para magia existe `fireball`, e a documentação diz que não há movimento pronto de dano, arrancada nem conjuração: sugere `taking-punch`, `running-slide` e `fireball` no lugar.
- **[Relato]** Uma lista tirada do site em 2026 mostra dezenas de movimentos para humanos (chutes, socos, cambalhotas, queda, arremesso) e conjuntos próprios para urso, gato, cachorro, cavalo e leão. **Rolamento não aparece.**
- **[Documentado]** O pedido de movimento deve descrever só o movimento, sem lugar nem objeto. Dá para escrever um pedido por direção.

### Como funciona por dentro

- **[Documentado]** Roda em placas na nuvem. Há uma opção em que esqueletos guiam os quadros. A empresa diz que não treina com o que os usuários enviam ou geram.
- **Não encontramos** qual é o modelo de base, com que imagens foi treinado nem como a imagem é encaixada na grade.
- **[Suposição]** Um dos modelos se chama "pixflux" e a página dele tem "flux" no endereço. Isso sugere parentesco com o FLUX, mas não prova.
- **[Suposição]** A vantagem em detalhe viria de um modelo treinado só com pixel art. A Pixelamia usa um modelo geral e encaixa o desenho na grade depois.

### Limite que vale para nós

Os termos deixam usar as imagens em jogos, mas **proíbem treinar outros modelos com elas** sem permissão. Podemos comparar lado a lado. Não podemos colocar imagens do PixelLab em um conjunto de treino.

## Outras ferramentas

| Ferramenta | O que chama atenção [Documentado] |
| --- | --- |
| Retro Diffusion | Movimentos prontos: andar, parado, pular, agachar, atacar e destruir, além de um livre. **Efeitos (fogo, explosão, magia) são um tipo separado.** Até 9 imagens de referência e estilos próprios salvos. O fundador conta que parte do FLUX, com imagens escolhidas a dedo e uma redução própria que separa as cores por grupos |
| Ludo.ai | 641 movimentos em 34 categorias, uma delas de magia. Copia o movimento de um vídeo. Aceita até três poses: começo, meio e fim |
| God Mode AI | Andar, correr, pular, dano, morte, defesa e ataque. Uma versão antiga e aberta treinou um modelo para cada golpe |
| SpriteCook | Escolhe a perspectiva antes de tudo. Uma etapa de revisão muda armadura, arma ou proporção antes de animar. Aceita uma pose de partida, recomendada para magia |
| SpriteLab | Animação por texto ou por pose de começo e de fim |
| Gerador LPC | Sem IA: junta corpo, cabelo, roupa e arma em camadas já desenhadas. Boa referência de combinação de peças, mas a arte exige crédito e parte dela obriga a manter a mesma licença |

Em nenhuma delas achamos um rolamento pronto documentado.

## Projetos abertos que usam os mesmos modelos

São a parte mais útil, porque o código e as medições estão à vista.

### xpixel-flux2: redução feita pelo próprio FLUX.2 Klein 4B

- **[Documentado]** É um complemento de 92 MB que transforma qualquer imagem em pixel art de verdade, sobre o modelo que já usamos. Foi treinado com 9.639 sprites de licença aberta, de 9 a 160 px. O autor relata bons resultados entre 32 e 64 px, fundo transparente e controle do contorno.
- **[Documentado]** A lição principal: o modelo enxerga a imagem em blocos de 16 px, feitos de células de 8. Cada pixel do sprite deve ocupar **exatamente 8 ou 16 px** da imagem grande. Fora disso, os detalhes pequenos se misturam.
- **[Documentado]** Pico de 10,1 GB em uma RTX 3090, sem carregar o leitor de texto.
- **Licença:** código Apache 2.0, pesos CC BY-SA 4.0. Permite uso comercial, com crédito, e versões modificadas dos pesos seguem a mesma licença. Se entrar, fica como download separado, listado em `CREDITOS.md`.

### pixel-video-sprites: Wan 2.2 para golpes e transformações

- **[Documentado]** Tentaram 42 caminhos com modelos de imagem antes do vídeo. Quadro a quadro ficava bonito, mas o movimento não. É a mesma conclusão a que chegamos.
- **[Documentado]** O acelerador lightx2v na primeira metade do vídeo **segura o movimento**. Eles o deixam só na segunda metade, com `cfg` 3,5 e 8 passos.
- **[Documentado]** Frases como "mantenha o tamanho e as proporções" também seguram ações grandes. Em explosões, tiram a frase e dão mais margem.
- **[Relato]** Outros usuários reclamam do mesmo acelerador, e um guia registra que o próprio autor dele admite vídeos mais lentos que os do modelo original.
- **Licença:** código MIT. O segundo passo deles usa Krea 2 e MiniMax H3, com licenças próprias. Não servem para nós sem uma análise à parte.

### Pixel Studio: como limpar o vídeo

- **[Documentado]** Mediram quanto do primeiro quadro volta certo conforme o tamanho da célula: 75% com 4 px, 93% com 6, 98,7% com 8 e 99,7% com 10. A medição é em outro modelo de vídeo, o MiniMax H3.
- **[Documentado]** Descrevem a ação em ordem: preparação, golpe e recuperação. Não descrevem o personagem, porque o primeiro quadro já o mostra.
- **[Documentado]** Uma cor muito longe das cores do sprite é tratada como efeito e mantida, com no máximo quatro cores novas por vídeo.
- **Licença:** código MIT.

### Spiffy Asset Studio: ações por poses e efeitos à parte

- **[Documentado]** Cada ação é uma lista de 4 a 6 poses. Exemplo de magia: concentrar, juntar energia entre as mãos, soltar para a frente, relaxar.
- **[Documentado]** Dá para refazer um quadro só, mantendo os vizinhos.
- **[Documentado]** Os efeitos têm tipos próprios (explosão, corte, aura, projétil, fumaça) e podem ser feitos só com código, sem placa de vídeo.
- **Licença:** código MIT.

### PAPify: manter a grade enquanto desenha

- **[Documentado]** Artigo de 2026. Durante o desenho, a imagem é encaixada várias vezes na grade e na paleta, sem treinar nada. Usou Stable Diffusion 3.5 e SDXL, cerca de 40 s por imagem.
- **[Suposição]** A ideia poderia servir ao Klein, mas ele desenha em 4 a 8 passos e sobra pouco espaço para corrigir no meio. Não achamos código publicado. Fica para depois dos testes mais simples.

## O que conferimos na Pixelamia

**[Medido aqui]**, na versão `a69f0da`:

| Tamanho do personagem | Célula no retoque | Célula no vídeo | Margem de cada lado no vídeo |
| --- | --- | --- | --- |
| 32 px | 23 px | 16 px | 4 px |
| 48 px | 17 px | 10 px | 8 px |
| 64 px | 13 px | 8 px | 8 px |
| 96 px | 9 px | 5 px | 16 px |

- **O retoque nunca usa célula de 8 ou 16.** Pela lição do xpixel-flux2, isso pode estar borrando olhos e detalhes.
- **O vídeo de 96 px usa célula de 5.** Pela medição do Pixel Studio, é pouco.
- **O acelerador está ligado nas duas metades do vídeo**, com `cfg` 1 e 4 passos.
- **Magia se perde na leitura do vídeo.** Em um teste com um boneco marrom e duas bolas azuis, `para_pixels` apagou a bola longe do corpo e pintou a de perto de marrom.
- **Todos os quadros de um movimento têm a mesma duração.** Em um golpe desenhado à mão, a duração muda: um tutorial de Raymond Schlitter usa seis quadros de 100, 50, 50, 50, 100 e 50 ms para a espada.

## O que vale acrescentar

### Agora: melhorar os personagens

Cada item é um teste, não uma promessa. Todos usam a placa de vídeo.

| Ordem | Teste | Por que | Como saber se deu certo |
| --- | --- | --- | --- |
| 1 | Retoque com célula de 16 px, ou de 8 em uma imagem menor | É a mudança mais barata: só ajustes e a conta da grade | Mesmos personagens e sementes, antes e depois. Olhos, fivelas e contorno mais nítidos, e menos retoques recusados |
| 2 | xpixel-flux2 no lugar da nossa redução | Aprendeu com sprites reais a decidir o que manter | Comparar com a redução atual em frente, lado e costas. Precisa manter as cores e a roupa |
| 3 | Primeira metade do vídeo sem acelerador, só em ataque e pulo | Golpes mais amplos | Braço e arma vão mais longe sem mudar o personagem. Anotar o tempo, que vai subir |

### Depois: o básico para um RPG

1. **Movimentos por etapas.** Cada um descreve preparação, ação e recuperação em `ajustes/config.json`, com texto próprio para espada, arco, soco e magia.
2. **Tempo por quadro.** Preparação e fim mais longos, golpe rápido. Muda o ajuste, a prévia e o JSON que vai para o jogo.
3. **Mais margem** para arma e salto, sem encolher o personagem.
4. **Magia em duas partes.** O personagem faz só o gesto. O efeito (projétil, explosão, corte, aura) é outra folha, com cores próprias e ponto de encaixe na mão. O jogo junta os dois, e um efeito serve para vários personagens. Dá para começar por código, como já fazemos com a luz dos objetos.
5. **Dano e queda**, antes do rolamento. São mais simples e todo RPG usa.
6. **Rolamento.** É o mais arriscado, porque o corpo gira e some atrás dele mesmo. **[Suposição]** O caminho mais seguro é desenhar três ou quatro poses com o nosso boneco (agachar, bola, levantar) e pedir ao vídeo só o que vai entre elas.
7. **Refazer um quadro só**, sem gerar o movimento inteiro de novo.

### Grupos de personagens parecidos

Todas as opções partem de um personagem aprovado, o **modelo do grupo**:

| Opção na tela | O que fica igual | O que muda |
| --- | --- | --- |
| **Mesma turma** (mais 5) | Estilo, proporção, paleta e uma marca em comum, como a cor do uniforme | Rosto, cabelo, função e acessório |
| **Outro gênero** | Roupa, cores e função | Rosto, cabelo e corpo |
| **Um por tema** | Rosto, cabelo e silhueta | Roupa e materiais, usando os temas que já existem |
| **Outra versão dele** | Tudo | Uma coisa só: armadura, roupa ou arma |

Como faríamos:

1. A tela gera **só a frente** de cada um. A pessoa escolhe, e só os escolhidos ganham as outras direções e os movimentos. Assim o tempo não é gasto com desenho que vai para o lixo.
2. O modelo do grupo vai como imagem de referência, junto com o boneco cinza. O FLUX.2 Klein 4B aceita até quatro **[Documentado]**.
3. As diferenças saem de uma lista em `ajustes/`, sorteadas sem repetir. Pedir "cinco diferentes" sem dizer o quê tende a dar cinco quase iguais **[Suposição]**.
4. A paleta do grupo fica travada, com uma ou duas cores livres por personagem.

O maior risco é todos saírem com o mesmo rosto, porque a referência puxa a cópia **[Suposição]**. O primeiro teste deve medir isso.

### Por enquanto, não

- **Equipamento em camadas que troca no jogo.** O PixelLab ainda trata como experimental. Exige que cada peça encaixe em todos os quadros.
- **Treinar um modelo nosso.** Só faz sentido se os três testes acima não bastarem, e com sprites próprios ou de licença aberta.
- **Som, mapas e interface.** Existem nas outras ferramentas, mas fogem do foco atual.

## Fontes

**PixelLab:** [documentação](https://www.pixellab.ai/docs), [perguntas frequentes](https://www.pixellab.ai/docs/faq), [termos de uso](https://www.pixellab.ai/termsofservice), [referência de estilo](https://www.pixellab.ai/docs/tools/consistent-style), [8 direções](https://www.pixellab.ai/docs/tools/create-8-rotations-pro), [animar por texto](https://www.pixellab.ai/docs/tools/animate-with-text-new), [animar por esqueleto](https://www.pixellab.ai/docs/tools/animate-with-skeleton), [trocar roupa](https://www.pixellab.ai/docs/tools/transfer-outfit-pro), [modelo pixflux](https://www.pixellab.ai/docs/tools/create-image-flux), [guia para agentes](https://api.pixellab.ai/mcp/docs), [lista de movimentos vista por terceiros](https://github.com/Shilo/pixellab-pip/blob/main/docs/pixellab/pixellab-skeleton-template-animation-research.md).

**Outras:** [Retro Diffusion, guia](https://retrodiffusion.ai/app/guide), [exemplos](https://github.com/Retro-Diffusion/api-examples) e [entrevista](https://runware.ai/blog/retro-diffusion-creating-authentic-pixel-art-with-ai-at-scale), [Ludo.ai](https://ludo.ai/tools/sprite-animation), [God Mode AI](https://www.godmodeai.co/ai-pixel-art-sprite-generator) e [versão aberta](https://github.com/lyogavin/godmodeanimation), [SpriteCook, criar](https://www.spritecook.ai/docs/guide-create-character) e [movimentos livres](https://www.spritecook.ai/blog/custom-character-animations), [SpriteLab](https://spritelab.dev/guides/best-ai-sprite-animation-generators), [gerador LPC](https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator).

**Projetos abertos e técnica:** [xpixel-flux2](https://github.com/rhinoc/xpixel-flux2), [pesos](https://huggingface.co/rhinoc/xpixel-flux2) e [relato técnico](https://outtascope.com/writing/flux2-pixel-art-lora/), [pixel-video-sprites](https://github.com/cueqzapper/pixel-video-sprites), [Pixel Studio](https://github.com/bunnyUFO-lab/pixel-studio-comfyui-workflows/blob/main/docs/pixel-pipeline.md), [Spiffy Asset Studio](https://github.com/JaySpiffy/GameAssetStudio), [PAPify](https://arxiv.org/pdf/2611.40102), [FLUX.2](https://docs.bfl.ai/flux_2/flux2_overview), acelerador do Wan 2.2 ([discussão](https://huggingface.co/lightx2v/Wan2.2-Lightning/discussions/5) e [guia](https://www.genvidkit.com/blog/wan-2-2-lightx2v-lora)), [golpes em pixel art, de Raymond Schlitter](https://www.slynyrd.com/blog/2025/5/23/pixelblog-56-top-down-character-attack-animation).
