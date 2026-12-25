let projetos = [],
  proj = null,
  itens = [], // as cenas
  acervo = [],
  escolhidos = new Set(),
  marcadas = new Set(),
  peca = null, // a peça escolhida: { cena, n }
  voltas = [] // como as cenas estavam antes de cada mudança
const VOLTAS_MAX = 50
const P = (r = '') => `p/${proj.id}/cenas${r}`,
  chave = i => i.tipo + '/' + i.id,
  dosEscolhidos = () => [...escolhidos].map(k => ({ tipo: k.split('/')[0], id: k.split('/')[1] })),
  cenaDe = id => itens.find(c => c.id === id),
  varias = (n, um, muitos) => (n === 1 ? um : muitos)

function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  itens = []
  acervo = []
  voltas = []
  peca = null
  escolhidos.clear()
  marcadas.clear()
  $('#busca').value = ''
  return carregar()
}
async function carregar() {
  const de = proj.id,
    primeira = !itens.length,
    [cenas, b] = await Promise.all([api(P()), api(`p/${de}/biblioteca`)])
  if (proj.id !== de) return
  itens = cenas
  if (primeira) itens.forEach(c => marcadas.add(c.id))
  acervo = b.itens.filter(i => i.tipo !== 'cenas')
  const antes = $('#pasta').value
  $('#pasta').replaceChildren(
    el('option', { value: 'tudo', textContent: 'Tudo' }),
    el('option', { value: 'favoritos', textContent: 'Favoritos' }),
    ...b.pastas.map(p => el('option', { value: 'p:' + p, textContent: p })),
  )
  $('#pasta').value = antes
  if (!$('#pasta').value) $('#pasta').value = 'tudo'
  mostrar()
}
function mostrar() {
  mostrarAcervo()
  mostrarBotoes()
  mostrarCenas()
}

// Lado esquerdo: o que dá para colocar
function mostrarAcervo() {
  const v = $('#pasta').value,
    busca = semAcento($('#busca').value.trim()),
    lista = acervo.filter(
      i =>
        (v === 'tudo' || (v === 'favoritos' ? i.favorito : 'p:' + i.pasta === v)) && semAcento(i.texto).includes(busca),
    )
  $('#miniaturas').replaceChildren(
    ...(lista.length ? lista.map(miniatura) : [el('p', { className: 'dica', textContent: 'Nenhum item aqui.' })]),
  )
}
function miniatura(i) {
  const im = el('img', { alt: '', loading: 'lazy', onload: () => ampliar(im, 80), src: imagemDe(i) }),
    b = el('button', { title: i.texto }, im)
  b.setAttribute('aria-label', i.texto)
  marcar(b, escolhidos.has(chave(i)))
  b.onclick = () => {
    if (!escolhidos.delete(chave(i))) escolhidos.add(chave(i))
    marcar(b, escolhidos.has(chave(i)))
    mostrarBotoes()
  }
  return b
}
function mostrarBotoes() {
  const n = escolhidos.size,
    c = marcadas.size
  $('#colocar').textContent = c > 1 ? `Colocar nas ${c} cenas marcadas` : 'Colocar na cena marcada'
  $('#colocar').disabled = !n || !c
  $('#comecar').textContent = n > 1 ? `Começar ${n} cenas, uma com cada` : 'Começar uma cena com ele'
  $('#comecar').disabled = !n
  $('#dica').textContent = !itens.length
    ? 'Para começar, escolha uma mesa, uma estante ou qualquer outro objeto que vá ficar embaixo.'
    : 'O mesmo item entra em todas as cenas marcadas, sem gerar nada de novo.'
  const todas = itens.length > 0 && c === itens.length
  $('#marcarTodas').textContent = todas ? 'Desmarcar todas' : 'Marcar todas'
  $('#marcarTodas').hidden = itens.length < 2
  $('#desfazer').disabled = !voltas.length
  $('#filtro span').textContent = itens.length ? `${itens.length} ${varias(itens.length, 'cena', 'cenas')}` : ''
}

