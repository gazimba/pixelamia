// O que as telas usam.
const $ = s => document.querySelector(s)
let tempoRecado,
  feitas = -1
async function api(rota, corpo) {
  let r
  try {
    r = await fetch(
      '/api/' + rota,
      corpo === undefined
        ? {}
        : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) },
    )
  } catch {
    throw Error('O programa foi fechado. Abra de novo pelo arquivo "Abrir".')
  }
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw Error(typeof j.detail === 'string' ? j.detail : 'Confira os campos e tente de novo.')
  return j
}
function recado(t, desfazer) {
  const e = $('#recado'),
    b = e.querySelector('button')
  ;(document.querySelector('dialog[open]') || document.body).append(e)
  e.querySelector('span').textContent = t
  b.hidden = !desfazer
  b.onclick = () => {
    e.style.display = 'none'
    desfazer()
  }
  e.style.display = 'flex'
  clearTimeout(tempoRecado)
  tempoRecado = setTimeout(() => (e.style.display = 'none'), desfazer ? 8000 : 4000)
}
const tentar =
  f =>
  async (...a) => {
    try {
      await f(...a)
    } catch (e) {
      recado(e.message)
    }
  }
const el = (t, p = {}, ...f) => {
  const e = Object.assign(document.createElement(t), p)
  e.append(...f)
  return e
}
// o nome já diz o que é: o desenho fica fora da leitura de tela
const comDesenho = ({ id, nome }) =>
  el(
    'button',
    { className: 'comDesenho' },
    el('img', { src: `/web/icone-${id}.png`, alt: '' }),
    el('span', { textContent: nome }),
  )
const marcar = (b, s) => b.setAttribute('aria-pressed', !!s)
const lerArquivo = f =>
  new Promise((ok, no) => {
    if (f.size > 2e7) return no(Error('Essa imagem é grande demais. Use uma de até 20 MB.'))
    const l = new FileReader()
    l.onload = () => ok(l.result)
    l.onerror = () => no(Error('Não consegui ler esse arquivo.'))
    l.readAsDataURL(f)
  })
