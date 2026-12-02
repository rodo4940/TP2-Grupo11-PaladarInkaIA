const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function run() {
  const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {
      if (message.type() === 'error' && !message.location().url.endsWith('/auth/me')) {
        errors.push(message.text());
      }
    });

    const metrics = { MAE: 1, RMSE: 1, WAPE: 0.1, sesgo: 0 };
    const responses = {
      '/ready': { db: 'ok' },
      '/reports/summary': { days: [], categories: [], customers: 0 },
      '/auth/login': { username: 'admin', role: 'admin' },
      '/dashboard': { sales_cent: 0, paid_orders: 0, avg_ticket_cent: null, active_orders: 0, critical_stock: 0, top: [] },
      '/products': [
        { id: 1, name: 'Pizza Margherita', category: 'Pizzas', price_cent: 2990, available: 5 },
        { id: 2, name: 'Agotada', category: 'Pizzas', price_cent: 100, available: 0 },
      ],
      '/cash/current': { open: true, id: 1, opening_cent: 10000, expected_cent: 10000 },
      '/customers': [{ id: 1, name: 'Cliente Demo 1', points: 0, consent: false }],
      '/ai/forecast': { baseline: metrics, ridge: metrics, proyeccion_7d: [] },
      '/settings': {},
    };
    await page.route('**/api/v1/**', route => {
      const endpoint = new URL(route.request().url()).pathname.slice('/api/v1'.length);
      if (endpoint === '/auth/me') return route.fulfill({ status: 401, json: { detail: 'Sin sesión' } });
      return route.fulfill({ json: responses[endpoint] ?? [] });
    });
    await page.goto(process.env.FRONTEND_URL || 'http://127.0.0.1:8123/index.html');
    await page.locator('#u').fill('admin');
    await page.locator('#p').fill('x');
    await page.getByRole('button', { name: 'Ingresar' }).click();
    await page.getByText('Ventas del día').waitFor();

    const nav = page.getByRole('navigation');
    const titles = await nav.locator('.nav').evaluateAll(buttons => buttons.map(b => b.getAttribute('aria-label')));
    assert.equal(titles.length, 17);
    for (const title of titles) {
      const target = nav.locator('button.nav').and(page.locator('[aria-label="' + title + '"]'));
      if (!(await target.isVisible())) await nav.locator('.moreNav summary').click();
      await target.click();
      await page.getByRole('heading', { name: title, exact: true, level: 2 }).waitFor();
      assert.doesNotMatch(await page.locator('main').innerText(), /Error:/, title);
      if (title !== 'POS') continue;

      const add = page.getByRole('button', { name: /^Pizza Margherita/ });
      const remove = page.getByRole('button', { name: 'Quitar Pizza Margherita' });
      const confirm = page.getByRole('button', { name: 'Confirmar pedido' });
      assert.ok(await confirm.isDisabled());
      assert.ok(await page.getByRole('button', { name: /^Agotada/ }).isDisabled());
      await add.click();
      await add.click();
      await page.getByText('2× Pizza Margherita S/ 59.80').waitFor();
      assert.ok(await confirm.isEnabled());
      await remove.click();
      assert.ok(await confirm.isDisabled());
      assert.match(await page.locator('main').innerText(), /Vacío/);
    }
    await page.setViewportSize({ width: 320, height: 700 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
    console.log('OK: login, 17 vistas, carrito y ancho de 320 px.');
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });

