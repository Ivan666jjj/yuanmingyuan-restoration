#!/usr/bin/env node
// 轻量级端到端冒烟测试：校验核心中英文路由、桌面与移动端三维沙盘交互/防遮挡、0 水平溢出及 0 控制台报错。
// 用法：npm run build && npm run smoke  （需先安装 playwright-core 或 playwright，CI 自动按需临时安装）

import fs from 'node:fs/promises';
import fsSync from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DIST_DIR = path.join(ROOT, 'dist');
const PUBLIC_DIR = path.join(ROOT, 'public');
const BASE_PATH = '/yuanmingyuan-restoration';
const CDN_PREFIX = 'https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@main/public/';

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.glb': 'model/gltf-binary',
};

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=',
  'base64',
);

const CORE_ROUTES = [
  '/',
  '/en/',
  '/gallery/',
  '/en/gallery/',
  '/gallery/zhengdaguangming/',
  '/en/gallery/zhengdaguangming/',
  '/3d/',
  '/contribute/',
  '/method/',
];

async function loadPlaywright() {
  try {
    return await import('playwright-core');
  } catch {
    try {
      return await import('playwright');
    } catch {
      const req = createRequire(import.meta.url);
      for (const pkg of ['playwright-core', 'playwright']) {
        try {
          return req(pkg);
        } catch {
          // continue searching NODE_PATH / paths
        }
      }
      const searchRoots = [
        ...(process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean),
        ...(process.env.PATH || '')
          .split(path.delimiter)
          .filter((d) => d.endsWith(`${path.sep}.bin`) || d.endsWith('node_modules/.bin'))
          .map((d) => path.dirname(d)),
      ];
      for (const dir of searchRoots) {
        for (const pkg of ['playwright-core', 'playwright']) {
          const entry = path.join(dir, pkg, 'index.mjs');
          if (fsSync.existsSync(entry)) return await import(entry);
        }
      }
    }
  }
  console.error(
    '[smoke] 未检测到 playwright-core 或 playwright。\n' +
      '请先运行：npm install --no-save playwright-core  或  npx -p playwright-core npm run smoke',
  );
  process.exit(1);
}

function resolveChromeExecutable(pw) {
  const candidates = [
    process.env.PLAYWRIGHT_CHROME_PATH,
    pw?.chromium?.executablePath?.(),
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const p of candidates) {
    if (fsSync.existsSync(p)) return p;
  }
  return undefined;
}

