let cfg,
  direcoes = [],
  projetos = [],
  proj = null,
  itens = [], // os personagens
  pecas = [],
  objetos = [],
  atual = null, // o personagem no provador
  peca = null, // a peça aberta à direita
  marcados = new Set(),
  parte = '',
  mov = 'parado',
  acertando = null, // o ponto que a pessoa vai mostrar no desenho
  pontos = null,
  vistas = [],
  quadro = 0,
  trocas = 0
const P = (r = '') => `p/${proj.id}/vestiario${r}`,
  img = (i, a) => `/api/${P(`/${i.id}/${a}`)}.png?v=${i.marca}`,
  imgDaPeca = p => `/api/${P(`/pecas/${p.id}`)}.png?v=${p.versao}`,
  parteDe = p => cfg.partes.find(x => x.id === p.parte),
  temMovimento = i => i.movimentos[mov] !== undefined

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
  marcados.clear()
  fecharPeca()
  return carregar()
}
async function carregar() {
  const de = proj.id,
    primeira = !itens.length,
    [v, o] = await Promise.all([api(P()), api(`p/${de}/galeria`)])
  if (proj.id !== de) return
  itens = v.elenco
  pecas = v.pecas
  objetos = o
  if (primeira) itens.forEach(i => marcados.add(i.id))
  atual = itens.find(i => i.id === atual?.id) || itens[0] || null
  if (peca) peca = pecas.find(p => p.id === peca.id) || null
  mostrar()
}
function mostrar() {
  mostrarRoupas()
  mostrarObjetos()
  mostrarElenco()
  mostrarProvador()
  mostrarPeca()
}

// Guarda-roupa
function mostrarRoupas() {
  $('#nova').open ||= !pecas.length
  $('#roupas').replaceChildren(
    ...cfg.partes.flatMap(p => {
      const daqui = pecas.filter(x => x.parte === p.id)
      return daqui.length
        ? [
            el('span', { className: 'rotulo', textContent: p.nome }),
            el('div', { className: 'miniaturas curtas' }, ...daqui.map(botaoDaPeca)),
          ]
        : []
    }),
  )
}
const quemVeste = p => itens.filter(i => marcados.has(i.id) && i.veste.includes(p.id))
function botaoDaPeca(p) {
  const im = el('img', { src: imgDaPeca(p), alt: '', onload: () => ampliar(im, 80) }),
    b = el('button', { title: p.nome }, im)
  b.setAttribute('aria-label', p.nome)
  marcar(b, marcados.size && quemVeste(p).length === marcados.size)
  b.onclick = tentar(async () => {
    if (!marcados.size) throw Error('Marque pelo menos um personagem.')
    await vestir(p, quemVeste(p).length < marcados.size)
  })
  return el(
    'div',
    {},
    b,
    el('button', {
      className: 'ajustar',
      textContent: 'Ajustar',
      onclick: () => {
        peca = p
        mostrarPeca()
      },
    }),
  )
}
async function vestir(p, ligada) {
  await api(P('/vestir'), { personagens: [...marcados], peca: p.id, ligada })
  await carregar()
}
function mostrarObjetos() {
  const busca = semAcento($('#busca').value.trim()),
    lista = objetos.filter(o => semAcento(o.texto).includes(busca))
  $('#objetos').replaceChildren(
    ...(lista.length
      ? lista.map(o => {
          const im = el('img', {
              src: `/api/p/${proj.id}/imagem/${o.id}.png`,
              alt: '',
              loading: 'lazy',
              onload: () => ampliar(im, 80),
            }),
            b = el('button', { title: o.texto }, im)
          b.setAttribute('aria-label', o.texto)
          b.onclick = tentar(async () => {
            const nova = await api(P('/pecas'), { objeto: o.id, parte })
            peca = nova
            if (marcados.size) await vestir(nova, true)
            else await carregar()
          })
          return b
        })
      : [el('p', { className: 'dica', textContent: 'Nenhum objeto aqui.' })]),
  )
}

