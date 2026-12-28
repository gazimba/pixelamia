// Teste da tela de magias. Precisa do motor falso, do programa aberto e de um projeto criado (rode tela.js antes).
// Uso: node testes/tela-magias.js [pasta das capturas]
const { chromium } = require('playwright')
const pasta = process.argv[2] || '.'
;(async () => {
  const b = await chromium.launch(),
    p = await b.newPage({ viewport: { width: 1440, height: 900 } }),
    erros = []
  p.setDefaultTimeout(60000)
  p.on('pageerror', e => erros.push(e.message))
  p.on('console', m => m.type() === 'error' && erros.push(m.text()))
  const ok = (n, c) => {
    console.log(c ? 'ok    ' : 'FALHOU', n)
    if (!c) process.exitCode = 1
  }
  await p.goto('http://127.0.0.1:8790/')
  await p.click('#criar >> text=Magia')
  await p.waitForSelector('.vazio')
  ok('abre vazio', true)
  await p.click('#gerar')
  ok('avisa texto vazio', (await p.textContent('#recado')).includes('Escreva'))
  await p.fill('#texto', 'bola de fogo')
  await p.selectOption('#quantas', '2')
  await p.click('#gerar')
  await p.waitForFunction(() => document.querySelectorAll('.item').length === 2)
  ok('cria 2', true)
  await p.click('.item')
  ok('oferece as 4 fases', (await p.textContent('#animar')).includes('carregar, voar, bater, sumir'))
  await p.screenshot({ path: pasta + '/m1-desenho.png' })
  await p.click('#animar')
  await p.waitForSelector('#fases button[aria-pressed=true]:text("Magia inteira")')
  ok('mostra a magia inteira ao terminar', true)
  ok('oferece quem lança', await p.isVisible('#quem'))
  const larguras = await p.evaluate(() => {
    const quem = { id: 'x', tela: 160, ponta: [20, 70], quadro: 1, tempos: [100, 200, 100] }
    const gesto = tipoDe(atual).gesto,
      r = comQuemLanca(roteiro, gesto, quem)
    return {
      cena: palcoCom(atual.px, gesto, quem).largura,
      sozinha: palco.largura,
      comeca: r[0].quem,
      segura: r[1].quem,
      acaba: r.at(-1).quem,
    }
  })
  ok(
    'com alguém a cena cresce e o gesto começa e acaba parado',
    larguras.cena > larguras.sozinha && !larguras.comeca && larguras.segura === 1 && !larguras.acaba,
  )
  const foto = () => p.evaluate(() => document.querySelector('#cena').toDataURL())
  await p.waitForTimeout(700)
  const f = await foto()
  await p.waitForTimeout(400)
  ok('anima na tela', f !== (await foto()))
  await p.screenshot({ path: pasta + '/m2-inteira.png' })
  await p.click('#fases >> text=Bater')
  ok('refazer só a fase', (await p.textContent('#refazer')).includes('Outro desenho: estouro'))
  await p.click('#salvar')
  await p.waitForSelector('.item.salvo')
  ok('salva', (await p.textContent('#dSalvo')).includes('bola-de-fogo-v1'))
  await p.click('#descartar')
  await p.waitForFunction(() => document.querySelectorAll('.item').length === 1)
  await p.click('#recado button')
  await p.waitForFunction(() => document.querySelectorAll('.item').length === 2)
  ok('descarta e desfaz', true)
  ok('sem erros na página ' + erros.join(' | '), !erros.length)
  await b.close()
})().catch(e => {
  console.log('ERRO', e.message)
  process.exit(1)
})
