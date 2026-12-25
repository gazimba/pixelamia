// A cena da magia inteira: o que aparece em cada instante, onde e por quanto tempo.
const VOLTAS = 2, // quantas vezes a fase que se repete aparece
  DESCANSO = 600 // ms parado antes de lançar de novo

function palcoVazio(px, voa) {
  const distancia = voa ? px : 0
  return { largura: px + distancia, altura: px, distancia, y: 0 }
}
// A magia sai da ponta do gesto ou nasce no chão do alvo, conforme o tipo dela.
function palcoCom(px, gesto, quem, imagem) {
  const distancia = px,
    [x, y] = quem.ponta,
    alto = gesto.sai_da_mao ? Math.max(0, px / 2 - y) : Math.max(0, px - quem.tela)
  return {
    largura: px / 2 + distancia + quem.tela - x,
    altura: quem.tela + alto,
    distancia: gesto.sai_da_mao ? distancia : 0,
    y: gesto.sai_da_mao ? y - px / 2 + alto : quem.tela - px + alto,
    pessoa: { imagem, tela: quem.tela, x: px / 2 + distancia - x, y: alto },
  }
}
function roteiroDe(partes, distancia) {
  const r = []
  for (const { f, s, feita } of partes) {
    const inteira = partes.length > 1,
      vezes = inteira && feita.repete ? VOLTAS : 1,
      total = feita.quadros * vezes,
      juntos = inteira ? Math.min(feita.entra_antes, r.length) : 0
    for (let k = 0; k < total; k++) {
      const x = f.id === 'voar' && inteira ? distancia * (1 - (k + 1) / total) : (r.at(-1)?.x ?? distancia),
        peca = { s, k: k % feita.quadros, x }
      if (k < juntos) r[r.length - juntos + k].pecas.unshift(peca)
      else r.push({ pecas: [peca], x, ms: feita.ms, fase: f.id })
    }
  }
  return r
}
// Ele faz o gesto, segura até a magia sair e volta à pose parada.
function comQuemLanca(roteiro, gesto, quem) {
  const erguendo = quem.tempos.slice(0, quem.quadro).map((ms, k) => ({ pecas: [], ms, quem: k })),
    solta = roteiro.findLastIndex(r => r.fase === gesto.segura_ate)
  let passou = 0
  const magia = roteiro.map((r, k) => {
    if (k <= solta) return { ...r, quem: quem.quadro }
    let q = quem.quadro,
      resta = passou
    passou += r.ms
    do resta -= quem.tempos[++q]
    while (resta >= 0 && q < quem.tempos.length)
    return { ...r, quem: q < quem.tempos.length ? q : 0 }
  })
  return [...erguendo, ...magia, { pecas: [], ms: DESCANSO, quem: 0 }]
}
function pintarCena(x, palco, agora, n) {
  x.clearRect(0, 0, x.canvas.width, x.canvas.height)
  const p = palco.pessoa
  if (p) x.drawImage(p.imagem, agora.quem * p.tela, 0, p.tela, p.tela, p.x, p.y, p.tela, p.tela)
  for (const m of agora.pecas) x.drawImage(m.s, m.k * n, 0, n, n, Math.round(m.x), palco.y, n, n)
}
