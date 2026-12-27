let cfg,
  projetos = [],
  proj = null,
  itens = [],
  atual = null,
  filtro = 'todos',
  molde = 'livre',
  imagem = null,
  pontos = [],
  quadro = 0,
  folha = null,
  sprite = null,
  estiloNovo
const toques = new Set(),
  P = r => `p/${proj.id}/${r}`,
  img = (i, t = '') =>
    `/api/p/${proj.id}/imagem/${i.id}.png?tipo=${t}&v=${i.px}-${i.animacao?.versao || 0}-${proj.versao || 0}`
function escolherMolde(id) {
  molde = id
  if (id !== 'imagem') imagem = null
  document.querySelectorAll('#moldes button').forEach(b => marcar(b, b.dataset.id === id))
  $('#dicaMolde').textContent =
    id === 'livre'
      ? 'O motor decide a forma.'
      : id === 'imagem'
        ? 'Sua imagem vira a base do desenho.'
        : 'O molde fixa a forma e o ângulo.'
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
  toques.clear()
  $('#estilo').value = ''
  $('#toques').replaceChildren(
    ...proj.toques.map((t, i) => {
      const b = el('button', { textContent: t.nome, title: t.texto })
      marcar(b, false)
      b.onclick = () => {
        toques.has(i) ? toques.delete(i) : toques.add(i)
        marcar(b, toques.has(i))
      }
      return b
    }),
  )
  const ops = () =>
    proj.tamanhos.map(t => el('option', { value: t.px, textContent: `${t.nome}, ${t.px} px (${t.uso})` }))
  $('#px').replaceChildren(...ops())
  $('#dPx').replaceChildren(...ops())
  $('#px').value = proj.tamanhos[Math.min(2, proj.tamanhos.length - 1)].px
  const comMolde = cfg.angulos.find(a => a.id === proj.angulo).moldes
  document
    .querySelectorAll('#moldes button')
    .forEach(b => (b.hidden = !comMolde && !['livre', 'imagem'].includes(b.dataset.id)))
  if (!comMolde && molde !== 'imagem') escolherMolde('livre')
  const h = $('#dBoneco')
  h.onload = () => {
    h.width = h.naturalWidth * 2
    h.height = h.naturalHeight * 2
  }
  h.src = `/api/p/${proj.id}/personagem.png?v=${Date.now()}`
  itens = []
  mostrarGaleria()
  return carregar()
}
function mostrarGaleria() {
  const v = itens.filter(i => filtro === 'todos' || i.salvo)
  $('#filtro span').textContent = v.length ? `${v.length} ${v.length > 1 ? 'objetos' : 'objeto'}` : ''
  const g = $('#galeria')
  if (!v.length) {
    g.replaceChildren()
    g.style.display = 'block'
    const d = el('div', { className: 'vazio' })
    d.append(
      el('b', { textContent: filtro === 'salvos' ? 'Nada salvo ainda' : 'Este projeto está vazio' }),
      filtro === 'salvos'
        ? 'Clique em um objeto e depois em Salvar.'
        : 'Descreva um objeto ao lado e clique em Gerar. A primeira geração demora mais, porque o motor precisa abrir.',
    )
    g.append(d)
    return
  }
  g.style.display = ''
  g.replaceChildren(
    ...v.map(i => {
      const k = Math.max(1, Math.floor(148 / Math.max(i.largura, i.altura)))
      const b = el(
        'button',
        { className: 'item' + (i.salvo ? ' salvo' : '') + (i.animacao ? ' anima' : ''), title: i.texto },
        el(
          'div',
          { className: 'foto' },
          el('img', { src: img(i), width: i.largura * k, height: i.altura * k, alt: '', loading: 'lazy' }),
        ),
        el('div', { className: 'nome', textContent: i.texto }),
      )
      marcar(b, atual?.id === i.id)
      b.onclick = () => abrir(i)
      return b
    }),
  )
}
async function carregar() {
  const de = proj.id,
    n = await api(P('galeria'))
  if (proj.id !== de) return
  itens = n
  if (atual) {
    const m = itens.find(i => i.id === atual.id)
    if (m) atual = m
    else fechar()
  }
  mostrarGaleria()
}
function pintar() {
  if (!atual) return
  const c = $('#dTela'),
    a = atual.animacao,
    f = a?.folga || 0,
    x = c.getContext('2d')
  const w = a ? a.largura : atual.largura,
    h = a ? a.altura : atual.altura
  if (c.width !== w || c.height !== h) {
    c.width = w
    c.height = h
  }
  c.style.width = w * 2 + 'px'
  c.style.height = h * 2 + 'px'
  c.style.margin = `0 ${-f * 2}px ${-f * 2}px`
  x.clearRect(0, 0, w, h)
  if (a && folha?.complete && folha.naturalWidth) x.drawImage(folha, -(quadro % a.quadros) * w, 0)
  else if (sprite?.complete && sprite.naturalWidth) x.drawImage(sprite, f, f)
}
;(function girar() {
  quadro++
  pintar()
  setTimeout(girar, atual?.animacao?.ms || 150)
})()
function abrir(i) {
  const novo = atual?.id !== i.id
  atual = i
  document.body.classList.add('aberto')
  $('#dNome').textContent = i.texto
  sprite = el('img', { src: img(i) })
  folha = i.animacao ? el('img', { src: img(i, 'folha') }) : null
  const a = i.animacao
  pontos = a ? a.pontos : []
  $('#dMedida').textContent = `${i.largura} × ${i.altura} px, ao lado do personagem.`
  $('#dPx').value = i.px
  $('#dIntensidade').value = i.intensidade || ''
  $('#dSalvo').textContent = i.salvo
    ? `Salvo como ${i.salvo}`
    : a
      ? 'Salva o PNG, a folha de quadros e um GIF.'
      : 'Salva um PNG transparente.'
  document.querySelectorAll('#efeitos button').forEach(b => marcar(b, b.dataset.id === (a?.efeito || '')))
  $('#dAnim').hidden = !a
  if (a) {
    $('#velocidade').value = a.velocidade
    $('#forca').value = a.forca
    $('#halo').checked = a.halo
    $('#limpar').hidden = !pontos.length
    $('#dDica').textContent = pontos.length
      ? 'Brilham as cores que você clicou. Clique em outra para somar.'
      : 'O que brilha foi escolhido sozinho. Se errou, clique no desenho na cor certa.'
  }
  if (novo) {
    $('#dSalvar').value = i.texto.split(/[,.]/)[0].slice(0, 40)
    $('#dMudar').value = ''
    $('#detalhe').scrollTop = 0
  }
  $('#dBruta').src = img(i, 'grande')
  mostrarGaleria()
  pintar()
}
function fechar() {
  atual = null
  document.body.classList.remove('aberto')
  mostrarGaleria()
}
const trocar = m => {
  const k = itens.findIndex(i => i.id === m.id)
  if (k >= 0) itens[k] = m
  if (atual?.id === m.id) abrir(m)
}
async function animar(efeito = atual?.animacao?.efeito || 'pulsar') {
  trocar(
    await api(P('animar/' + atual.id), {
      efeito,
      velocidade: $('#velocidade').value,
      forca: $('#forca').value,
      halo: $('#halo').checked,
      pontos,
    }),
  )
}
$('#dTela').onclick = tentar(async e => {
  if (!atual?.animacao) return recado('Escolha primeiro um efeito de luz.')
  const r = e.target.getBoundingClientRect(),
    f = atual.animacao.folga,
    antes = pontos
  pontos = [...pontos, [Math.floor((e.clientX - r.left) / 2) - f, Math.floor((e.clientY - r.top) / 2) - f]]
  try {
    await animar()
  } catch (x) {
    pontos = antes
    throw x
  }
})
$('#limpar').onclick = tentar(() => {
  pontos = []
  return animar()
})
for (const s of ['#velocidade', '#forca', '#halo']) $(s).onchange = tentar(() => animar())
$('#gerar').onclick = tentar(async () => {
  const texto = $('#texto').value.trim()
  if (texto.length < 2) {
    $('#texto').focus()
    throw Error('Escreva o que você quer criar.')
  }
  await api(P('gerar'), {
    texto,
    px: +$('#px').value,
    quantas: +$('#quantas').value,
    molde: molde === 'imagem' ? 'livre' : molde,
    toques: [...toques],
    ...escolhas(),
    imagem,
  })
  recado('Pedido na fila.')
})
$('#mudar').onclick = tentar(async () => {
  const texto = $('#dMudar').value.trim()
  if (texto.length < 2) {
    $('#dMudar').focus()
    throw Error('Escreva o que deve mudar.')
  }
  await api(P('mudar/' + atual.id), { texto, quantas: +$('#quantas').value })
  recado('Pedido na fila. O original continua na galeria.')
})
const mudarAparencia = tentar(async () => {
  const campos = [$('#dPx'), $('#dIntensidade')],
    [px, tom] = campos
  campos.forEach(c => (c.disabled = true))
  try {
    trocar(await api(P('aparencia/' + atual.id), { px: +px.value, intensidade: tom.value || null }))
  } finally {
    campos.forEach(c => (c.disabled = false))
  }
})
$('#dPx').onchange = $('#dIntensidade').onchange = mudarAparencia
$('#salvar').onclick = tentar(async () => {
  const nome = $('#dSalvar').value.trim()
  if (!nome) throw Error('Dê um nome ao objeto.')
  const m = await api(P('salvar/' + atual.id), { nome })
  trocar(m)
  recado('Salvo como ' + m.salvo)
})
$('#descartar').onclick = tentar(async () => {
  const id = atual.id
  await api(P('descartar/' + id), {})
  fechar()
  await carregar()
  recado(
    'Descartado.',
    tentar(async () => {
      await api(P('descartar/' + id + '?voltar=true'), {})
      await carregar()
    }),
  )
})
$('#fechar').onclick = fechar
$('#pasta').onclick = tentar(async () => recado('Os salvos ficam em ' + (await api(P('abrir-pasta'), {})).pasta))
document.querySelectorAll('[data-f]').forEach(
  b =>
    (b.onclick = () => {
      filtro = b.dataset.f
      document.querySelectorAll('[data-f]').forEach(x => marcar(x, x === b))
      mostrarGaleria()
    }),
)
$('#texto').onkeydown = e => {
  if (e.key === 'Enter' && e.ctrlKey) $('#gerar').click()
}
$('#arquivo').onchange = tentar(async e => {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  imagem = await lerArquivo(f)
  const c = $('#moldes [data-id=imagem] .livre')
  c.textContent = ''
  c.style.background = `#fff url(${imagem}) center/contain no-repeat`
  escolherMolde('imagem')
})
$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#novo').onclick = () => {
  $('#nNome').value = ''
  $('#nFechar').hidden = !projetos.length
  $('#dlgNovo').showModal()
}
$('#dlgNovo').oncancel = e => {
  if (!projetos.length) e.preventDefault()
}
$('#nFechar').onclick = () => $('#dlgNovo').close()
$('#aFechar').onclick = () => $('#dlgAjustes').close()
$('#dlgNovo form').onsubmit = e => {
  e.preventDefault()
  $('#nCriar').click()
}
$('#dlgAjustes form').onsubmit = e => e.preventDefault()
$('#nCriar').onclick = async () => {
  const n = $('#nNome')
  n.setCustomValidity('')
  if (!n.value.trim()) {
    n.setCustomValidity('Dê um nome ao projeto.')
    n.reportValidity()
    n.oninput = () => n.setCustomValidity('')
    return
  }
  await tentar(async () => {
    const p = await api('projetos', { nome: n.value.trim(), estilo: estiloNovo })
    projetos = await api('projetos')
    $('#dlgNovo').close()
    await abrirProjeto(p.id)
  })()
}
$('#ajustes').onclick = () => {
  $('#aNome').value = proj.nome
  $('#aAngulo').value = proj.angulo
  $('#aEstilo').value = proj.estilo
  $('#aCores').value = proj.cores
  $('#aFundo').value = proj.fundo
  $('#aContorno').value = proj.contorno || '#000000'
  $('#aSem').checked = !proj.contorno
  $('#aContorno').disabled = !proj.contorno
  $('#aToques').value = proj.toques.map(t => `${t.nome} = ${t.texto}`).join('\n')
  $('#dlgAjustes').showModal()
}
$('#aSem').onchange = () => ($('#aContorno').disabled = $('#aSem').checked)
$('#aSalvar').onclick = tentar(async () => {
  const linhas = $('#aToques')
      .value.split('\n')
      .map(l => l.trim())
      .filter(Boolean),
    ruim = linhas.find(l => !/^[^=]+=.+/.test(l))
  if (ruim) throw Error(`Falta o sinal de igual em "${ruim.slice(0, 40)}".`)
  await api(P('ajustes'), {
    nome: $('#aNome').value.trim(),
    angulo: $('#aAngulo').value,
    estilo: $('#aEstilo').value.trim(),
    cores: +$('#aCores').value,
    fundo: $('#aFundo').value,
    contorno: $('#aSem').checked ? '' : $('#aContorno').value,
    toques: linhas.map(l => {
      const k = l.indexOf('=')
      return { nome: l.slice(0, k).trim(), texto: l.slice(k + 1).trim() }
    }),
  })
  projetos = await api('projetos')
  $('#dlgAjustes').close()
  await abrirProjeto(proj.id)
  recado('Ajustes salvos. Valem para os próximos desenhos.')
})
$('#aPers').onclick = () => $('#aArquivo').click()
$('#aArquivo').onchange = tentar(async e => {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  await api(P('personagem'), { imagem: await lerArquivo(f) })
  $('#dBoneco').src = `/api/p/${proj.id}/personagem.png?v=${Date.now()}`
  recado('Personagem trocado.')
})
$('#aPersTirar').onclick = tentar(async () => {
  await api(P('personagem'), { imagem: null })
  $('#dBoneco').src = `/api/p/${proj.id}/personagem.png?v=${Date.now()}`
  recado('Usando o boneco neutro.')
})
;(async () => {
  cfg = await api('config')
  projetos = await api('projetos')
  montarEscolhas(cfg)
  $('#moldes').append(
    ...cfg.moldes.map(m => {
      const b = el(
        'button',
        {},
        m.id === 'livre'
          ? el('span', { className: 'livre', textContent: '✦' })
          : el('img', { src: `/api/molde/${m.id}.png`, alt: '' }),
        m.nome,
      )
      b.dataset.id = m.id
      b.onclick = () => escolherMolde(m.id)
      return b
    }),
  )
  const b = el('button', {}, el('span', { className: 'livre', textContent: '+' }), 'Imagem')
  b.dataset.id = 'imagem'
  b.onclick = () => $('#arquivo').click()
  $('#moldes').append(b)
  for (let n = 1; n <= cfg.tentativas_max; n++) $('#quantas').append(el('option', { value: n, textContent: n }))
  $('#quantas').value = cfg.tentativas_padrao
  $('#efeitos').append(
    ...[{ id: '', nome: 'Parado' }, ...cfg.animacao.efeitos].map(e => {
      const b = el('button', { textContent: e.nome })
      b.dataset.id = e.id
      b.onclick = tentar(async () => (e.id ? animar(e.id) : trocar(await api(P('parar/' + atual.id), {}))))
      return b
    }),
  )
  $('#velocidade').append(...cfg.animacao.velocidades.map(v => el('option', { value: v.id, textContent: v.nome })))
  $('#velocidade').value = 'normal'
  $('#forca').append(...cfg.animacao.forcas.map(v => el('option', { value: v.id, textContent: v.nome })))
  $('#forca').value = 'media'
  $('#aAngulo').append(...cfg.angulos.map(a => el('option', { value: a.id, textContent: a.nome })))
  $('#nEstilos').append(
    ...soPixels(cfg).map(e => {
      const b = el('button', { type: 'button' }, e.nome, el('small', { textContent: e.descricao }))
      b.onclick = () => {
        estiloNovo = e.id
        $('#nEstilos').childNodes.forEach(x => marcar(x, x === b))
      }
      return b
    }),
  )
  $('#nEstilos').firstChild.click()
  escolherMolde('livre')
  let ultimo
  try {
    ultimo = localStorage.projeto
  } catch {}
  if (projetos.length) await abrirProjeto(ultimo)
  else $('#novo').click()
  abrirDoEndereco()
  olhar()
})().catch(e => {
  $('#aviso').style.display = 'block'
  $('#aviso').textContent = e.message
})