// Lado direito: as cenas
function mostrarCenas() {
  $('#cenas').replaceChildren(
    ...(itens.length
      ? itens.map(cartaoDaCena)
      : [
          el(
            'div',
            { className: 'vazio' },
            el('b', { textContent: 'Nenhuma cena ainda' }),
            'Escolha ao lado o que vai ficar embaixo, como uma mesa, e comece uma cena com ele. Depois coloque o resto em cima.',
          ),
        ]),
  )
}
function trocarCartao(c) {
  const velho = document.getElementById('cena-' + c.id)
  if (velho) velho.replaceWith(cartaoDaCena(c))
}
function cartaoDaCena(c) {
  const palco = el('div', { className: 'chao' }),
    marca = el('input', { type: 'checkbox', checked: marcadas.has(c.id) }),
    nome = el('input', { type: 'text', value: c.texto, maxLength: 60, className: 'nomeDaCena' }),
    cartao = el('section', { className: 'cenaAberta', id: 'cena-' + c.id }, palco)
  marca.setAttribute('aria-label', 'Marcar ' + c.texto)
  nome.setAttribute('aria-label', 'Nome da cena')
  cartao.classList.toggle('marcada', marca.checked)
  marca.onchange = () => {
    if (marca.checked) marcadas.add(c.id)
    else marcadas.delete(c.id)
    cartao.classList.toggle('marcada', marca.checked)
    mostrarBotoes()
  }
  nome.onchange = tentar(async () => {
    const n = nome.value.trim()
    if (!n) nome.value = c.texto
    else guardar(await api(P(`/${c.id}/nome`), { nome: n }))
  })
  palco.style.aspectRatio = `${c.largura} / ${c.altura}`
  palco.style.maxWidth = c.largura * 3 + 'px'
  palco.append(...c.pecas.map((_, n) => pecaNaTela(c, n, palco)))
  palco.onpointerdown = e => {
    if (e.target !== palco || peca?.cena !== c.id) return
    peca = null
    trocarCartao(c)
  }
  cartao.append(
    el(
      'div',
      { className: 'linhaDaCena' },
      marca,
      nome,
      botao('Salvar', () => salvar(c)),
      botao('Descartar', () => descartar(c)),
    ),
    ferramentas(c),
    el('p', { className: 'dica', textContent: c.salvo ? `Salva em ${c.salvo}, com as peças separadas.` : '' }),
  )
  return cartao
}
const botao = (texto, f, desligado = false) =>
  el('button', { textContent: texto, onclick: tentar(f), disabled: desligado })
function ferramentas(c) {
  const n = peca?.cena === c.id ? peca.n : -1
  if (!c.pecas[n])
    return el('p', { className: 'dica', textContent: 'Clique em uma peça para mover, espelhar ou tirar.' })
  const trocar = para => {
    const p = [...c.pecas]
    p.splice(para, 0, ...p.splice(n, 1))
    return mudar(c, p, para)
  }
  return el(
    'div',
    { className: 'opcoes' },
    botao('Para trás', () => trocar(n - 1), n === 0),
    botao('Para a frente', () => trocar(n + 1), n === c.pecas.length - 1),
    botao('Espelhar', () => mudar(c, com(c, n, { espelhada: !c.pecas[n].espelhada }), n)),
    botao('Repetir', () =>
      mudar(c, [...c.pecas, { ...c.pecas[n], x: c.pecas[n].x + 8, y: c.pecas[n].y + 3 }], c.pecas.length),
    ),
    botao('Tirar', () => tirar(c, n)),
  )
}
const com = (c, n, novo) => c.pecas.map((p, k) => (k === n ? { ...p, ...novo } : p))
const tirar = (c, n) =>
  mudar(
    c,
    c.pecas.filter((_, k) => k !== n),
    null,
  )
