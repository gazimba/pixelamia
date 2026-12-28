let cfg,
  projetos = [],
  proj = null,
  itens = [],
  corpo,
  estilos = [],
  imagem = null, // o arquivo escolhido: {dado, nome}
  uso = 'quem', // o que copiar da imagem: quem é o personagem ou como é o desenho
  folha = [], // os desenhos achados na imagem, com a direção de cada um
  soDaLinha = null // mostra só os personagens desta linha
const P = r => `p/${proj.id}/personagens${r}`
function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  $('#estilo').value = ''
  $('#estilo').onchange?.()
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
      const daqui = { ...i, tipo: 'personagens', animado: Object.keys(i.movimentos).length > 0 },
        b = cartao(daqui)
      b.onclick = () => abrirNaTela(daqui)
      return b
    }),
  )
}
$('#gerar').onclick = tentar(async () => {
  const texto = $('#texto').value.trim()
  if (texto.length < 2) {
    $('#texto').focus()
    throw Error('Escreva quem você quer criar.')
  }
  await api(P(''), { texto, corpo, px: +$('#px').value, quantas: +$('#quantas').value, ...escolhas(), ...daImagem() })
  recado('Pedido na fila.')
})
$('#texto').onkeydown = e => {
  if (e.key === 'Enter' && e.ctrlKey) $('#gerar').click()
}
function verLinha(linha) {
  soDaLinha = linha
  mostrar()
}
$('#todos').onclick = () => verLinha(null)
$('#escolher').onclick = () => $('#arquivo').click()
$('#arquivo').onchange = tentar(async e => {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  const dado = await lerArquivo(f)
  folha = await api('folha', { imagem: dado })
  imagem = { dado, nome: f.name }
  mostrarImagem()
})
$('#tirar').onclick = () => {
  imagem = null
  folha = []
  mostrarImagem()
}
// Uma folha tem o mesmo personagem de vários lados. Com um desenho só, vale o arquivo inteiro.
const eFolha = () => uso === 'quem' && folha.length > 1
function daImagem() {
  if (!imagem) return {}
  if (uso === 'como') return { como: imagem.dado }
  if (!eFolha()) return { imagem: imagem.dado }
  const marcados = folha.filter(d => d.vista),
    repetidos = new Set(marcados.map(d => d.vista)).size < marcados.length,
    temFrente = marcados.some(d => d.vista === 'baixo')
  if (repetidos || !temFrente) $('#mais').open = true // é lá que se conserta
  if (repetidos) throw Error('Dois desenhos da folha estão com a mesma direção.')
  if (!temFrente) throw Error('Marque qual dos desenhos é o de frente.')
  return { vistas: Object.fromEntries(marcados.map(d => [d.vista, d.imagem])) }
}
function dicaDaImagem() {
  if (!imagem)
    return 'Opcional. Serve um desenho de frente, uma folha com frente, lado e costas ou um exemplo de estilo.'
  if (uso === 'como') return `Usando o estilo de ${imagem.nome}. O personagem é o que você escreveu.`
  if (!eFolha()) return `Usando ${imagem.nome}. O personagem será redesenhado a partir dela.`
  return `Achei ${folha.length} desenhos em ${imagem.nome}. Confira a direção de cada um. As que faltarem, o programa cria.`
}
function mostrarImagem() {
  $('#tirar').hidden = $('#usoDaImagem').hidden = !imagem
  $('#folha').hidden = !eFolha()
  $('#dicaImagem').textContent = dicaDaImagem()
  $('#usoDaImagem')
    .querySelectorAll('button')
    .forEach(b => marcar(b, b.dataset.uso === uso))
  $('#folha').replaceChildren(...(eFolha() ? folha.map(umDaFolha) : []))
  resumirMais()
}
// Um desenho que este programa fez, do corpo e do estilo escolhidos. Um estilo liso tem o seu, de um corpo só.
function mostrarExemplo() {
  const estilo = $('#estilo').value,
    x = cfg.exemplos.find(e => e.estilo === estilo && e.liso) || cfg.exemplos.find(e => e.corpo === corpo && !e.liso)
  $('#exemplo').classList.toggle('liso', x.liso)
  $('#xImagem').onload = () => ampliar($('#xImagem'), 300)
  $('#xImagem').src = `/web/exemplo-${x.id}.png`
  const doCorpo = nomeDe(cfg.corpos, x.corpo),
    doEstilo = nomeDe(estilos, x.estilo)
  $('#xDe').textContent =
    x.corpo === corpo
      ? `Corpo ${doCorpo}, estilo ${doEstilo}`
      : `Estilo ${doEstilo}. Só tenho exemplo dele no corpo ${doCorpo}; o seu sai no ${nomeDe(cfg.corpos, corpo)}.`
  $('#xTexto').textContent = x.texto
}
const nomeDe = (lista, id) => lista.find(i => i.id === id).nome
$('#usarExemplo').onclick = () => {
  $('#texto').value = $('#xTexto').textContent
  $('#texto').focus()
}
function umDaFolha(desenho, n) {
  const direcao = el(
    'select',
    { ariaLabel: `Direção do desenho ${n + 1}`, onchange: () => (desenho.vista = direcao.value || null) },
    el('option', { value: '', textContent: 'Não usar' }),
    ...cfg.direcoes.map(d => el('option', { value: d.id, textContent: d.nome })),
  )
  direcao.value = desenho.vista || ''
  return el('div', {}, el('img', { src: desenho.imagem, alt: `Desenho ${n + 1} da folha` }), direcao)
}
$('#usoDaImagem').onclick = e => {
  if (!e.target.dataset.uso) return
  uso = e.target.dataset.uso
  mostrarImagem()
}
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
  estilos = geral.estilos
  montarEscolhas(geral, estilos)
  $('#estilo').onchange = () => {
    const px = estilos.find(e => e.id === $('#estilo').value)?.px
    $('#px').disabled = !!px
    $('#dicaPx').textContent = px ? `Este estilo sai sempre com ${px} px.` : ''
    mostrarExemplo()
  }
  $('#px').append(...cfg.tamanhos.map(t => el('option', { value: t.px, textContent: `${t.nome}, ${t.px} px` })))
  $('#corpos').append(
    ...cfg.corpos.map(c => {
      const b = comDesenho(c)
      b.onclick = () => {
        corpo = c.id
        $('#px').value = c.px
        $('#corpos').childNodes.forEach(x => marcar(x, x === b))
        mostrarExemplo()
      }
      return b
    }),
  )
  $('#corpos').firstChild.click()
  mostrarImagem()
  for (let n = 1; n <= geral.tentativas_max; n++) $('#quantas').append(el('option', { value: n, textContent: n }))
  $('#quantas').value = cfg.tentativas_padrao
  let ultimo
  try {
    ultimo = localStorage.projeto
  } catch {}
  montarMais(() => [
    imagem ? `com ${imagem.nome}` : 'sem imagem',
    `tamanho: ${$('#px').disabled ? 'o do estilo' : escolhido('#px').split(',')[0].toLowerCase()}`,
  ])
  await abrirProjeto(ultimo)
  // a Oficina manda a linha no fim do endereço
  if (location.hash) verLinha(location.hash.slice(1))
  history.replaceState(null, '', location.pathname)
  olhar()
})().catch(e => {
  $('#aviso').style.display = 'block'
  $('#aviso').textContent = e.message
})
