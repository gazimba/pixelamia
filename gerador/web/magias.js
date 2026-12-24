let cfg,
  projetos = [],
  proj = null,
  itens = [],
  atual = null,
  tipo,
  vendo = 'parada',
  roteiro = [],
  passo = 0,
  trocas = 0
const INTEIRA = 'inteira',
  VOLTAS = 2 // quantas vezes a fase que se repete aparece quando a magia é vista inteira
const P = r => `p/${proj.id}/magias${r}`,
  img = (i, a) => `/api/${P('/' + i.id)}/${a}.png?v=${i.versao}`
const tipoDe = i => cfg.tipos.find(t => t.id === i.tipo),
  faltam = i => tipoDe(i).fases.filter(f => !i.fases[f.id])

function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  fechar()
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  itens = []
  mostrar()
  return carregar()
}
async function carregar() {
  const de = proj.id,
    n = await api(P(''))
  if (proj.id !== de) return
  itens = n
  if (atual) {
    const m = itens.find(i => i.id === atual.id)
    if (!m) fechar()
    else if (m.versao !== atual.versao || m.salvo !== atual.salvo) abrir(m)
  }
  mostrar()
}
function mostrar() {
  const g = $('#galeria')
  $('#filtro span').textContent = itens.length ? `${itens.length} ${itens.length > 1 ? 'magias' : 'magia'}` : ''
  g.style.display = itens.length ? '' : 'block'
  if (!itens.length) {
    g.replaceChildren(
      el(
        'div',
        { className: 'vazio' },
        el('b', { textContent: 'Nenhuma magia ainda' }),
        'Descreva uma ao lado e clique em Criar magia. Escolha o melhor desenho e depois anime do começo ao fim.',
      ),
    )
    return
  }
  g.replaceChildren(
    ...itens.map(i => {
      const lado = i.px * Math.max(1, Math.floor(160 / i.px)),
        classes = 'item' + (i.salvo ? ' salvo' : '') + (Object.keys(i.fases).length ? ' anima' : ''),
        foto = el('div', { className: 'foto' }, el('img', { src: img(i, 'parada'), width: lado, height: lado, alt: '' })),
        b = el('button', { className: classes, title: i.texto }, foto, el('div', { className: 'nome', textContent: i.texto }))
      marcar(b, atual?.id === i.id)
      b.onclick = () => abrir(i)
      return b
    }),
  )
}
function fechar() {
  atual = null
  trocas++
  roteiro = []
  document.body.classList.remove('aberto')
  mostrar()
}
function abrir(i) {
  const nova = atual?.id !== i.id,
    acabou = !nova && faltam(atual).length && !faltam(i).length
  atual = i
  document.body.classList.add('aberto')
  $('#dNome').textContent = i.texto
  if (nova) {
    $('#dSalvar').value = i.texto.split(/[,.]/)[0].slice(0, 40)
    $('#detalhe').scrollTop = 0
  }
  if (nova || acabou || (vendo !== 'parada' && vendo !== INTEIRA && !i.fases[vendo]))
    vendo = faltam(i).length ? 'parada' : INTEIRA
  $('#dSalvo').textContent = i.salvo
    ? `Salva como ${i.salvo}`
    : 'Salva uma folha por fase, os tempos e um GIF da magia inteira.'
  escolher(vendo)
  mostrar()
}
function escolher(v) {
  vendo = v
  const i = atual,
    t = tipoDe(i),
    falta = faltam(i),
    botoes = [{ id: 'parada', nome: 'Desenho' }, ...t.fases.filter(f => i.fases[f.id])]
  if (botoes.length > 1) botoes.push({ id: INTEIRA, nome: 'Magia inteira' })
  $('#fases').replaceChildren(
    ...botoes.map(f => {
      const b = el('button', { textContent: f.nome })
      marcar(b, f.id === v)
      b.onclick = () => escolher(f.id)
      return b
    }),
  )
  $('#animar').hidden = !falta.length
  $('#animar').disabled = !cfg.video_pronto
  $('#animar').textContent = 'Animar: ' + falta.map(f => f.nome.toLowerCase()).join(', ')
  $('#dicaFase').textContent = !cfg.video_pronto
    ? 'Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".'
    : falta.length
      ? 'Leva alguns minutos. Dá para fazer outras coisas enquanto espera, menos jogar.'
      : i.fases[v]
        ? 'Não gostou desta fase? Anime de novo ou troque o desenho de onde ela sai.'
        : 'Escolha uma fase para refazer só ela.'
  montarRefazer(t.fases.find(f => f.id === v && i.fases[v]))
  montarCena()
}
function montarRefazer(f) {
  const pedir = (texto, rota, corpo) => {
    const b = el('button', { textContent: texto })
    b.disabled = !cfg.video_pronto
    b.onclick = tentar(async () => {
      await api(P(`/${atual.id}/${rota}`), corpo)
      recado('Pedido na fila.')
    })
    return b
  }
  if (!f) return $('#refazer').replaceChildren()
  const t = tipoDe(atual),
    trocaveis = [...new Set([f.de, f.ate])].filter(d => d !== t.principal)
  $('#refazer').replaceChildren(
    pedir('Animar de novo', 'fases', { fases: [f.id] }),
    ...trocaveis.map(d =>
      pedir('Outro desenho: ' + t.desenhos.find(x => x.id === d).nome.toLowerCase(), 'desenhos', { desenhos: [d] }),
    ),
  )
}
// O que aparece em cada instante: quais quadros, onde e por quanto tempo.
function roteiroDe(partes, distancia) {
  const r = []
  for (const { f, s, feita } of partes) {
    const inteira = partes.length > 1,
      vezes = inteira && feita.repete ? VOLTAS : 1,
      total = feita.quadros * vezes,
      juntos = inteira ? Math.min(feita.entra_antes, r.length) : 0
    for (let k = 0; k < total; k++) {
      const x = f.id === 'voar' && inteira ? distancia * (1 - (k + 1) / total) : r.at(-1)?.x ?? distancia,
        peca = { s, k: k % feita.quadros, x }
      if (k < juntos) r[r.length - juntos + k].pecas.unshift(peca)
      else r.push({ pecas: [peca], x, ms: feita.ms })
    }
  }
  return r
}
function montarCena() {
  const i = atual,
    t = tipoDe(i),
    quais = vendo === INTEIRA ? t.fases.filter(f => i.fases[f.id]) : t.fases.filter(f => f.id === vendo),
    distancia = vendo === INTEIRA && quais.some(f => f.id === 'voar') ? i.px : 0,
    parada = { f: { id: 'parada' }, s: el('img', { src: img(i, 'parada') }), feita: { quadros: 1, ms: 200, entra_antes: 0 } },
    partes = quais.map(f => ({ f, s: el('img', { src: img(i, f.id) }), feita: i.fases[f.id] })),
    vez = ++trocas
  if (!partes.length) partes.push(parada)
  // só troca quando as imagens novas já chegaram, para a cena não piscar
  Promise.allSettled(partes.map(p => p.s.decode())).then(() => {
    if (vez !== trocas || !atual) return
    const c = $('#cena'),
      largura = i.px + distancia
    c.width = largura
    c.height = i.px
    c.style.width = '100%'
    c.style.maxWidth = largura * Math.max(1, Math.floor(360 / largura)) + 'px'
    c.setAttribute('aria-label', i.texto)
    roteiro = roteiroDe(partes, distancia)
    passo = 0
    pintar()
  })
}
function pintar() {
  const agora = roteiro[passo % roteiro.length]
  if (!agora || !atual) return
  const n = atual.px,
    c = $('#cena'),
    x = c.getContext('2d')
  x.clearRect(0, 0, c.width, c.height)
  for (const p of agora.pecas) x.drawImage(p.s, p.k * n, 0, n, n, Math.round(p.x), 0, n, n)
}
;(function girar() {
  passo++
  pintar()
  setTimeout(girar, roteiro[passo % roteiro.length]?.ms || 120)
})()

