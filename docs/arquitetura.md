# Mapa da arquitetura

A Pixelamia é um programa que roda no seu computador. A tela, no navegador, só pede e mostra. As regras ficam em Python, e quem desenha é o ComfyUI, um programa à parte que chamamos de **motor**.

## O caminho de um pedido

```mermaid
flowchart LR
    tela["Tela<br>web/"] --> rotas["Rotas<br>rotas/"]
    rotas --> geracao["Pedidos<br>geracao.py"]
    geracao --> fila["Fila<br>fila.py"]
    fila --> motor["Motor<br>motor.py"]
    motor --> guardar["Guardar<br>galeria.py e personagens.py"]
    guardar --> desenho["Virar pixel art<br>reduzir.py, cores.py, ciclo.py"]
```

1. A **tela** manda o texto e as escolhas.
2. A **rota** confere o formato (tamanho do texto, limites) e repassa.
3. **`geracao.py`** traduz as palavras difíceis, junta estilo, tema e ângulo, monta o pedido em inglês e cria um trabalho.
4. A **fila** faz um trabalho por vez, em segundo plano. A tela pergunta como está.
5. O **motor** devolve um desenho grande ou um vídeo.
6. **`galeria.py`** ou **`personagens.py`** guarda o original, reduz para o tamanho pedido e grava a ficha.

## As camadas

Cada camada só usa as que estão abaixo dela.

| Camada | Arquivos | O que faz |
| --- | --- | --- |
| Tela | `web/` | Mostra e pede. Não decide nada |
| Entrada | `servidor.py`, `rotas/` | Recebe pedidos só deste computador e transforma erros em mensagens |
| Pedidos | `geracao.py`, `fila.py` | Monta os pedidos e organiza a vez |
| Guardados | `galeria.py`, `personagens.py`, `projetos.py` | Leem e gravam os arquivos em `dados/`. Só eles conhecem os nomes dos arquivos |
| Imagem | `reduzir.py`, `cores.py`, `ciclo.py`, `animar.py`, `bonecos.py`, `imagens.py` | Recebem imagem e devolvem imagem. Não sabem de projeto, rota nem motor |
| Texto | `temas.py`, `dicionario.py` | Trocam escolhas por palavras que o modelo entende |
| Motor | `motor.py` | O único que conversa com o ComfyUI |
| Base | `configuracao.py`, `erros.py` | Ajustes lidos dos JSON e erros com mensagem pronta |

## Onde mexer

| Quero mudar | Mexa em |
| --- | --- |
| Criar um estilo de desenho | Um arquivo novo em `estilos/` |
| Criar ou ajustar um tema | `temas.json` |
| Corrigir uma palavra que sai errada | `dicionario.json` |
| Textos dos pedidos, tamanhos, velocidades e limites | `config.json` |
| Nome, proporção ou texto de um tipo de corpo | `config.json`, em `personagens.corpos`; as medidas do boneco ficam em `bonecos.py` |
| Um movimento novo na lista | `config.json`, em `personagens.movimentos` |
| Uma forma de objeto (molde) | `moldes.json` |
| Contorno, tamanho ou recorte do fundo | `reduzir.py` |
| Quantidade de cores, sombras e brilho | `cores.py` e `config.json`, em `cores` |
| Salto ou sujeira no andar | `ciclo.py` |
| Um efeito de luz | `animar.py` e `config.json`, em `animacao.efeitos` |
| Trocar o modelo que desenha | `motor.py` e `config.json`; o download fica em `instalar.py` |
| Um botão ou campo na tela | `web/`, o formato em `rotas/formatos.py` e a rota do assunto em `rotas/` |

## Padrões usados

- **Camadas:** as rotas são finas e as regras não sabem que existe uma página web. Por isso os testes de imagem rodam sem servidor.
- **Repositório:** `galeria.py`, `personagens.py` e `projetos.py` escondem como as coisas ficam no disco.
- **Fila de comandos:** cada imagem é um passo com tudo o que precisa para rodar depois.
- **Adaptador:** `motor.py` esconde o ComfyUI. Dá para trocar o motor sem mexer no resto, e os testes usam um de mentira.
- **Ajustes fora do código:** estilos, temas, corpos e limites são dados, então dá para contribuir sem programar.
