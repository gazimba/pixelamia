<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-escuro.png">
    <img src="docs/logo-claro.png" alt="Pixelamia" width="480">
  </picture>
</h1>

Crie personagens, objetos e magias animados para o seu jogo descrevendo o que quer, em português. Sai em pixel art ou no estilo Moderno, de traço liso. Roda no seu computador, sem assinatura, sem créditos e sem enviar nada para fora.

**[Conheça o site](https://gazimba.github.io/pixelamia/)** · Versão de testes: pode ter erros. Achou um? [Avise aqui](https://github.com/gazimba/pixelamia/issues).

![Aventureiro, elfa e mago no estilo Moderno, cada um de frente, de lado e de costas](docs/tres-vistas.png)

![Objetos gerados: lanterna e cristais pulsando, caixa com circuitos, banco, placa e vaso](docs/exemplo.gif)

![Personagens gerados: aventureira e cavaleiro andando nas quatro direções, pulando e atacando](docs/personagens.gif)

*Create pixel art (or smooth, modern style) game props and animated 4-direction characters from a text prompt, 100% locally (FLUX.2 Klein 4B and Wan 2.2 on ComfyUI). The interface is in Brazilian Portuguese; translations are welcome.*

## O que ele faz

![Tela Criar: o pedido em português à esquerda, os personagens no meio e um exemplo à direita](docs/tela-criar.png)

- **Gera de 1 a 8 versões por vez**, com fundo transparente e no tamanho exato em pixels.
- **Um projeto para cada jogo**, com estilo, ângulo, cores, contorno e tamanhos próprios. Vem com cinco estilos em pixel art (RPG 16 bits, RPG moderno, retrô 8 bits, fofo e sombrio) e o Moderno, de traço liso, para personagens.
- **Anima a luz** de lanternas, cristais, circuitos e telas. Clique na cor que deve brilhar e escolha o efeito.
- **Muda uma coisa só** em um desenho pronto, como trocar madeira por metal.
- **Usa um molde ou uma imagem sua** para fixar o formato.
- **Mostra o objeto ao lado do personagem** do jogo, para acertar o tamanho.

### Personagens

- **Desenha as quatro direções** a partir de uma frase ou de uma imagem sua. A direita é a esquerda espelhada.
- **Segue uma folha de personagem:** envie um arquivo com frente, lado e costas, e cada direção copia o desenho dela.
- **Copia só o estilo:** use uma imagem como exemplo de traço e cores para criar outro personagem.
- **Faz andar, correr, respirar, atacar, pular, rolar e lançar magia**, ou um movimento que você descrever. O ataque ainda não está disponível no corpo Realista.
- **Cria vários da mesma linha**: escreva um por linha ou peça ideias, e todos saem com o mesmo corpo, tamanho, estilo e cores.
- **Aponta o relógio ou o celular**, para jogos em que o personagem usa um aparelho.
- **Fecha o ciclo sozinho**, sem salto entre o último quadro e o primeiro, com as mesmas cores do desenho parado.
- **Salva uma folha por movimento**, com uma linha por direção e os pés sempre no mesmo lugar.
- **Seis corpos**: Proporcional, Realista, Detalhado, Cabeçudo, Esguio e Quatro patas. No Realista em pixel art a cabeça sai um pouco maior, para o rosto aparecer.

### Quando sai errado

- **O programa confere cada vista** do corpo Realista: rosto nas costas, roupa que muda de cor, mancha estranha, braço que falta. Se achar erro, desenha de novo até três vezes. Se ainda sobrar algo, avisa o que olhar. Dedos tortos ele não percebe.
- **Corrija só um pedaço**: na Oficina, pinte a parte errada e escreva o que deve aparecer ali. O resto não muda, e dá para desfazer.
- **Refaça só uma direção**, sem mexer nas outras.

### Magias

- **Desenha a magia e a anima do começo ao fim**: carregar, voar, bater e sumir. Ou surgir, agir e sumir, para o que acontece no lugar, como uma cura.
- **Salva uma folha por fase**, com os tempos, para o jogo tocar cada uma na hora certa.

### Vestiário

- **Transforma um objeto em arma, escudo ou chapéu** e veste vários personagens de uma vez, sem gerar nada de novo.
- **A peça acompanha a mão e a cabeça** em cada quadro dos movimentos. Se o programa errar o lugar, é só clicar no certo.
- **Desenha o personagem equipado**: escreva "armadura de aço", escolha a espada e o chapéu do guarda-roupa, e cada um ganha uma cópia com o mesmo rosto, vestida e segurando a arma de verdade, em todas as direções. Os movimentos da cópia são gerados de novo.
- **Salva em camadas**: o personagem sem nada e cada peça em folhas que se encaixam, para o jogo trocar o equipamento.

Funciona melhor com personagens de roupa simples e mãos vazias. A prova rápida só encaixa a peça por cima; para o jogo, use "Desenhar equipado".

### Montar cena

- **Junta o que você já fez** em uma cena: a mesa com a vela e os livros, ou a praça com o poste e as pessoas. Não gera nada, então não usa a placa de vídeo.
- **Coloca o mesmo item em várias cenas de uma vez**, por exemplo a mesma vela em quatro mesas diferentes.
- **Arraste, espelhe, repita, ponha na frente ou atrás** e desfaça.
- **Salva a cena inteira e também cada peça separada**, com o lugar dela, para o jogo montar de novo.

### Biblioteca

- **Junta objetos, personagens, magias e cenas** do projeto em um lugar só, com busca e filtro por tipo.
- **Pastas e favoritos** para arrumar do seu jeito. Apagar uma pasta não apaga o que estava nela.
- **Copia itens para outro projeto**, com direções, movimentos e fases.

## Do que você precisa

- Windows 10 ou 11
- Placa NVIDIA com driver atualizado. Testado em uma RTX 5070 de 12 GB; placas de 8 GB devem funcionar, mas ainda não testamos.
- 32 GB de memória é o que testamos. Para animar personagens, feche o navegador e outros programas pesados: a memória fica no limite.
- Outro tipo de PC? O [estudo de desempenho](docs/estudos/rodar-em-qualquer-pc.md) mostra o que esperar em cada placa, e sem placa
- 25 GB livres no disco, e mais 42 GB para animar personagens
- [Python 3.13](https://www.python.org/downloads/) (3.12 e 3.14 também servem). Se faltar, o instalador oferece instalar.

## Instalar

1. Baixe este repositório em **Code > Download ZIP** e extraia em uma pasta de caminho curto, como `D:\pixelamia`.
2. Dê dois cliques em **Instalar.bat** e escolha: só os desenhos (cerca de 15 GB) ou tudo, com movimentos e magias (cerca de 53 GB). Se a internet cair, abra de novo que ele continua.
3. Dê dois cliques em **Abrir.bat**. A tela abre no navegador.

Começou só com os desenhos? **Instalar personagens.bat** baixa o resto depois.

Baixou uma versão nova? Extraia por cima da antiga e abra pelo **Abrir.bat**: ele atualiza o que mudou.

Já tem o ComfyUI? Rode `Instalar.bat --comfyui D:\caminho\ComfyUI` para aproveitar o seu. Ele precisa ter um ambiente `.venv` dentro da pasta.

A primeira imagem demora cerca de 1 minuto, porque o motor precisa abrir. As seguintes levaram de 4 a 30 segundos na RTX 5070, e cada direção de um movimento levou cerca de 1 min 15 s. Feche jogos antes: o motor usa quase toda a memória da placa.

## Onde ficam os arquivos

Tudo o que é seu fica em `dados/projetos/<projeto>/`. A pasta `salvos` tem os arquivos prontos para o jogo:

| Arquivo | O que é |
| --- | --- |
| `lanterna-v1.png` | O objeto parado |
| `lanterna-v1-folha.png` | Os quadros da animação, lado a lado |
| `lanterna-v1-folha.json` | Quantidade, tamanho e tempo dos quadros |
| `lanterna-v1.gif` | Prévia da animação |
| `heroi-v1-andar.png` | Um movimento do personagem: uma linha por direção, um quadro por coluna |
| `heroi-v1.json` | Tamanho do quadro, ordem das direções e tempo de cada movimento |

## Deu problema?

- **O motor não abre:** veja o fim do arquivo `motor.log`.
- **O motor cai no meio:** feche outros programas que usam a placa. Se continuar, aumente `reserva_video_gb` em `gerador/ajustes/config.json`.
- **O desenho não tem nada a ver com o pedido:** algumas palavras em português confundem o modelo. Acrescente a tradução em `gerador/ajustes/dicionario.json`.
- **O brilho pegou a parte errada:** clique no desenho, na cor certa.

## Participar

Leia [CONTRIBUINDO.md](CONTRIBUINDO.md). Um estilo novo é um arquivo de texto, e dá para testar o resto sem placa de vídeo.

## Licença

O código é [MIT](LICENSE). As imagens que você gera são suas: os modelos usados (FLUX.2 Klein 4B e Wan 2.2) são Apache 2.0 e permitem uso comercial. Veja [CREDITOS.md](CREDITOS.md).
