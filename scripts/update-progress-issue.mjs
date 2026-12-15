// 依据 scenes.json + claims.json 生成并更新 Issue #67「77 景进度墙」正文。
// 用法：GITHUB_TOKEN=... node scripts/update-progress-issue.mjs
// 调试：DRY_RUN=1 node scripts/update-progress-issue.mjs

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = process.env.GITHUB_REPOSITORY || 'Ivan666jjj/yuanmingyuan-restoration';
const ISSUE = Number(process.env.ISSUE_NUMBER || 67);

if (!/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(REPO)) {
  throw new Error('invalid GITHUB_REPOSITORY');
}
if (!Number.isInteger(ISSUE) || ISSUE <= 0) {
  throw new Error('invalid ISSUE_NUMBER');
}

const data = JSON.parse(await fs.readFile(path.join(ROOT, 'src/data/scenes.json'), 'utf8'));
const scenes = data.scenes || [];
let claims = {};
try {
  claims = (JSON.parse(await fs.readFile(path.join(ROOT, 'src/data/claims.json'), 'utf8')).claims) || {};
} catch {
  claims = {};
}

const done = scenes.filter((s) => s.status === 'done');
const claimed = scenes.filter((s) => s.status !== 'done' && claims[s.id]);
const availableCount = scenes.length - done.length - claimed.length;

const gardens = [...new Set(scenes.map((s) => s.garden))];

const staticTail = `## 认领方式

1. 在下方回复「认领 · 景点名」，说明你打算用 Blender、AI 出图还是别的路线；
2. 自备参考：优先《四十景图咏》（公有领域）、样式雷图档、考古照片，注明藏品号或档号；
3. 成图本地粘贴到 issue，不要外链（小红书/微博图片带防盗链，GitHub 抓不到）；
4. 母版 2940×1912，或长边 ≥1600 的 WebP/PNG；复原图以 CC BY-SA 4.0 共享；
5. 用了 AI 需标注模型版本与完整提示词；三维渲染需注明是复原而非测绘。

## 更新约定

- 提交时在 \`src/data/scenes.json\` 把对应景的 \`status\` 改为 \`done\`；
- 形制存疑的部分在图上标注「按图估算」，不混进实测；
- 本站图像为 AI 考据级复原，非考古测绘，不作为修复施工或论文插图依据。`;

const lines = [
  '## 现状',
  '',
  `清单 ${scenes.length} 景，已复原 **${done.length}** 景，认领中 **${claimed.length}** 景，待认领 **${availableCount}** 景。`,
  '',
  '本页由 GitHub Action 依据 `src/data/scenes.json` 与认领数据自动生成，每次合并后刷新；方框勾上即表示该景已并入站点。',
  '',
];

const byId = new Map(scenes.map((s) => [s.id, s]));
const seenPairs = new Set();
const pairNotes = [];
for (const s of scenes) {
  if (!s.sameSiteId || !byId.has(s.sameSiteId)) continue;
  const paired = byId.get(s.sameSiteId);
  const key = [s.id, paired.id].sort().join(':');
  if (seenPairs.has(key)) continue;
  seenPairs.add(key);
  const first = s.status === 'done' ? s : paired;
  const second = first === s ? paired : s;
  const statusOf = (item) => (item.status === 'done' ? '已复原' : '待认领');
  const note = second.sameSiteNote || first.sameSiteNote || '';
  pairNotes.push(`> - **${first.name}**（${statusOf(first)}） ↔ **${second.name}**（${statusOf(second)}）：${note}`);
}
if (pairNotes.length > 0) {
  lines.push(`> **同址对照说明**：清单保留 ${scenes.length} 景不合并，以下条目同址但依据不同史料分别收录，认领与浏览时可相互对照：`);
  lines.push(...pairNotes, '');
}

for (const garden of gardens) {
  const list = scenes.filter((s) => s.garden === garden);
  const gardenDone = list.filter((s) => s.status === 'done').length;
  lines.push(`### ${garden}（${gardenDone}/${list.length}）`, '');
  for (const s of list) {
    const box = s.status === 'done' ? '[x]' : '[ ]';
    const who = s.status !== 'done' && claims[s.id]?.[0]?.user ? ` · 认领中 @${claims[s.id][0].user}` : '';
    const ref = String(s.ref || '').replace(/^依据[:：]\s*/, '');
    const shortRef = ref.length > 60 ? ref.slice(0, 60).replace(/[，、；\s]+$/, '') + '…' : ref;
    lines.push(`- ${box} **${s.name}** · ${s.category} · 依据：${shortRef}${who}`);
  }
  lines.push('');
}

lines.push(staticTail, '');
lines.push(`> 最后更新：${new Date().toISOString().slice(0, 16).replace('T', ' ')} UTC · 自动脚本 \`scripts/update-progress-issue.mjs\``, '');

const body = lines.join('\n');

if (process.env.DRY_RUN) {
  console.log(body);
  process.exit(0);
}

const token = process.env.GITHUB_TOKEN;
if (!token) {
  console.error('missing GITHUB_TOKEN');
  process.exit(1);
}

const headers = {
  Authorization: `Bearer ${token}`,
  Accept: 'application/vnd.github+json',
  'X-GitHub-Api-Version': '2022-11-28',
  'User-Agent': 'yuanmingyuan-progress',
  'Content-Type': 'application/json',
};

const apiUrl = new URL(`https://api.github.com/repos/${REPO}/issues/${ISSUE}`);
if (apiUrl.origin !== 'https://api.github.com') {
  throw new Error('unexpected API origin');
}
const res = await fetch(apiUrl, {
  method: 'PATCH',
  headers,
  body: JSON.stringify({ body }),
});
if (!res.ok) {
  console.error(`update failed: ${res.status} ${(await res.text()).slice(0, 300)}`);
  process.exit(1);
}
console.log(`[progress] issue #${ISSUE} updated: ${done.length}/${scenes.length} done, ${claimed.length} claimed, ${availableCount} available`);
