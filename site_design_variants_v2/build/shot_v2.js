const { chromium } = require('playwright'); const fs = require('fs'); const D = '/home/user/lawtracker/site_design_variants_v2';
(async () => { const b = await chromium.launch();
  for (const f of fs.readdirSync(D).filter(x => x.endsWith('.html'))) {
    const n = f.replace('.html', '');
    for (const [tag, w, h, full] of [['сайт', 1440, 900, true], ['телефон', 390, 844, false]]) {
      const c = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: tag === 'телефон' ? 2 : 1 }); const p = await c.newPage(); const errs = [];
      p.on('pageerror', e => errs.push(e.message));
      await p.goto('file://' + D + '/' + f, { waitUntil: 'networkidle' }); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(400);
      const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      const fonts = await p.evaluate(() => [...document.fonts].filter(x => x.status === 'loaded').map(x => x.family).filter((v, i, a) => a.indexOf(v) === i).join(', '));
      await p.screenshot({ path: `${D}/${n}_${tag}.png`, fullPage: full }); console.log(n, tag, 'горизонтальный сдвиг', over, '| шрифты:', fonts, errs.length ? errs : '');
      await c.close(); } }
  await b.close(); })();
