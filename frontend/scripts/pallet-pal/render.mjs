// Renders every SVG frame in a folder to a transparent 480 x 480 PNG with headless Chrome (exact SVG rendering).
// Usage: node render.mjs <dir with *.svg>   (writes <name>.png next to each)
import { spawn } from 'node:child_process';
import { readdirSync, readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const DIR = process.argv[2];
const PORT = 9600 + Math.floor(Math.random() * 300);
const prof = mkdtempSync(join(tmpdir(), 'pal-'));
const CHROME = process.env.CHROME || {
  darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  win32: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
}[process.platform] || 'google-chrome';
const ch = spawn(CHROME,
  ['--headless=new', '--disable-gpu', '--no-first-run', `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let tab; for (let i = 0; i < 60 && !tab; i++) { await sleep(250); try { tab = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find(t => t.type === 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) wait.get(m.id)?.(m.result); };
const send = (method, params = {}) => new Promise(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 480, height: 480, deviceScaleFactor: 1, mobile: false });
await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
await send('Page.navigate', { url: 'data:text/html,<html><body style="margin:0;background:transparent"></body></html>' }); await sleep(400);
const files = readdirSync(DIR).filter(f => f.endsWith('.svg')).sort();
for (const f of files) {
  const svg = readFileSync(join(DIR, f), 'utf8');
  await send('Runtime.evaluate', { expression: `document.body.innerHTML = ${JSON.stringify(svg)}`, awaitPromise: false });
  const s = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: 480, height: 480, scale: 1 } });
  writeFileSync(join(DIR, f.replace('.svg', '.png')), Buffer.from(s.data, 'base64'));
}
console.log('rendered', files.length);
await send('Browser.close'); process.exit(0);
