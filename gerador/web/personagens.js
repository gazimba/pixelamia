let cfg,
  projetos = [],
  proj = null,
  itens = [],
  atual = null,
  corpo,
  imagem = null,
  soDaLinha = null, // mostra só os personagens desta linha
  mov = 'parado',
  quadro = 0,
  vistas = [],
  trocas = 0
const P = r => `p/${proj.id}/personagens${r}`,
  img = (i, a) => `/api/${P('/' + i.id)}/${a}.png?v=${i.versao}`
const nomeDe = d => cfg.direcoes.find(x => x.id === d).nome,
  feitas4 = i => i.direcoes.length === cfg.direcoes.length
const desenhadas = () => cfg.direcoes.filter(d => !d.espelho)
function movimentosDe(i) {
  const m = [...cfg.movimentos]
  for (const [id, x] of Object.entries(i.movimentos)) if (!m.some(y => y.id === id)) m.push({ id, ...x })
  return m
}
function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  fechar()
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  $('#estilo').value = ''
  itens = []
  soDaLinha = null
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
  const g = $('#galeria'),
    visiveis = soDaLinha ? itens.filter(i => i.linha === soDaLinha) : itens
  $('#todos').hidden = !soDaLinha
  $('#filtro span').textContent = visiveis.length
    ? `${visiveis.length} ${visiveis.length > 1 ? 'personagens' : 'personagem'}${soDaLinha ? ' desta linha' : ''}`
    : ''
  if (!itens.length) {
    g.style.display = 'block'
    const d = el('div', { className: 'vazio' })
    d.append(
      el('b', { textContent: 'Nenhum personagem ainda' }),
      'Descreva alguém ao lado e clique em Criar personagem. Escolha o melhor desenho de frente e depois crie as direções e os movimentos.',
    )
    g.replaceChildren(d)
    return
  }
  g.style.display = ''
  g.replaceChildren(
    ...visiveis.map(i => {
      const k = Math.max(1, Math.floor(160 / i.tela)),
        b = el(
          'button',
          {
            className: 'item' + (i.salvo ? ' salvo' : '') + (Object.keys(i.movimentos).length ? ' anima' : ''),
            title: i.texto,
          },
          el(
            'div',
            { className: 'foto' },
            el('img', { src: img(i, 'baixo'), width: i.tela * k, height: i.tela * k, alt: '' }),
          ),
          el('div', { className: 'nome', textContent: i.texto }),
        )
      marcar(b, atual?.id === i.id)
      b.onclick = () => abrir(i)
      return b
    }),
  )
}
function fechar() {
  atual = null
  trocas++
  vistas = []
  document.body.classList.remove('aberto')
  mostrar()
}
function abrir(i) {
  const novo = atual?.id !== i.id
  atual = i
  document.body.classList.add('aberto')
  $('#dNome').textContent = i.texto
  if (novo) {
    mov = 'parado'
    $('#vistas').replaceChildren()
    $('#dSalvar').value = i.texto.split(/[,.]/)[0].slice(0, 40)
    $('#detalhe').scrollTop = 0
  }
  $('#dIntensidade').value = i.intensidade || ''
  $('#dCores').hidden = Object.keys(i.movimentos).length > 0
  const falta = !feitas4(i)
  $('#criarDirecoes').hidden = !falta
  $('#refazDirecoes').hidden = falta
  $('#dMovimentos').hidden = falta
  $('#dSalvo').textContent = i.salvo
    ? `Salvo como ${i.salvo}`
    : 'Salva uma folha por movimento, com uma linha por direção, e um GIF.'
  const parecidos = itens.filter(x => x.linha === i.linha).length
  $('#verLinha').textContent = `Ver os ${parecidos}`
  $('#verLinha').hidden = parecidos < 2 || soDaLinha === i.linha
  escolher(mov)
  mostrar()
}
function escolher(m) {
  mov = m
  const i = atual,
    feito = i.movimentos[m],
    info = movimentosDe(i).find(x => x.id === m)
  $('#movimentos').replaceChildren(
    ...[{ id: 'parado', nome: 'Parado' }, ...movimentosDe(i), { id: 'outro', nome: 'Inventar outro' }].map(x => {
      const b = el('button', { textContent: x.nome, className: i.movimentos[x.id] ? 'pronto' : '' })
      b.dataset.id = x.id
      marcar(b, x.id === m)
      b.onclick = () => escolher(x.id)
      return b
    }),
  )
  $('#inventar').hidden = m !== 'outro'
  $('#animar').hidden = m === 'parado' || !!feito
  const semVideo = !cfg.video_pronto
  $('#animar').disabled = semVideo
  $('#animar').textContent =
    m === 'outro' ? 'Fazer o movimento' : `Fazer ${info?.nome.toLowerCase()} nas ${cfg.direcoes.length} direções`
  $('#dicaMovimento').textContent =
    semVideo && m !== 'parado'
      ? 'Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".'
      : feito
        ? 'Alguma direção saiu ruim? Refaça só ela.'
        : m === 'parado'
          ? 'Escolha um movimento para animar.'
          : 'Leva alguns minutos. Dá para fazer outras coisas enquanto espera, menos jogar.'
  $('#refazMovimento').replaceChildren(
    ...(feito
      ? desenhadas().map(d => {
          const b = el('button', {
            textContent: (feito.direcoes.includes(d.id) ? 'Refazer ' : 'Fazer ') + d.nome.toLowerCase(),
          })
          b.disabled = !cfg.video_pronto
          b.onclick = tentar(() => pedirMovimento({ movimento: m, direcoes: [d.id] }))
          return b
        })
      : []),
  )
  $('#rastro').hidden = !i.cortam?.includes(m)
  $('#rastro').textContent = feito?.rastro ? 'Tirar o rastro da arma' : 'Pôr o rastro da arma'
  montarVistas()
}
function montarVistas() {
  const i = atual,
    n = i.tela,
    k = Math.max(1, Math.floor(172 / n)),
    m = i.movimentos[mov]
  const novas = [],
    quadros = cfg.direcoes.map(d => {
      const cap = el('figcaption', { textContent: d.nome })
      if (!i.direcoes.includes(d.id)) return el('figure', { className: 'falta' }, cap, 'Ainda não criada')
      const c = el('canvas', { width: n, height: n })
      c.style.width = c.style.height = n * k + 'px'
      c.setAttribute('aria-label', `${i.texto}, ${d.nome.toLowerCase()}`)
      const anda = m?.direcoes.includes(d.id),
        s = el('img', { src: img(i, anda ? `${mov}-${d.id}` : d.id) })
      novas.push({ c, s, n, q: anda ? m.quadros : 1 })
      return el('figure', {}, cap, c)
    })
  // só troca quando as imagens novas já chegaram, para a cena não piscar
  const vez = ++trocas
  Promise.allSettled(novas.map(v => v.s.decode())).then(() => {
    if (vez === trocas && atual) {
      vistas = novas
      $('#vistas').replaceChildren(...quadros)
      pintar()
    }
  })
}
function pintar() {
  for (const v of vistas)
    if (v.s.complete && v.s.naturalWidth) {
      const x = v.c.getContext('2d')
      x.clearRect(0, 0, v.n, v.n)
      x.drawImage(v.s, -(quadro % v.q) * v.n, 0)
    }
}
;(function girar() {
  quadro++
  pintar()
  const m = atual?.movimentos[mov]
  setTimeout(girar, m?.tempos?.[quadro % m.quadros] || m?.ms || 120)
})()
async function pedirMovimento(p) {
  await api(P(`/${atual.id}/movimento`), p)
  recado('Pedido na fila.')
}
$('#dIntensidade').onchange = tentar(async () => {
  abrir(await api(P(`/${atual.id}/cores`), { intensidade: $('#dIntensidade').value }))
  carregar()
})
$('#rastro').onclick = tentar(async () => {
  await api(P(`/${atual.id}/rastro`), { movimento: mov, ligado: !atual.movimentos[mov].rastro })
  await carregar()
})
$('#animar').onclick = tentar(async () => {
  const p = { movimento: mov, direcoes: desenhadas().map(d => d.id) }
  if (mov === 'outro') {
    p.movimento = $('#mNome').value.trim()
    p.texto = $('#mTexto').value.trim()
    if (!p.movimento || p.texto.length < 2) throw Error('Dê um nome ao movimento e diga o que ele faz.')
  }
  await pedirMovimento(p)
})
const pedirDirecoes = d => api(P(`/${atual.id}/direcoes`), { direcoes: d }).then(() => recado('Pedido na fila.'))
$('#criarDirecoes').onclick = tentar(() =>
  pedirDirecoes(
    desenhadas()
      .map(d => d.id)
      .filter(d => !atual.direcoes.includes(d)),
  ),
)
$('#gerar').onclick = tentar(async () => {
  const texto = $('#texto').value.trim()
  if (texto.length < 2) {
    $('#texto').focus()
    throw Error('Escreva quem você quer criar.')
  }
  await api(P(''), { texto, corpo, px: +$('#px').value, quantas: +$('#quantas').value, ...escolhas(), imagem })
  recado('Pedido na fila.')
})
$('#texto').onkeydown = e => {
  if (e.key === 'Enter' && e.ctrlKey) $('#gerar').click()
}
// Outros da mesma linha
const nomesDaLinha = () =>
  $('#lTextos')
    .value.split('\n')
    .map(t => t.trim())
    .filter(Boolean)
