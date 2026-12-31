// Optional browser regression test after generating _site with catalog.py --site.
// Run with node test_reader.cjs and Playwright's Chromium installed.
const assert = require('node:assert/strict');
const { readdirSync } = require('node:fs');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

async function check(page, folder, viewport) {
  const file = resolve('_site/handbuch', folder, 'index.html');
  await page.goto(pathToFileURL(file).href);
  await page.evaluate(() => document.fonts.ready);
  const ids = await page.locator('article > section[id]').evaluateAll(nodes => nodes.map(n => n.id));
  assert(ids.length, folder);
  const chapters = viewport === 'portrait' ? ids.slice(-1) : ids;
  for (const id of chapters) {
    if (viewport === 'mobile') await page.locator('select').selectOption(id);
    else await page.locator(`nav a[href="#${id}"]`).click();
    await page.waitForFunction(id => document.querySelector('.navlink[aria-current=true]')?.hash === '#' + id, id);
    const section = page.locator('article > section#' + id);
    const initial = (await section.boundingBox()).y;
    for (const step of [1, 1, 1, 1, -1, -1, -1, -1, -1, 1]) {
      await page.locator(`[data-step="${step}"]:visible`).click();
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const current = page.locator('.navlink[aria-current=true]');
      const context = `${folder} / ${viewport} / ${id} / step ${step}`;
      assert.equal(await current.getAttribute('href'), '#' + id, context);
      assert.equal(await page.locator('select').inputValue(), id, context);
    }
    assert(Math.abs((await section.boundingBox()).y - initial) < 2, folder + ' / ' + id);
  }
  console.log(folder, viewport, chapters.length, 'chapters OK');
}

async function run() {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    const folders = readdirSync('_site/handbuch', {withFileTypes: true}).filter(d => d.isDirectory());
    assert(folders.length);
    const sizes = {
      desktop: {width: 1360, height: 920},
      mobile: {width: 390, height: 844},
      portrait: {width: 1150, height: 2100},
    };
    for (const [viewport, size] of Object.entries(sizes)) {
      await page.setViewportSize(size);
      for (const folder of folders) await check(page, folder.name, viewport);
    }
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
