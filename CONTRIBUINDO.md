# Como contribuir

Toda ajuda é bem-vinda: relato de erro, estilo novo, tradução ou código.

## O jeito mais fácil: um estilo novo

Copie um arquivo de `estilos/`, mude os textos e as cores e abra um pull request com duas ou três imagens geradas nele. Não precisa mexer no código. Não use nome de jogo, estúdio ou artista no texto do estilo. O [guia de pixel art](docs/pixel-art/README.md) ajuda a escolher cores, luz e contorno.

## Mexer no código sem placa de vídeo

Dá para trabalhar em quase tudo com um motor de mentira, que devolve desenhos simples:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt -r testes/requirements.txt    # no Windows: .venv\Scripts\pip
.venv/bin/python testes/motor_falso.py                                  # em um terminal
.venv/bin/python -m gerador                                             # em outro
```

Antes do pull request, rode `ruff check .` e `python -m pytest`. Se mudou a tela, rode também `node testes/tela.js` e depois `node testes/tela-personagens.js`, `node testes/tela-magias.js`, `node testes/tela-vestiario.js`, `node testes/tela-montar.js` e `node testes/tela-biblioteca.js` (precisa do Playwright).

## Onde fica cada coisa

O [mapa da arquitetura](docs/arquitetura.md) mostra as partes do programa e onde mexer para cada tipo de mudança.

O que aprendemos com [outras ferramentas de pixel art](docs/pesquisa/outras-ferramentas.md) está em `docs/pesquisa/`, com as próximas ideias.

## Como escrevemos o código

- **Português** em nomes, mensagens e comentários. Nomes dizem o que a coisa é: `quadros`, não `q2`.
- **Cada pasta tem um papel** e só usa as que estão abaixo dela no mapa.
- **Cada arquivo tem um assunto**, explicado na primeira linha. Se a explicação precisar de "e também", divida.
- **Valores ajustáveis ficam em `gerador/ajustes/`**, não no código.
- **Rotas são finas:** conferem o formato e chamam uma função. A regra mora em `modelos/` ou `servicos/`.
- **Erro para a pessoa** é `ErroDePedido`, `NaoExiste` ou `AgoraNao`, com uma frase que diga o que fazer.
- **Comentário explica o porquê**, não o que a linha faz.
- **O que começa com `_`** só é usado dentro do próprio arquivo.
- **Toda correção vem com um teste** que falharia sem ela. Os testes ficam divididos por assunto em `testes/`.
- O formato é conferido por `ruff check .` (Python). Nas telas, use `npx prettier@3 --write gerador/web`.

## Combinados

- O programa só atende o próprio computador e não envia nada para fora. Mudança que quebre isso não entra.
- Modelos e códigos novos precisam de licença que permita uso comercial. Código GPL não pode ser copiado para cá, porque o projeto é MIT.
