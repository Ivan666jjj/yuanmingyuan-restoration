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
const CDN_RE = /^https:\/\/testingcf\.jsdelivr\.net\/gh\/Ivan666jjj\/yuanmingyuan-restoration@[^/]+\/public\//;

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
  '/ask/',
  '/en/ask/',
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
    if (CDN_RE.test(url)) {
      const rel = url.replace(CDN_RE, '');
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
    if (url.includes('@google/model-viewer')) {
      try {
        const resp = await route.fetch();
        await route.fulfill({ response: resp });
      } catch {
        await route.fulfill({ status: 200, contentType: 'application/javascript', body: '' });
      }
      return;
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

function auditEnglishHtml(distDir) {
  const CJK = /[\u4e00-\u9fff]/;
  const failures = [];

  const detailRoot = path.join(distDir, 'en', 'gallery');
  const detailDirs = fsSync
    .readdirSync(detailRoot, { withFileTypes: true })
    .filter((d) => d.isDirectory());
  assert(detailDirs.length > 0, 'dist/en/gallery/ 缺少单景详情页目录');

  for (const d of detailDirs) {
    const html = fsSync.readFileSync(path.join(detailRoot, d.name, 'index.html'), 'utf8');
    const metaDesc = html.match(/<meta\s+name="description"\s+content="([^"]*)"/)?.[1] || '';
    const ogDesc = html.match(/<meta\s+property="og:description"\s+content="([^"]*)"/)?.[1] || '';
    const metaList = html.match(/<dl class="sd-meta-list"[\s\S]*?<\/dl>/)?.[0] || '';
    const srcInsts = [...html.matchAll(/<div class="sd-src-inst"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
    const srcQuotes = [...html.matchAll(/<figure class="sd-src-quote"[^>]*>([\s\S]*?)<\/figure>/g)].map((m) => m[1]);
    const sameSites = [...html.matchAll(/<div class="sd-samesite-box"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
    if (!metaDesc || CJK.test(metaDesc)) failures.push(`${d.name} meta[name=description]`);
    if (!ogDesc || CJK.test(ogDesc)) failures.push(`${d.name} meta[property=og:description]`);
    if (!metaList || CJK.test(metaList)) failures.push(`${d.name} .sd-meta-list`);
    srcInsts.forEach((v, i) => {
      if (CJK.test(v)) failures.push(`${d.name} .sd-src-inst[${i}]`);
    });
    srcQuotes.forEach((v, i) => {
      if (CJK.test(v)) failures.push(`${d.name} .sd-src-quote[${i}]`);
    });
    sameSites.forEach((v, i) => {
      if (CJK.test(v)) failures.push(`${d.name} .sd-samesite-box[${i}]`);
    });
  }

  const galleryHtml = fsSync.readFileSync(path.join(distDir, 'en', 'gallery', 'index.html'), 'utf8');
  const galleryRefs = [...galleryHtml.matchAll(/<div class="ref"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
  const galleryModels = [...galleryHtml.matchAll(/<div class="model"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
  const gallerySameNotes = [...galleryHtml.matchAll(/<div class="samesite-note"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
  assert(galleryModels.length > 0, 'dist/en/gallery/index.html 缺少 .model 节点');
  galleryRefs.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/gallery/ .ref[${i}]`);
  });
  galleryModels.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/gallery/ .model[${i}]`);
  });
  gallerySameNotes.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/gallery/ .samesite-note[${i}]`);
  });

  const d3Html = fsSync.readFileSync(path.join(distDir, 'en', '3d', 'index.html'), 'utf8');
  const d3Metas = [...d3Html.matchAll(/<p class="d3-meta"[^>]*>([\s\S]*?)<\/p>/g)].map((m) => m[1]);
  const d3Bases = [...d3Html.matchAll(/<p class="d3-basis"[^>]*>([\s\S]*?)<\/p>/g)].map((m) => m[1]);
  assert(d3Metas.length > 0, 'dist/en/3d/index.html 缺少 .d3-meta 节点');
  d3Metas.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/3d/ .d3-meta[${i}]`);
  });
  d3Bases.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/3d/ .d3-basis[${i}]`);
  });

  const contribHtml = fsSync.readFileSync(path.join(distDir, 'en', 'contribute', 'index.html'), 'utf8');
  const contribRoles = [...contribHtml.matchAll(/<span class="r"[^>]*>([\s\S]*?)<\/span>/g)].map((m) => m[1]);
  const contribSameSites = [...contribHtml.matchAll(/<div class="claim-samesite"[^>]*>([\s\S]*?)<\/div>/g)].map((m) => m[1]);
  assert(contribRoles.length > 0, 'dist/en/contribute/index.html 缺少 .r 节点');
  contribRoles.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/contribute/ .r[${i}]`);
  });
  contribSameSites.forEach((v, i) => {
    if (CJK.test(v)) failures.push(`/en/contribute/ .claim-samesite[${i}]`);
  });

  assert(failures.length === 0, `英文产物混入中文字符: ${failures.slice(0, 8).join(', ')}`);
  return {
    detailCount: detailDirs.length,
    galleryCount: galleryModels.length,
    d3Count: d3Metas.length,
    contribCount: contribRoles.length,
  };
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

  const scenesData = JSON.parse(fsSync.readFileSync(path.join(ROOT, 'src/data/scenes.json'), 'utf8'));
  const claimsData = JSON.parse(fsSync.readFileSync(path.join(ROOT, 'src/data/claims.json'), 'utf8'));
  const allScenes = scenesData.scenes || [];
  const claimsMap = claimsData.claims || {};
  const doneScenes = allScenes.filter((s) => s.status === 'done');
  const openScenes = allScenes.filter((s) => s.status === 'open');
  const availableOpenScenes = openScenes.filter((s) => !claimsMap[s.id]);
  const changchunAvailableCount = availableOpenScenes.filter((s) => s.garden === '长春园').length;
  const d3Scenes = allScenes.filter((s) => s.model3d);
  const expectedDoneCount = doneScenes.length;
  const expectedAvailableCount = availableOpenScenes.length;
  const expectedD3Count = d3Scenes.length;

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
    const enAudit = auditEnglishHtml(DIST_DIR);
    record(
      '英文产物零中文泄漏（dist/en/）',
      true,
      `详情页 ${enAudit.detailCount} · 图册 ${enAudit.galleryCount} · 3D ${enAudit.d3Count} · 贡献墙 ${enAudit.contribCount} 条目均 0 CJK`,
    );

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
      if (route === '/' || route === '/en/') {
        const pillMetrics = await deskPage.evaluate(() => {
          const lang = document.querySelector('nav.main a[data-lang-switch]');
          const cmdk = document.querySelector('#cmdk-open');
          const theme = document.querySelector('nav.main .theme-toggle');
          if (!lang || !cmdk || !theme) return null;
          const lr = lang.getBoundingClientRect();
          const cr = cmdk.getBoundingClientRect();
          const tr = theme.getBoundingClientRect();
          return { lw: lr.width, lh: lr.height, ch: cr.height, th: tr.height };
        });
        assert(pillMetrics, `${route} 缺少顶栏胶囊按钮`);
        assert(
          pillMetrics.lw > pillMetrics.lh,
          `${route} 语言切换按钮非横向胶囊 (${pillMetrics.lw.toFixed(1)}×${pillMetrics.lh.toFixed(1)})`,
        );
        assert(
          Math.abs(pillMetrics.lh - pillMetrics.ch) <= 1.5 && Math.abs(pillMetrics.lh - pillMetrics.th) <= 1.5,
          `${route} 顶栏胶囊高度不一致 (lang=${pillMetrics.lh.toFixed(1)}, cmdk=${pillMetrics.ch.toFixed(1)}, theme=${pillMetrics.th.toFixed(1)})`,
        );
      }
    }
    record(`核心页面路由（${CORE_ROUTES.length} 路）`, true, `HTTP 200 · 0 横向溢出`);

    // 1b. Theme toggle + ambient audio controls
    await deskPage.evaluate(() => { try { localStorage.removeItem('ymy-theme'); } catch (e) {} });
    await deskPage.goto(`${origin}${BASE_PATH}/?t=smoke`, { waitUntil: 'load' });
    const themeBtn = deskPage.locator('.theme-toggle').first();
    await themeBtn.click();
    assert(
      (await deskPage.evaluate(() => document.documentElement.getAttribute('data-theme'))) === 'dark',
      '主题按钮未能切到深色',
    );
    await themeBtn.click();
    assert(
      (await deskPage.evaluate(() => document.documentElement.getAttribute('data-theme'))) !== 'dark',
      '主题按钮未能切回浅色',
    );
    assert((await deskPage.locator('#bgm').count()) === 1, '缺少背景音 audio 元素');
    assert((await deskPage.locator('#bgm-night').count()) === 1, '缺少暮夜背景音轨 #bgm-night');
    assert((await deskPage.locator('.audio-toggle').count()) >= 1, '缺少背景音开关');
    assert(
      ((await deskPage.locator('#bgm').getAttribute('src')) || '').includes('audio/'),
      '背景音 audio 的 src 不正确',
    );
    assert(
      ((await deskPage.locator('#bgm-night').getAttribute('src')) || '').includes('audio/'),
      '暮夜背景音 audio 的 src 不正确',
    );
    const audioPop = deskPage.locator('#audio-pop');
    assert(await audioPop.isHidden(), '音量滑杆默认应收在气泡里');
    await deskPage.locator('#audio-toggle-hdr').click();
    await audioPop.waitFor({ state: 'visible', timeout: 2000 });
    assert((await audioPop.locator('.audio-vol').count()) === 1, '音量气泡里缺少滑杆');
    await deskPage.keyboard.press('Escape');
    assert(await audioPop.isHidden(), 'Esc 未收起音量气泡');
    await deskPage.locator('#audio-toggle-hdr').click(); // 关闭背景音（再开一次会打开气泡）
    await deskPage.keyboard.press('Escape');
    record('深浅色主题切换 + 背景音控件', true, 'data-theme 切换正常 · 双轨音频 / ♪ 音量气泡可开合');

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

    const foldBtnDesk = deskPage.locator('.sb-fold-btn');
    assert((await foldBtnDesk.count()) === 1, '缺少沙盘控件折叠按钮');
    await foldBtnDesk.click();
    assert((await deskPage.locator('.sb-hud.is-hud-folded').count()) === 1, '点击折叠后未加上 is-hud-folded');
    assert(await deskPage.locator('.sb-sunarc').isHidden(), '折叠后时辰控件应隐藏');
    await foldBtnDesk.click();
    assert((await deskPage.locator('.sb-hud.is-hud-folded').count()) === 0, '再次点击未恢复展开');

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

    // 三园穿越（garden-crossing tour）
    await deskPage.locator('.sb-tour-btn[data-tour="all"]').click();
    await deskPage.locator('.sb-tourbar:not([hidden])').waitFor({ state: 'visible', timeout: 4000 });
    await deskPage.locator('.sb-tourbar').evaluate((el) => el.scrollIntoView({ block: 'center' }));
    const tourText = (await deskPage.locator('.sb-tour-text').textContent()) || '';
    assert(/\d+\s*\/\s*\d+/.test(tourText), `三园穿越进度文案异常：${tourText}`);
    await deskPage.locator('.sb-tour-exit').click();
    assert(await deskPage.locator('.sb-tourbar').isHidden(), '退出穿越后进度条应隐藏');

    if (openScenes.length > 0) {
      const findClickableOpenPin = () => {
        const pins = [...document.querySelectorAll('.sb-pin.open')].filter((el) => {
          const cs = getComputedStyle(el);
          const r = el.getBoundingClientRect();
          return parseFloat(cs.opacity) > 0 && cs.pointerEvents !== 'none' && r.width > 0 && r.height > 0;
        });
        const inSafeBox = (r) =>
          r.top > 80 && r.bottom < window.innerHeight - 120 && r.left > 80 && r.right < window.innerWidth - 80;
        const isHit = (el, r) => {
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return Boolean(hit && (el === hit || el.contains(hit)));
        };
        const safeHit = pins.find((el) => {
          const r = el.getBoundingClientRect();
          return inSafeBox(r) && isHit(el, r);
        });
        if (safeHit) return safeHit.dataset?.id || null;
        const safePin = pins.find((el) => inSafeBox(el.getBoundingClientRect()));
        if (safePin) return safePin.dataset?.id || null;
        return pins[0]?.dataset?.id || null;
      };

      let openPinId = await deskPage.evaluate(findClickableOpenPin);
      if (!openPinId) {
        // 退出三园穿越时镜头可能仍停留在远距（c.dist >= 115 时开放基座标注隐藏），先切到含开放景点的预设视角再等待淡入
        const openGardens = new Set(openScenes.map((s) => s.garden));
        const targetPreset = openGardens.has('绮春园')
          ? 'qichun'
          : openGardens.has('长春园')
            ? 'changchun'
            : 'overview';
        const presetBtn = deskPage.locator(`.sb-preset-btn[data-preset="${targetPreset}"]`);
        if ((await presetBtn.count()) > 0) {
          await presetBtn.click();
        } else {
          await deskPage.locator('.sb-preset-btn[data-preset="overview"]').click();
        }
        await deskPage.waitForFunction(
          () => [...document.querySelectorAll('.sb-pin.open')].some((el) => {
            const cs = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return parseFloat(cs.opacity) > 0 && cs.pointerEvents !== 'none' && r.width > 0 && r.height > 0;
          }),
          null,
          { timeout: 20000 },
        );
        openPinId = await deskPage.evaluate(findClickableOpenPin);
      }
      assert(Boolean(openPinId), '桌面沙盘未找到可点击的开放基座标注');
      await deskPage.locator(`.sb-pin.open[data-id="${openPinId}"]`).click();
      await deskPage.locator('.sb-claim-card').waitFor({ state: 'visible', timeout: 3000 });
      await deskPage.keyboard.press('Escape');
      assert(await deskPage.locator('.sb-claim-card').isHidden(), 'Esc 未能关闭认领卡');
    }

    const deskStats = JSON.parse((await deskPage.locator('.sb-canvas').getAttribute('data-stats')) || '{}');
    record(
      '桌面三维沙盘（1440×900）',
      true,
      `init ${deskStats.initMs}ms · 首帧 ${deskStats.firstFrameMs}ms · 0 错误`,
    );

    // 2b. Gallery composite filters (/gallery/)
    await deskPage.goto(`${origin}${BASE_PATH}/gallery/`, { waitUntil: 'load' });
    const totalCards = await deskPage.locator('#grid .g-card').count();
    assert(totalCards === expectedDoneCount, `图册初始应有 ${expectedDoneCount} 张，实际 ${totalCards}`);
    await deskPage.locator('.filters .chip[data-garden="长春园"]').click();
    await deskPage.locator('#f-3d').click();
    await deskPage.locator('.filters .chip[data-ftier="A"]').click();
    const filteredCards = await deskPage.locator('#grid .g-card:visible').count();
    const fCountText = (await deskPage.locator('#f-count').textContent())?.trim();
    assert(filteredCards > 0 && filteredCards < totalCards, `图册复合筛选后数量异常: ${filteredCards}`);
    await deskPage.locator('#f-reset').click();
    assert(
      (await deskPage.locator('#grid .g-card:visible').count()) === expectedDoneCount,
      `图册重置后未恢复 ${expectedDoneCount} 张`,
    );
    record(
      '复原图册复合筛选（/gallery/）',
      true,
      `${expectedDoneCount} 景 → 长春园+3D+A级 ${filteredCards} 景（${fCountText}）→ 重置 ${expectedDoneCount} 景`,
    );

    // 2b-2. 108 scenes register filters (/108/)
    await deskPage.goto(`${origin}${BASE_PATH}/108/`, { waitUntil: 'load' });
    await deskPage.locator('.s108-tools').evaluate((el) => el.scrollIntoView({ block: 'center' }));
    assert((await deskPage.locator('.s108-card:visible').count()) === 108, '108 总表初始应显示 108 张卡片');
    const groupCounts = await deskPage.locator('.s108-group[data-kind="garden"]').evaluateAll((els) =>
      els.map((el) => ({ id: el.id, txt: (el.querySelector('.s108-cnt')?.textContent || '').trim() })),
    );
    let partialCnt = '';
    for (const g of groupCounts) {
      const m = g.txt.match(/(\d+)\s*\/\s*(\d+)/);
      assert(m && Number(m[1]) <= Number(m[2]), `分园计数异常：${g.txt}`);
      if (m && Number(m[1]) < Number(m[2])) partialCnt = g.txt;
    }
    if (openScenes.length > 0) {
      assert(Boolean(partialCnt), `仍有待修复却没有任何分园计数小于总数：${groupCounts.map((g) => g.txt).join(' / ')}`);
    }
    await deskPage.locator('.s108-filter[data-filter="todo"]').click();
    const todoVisible = await deskPage.locator('.s108-card:visible').count();
    assert(todoVisible === openScenes.length, `待修复筛选应显示 ${openScenes.length} 景，实际 ${todoVisible}`);
    assert(await deskPage.locator('#yuanmingyuan').isHidden(), '待修复筛选下已全部复原的圆明园分组应隐藏');
    assert(await deskPage.locator('.s108-extra').isHidden(), '待修复筛选下补充景点应隐藏');
    await deskPage.locator('.s108-filter[data-filter="done"]').click();
    const doneVisible = await deskPage.locator('.s108-card:visible').count();
    assert(doneVisible === 108 - openScenes.length, `已复原筛选应显示 ${108 - openScenes.length} 景，实际 ${doneVisible}`);
    await deskPage.locator('.s108-filter[data-filter="all"]').click();
    assert((await deskPage.locator('.s108-card:visible').count()) === 108, '重置筛选后应恢复 108 张');
    record('108 总表状态筛选（/108/）', true, `108 → 待修复 ${todoVisible} → 已复原 ${doneVisible} → 重置 108（未完成分园 ${partialCnt || '无'}）`);

    // 2c. Scene detail page (/gallery/zhengdaguangming/)
    await deskPage.goto(`${origin}${BASE_PATH}/gallery/zhengdaguangming/`, { waitUntil: 'load' });
    assert((await deskPage.locator('.sd-ev-card.confirmed li').count()) >= 1, '详情页缺少确证条目');
    assert((await deskPage.locator('.sd-src-card').count()) >= 1, '详情页缺少参考来源卡片');
    assert((await deskPage.locator('#giscus-host').count()) === 1, '详情页缺少 Giscus 评论区挂载点');
    const quoteCount = await deskPage.locator('.sd-src-quote blockquote').count();
    assert(quoteCount >= 1, '详情页缺少文献原文引述');
    const quoteText = (await deskPage.locator('.sd-src-quote blockquote').first().textContent())?.trim();
    assert(Boolean(quoteText), '详情页文献原文引述为空');
    const srcThumb = deskPage.locator('.sd-src-thumb.loaded').first();
    await srcThumb.waitFor({ state: 'visible', timeout: 3000 });
    await srcThumb.click();
    const lightbox = deskPage.locator('#sd-lightbox');
    await lightbox.waitFor({ state: 'visible', timeout: 3000 });
    await deskPage.waitForFunction(() => {
      const im = document.getElementById('sd-lb-img');
      return Boolean(im && im.complete && im.naturalWidth > 0);
    }, null, { timeout: 5000 });
    await deskPage.keyboard.press('Escape');
    assert(await lightbox.isHidden(), 'Esc 未能关闭参考证据大图灯箱');
    await deskPage.locator('#sd-mode-compare').click();
    const cmpHandle = deskPage.locator('#sd-cmp-handle');
    await cmpHandle.waitFor({ state: 'visible', timeout: 3000 });
    const cmpBefore = await cmpHandle.getAttribute('aria-valuenow');
    await cmpHandle.focus();
    await deskPage.keyboard.press('ArrowRight');
    const cmpAfter = await cmpHandle.getAttribute('aria-valuenow');
    assert(cmpAfter !== cmpBefore, `底稿对照滑块未响应键盘 (${cmpBefore} -> ${cmpAfter})`);
    const btnSrcMode = deskPage.locator('#sd-mode-source');
    assert((await btnSrcMode.count()) === 1, '详情页有原作底图时应提供「原作对照」');
    await btnSrcMode.click();
    await deskPage.locator('#sd-compare').waitFor({ state: 'visible', timeout: 3000 });
    const srcTagTxt = (await deskPage.locator('#sd-cmp-tag-left').textContent())?.trim();
    assert(Boolean(srcTagTxt && srcTagTxt !== '三维几何底稿'), `原作对照左侧标签未切换：${srcTagTxt}`);
    const cmpHandleSrc = deskPage.locator('#sd-cmp-handle');
    const srcBefore = await cmpHandleSrc.getAttribute('aria-valuenow');
    await cmpHandleSrc.focus();
    await deskPage.keyboard.press('ArrowRight');
    const srcAfter = await cmpHandleSrc.getAttribute('aria-valuenow');
    assert(srcAfter !== srcBefore, `原作对照滑块未响应键盘 (${srcBefore} -> ${srcAfter})`);
    await deskPage.locator('#sd-mode-3d').click();
    await deskPage.locator('#sd-3d-wrap').waitFor({ state: 'visible', timeout: 5000 });
    await deskPage.locator('#sd-3d .tv-canvas').waitFor({ state: 'visible', timeout: 15000 });
    await deskPage.waitForFunction(() => document.getElementById('sd-3d')?.__threeViewer?.isReady?.(), null, { timeout: 30000 });
    const s3dBox = await deskPage.locator('#sd-3d').boundingBox();
    const s3dBefore = await deskPage.evaluate(() => document.getElementById('sd-3d').__threeViewer.getCameraState());
    if (s3dBox) {
      const cx = s3dBox.x + s3dBox.width / 2;
      const cy = s3dBox.y + s3dBox.height / 2;
      await deskPage.mouse.move(cx, cy);
      await deskPage.mouse.down();
      await deskPage.mouse.move(cx, cy + 160, { steps: 5 });
      await deskPage.mouse.up();
      await deskPage.mouse.move(cx, cy);
      await deskPage.mouse.down();
      await deskPage.mouse.move(cx, cy - 160, { steps: 5 });
      await deskPage.mouse.up();
      const s3dAfterV = await deskPage.evaluate(() => document.getElementById('sd-3d').__threeViewer.getCameraState());
      assert(Math.abs(s3dAfterV.polarRad - s3dBefore.polarRad) < 0.002, `Three.js 视角未锁死地平线（polar ${s3dBefore.polarRad} -> ${s3dAfterV.polarRad}）`);
      await deskPage.mouse.move(cx, cy);
      await deskPage.mouse.down();
      await deskPage.mouse.move(cx + 180, cy, { steps: 5 });
      await deskPage.mouse.up();
      const s3dAfterH = await deskPage.evaluate(() => document.getElementById('sd-3d').__threeViewer.getCameraState());
      assert(Math.abs(s3dAfterH.azimuthRad - s3dAfterV.azimuthRad) > 0.1, 'Three.js 水平旋转未响应');
    }
    record('单景详情页（考据/引述/灯箱/3D）', true, `引述 ${quoteCount} 条 · 灯箱加载正常 · 底稿卷帘 ${cmpBefore}%→${cmpAfter}% · 原作对照 ${srcBefore}%→${srcAfter}% · Three.js 锁死地平线`);

    // 2d. Contribute page — pending scenes or completion state (/contribute/)
    await deskPage.goto(`${origin}${BASE_PATH}/contribute/`, { waitUntil: 'load' });
    if (expectedAvailableCount > 0) {
      assert((await deskPage.locator('.complete-banner').count()) === 0, '仍有待修复景点时不应显示竣工横幅');
      const claimRows = await deskPage.locator('#claim-list .row').count();
      assert(claimRows === expectedAvailableCount, `待修复清单应渲染 ${expectedAvailableCount} 景，实际 ${claimRows}`);
      const wallRows = await deskPage.locator('.claim-list .row').count();
      assert(wallRows >= 4, `贡献者墙应至少 4 行，实际 ${wallRows}`);
      record('共建页（待修复清单）', true, `待修复 ${claimRows} 景 · 贡献者墙 ${wallRows} 行`);
    } else {
      assert(await deskPage.locator('.complete-banner').first().isVisible(), '共建页应显示竣工横幅');
      assert((await deskPage.locator('#claim-list').count()) === 0, '竣工态不应再渲染待认领清单');
      const wallRows = await deskPage.locator('.claim-list .row').count();
      assert(wallRows >= 4, `贡献者墙应至少 4 行，实际 ${wallRows}`);
      const fixLinks = await deskPage.locator('.fix-links a').count();
      assert(fixLinks >= 3, `竣工态应提供 3 个修订入口，实际 ${fixLinks}`);
      assert(
        (await deskPage.locator('.fix-links a[href*="revise-scene"]').count()) === 1,
        '竣工态应提供考据修订入口',
      );
      record('共建页（竣工态）', true, `竣工横幅可见 · 3 个修订入口 · 贡献者墙 ${wallRows} 行`);
    }

    // 2e. 3D massing page (/3d/)
    await deskPage.goto(`${origin}${BASE_PATH}/3d/`, { waitUntil: 'load' });
    const d3Count = await deskPage.locator('.d3-item').count();
    assert(d3Count === expectedD3Count, `/3d/ 应展示 ${expectedD3Count} 景模型，实际 ${d3Count}`);
    const tdCard = deskPage.locator('.d3-view[data-id="tiandiyijiachun"]');
    await tdCard.scrollIntoViewIfNeeded();
    await tdCard.locator('.d3-load').click();
    await tdCard.locator('.tv-canvas').waitFor({ state: 'visible', timeout: 15000 });
    await tdCard.locator('.tv-mhs').first().waitFor({ state: 'attached', timeout: 15000 });
    const hsCount = await tdCard.locator('.tv-mhs').count();
    record('三维底稿页（/3d/）', true, `${d3Count} 景卡片 · 天地一家春 Three.js GLB 与 ${hsCount} 处热点挂载`);

    assert(deskErrors.length === 0, `桌面端存在控制台错误: ${deskErrors.join('; ')}`);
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
    assert((await mobPage.locator('.sb-hud.is-hud-folded').count()) === 1, '移动端默认应收起沙盘时辰/画质控件');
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

    // 4. Hero srcset fallback when CDN fails (404)
    const heroFbDetails = [];
    for (const vp of [
      { label: 'desktop', width: 1280, height: 800 },
      { label: 'mobile', width: 390, height: 844 },
    ]) {
      const fbCtx = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
      const fbErrors = [];
      await fbCtx.route('**/*', async (route) => {
        const url = route.request().url();
        if (url.startsWith(origin) || url.startsWith('data:') || url.startsWith('blob:')) {
          await route.continue();
          return;
        }
        if (CDN_RE.test(url)) {
          await route.fulfill({ status: 404, contentType: 'text/plain', body: 'Not Found' });
          return;
        }
        const cleanUrl = url.split('?')[0].toLowerCase();
        if (/\.(png|jpg|jpeg|webp|gif|svg|ico)$/.test(cleanUrl)) {
          await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
          return;
        }
        await route.fulfill({ status: 200, contentType: 'text/plain', body: '' });
      });
      const fbPage = await fbCtx.newPage();
      fbPage.on('pageerror', (e) => fbErrors.push(`pageerror: ${e.message}`));
      await fbPage.goto(`${origin}${BASE_PATH}/`, { waitUntil: 'load' });
      await fbPage.waitForFunction(() => {
        const img = document.querySelector('.hero img.bg');
        return Boolean(img && img.complete && img.naturalWidth > 0);
      }, null, { timeout: 5000 });
      const info = await fbPage.evaluate(() => {
        const img = document.querySelector('.hero img.bg');
        return { currentSrc: img?.currentSrc || '', naturalWidth: img?.naturalWidth || 0 };
      });
      assert(info.currentSrc.startsWith(`${origin}${BASE_PATH}/images/hero/`), `[${vp.label}] CDN 失效后 hero 未回退到本地路径: ${info.currentSrc}`);
      assert(info.naturalWidth > 0, `[${vp.label}] hero 回退后 naturalWidth 异常: ${info.naturalWidth}`);
      assert(fbErrors.length === 0, `[${vp.label}] hero 回退存在页面错误: ${fbErrors.join('; ')}`);
      heroFbDetails.push(`${vp.label}:${info.naturalWidth}px`);
      await fbCtx.close();
    }
    record('首页大图 CDN 失效回退', true, heroFbDetails.join(' · '));

    // 5. /?hq=1 auto-switches to sandbox view + safeJson XSS guard
    const { safeJson } = await import('../src/utils/cdn.js');
    const escaped = safeJson({ evil: '</script><script>alert(1)</script>' });
    assert(!escaped.includes('<'), `safeJson 未正确转义 <: ${escaped}`);
    const hqCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    await setupContextRoutes(hqCtx, origin);
    const hqPage = await hqCtx.newPage();
    const hqErrors = [];
    hqPage.on('pageerror', (e) => hqErrors.push(`pageerror: ${e.message}`));
    hqPage.on('console', (m) => { if (m.type() === 'error') hqErrors.push(`console.error: ${m.text()}`); });
    await hqPage.goto(`${origin}${BASE_PATH}/?hq=1`, { waitUntil: 'load' });
    await hqPage.waitForFunction(() => {
      const sb = document.getElementById('sandboxview');
      const vt = document.querySelector('button.vt[data-view="sandbox"]');
      return Boolean(sb && !sb.hidden && vt?.getAttribute('aria-pressed') === 'true');
    }, null, { timeout: 15000 });
    await hqPage.locator('.sb-canvas[data-stats]').waitFor({ state: 'visible', timeout: 15000 });
    assert(hqErrors.length === 0, `/?hq=1 自动进沙盘存在控制台错误: ${hqErrors.join('; ')}`);
    await hqCtx.close();
    record('/?hq=1 自动切换沙盘与 safeJson 防护', true, '#sandboxview 可见 · .sb-canvas 启动 · safeJson 0 裸 <');

    // 6. Independent on-demand mobile AR entries (Android Scene Viewer + iOS Quick Look USDZ + Desktop fallback + EN 0 CJK)
    // 6a. Android Chrome 390x844
    const androidCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      userAgent:
        'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Mobile Safari/537.36',
    });
    await setupContextRoutes(androidCtx, origin);
    const androidPage = await androidCtx.newPage();
    const androidErrors = [];
    androidPage.on('pageerror', (e) => androidErrors.push(`pageerror: ${e.message}`));
    androidPage.on('console', (m) => { if (m.type() === 'error') androidErrors.push(`console.error: ${m.text()}`); });

    await androidPage.goto(`${origin}${BASE_PATH}/gallery/zhengdaguangming/`, { waitUntil: 'load' });
    await androidPage.locator('#sd-ar-btn').waitFor({ state: 'visible', timeout: 5000 });
    const sdMobOverflow = await androidPage.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    assert(!sdMobOverflow, '移动端详情页 390×844 存在水平溢出');
    await androidPage.evaluate(() => {
      window.__arEvents = [];
      window.addEventListener('ymy:ar-launch', (e) => {
        e.preventDefault();
        window.__arEvents.push(e.detail);
      });
    });
    await androidPage.locator('#sd-ar-btn').click();
    await androidPage.waitForFunction(() => (window.__arEvents || []).length > 0, null, { timeout: 8000 });
    const sdAndroidEv = await androidPage.evaluate(() => window.__arEvents[0]);
    assert(sdAndroidEv.mode === 'android-scene-viewer', `Android 详情页 AR mode 异常: ${sdAndroidEv.mode}`);
    assert(
      /^intent:\/\/arvr\.google\.com\/scene-viewer\/1\.0\?file=.*zhengdaguangming\.glb.*mode=ar_preferred.*com\.google\.ar\.core/.test(
        sdAndroidEv.url || '',
      ),
      `Android 详情页 Scene Viewer URL 异常: ${sdAndroidEv.url}`,
    );
    assert((await androidPage.locator('.tv-canvas').count()) === 0, 'Android AR 触发不应强制挂载 Three.js 渲染器');

    await androidPage.goto(`${origin}${BASE_PATH}/3d/`, { waitUntil: 'load' });
    const arBtnCount = await androidPage.locator('.d3-ar-btn').count();
    assert(arBtnCount === expectedD3Count, `/3d/ 应有 ${expectedD3Count} 个 AR 入口，实际 ${arBtnCount}`);
    const d3MobOverflow = await androidPage.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    assert(!d3MobOverflow, '移动端 /3d/ 390×844 存在水平溢出');
    await androidPage.evaluate(() => {
      window.__arEvents = [];
      window.addEventListener('ymy:ar-launch', (e) => {
        e.preventDefault();
        window.__arEvents.push(e.detail);
      });
    });
    const tdArBtn = androidPage.locator('.d3-ar-btn[data-id="tiandiyijiachun"]');
    await tdArBtn.scrollIntoViewIfNeeded();
    await tdArBtn.click();
    await androidPage.waitForFunction(() => (window.__arEvents || []).length > 0, null, { timeout: 8000 });
    const d3AndroidEv = await androidPage.evaluate(() => window.__arEvents[0]);
    assert(d3AndroidEv.mode === 'android-scene-viewer', `Android /3d/ AR mode 异常: ${d3AndroidEv.mode}`);
    assert(
      (d3AndroidEv.url || '').includes('tiandiyijiachun.glb'),
      `Android /3d/ Scene Viewer URL 未包含目标模型: ${d3AndroidEv.url}`,
    );
    assert((await androidPage.locator('.tv-canvas').count()) === 0, 'Android /3d/ AR 触发不应挂载 Three.js 渲染器');
    assert(androidErrors.length === 0, `Android 移动端 AR 存在控制台错误: ${androidErrors.join('; ')}`);
    await androidCtx.close();
    record('移动端 AR · Android Scene Viewer', true, `详情页 + /3d/ ${arBtnCount} 个入口 · 0 溢出 · 0 WebGL 耦合`);

    // 6b. iOS Safari Quick Look (stub relList.supports('ar') === true)
    const iosCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      userAgent:
        'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1',
    });
    await iosCtx.addInitScript(() => {
      const orig = DOMTokenList.prototype.supports;
      DOMTokenList.prototype.supports = function (token) {
        if (String(token).toLowerCase() === 'ar') return true;
        return typeof orig === 'function' ? orig.call(this, token) : false;
      };
    });
    await setupContextRoutes(iosCtx, origin);
    const iosPage = await iosCtx.newPage();
    const iosErrors = [];
    iosPage.on('pageerror', (e) => iosErrors.push(`pageerror: ${e.message}`));
    iosPage.on('console', (m) => { if (m.type() === 'error') iosErrors.push(`console.error: ${m.text()}`); });

    await iosPage.goto(`${origin}${BASE_PATH}/gallery/zhengdaguangming/`, { waitUntil: 'load' });
    await iosPage.evaluate(() => {
      window.__arEvents = [];
      window.addEventListener('ymy:ar-launch', (e) => {
        e.preventDefault();
        window.__arEvents.push(e.detail);
      });
    });
    await iosPage.locator('#sd-ar-btn').click();
    await iosPage.waitForFunction(() => (window.__arEvents || []).length > 0, null, { timeout: 30000 });
    const usdzCheck = await iosPage.evaluate(async () => {
      const ev = window.__arEvents[0];
      if (!ev || ev.mode !== 'ios-quicklook' || !ev.blobUrl) {
        return { ok: false, reason: JSON.stringify(ev) };
      }
      const res = await fetch(ev.blobUrl);
      const buf = await res.arrayBuffer();
      const bytes = new Uint8Array(buf);
      const isZip = bytes.length > 2 && bytes[0] === 0x50 && bytes[1] === 0x4b;
      const note = document.getElementById('sd-ar-note');
      const relArLink = note?.querySelector('a[rel="ar"]');
      const hasImg = Boolean(relArLink?.querySelector('img'));
      return {
        ok: true,
        mode: ev.mode,
        byteLength: bytes.length,
        isZip,
        noteVisible: Boolean(note && !note.hidden),
        hasRelArLink: Boolean(relArLink),
        hasImg,
      };
    });
    assert(usdzCheck.ok, `iOS Quick Look AR 导出异常: ${usdzCheck.reason}`);
    assert(usdzCheck.byteLength > 10000, `导出的 USDZ 文件过小: ${usdzCheck.byteLength} B`);
    assert(usdzCheck.isZip, '导出的 USDZ 文件头非有效 PK ZIP 格式');
    assert(usdzCheck.noteVisible && usdzCheck.hasRelArLink && usdzCheck.hasImg, 'iOS AR 就绪提示缺少 <a rel="ar"><img>');
    assert(iosErrors.length === 0, `iOS 移动端 AR 存在控制台错误: ${iosErrors.join('; ')}`);
    await iosCtx.close();
    record(
      '移动端 AR · iOS Quick Look USDZ',
      true,
      `zhengdaguangming.usdz ${Math.round(usdzCheck.byteLength / 1024)} KB · PK ZIP 头有效 · <a rel="ar"><img> 就绪`,
    );

    // 6c. Desktop fallback guidance + English 0 CJK check
    const arDeskCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await setupContextRoutes(arDeskCtx, origin);
    const arDeskPage = await arDeskCtx.newPage();
    const arDeskErrors = [];
    arDeskPage.on('pageerror', (e) => arDeskErrors.push(`pageerror: ${e.message}`));
    arDeskPage.on('console', (m) => { if (m.type() === 'error') arDeskErrors.push(`console.error: ${m.text()}`); });
    await arDeskPage.goto(`${origin}${BASE_PATH}/gallery/zhengdaguangming/`, { waitUntil: 'load' });
    await arDeskPage.locator('#sd-ar-btn').click();
    await arDeskPage.locator('#sd-ar-note').waitFor({ state: 'visible', timeout: 5000 });
    const zhNoteText = (await arDeskPage.locator('#sd-ar-note').textContent())?.trim() || '';
    assert(zhNoteText.length > 0, '桌面端点击 AR 后提示文案为空');
    await arDeskPage.goto(`${origin}${BASE_PATH}/en/gallery/zhengdaguangming/`, { waitUntil: 'load' });
    const enSdArText = (await arDeskPage.locator('#sd-ar-btn').textContent())?.trim() || '';
    assert(enSdArText === 'View in AR', `英文详情页 AR 按钮文案异常: ${enSdArText}`);
    await arDeskPage.locator('#sd-ar-btn').click();
    await arDeskPage.locator('#sd-ar-note').waitFor({ state: 'visible', timeout: 5000 });
    const enSdNote = (await arDeskPage.locator('#sd-ar-note').textContent())?.trim() || '';
    assert(enSdNote.length > 0 && !/[\u4e00-\u9fff]/.test(enSdNote), `英文详情页 AR 提示含中文或为空: ${enSdNote}`);
    await arDeskPage.goto(`${origin}${BASE_PATH}/en/3d/`, { waitUntil: 'load' });
    const enD3ArBtn = arDeskPage.locator('.d3-ar-btn').first();
    await enD3ArBtn.scrollIntoViewIfNeeded();
    const enD3ArText = (await enD3ArBtn.textContent())?.trim() || '';
    assert(enD3ArText === 'View in AR', `英文 /3d/ AR 按钮文案异常: ${enD3ArText}`);
    await enD3ArBtn.click();
    const enD3Note = arDeskPage.locator('.d3-ar-note').first();
    await enD3Note.waitFor({ state: 'visible', timeout: 5000 });
    const enD3NoteTxt = (await enD3Note.textContent())?.trim() || '';
    assert(enD3NoteTxt.length > 0 && !/[\u4e00-\u9fff]/.test(enD3NoteTxt), `英文 /3d/ AR 提示含中文或为空: ${enD3NoteTxt}`);
    assert(arDeskErrors.length === 0, `桌面端/英文 AR 检查存在控制台错误: ${arDeskErrors.join('; ')}`);
    await arDeskCtx.close();
    record('AR 桌面端提示与英文零中文', true, '桌面提示可见 · EN 详情页与 /en/3d/ 均为 View in AR · 0 中文泄漏');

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