// Personagens
function mostrarElenco() {
  const g = $('#galeria')
  g.style.display = itens.length ? '' : 'block'
  $('#provador').hidden = !itens.length
  if (!itens.length) {
    g.replaceChildren(
      el(
        'div',
        { className: 'vazio' },
        el('b', { textContent: 'Nenhum personagem para vestir' }),
        'Crie um em Criar, Personagem. Fica melhor com roupa simples, mãos vazias e sem capa.',
      ),
    )
    return
  }
  g.replaceChildren(
    ...itens.map(i => {
      const im = el('img', { src: img(i, 'baixo'), alt: '', onload: () => ampliar(im) }),
        b = el(
          'button',
          { className: 'item', title: i.texto },
          el('div', { className: 'foto' }, im),
          el('div', { className: 'nome', textContent: i.texto }),
        ),
        marca = el('input', { type: 'checkbox', checked: marcados.has(i.id), className: 'marcaDoCartao' })
      marcar(b, i === atual)
      b.onclick = () => {
        atual = i
        acertando = pontos = null
        mostrarElenco()
        mostrarProvador()
      }
      marca.setAttribute('aria-label', 'Vestir junto: ' + i.texto)
      marca.onchange = () => {
        if (marca.checked) marcados.add(i.id)
        else marcados.delete(i.id)
        mostrarRoupas()
      }
      return el('div', { className: 'cartao' }, b, marca)
    }),
  )
}
function mostrarProvador() {
  if (!atual) return
  if (!temMovimento(atual)) mov = 'parado'
  $('#movimentos').replaceChildren(
    ...[['parado', { nome: 'Parado' }], ...Object.entries(atual.movimentos)].map(([id, m]) => {
      const b = el('button', { textContent: m.nome })
      marcar(b, id === mov)
      b.onclick = () => {
        mov = id
        acertando = null
        mostrarProvador()
      }
      return b
    }),
  )
  $('#nome').value = atual.texto.slice(0, 60)
  $('#acertos').hidden = !atual.veste.length
  $('#acertos').replaceChildren(
    $('#acertos').firstElementChild,
    ...Object.entries(cfg.pontos).map(([id, nome]) => {
      const b = el('button', { textContent: nome })
      marcar(b, acertando === id)
      b.onclick = tentar(() => mostrarPontos(acertando === id ? null : id))
      return b
    }),
  )
  $('#salvar').disabled = !atual.veste.length
  montarVistas()
}
async function mostrarPontos(id) {
  acertando = id
  if (id) {
    mov = 'parado'
    pontos = await api(P(`/${atual.id}/pontos`))
    recado('Clique no lugar certo em cada vista.')
  }
  mostrarProvador()
}
function montarVistas() {
  const i = atual,
    n = i.tela,
    k = Math.max(1, Math.floor(172 / n)),
    m = i.movimentos[mov],
    novas = [],
    figuras = direcoes
      .filter(d => i.direcoes.includes(d.id))
      .map(d => {
        const c = el('canvas', { width: n, height: n }),
          anda = m?.direcoes.includes(d.id),
          s = el('img', { src: img(i, anda ? `${mov}-${d.id}` : d.id) })
        c.style.width = c.style.height = n * k + 'px'
        c.setAttribute('aria-label', `${i.texto}, ${d.nome.toLowerCase()}`)
        c.onclick = tentar(async e => {
          if (!acertando) return
          const r = c.getBoundingClientRect(),
            lugar = [Math.floor(((e.clientX - r.left) / r.width) * n), Math.floor(((e.clientY - r.top) / r.height) * n)]
          await api(P(`/${i.id}/pontos`), { vista: d.id, ponto: acertando, lugar })
          pontos = await api(P(`/${i.id}/pontos`))
          await carregar()
        })
        novas.push({ c, s, n, q: anda ? m.quadros : 1, d: d.id })
        return el('figure', {}, el('figcaption', { textContent: d.nome }), c)
      })
  const vez = ++trocas
  Promise.allSettled(novas.map(v => v.s.decode())).then(() => {
    if (vez !== trocas || !atual) return
    vistas = novas
    $('#vistas').replaceChildren(...figuras)
    pintar()
  })
}
function pintar() {
  for (const v of vistas) {
    if (!v.s.complete || !v.s.naturalWidth) continue
    const x = v.c.getContext('2d'),
      ponto = acertando && pontos?.[v.d]?.[acertando]
    x.clearRect(0, 0, v.n, v.n)
    x.drawImage(v.s, -(quadro % v.q) * v.n, 0)
    if (ponto) alvo(x, ...ponto)
  }
}
function alvo(x, h, v) {
  x.fillStyle = '#ff2e63'
  x.fillRect(h - 3, v, 7, 1)
  x.fillRect(h, v - 3, 1, 7)
}
;(function girar() {
  quadro++
  pintar()
  const m = atual?.movimentos[mov]
  setTimeout(girar, m?.tempos?.[quadro % m.quadros] || m?.ms || 120)
})()