const contarLinha = () => {
  const n = nomesDaLinha().length * $('#lQuantas').value
  $('#lCriar').textContent = n ? `Criar ${n} ${n > 1 ? 'desenhos' : 'desenho'}` : 'Criar'
  $('#lCriar').disabled = !n
}
$('#abrirLinha').onclick = () => {
  $('#lTextos').value = ''
  $('#lMarcaVestir').hidden = !atual.gente
  $('#lVestir').checked = false
  contarLinha()
  $('#dlgLinha').showModal()
}
$('#lTextos').oninput = $('#lQuantas').onchange = contarLinha
$('#lVoltar').onclick = () => $('#dlgLinha').close()
$('#lIdeias').onclick = tentar(async () => {
  $('#lTextos').value = (await api(P(`/${atual.id}/ideias`))).join('\n')
  contarLinha()
})
$('#dlgLinha form').onsubmit = tentar(async e => {
  e.preventDefault()
  const comum = [$('#lComum').value.trim(), $('#lVestir').checked && cfg.para_vestir].filter(Boolean).join(', ')
  await api(P(`/${atual.id}/linha`), { textos: nomesDaLinha(), comum, quantas: +$('#lQuantas').value })
  $('#dlgLinha').close()
  verLinha(atual.linha)
  recado('Pedido na fila.')
})
function verLinha(linha) {
  soDaLinha = linha
  if (atual) abrir(atual)
  else mostrar()
}
$('#verLinha').onclick = () => verLinha(atual.linha)
$('#todos').onclick = () => verLinha(null)
$('#escolher').onclick = () => $('#arquivo').click()
$('#arquivo').onchange = tentar(async e => {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  imagem = await lerArquivo(f)
  $('#tirar').hidden = false
  $('#dicaImagem').textContent = `Usando ${f.name}. O personagem será redesenhado a partir dela.`
})
$('#tirar').onclick = () => {
  imagem = null
  $('#tirar').hidden = true
  $('#dicaImagem').textContent = 'Opcional. Serve um desenho seu, visto de frente.'
}
$('#salvar').onclick = tentar(async () => {
  const nome = $('#dSalvar').value.trim()
  if (!nome) throw Error('Dê um nome ao personagem.')
  const m = await api(P(`/${atual.id}/salvar`), { nome })
  await carregar()
  recado('Salvo como ' + m.salvo)
})
$('#descartar').onclick = tentar(async () => {
  const id = atual.id
  await api(P(`/${id}/descartar`), {})
  fechar()
  await carregar()
  recado(
    'Descartado.',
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
  cfg = await api('personagens')
  projetos = await api('projetos')
  if (!projetos.length) {
    location.href = '/'
    return
  }
  montarEscolhas(geral)
  $('#px').append(...cfg.tamanhos.map(t => el('option', { value: t.px, textContent: `${t.nome}, ${t.px} px` })))
  $('#corpos').append(
    ...cfg.corpos.map(c => {
      const b = el('button', { textContent: c.nome })
      b.onclick = () => {
        corpo = c.id
        $('#px').value = c.px
        $('#corpos').childNodes.forEach(x => marcar(x, x === b))
      }
      return b
    }),
  )
  $('#corpos').firstChild.click()
  for (const lista of ['#quantas', '#lQuantas'])
    for (let n = 1; n <= geral.tentativas_max; n++) $(lista).append(el('option', { value: n, textContent: n }))
  $('#quantas').value = cfg.tentativas_padrao
  for (const d of desenhadas().filter(d => d.id !== 'baixo')) {
    const b = el('button', { textContent: 'Refazer ' + d.nome.toLowerCase() })
    b.onclick = tentar(() => pedirDirecoes([d.id]))
    $('#refazDirecoes .opcoes').append(b)
  }
  let ultimo
  try {
    ultimo = localStorage.projeto
  } catch {}
  await abrirProjeto(ultimo)
  abrirDoEndereco()
  olhar()
})().catch(e => {
  $('#aviso').style.display = 'block'
  $('#aviso').textContent = e.message
})
