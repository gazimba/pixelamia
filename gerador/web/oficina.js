// Um personagem de cada vez: as direções, os movimentos, a roupa e a exportação.
let cfg,
  projetos = [],
  proj = null,
  itens = [],
  atual = null,
  etapa = 'direcoes',
  vista = 'baixo',
  mov = 'parado',
  quadro = 0,
  telas = [], // os desenhos à vista: {c: canvas, s: folha de quadros, n: lado, q: quantos quadros}
  trocas = 0,
  pintura = [], // a parte marcada para corrigir: círculos [x, y, raio], com o lado do desenho valendo 1
  pincel = 0.06,
  ultimaCorrecao = null // o último pedido de correção, para tentar de novo
const ETAPAS = { direcoes: 'Direções', movimentos: 'Movimentos', equipar: 'Equipar', salvar: 'Salvar' },
  PINCEIS = { Pequeno: 0.03, Médio: 0.06, Grande: 0.11 },
  MIUDA = 84, // lado das vistas pequenas
  P = r => `p/${proj.id}/personagens${r}`,
  img = (i, a) => `/api/${P('/' + i.id)}/${a}.png?v=${i.versao}`,
  direcao = id => cfg.direcoes.find(d => d.id === id),
  desenhadas = () => cfg.direcoes.filter(d => !d.espelho),
  completo = i => i.direcoes.length === cfg.direcoes.length

function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  itens = []
  atual = null
  return carregar()
}
async function carregar() {
  const de = proj.id,
    n = await api(P(''))
  if (proj.id !== de) return
  itens = n
  const procurado = atual?.id || location.hash.slice(1),
    achado = itens.find(i => i.id === procurado) || itens[0]
  $('#vazio').hidden = !!achado
  $('#mesa').hidden = $('#detalhe').hidden = !achado
  if (!achado) atual = null
  else if (achado.id !== atual?.id || achado.versao !== atual.versao || achado.salvo !== atual.salvo) abrir(achado)
  if ($('#dlgEscolher').open) mostrarEscolha()
}
// A janela com todos os personagens do projeto, dos mais novos para os mais velhos.
function mostrarEscolha() {
  const busca = semAcento($('#eBusca').value.trim()),
    achados = itens.filter(i => semAcento(i.texto).includes(busca))
  $('#escolha').replaceChildren(
    ...(achados.length
      ? achados.map(i => {
          const b = cartao({ ...i, tipo: 'personagens', animado: Object.keys(i.movimentos).length > 0 })
          marcar(b, i.id === atual?.id)
          b.onclick = () => {
            $('#dlgEscolher').close()
            abrir(i)
          }
          return b
        })
      : [el('p', { textContent: 'Nenhum personagem com esse nome.' })]),
  )
}
function abrir(i) {
  const outro = atual?.id !== i.id
  atual = i
  if (outro) {
    history.replaceState(null, '', '#' + i.id)
    mov = 'parado'
    vista = 'baixo'
    $('#vistas').replaceChildren()
    $('#palco').replaceChildren()
    $('#dSalvar').value = i.texto.split(/[,.]/)[0].slice(0, 40)
    $('#roupa').value = $('#cTexto').value = ''
    ultimaCorrecao = null
    irPara('direcoes')
  }
  $('#dNome').textContent = i.texto
  mostrarDirecoes()
  mostrarMovimentos()
  mostrarEquipar()
  mostrarSalvar()
  montarVistas()
}

