# Mapa da arquitetura

A Pixelamia é um programa que roda no seu computador. A tela, no navegador, só pede e mostra. As regras ficam em Python, e quem desenha é o ComfyUI, um programa à parte que chamamos de **motor**.

## As pastas

A organização segue a ideia do **MVC** (modelo, visão e controle), com uma parte a mais para o trabalho pesado de gerar imagem.

```
gerador/
├── web/           Visão: as telas. Mostram e pedem, não decidem nada
├── rotas/         Controle: recebem o pedido da tela e chamam quem resolve
├── modelos/       Modelo: projetos, objetos, personagens, magias, vestiário, cenas e biblioteca, e como ficam guardados
├── servicos/      Gerar: montar o pedido, organizar a fila e falar com o motor
├── imagem/        Transformar o desenho grande em pixel art e em animação
├── textos/        Temas e tradução das palavras difíceis
├── ajustes/       Tudo o que dá para mudar sem programar (JSON)
├── __main__.py    Abre o programa
├── abertura.py    A tela de abertura, enquanto o resto carrega
├── servidor.py    Junta as partes e atende as telas
├── configuracao.py    Lê os ajustes
└── erros.py       Erros com mensagem pronta para a pessoa
```

Fora dela, `estilos/` tem um arquivo por estilo de desenho, `testes/` tem os testes por assunto e `dados/` guarda os seus projetos (não vai para o GitHub).

**Regra das camadas:** cada pasta só usa as que estão abaixo dela nesta ordem: `rotas`, `servicos`, `modelos`, `imagem` e `textos`. As duas últimas não usam nenhuma outra pasta. O teste `testes/test_arquitetura.py` confere isso.

Aqui, `modelos/` são os dados da ferramenta. Os modelos de IA que desenham ficam no motor.

## O caminho de um pedido

```mermaid
flowchart LR
    tela["Tela<br>web/"] --> rotas["Rotas<br>rotas/"]
    rotas --> geracao["Pedidos<br>servicos/geracao.py"]
    geracao --> fila["Fila<br>servicos/fila.py"]
    fila --> motor["Motor<br>servicos/motor.py"]
    motor --> guardar["Guardar<br>modelos/"]
    guardar --> desenho["Virar pixel art<br>imagem/"]
```

1. A **tela** manda o texto e as escolhas.
2. A **rota** confere o formato (tamanho do texto, limites) e repassa.
3. **`servicos/geracao.py`** traduz as palavras difíceis, junta estilo, tema e ângulo, monta o pedido em inglês e cria um trabalho.
4. A **fila** faz um trabalho por vez, em segundo plano. A tela pergunta como está.
5. O **motor** devolve um desenho grande ou um vídeo.
6. **`modelos/objetos.py`** ou **`modelos/personagens.py`** guarda o original e a ficha.

Depois do primeiro desenho há um **retoque**: o programa reduz para o tamanho pedido, amplia sem borrar, o modelo melhora e cada pixel é lido de volta no lugar exato. A claridade volta à de antes; se o resultado sair da grade, ou mudar a silhueta ou as cores, ele tenta de novo e, por fim, fica com o anterior. Nos corpos marcados com `mais_detalhe`, a frente é antes redesenhada com dobras, bolsos e costuras, e as outras direções copiam dela. Corpos com `"retoque": false` (os humanos detalhados) ficam com o desenho reduzido direto: em rosto de poucos pixels, o retoque trocava olhos, barba e cor do cabelo. Neles (`"rosto": true`) o módulo `imagem/rosto.py` acha os olhos e a boca no desenho grande e os redesenha limpos no tamanho do sprite, com os moldes de `rosto.moldes`. A busca tenta cada tom de `rosto.tons_de_pele`, do claro para o escuro. De lado é igual, com um olho só (`perfil` de cada molde). O lado é refeito quando sai com a mesma silhueta da frente (`imagem/vista.py`).

**Boneco 3D.** O corpo Realista (`"boneco_3d": true`) é desenhado por cima da foto de um boneco 3D, uma foto por direção. O boneco é a primeira imagem do pedido, e a frente pronta é a segunda, que só diz quem é o personagem. Na ordem contrária, o modelo copiava o peito para as costas. O personagem fica guardado de mãos livres: a arma do texto só entra no golpe. **O golpe, o andar e os gestos dele não usam vídeo:** cada pose do boneco 3D vira um desenho, porque o vídeo borrava as botas e virava o corpo no meio do golpe. A segunda imagem é o parado da mesma direção, no mesmo tamanho, e uma pose que foge do boneco (um braço a mais, o corpo esticado) é desenhada de novo. Lança, cajado e arma de fogo ainda partem da pose armada e seguem em vídeo. Apontar o relógio e o celular também são desenhados, com três quadros-chave: o parado, o meio do caminho e o braço esticado, que fica mais tempo na tela. Quem usa capa continua no boneco antigo, que a veste, e personagens criados antes disso seguem como eram.

