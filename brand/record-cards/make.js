// node brand/record-cards/make.js [NAME...]   draws cards.json to NAME.png (1200x675 at 2x); exits 1 if words do not fit
const { chromium } = require(process.env.PLAYWRIGHT || require('os').homedir() + '/.claude/surface/node_modules/playwright-core');
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '../..');
const cards = JSON.parse(fs.readFileSync(path.join(__dirname, 'cards.json')));
const totals = JSON.parse(fs.readFileSync(path.join(root, 'docs/record.json'))).totals;
const page = fs.readFileSync(path.join(root, 'docs/index.html'), 'utf8');
const lens = [...page.matchAll(/<svg class="lens".*?<\/svg>/gs)].map(m => m[0]);
const mark = page.match(/<svg class="mark".*?<\/svg>/s)[0];
const body = c => c.record
  ? `<div><h1>${c.h}</h1><div class="three">${['accepted', 'waiting', 'refused'].map((k, i) => `<div>${lens[i]}<b>${totals[k]}</b><span>${['accepted', 'waiting for an answer', 'turned down'][i]}</span></div>`).join('')}</div></div>`
  : `<div><h1>${c.h}</h1><p class="say">${c.p}</p></div><div class="art">${fs.readFileSync(path.join(root, 'record/drawings', c.draw + '.svg'), 'utf8')}</div>`;
(async () => {
  const browser = await chromium.launch({ channel: 'chrome' }); let bad = 0;
  await Promise.all((process.argv.length > 2 ? process.argv.slice(2) : Object.keys(cards)).map(async name => {
    const c = cards[name], p = await browser.newPage({ viewport: { width: 1200, height: 675 }, deviceScaleFactor: 2 });
    await p.goto('file://' + path.join(__dirname, 'card.html'));
    await p.evaluate(([html, dark, record]) => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; document.body.className = record ? 'record' : ''; document.body.innerHTML = html; },
      [`<svg class="defs"><defs><clipPath id="lens-clip"><circle cx="19" cy="19" r="17"/></clipPath></defs></svg>${body(c)}<footer><span>${c.f}</span><span>${mark}runquorum.site</span></footer>`, c.dark, c.record]);
    await p.evaluate(() => document.fonts.ready);
    const over = await p.evaluate(() => [...document.querySelectorAll('h1,p,footer,.art,.three')].filter(e => { const r = e.getBoundingClientRect(); return r.right > 1142 || r.bottom > 628 || e.scrollWidth > e.clientWidth + 1; }).map(e => e.tagName + e.className));
    if (over.length) { bad = 1; console.log(name, 'DOES NOT FIT', over); } else console.log(name, 'fits');
    await p.screenshot({ path: path.join(__dirname, name + '.png') });
  }));
  await browser.close(); process.exit(bad);
})();
