// Course rule guard: the client's name must not appear anywhere a user can see it.
// Checks what is on screen, not the code or the JS bundle: visible text, aria-labels, titles, placeholders, alt text and
// the tab title, on the log-in page, every screen for every role in light and dark, and Display mode.
//
// Run with the app running (backend + `npm run dev`):   npm run check:client-name [-- http://localhost:5173]
// Uses a local Chrome in headless mode (CHROME=/path/to/chrome to override). No extra packages.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const URL0 = process.argv[2] || 'http://localhost:5173/';
const CHROME = process.env.CHROME || {
  darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  win32: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
}[process.platform] || 'google-chrome';
const BAD = /dsv/i;
// UX fix 16: the language files hold every UI text in every language, so they are checked too (no app needed for this part)
for (const lang of ['en', 'zh']) {
  const txt = readFileSync(new URL(`../src/locales/${lang}.json`, import.meta.url), 'utf8');
  const m = txt.match(BAD);
  if (m) { console.error(`Client name in src/locales/${lang}.json: …${txt.slice(Math.max(0, m.index - 40), m.index + 40)}…`); process.exit(1); }
}
const PORT = 9300 + Math.floor(Math.random() * 500);
const ROLES = ['Inbound supervisor', 'Outbound supervisor', 'Planner', 'Operations manager', 'Data owner'];

const prof = mkdtempSync(join(tmpdir(), 'cn-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 60 && !ws; i++) {
  try { ws = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find(x => x.type === 'page')?.webSocketDebuggerUrl; } catch { /* starting */ }
  await sleep(250);
}
if (!ws) { console.error('Could not start Chrome. Set CHROME=/path/to/chrome.'); process.exit(2); }
const sock = new WebSocket(ws);
await new Promise(r => sock.addEventListener('open', r));
let id = 0; const pend = new Map();
sock.addEventListener('message', e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } });
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); sock.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => {
  const r = await Promise.race([send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }), sleep(10000).then(() => null)]);
  return r?.result?.result?.value;
};
const until = async (expr, ms = 15000) => { for (let t = 0; t < ms; t += 200) { if (await ev(expr)) return true; await sleep(200); } return false; };

// Everything a person can read or hear on the page right now (not URLs: the repo name is in the base path)
const SEEN = `(() => {
  const parts = [document.title, document.body.innerText];
  document.querySelectorAll('[aria-label],[title],[placeholder],[alt],[aria-description]').forEach(e => {
    for (const a of ['aria-label', 'title', 'placeholder', 'alt', 'aria-description']) if (e.getAttribute(a)) parts.push(e.getAttribute(a));
  });
  document.querySelectorAll('svg title, svg text, svg desc').forEach(e => parts.push(e.textContent));
  document.querySelectorAll('meta[name],meta[property]').forEach(m => parts.push(m.getAttribute('content') || ''));
  return parts.join('\\n');
})()`;
const hits = [];
const check = async where => {
  const txt = (await ev(SEEN)) || '';
  for (const line of txt.split('\n')) if (BAD.test(line)) hits.push(`${where}: ${line.trim().slice(0, 160)}`);
};

await send('Page.enable'); await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL0 });
await sleep(1500);
let screens = 0;
const seen = new Set();
for (const theme of ['light', 'dark']) {
  for (const role of ROLES) {
    await ev(`(()=>{localStorage.clear();localStorage.setItem('whtwin.ui.v1',JSON.stringify({theme:'${theme}',protoHidden:false,tlOpen:true,idleOn:false}));location.reload();})()`);
    if (!(await until(`document.querySelectorAll('.lg-role').length > 0`))) { hits.push(`log-in page (${theme}): did not load`); continue; }
    if (role === ROLES[0]) await check(`log-in page (${theme})`);
    await ev(`[...document.querySelectorAll('.lg-role')].find(b => b.querySelector('.lg-role-name').textContent === ${JSON.stringify(role)}).click()`);
    await until(`!!document.querySelector('#view h1')`);
    await sleep(600);
    // the "?" help panel only shows its text when open
    if (await ev(`!!document.querySelector('.help-btn')`)) {
      await ev(`document.querySelector('.help-btn').click()`); await sleep(300);
      await check(`${role} · help panel (${theme})`);
      await ev(`document.querySelector('.help-btn').click()`);
    }
    const names = (await ev(`[...document.querySelectorAll('nav.side button:not(.ngrp)')].map(b => b.textContent.trim()).filter(Boolean)`)) || [];
    for (const n of names) {
      await ev(`[...document.querySelectorAll('nav.side button:not(.ngrp)')].find(b => b.textContent.trim() === ${JSON.stringify(n)})?.click()`);
      await sleep(900);
      await until(`!document.querySelector('.loading, [aria-busy="true"]')`, 4000);
      await ev(`document.querySelectorAll('details').forEach(d => d.open = true)`);   // folded text counts too
      await check(`${role} · ${n} (${theme})`);
      seen.add(`${role} · ${await ev(`document.querySelector('#view h1')?.textContent`)}`);
      screens++;
    }
    // Display mode (the idle screen)
    await ev(`[...document.querySelectorAll('nav.side button')].find(b => b.textContent.trim() === 'Dashboard')?.click()`);
    await sleep(900);
    if (await ev(`!!document.querySelector('.dash-disp')`)) {
      await ev(`document.querySelector('.dash-disp').click()`);
      if (await until(`!!document.querySelector('.display')`, 4000)) { await sleep(500); await check(`${role} · Display mode (${theme})`); screens++; }
    }
  }
}
sock.close(); chrome.kill();
await new Promise(r => { chrome.once('exit', r); setTimeout(r, 3000); });
try { rmSync(prof, { recursive: true, force: true, maxRetries: 3 }); } catch { /* a temp folder left behind is harmless */ }
if (hits.length) {
  console.error(`The client's name is visible in ${hits.length} place(s):\n` + [...new Set(hits)].join('\n'));
  process.exit(1);
}
console.log(`No client name visible: log-in page, help panel, ${screens} screen views (${seen.size} distinct role × screen pairs) and Display mode, 5 roles, light and dark.`);
if (process.env.LIST) console.log([...seen].join('\n'));
