// Record the DrillingForecast demo video via Chrome DevTools Protocol screencast.
// Usage: node record_demo.js  (requires the app at http://127.0.0.1:8501 and assets/timings.json)
const fs = require('fs');
const os = require('os');
const path = require('path');
const puppeteer = require(process.env.PUPPETEER_CORE || 'puppeteer-core');

const HERE = __dirname;
const FRAMES_DIR = process.env.DEMO_FRAMES_DIR || path.join(os.tmpdir(), 'drilling_demo_frames');
const APP = process.env.APP_URL || 'http://127.0.0.1:8501';
const timings = JSON.parse(fs.readFileSync(path.join(HERE, 'timings.json'), 'utf8'));
const byId = Object.fromEntries(timings.map(s => [s.id, s]));

if (fs.existsSync(FRAMES_DIR)) {
  for (const f of fs.readdirSync(FRAMES_DIR)) fs.unlinkSync(path.join(FRAMES_DIR, f));
} else fs.mkdirSync(FRAMES_DIR, { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const clock = () => Date.now() / 1000;

const OVERLAY_SCRIPT = `
(() => {
  if (location.protocol === 'file:') return;
  const style = document.createElement('style');
  style.textContent = \`
    #demo-cursor { position: fixed; width: 22px; height: 22px; border-radius: 50%; border: 2.5px solid #2f6fed;
      background: rgba(47,111,237,.18); box-shadow: 0 0 0 4px rgba(47,111,237,.12), 0 2px 8px rgba(15,31,51,.25);
      z-index: 2147483647; pointer-events: none; transform: translate(-50%,-50%); left: -100px; top: -100px;
      transition: width .12s, height .12s, background .12s; }
    #demo-cursor.down { width: 15px; height: 15px; background: rgba(47,111,237,.4); }
    .demo-ripple { position: fixed; width: 22px; height: 22px; border-radius: 50%; border: 2px solid #f97316;
      z-index: 2147483646; pointer-events: none; transform: translate(-50%,-50%) scale(1); animation: demo-ripple .55s ease-out forwards; }
    @keyframes demo-ripple { to { transform: translate(-50%,-50%) scale(3.2); opacity: 0; } }
    #demo-caption { position: fixed; left: 50%; bottom: 26px; transform: translateX(-50%) translateY(12px);
      display: flex; align-items: center; gap: 12px; padding: 11px 22px; border-radius: 999px; z-index: 2147483645;
      background: rgba(11,22,38,.93); border: 1px solid rgba(148,163,184,.3); color: #e2e8f0; font: 500 17px/1.25 "Segoe UI", sans-serif;
      box-shadow: 0 14px 40px rgba(2,6,23,.35); opacity: 0; transition: opacity .3s ease, transform .3s ease; white-space: nowrap;
      backdrop-filter: blur(8px); }
    #demo-caption.show { opacity: 1; transform: translateX(-50%) translateY(0); }
    #demo-caption .step { color: #93c5fd; font-weight: 700; letter-spacing: .02em; }
    #demo-caption .sep { width: 1px; height: 16px; background: rgba(148,163,184,.35); }
    #demo-badge { position: fixed; right: 24px; bottom: 30px; z-index: 2147483644; display: flex; align-items: center; gap: 7px;
      padding: 6px 12px; border-radius: 999px; background: rgba(11,22,38,.85); color: #fecaca; font: 700 11px/1 "Segoe UI", sans-serif;
      letter-spacing: .12em; border: 1px solid rgba(248,113,113,.35); pointer-events: none; }
    #demo-badge i { width: 7px; height: 7px; border-radius: 50%; background: #f87171; animation: demo-blink 1.4s infinite; }
    @keyframes demo-blink { 50% { opacity: .25; } }
  \`;
  const init = () => {
    if (!document.body || !document.documentElement) return;
    (document.head || document.documentElement).appendChild(style);
    const cursor = document.createElement('div'); cursor.id = 'demo-cursor'; document.body.appendChild(cursor);
    const cap = document.createElement('div'); cap.id = 'demo-caption';
    cap.innerHTML = '<span class="step"></span><span class="sep"></span><span class="text"></span>';
    document.body.appendChild(cap);
    const badge = document.createElement('div'); badge.id = 'demo-badge'; badge.innerHTML = '<i></i> DEMO';
    document.body.appendChild(badge);
    window.addEventListener('mousemove', e => {
      cursor.style.left = e.clientX + 'px'; cursor.style.top = e.clientY + 'px';
    }, true);
    window.addEventListener('mousedown', () => cursor.classList.add('down'), true);
    window.addEventListener('mouseup', () => cursor.classList.remove('down'), true);
    window.addEventListener('click', e => {
      const r = document.createElement('span'); r.className = 'demo-ripple';
      r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
      document.body.appendChild(r); setTimeout(() => r.remove(), 600);
    }, true);
    window.__demoCaption = (step, text) => {
      cap.querySelector('.step').textContent = step;
      cap.querySelector('.text').textContent = text;
      cap.classList.add('show');
    };
  };
  const boot = () => { if (document.body) init(); else setTimeout(boot, 25); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
`;

let cursor = { x: 1250, y: 420 };

async function glide(page, x, y, steps = 18, delay = 16) {
  const sx = cursor.x, sy = cursor.y;
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    await page.mouse.move(sx + (x - sx) * e, sy + (y - sy) * e);
    await sleep(delay);
  }
  cursor = { x, y };
}

async function findRect(page, selector, text = null, withinText = null, scroll = false) {
  return await page.evaluate(({ selector, text, withinText, scroll }) => {
    let root = document;
    if (withinText) {
      const cards = [...document.querySelectorAll('.card')];
      root = cards.find(c => (c.querySelector('h3')?.innerText || '').includes(withinText))
        || cards.find(c => (c.innerText || '').includes(withinText));
      if (!root) return null;
    }
    const els = [...root.querySelectorAll(selector)];
    const el = text ? els.find(e => ((e.innerText || e.textContent || '').trim()).includes(text)) : els[0];
    if (!el) return null;
    if (scroll) el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, left: r.left, top: r.top, w: r.width, h: r.height };
  }, { selector, text, withinText, scroll });
}

