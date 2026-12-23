/**
 * Talking-head puppet renderer.
 * Usage: node puppet/render_talking_head.js <shot.json> <output_dir> [fps] [frames]
 *
 * Shot JSON fields:
 *   character, emotion, dialogue[], scale, char_y, bg_color
 */

const puppeteer = require('../live2d/node_modules/puppeteer');
const fs   = require('fs');
const path = require('path');
const http = require('http');

const ROOT      = path.resolve(__dirname, '..');
const shotPath  = process.argv[2] || 'shots/talking_head.json';
const outputDir = process.argv[3] || 'output/talking_head';
const fps       = parseInt(process.argv[4] || '24');
const framesArg = parseInt(process.argv[5] || '-1');

const shot = JSON.parse(fs.readFileSync(path.join(ROOT, shotPath)));

// ── Duration ──────────────────────────────────────────────────────────────
const totalDuration = (() => {
  let last = 2.0;
  for (const line of (shot.dialogue || [])) {
    const end = (line.start || 0) + (line.duration || 2.5);
    if (end > last) last = end;
  }
  return last + 1.5;
})();
const numFrames = framesArg > 0 ? framesArg : Math.round(fps * totalDuration);
const frameMs   = 1000 / fps;

// ── Blink schedule ────────────────────────────────────────────────────────
const BLINK_IV  = 3.5;
const BLINK_DUR = 0.10;
const blinkTimes = [];
let bt = BLINK_IV * 0.65;
while (bt < totalDuration) {
  blinkTimes.push(bt);
  bt += BLINK_IV + Math.sin(bt * 1.7) * 0.6;
}
const isBlinking = t => blinkTimes.some(b => t >= b && t < b + BLINK_DUR);

// ── Lipsync ───────────────────────────────────────────────────────────────
const lipsync = {};
for (let i = 0; i < (shot.dialogue || []).length; i++) {
  const line = shot.dialogue[i];
  if (!line.lipsync) continue;
  try {
    const lf = JSON.parse(fs.readFileSync(path.join(ROOT, line.lipsync)));
    lipsync[i] = lf.mouthCues || [];
  } catch(e) { console.warn('lipsync missing:', line.lipsync); }
}

const getMouth = (t) => {
  for (let i = 0; i < (shot.dialogue || []).length; i++) {
    if (!lipsync[i]) continue;
    const ls = shot.dialogue[i].start || 0;
    for (const cue of lipsync[i]) {
      if (t >= ls + cue.start && t < ls + cue.end) return cue.value;
    }
  }
  return 'X';
};

// ── HTTP server (serves animation root) ──────────────────────────────────
const PORT = 7892;
const MIME = { '.html':'text/html', '.js':'application/javascript',
               '.json':'application/json', '.png':'image/png' };
function startServer() {
  const srv = http.createServer((req, res) => {
    const fp = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
    if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) {
      res.writeHead(404); res.end(); return;
    }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream' });
    fs.createReadStream(fp).pipe(res);
  });
  srv.listen(PORT);
  return srv;
}

fs.mkdirSync(path.join(ROOT, outputDir), { recursive: true });

(async () => {
  const server  = startServer();
  const browser = await puppeteer.launch({
    headless: true,
    args: ['--no-sandbox','--disable-setuid-sandbox','--disable-dev-shm-usage',
           '--enable-webgl','--ignore-gpu-blacklist'],
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080 });
  page.on('console', msg => {
    const t = msg.text();
    if (!t.includes('[PIXI]') && !t.includes('Deprecat')) console.log('PAGE:', t);
  });

  // Inject shot config before page scripts run
  const cfg = {
    character: shot.character || 'new_character',
    scale:     shot.scale     || 4.0,
    char_x:    shot.char_x    || 960,
    char_y:    shot.char_y    || 1300,
    bg_color:  shot.bg_color  || 0x2b2b3b,
  };
  await page.evaluateOnNewDocument((c) => { window._cfg = c; }, cfg);

  await page.goto(`http://localhost:${PORT}/puppet/viewer.html`);
  await page.waitForFunction(() => window.puppetReady === true, { timeout: 20000 });

  await page.evaluate(e => window.setEmotion(e), shot.emotion || 'neutral');

  console.log(`Rendering ${numFrames} frames | ${shot.emotion || 'neutral'} | ${outputDir}`);

  let elapsed = 0;
  for (let i = 0; i < numFrames; i++) {
    const t = i / fps;

    await page.evaluate((ms, mouth, blink) => {
      window.tick(ms);
      window.setMouth(mouth);
      window.setBlink(blink);
    }, frameMs, getMouth(t), isBlinking(t));

    const outPath = path.join(ROOT, outputDir, `frame_${String(i).padStart(4,'0')}.png`);
    await page.screenshot({ path: outPath });

    elapsed += frameMs;
    if (i % fps === 0) process.stdout.write(`  t=${t.toFixed(1)}s\n`);
  }

  console.log('Done.', outputDir);
  await browser.close();
  server.close();
})();