// As quatro etapas ao lado
function irPara(e) {
  etapa = e
  $('#etapas').childNodes.forEach(b => marcar(b, b.dataset.id === (e === 'corrigir' ? 'direcoes' : e)))
  document.querySelectorAll('[data-etapa]').forEach(s => (s.hidden = s.dataset.etapa !== e))
  $('#detalhe').scrollTop = 0
  porTelaDePintar()
}
function mostrarDirecoes() {
  const i = atual
  $('#estados').replaceChildren(
    ...cfg.direcoes.map(d => {
      const feita = i.direcoes.includes(d.id),
        aviso = (i.avisos?.[d.id] || []).join(', ')
      return el(
        'li',
        { className: aviso ? 'olhar' : feita ? 'pronto' : '' },
        el('strong', { textContent: d.nome }),
        el('span', { textContent: aviso ? `Olhe de novo: ${aviso}` : feita ? 'Pronta' : 'Falta criar' }),
      )
    }),
  )
  $('#criarDirecoes').hidden = completo(i)
  $('#corrigido').hidden = !i.desfaz
  $('#tentarDeNovo').hidden = !ultimaCorrecao
  $('#dIntensidade').value = i.intensidade || ''
  $('#dCores').hidden = Object.keys(i.movimentos).length > 0
}
function movimentosDe(i) {
  // o golpe do corpo Realista ainda erra os braços: até acertar, só aparece em quem já tem um pronto
  const m = cfg.movimentos.filter(x => (!x.guia || i.maos_livres) && !x.fora_da_tela?.includes(i.corpo))
  for (const [id, x] of Object.entries(i.movimentos)) if (!m.some(y => y.id === id)) m.push({ id, ...x })
  return m
}
function dicaDoMovimento(feito) {
  if (!cfg.video_pronto && mov !== 'parado')
    return 'Falta o modelo que faz os movimentos. Feche o programa e abra "Instalar personagens.bat".'
  const olhar = Object.entries(feito?.olhar || {})
  if (olhar.length) {
    const onde = olhar.map(([d, quadros]) => {
      const nome = cfg.direcoes.find(x => x.id === d).nome.toLowerCase()
      return `${nome} (${quadros.length > 1 ? 'quadros' : 'quadro'} ${quadros.join(', ')})`
    })
    return `Olhe de novo: o corpo parece errado em ${onde.join(' e ')}. Clique na direção e depois em Refazer.`
  }
  if (feito) return 'Alguma direção saiu ruim? Clique nela e depois em Refazer.'
  if (mov === 'parado') return 'Escolha um movimento para animar.'
  return 'Leva alguns minutos. Dá para fazer outras coisas enquanto espera, menos jogar.'
}
function mostrarMovimentos() {
  const i = atual,
    feito = i.movimentos[mov],
    lista = movimentosDe(i),
    tinhaFoco = $('#movimentos').contains(document.activeElement)
  $('#faltamDirecoes').hidden = completo(i)
  $('#dMovimentos').hidden = !completo(i)
  $('#movimentos').replaceChildren(
    ...[{ id: 'parado', nome: 'Parado' }, ...lista, { id: 'outro', nome: 'Inventar outro' }].map(x => {
      const b = el('button', { textContent: x.nome, className: i.movimentos[x.id] ? 'pronto' : '' })
      b.dataset.id = x.id
      marcar(b, x.id === mov)
      b.onclick = () => {
        mov = x.id
        mostrarMovimentos()
        montarVistas()
      }
      return b
    }),
  )
  if (tinhaFoco) $(`#movimentos [data-id="${mov}"]`).focus()
  $('#inventar').hidden = mov !== 'outro'
  $('#animar').hidden = mov === 'parado' || !!feito
  $('#animar').disabled = !cfg.video_pronto
  $('#animar').textContent =
    mov === 'outro'
      ? 'Fazer o movimento'
      : `Fazer ${lista.find(x => x.id === mov)?.nome.toLowerCase()} nas ${cfg.direcoes.length} direções`
  $('#dicaMovimento').textContent = dicaDoMovimento(feito)
  $('#rastro').hidden = !i.cortam?.includes(mov)
  $('#rastro').textContent = feito?.rastro ? 'Tirar o rastro da arma' : 'Pôr o rastro da arma'
}
function mostrarEquipar() {
  const { gente, liso } = atual
  $('#formRoupa').hidden = !gente || liso
  $('#armas').hidden = liso
  $('#semRoupa').hidden = gente && !liso
  $('#semRoupa').textContent = liso
    ? 'Por enquanto, trocar roupa e armas só funciona em personagens de pixel art.'
    : 'Só dá para trocar a roupa de gente.'
}
function mostrarSalvar() {
  const parecidos = itens.filter(x => x.linha === atual.linha).length
  $('#dSalvo').textContent = atual.salvo
    ? `Salvo como ${atual.salvo}`
    : 'Vai uma folha por movimento, com uma linha por direção, e um GIF.'
  $('#verLinha').textContent = `Ver os ${parecidos}`
  $('#verLinha').hidden = parecidos < 2
}

