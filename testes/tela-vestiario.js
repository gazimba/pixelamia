// Teste do vestiário. Rode tela.js e tela-personagens.js antes: ela usa os objetos e o personagem que eles criaram.
// Uso: node testes/tela-vestiario.js [pasta das capturas]
const { chromium } = require('playwright')
const pasta = process.argv[2] || '.'
;(async () => {
  const b = await chromium.launch(),
    p = await b.newPage({ viewport: { width: 1440, height: 900 } }),
    erros = []
  p.setDefaultTimeout(20000)
  p.on('pageerror', e => erros.push(e.message))
  p.on('console', m => m.type() === 'error' && erros.push(m.text()))
  const ok = (n, c) => {
    console.log(c ? 'ok    ' : 'FALHOU', n)
    if (!c) process.exitCode = 1
  }
  const espera = (f, timeout = 20000) => p.waitForFunction(f, null, { timeout }),
    frente = () => p.evaluate(() => vistas[0].s.src)
  await p.goto('http://127.0.0.1:8790/')
  await p.click('nav >> text=Vestiário')
  await p.waitForSelector('#objetos button')
  await espera(() => vistas.length > 0)
  ok('começa marcado e sem peça', await p.isDisabled('#salvar'))
  const semNada = await frente()
  await p.click('#objetos button')
  await espera(() => atual.veste.length === 1)
  ok('o objeto vira peça e já é vestido em todos', await p.evaluate(() => itens.every(i => i.veste.length === 1)))
  await espera(() => vistas[0].s.src.includes(atual.marca))
  ok('o desenho muda', semNada !== (await frente()))
  ok('abre a peça', await p.isVisible('#detalhe'))
  await p.fill('#pGiro', '45')
  await espera(() => peca.giro === 45)
  await p.fill('#pPx', '20')
  await espera(() => peca.px === 20)
  await p.click('#pDesenho', { position: { x: 2, y: 2 } })
  await espera(() => peca.pega[1] < 0.2)
  ok('gira, muda o tamanho e o ponto de pegar', true)
  await p.click('#acertos >> text=Mão da arma')
  await espera(() => pontos && vistas.length)
  await p
    .locator('#vistas canvas')
    .first()
    .click({ position: { x: 40, y: 60 } })
  await espera(() => atual.marca.endsWith('-1'))
  ok('acerta a mão no desenho', true)
  await p.screenshot({ path: pasta + '/v1-vestiario.png' })
  await p.click('#salvar')
  await p.waitForSelector('#recado span:text("Salvo como")')
  ok('salva em camadas', true)
  await p.click('#descartar')
  await espera(() => !atual.veste.length)
  await p.click('#recado button')
  await espera(() => atual.veste.length === 1)
  ok('descarta e desfaz', true)
  await p.click('#roupas button')
  await espera(() => !atual.veste.length)
  ok('tira a peça', (await frente()) !== null)
  await p.fill('#roupa', 'armadura de aço')
  await p.click('#trocar')
  await espera(() => itens.filter(i => i.texto.includes('armadura de aço')).length === marcados.size, 60000)
  ok('cria a cópia com a roupa nova', true)
  ok('sem erros na página: ' + erros.join(' | '), !erros.length)
  await b.close()
})().catch(e => {
  console.error(e)
  process.exit(1)
})