**Magias** seguem outro caminho, porque são feitas de luz e não têm contorno. O motor desenha momentos soltos sobre fundo preto (faísca, voo, estouro, fumaça), repetindo por escrito as cores do desenho principal; o começo e o fim, que são só faíscas, saem por código. Depois, um vídeo curto leva de um desenho ao outro: é uma fase (carregar, voar, bater, sumir). O fundo é separado pela claridade, todas as fases usam a mesma paleta, e uma fase que se desfaz é cortada ali (`acaba_em`), porque o vídeo costuma juntar tudo de novo no fim. Os pedidos ficam em `servicos/magia.py` e a ficha em `modelos/magias.py`.

## Onde mexer

| Quero mudar | Mexa em |
| --- | --- |
| Criar um estilo de desenho | Um arquivo novo em `estilos/` |
| Criar ou ajustar um tema | `ajustes/temas.json` |
| Corrigir uma palavra que sai errada | `ajustes/dicionario.json` |
| Textos dos pedidos, tamanhos, velocidades e limites | `ajustes/config.json` |
| Nome, proporção ou texto de um tipo de corpo | `ajustes/config.json`, em `personagens.corpos`; as medidas do boneco ficam em `imagem/bonecos.py` |
| As ideias de "Outros da mesma linha" | `ajustes/ideias.json` |
| Um movimento novo na lista | `ajustes/config.json`, em `personagens.movimentos` |
| Uma forma de objeto (molde) | `ajustes/moldes.json` |
| Contorno, tamanho ou recorte do fundo | `imagem/reduzir.py` |
| Do opaco ao bem colorido | `ajustes/config.json`, em `cores.intensidades` |
| O segundo passo, que dá nitidez ao sprite | `ajustes/config.json`, em `retoque`; a leitura da grade fica em `imagem/grade.py` |
| Como a capa é vista de costas e quando o desenho é refeito | `ajustes/config.json`, em `capa`; a conta fica em `imagem/capa.py` |
| Como espada, escudo e cajado são segurados e trocam de lado de costas | `ajustes/config.json`, em `na_mao` e `armas`; a conta fica em `imagem/armas.py` |
| Arma e escudo desenhados à parte e postos em camadas no corpo de costas | `ajustes/config.json`, em `empunhar` e em `sozinha` de cada `na_mao`; a conta fica em `imagem/empunhar.py`, e a mão fechada no cabo, em `imagem/punho.py` |
| Boneco 3D: gestos, qual arma aparece em qual golpe e os pedidos | `ajustes/boneco_3d.json`; as fotos dele ficam em `ajustes/guias/`, e as regras, em `modelos/boneco3d.py` |
| Um estilo que não é pixel art | Um arquivo em `estilos/` com `"liso": true`, o tamanho em `px` e os textos `copia` e `filme`; o recorte fica em `imagem/liso.py` |
| Vistas desenhadas de mãos vazias e armadas depois | `ajustes/config.json`, em `personagens.armar_depois`; os passos ficam em `servicos/geracao.py` |
| Folha com frente, lado e costas: como é separada e quando o desenho é refeito | `ajustes/config.json`, em `folha` e em `personagens.pedidos.seguir`; a conta fica em `imagem/folha.py` |
| Conferir as vistas do boneco 3D: limites, avisos e quantas vezes desenhar de novo | `ajustes/config.json`, em `conferir`; cada medida é uma função em `imagem/conferir.py` |
| Andar, correr, golpe e gestos quadro a quadro: poses, ordem (o 0 é o parado), tempos e pedidos | `ajustes/boneco_3d.json`, em `quadro_a_quadro`; os guias são `golpe-<arma>-<pose>-<direção>.png`, `andar-<pose>-<direção>.png`, `correr-<pose>-<direção>.png` e `aponta-<coisa>-<pose>-<direção>.png` (com `cabeca-` na frente, para a pixel art) |
| Braço escondido nas poses de lado | `outro_braco` nulo usa a frase `um_braco` e o guia sem esse braço; falar em dois braços cria mão a mais. O parado vai de modelo sem as mãos (`manequim.sem_as_maos`) |
| Golpe do corpo Realista | Fora da tela por enquanto (`fora_da_tela` no movimento `atacar`, em `ajustes/config.json`). O programa ainda sabe desenhá-lo: apagar o nome do corpo da lista traz o botão de volta |
| Golpe de quem tem escudo | Por enquanto só a espada aparece (`guia_no_golpe` em `ajustes/boneco_3d.json`): com os dois juntos o modelo ainda erra. Os guias `golpe-espada-escudo-*` já existem |
| Mesmo tamanho em todas as poses | `ajustes/config.json`, em `tamanho_da_pose`; `imagem/tamanho.py` compara a cabeça com a do parado |
| Fundo colorido das poses | `fundos_da_pose`; `imagem/fundo_colorido.py` usa a cor mais longe das do personagem, e o recorte não confunde lâmina, camiseta e vão |
| Mesma roupa em todas as poses | `_desenhar_movimento`, em `servicos/geracao.py`: o primeiro quadro certo vira a imagem 2 dos outros |
| Conferir os movimentos | `ajustes/config.json`: `conferir_pose` compara o desenho com o boneco e procura mão a mais e relógio em dobro, e `conferir_movimento` procura a cabeça do parado em cada quadro do vídeo. O que sobra de errado vira "Olhe de novo" na Oficina |
| Cabeça maior no pixel art, para o rosto caber | `cabeca_no_pixel` do corpo e `cabeca`, em `ajustes/config.json`; a conta fica em `imagem/cabeca.py` |
| Friso da roupa (punho, tornozelo e bota) no boneco 3D | `ajustes/config.json`, em `manequim.friso`; a busca fica em `imagem/manequim.py` |
| Corrigir só um pedaço: o pedido e quanto do desenho o motor vê em volta | `ajustes/config.json`, em `remendo`; a conta fica em `imagem/remendo.py` |
| Imagem usada só como estilo | os pedidos que terminam em `_no_estilo`, em `ajustes/config.json` |
| Capa, mochila e outras coisas vistas de costas | `ajustes/config.json`, em `personagens.nas_costas` |
| Quantidade de cores, sombras e brilho | `imagem/cores.py` e `ajustes/config.json`, em `cores` |
| Salto ou sujeira no andar | `imagem/ciclo.py` |
| O rastro claro da arma no golpe | `ajustes/config.json`, em `rastro`; a conta fica em `imagem/rastro.py` |
| Magias: fases, desenhos-chave, textos, tempos e tamanhos | `ajustes/magias.json`; o recorte pelo brilho fica em `imagem/brilho.py` |
| Quando o tema muda o material de um objeto ou enfeita uma roupa simples | `material_proprio` e `roupa_simples` em `ajustes/temas.json` |
| O pedido de desenhar equipado | `roupa` em `ajustes/vestiario.json` |
| Como o chapéu assenta e como a armadura é por trás | `na_cabeca` e `de_costas_por_material` em `ajustes/config.json` |
| Vestiário: partes do corpo, tamanho das peças, o que fica na frente e como a mão é achada | `ajustes/vestiario.json`; as contas ficam em `imagem/ancoras.py` e `imagem/vestir.py` |
| Montar cena: tamanho, margem e onde cada peça nova aparece | `ajustes/cenas.json`; a conta fica em `modelos/cenas.py` |
| Um efeito de luz | `imagem/animar.py` e `ajustes/config.json`, em `animacao.efeitos` |
| Trocar o modelo que desenha | `servicos/motor.py` e `ajustes/config.json`; o download fica em `instalar.py` |
| A tela de abertura | `web/abertura.html`; quando ela aparece e some fica em `abertura.py` |
| Um botão ou campo na tela | `web/`, o formato em `rotas/formatos.py` e a rota do assunto em `rotas/` |

## Padrões usados

- **Camadas:** as rotas são finas e as regras não sabem que existe uma página web. Por isso os testes de imagem rodam sem servidor.
- **Repositório:** `modelos/objetos.py`, `modelos/personagens.py` e `modelos/projetos.py` escondem como as coisas ficam no disco.
- **Fila de comandos:** cada imagem é um passo com tudo o que precisa para rodar depois.
- **Adaptador:** `servicos/motor.py` esconde o ComfyUI. Dá para trocar o motor sem mexer no resto, e os testes usam um de mentira.
- **Ajustes fora do código:** estilos, temas, corpos e limites são dados, então dá para contribuir sem programar.
