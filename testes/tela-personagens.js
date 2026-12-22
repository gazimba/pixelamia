// Teste da tela de personagens. Precisa do motor falso, do programa aberto e de um projeto criado (rode tela.js antes).
// Uso: node testes/tela-personagens.js [pasta das capturas]
const { chromium } = require('playwright')
const pasta = process.argv[2] || '.'
;(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1440, height: 1000 } }), erros = []
  p.setDefaultTimeout(40000)
  p.on('pageerror', e => erros.push(e.message)); p.on('console', m => m.type() === 'error' && erros.push(m.text()))
  const ok = (n, c) => { console.log(c ? 'ok    ' : 'FALHOU', n); if (!c) process.exitCode = 1 }
  await p.goto('http://127.0.0.1:8790/'); await p.click('nav >> text=Personagens')
  await p.waitForSelector('.vazio'); ok('abre vazio', true)
  await p.click('#gerar'); ok('avisa texto vazio', (await p.textContent('#recado')).includes('Escreva'))
  await p.fill('#texto', 'aventureira <i>ruiva</i>'); await p.click('#corpos >> text=Pessoa adulta'); await p.selectOption('#quantas', '2'); await p.click('#gerar')
  await p.waitForFunction(() => document.querySelectorAll('.item').length === 2); ok('cria 2', true)
  await p.click('.item'); ok('3 direções faltando', await p.locator('.vistas .falta').count() === 3); await p.screenshot({ path: pasta + '/p1-frente.png' })
  await p.click('#criarDirecoes'); await p.waitForFunction(() => document.querySelectorAll('.vistas canvas').length === 4); ok('4 direções', true)
  await p.click('#movimentos >> text=Andar'); ok('oferece andar', (await p.textContent('#animar')).includes('andar')); await p.click('#animar')
  await p.waitForSelector('#movimentos .pronto >> text=Andar'); await p.waitForSelector('#refazMovimento >> text=Refazer costas')
  const foto = () => p.evaluate(() => [...document.querySelectorAll('.vistas canvas')].map(c => c.toDataURL()).join())
  await p.waitForTimeout(300); const f = await foto(); await p.waitForTimeout(350); ok('anda na tela', f !== await foto())
  await p.click('#movimentos >> text=Inventar outro'); await p.fill('#mNome', 'Acenar'); await p.fill('#mTexto', 'acena com a mão'); await p.click('#animar')
  await p.waitForSelector('#movimentos .pronto >> text=Acenar'); ok('movimento inventado', true)
  await p.click('#movimentos >> text=Andar'); await p.fill('#dSalvar', 'Heroína'); await p.click('#salvar'); await p.waitForSelector('.item.salvo'); ok('salva', (await p.textContent('#dSalvo')).includes('heroina-v1'))
  await p.waitForFunction(() => document.querySelector('#andamento').style.display === 'none'); await p.screenshot({ path: pasta + '/p2-andando.png' })
  await p.click('#descartar'); await p.waitForFunction(() => document.querySelectorAll('.item').length === 1)
  await p.click('#recado button'); await p.waitForFunction(() => document.querySelectorAll('.item').length === 2); ok('descarta e desfaz', true)
  ok('sem erros na página ' + erros.join(' | '), !erros.length)
  await b.close()
})().catch(e => { console.log('ERRO', e.message); process.exit(1) })