$('#animar').onclick = tentar(async () => {
  await api(P(`/${atual.id}/fases`), { fases: faltam(atual).map(f => f.id) })
  recado('Pedido na fila.')
})
$('#gerar').onclick = tentar(async () => {
  const texto = $('#texto').value.trim()
  if (texto.length < 2) {
    $('#texto').focus()
    throw Error('Escreva que magia você quer criar.')
  }
  await api(P(''), { texto, tipo, px: +$('#px').value, quantas: +$('#quantas').value })
  recado('Pedido na fila.')
})
$('#texto').onkeydown = e => {
  if (e.key === 'Enter' && e.ctrlKey) $('#gerar').click()
}
$('#salvar').onclick = tentar(async () => {
  const nome = $('#dSalvar').value.trim()
  if (!nome) throw Error('Dê um nome à magia.')
  const m = await api(P(`/${atual.id}/salvar`), { nome })
  await carregar()
  recado('Salva como ' + m.salvo)
})
$('#descartar').onclick = tentar(async () => {
  const id = atual.id
  await api(P(`/${id}/descartar`), {})
  fechar()
  await carregar()
  recado(
    'Descartada.',
    tentar(async () => {
      await api(P(`/${id}/descartar?voltar=true`), {})
      await carregar()
    }),
  )
})
$('#fechar').onclick = fechar
$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#pasta').onclick = tentar(async () =>
  recado('Os salvos ficam em ' + (await api(`p/${proj.id}/abrir-pasta`, {})).pasta),
)
;(async () => {
  const geral = await api('config')
  cfg = await api('magias')
  projetos = await api('projetos')
  if (!projetos.length) {
    location.href = '/'
    return
  }
  $('#px').append(...cfg.tamanhos.map(t => el('option', { value: t.px, textContent: `${t.nome}, ${t.px} px` })))
  $('#px').value = cfg.px_padrao
  $('#tipos').append(
    ...cfg.tipos.map(t => {
      const b = el('button', { textContent: t.nome })
      b.onclick = () => {
        tipo = t.id
        $('#dicaTipo').textContent = t.dica
        $('#tipos').childNodes.forEach(x => marcar(x, x === b))
      }
      return b
    }),
  )
  $('#tipos').firstChild.click()
  for (let n = 1; n <= geral.tentativas_max; n++) $('#quantas').append(el('option', { value: n, textContent: n }))
  $('#quantas').value = cfg.tentativas_padrao
  let ultimo
  try {
    ultimo = localStorage.projeto
  } catch {}
  await abrirProjeto(ultimo)
  olhar()
})().catch(e => {
  $('#aviso').style.display = 'block'
  $('#aviso').textContent = e.message
})
