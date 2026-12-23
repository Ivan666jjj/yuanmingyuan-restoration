// Cloudflare Worker: "问小园" AI guide proxy for yuanmingyuan-restoration.
// Keeps the model API key server-side, retrieves scene context from the public
// ai-digest.json, enforces a light per-IP rate limit, and returns JSON answers.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get('Origin') || '';
    const cors = corsHeaders(origin, env);

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: cors || {} });
    }
    if (request.method === 'GET' && url.pathname === '/api/health') {
      return json({ ok: true, model: env.AI_MODEL || 'qwen3.6-flash' }, 200, cors);
    }
    if (request.method !== 'POST' || url.pathname !== '/api/ask') {
      return json({ error: 'not_found' }, 404, cors);
    }
    if (!cors) return json({ error: 'forbidden_origin' }, 403, {});

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: 'bad_json' }, 400, cors);
    }
    const question = String(body?.question || '').replace(/\s+/g, ' ').trim().slice(0, 300);
    if (!question) return json({ error: 'empty_question' }, 400, cors);

    const history = sanitizeHistory(body?.history);

    const ip = request.headers.get('cf-connecting-ip') || request.headers.get('x-forwarded-for') || 'unknown';
    const rl = await checkRate(env, ip);
    if (!rl.ok) {
      return json({ error: 'rate_limited', retryAfter: rl.retryAfter }, 429, { ...cors, 'Retry-After': String(rl.retryAfter) });
    }

    if (!env.AI_API_KEY) return json({ error: 'not_configured' }, 503, cors);

    let digest;
    try {
      digest = await getDigest(env);
    } catch {
      return json({ error: 'digest_unavailable' }, 502, cors);
    }

    const base = (env.AI_BASE_URL || 'https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1').replace(/\/+$/, '');
    const model = env.AI_MODEL || 'qwen3.6-flash';
    const messages = [
      { role: 'system', content: buildSystemPrompt(digest, question) },
      ...history,
      { role: 'user', content: question },
    ];

    let upstream;
    try {
      upstream = await fetch(`${base}/chat/completions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${env.AI_API_KEY}` },
        body: JSON.stringify({ model, messages, temperature: 0.35, max_tokens: 800, stream: false }),
        signal: AbortSignal.timeout(28000),
      });
    } catch {
      return json({ error: 'upstream_timeout' }, 504, cors);
    }
    if (!upstream.ok) return json({ error: 'upstream_error' }, 502, cors);
    let data;
    try {
      data = await upstream.json();
    } catch {
      return json({ error: 'upstream_bad_json' }, 502, cors);
    }
    const answer = String(data?.choices?.[0]?.message?.content || '').trim();
    if (!answer) return json({ error: 'empty_answer' }, 502, cors);
    return json({ answer, model }, 200, { ...cors, 'Cache-Control': 'no-store' });
  },
};

function json(obj, status, headers = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...headers },
  });
}

function corsHeaders(origin, env) {
  const allowed = String(env.ALLOWED_ORIGINS || 'https://ivan666jjj.github.io,http://localhost:4321,http://127.0.0.1:4321')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
  const isLocal = /^http:\/\/localhost(:\d+)?$/.test(origin) || /^http:\/\/127\.0\.0\.1(:\d+)?$/.test(origin);
  const ok = env.ALLOW_ANY_ORIGIN === '1' || allowed.includes(origin) || (origin && isLocal);
  if (!ok) return null;
  return {
    'Access-Control-Allow-Origin': origin,
    Vary: 'Origin',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
  };
}

function sanitizeHistory(h) {
  if (!Array.isArray(h)) return [];
  const out = [];
  for (const m of h.slice(-6)) {
    if (!m || (m.role !== 'user' && m.role !== 'assistant')) continue;
    const content = String(m.content || '').replace(/\s+/g, ' ').trim().slice(0, 600);
    if (content) out.push({ role: m.role, content });
  }
  return out.slice(-4);
}

const memRate = new Map();
async function checkRate(env, ip) {
  const WINDOW = 600;
  const LIMIT = Number(env.RATE_LIMIT_PER_10MIN || 12);
  const bucket = Math.floor(Date.now() / 1000 / WINDOW);
  const key = `rl:${ip}:${bucket}`;
  if (env.RATE) {
    const cur = Number((await env.RATE.get(key)) || 0);
    if (cur >= LIMIT) return { ok: false, retryAfter: WINDOW - (Math.floor(Date.now() / 1000) % WINDOW) };
    await env.RATE.put(key, String(cur + 1), { expirationTtl: WINDOW + 60 });
    return { ok: true };
  }
  const now = Date.now();
  const k = `${ip}:${bucket}`;
  const n = (memRate.get(k) || 0) + 1;
  memRate.set(k, n);
  if (memRate.size > 2000) for (const [ek] of memRate) if (!ek.endsWith(`:${bucket}`)) memRate.delete(ek);
  if (n > LIMIT) return { ok: false, retryAfter: WINDOW - (Math.floor(now / 1000) % WINDOW) };
  return { ok: true };
}