// O desenho grande e as vistas pequenas
// Pixel art só cresce em múltiplos inteiros; o desenho liso é maior que o quadro e encolhe.
const vezes = (i, espaco) => (i.liso ? espaco / i.tela : Math.max(1, Math.floor(espaco / i.tela)))
const medir = (c, i, espaco) => (c.style.width = c.style.height = i.tela * vezes(i, espaco) + 'px')
function umDesenho(d) {
  const i = atual,
    n = i.tela,
    m = i.movimentos[mov],
    anda = m?.direcoes.includes(d.id),
    c = el('canvas', { width: n, height: n })
  return { c, s: el('img', { src: img(i, anda ? `${mov}-${d.id}` : d.id) }), n, q: anda ? m.quadros : 1 }
}
function montarVistas() {
  const i = atual,
    tem = d => i.direcoes.includes(d.id),
    novas = [],
    por = d => {
      const t = umDesenho(d)
      novas.push(t)
      return t.c
    },
    miuda = c => (medir(c, i, MIUDA), c),
    botoes = cfg.direcoes.map(d => {
      const b = el(
        'button',
        {},
        tem(d) ? miuda(por(d)) : el('i', { textContent: '+' }),
        el('span', { textContent: d.nome }),
      )
      b.dataset.id = d.id
      marcar(b, d.id === vista)
      b.onclick = () => {
        if (vista !== d.id) pintura = []
        vista = d.id
        montarVistas()
      }
      return b
    }),
    d = direcao(vista),
    palco = $('#palco'),
    grande = tem(d) ? por(d) : el('p', { textContent: `${d.nome}: ainda não criada.` })
  if (tem(d)) {
    grande.setAttribute('role', 'img')
    grande.setAttribute('aria-label', `${i.texto}, ${d.nome.toLowerCase()}`)
  }
  mostrarRefazer(d)
  $('#abrirCorrecao').hidden = !tem(d)
  $('#dicaCorrecao').textContent = dicaDaCorrecao()
  // só troca quando as imagens novas já chegaram, para o desenho não piscar
  const vez = ++trocas
  Promise.allSettled(novas.map(t => t.s.decode())).then(() => {
    if (vez !== trocas || !atual) return
    telas = novas
    const tinhaFoco = $('#vistas').contains(document.activeElement)
    $('#mesa').classList.toggle('liso', i.liso)
    $('#vistas').replaceChildren(...botoes)
    palco.replaceChildren(grande, el('figcaption', { textContent: d.nome }))
    if (tem(d)) medir(grande, i, Math.min(palco.clientHeight, palco.clientWidth) - 24)
    porTelaDePintar()
    if (tinhaFoco) $(`#vistas [data-id=${vista}]`).focus()
    pintar()
  })
}
// A vista espelhada é refeita pela irmã dela. A frente parada é o original e não se refaz.
function mostrarRefazer(d) {
  const m = atual.movimentos[mov],
    base = d.espelho || d.id,
    nomes = [direcao(base), ...cfg.direcoes.filter(x => x.espelho === base)].map(x => x.nome.toLowerCase()),
    pronta = (m || atual).direcoes.includes(d.id),
    b = $('#refazer')
  b.hidden = etapa === 'corrigir' || (m ? !cfg.video_pronto : base === 'baixo' || !pronta)
  b.textContent = `${pronta ? 'Refazer' : 'Fazer'} ${m ? m.nome.toLowerCase() + ', ' : ''}${nomes.join(' e ')}`
  b.onclick = tentar(() =>
    m ? pedir('movimento', { movimento: mov, direcoes: [base] }) : pedir('direcoes', { direcoes: [base] }),
  )
}
function pintar() {
  for (const t of telas) {
    const x = t.c.getContext('2d')
    x.clearRect(0, 0, t.n, t.n)
    if (t.s.naturalWidth) x.drawImage(t.s, -(quadro % t.q) * t.n, 0)
  }
}
;(function girar() {
  quadro++
  pintar()
  const m = atual?.movimentos[mov]
  setTimeout(girar, m?.tempos?.[quadro % m.quadros] || m?.ms || 120)
})()
addEventListener('resize', () => atual && montarVistas())

