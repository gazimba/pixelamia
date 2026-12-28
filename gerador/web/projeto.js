// Criar um projeto e mudar os ajustes dele. Usa projetos, proj e abrirProjeto() da tela.
let estiloNovo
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
  await api(`p/${proj.id}/ajustes`, {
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
  await api(`p/${proj.id}/personagem`, { imagem: await lerArquivo(f) })
  recado('Personagem trocado.')
})
$('#aPersTirar').onclick = tentar(async () => {
  await api(`p/${proj.id}/personagem`, { imagem: null })
  recado('Usando o boneco neutro.')
})
function prepararProjeto(cfg) {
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
}
