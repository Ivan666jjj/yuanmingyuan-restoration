#!/usr/bin/env node
// 构建前抓取 open 的认领 issue，生成 src/data/claims.json。
// 由 deploy.yml 的 preCommands 调用；网络或接口失败时保留上次快照，不中断构建。
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = 'Ivan666jjj/yuanmingyuan-restoration';
const OUT = path.join(ROOT, 'src/data/claims.json');
const PREFIXES = ['[认领]', '认领：', '认领:', '[claim]', 'claim：', 'claim:'];

const norm = (s) => String(s ?? '')
  .replace(/[\s·・《》「」『』（）()\[\]【】,，.。:：、;；!！?？\-—–_]/g, '')
  .toLowerCase();

const isClaim = (issue) => {
  const labels = (issue.labels || []).map((l) => (l.name || '').toLowerCase());
  const title = (issue.title || '').trim().toLowerCase();
  return labels.includes('claim') || PREFIXES.some((p) => title.startsWith(p));
};

const sceneName = (issue) => {
  const m = (issue.body || '').match(/###\s*景点名称\s*\n+([^\n#]+)/);
  if (m) return m[1].trim().replace(/`/g, '');
  let t = (issue.title || '').trim();
  const p = PREFIXES.find((x) => t.toLowerCase().startsWith(x));
  if (p) t = t.slice(p.length);
  return t.split('·')[0].trim();
};

const matchScene = (name, scenes) => {
  const n = norm(name);
  if (!n) return null;
  for (const s of scenes) if (norm(s.name) === n || norm(s.en) === n) return s;
  for (const s of scenes) {
    const a = norm(s.name), b = norm(s.en);
    if (a && (a.includes(n) || n.includes(a))) return s;
    if (b && (b.includes(n) || n.includes(b))) return s;
  }
  return null;
};

async function main() {
  const data = JSON.parse(await fs.readFile(path.join(ROOT, 'src/data/scenes.json'), 'utf8'));
  const scenes = data.scenes || [];
  const headers = {
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    'User-Agent': 'yuanmingyuan-claims',
  };
  if (process.env.GITHUB_TOKEN) headers.Authorization = `Bearer ${process.env.GITHUB_TOKEN}`;

  let issues;
  try {
    const res = await fetch(`https://api.github.com/repos/${REPO}/issues?state=open&per_page=100`, { headers });
    if (!res.ok) throw new Error(`GitHub ${res.status}: ${(await res.text()).slice(0, 200)}`);
    issues = await res.json();
  } catch (err) {
    console.warn(`[claims] fetch failed, keep existing snapshot: ${err.message}`);
    try { await fs.access(OUT); } catch {
      await fs.writeFile(OUT, JSON.stringify({ generatedAt: null, claims: {} }, null, 2) + '\n');
    }
    return;
  }

  const claims = {};
  for (const issue of issues) {
    if (issue.pull_request || !isClaim(issue)) continue;
    const scene = matchScene(sceneName(issue), scenes);
    if (!scene) {
      console.warn(`[claims] #${issue.number} unmatched: ${sceneName(issue)}`);
      continue;
    }
    (claims[scene.id] ||= []).push({
      issue: issue.number,
      title: issue.title,
      user: issue.user?.login || '',
      url: issue.html_url,
      createdAt: issue.created_at,
    });
  }

  const out = { generatedAt: new Date().toISOString(), repo: REPO, claims };
  await fs.writeFile(OUT, JSON.stringify(out, null, 2) + '\n');
  console.log(`[claims] ${Object.keys(claims).length} scene(s): ${Object.keys(claims).join(', ') || '-'}`);
}

main().catch((err) => {
  console.warn(`[claims] unexpected error, keep existing snapshot: ${err.message}`);
});