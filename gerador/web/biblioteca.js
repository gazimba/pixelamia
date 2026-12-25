let projetos = [],
  proj = null,
  itens = [],
  pastas = [],
  vendo = 'tudo',
  tipo = '',
  marcados = new Set()
const TIPOS = {
  objetos: { nome: 'Objetos', tela: '/', imagem: i => `imagem/${i.id}.png` },
  personagens: {
    nome: 'Personagens',
    tela: '/personagens',
    imagem: i => `personagens/${i.id}/baixo.png?v=${i.versao}`,
  },
  magias: { nome: 'Magias', tela: '/magias', imagem: i => `magias/${i.id}/parada.png?v=${i.versao}` },
}
const FIXAS = {
  tudo: {
    nome: 'Tudo',
    tem: () => true,
    vazio: 'Crie algo nas telas Objetos, Personagens ou Magias e ele aparece aqui.',
  },
  favoritos: { nome: 'Favoritos', tem: i => i.favorito, vazio: 'Clique na estrela de um item para ele aparecer aqui.' },
  soltos: { nome: 'Sem pasta', tem: i => !i.pasta, vazio: 'Tudo deste projeto já está em alguma pasta.' },
}
const PASTA_VAZIA = 'Escolha itens em outra pasta e use "Mover para".'
const P = (r = '') => `p/${proj.id}/biblioteca${r}`,
  chave = i => i.tipo + '/' + i.id,
  daPasta = nome => ({ nome, tem: i => i.pasta === nome, vazio: PASTA_VAZIA }),
  // as pastas da pessoa são guardadas como "p:nome", para não se confundirem com as fixas
  vista = v => (v.startsWith('p:') ? daPasta(v.slice(2)) : FIXAS[v]),
  itensDe = v => itens.filter(vista(v).tem),
  escolhidos = () => itens.filter(i => marcados.has(chave(i))),
  so = lista => lista.map(({ tipo, id }) => ({ tipo, id })),
  contar = (n, um, varios) => `${n} ${n === 1 ? um : varios}`
const semAcento = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  itens = []
  pastas = []
  vendo = 'tudo'
  marcados.clear()
  $('#busca').value = ''
  $('#copiar').replaceChildren(
    el('option', { value: '', textContent: 'Copiar para outro projeto…' }),
    ...projetos.filter(p => p !== proj).map(p => el('option', { value: p.id, textContent: p.nome })),
  )
  $('#copiar').hidden = projetos.length < 2
  return carregar()
}
async function carregar() {
  const de = proj.id,
    b = await api(P())
  if (proj.id !== de) return
  ;({ itens, pastas } = b)
  const existem = new Set(itens.map(chave))
  marcados = new Set([...marcados].filter(k => existem.has(k)))
  if (vendo.startsWith('p:') && !pastas.includes(vendo.slice(2))) vendo = 'tudo'
  mostrar()
}
function irPara(v) {
  vendo = v
  marcados.clear()
  mostrar()
}
function mostrar() {
  mostrarPastas()
  mostrarGaleria()
  mostrarEscolhidos()
}
function mostrarPastas() {
  $('#pastas').replaceChildren(
    ...[...Object.keys(FIXAS), ...pastas.map(p => 'p:' + p)].map(v => {
      const b = el(
        'button',
        {},
        el('span', { textContent: vista(v).nome }),
        el('span', { className: 'quantos', textContent: itensDe(v).length }),
      )
      marcar(b, v === vendo)
      b.onclick = () => irPara(v)
      return b
    }),
  )
  $('#nomeDaPasta').textContent = vista(vendo).nome
  $('#renomear').hidden = $('#apagar').hidden = !vendo.startsWith('p:')
}
function mostrarGaleria() {
  const g = $('#galeria'),
    busca = semAcento($('#busca').value.trim()),
    daqui = itensDe(vendo),
    v = daqui.filter(i => (!tipo || i.tipo === tipo) && semAcento(i.texto).includes(busca))
  g.style.display = v.length ? '' : 'block'
  if (v.length) g.replaceChildren(...v.map(cartao))
  else
    g.replaceChildren(
      el(
        'div',
        { className: 'vazio' },
        el('b', { textContent: daqui.length ? 'Nenhum item com esse filtro' : 'Nada por aqui ainda' }),
        daqui.length ? 'Mude a busca ou o tipo escolhido.' : vista(vendo).vazio,
      ),
    )
}
// Amplia só em múltiplos inteiros, para os pixels ficarem todos do mesmo tamanho.
function ampliar(im) {
  const lado = Math.max(im.naturalWidth, im.naturalHeight),
    vezes = Math.floor(160 / lado) || 160 / lado
  im.width = im.naturalWidth * vezes
}
function cartao(i) {
  const im = el('img', {
      alt: '',
      loading: 'lazy',
      onload: () => ampliar(im),
      src: `/api/p/${proj.id}/${TIPOS[i.tipo].imagem(i)}`,
    }),
    b = el(
      'button',
      { className: 'item' + (i.salvo ? ' salvo' : '') + (i.animado ? ' anima' : ''), title: i.texto },
      el('div', { className: 'foto' }, im),
      el('div', { className: 'nome', textContent: i.texto }),
    ),
    estrela = el('button', { className: 'estrela', textContent: i.favorito ? '★' : '☆' })
  marcar(b, marcados.has(chave(i)))
  b.onclick = () => {
    const k = chave(i)
    if (!marcados.delete(k)) marcados.add(k)
    marcar(b, marcados.has(k))
    mostrarEscolhidos()
  }
  b.ondblclick = () => abrirNaTela(i)
  marcar(estrela, i.favorito)
  estrela.setAttribute('aria-label', 'Favorito: ' + i.texto)
  estrela.onclick = tentar(() => favoritar([i], !i.favorito))
  return el('div', { className: 'cartao' }, b, estrela)
}
function mostrarEscolhidos() {
  const e = escolhidos()
  $('#escolhidos').hidden = !e.length
  if (!e.length) return
  $('#quantos').textContent = contar(e.length, 'escolhido', 'escolhidos')
  $('#abrir').hidden = e.length > 1
  $('#favoritar').textContent = e.every(i => i.favorito) ? 'Tirar dos favoritos' : 'Pôr nos favoritos'
  $('#mover').replaceChildren(
    el('option', { value: '', textContent: 'Mover para…' }),
    ...pastas.map(p => el('option', { value: 'p:' + p, textContent: p })),
    el('option', { value: 'soltos', textContent: 'Tirar da pasta' }),
  )
}
const abrirNaTela = i => (location.href = `${TIPOS[i.tipo].tela}#${i.id}`)
async function favoritar(lista, ligado) {
  await api(P('/favoritos'), { itens: so(lista), ligado })
  await carregar()
}
async function mover(lista, pasta) {
  await api(P('/mover'), { itens: so(lista), pasta })
  marcados.clear()
  await carregar()
}