let digestCache = null;
let digestAt = 0;
async function getDigest(env) {
  if (digestCache && Date.now() - digestAt < 10 * 60 * 1000) return digestCache;
  const urls = [
    env.DIGEST_URL,
    'https://ivan666jjj.github.io/yuanmingyuan-restoration/ai-digest.json',
    'https://cdn.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@main/public/ai-digest.json',
  ].filter(Boolean);
  let lastErr;
  for (const u of urls) {
    try {
      const r = await fetch(u, { signal: AbortSignal.timeout(8000), cf: { cacheTtl: 600 } });
      if (!r.ok) throw new Error(String(r.status));
      const d = await r.json();
      if (!d || !Array.isArray(d.scenes)) throw new Error('bad_digest');
      digestCache = d;
      digestAt = Date.now();
      return d;
    } catch (e) {
      lastErr = e;
    }
  }
  throw lastErr || new Error('digest');
}

function tokenize(q) {
  const s = String(q || '').toLowerCase();
  const toks = new Set();
  for (const m of s.matchAll(/[a-z0-9]{2,}/g)) toks.add(m[0]);
  const zh = s.replace(/[^\u4e00-\u9fff]/g, '');
  for (let i = 0; i < zh.length - 1; i++) toks.add(zh.slice(i, i + 2));
  for (const k of ['待修复', '未复原', '剩余', '复原', '三维', '模型', '绘本', '原作', '统计', '进度']) if (s.includes(k)) toks.add(k);
  return [...toks];
}

function pickScenes(digest, question) {
  const toks = tokenize(question);
  const q = question.toLowerCase();
  const wantsOpen = /待修复|未复原|剩|剩余|remaining|open|未完成/.test(q);
  const scored = [];
  for (const s of digest.scenes) {
    const hay = [s.id, s.name, s.en, s.garden, s.category, s.ref, s.model, s.annotation, ...(s.confirmed || []), ...(s.inferred || []), ...(s.sources || [])]
      .join(' ')
      .toLowerCase();
    let score = 0;
    for (const t of toks) {
      if (!t) continue;
      if (hay.includes(t)) score += t.length >= 3 ? 3 : 2;
    }
    if (s.name && q.includes(String(s.name).toLowerCase())) score += 10;
    if (s.id && q.includes(String(s.id).toLowerCase())) score += 10;
    if (wantsOpen && s.status === 'open') score += 1;
    if (score > 0) scored.push([score, s]);
  }
  scored.sort((a, b) => b[0] - a[0]);
  return scored.slice(0, 6).map((x) => x[1]);
}

function buildSystemPrompt(digest, question) {
  const st = digest.stats || {};
  const picked = pickScenes(digest, question);
  const lines = [];
  lines.push('你是「问小园」——圆明园数字复原计划的 AI 导览助手。');
  lines.push('回答规则：');
  lines.push('1. 只依据下方【站内资料】回答；资料没有写到的事，明确说「站内资料暂未收录」，不要编造页码、史实、链接或数字。');
  lines.push('2. 默认用简体中文回答（用户用英文提问则用英文）；简洁准确，一般 80–350 字，可用短列表。');
  lines.push('3. 区分「确证」与「推断」；提醒本站为 AI 考据级复原，不是考古测绘，不可作修复施工或论文依据。');
  lines.push('4. 遇到「还剩哪些待修复」「多少景」等问题，直接引用统计数字与名单。');
  lines.push('');
  lines.push('【站点概况】');
  lines.push(`圆明三园 108 景体系：已复原 ${st.registerDone}/${st.registerTotal}；另有 ${st.supplements} 处补充景；站内共 ${st.total} 个条目（已复原 ${st.done}，待修复 ${st.open}），其中 ${st.with3d} 景带可旋转三维模型。`);
  if (st.gardens) lines.push('分园已复原：' + st.gardens.map((g) => `${g.garden} ${g.done}/${g.total}`).join('、'));
  if (st.openByGarden) lines.push('待修复（按园）：' + st.openByGarden.filter((g) => g.names.length).map((g) => `${g.garden}：${g.names.join('、')}`).join('；'));
  lines.push('');
  lines.push('【站内资料（按问题检索到的相关景点）】');
  if (!picked.length) {
    lines.push('（未检索到明确相关的景点条目；请基于上面的站点概况回答，或说明暂无相关资料。）');
  } else {
    for (const s of picked) {
      const parts = [`【${s.name}${s.en ? ' / ' + s.en : ''}】（id: ${s.id}｜${s.garden}｜${s.category}｜${s.status === 'done' ? '已复原' : '待修复'}${s.tier ? '｜' + s.tier + ' 级' : ''}${s.has3d ? '｜有 3D 模型' : ''}）`];
      if (s.annotation) parts.push('简介：' + s.annotation);
      if (s.ref) parts.push('参照：' + s.ref);
      if (s.model) parts.push('图像模型：' + s.model);
      if (s.confirmed && s.confirmed.length) parts.push('确证：' + s.confirmed.join('；'));
      if (s.inferred && s.inferred.length) parts.push('推断：' + s.inferred.join('；'));
      if (s.sources && s.sources.length) parts.push('来源：' + s.sources.join('；'));
      lines.push(parts.join(' '));
    }
  }
  return lines.join('\n').slice(0, 9000);
}
