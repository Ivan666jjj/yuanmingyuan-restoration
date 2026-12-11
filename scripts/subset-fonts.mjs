#!/usr/bin/env node
/**
 * Generate self-hosted woff2 font subsets for Direction 3:
 *   - Newsreader (400, 500, 600, 400 italic) for Latin, digits & punctuation
 *   - Zhuque Fangsong (400) for CJK display/UI serif
 *   - Zhuque Fangsong ext (LXGW Neo ZhiSong 400 subset) for rare CJK/symbols absent in Zhuque Fangsong
 *   - Noto Sans SC (400, 500) for body & UI sans-serif
 *
 * Scans all source files under src/ so zero used characters are ever missing.
 */
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import * as fk from 'fontkitten';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SRC_DIR = path.join(ROOT, 'src');
const OUT_DIR = path.join(ROOT, 'public', 'fonts');
const CACHE_DIR = path.join(ROOT, '.cache', 'fonts');
const SCRATCH_DIR = '/home/sun/.gemini/antigravity/brain/5a7fa08f-8560-4b44-a935-90795efedc67/scratch/fonts';

const DOWNLOAD_SOURCES = {
  'newsreader-latin-400-normal.woff2': 'https://cdn.jsdelivr.net/npm/@fontsource/newsreader@5/files/newsreader-latin-400-normal.woff2',
  'newsreader-latin-500-normal.woff2': 'https://cdn.jsdelivr.net/npm/@fontsource/newsreader@5/files/newsreader-latin-500-normal.woff2',
  'newsreader-latin-600-normal.woff2': 'https://cdn.jsdelivr.net/npm/@fontsource/newsreader@5/files/newsreader-latin-600-normal.woff2',
  'newsreader-latin-400-italic.woff2': 'https://cdn.jsdelivr.net/npm/@fontsource/newsreader@5/files/newsreader-latin-400-italic.woff2',
  'ZhuqueFangsong-Regular.ttf': 'https://cdn.jsdelivr.net/npm/@fontpkg/zhuque-fangsong-technical-preview@0.212.0/ZhuqueFangsong-Regular.ttf',
  'LXGWNeoZhiSong.woff2': 'https://cdn.jsdelivr.net/npm/lxgw-neo-zhisong-webfont@1.0.0/fonts/LXGWNeoZhiSong.woff2',
};

const NOTO_SANS_REGULAR_TTC = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc';
const NOTO_SANS_MEDIUM_TTC = '/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc';

function walkSrc(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, entry.name);
    if (entry.isDirectory()) walkSrc(p, out);
    else if (/\.(astro|ts|js|json|mjs)$/.test(entry.name)) out.push(p);
  }
  return out;
}

function collectCodepoints() {
  const cps = new Set();
  for (let cp = 0x20; cp <= 0x7e; cp++) cps.add(cp);
  const baseline = '，。、；：！？“”‘’（）《》【】·—…「」『』〇←→↑↓↗✓×°©±–—•éçÉÇ';
  for (const ch of baseline) cps.add(ch.codePointAt(0));
  for (const file of walkSrc(SRC_DIR)) {
    const text = fs.readFileSync(file, 'utf8');
    for (const ch of text) {
      const cp = ch.codePointAt(0);
      if (cp >= 0x20 && cp !== 0xfeff) cps.add(cp);
    }
  }
  return [...cps].sort((a, b) => a - b);
}

async function resolveSourceFont(name) {
  const cached = path.join(CACHE_DIR, name);
  if (fs.existsSync(cached) && fs.statSync(cached).size > 0) return cached;
  const scratch = path.join(SCRATCH_DIR, name);
  if (fs.existsSync(scratch) && fs.statSync(scratch).size > 0) {
    fs.mkdirSync(CACHE_DIR, { recursive: true });
    fs.copyFileSync(scratch, cached);
    return cached;
  }
  const url = DOWNLOAD_SOURCES[name];
  if (!url) throw new Error(`Missing source font: ${name}`);
  fs.mkdirSync(CACHE_DIR, { recursive: true });
  const mirrors = [url, url.replace('https://cdn.jsdelivr.net/', 'https://testingcf.jsdelivr.net/')];
  for (const u of mirrors) {
    const res = await fetch(u);
    if (res.ok) {
      fs.writeFileSync(cached, Buffer.from(await res.arrayBuffer()));
      return cached;
    }
  }
  throw new Error(`Failed to download ${name}`);
}

function findPyftsubsetRunner() {
  try {
    execFileSync('pyftsubset', ['--help'], { stdio: 'ignore' });
    return (args) => execFileSync('pyftsubset', args, { stdio: 'inherit' });
  } catch {
    return (args) =>
      execFileSync('uv', ['run', '--with', 'fonttools', '--with', 'brotli', 'pyftsubset', ...args], {
        stdio: 'inherit',
      });
  }
}

function formatUnicodeRange(cps) {
  const sorted = [...new Set(cps)].sort((a, b) => a - b);
  const ranges = [];
  let start = sorted[0];
  let prev = sorted[0];
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i] === prev + 1) {
      prev = sorted[i];
    } else {
      ranges.push(start === prev ? `U+${start.toString(16).toUpperCase()}` : `U+${start.toString(16).toUpperCase()}-${prev.toString(16).toUpperCase()}`);
      start = prev = sorted[i];
    }
  }
  if (sorted.length) {
    ranges.push(start === prev ? `U+${start.toString(16).toUpperCase()}` : `U+${start.toString(16).toUpperCase()}-${prev.toString(16).toUpperCase()}`);
  }
  return ranges.join(',');
}