async function clickAt(page, rect, wait = 180) {
  await glide(page, rect.x, rect.y, 16, 14);
  await sleep(120);
  await page.mouse.down();
  await sleep(70);
  await page.mouse.up();
  await sleep(wait);
}

async function clickEl(page, selector, text = null, withinText = null, wait = 250) {
  const r = await findRect(page, selector, text, withinText, true);
  if (!r) throw new Error(`Element not found: ${selector} / ${text} / ${withinText}`);
  await clickAt(page, r, wait);
}

async function scrollTo(page, y, wait = 1000) {
  await page.evaluate(top => window.scrollTo({ top, behavior: 'smooth' }), y);
  await sleep(wait);
}

async function hoverCanvas(page, withinText, fx = 0.55, fy = 0.52) {
  const r = await findRect(page, 'canvas', null, withinText);
  if (!r) return;
  const y = r.top + r.h * fy;
  await glide(page, r.left + r.w * (fx - 0.16), y, 22, 16);
  await sleep(200);
  // move across several points so ECharts shows a tooltip with values
  for (let i = 0; i <= 16; i++) {
    await page.mouse.move(r.left + r.w * (fx - 0.14 + 0.28 * i / 16), y);
    await sleep(38);
  }
  await sleep(450);
}

async function main() {
  const browser = await puppeteer.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--hide-scrollbars', '--force-device-scale-factor=1', '--font-render-hinting=none'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
  await page.evaluateOnNewDocument(OVERLAY_SCRIPT);
  page.setDefaultTimeout(60000);

  const client = await page.createCDPSession();
  const frames = [];
  let recStart = null;
  client.on('Page.screencastFrame', ev => {
    const ts = clock() - recStart;
    const name = `f_${String(frames.length).padStart(6, '0')}.jpg`;
    fs.writeFileSync(path.join(FRAMES_DIR, name), Buffer.from(ev.data, 'base64'));
    frames.push({ ts: +ts.toFixed(3), file: name });
    client.send('Page.screencastFrameAck', { sessionId: ev.sessionId }).catch(() => {});
  });

  recStart = clock();
  await client.send('Page.startScreencast', { format: 'jpeg', quality: 86, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  const scenes = [];

  const startScene = async (id) => {
    cursor = { x: 1220, y: 430 };
    await page.mouse.move(cursor.x, cursor.y);
    const sc = byId[id];
    await page.evaluate(([step, text]) => window.__demoCaption && window.__demoCaption(step, text), [sc.step, sc.caption]).catch(() => {});
    return { id, start: +(clock() - recStart).toFixed(3), target: sc.target_duration };
  };
  const endScene = async (s) => {
    const elapsed = clock() - recStart - s.start;
    const remain = Math.max(0, s.target - elapsed);
    await sleep(remain * 1000);
    scenes.push({ id: s.id, start: s.start, end: +(clock() - recStart).toFixed(3), target: s.target });
    console.log(s.id, 'target', s.target, 'actual', +(clock() - recStart - s.start).toFixed(2));
  };

  // ---------- Scene 1: intro ----------
  await page.goto('file:///' + path.join(HERE, 'intro.html').replace(/\\/g, '/'), { waitUntil: 'load' });
  await sleep(350);
  let s = await startScene('01_intro');
  await endScene(s);

  // ---------- Scene 2: overview ----------
  await page.goto(APP, { waitUntil: 'networkidle2' });
  await sleep(2600);
  s = await startScene('02_overview');
  // hover KPI M and P
  await glide(page, 430, 350, 26, 16);
  await sleep(650);
  await glide(page, 1080, 350, 22, 16);
  await sleep(550);
  // chart card: P tab
  await clickEl(page, '.target-tab', 'Давление P', 'Факт и прогноз по глубине', 1100);
  await hoverCanvas(page, 'Факт и прогноз по глубине', 0.6, 0.48);
  // back to M
  await clickEl(page, '.target-tab', 'Момент M', 'Факт и прогноз по глубине', 1000);
  await hoverCanvas(page, 'Факт и прогноз по глубине', 0.42, 0.5);
  await scrollTo(page, 560, 1400);
  await glide(page, 620, 560, 22, 18);
  await sleep(900);
  await scrollTo(page, 1120, 1300);
  await glide(page, 980, 640, 22, 18);
  await sleep(900);
  await endScene(s);

  // ---------- Scene 3: forecast ----------
  await clickEl(page, 'a.nav-item', 'Прогноз и факт', null, 2200);
  s = await startScene('03_forecast');
  await hoverCanvas(page, 'Крутящий момент на роторе', 0.58, 0.46);
  await scrollTo(page, 700, 1300);
  // quick prediction on depth 5300
  await clickEl(page, '.forecast-live-form input', null, null, 250);
  await page.keyboard.down('Control'); await page.keyboard.press('KeyA'); await page.keyboard.up('Control');
  await page.keyboard.type('5300', { delay: 120 });
  await sleep(250);
  await clickEl(page, '.forecast-live-form button', 'Рассчитать', null, 1700);
  const res = await findRect(page, '.predict-result', null, null, false);
  if (res) { await glide(page, res.x, res.y, 20, 16); await sleep(1700); }
  await scrollTo(page, 420, 900);
  await endScene(s);

  // ---------- Scene 4: quality ----------
  await clickEl(page, 'a.nav-item', 'Качество моделей', null, 1800);
  s = await startScene('04_quality');
  const qChart = await findRect(page, '.quality-chart canvas');
  if (qChart) { await glide(page, qChart.left + qChart.w * 0.25, qChart.top + qChart.h * 0.35, 24, 16); await sleep(900); }
  await clickEl(page, '.target-tab', 'Давление P', 'Исследовательские метрики', 1100);
  await hoverCanvas(page, 'Исследовательские метрики', 0.55, 0.5);
  await clickEl(page, '.target-tab', 'Момент M', 'Исследовательские метрики', 900);
  await scrollTo(page, 560, 1200);
  await glide(page, 1000, 700, 22, 18);
  await sleep(1000);
  await endScene(s);

  // ---------- Scene 5: anomalies ----------
  await clickEl(page, 'a.nav-item', 'Аномалии', null, 1800);
  s = await startScene('05_anomalies');
  await glide(page, 530, 360, 22, 16);
  await sleep(700);
  await glide(page, 1060, 360, 20, 16);
  await sleep(650);
  // change torque threshold 0.5 -> 0.3
  const inp = await findRect(page, 'input.input-threshold', null, null, true);
  if (inp) {
    await clickAt(page, inp, 200);
    await page.keyboard.press('End');
    for (let k = 0; k < 8; k++) { await page.keyboard.press('Backspace'); await sleep(35); }
    await page.keyboard.type('0.3', { delay: 160 });
    await sleep(2400);
  }
  await glide(page, 520, 360, 20, 16);
  await sleep(900);
  await scrollTo(page, 360, 1100);
  await glide(page, 980, 520, 22, 18);
  await sleep(1100);
  await endScene(s);

  // ---------- Scene 6: data ----------
  await clickEl(page, 'a.nav-item', 'Данные ГТИ', null, 1600);
  s = await startScene('06_data');
  await clickEl(page, '.search-input', null, null, 250);
  await page.keyboard.type('Песчаник', { delay: 95 });
  await sleep(1500);
  await glide(page, 590, 280, 22, 16);
  await sleep(800);
  await clickEl(page, '.measurements-table th:nth-child(3) .th-sort', null, null, 1100);
  await glide(page, 700, 560, 22, 18);
  await sleep(700);
  await scrollTo(page, 420, 1000);
  await glide(page, 1050, 700, 22, 18);
  await sleep(900);
  await endScene(s);

  // ---------- Scene 7: about ----------
  await clickEl(page, 'a.nav-item', 'О системе', null, 1600);
  s = await startScene('07_about');
  await glide(page, 760, 470, 24, 16);
  await sleep(700);
  await scrollTo(page, 640, 1300);
  await glide(page, 960, 520, 22, 18);
  await sleep(1100);
  await scrollTo(page, 1180, 1300);
  await glide(page, 800, 560, 22, 18);
  await sleep(1400);
  await endScene(s);

  // ---------- Scene 8: final ----------
  await page.goto('file:///' + path.join(HERE, 'final.html').replace(/\\/g, '/'), { waitUntil: 'load' });
  await sleep(400);
  s = await startScene('08_final');
  await endScene(s);

  await client.send('Page.stopScreencast').catch(() => {});
  await sleep(300);
  const recEnd = clock() - recStart;
  fs.writeFileSync(path.join(HERE, 'timeline.json'), JSON.stringify({ recording_end: +recEnd.toFixed(3), scenes, frames }, null, 1));
  console.log('frames', frames.length, 'duration', recEnd.toFixed(1), 's');
  await browser.close();
}

main().catch(err => { console.error(err); process.exit(1); });
