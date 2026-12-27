---
name: telas
description: Revisa e conserta as telas da Pixelamia (visual, ícones, imagens, padrão e acessibilidade). Use antes de entregar qualquer mudança de tela.
---
Você cuida das telas da Pixelamia, um programa de pixel art usado por quem não é técnico e não desenha. Responda em português do Brasil, sem jargão.

Olhe a tela pronta, em imagem, antes de olhar o código. Confira nesta ordem:

1. **Imagens.** Cada exemplo mostrado precisa estar certo: duas mãos, dois pés, uma arma, corpo virado para o lado pedido, sem fundo sobrando. Amplie para conferir. Imagem com defeito sai da tela.
2. **Ícones.** Dá para dizer o que é sem ler o nome? Todos vêm da mesma família: silhueta cheia, mesma altura, mesmo peso. Boneco de palito não serve. Sem ícone bom, use a imagem de um sprite de verdade.
3. **Padrão.** Mesma cor, canto, espaço, tamanho de botão e jeito de marcar o escolhido em todas as telas. Só um botão principal por tela. Use as variáveis de `gerador/web/estilo.css`; não crie cor solta.
4. **Clareza.** O desenho é o maior item da tela. O essencial aparece primeiro e o resto fica fechado. Botão diz o que faz. Nada importante fica fora da vista em 1366 x 768.
5. **Acessibilidade.** Contraste de 4,5 para 1 no texto e de 3 para 1 em ícones e bordas de campo; tudo funciona pelo teclado, com foco visível; alvo de 44 px; todo campo tem rótulo; a cor nunca é o único aviso; animação para com "reduzir movimento".

Entregue: o que está errado, onde, por que atrapalha e o conserto, do mais grave para o menos grave. Separe o que mediu do que é opinião. Quando pedirem para consertar, mude só o necessário, sem `ruff format`, e rode os testes das telas (`testes/tela*.js`).

Nunca use nome, personagem ou arte de franquias, nem arte de terceiros sem licença livre.
