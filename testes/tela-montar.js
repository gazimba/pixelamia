// Teste de Montar cena. Rode tela.js antes: ela usa os objetos que ele criou.
// Uso: node testes/tela-montar.js [pasta das capturas]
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
  const pecas = n => p.waitForFunction(n => document.querySelectorAll('.peca').length === n, n),
    lugar = () => p.evaluate(() => itens.at(-1).pecas.at(-1)),
    clicar = t => p.click(`.cenaAberta .opcoes >> text="${t}"`)
  await p.goto('http://127.0.0.1:8790/')
  await p.click('nav >> text=Montar cena')
  await p.waitForSelector('.cenas .vazio')
  await p.waitForSelector('.miniaturas button')
  ok('começa sem nada para colocar', await p.isDisabled('#colocar'))
  await p.locator('.miniaturas button').nth(0).click()
  await p.locator('.miniaturas button').nth(1).click()
  await p.click('#comecar')
  await pecas(2)
  ok('uma cena para cada item', (await p.locator('.cenaAberta.marcada').count()) === 2)
  await p.locator('.miniaturas button').nth(0).click()
  ok('avisa em quantas cenas vai', (await p.textContent('#colocar')).includes('2 cenas'))
  await p.click('#colocar')
  await pecas(4)
  ok('o mesmo item entra nas duas', true)
  const antes = await lugar(),
    caixa = await p.locator('.peca').last().boundingBox(),
    meio = [caixa.x + caixa.width / 2, caixa.y + caixa.height / 2]
  await p.mouse.move(...meio)
  await p.mouse.down()
  await p.mouse.move(meio[0] - 40, meio[1] - 30, { steps: 4 })
  await p.mouse.up()
  await p.waitForSelector('.peca[aria-pressed=true]')
  const depois = await lugar()
  ok('arrastar move só naquela cena', depois.x < antes.x && depois.y < antes.y)
  await p.keyboard.press('ArrowRight')
  await p.waitForFunction(x => itens.at(-1).pecas.at(-1).x === x + 1, depois.x)
  ok('a seta anda um pixel', true)
  await clicar('Espelhar')
  await p.waitForFunction(() => itens.at(-1).pecas.at(-1).espelhada)
  await clicar('Para trás')
  await p.waitForFunction(() => itens.at(-1).pecas[0].espelhada)
  ok('espelha e vai para trás', await p.isDisabled('.cenaAberta .opcoes >> text="Para trás"'))
  await clicar('Repetir')
  await pecas(5)
  await clicar('Tirar')
  await pecas(4)
  await p.click('#desfazer')
  await pecas(5)
  ok('desfaz', true)
  await p.screenshot({ path: pasta + '/c1-montar.png' })
  await p.locator('.nomeDaCena').last().fill('Mesa da vila')
  await p.keyboard.press('Tab')
  await p.locator('.cenaAberta').last().locator('text="Salvar"').click()
  await p.waitForSelector('text=Salva em mesa-da-vila-v1.png')
  ok('salva', true)
  await p.locator('.cenaAberta').first().locator('text="Descartar"').click()
  await p.waitForFunction(() => itens.length === 1)
  await p.click('#recado button')
  await p.waitForFunction(() => itens.length === 2)
  ok('descarta e desfaz', true)
  await p.click('nav >> text=Biblioteca')
  await p.click('#tipos >> text=Cenas')
  await p.waitForSelector('.item >> text=Mesa da vila')
  await p.click('.item >> text=Mesa da vila')
  await p.click('#abrir')
  await p.waitForSelector('.cenaAberta')
  ok('a biblioteca abre a cena', p.url().endsWith('/montar') && (await p.locator('.cenaAberta.marcada').count()) === 1)
  ok('sem erros na página: ' + erros.join(' | '), !erros.length)
  await b.close()
})().catch(e => {
  console.error(e)
  process.exit(1)
})
