#!/usr/bin/env node
// 按 scenes.json 自动从主图生成长边 720px 的 WebP 缩略图到 public/images/thumbs/。
// 默认仅补生成缺失的缩略图；加 --force 可覆盖已有文件；也可传景点 id 指定单景生成。
// 用法：npm run thumb  |  npm run thumb -- --force  |  npm run thumb -- wulingchunse

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PUBLIC_DIR = await fs.realpath(path.join(ROOT, 'public'));
const THUMBS_DIR = path.join(PUBLIC_DIR, 'images', 'thumbs');

const args = process.argv.slice(2);
const force = args.includes('--force');
const filterIds = new Set(args.filter((a) => !a.startsWith('--')));

function assertUnderPublic(relUrl, label) {
  if (typeof relUrl !== 'string' || !relUrl.startsWith('/') || relUrl.startsWith('//') || relUrl.includes('..') || relUrl.includes('\\')) {
    throw new Error(`非法站内路径 (${label}): ${relUrl}`);
  }
  const resolved = path.resolve(PUBLIC_DIR, relUrl.slice(1));
  if (resolved !== PUBLIC_DIR && !resolved.startsWith(PUBLIC_DIR + path.sep)) {
    throw new Error(`路径越界 (${label}): ${relUrl}`);
  }
  return resolved;
}

async function exists(p) {
  try {
    await fs.access(p);
    return true;
  } catch {
    return false;
  }
}

async function main() {
  let sharp;
  try {
    ({ default: sharp } = await import('sharp'));
  } catch {
    console.error('[thumb] 未检测到 sharp（通常随 Astro 依赖自动安装），请先执行 npm ci。');
    process.exit(1);
  }

  const data = JSON.parse(await fs.readFile(path.join(ROOT, 'src/data/scenes.json'), 'utf8'));
  const scenes = (data.scenes || []).filter((s) => s.status === 'done');
  await fs.mkdir(THUMBS_DIR, { recursive: true });

  let created = 0;
  let skipped = 0;

  for (const s of scenes) {
    if (filterIds.size > 0 && !filterIds.has(s.id)) continue;
    if (!s.image || !s.thumb) {
      console.warn(`[thumb] 跳过 ${s.id}：缺少 image 或 thumb 字段`);
      continue;
    }

    const srcPath = assertUnderPublic(s.image, `${s.id}.image`);
    const dstPath = assertUnderPublic(s.thumb, `${s.id}.thumb`);

    if (!(await exists(srcPath))) {
      console.error(`[thumb] 找不到主图：public${s.image}`);
      process.exitCode = 1;
      continue;
    }

    if (!force && (await exists(dstPath))) {
      skipped++;
      continue;
    }

    await fs.mkdir(path.dirname(dstPath), { recursive: true });
    const info = await sharp(srcPath)
      .resize({ width: 720, height: 720, fit: 'inside', withoutEnlargement: true })
      .webp({ quality: 86, effort: 5 })
      .toFile(dstPath);

    created++;
    console.log(`[thumb] 已生成 public${s.thumb}（${info.width}×${info.height}, ${(info.size / 1024).toFixed(1)} KB）`);
  }

  console.log(`[thumb] 完成：新生成 ${created} 张，已存在跳过 ${skipped} 张。`);
}

main().catch((e) => {
  console.error('[thumb] 执行失败：', e);
  process.exit(1);
});