$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#busca').oninput = mostrarGaleria
$('#limpar').onclick = () => {
  marcados.clear()
  mostrar()
}
$('#abrir').onclick = () => abrirNaTela(escolhidos()[0])
$('#favoritar').onclick = tentar(() => {
  const e = escolhidos()
  return favoritar(e, !e.every(i => i.favorito))
})
$('#mover').onchange = tentar(async () => {
  const v = $('#mover').value,
    e = escolhidos()
  if (!v) return
  $('#mover').value = ''
  await mover(e, v === 'soltos' ? null : v.slice(2))
  recado(contar(e.length, 'item', 'itens') + (v === 'soltos' ? ' sem pasta agora.' : ` em ${v.slice(2)}.`))
})
$('#copiar').onchange = tentar(async () => {
  const destino = projetos.find(p => p.id === $('#copiar').value),
    e = escolhidos()
  if (!destino) return
  $('#copiar').value = ''
  await api(P('/copiar'), { itens: so(e), destino: destino.id })
  marcados.clear()
  mostrar()
  recado(`${contar(e.length, 'item copiado', 'itens copiados')} para ${destino.nome}.`)
})
$('#criarPasta').onsubmit = tentar(async ev => {
  ev.preventDefault()
  const { nome } = await api(P('/pastas'), { nome: $('#novaPasta').value.trim() })
  $('#novaPasta').value = ''
  await carregar()
  // com itens escolhidos a pessoa deve querer pôr eles na pasta nova, então a escolha fica
  if (!marcados.size) irPara('p:' + nome)
})
$('#renomear').onclick = () => {
  $('#nomeNovo').value = vista(vendo).nome
  $('#dlgNome').showModal()
  $('#nomeNovo').select()
}
$('#desistir').onclick = () => $('#dlgNome').close()
$('#dlgNome form').onsubmit = tentar(async ev => {
  ev.preventDefault()
  const { nome } = await api(P('/pastas/renomear'), { nome: vista(vendo).nome, novo: $('#nomeNovo').value.trim() })
  $('#dlgNome').close()
  vendo = 'p:' + nome
  await carregar()
})
$('#apagar').onclick = tentar(async () => {
  const { nome } = vista(vendo),
    tinha = itensDe(vendo)
  await api(P('/pastas/apagar'), { nome })
  marcados.clear()
  await carregar()
  recado(
    'Pasta apagada. Os itens continuam em Tudo.',
    tentar(async () => {
      await api(P('/pastas'), { nome })
      if (tinha.length) await mover(tinha, nome)
      else await carregar()
    }),
  )
})
;(async () => {
  projetos = await api('projetos')
  if (!projetos.length) {
    location.href = '/'
    return
  }
  $('#tipos').append(
    ...[['', { nome: 'Todos os tipos' }], ...Object.entries(TIPOS)].map(([id, t]) => {
      const b = el('button', { textContent: t.nome })
      marcar(b, id === tipo)
      b.onclick = () => {
        tipo = id
        $('#tipos').childNodes.forEach(x => marcar(x, x === b))
        mostrarGaleria()
      }
      return b
    }),
  )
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