// Corrigir só um pedaço: uma folha transparente por cima do desenho grande, onde a pessoa pinta
function porTelaDePintar() {
  const velha = $('#pintar'),
    grande = $('#palco canvas:not(#pintar)'),
    tinhaFoco = document.activeElement === velha
  velha?.remove()
  if (etapa !== 'corrigir' || !grande) return
  const lado = parseFloat(grande.style.width),
    c = el('canvas', { id: 'pintar', width: lado, height: lado, tabIndex: 0 }),
    aqui = { x: 0.5, y: 0.5 }
  c.setAttribute('role', 'application')
  c.setAttribute('aria-label', 'Área de pintar. As setas movem o pincel e a barra de espaço pinta.')
  const mostrar = () => mostrarPintura(c, aqui)
  const ir = (x, y, pintando) => {
    x = Math.min(1, Math.max(0, x))
    y = Math.min(1, Math.max(0, y))
    // num movimento rápido, preenche o caminho entre um ponto e outro
    const passos = pintando ? Math.max(1, Math.ceil(Math.hypot(x - aqui.x, y - aqui.y) / (pincel / 2))) : 0
    for (let k = 1; k <= passos; k++) por(aqui.x + ((x - aqui.x) * k) / passos, aqui.y + ((y - aqui.y) * k) / passos)
    Object.assign(aqui, { x, y })
    mostrar()
  }
  const por = (x, y) => {
    const [ax, ay, ar] = pintura.at(-1) || [9, 9]
    if (ar !== pincel || Math.hypot(ax - x, ay - y) > pincel / 4) pintura.push([x, y, pincel])
  }
  const onde = e => {
    const r = c.getBoundingClientRect()
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]
  }
  c.onpointerdown = e => {
    c.setPointerCapture(e.pointerId)
    ir(...onde(e))
    por(aqui.x, aqui.y)
    mostrar()
  }
  c.onpointermove = e => ir(...onde(e), e.buttons & 1)
  c.onkeydown = e => {
    const anda = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]
    if (!anda && e.key !== ' ') return
    e.preventDefault()
    if (anda) ir(aqui.x + (anda[0] * pincel) / 2, aqui.y + (anda[1] * pincel) / 2, e.shiftKey)
    else por(aqui.x, aqui.y)
    mostrar()
  }
  $('#palco').append(c)
  if (tinhaFoco) c.focus()
  mostrar()
}
function mostrarPintura(c, aqui) {
  const x = c.getContext('2d'),
    n = c.width,
    bola = (px, py, r) => {
      x.beginPath()
      x.arc(px * n, py * n, r * n, 0, 7)
    }
  x.clearRect(0, 0, n, n)
  x.fillStyle = '#ff3d9a'
  for (const p of pintura) {
    bola(...p)
    x.fill()
  }
  x.lineWidth = 3
  for (const [cor, sobra] of [
    ['#1c1a24', 0],
    ['#fff', 3 / n],
  ]) {
    x.strokeStyle = cor
    bola(aqui.x, aqui.y, pincel + sobra)
    x.stroke()
  }
}
function escolherPincel(raio) {
  pincel = raio
  $('#pinceis').childNodes.forEach(b => marcar(b, +b.dataset.raio === raio))
  porTelaDePintar()
}
function abrirCorrecao() {
  mov = 'parado'
  pintura = []
  irPara('corrigir')
  mostrarMovimentos()
  montarVistas()
}
function dicaDaCorrecao() {
  const animada = Object.values(atual.movimentos).some(m => m.direcoes.includes(vista))
  if (animada) return 'Os movimentos desta direção precisam ser feitos de novo depois. Dá para desfazer.'
  return 'Muda só a direção que está na tela. Dá para desfazer.'
}
async function corrigir(corpo) {
  await pedir('correcao', corpo)
  ultimaCorrecao = corpo
  irPara('direcoes')
  montarVistas()
}
const desfazer = async () => {
  await api(P(`/${atual.id}/correcao/desfazer`), {})
  await carregar()
}
$('#abrirCorrecao').onclick = abrirCorrecao
$('#sairDaCorrecao').onclick = () => {
  irPara('direcoes')
  montarVistas()
}
$('#limparMarca').onclick = () => {
  pintura = []
  porTelaDePintar()
}
$('#formCorrecao').onsubmit = tentar(async e => {
  e.preventDefault()
  const texto = $('#cTexto').value.trim()
  if (!pintura.length) throw Error('Pinte no desenho a parte que quer mudar.')
  if (texto.length < 2) throw Error('Escreva o que deve aparecer na parte pintada.')
  await corrigir({ direcao: vista, marca: pintura, texto })
})
$('#desfazer').onclick = tentar(async () => {
  await desfazer()
  recado('Voltou ao que era antes.')
})
$('#tentarDeNovo').onclick = tentar(async () => {
  await desfazer()
  await corrigir(ultimaCorrecao)
})

