# Gerador Pixel

Crie objetos em pixel art para o seu jogo descrevendo o que quer, em português. Roda no seu computador, sem assinatura, sem créditos e sem enviar nada para fora.

![Objetos gerados: lanterna e cristais pulsando, caixa com circuitos, banco, placa e vaso](docs/exemplo.gif)

*Create pixel art game props from a text prompt, 100% locally (FLUX.2 Klein 4B on ComfyUI). The interface is in Brazilian Portuguese; translations are welcome.*

## O que ele faz

- **Gera de 1 a 8 versões por vez**, com fundo transparente e no tamanho exato em pixels.
- **Um projeto para cada jogo**, com estilo, ângulo, cores, contorno e tamanhos próprios. Vem com quatro estilos prontos: RPG 16 bits, retrô 8 bits, fofo e sombrio.
- **Anima a luz** de lanternas, cristais, circuitos e telas. Clique na cor que deve brilhar e escolha o efeito.
- **Muda uma coisa só** em um desenho pronto, como trocar madeira por metal.
- **Usa um molde ou uma imagem sua** para fixar o formato.
- **Mostra o objeto ao lado do personagem** do jogo, para acertar o tamanho.

Ainda não faz personagens andando. É a próxima etapa em estudo, junto com imagem de referência de estilo e correção de um pedaço do desenho.

## Do que você precisa

- Windows 10 ou 11
- Placa NVIDIA com driver atualizado. Testado em uma RTX 5070 de 12 GB; placas de 8 GB devem funcionar, mas ainda não testamos.
- 32 GB de memória é o que testamos
- 25 GB livres no disco
- [Python 3.13](https://www.python.org/downloads/) (3.12 e 3.14 também servem) e [Git](https://git-scm.com)

## Instalar

1. Baixe este repositório em **Code > Download ZIP** e extraia em uma pasta de caminho curto, como `D:\gerador-pixel`.
2. Dê dois cliques em **Instalar.bat**. Ele baixa cerca de 15 GB. Se a internet cair, abra de novo que ele continua.
3. Dê dois cliques em **Abrir.bat**. A tela abre no navegador.

Já tem o ComfyUI? Rode `Instalar.bat --comfyui D:\caminho\ComfyUI` para aproveitar o seu. Ele precisa ter um ambiente `.venv` dentro da pasta.

A primeira imagem demora cerca de 1 minuto, porque o motor precisa abrir. As seguintes levaram de 4 a 18 segundos na RTX 5070. Feche jogos antes: o motor usa quase toda a memória da placa.

## Onde ficam os arquivos

Tudo o que é seu fica em `dados/projetos/<projeto>/`. A pasta `salvos` tem os arquivos prontos para o jogo:

| Arquivo | O que é |
| --- | --- |
| `lanterna-v1.png` | O objeto parado |
| `lanterna-v1-folha.png` | Os quadros da animação, lado a lado |
| `lanterna-v1-folha.json` | Quantidade, tamanho e tempo dos quadros |
| `lanterna-v1.gif` | Prévia da animação |

## Deu problema?

- **O motor não abre:** veja o fim do arquivo `motor.log`.
- **O motor cai no meio:** feche outros programas que usam a placa. Se continuar, aumente `reserva_video_gb` em `gerador/config.json`.
- **O brilho pegou a parte errada:** clique no desenho, na cor certa.

## Participar

Leia [CONTRIBUINDO.md](CONTRIBUINDO.md). Um estilo novo é um arquivo de texto, e dá para testar o resto sem placa de vídeo.

## Licença

O código é [MIT](LICENSE). As imagens que você gera são suas: o modelo usado (FLUX.2 Klein 4B) é Apache 2.0 e permite uso comercial. Veja [CREDITOS.md](CREDITOS.md).
