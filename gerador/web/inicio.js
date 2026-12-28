let projetos = [],
  proj = null,
  itens = []
const QUANTOS = 6, // em "Feitos por último"
  VISTAS = { baixo: 'De frente', esquerda: 'De lado', cima: 'De costas' }

function abrirProjeto(id) {
  proj = projetos.find(p => p.id === id) || projetos[0]
  try {
    localStorage.projeto = proj.id
  } catch {}
  document.documentElement.style.setProperty('--chao', proj.fundo)
  $('#projeto').replaceChildren(...projetos.map(p => el('option', { value: p.id, textContent: p.nome })))
  $('#projeto').value = proj.id
  return carregar()
}
async function carregar() {
  const de = proj.id,
    b = await api(`p/${de}/biblioteca`)
  if (proj.id !== de) return
  itens = b.itens
  mostrarDestaque(itens[0])
  $('#ultimos').hidden = itens.length < 2
  $('#galeria').replaceChildren(...itens.slice(1, 1 + QUANTOS).map(cartaoDoItem))
}
const cartaoDoItem = i => {
  const b = cartao(i)
  b.onclick = () => abrirNaTela(i)
  return b
}
// O que falta fazer no item, para a pessoa saber por onde seguir.
function situacao(i) {
  if (i.salvo) return 'Já está salvo para o jogo.'
  if (i.tipo === 'personagens') {
    if (i.direcoes.length < 4) return 'Faltam as outras vistas.'
    if (!i.animado) return 'As quatro vistas estão prontas. Faltam os movimentos.'
  }
  if (i.tipo === 'magias' && !i.animado) return 'O desenho está pronto. Falta animar.'
  return 'Falta salvar para o jogo.'
}
function mostrarDestaque(i) {
  $('#dTitulo').textContent = i ? 'Continue de onde parou' : 'Seu projeto está pronto'
  $('#dSituacao').replaceChildren(
    ...(i
      ? [el('strong', { textContent: i.texto }), situacao(i)]
      : ['Escreva o que você quer, e a Pixelamia desenha. Comece por um personagem.']),
  )
  $('#continuar').textContent = i ? 'Abrir' : 'Criar um personagem'
  $('#continuar').onclick = () => (i ? abrirNaTela(i) : (location.href = TIPOS.personagens.tela))
  $('#dFotos').className = 'fotos' + (i?.liso ? ' liso' : '')
  $('#dFotos').replaceChildren(...(i ? fotos(i) : []))
}
function fotos(i) {
  // o sprite tem folga dos lados: o que passar da coluna é só fundo
  const foto = (src, alt) => {
    const im = el('img', { alt, onload: () => ampliar(im, innerWidth < 700 ? 220 : 300), src })
    return el('div', {}, im)
  }
  if (i.tipo !== 'personagens') return [foto(imagemDe(i), i.texto)]
  return Object.keys(VISTAS)
    .filter(v => i.direcoes.includes(v))
    .map(v => foto(imagemDe(i).replace('baixo', v), VISTAS[v]))
}

$('#projeto').onchange = tentar(() => abrirProjeto($('#projeto').value))
$('#criar').append(
  ...CRIAR.map(t =>
    el('a', { href: t.tela }, el('strong', { textContent: t.nome }), el('span', { textContent: t.exemplo })),
  ),
)
;(async () => {
  prepararProjeto(await api('config'))
  projetos = await api('projetos')
  let ultimo
  try {
    ultimo = localStorage.projeto
  } catch {}
  if (projetos.length) await abrirProjeto(ultimo)
  else $('#novo').click()
  olhar()
})().catch(e => {
  $('#aviso').style.display = 'block'
  $('#aviso').textContent = e.message
})