// Pedidos
async function pedir(oque, corpo) {
  await api(P(`/${atual.id}/${oque}`), corpo)
  recado('Pedido na fila.')
}
$('#criarDirecoes').onclick = tentar(() =>
  pedir('direcoes', {
    direcoes: desenhadas()
      .map(d => d.id)
      .filter(d => !atual.direcoes.includes(d)),
  }),
)
$('#dIntensidade').onchange = tentar(async () => {
  await api(P(`/${atual.id}/cores`), { intensidade: $('#dIntensidade').value })
  await carregar()
})
$('#animar').onclick = tentar(async () => {
  const p = { movimento: mov, direcoes: desenhadas().map(d => d.id) }
  if (mov === 'outro') {
    p.movimento = $('#mNome').value.trim()
    p.texto = $('#mTexto').value.trim()
    if (!p.movimento || p.texto.length < 2) throw Error('Dê um nome ao movimento e diga o que ele faz.')
  }
  await pedir('movimento', p)
})
$('#rastro').onclick = tentar(async () => {
  await api(P(`/${atual.id}/rastro`), { movimento: mov, ligado: !atual.movimentos[mov].rastro })
  await carregar()
})
$('#formRoupa').onsubmit = tentar(async e => {
  e.preventDefault()
  const texto = $('#roupa').value.trim()
  if (!texto) throw Error('Escreva como é a roupa nova.')
  await api(`p/${proj.id}/vestiario/roupa`, { personagens: [atual.id], texto, pecas: [] })
  recado('Pedido na fila. A cópia aparece em Trocar de personagem.')
})
$('#formSalvar').onsubmit = tentar(async e => {
  e.preventDefault()
  const nome = $('#dSalvar').value.trim()
  if (!nome) throw Error('Dê um nome ao personagem.')
  const m = await api(P(`/${atual.id}/salvar`), { nome })
  await carregar()
  recado('Salvo como ' + m.salvo)
})
$('#pasta').onclick = tentar(async () =>
  recado('Os salvos ficam em ' + (await api(`p/${proj.id}/abrir-pasta`, {})).pasta),
)
$('#descartar').onclick = tentar(async () => {
  const { id } = atual
  await api(P(`/${id}/descartar`), {})
  atual = null
  await carregar()
  recado(
    'Descartado.',
    tentar(async () => {
      await api(P(`/${id}/descartar?voltar=true`), {})
      await carregar()
      abrir(itens.find(i => i.id === id))
    }),
  )
})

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
  verLinha()
})
const verLinha = () => (location.href = `${TIPOS.personagens.tela}#${atual.linha}`)
$('#verLinha').onclick = verLinha
$('#trocar').onclick = () => {
  $('#eBusca').value = ''
  mostrarEscolha()
  $('#dlgEscolher').showModal()
}
$('#eBusca').oninput = mostrarEscolha
$('#eFechar').onclick = () => $('#dlgEscolher').close()
$('#projeto').onchange = tentar(() => {
  history.replaceState(null, '', location.pathname)
  return abrirProjeto($('#projeto').value)
})
;(async () => {
  const [geral, daqui, lista] = await Promise.all([api('config'), api('personagens'), api('projetos')])
  cfg = daqui
  projetos = lista
  if (!projetos.length) {
    location.href = '/'
    return
  }
  $('#etapas').append(
    ...Object.entries(ETAPAS).map(([id, nome]) => {
      const b = el('button', { textContent: nome, onclick: () => irPara(id) })
      b.dataset.id = id
      return b
    }),
  )
  $('#pinceis').append(
    ...Object.entries(PINCEIS).map(([nome, raio]) => {
      const b = el('button', { type: 'button', textContent: nome, onclick: () => escolherPincel(raio) })
      b.dataset.raio = raio
      return b
    }),
  )
  escolherPincel(pincel)
  irPara(etapa)
  $('#dIntensidade').append(...geral.intensidades.map(i => el('option', { value: i.id, textContent: i.nome })))
  for (let n = 1; n <= geral.tentativas_max; n++) $('#lQuantas').append(el('option', { value: n, textContent: n }))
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