async function resolveStaticFile(rootDir, relPath) {
  const normalized = path.normalize(decodeURIComponent(relPath.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
  let target = path.join(rootDir, normalized);
  if (!target.startsWith(rootDir)) return null;
  try {
    const stat = await fs.stat(target);
    if (stat.isDirectory()) {
      target = path.join(target, 'index.html');
      await fs.access(target);
    }
    return target;
  } catch {
    if (!path.extname(target)) {
      const asIndex = path.join(target, 'index.html');
      try {
        await fs.access(asIndex);
        return asIndex;
      } catch {
        return null;
      }
    }
    return null;
  }
}

function startDistServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer(async (req, res) => {
      try {
        const reqPath = (req.url || '/').split('?')[0];
        if (reqPath !== BASE_PATH && !reqPath.startsWith(`${BASE_PATH}/`)) {
          res.writeHead(404);
          res.end('Not found');
          return;
        }
        const rel = reqPath.slice(BASE_PATH.length) || '/';
        const filePath = await resolveStaticFile(DIST_DIR, rel);
        if (!filePath) {
          res.writeHead(404);
          res.end('Not found');
          return;
        }
        const ext = path.extname(filePath).toLowerCase();
        res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
        fsSync.createReadStream(filePath).pipe(res);
      } catch (e) {
        res.writeHead(500);
        res.end(String(e));
      }
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function setupContextRoutes(context, origin) {
  await context.route('**/*', async (route) => {
    const url = route.request().url();
    if (url.startsWith(origin) || url.startsWith('data:') || url.startsWith('blob:')) {
      await route.continue();
      return;
    }
    if (url.startsWith(CDN_PREFIX)) {
      const rel = url.slice(CDN_PREFIX.length);
      const localFile = (await resolveStaticFile(DIST_DIR, rel)) || (await resolveStaticFile(PUBLIC_DIR, rel));
      if (localFile) {
        const ext = path.extname(localFile).toLowerCase();
        const body = await fs.readFile(localFile);
        await route.fulfill({
          status: 200,
          contentType: MIME_TYPES[ext] || 'application/octet-stream',
          body,
        });
        return;
      }
    }
    // Stub external images/fonts in CI so third-party CDNs cannot introduce flakiness or console errors
    const cleanUrl = url.split('?')[0].toLowerCase();
    if (/\.(png|jpg|jpeg|webp|gif|svg|ico)$/.test(cleanUrl)) {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'text/plain', body: '' });
  });
}

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

async function appendStepSummary(rows) {
  const summaryPath = process.env.GITHUB_STEP_SUMMARY?.trim();
  if (!summaryPath) return;
  const passed = rows.filter((r) => r.ok).length;
  const lines = [
    passed === rows.length
      ? `### ✅ Playwright 冒烟检查通过（${passed}/${rows.length} 项）`
      : `### ❌ Playwright 冒烟检查失败（通过 ${passed}/${rows.length} 项）`,
    '',
    '| 检查项 | 结果 | 实测详情 |',
    '| --- | --- | --- |',
    ...rows.map((r) => `| ${r.name} | ${r.ok ? '✅ 通过' : '❌ 失败'} | ${r.detail} |`),
    '',
  ];
  await fs.appendFile(summaryPath, lines.join('\n'), 'utf8');
}

async function main() {
  if (!fsSync.existsSync(DIST_DIR)) {
    console.error('[smoke] 未找到 dist/，请先执行 npm run build');
    process.exit(1);
  }

  const pw = await loadPlaywright();
  const executablePath = resolveChromeExecutable(pw);
  const { server, port } = await startDistServer();
  const origin = `http://127.0.0.1:${port}`;
  const results = [];

  const record = (name, ok, detail) => {
    results.push({ name, ok, detail });
    console.log(`[smoke] ${ok ? 'PASS' : 'FAIL'} | ${name} — ${detail}`);
  };

  let browser;
  try {
    browser = await pw.chromium.launch({
      headless: true,
      executablePath,
      args: [
        '--no-sandbox',
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
      ],
    });

    // 1. Core static routes (Desktop 1440x900)
    const deskCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await setupContextRoutes(deskCtx, origin);
    const deskPage = await deskCtx.newPage();
    const deskErrors = [];
    deskPage.on('pageerror', (e) => deskErrors.push(`pageerror: ${e.message}`));
    deskPage.on('console', (m) => {
      if (m.type() === 'error') deskErrors.push(`console.error: ${m.text()}`);
    });

    for (const route of CORE_ROUTES) {
      const resp = await deskPage.goto(`${origin}${BASE_PATH}${route}`, { waitUntil: 'domcontentloaded' });
      assert(resp && resp.status() === 200, `${route} HTTP ${resp?.status()}`);
      const h1 = (await deskPage.locator('main h1, h1').first().textContent())?.trim();
      assert(Boolean(h1), `${route} 缺少 h1 标题`);
      const overflow = await deskPage.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
      assert(!overflow, `${route} 存在水平溢出`);
    }
    record('核心页面路由（9 路）', true, `HTTP 200 · 0 横向溢出`);

    // 2. Desktop 3D sandbox smoke check (1440x900)
    await deskPage.goto(`${origin}${BASE_PATH}/#sandbox`, { waitUntil: 'networkidle' });
    const loadBtn = deskPage.locator('#sandbox-load');
    await loadBtn.waitFor({ state: 'visible', timeout: 5000 });
    assert((await deskPage.locator('.sb-canvas').count()) === 0, '桌面端初始应停留在海报');

    await loadBtn.click();
    await deskPage.locator('.sb-canvas[data-stats]').waitFor({ state: 'visible', timeout: 10000 });
    await deskPage.waitForFunction(() => {
      const el = document.querySelector('.sb-canvas');
      if (!el) return false;
      try {
        const s = JSON.parse(el.getAttribute('data-stats') || '{}');
        return s.firstFrameMs !== null;
      } catch {
        return false;
      }
    }, null, { timeout: 10000 });

    const deskOverflow = await deskPage.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    assert(!deskOverflow, '桌面沙盘进入后出现水平溢出');

    const arc = deskPage.locator('.sb-arc-svg');
    const beforeHour = await arc.getAttribute('aria-valuenow');
    await arc.focus();
    await deskPage.keyboard.press('ArrowRight');
    const afterHour = await arc.getAttribute('aria-valuenow');
    assert(afterHour !== beforeHour, `太阳弧滑块 ArrowRight 未变化 (${beforeHour} -> ${afterHour})`);

    await deskPage.locator('.sb-canvas').focus();
    await deskPage.keyboard.press('p');
    const tourPressed = await deskPage.locator('.sb-toggle', { hasText: '暂停巡游' }).getAttribute('aria-pressed');
    assert(tourPressed === 'true', 'P 键未切换到暂停巡游');
    await deskPage.keyboard.press('p');

    await deskPage.locator('.sb-pin.open[data-id="qinzhengqinxian"]').click();
    await deskPage.locator('.sb-claim-card').waitFor({ state: 'visible', timeout: 3000 });
    await deskPage.keyboard.press('Escape');
    assert(await deskPage.locator('.sb-claim-card').isHidden(), 'Esc 未能关闭认领卡');

    const deskStats = JSON.parse((await deskPage.locator('.sb-canvas').getAttribute('data-stats')) || '{}');
    assert(deskErrors.length === 0, `桌面端存在控制台错误: ${deskErrors.join('; ')}`);
    record(
      '桌面三维沙盘（1440×900）',
      true,
      `init ${deskStats.initMs}ms · 首帧 ${deskStats.firstFrameMs}ms · 0 错误`,
    );
    await deskCtx.close();

    // 3. Mobile 390x844 weak-device + HUD occlusion check
    const mobCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    await setupContextRoutes(mobCtx, origin);
    const mobPage = await mobCtx.newPage();
    const mobErrors = [];
    mobPage.on('pageerror', (e) => mobErrors.push(`pageerror: ${e.message}`));
    mobPage.on('console', (m) => {
      if (m.type() === 'error') mobErrors.push(`console.error: ${m.text()}`);
    });

    await mobPage.goto(`${origin}${BASE_PATH}/#sandbox`, { waitUntil: 'networkidle' });
    const mobHint = mobPage.locator('#sandbox-device-hint');
    const mobLoad = mobPage.locator('#sandbox-load');
    await mobHint.waitFor({ state: 'visible', timeout: 5000 });
    const hintBox = await mobHint.boundingBox();
    const loadBox = await mobLoad.boundingBox();
    assert(hintBox && loadBox && hintBox.y + hintBox.height <= loadBox.y + 1, '移动端海报提示条与按钮重叠');

    await mobLoad.click();
    await mobPage.locator('.sb-canvas[data-stats]').waitFor({ state: 'visible', timeout: 10000 });
    await mobPage.waitForFunction(() => {
      const el = document.querySelector('.sb-canvas');
      if (!el) return false;
      try {
        const s = JSON.parse(el.getAttribute('data-stats') || '{}');
        return s.firstFrameMs !== null;
      } catch {
        return false;
      }
    }, null, { timeout: 10000 });
    await mobPage.waitForTimeout(400);

    const mobStats = JSON.parse((await mobPage.locator('.sb-canvas').getAttribute('data-stats')) || '{}');
    assert(mobStats.qualityMode === 'medium', `移动端应自动进入流畅档位，实际 ${mobStats.qualityMode}`);
    const mobOverflow = await mobPage.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    assert(!mobOverflow, '移动端 390×844 存在水平溢出');

    const hudCheck = await mobPage.evaluate(() => {
      const hudSel = '.sb-top-btn,.sb-compass,.sb-arc-svg,.sb-time-btn,.sb-toggle,.sb-ctrl-text,.sb-shichen';
      const hudRects = [...document.querySelectorAll(hudSel)]
        .map((el) => el.getBoundingClientRect())
        .filter((r) => r.width > 0 && r.height > 0);
      const pins = [...document.querySelectorAll('.sb-pin.open')].filter((el) => {
        const cs = getComputedStyle(el);
        return parseFloat(cs.opacity) > 0 && cs.pointerEvents !== 'none';
      });
      let occludedDots = 0;
      for (const p of pins) {
        const dot = p.querySelector('.sb-pin-dot')?.getBoundingClientRect();
        if (!dot || dot.width <= 0) continue;
        const cx = dot.left + dot.width / 2;
        const cy = dot.top + dot.height / 2;
        const hits = hudRects.some(
          (r) => cx >= r.left - 4 && cx <= r.right + 4 && cy >= r.top - 4 && cy <= r.bottom + 4,
        );
        if (hits) occludedDots++;
      }
      return { visiblePins: pins.length, occludedDots };
    });
    assert(
      hudCheck.occludedDots === 0,
      `移动端仍有 ${hudCheck.occludedDots} 个可见基座圆点被 HUD 遮挡`,
    );

    // Click an unobstructed visible open pin and verify claim card opens
    const tapPinId = await mobPage.evaluate(() => {
      const p = [...document.querySelectorAll('.sb-pin.open')].find((el) => {
        const cs = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return parseFloat(cs.opacity) > 0 && cs.pointerEvents !== 'none' && r.top > 70 && r.bottom < 320;
      });
      return p?.dataset?.id || null;
    });
    if (tapPinId) {
      await mobPage.locator(`.sb-pin.open[data-id="${tapPinId}"]`).click();
      await mobPage.locator('.sb-claim-card').waitFor({ state: 'visible', timeout: 3000 });
    }
    assert(mobErrors.length === 0, `移动端存在控制台错误: ${mobErrors.join('; ')}`);
    record(
      '移动三维沙盘（390×844）',
      true,
      `流畅档 · 可见开放基座 ${hudCheck.visiblePins} 枚 / 遮挡 ${hudCheck.occludedDots} · 0 溢出 · 0 错误`,
    );
    await mobCtx.close();

    await appendStepSummary(results);
  } catch (e) {
    record('冒烟断言失败', false, e?.message || String(e));
    await appendStepSummary(results);
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    await new Promise((r) => server.close(r));
  }
}

main();
