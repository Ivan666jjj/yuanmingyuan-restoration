// Simple ops monitor: probes the live site + AI guide health and keeps a single
// GitHub issue updated when something fails or the daily quota runs high.
// Run: GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/repo node scripts/ops/monitor.mjs

const SITE = (process.env.SITE_URL || 'https://ivan666jjj.github.io/yuanmingyuan-restoration').replace(/\/+$/, '');
const HEALTH = process.env.AI_HEALTH_URL || 'https://ymy-ai-guide.pages.dev/api/health';
const DRY = process.env.DRY_RUN === '1';
const REPO = process.env.GITHUB_REPOSITORY || '';
const TOKEN = process.env.GITHUB_TOKEN || '';
const FAIL_TITLE = '[ops-monitor] 站点或 AI 导游异常';
const BUDGET_TITLE = '[ops-monitor] AI 导游今日额度告警';

const now = new Date();
const today = now.toISOString().slice(0, 10);
const stamp = now.toISOString().replace('T', ' ').slice(0, 19) + ' UTC';

async function getText(url, tries = 2) {
  let lastErr;
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(18000) });
      const text = await res.text();
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return text;
    } catch (e) {
      lastErr = e;
      if (i + 1 < tries) await new Promise((r) => setTimeout(r, 2500));
    }
  }
  throw lastErr;
}

async function gh(method, path, body) {
  if (!TOKEN || !REPO || DRY) return null;
  const res = await fetch(`https://api.github.com/repos/${REPO}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      Accept: 'application/vnd.github+json',
      'Content-Type': 'application/json',
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error(`GitHub API ${method} ${path}: HTTP ${res.status}`);
  return res.status === 204 ? null : res.json();
}

async function findOpenIssue(title) {
  if (!TOKEN || !REPO || DRY) return null;
  const issues = await gh('GET', '/issues?state=open&per_page=100');
  return (issues || []).find((x) => x.title === title && !x.pull_request) || null;
}

async function alert(title, message, oncePerDay = true) {
  console.log(`[alert] ${title}: ${message}`);
  if (DRY || !TOKEN || !REPO) return;
  try {
    const existing = await findOpenIssue(title);
    if (!existing) {
      await gh('POST', '/issues', { title, body: `${message}\n\n时间：${stamp}` });
      console.log('  created alert issue');
      return;
    }
    if (oncePerDay) {
      const comments = await gh('GET', `/issues/${existing.number}/comments?per_page=100`);
      const seen = (comments || []).some((c) => String(c.body || '').includes(today));
      if (seen) {
        console.log(`  issue #${existing.number} already updated today`);
        return;
      }
    }
    await gh('POST', `/issues/${existing.number}/comments`, { body: `${message}\n\n时间：${stamp}` });
    console.log(`  commented on issue #${existing.number}`);
  } catch (e) {
    console.error('  alert failed:', e.message);
  }
}

async function resolve(title, note) {
  if (DRY || !TOKEN || !REPO) return;
  try {
    const existing = await findOpenIssue(title);
    if (!existing) return;
    await gh('POST', `/issues/${existing.number}/comments`, { body: `${note}\n\n时间：${stamp}` });
    await gh('PATCH', `/issues/${existing.number}`, { state: 'closed' });
    console.log(`[resolved] ${title} (issue #${existing.number})`);
  } catch (e) {
    console.error('  resolve failed:', e.message);
  }
}

const failures = [];

try {
  const home = await getText(SITE + '/');
  if (!home.includes('圆明园')) failures.push(`- 首页内容异常：未包含「圆明园」`);
  console.log('home: ok');
} catch (e) {
  failures.push(`- 首页探测失败：${e.message}`);
  console.log('home: FAIL', e.message);
}

try {
  const scene = await getText(SITE + '/gallery/haiyantang/');
  if (!scene.includes('海晏堂')) failures.push(`- 海晏堂详情页内容异常`);
  console.log('scene: ok');
} catch (e) {
  failures.push(`- 海晏堂详情页探测失败：${e.message}`);
  console.log('scene: FAIL', e.message);
}

let health = null;
try {
  const txt = await getText(HEALTH);
  health = JSON.parse(txt);
  if (!health.ok) failures.push(`- AI 健康检查返回异常：${txt.slice(0, 160)}`);
  else console.log(`health: ok (model=${health.model}, kv=${health.kv}, today=${health.today}/${health.dailyLimit})`);
  if (health.ok && health.kv === false) {
    await alert(FAIL_TITLE, '- AI Worker 已部署但 KV 限流绑定不可用（健康检查 kv=false）', false);
  }
} catch (e) {
  failures.push(`- AI 导游健康检查失败：${e.message}`);
  console.log('health: FAIL', e.message);
}

if (failures.length) {
  await alert(FAIL_TITLE, `检测到以下问题：\n${failures.join('\n')}`, true);
  process.exitCode = 1;
} else {
  await resolve(FAIL_TITLE, '站点与 AI 导游健康检查已恢复正常。');
}

if (health && health.ok && typeof health.today === 'number' && health.dailyLimit > 0) {
  const ratio = health.today / health.dailyLimit;
  if (ratio >= 0.8) {
    await alert(
      BUDGET_TITLE,
      `AI 导游今日已用 ${health.today} / ${health.dailyLimit} 次（${Math.round(ratio * 100)}%），接近每日额度上限。`,
      true,
    );
  } else {
    await resolve(BUDGET_TITLE, `AI 导游今日用量回落到 ${health.today} / ${health.dailyLimit} 次（或已跨日重置）。`);
  }
}

console.log(failures.length ? 'RESULT: FAIL' : 'RESULT: OK');