// Estilo do desenho e temas. O primeiro tema clicado é o principal; o segundo entra como detalhe.
const temas = []
const soPixels = cfg => cfg.estilos.filter(e => !e.liso) // os lisos só valem para personagens
function montarEscolhas(cfg, estilos = soPixels(cfg)) {
  $('#estilo').append(
    el('option', { value: '', textContent: 'O do projeto' }),
    ...estilos.map(e => el('option', { value: e.id, textContent: e.nome })),
    el('option', { value: 'todos', textContent: 'Todos, para comparar' }),
  )
  for (const id of ['#intensidade', '#dIntensidade'].filter($)) {
    $(id).append(...cfg.intensidades.map(i => el('option', { value: i.id, textContent: i.nome })))
    $(id).value = cfg.intensidade_padrao
  }
  const botoes = cfg.temas.map(t => {
    const b = el('button', { textContent: t.nome })
    b.onclick = () => {
      const k = temas.indexOf(t.id)
      if (k >= 0) temas.splice(k, 1)
      else {
        if (temas.length === cfg.temas_max) temas.pop()
        temas.push(t.id)
      }
      mostrar()
    }
    return b
  })
  const nome = id => cfg.temas.find(t => t.id === id).nome.toLowerCase()
  const mostrar = () => {
    botoes.forEach((b, i) => marcar(b, temas.includes(cfg.temas[i].id)))
    $('#dicaTemas').textContent =
      temas.length > 1
        ? `Mais ${nome(temas[0])}, com toques de ${nome(temas[1])}.`
        : `Opcional. Escolha ${cfg.temas_max} para misturar; o primeiro é o principal.`
  }
  $('#temas').replaceChildren(...botoes)
  mostrar()
}
const escolhas = () => {
  const v = $('#estilo').value
  return {
    temas,
    intensidade: $('#intensidade').value,
    estilos: v === 'todos' ? [...$('#estilo').options].map(o => o.value).filter(x => x && x !== 'todos') : v ? [v] : [],
  }
}
// As opções extras ficam fechadas, com um resumo do que está escolhido. `outras`: o que só aquela tela tem.
const escolhido = id => $(id).selectedOptions[0]?.textContent
let resumirMais = () => {}
function montarMais(outras) {
  const mais = $('#mais')
  resumirMais = () => {
    const doTema = [...$('#temas').querySelectorAll('[aria-pressed=true]')].map(b => b.textContent)
    $('#resumoMais').textContent = [
      `Cores: ${escolhido('#intensidade').toLowerCase()}`,
      doTema.length ? `tema: ${doTema.join(' e ').toLowerCase()}` : 'sem tema',
      ...outras(),
      `${$('#quantas').value} ${$('#quantas').value > 1 ? 'tentativas' : 'tentativa'}`,
    ].join(', ')
  }
  $('#form').addEventListener('click', resumirMais)
  $('#form').addEventListener('change', resumirMais)
  try {
    mais.open = localStorage.maisOpcoes === 'sim'
  } catch {}
  mais.ontoggle = () => {
    try {
      localStorage.maisOpcoes = mais.open ? 'sim' : 'nao'
    } catch {}
  }
  resumirMais()
}
// Os tipos de item do projeto, como a biblioteca mostra.
const TIPOS = {
  objetos: { nome: 'Objetos', tela: '/objetos', imagem: i => `imagem/${i.id}.png` },
  personagens: {
    nome: 'Personagens',
    tela: '/personagens',
    abre: '/oficina', // criar é numa tela e cuidar de um só é em outra
    imagem: i => `personagens/${i.id}/baixo.png?v=${i.versao}`,
  },
  magias: { nome: 'Magias', tela: '/magias', imagem: i => `magias/${i.id}/parada.png?v=${i.versao}` },
  cenas: { nome: 'Cenas', tela: '/montar', imagem: i => `cenas/${i.id}/pronta.png?v=${i.versao}` },
}
const imagemDe = i => `/api/p/${proj.id}/${TIPOS[i.tipo].imagem(i)}`
const semAcento = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
// Amplia só em múltiplos inteiros, para os pixels ficarem todos do mesmo tamanho.
function ampliar(im, tamanho = 160) {
  const lado = Math.max(im.naturalWidth, im.naturalHeight),
    vezes = Math.floor(tamanho / lado) || tamanho / lado
  im.width = im.naturalWidth * vezes
}
// A biblioteca abre um item na tela dele com o id no fim do endereço. Usa itens e abrir() de cada tela.
function abrirDoEndereco() {
  const i = itens.find(x => x.id === location.hash.slice(1))
  if (i) abrir(i)
  if (location.hash) history.replaceState(null, '', location.pathname)
}
const abrirNaTela = i => (location.href = `${TIPOS[i.tipo].abre || TIPOS[i.tipo].tela}#${i.id}`)
// O cartão de um item, igual na biblioteca e no início.
function cartao(i) {
  const im = el('img', { alt: '', loading: 'lazy', onload: () => ampliar(im), src: imagemDe(i) }),
    marcas = ['item', i.salvo && 'salvo', i.animado && 'anima', i.liso && 'liso']
  return el(
    'button',
    { className: marcas.filter(Boolean).join(' '), title: i.texto },
    el('div', { className: 'foto' }, im),
    el('div', { className: 'nome', textContent: i.texto }),
  )
}
// O menu de todas as telas. As de criar ficam juntas, e quem está numa delas troca de tipo no alto do formulário.
const CRIAR = [
  { nome: 'Personagem', tela: TIPOS.personagens.tela, exemplo: 'herói, mago, ferreiro' },
  { nome: 'Objeto', tela: TIPOS.objetos.tela, exemplo: 'mesa, baú, espada' },
  { nome: 'Magia', tela: TIPOS.magias.tela, exemplo: 'fogo, gelo, cura' },
]
const MENU = [
  { nome: 'Início', tela: '/' },
  { nome: 'Criar', tela: CRIAR[0].tela, tambem: CRIAR.map(t => t.tela) },
  { nome: 'Oficina', tela: '/oficina' },
  { nome: 'Vestiário', tela: '/vestiario' },
  { nome: 'Montar cena', tela: '/montar' },
  { nome: 'Biblioteca', tela: '/biblioteca' },
]
function montarMenu() {
  const aqui = location.pathname,
    ligacao = ({ nome, tela, tambem = [tela] }) => {
      const a = el('a', { href: tela, textContent: nome })
      if (tambem.includes(aqui)) a.setAttribute('aria-current', tela === aqui ? 'page' : 'true')
      return a
    }
  $('#menu').replaceChildren(...MENU.map(ligacao))
  if (!CRIAR.some(t => t.tela === aqui)) return
  const tipos = el('nav', { className: 'tipos' }, ...CRIAR.map(ligacao))
  tipos.setAttribute('aria-label', 'O que criar')
  $('#form').prepend(tipos)
}
montarMenu()
// A poção da logo aparece enquanto o motor abre, que é a espera mais longa.
function mostrarPocao(sim) {
  const aqui = $('#andamento .pocao')
  if (sim && !aqui) $('#andamento').prepend(el('i', { className: 'pocao' }))
  if (!sim) aqui?.remove()
}
// Barra do motor e andamento. Usa proj e carregar() de cada tela.
async function olhar() {
  try {
    const s = await api('estado'),
      t = s.trabalho,
      m = $('#motor')
    m.className = 'motor ' + s.motor
    m.querySelector('span').textContent = {
      ligado: 'Motor ligado',
      ligando: 'Abrindo o motor…',
      desligado: 'Motor desligado',
    }[s.motor]
    $('#desligar').hidden = s.motor !== 'ligado' || !!t || s.na_fila > 0
    $('#aviso').style.display = s.erro ? 'block' : 'none'
    $('#aviso').textContent = s.erro || ''
    $('#andamento').style.display = t || s.na_fila ? 'flex' : 'none'
    mostrarPocao(s.motor === 'ligando')
    if (t) {
      const mais = s.na_fila ? ` Mais ${s.na_fila} na fila.` : '',
        n = `${Math.min(t.feitas + 1, t.total)} de ${t.total}`
      $('#andamento p').textContent =
        (s.cancelando
          ? 'Cancelando depois ' + (t.filme ? 'deste movimento…' : 'desta imagem…')
          : s.motor === 'ligando'
            ? 'Abrindo o motor de imagem. Pode levar um minuto.'
            : t.filme
              ? `Animando ${n}. ${t.texto}`
              : `Desenhando ${n}: ${t.texto}`) + mais
      const p = $('#andamento progress')
      if (s.motor === 'ligando') p.removeAttribute('value')
      else p.value = t.feitas / t.total
    }
    const n = t ? t.inicio + ':' + t.feitas : 0
    if (n !== feitas) {
      feitas = n
      if (proj) await carregar()
    }
  } catch (e) {
    $('#aviso').style.display = 'block'
    $('#aviso').textContent = e.message
    $('#andamento').style.display = 'none'
  }
  setTimeout(olhar, 1000)
}
$('#cancelar').onclick = tentar(() => api('cancelar', {}))
$('#desligar').onclick = tentar(() => api('desligar', {}))
