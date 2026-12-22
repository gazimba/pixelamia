# Como contribuir

Toda ajuda é bem-vinda: relato de erro, estilo novo, tradução ou código.

## O jeito mais fácil: um estilo novo

Copie um arquivo de `estilos/`, mude os textos e as cores e abra um pull request com duas ou três imagens geradas nele. Não precisa mexer no código. Não use nome de jogo, estúdio ou artista no texto do estilo.

## Mexer no código sem placa de vídeo

Dá para trabalhar em quase tudo com um motor de mentira, que devolve desenhos simples:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt -r testes/requirements.txt    # no Windows: .venv\Scripts\pip
.venv/bin/python testes/motor_falso.py                                  # em um terminal
.venv/bin/python -m gerador                                             # em outro
```

Antes do pull request, rode `python -m pytest`. Se mudou a tela, rode também `node testes/tela.js` e depois `node testes/tela-personagens.js` (precisa do Playwright).

## Onde fica cada coisa

| Arquivo | O que faz |
| --- | --- |
| `gerador/config.json` | Ângulos, textos dos pedidos, efeitos, velocidades e limites |
| `gerador/moldes.json` | Formas cinza que fixam a silhueta |
| `gerador/motor.py` | Conversa com o ComfyUI |
| `gerador/reduzir.py` | Tira o fundo e reduz para pixel art |
| `gerador/animar.py` | Luz animada |
| `gerador/bonecos.py` | Bonecos 3D que fixam a pose e a direção dos personagens |
| `gerador/personagens.py` | Direções, movimentos e folhas dos personagens |
| `gerador/ciclo.py` | Transforma o vídeo em sprites que se repetem sem salto |
| `gerador/dicionario.json` | Palavras em português que o modelo entende errado |
| `gerador/projetos.py` | Projetos e estilos |
| `gerador/servidor.py` | Rotas da tela e fila de geração |
| `gerador/web/` | As telas |

## Combinados

- Valores ajustáveis ficam nos JSON, não no código.
- O programa só atende o próprio computador e não envia nada para fora. Mudança que quebre isso não entra.
- Modelos e códigos novos precisam de licença que permita uso comercial. Código GPL não pode ser copiado para cá, porque o projeto é MIT.