function runSubset(runner, srcFont, outFont, codepoints, extraArgs = []) {
  const tmpFile = path.join(CACHE_DIR, `${path.basename(outFont)}.unicodes.txt`);
  fs.mkdirSync(CACHE_DIR, { recursive: true });
  fs.writeFileSync(tmpFile, codepoints.map((cp) => `U+${cp.toString(16).toUpperCase()}`).join('\n'));
  runner([
    srcFont,
    `--unicodes-file=${tmpFile}`,
    `--output-file=${outFont}`,
    '--flavor=woff2',
    '--layout-features=*',
    ...extraArgs,
  ]);
}

function getCharSet(fontPath, ttcIndex = null) {
  const buf = fs.readFileSync(fontPath);
  const opened = fk.create(buf);
  const font = ttcIndex !== null && opened.fonts ? opened.fonts[ttcIndex] : opened;
  return new Set(font.characterSet);
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const runner = findPyftsubsetRunner();
  const allCps = collectCodepoints();

  const nr400Src = await resolveSourceFont('newsreader-latin-400-normal.woff2');
  const nr500Src = await resolveSourceFont('newsreader-latin-500-normal.woff2');
  const nr600Src = await resolveSourceFont('newsreader-latin-600-normal.woff2');
  const nr400iSrc = await resolveSourceFont('newsreader-latin-400-italic.woff2');
  const zhuqueSrc = await resolveSourceFont('ZhuqueFangsong-Regular.ttf');
  const zhisongSrc = await resolveSourceFont('LXGWNeoZhiSong.woff2');

  if (!fs.existsSync(NOTO_SANS_REGULAR_TTC) || !fs.existsSync(NOTO_SANS_MEDIUM_TTC)) {
    throw new Error(`Missing system NotoSansCJK TTC fonts under /usr/share/fonts/opentype/noto/`);
  }

  // Copy Newsreader latin woff2 files (small, preserves full kern/liga/lnum & accents)
  fs.copyFileSync(nr400Src, path.join(OUT_DIR, 'Newsreader-400.v1.woff2'));
  fs.copyFileSync(nr500Src, path.join(OUT_DIR, 'Newsreader-500.v1.woff2'));
  fs.copyFileSync(nr600Src, path.join(OUT_DIR, 'Newsreader-600.v1.woff2'));
  fs.copyFileSync(nr400iSrc, path.join(OUT_DIR, 'Newsreader-400i.v1.woff2'));

  const nrCps = getCharSet(nr400Src);
  const zhuqueCps = getCharSet(zhuqueSrc);

  // Zhuque Fangsong handles all non-ASCII/CJK/symbols it supports (skip <= U+00FF so Newsreader owns Latin/digits)
  const zhuqueSubsetCps = allCps.filter((cp) => cp > 0x00ff && !nrCps.has(cp) && zhuqueCps.has(cp));
  const extSubsetCps = allCps.filter((cp) => !nrCps.has(cp) && !zhuqueCps.has(cp));

  const zhuqueOut = path.join(OUT_DIR, 'ZhuqueFangsong-400.v1.woff2');
  const extOut = path.join(OUT_DIR, 'ZhuqueFangsong-ext.v1.woff2');
  const sans400Out = path.join(OUT_DIR, 'NotoSansSC-400.v2.woff2');
  const sans500Out = path.join(OUT_DIR, 'NotoSansSC-500.v2.woff2');

  runSubset(runner, zhuqueSrc, zhuqueOut, zhuqueSubsetCps);
  runSubset(runner, zhisongSrc, extOut, extSubsetCps);
  runSubset(runner, NOTO_SANS_REGULAR_TTC, sans400Out, allCps, ['--font-number=2']);
  runSubset(runner, NOTO_SANS_MEDIUM_TTC, sans500Out, allCps, ['--font-number=2']);

  // Verify zero missing glyphs across both stacks
  const nrOutCps = getCharSet(path.join(OUT_DIR, 'Newsreader-400.v1.woff2'));
  const zqOutCps = getCharSet(zhuqueOut);
  const extOutCps = getCharSet(extOut);
  const sans400Cps = getCharSet(sans400Out);
  const sans500Cps = getCharSet(sans500Out);

  const serifCombined = new Set([...nrOutCps, ...zqOutCps, ...extOutCps]);
  const missSerif = allCps.filter((cp) => !serifCombined.has(cp));
  const missSans400 = allCps.filter((cp) => !sans400Cps.has(cp));
  const missSans500 = allCps.filter((cp) => !sans500Cps.has(cp));

  if (missSerif.length || missSans400.length || missSans500.length) {
    throw new Error(
      `Missing glyphs detected! serif=${missSerif.map((c) => String.fromCodePoint(c)).join('')}, ` +
      `sans400=${missSans400.map((c) => String.fromCodePoint(c)).join('')}, ` +
      `sans500=${missSans500.map((c) => String.fromCodePoint(c)).join('')}`
    );
  }

  console.log('\n=== Font Subsetting Complete (0 missing codepoints across', allCps.length, 'used chars) ===');
  for (const f of [
    'Newsreader-400.v1.woff2',
    'Newsreader-500.v1.woff2',
    'Newsreader-600.v1.woff2',
    'Newsreader-400i.v1.woff2',
    'ZhuqueFangsong-400.v1.woff2',
    'ZhuqueFangsong-ext.v1.woff2',
    'NotoSansSC-400.v2.woff2',
    'NotoSansSC-500.v2.woff2',
  ]) {
    const kb = (fs.statSync(path.join(OUT_DIR, f)).size / 1024).toFixed(1);
    console.log(`  ${f}: ${kb} KB`);
  }
  console.log(`ZhuqueFangsong-ext glyphs (${extSubsetCps.length}): ${extSubsetCps.map((c) => String.fromCodePoint(c)).join('')}`);
  console.log(`ZhuqueFangsong-ext unicode-range: ${formatUnicodeRange(extSubsetCps)}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
