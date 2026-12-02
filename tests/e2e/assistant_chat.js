const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function run() {
  const address = process.env.FRONTEND_URL || 'http://127.0.0.1:8000/';
  const password = process.env.PALADAR_TEST_PASSWORD;
  if (!password) throw Error('Define PALADAR_TEST_PASSWORD para una cuenta con acceso al asistente.');
  const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(new URL('/#asistente', address).href);
    await page.locator('#u').fill(process.env.PALADAR_TEST_USER || 'admin');
    await page.locator('#p').fill(password);
    await page.locator('#p').press('Enter');
    await page.locator('.chatWelcome').waitFor();
    if (process.env.CHAT_CAPTURE) await page.screenshot({ path: process.env.CHAT_CAPTURE });

    const chat = page.locator('.inkaChat');
    const input = chat.getByRole('textbox', { name: 'Pregunta' });
    const replies = chat.locator('.reply');
    async function send(question, pattern) {
      const before = await replies.count();
      await input.fill(question);
      await input.press('Enter');
      await replies.nth(before).waitFor();
      assert.match(await replies.nth(before).innerText(), pattern);
    }
    await chat.getByRole('button', { name: '¿Cuánto vendimos hoy?', exact: true }).click();
    await replies.first().waitFor();
    assert.match(await replies.first().innerText(), /Ventas netas para hoy/);
    await send('¿Y ayer?', /Ventas netas para ayer/);
    await input.fill('borrador de inventario');
    await page.reload();
    await replies.nth(1).waitFor();
    assert.equal(await input.inputValue(), 'borrador de inventario');
    await page.getByRole('button', { name: 'Ver pronóstico ↗' }).click();
    await page.locator('.compactChat .reply').nth(1).waitFor();
    await page.getByRole('button', { name: 'Abrir chat completo ↗' }).click();

    await chat.getByRole('button', { name: '+ Nuevo chat', exact: true }).click();
    assert.equal(await input.inputValue(), '');
    await chat.getByRole('button', { name: 'Historial' }).click();
    await page.locator('.chatHistory').getByRole('button', { name: '¿Cuánto vendimos hoy?' }).click();
    assert.equal(await input.inputValue(), 'borrador de inventario');
    await page.route('**/api/v1/ai/ask', route => route.abort('failed'), { times: 1 });
    await input.fill('stock de mozzarella');
    await input.press('Enter');
    await chat.getByRole('button', { name: 'Reintentar' }).click();
    await replies.nth(2).waitFor();
    assert.match(await replies.nth(2).innerText(), /Mozzarella/);
    assert.equal(await chat.locator('.mine').count(), 3);

    await page.setViewportSize({ width: 320, height: 660 });
    await send('pedidos demorados', /Pedidos/i);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await input.fill('línea uno');
    await input.press('Shift+Enter');
    assert.equal(await input.inputValue(), 'línea uno\n');
    await page.getByLabel('Abrir menú').click();
    await page.locator('.signout').click();
    await page.locator('#login').waitFor();
    assert.equal(await page.evaluate(() => sessionStorage.getItem('paladar.chat.v1')), null);
    assert.deepEqual(errors, []);
    console.log('OK: consultas reales, seguimiento, borrador, historial, recarga, pronóstico, reintento, móvil y cierre de sesión.');
  } finally { await browser.close(); }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