// Peça aberta
function fecharPeca() {
  peca = null
  document.body.classList.remove('aberto')
}
function mostrarPeca() {
  document.body.classList.toggle('aberto', !!peca)
  if (!peca) return
  const p = peca,
    giro = p.giro > 180 ? p.giro - 360 : p.giro
  $('#pNome').textContent = p.nome
  $('#pDica').textContent =
    parteDe(p).segue === 'cabeca'
      ? 'Clique no ponto da peça que fica no topo da cabeça.'
      : 'Clique no ponto da peça que fica dentro da mão.'
  Object.assign($('#pPx'), { min: cfg.px.menor, max: cfg.px.maior, value: p.px })
  Object.assign($('#pGiro'), { step: cfg.giro_passo, value: giro })
  escreverMedidas()
  const s = el('img', { src: imgDaPeca(p) })
  s.decode().then(() => {
    if (peca !== p) return
    const c = $('#pDesenho'),
      k = Math.max(1, Math.floor(260 / Math.max(p.largura, p.altura)))
    Object.assign(c, { width: p.largura, height: p.altura })
    Object.assign(c.style, { width: p.largura * k + 'px', height: p.altura * k + 'px' })
    const x = c.getContext('2d')
    x.drawImage(s, 0, 0)
    alvo(x, Math.round(p.pega[0] * (p.largura - 1)), Math.round(p.pega[1] * (p.altura - 1)))
  }, console.warn)
}
function escreverMedidas() {
  $('#pPxTexto').textContent = $('#pPx').value + ' px'
  $('#pGiroTexto').textContent = $('#pGiro').value + '°'
}
async function mudarPeca(novo) {
  await api(P(`/pecas/${peca.id}`), novo)
  await carregar()
}
$('#pPx').oninput = $('#pGiro').oninput = escreverMedidas
$('#pPx').onchange = tentar(() => mudarPeca({ px: +$('#pPx').value }))
$('#pGiro').onchange = tentar(() => mudarPeca({ giro: +$('#pGiro').value }))
$('#pDesenho').onclick = tentar(e => {
  const r = $('#pDesenho').getBoundingClientRect()
  return mudarPeca({
    pega: [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height].map(n => Math.min(Math.max(n, 0), 1)),
  })
})
$('#fechar').onclick = fecharPeca
$('#descartar').onclick = tentar(async () => {
  const rota = `/pecas/${peca.id}/descartar`
  await api(P(rota), {})
  fecharPeca()
  await carregar()
  recado(
    'Peça descartada.',
    tentar(async () => {
      await api(P(rota + '?voltar=true'), {})
      await carregar()
    }),
  )
})
$('#formRoupa').onsubmit = tentar(async e => {
  e.preventDefault()
  const texto = $('#roupa').value.trim()
  if (!marcados.size) throw Error('Marque pelo menos um personagem.')
  const usadas = pecas.filter(p => quemVeste(p).length === marcados.size).map(p => p.id)
  if (!texto && !usadas.length) throw Error('Escreva como é a roupa ou vista uma peça.')
  await api(P('/roupa'), { personagens: [...marcados], texto, pecas: usadas })
  recado('Pedido na fila.')
})
$('#busca').oninput = mostrarObjetos
$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#salvar').onclick = tentar(async () => {
  const nome = $('#nome').value.trim()
  if (!nome) throw Error('Dê um nome para salvar.')
  const { salvo } = await api(P(`/${atual.id}/salvar`), { nome })
  recado(`Salvo como ${salvo}: vestido, sem nada e cada peça em folhas separadas.`)
})
;(async () => {
  const [v, p, lista] = await Promise.all([api('vestiario'), api('personagens'), api('projetos')])
  cfg = v
  direcoes = p.direcoes
  projetos = lista
  if (!projetos.length) {
    location.href = '/'
    return
  }
  $('#partes').append(
    ...cfg.partes.map(x => {
      const b = el('button', { textContent: x.nome })
      b.onclick = () => {
        parte = x.id
        $('#partes').childNodes.forEach(y => marcar(y, y === b))
      }
      return b
    }),
  )
  $('#partes').firstChild.click()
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
