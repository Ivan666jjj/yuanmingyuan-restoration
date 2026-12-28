#!/usr/bin/env node
// P0-4 · 证据分级体检：图册只收 A / B；出现 C 级或缺失等级就退出码 1 并列出景名。
// 数据字段沿用 scenes.json 的 tier（A | B），不改数据结构。
// 用法：node scripts/check-grades.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const data = JSON.parse(fs.readFileSync(path.join(root, 'src/data/scenes.json'), 'utf8'));
const scenes = data.scenes || [];

const counts = { A: 0, B: 0, C: 0, missing: 0 };
const bad = [];
for (const s of scenes) {
  const tier = s.tier;
  if (tier === 'A') counts.A++;
  else if (tier === 'B') counts.B++;
  else if (tier === 'C') { counts.C++; bad.push(`${s.name}（C 级）`); }
  else { counts.missing++; bad.push(`${s.name}（缺等级）`); }
}

console.log(`A: ${counts.A} / B: ${counts.B} / C: ${counts.C} / 缺失: ${counts.missing}（共 ${scenes.length} 条）`);

if (counts.C > 0 || counts.missing > 0) {
  console.error('✗ 图册存在 C 级或缺失等级的条目（图册只收 A / B）：');
  for (const name of bad) console.error('  - ' + name);
  process.exit(1);
}

console.log('✓ 图册全部为 A / B 级，无 C 级、无缺级。');