function pecaNaTela(c, n, palco) {
  const p = c.pecas[n],
    escolhida = peca?.cena === c.id && peca.n === n,
    im = el('img', { src: `/api/${P(`/${c.id}/${p.imagem}`)}.png?v=1`, alt: '', draggable: false }),
    b = el('button', { className: 'peca' }, im),
    por = (x, y) => {
      b.style.left = (x / c.largura) * 100 + '%'
      b.style.top = (y / c.altura) * 100 + '%'
    }
  b.style.width = (p.largura / c.largura) * 100 + '%'
  b.style.height = (p.altura / c.altura) * 100 + '%'
  if (p.espelhada) im.style.transform = 'scaleX(-1)'
  por(p.x, p.y)
  marcar(b, escolhida)
  b.setAttribute('aria-label', p.nome)
  let pega = null
  b.onpointerdown = e => {
    if (e.button) return
    pega = { x: e.clientX, y: e.clientY, px: p.x, py: p.y, escala: palco.clientWidth / c.largura }
    b.setPointerCapture(e.pointerId)
  }
  b.onpointermove = e => {
    if (!pega) return
    pega.px = p.x + Math.round((e.clientX - pega.x) / pega.escala)
    pega.py = p.y + Math.round((e.clientY - pega.y) / pega.escala)
    por(pega.px, pega.py)
  }
  b.onpointercancel = () => {
    pega = null
    por(p.x, p.y)
  }
  b.onpointerup = tentar(async () => {
    if (!pega) return
    const { px, py } = pega
    pega = null
    if (px !== p.x || py !== p.y) await mudar(c, com(c, n, { x: px, y: py }), n)
    else escolher(c, n)
  })
  // o clique do mouse já foi tratado acima; este é o Enter do teclado
  b.onclick = e => e.detail === 0 && escolher(c, n)
  b.onkeydown = tentar(async e => {
    const passo = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]
    if (!passo && e.key !== 'Delete') return
    e.preventDefault()
    if (passo) await mudar(c, com(c, n, { x: p.x + passo[0], y: p.y + passo[1] }), n)
    else await tirar(c, n)
  })
  return b
}
function escolher(c, n) {
  const antes = peca && cenaDe(peca.cena)
  peca = n === null ? null : { cena: c.id, n }
  if (antes && antes.id !== c.id) trocarCartao(antes)
  trocarCartao(cenaDe(c.id))
  if (peca) document.querySelector(`#cena-${c.id} .peca[aria-pressed=true]`)?.focus()
}

// Mudanças
function guardar(nova) {
  itens = itens.map(c => (c.id === nova.id ? nova : c))
  trocarCartao(nova)
}
function lembrar(cenas) {
  voltas.push(cenas.map(c => ({ id: c.id, pecas: c.pecas })))
  voltas = voltas.slice(-VOLTAS_MAX)
}
async function mudar(c, pecas, n) {
  const nova = await api(P(`/${c.id}/pecas`), { pecas })
  lembrar([c])
  itens = itens.map(x => (x.id === nova.id ? nova : x))
  escolher(nova, n)
  mostrarBotoes()
}
async function salvar(c) {
  guardar(await api(P(`/${c.id}/salvar`), { nome: c.texto }))
  recado('Cena salva. A imagem inteira e as peças separadas estão na pasta dos salvos.')
}
async function descartar(c) {
  await api(P(`/${c.id}/descartar`), {})
  marcadas.delete(c.id)
  await carregar()
  recado(
    'Cena descartada.',
    tentar(async () => {
      await api(P(`/${c.id}/descartar?voltar=true`), {})
      await carregar()
    }),
  )
}
async function comecar(lista) {
  const novas = await api(P(), { itens: lista })
  marcadas = new Set(novas.map(c => c.id))
  escolhidos.clear()
  peca = null
  await carregar()
}
// Usado pela biblioteca, para mostrar uma cena aberta lá.
function abrir(c) {
  marcadas = new Set([c.id])
  mostrar()
  document.getElementById('cena-' + c.id).scrollIntoView({ block: 'center' })
}

$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#pasta').onchange = mostrarAcervo
$('#busca').oninput = mostrarAcervo
$('#vazia').onclick = tentar(() => comecar([]))
$('#comecar').onclick = tentar(() => comecar(dosEscolhidos()))
$('#colocar').onclick = tentar(async () => {
  const cenas = itens.filter(c => marcadas.has(c.id)),
    novas = await api(P('/colocar'), { cenas: cenas.map(c => c.id), itens: dosEscolhidos() })
  lembrar(cenas)
  itens = itens.map(c => novas.find(x => x.id === c.id) || c)
  escolhidos.clear()
  peca = null
  mostrar()
})
$('#marcarTodas').onclick = () => {
  marcadas = new Set(marcadas.size === itens.length ? [] : itens.map(c => c.id))
  mostrarBotoes()
  mostrarCenas()
}
$('#desfazer').onclick = tentar(async () => {
  const antes = voltas.pop().filter(v => cenaDe(v.id))
  peca = null
  const novas = await Promise.all(antes.map(v => api(P(`/${v.id}/pecas`), { pecas: v.pecas })))
  itens = itens.map(c => novas.find(x => x.id === c.id) || c)
  mostrar()
})
$('#abrirSalvos').onclick = tentar(async () =>
  recado('Os salvos ficam em ' + (await api(`p/${proj.id}/abrir-pasta`, {})).pasta),
)
;(async () => {
  projetos = await api('projetos')
  if (!projetos.length) {
    location.href = '/'
    return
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
