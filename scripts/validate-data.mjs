#!/usr/bin/env node
// 零依赖数据与资源完整性校验脚本：校验 scenes.json / contributors.json / modelHotspots.json / sceneEvidence.json、
// 中英双语字段一致性（i18n.js）、public/ 下图片与 GLB 资源真实存在性及孤立资产清理、以及 scripts/3d/*.py 路径洁净度。
// 用法：npm run check  或  node scripts/validate-data.mjs

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CATEGORY_EN, GARDEN_EN, STANDARD_AUTHORS } from '../src/data/i18n.js';
import { GARDEN_POLYS, LAKES, CANALS, ISLANDS, mapXZ, pointInPoly } from '../src/sandbox3d/constants.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PUBLIC_DIR = await fs.realpath(path.join(ROOT, 'public'));

const VALID_GARDENS = new Set(['圆明园', '长春园', '绮春园']);
const VALID_STATUSES = new Set(['done', 'open']);
const VALID_TIERS = new Set(['A', 'B']);
const VALID_SOURCE_TYPES = new Set(['painting', 'engraving', 'photo', 'plan', 'archive', 'site']);
const MAX_REF_LEN = 60;
const SVG_MAX_X = 1000;
const SVG_MAX_Y = 700;
const GLB_WARN_BYTES = 7 * 1024 * 1024;
const GLB_MAX_BYTES = 10 * 1024 * 1024;
const LOCAL_PATH_PATTERNS = ['/home/', '/Users/', 'C:\\'];

const CJK_RE = /[\u4e00-\u9fff]/;

const errors = [];
const warnings = [];
const referencedPublicAssets = new Set();

const err = (scope, msg) => errors.push(`[${scope}] ${msg}`);
const warn = (scope, msg) => warnings.push(`[${scope}] ${msg}`);

const isNonEmptyStr = (v) => typeof v === 'string' && v.trim().length > 0;

async function readJson(relPath) {
  const full = path.join(ROOT, relPath);
  const raw = await fs.readFile(full, 'utf8');
  return JSON.parse(raw);
}

// 严格限定路径必须以 '/' 开头且 realpath 落在 public/ 内，防路径穿越
async function resolvePublicAsset(relUrl, scope, fieldLabel) {
  if (!isNonEmptyStr(relUrl)) {
    err(scope, `缺少字段 ${fieldLabel}`);
    return null;
  }
  if (!relUrl.startsWith('/') || relUrl.startsWith('//') || relUrl.includes('..') || relUrl.includes('\\')) {
    err(scope, `${fieldLabel} 路径不合法（须为站内绝对路径且不含 ..）：${relUrl}`);
    return null;
  }
  const candidate = path.resolve(PUBLIC_DIR, relUrl.slice(1));
  if (candidate !== PUBLIC_DIR && !candidate.startsWith(PUBLIC_DIR + path.sep)) {
    err(scope, `${fieldLabel} 路径越界出 public/：${relUrl}`);
    return null;
  }
  try {
    const real = await fs.realpath(candidate);
    if (real !== PUBLIC_DIR && !real.startsWith(PUBLIC_DIR + path.sep)) {
      err(scope, `${fieldLabel} 符号链接越界出 public/：${relUrl}`);
      return null;
    }
    referencedPublicAssets.add(real);
    return real;
  } catch {
    const hint = fieldLabel === 'thumb' ? '（可运行 npm run thumb 自动从主图生成）' : '';
    err(scope, `${fieldLabel} 指向的文件不存在：public${relUrl}${hint}`);
    return null;
  }
}

// 纯 Buffer 解析 WebP (VP8 / VP8L / VP8X) 与 PNG 宽高，零外部依赖
async function readImageDimensions(filePath) {
  const fh = await fs.open(filePath, 'r');
  try {
    const buf = Buffer.alloc(64);
    const { bytesRead } = await fh.read(buf, 0, 64, 0);
    if (bytesRead < 24) return null;

    // PNG: 89 50 4E 47 0D 0A 1A 0A
    if (
      buf[0] === 0x89 &&
      buf[1] === 0x50 &&
      buf[2] === 0x4e &&
      buf[3] === 0x47 &&
      buf[4] === 0x0d &&
      buf[5] === 0x0a &&
      buf[6] === 0x1a &&
      buf[7] === 0x0a
    ) {
      return {
        format: 'png',
        width: buf.readUInt32BE(16),
        height: buf.readUInt32BE(20),
      };
    }

    // WebP: RIFF....WEBP
    if (buf.subarray(0, 4).toString('ascii') === 'RIFF' && buf.subarray(8, 12).toString('ascii') === 'WEBP') {
      const chunk = buf.subarray(12, 16).toString('ascii');
      if (chunk === 'VP8 ' && bytesRead >= 30 && buf[23] === 0x9d && buf[24] === 0x01 && buf[25] === 0x2a) {
        return {
          format: 'webp',
          width: buf.readUInt16LE(26) & 0x3fff,
          height: buf.readUInt16LE(28) & 0x3fff,
        };
      }
      if (chunk === 'VP8L' && bytesRead >= 25 && buf[20] === 0x2f) {
        const bits = buf.readUInt32LE(21);
        return {
          format: 'webp',
          width: (bits & 0x3fff) + 1,
          height: ((bits >> 14) & 0x3fff) + 1,
        };
      }
      if (chunk === 'VP8X' && bytesRead >= 30) {
        const width = 1 + (buf[24] | (buf[25] << 8) | (buf[26] << 16));
        const height = 1 + (buf[27] | (buf[28] << 8) | (buf[29] << 16));
        return { format: 'webp', width, height };
      }
    }
    return null;
  } finally {
    await fh.close();
  }
}

// 校验 glTF 2.0 GLB 二进制头、体积及 Draco 扩展检测
async function inspectGlb(filePath, scope, relUrl) {
  const stat = await fs.stat(filePath);
  const mb = stat.size / (1024 * 1024);
  if (stat.size > GLB_MAX_BYTES) {
    err(scope, `GLB 超出 10 MB 硬上限（${mb.toFixed(2)} MB）：${relUrl}`);
  } else if (stat.size > GLB_WARN_BYTES) {
    warn(scope, `GLB 超过 7 MB 建议值（${mb.toFixed(2)} MB，未超 10 MB 硬上限）：${relUrl}`);
  }

  const fh = await fs.open(filePath, 'r');
  try {
    const hdr = Buffer.alloc(20);
    const { bytesRead } = await fh.read(hdr, 0, 20, 0);
    if (bytesRead < 20 || hdr.subarray(0, 4).toString('ascii') !== 'glTF') {
      err(scope, `GLB 文件头无效（非 glTF 二进制格式）：${relUrl}`);
      return;
    }
    const version = hdr.readUInt32LE(4);
    if (version !== 2) {
      err(scope, `GLB 版本非 glTF 2.0（检测到 v${version}）：${relUrl}`);
      return;
    }
    const jsonChunkLen = hdr.readUInt32LE(12);
    const jsonChunkType = hdr.subarray(16, 20).toString('ascii');
    if (jsonChunkType === 'JSON' && jsonChunkLen > 0 && jsonChunkLen <= 4 * 1024 * 1024) {
      const jsonBuf = Buffer.alloc(jsonChunkLen);
      await fh.read(jsonBuf, 0, jsonChunkLen, 20);
      if (jsonBuf.includes('KHR_draco_mesh_compression')) {
        warn(scope, `GLB 含 Draco 压缩（建议新模型改用精简几何无压缩导出，避免境外解码器瓶颈）：${relUrl}`);
      }
      try {
        const gltf = JSON.parse(jsonBuf.toString('utf8'));
        const scene = gltf.scenes?.[gltf.scene ?? 0];
        const activeNodes = (scene?.nodes || []).map((i) => gltf.nodes?.[i]?.name || '');
        const backdrop = activeNodes.filter((n) => /Far_Env/i.test(n));
        if (backdrop.length) {
          err(
            scope,
            `GLB 场景包含远景背景节点（${backdrop.join('、')}），会把包围盒撑到数百米，网页三维视图只剩灰色地面；远景仅限渲染图使用，不可进入 GLB：${relUrl}`,
          );
        }
      } catch {
        warn(scope, `GLB JSON 块无法解析，跳过场景节点检查：${relUrl}`);
      }
    }
  } finally {
    await fh.close();
  }
}

async function validateScenes() {
  const data = await readJson('src/data/scenes.json');
  if (!data || !Array.isArray(data.scenes) || data.scenes.length === 0) {
    err('scenes.json', '缺少非空 scenes 数组');
    return { scenes: [], doneCount: 0, ids: new Set() };
  }

  const ids = new Set();
  let doneCount = 0;

  for (let i = 0; i < data.scenes.length; i++) {
    const s = data.scenes[i];
    const scope = isNonEmptyStr(s?.id) ? s.id : `scenes[${i}]`;

    if (!isNonEmptyStr(s?.id) || !/^[a-z0-9-]+$/.test(s.id)) {
      err(scope, `id 非法（须为小写字母/数字/连字符）：${JSON.stringify(s?.id)}`);
    } else if (ids.has(s.id)) {
      err(scope, `存在重复 id：${s.id}`);
    } else {
      ids.add(s.id);
    }

    for (const field of ['name', 'en', 'category', 'ref', 'refEn']) {
      if (!isNonEmptyStr(s?.[field])) {
        err(scope, `缺少必填字符串字段 ${field}`);
      }
    }
    if (isNonEmptyStr(s?.refEn)) {
      if (CJK_RE.test(s.refEn)) err(scope, `refEn 混入中文字符：${s.refEn}`);
      if (s.refEn.length > 140) err(scope, `refEn 长度 ${s.refEn.length} 超出 140 字符上限`);
    }
    if (s?.sameSiteNote !== undefined || s?.sameSiteNoteEn !== undefined) {
      if (!isNonEmptyStr(s?.sameSiteNote) || !isNonEmptyStr(s?.sameSiteNoteEn)) {
        err(scope, 'sameSiteNote 与 sameSiteNoteEn 须成对提供且均不可为空');
      } else if (CJK_RE.test(s.sameSiteNoteEn)) {
        err(scope, `sameSiteNoteEn 混入中文字符：${s.sameSiteNoteEn}`);
      }
    }
    if (!VALID_GARDENS.has(s?.garden)) {
      err(scope, `garden 值非法（须为 圆明园/长春园/绮春园）：${JSON.stringify(s?.garden)}`);
    }
    if (!VALID_STATUSES.has(s?.status)) {
      err(scope, `status 值非法（须为 done/open）：${JSON.stringify(s?.status)}`);
    }
    if (s?.tier !== undefined && !VALID_TIERS.has(s.tier)) {
      err(scope, `tier 值非法（正式收录景须为 A 或 B，参见复原方法页证据分级）：${JSON.stringify(s.tier)}`);
    }
    if (s?.status === 'done' && !s?.tier) {
      warn(scope, '已复原景点缺少考据分级字段 tier（建议标注 A 或 B）');
    }
    if (typeof s?.x !== 'number' || !Number.isFinite(s.x) || s.x < 0 || s.x > SVG_MAX_X) {
      err(scope, `x 坐标越界（须在 0..${SVG_MAX_X}）：${s?.x}`);
    }
    if (typeof s?.y !== 'number' || !Number.isFinite(s.y) || s.y < 0 || s.y > SVG_MAX_Y) {
      err(scope, `y 坐标越界（须在 0..${SVG_MAX_Y}）：${s?.y}`);
    }
    if (isNonEmptyStr(s?.ref) && s.ref.length > MAX_REF_LEN) {
      err(scope, `ref 长度 ${s.ref.length} 超出 ${MAX_REF_LEN} 字上限（易撑坏图册卡片，详细考据请写入 model3d.basis）`);
    }

    if (s?.status === 'done') {
      doneCount++;
      for (const field of ['image', 'thumb', 'model', 'prompt']) {
        if (!isNonEmptyStr(s[field])) {
          err(scope, `已复原景点缺少必填字段 ${field}`);
        }
      }
      if (isNonEmptyStr(s.model) && CJK_RE.test(s.model) && !isNonEmptyStr(s.modelEn)) {
        err(scope, 'model 含中文时必须提供非空 modelEn');
      }
      if (s.modelEn !== undefined && (!isNonEmptyStr(s.modelEn) || CJK_RE.test(s.modelEn))) {
        err(scope, 'modelEn 须为非空英文字符串且不可混入中文字符');
      }

      const imgPath = await resolvePublicAsset(s.image, scope, 'image');
      const thumbPath = await resolvePublicAsset(s.thumb, scope, 'thumb');

      let imgDim = null;
      let thumbDim = null;

      if (imgPath) {
        imgDim = await readImageDimensions(imgPath);
        if (!imgDim) {
          err(scope, `image 无法解析为有效 WebP/PNG：${s.image}`);
        } else if (Math.max(imgDim.width, imgDim.height) < 1600) {
          err(scope, `image 长边不足 1600px（实际 ${imgDim.width}×${imgDim.height}）：${s.image}`);
        }
      }

      if (thumbPath) {
        thumbDim = await readImageDimensions(thumbPath);
        if (!thumbDim || thumbDim.format !== 'webp') {
          err(scope, `thumb 须为有效 WebP 文件：${s.thumb}`);
        } else if (Math.max(thumbDim.width, thumbDim.height) !== 720) {
          err(scope, `thumb 长边须为 720px（实际 ${thumbDim.width}×${thumbDim.height}）：${s.thumb}`);
        }
      }

      if (imgDim && thumbDim) {
        const rImg = imgDim.width / imgDim.height;
        const rThumb = thumbDim.width / thumbDim.height;
        const drift = Math.abs(rImg - rThumb) / rImg;
        if (drift > 0.03) {
          err(
            scope,
            `image（${imgDim.width}×${imgDim.height}）与 thumb（${thumbDim.width}×${thumbDim.height}）宽高比偏差 ${(drift * 100).toFixed(1)}% 超过 3%，疑似贴错缩略图`,
          );
        }
      }
    }

    if (s?.model3d) {
      const m = s.model3d;
      if (!isNonEmptyStr(s.modelEn)) {
        err(scope, '三维景点缺少必填字段 modelEn');
      }
      for (const field of ['glb', 'hero', 'tool', 'toolEn', 'basis', 'basisEn', 'license']) {
        if (!isNonEmptyStr(m[field])) {
          err(scope, `model3d 缺少必填字段 ${field}`);
        }
      }
      if (isNonEmptyStr(m.toolEn) && CJK_RE.test(m.toolEn)) {
        err(scope, 'model3d.toolEn 混入中文字符');
      }
      if (isNonEmptyStr(m.basisEn) && CJK_RE.test(m.basisEn)) {
        err(scope, 'model3d.basisEn 混入中文字符');
      }
      const glbPath = await resolvePublicAsset(m.glb, scope, 'model3d.glb');
      if (glbPath) {
        await inspectGlb(glbPath, scope, m.glb);
      }

      const heroPath = await resolvePublicAsset(m.hero, scope, 'model3d.hero');
      if (heroPath) {
        const d = await readImageDimensions(heroPath);
        if (!d) {
          err(scope, `model3d.hero 无法解析为有效 WebP/PNG：${m.hero}`);
        } else if (Math.max(d.width, d.height) < 1600) {
          err(scope, `model3d.hero 长边不足 1600px（实际 ${d.width}×${d.height}）：${m.hero}`);
        }
      }

      if (!Array.isArray(m.views) || m.views.length < 3) {
        err(scope, `model3d.views 须包含至少 3 张三视图（正立面/侧面/斜俯视）`);
      } else {
        for (let vi = 0; vi < m.views.length; vi++) {
          const vp = await resolvePublicAsset(m.views[vi], scope, `model3d.views[${vi}]`);
          if (vp) {
            const d = await readImageDimensions(vp);
            if (!d) {
              err(scope, `model3d.views[${vi}] 无法解析为有效 WebP/PNG：${m.views[vi]}`);
            } else if (Math.max(d.width, d.height) < 1200) {
              err(scope, `model3d.views[${vi}] 长边过小（实际 ${d.width}×${d.height}）：${m.views[vi]}`);
            }
          }
        }
      }
    }
  }

  for (const s of data.scenes) {
    if (s?.sameSiteId === undefined) continue;
    const scope = isNonEmptyStr(s?.id) ? s.id : 'scenes';
    if (!isNonEmptyStr(s.sameSiteId)) {
      err(scope, 'sameSiteId 若配置则不可为空');
    } else if (s.sameSiteId === s.id) {
      err(scope, `sameSiteId 不可指向自身：${s.sameSiteId}`);
    } else if (!ids.has(s.sameSiteId)) {
      err(scope, `sameSiteId 引用了未知景点 id：${s.sameSiteId}`);
    }
  }

  return { scenes: data.scenes, doneCount, ids };
}

async function validateContributors(doneCount) {
  const list = await readJson('src/data/contributors.json');
  if (!Array.isArray(list) || list.length === 0) {
    err('contributors.json', '须为非空数组');
    return;
  }
  let sum = 0;
  for (let i = 0; i < list.length; i++) {
    const c = list[i];
    const scope = isNonEmptyStr(c?.name) ? `contributors:${c.name}` : `contributors[${i}]`;
    if (!isNonEmptyStr(c?.name)) err(scope, '缺少 name');
    if (!isNonEmptyStr(c?.role)) err(scope, '缺少 role');
    if (!isNonEmptyStr(c?.roleEn)) {
      err(scope, '缺少 roleEn');
    } else if (CJK_RE.test(c.roleEn)) {
      err(scope, 'roleEn 混入中文字符');
    }
    if (!Number.isInteger(c?.scenes) || c.scenes < 0) {
      err(scope, `scenes 须为非负整数：${JSON.stringify(c?.scenes)}`);
    } else {
      sum += c.scenes;
    }
    if (!isNonEmptyStr(c?.url) || !c.url.startsWith('https://')) {
      err(scope, `url 须为 https:// 链接：${JSON.stringify(c?.url)}`);
    }
  }
  if (sum !== doneCount) {
    err('contributors.json', `贡献者景数合计（${sum}）与 scenes.json 已复原数（${doneCount}）不一致`);
  }
}

function validateI18nParity(scenes) {
  const byId = new Map(scenes.map((s) => [s.id, s]));

  for (const s of scenes) {
    const scope = isNonEmptyStr(s?.id) ? s.id : 'i18n';
    if (s?.garden && !GARDEN_EN[s.garden]) {
      err(scope, `garden 缺少 i18n.js 英文映射：${s.garden}`);
    }
    if (s?.category && !CATEGORY_EN[s.category]) {
      err(scope, `category 缺少 i18n.js 英文映射：${s.category}`);
    }
    if (isNonEmptyStr(s?.en) && CJK_RE.test(s.en)) {
      err(scope, `en 字段混入中文字符：${s.en}`);
    }
    const m = s?.model3d;
    if (m && (m.viewLabels !== undefined || m.viewLabelsEn !== undefined)) {
      const len = Array.isArray(m.views) ? m.views.length : 0;
      if (!Array.isArray(m.viewLabels) || m.viewLabels.length !== len || !m.viewLabels.every(isNonEmptyStr)) {
        err(scope, `model3d.viewLabels 长度须与 views（${len}）一致且全部为非空字符串`);
      }
      if (!Array.isArray(m.viewLabelsEn) || m.viewLabelsEn.length !== len || !m.viewLabelsEn.every(isNonEmptyStr)) {
        err(scope, `model3d.viewLabelsEn 长度须与 views（${len}）一致且全部为非空字符串`);
      } else if (m.viewLabelsEn.some((v) => CJK_RE.test(v))) {
        err(scope, 'model3d.viewLabelsEn 混入中文字符');
      }
    }
  }

  for (const author of STANDARD_AUTHORS) {
    const scope = `i18n:author:${author.name}`;
    const seen = new Set();
    for (const id of author.sceneIds || []) {
      if (seen.has(id)) err(scope, `存在重复 sceneId：${id}`);
      seen.add(id);
      if (!byId.has(id)) err(scope, `引用了未知景点 id：${id}`);
      else if (!byId.get(id).model3d) err(scope, `引用了无三维模型的景点：${id}`);
    }
  }
}

async function validateModelHotspots(scenes) {
  const hotspots = await readJson('src/data/modelHotspots.json');
  if (!hotspots || typeof hotspots !== 'object' || Array.isArray(hotspots)) {
    err('modelHotspots.json', '须为以景点 id 为键的对象');
    return;
  }
  const byId = new Map(scenes.map((s) => [s.id, s]));
  for (const s of scenes) {
    if (s.model3d && !hotspots[s.id]) {
      warn(s.id, '已配置 model3d 但尚无 modelHotspots.json 三维构件热点');
    }
  }
  for (const [id, list] of Object.entries(hotspots)) {
    const s = byId.get(id);
    if (!s) {
      err('modelHotspots.json', `存在未知景点 id：${id}`);
      continue;
    }
    if (!s.model3d) {
      err('modelHotspots.json', `${id} 未配置 model3d，不应设置三维构件热点`);
    }
    if (!Array.isArray(list) || list.length === 0) {
      err('modelHotspots.json', `${id} 须为非空热点数组`);
      continue;
    }
    for (let i = 0; i < list.length; i++) {
      const h = list[i];
      const itemScope = `modelHotspots:${id}[${i}]`;
      if (!Array.isArray(h?.pos) || h.pos.length !== 3 || !h.pos.every((n) => typeof n === 'number' && Number.isFinite(n))) {
        err(itemScope, 'pos 须为 3 元数字数组');
      }
      if (!Array.isArray(h?.norm) || h.norm.length !== 3 || !h.norm.every((n) => typeof n === 'number' && Number.isFinite(n))) {
        err(itemScope, 'norm 须为 3 元数字数组');
      }
      for (const f of ['label', 'labelEn', 'note', 'noteEn']) {
        if (!isNonEmptyStr(h?.[f])) err(itemScope, `缺少必填字符串字段 ${f}`);
      }
    }
  }
}

async function validateSceneEvidence(scenes) {
  const evidence = await readJson('src/data/sceneEvidence.json');
  if (!evidence || typeof evidence !== 'object' || Array.isArray(evidence)) {
    err('sceneEvidence.json', '须为以景点 id 为键的对象');
    return 0;
  }
  const byId = new Map(scenes.map((s) => [s.id, s]));
  for (const s of scenes) {
    if (s.status === 'done' && !evidence[s.id]) {
      err('sceneEvidence.json', `已复原景点 ${s.id} 缺少考据条目`);
    }
  }
  for (const [id, entry] of Object.entries(evidence)) {
    const scope = `sceneEvidence:${id}`;
    const s = byId.get(id);
    if (!s) {
      err(scope, `存在未知景点 id：${id}`);
      continue;
    }
    if (s.status !== 'done') {
      err(scope, `${id} 当前状态为 ${s.status}，不应提前配置已复原详情考据`);
    }
    for (const arrField of ['confirmed', 'inferred', 'confirmedEn', 'inferredEn']) {
      if (!Array.isArray(entry?.[arrField]) || entry[arrField].length === 0 || !entry[arrField].every(isNonEmptyStr)) {
        err(scope, `${arrField} 须为非空字符串数组`);
      }
    }
    if (Array.isArray(entry?.confirmed) && Array.isArray(entry?.confirmedEn)) {
      if (entry.confirmed.length !== entry.confirmedEn.length) {
        err(scope, `confirmedEn 条目数（${entry.confirmedEn.length}）须与 confirmed（${entry.confirmed.length}）一致`);
      }
      if (entry.confirmedEn.some((t) => CJK_RE.test(t))) err(scope, 'confirmedEn 混入中文字符');
    }
    if (Array.isArray(entry?.inferred) && Array.isArray(entry?.inferredEn)) {
      if (entry.inferred.length !== entry.inferredEn.length) {
        err(scope, `inferredEn 条目数（${entry.inferredEn.length}）须与 inferred（${entry.inferred.length}）一致`);
      }
      if (entry.inferredEn.some((t) => CJK_RE.test(t))) err(scope, 'inferredEn 混入中文字符');
    }
    if (!Array.isArray(entry?.sources) || entry.sources.length === 0) {
      err(scope, 'sources 须为非空参考来源数组');
      continue;
    }
    for (let i = 0; i < entry.sources.length; i++) {
      const src = entry.sources[i];
      const srcScope = `${scope}.sources[${i}]`;
      if (!VALID_SOURCE_TYPES.has(src?.type)) {
        err(srcScope, `type 非法（${src?.type}），须为 ${[...VALID_SOURCE_TYPES].join('/')}`);
      }
      for (const f of ['title', 'titleEn', 'note', 'noteEn']) {
        if (!isNonEmptyStr(src?.[f])) err(srcScope, `缺少必填字符串字段 ${f}`);
      }
      for (const f of ['titleEn', 'noteEn']) {
        if (isNonEmptyStr(src?.[f]) && CJK_RE.test(src[f])) {
          err(srcScope, `${f} 混入中文字符：${src[f]}`);
        }
      }
      if (isNonEmptyStr(src?.institution)) {
        if (!isNonEmptyStr(src?.institutionEn)) {
          err(srcScope, '配置了 institution 时必须提供非空 institutionEn');
        } else if (CJK_RE.test(src.institutionEn)) {
          err(srcScope, `institutionEn 混入中文字符：${src.institutionEn}`);
        }
      }
      if (src?.quote !== undefined || src?.quoteEn !== undefined) {
        if (!isNonEmptyStr(src?.quote) || !isNonEmptyStr(src?.quoteEn)) {
          err(srcScope, 'quote 与 quoteEn 须成对提供且均不可为空');
        } else if (CJK_RE.test(src.quoteEn)) {
          err(srcScope, `quoteEn 混入中文字符：${src.quoteEn}`);
        }
      }
      if (src?.citation !== undefined || src?.citationEn !== undefined) {
        if (!isNonEmptyStr(src?.citation) || !isNonEmptyStr(src?.citationEn)) {
          err(srcScope, 'citation 与 citationEn 须成对提供且均不可为空');
        } else if (CJK_RE.test(src.citationEn)) {
          err(srcScope, `citationEn 混入中文字符：${src.citationEn}`);
        }
      }
      if (src?.url !== undefined && (!isNonEmptyStr(src.url) || !/^https?:\/\//.test(src.url))) {
        err(srcScope, `url 须为有效的 http/https 链接：${src?.url}`);
      }
      if (src?.image !== undefined) {
        if (!isNonEmptyStr(src.image)) {
          err(srcScope, 'image 若配置则不可为空');
        } else if (src.image.startsWith('/')) {
          const imgPath = await resolvePublicAsset(src.image, srcScope, 'image');
          if (imgPath) {
            const dim = await readImageDimensions(imgPath);
            if (!dim) {
              err(srcScope, `image 无法解析为有效 WebP/PNG：${src.image}`);
            }
          }
        } else if (!/^https?:\/\//.test(src.image)) {
          err(srcScope, `image 须为站内路径（以 / 开头）或 http/https 链接：${src.image}`);
        }
      }
    }
  }
  return Object.keys(evidence).length;
}

async function validateOrphanAssets(referenced) {
  const allowRel = ['images/3d/sky.jpg'];
  const allowReal = new Set();
  for (const rel of allowRel) {
    try {
      allowReal.add(await fs.realpath(path.join(PUBLIC_DIR, rel)));
    } catch {
      // ignore if absent
    }
  }

  for (const relDir of ['models', 'images/restorations', 'images/thumbs', 'images/3d', 'images/sources']) {
    const dirPath = path.join(PUBLIC_DIR, relDir);
    let entries;
    try {
      entries = await fs.readdir(dirPath, { withFileTypes: true });
    } catch {
      continue;
    }
    for (const ent of entries) {
      if (!ent.isFile() || ent.name.startsWith('.')) continue;
      const full = path.join(dirPath, ent.name);
      const real = await fs.realpath(full);
      if (!referenced.has(real) && !allowReal.has(real)) {
        err('orphan-asset', `未被数据引用的孤立资源文件：public/${relDir}/${ent.name}`);
      }
    }
  }
}

async function validate3dScripts() {
  const dir = path.join(ROOT, 'scripts/3d');
  let entries;
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return;
  }
  for (const ent of entries) {
    if (!ent.isFile() || !ent.name.endsWith('.py')) continue;
    const fp = path.join(dir, ent.name);
    const content = await fs.readFile(fp, 'utf8');
    for (const token of LOCAL_PATH_PATTERNS) {
      if (content.includes(token)) {
        err(`scripts/3d/${ent.name}`, `包含本机绝对路径片段 "${token}"，请改用相对脚本目录路径`);
      }
    }
  }
}


function validateSceneGeometry(scenes) {
  const inPark = (x, z) => GARDEN_POLYS.some((poly) => pointInPoly(x, z, poly));
  const inWater = (x, z) => LAKES.some((l) => pointInPoly(x, z, l.pts)) || CANALS.some((c) => pointInPoly(x, z, c));
  const onIsland = (x, z) => ISLANDS.some((i) => pointInPoly(x, z, i.pts));
  for (const s of scenes) {
    if (!Number.isFinite(s?.x) || !Number.isFinite(s?.y)) continue;
    const { x, z } = mapXZ(s.x, s.y);
    if (!inPark(x, z)) {
      err(s.id, `坐标 (${s.x}, ${s.y}) → 世界 (${x.toFixed(1)}, ${z.toFixed(1)}) 落在三园边界之外`);
    } else if (inWater(x, z) && !onIsland(x, z)) {
      err(s.id, `坐标落在水面内（应在陆地或岛上）：世界 (${x.toFixed(1)}, ${z.toFixed(1)})`);
    }
  }
}

async function main() {
  const { scenes, doneCount } = await validateScenes();
  validateSceneGeometry(scenes);
  await validateContributors(doneCount);
  validateI18nParity(scenes);
  await validateModelHotspots(scenes);
  const evidenceCount = await validateSceneEvidence(scenes);
  await validateOrphanAssets(referencedPublicAssets);
  await validate3dScripts();

  const model3dCount = scenes.filter((s) => s.model3d).length;

  if (warnings.length > 0) {
    console.warn(`\n[validate] 提示 (${warnings.length}):`);
    for (const w of warnings) console.warn(`  ⚠ ${w}`);
  }

  await writeStepSummary({ scenes, doneCount, model3dCount, evidenceCount });

  if (errors.length > 0) {
    console.error(`\n[validate] 校验失败，共发现 ${errors.length} 处错误：`);
    for (const e of errors) console.error(`  ✗ ${e}`);
    process.exit(1);
  }

  console.log(
    `[validate] 全部通过：${scenes.length} 景（已复原 ${doneCount} 景 / 三维模型 ${model3dCount} 景），0 错误，${warnings.length} 条提示。`,
  );
}

function escapeMdInline(text) {
  return String(text)
    .replace(/\r?\n/g, ' ')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

async function readModelHotspotsStats() {
  try {
    const hotspots = await readJson('src/data/modelHotspots.json');
    if (!hotspots || typeof hotspots !== 'object' || Array.isArray(hotspots)) {
      return null;
    }
    let sceneCount = 0;
    let pointCount = 0;
    for (const val of Object.values(hotspots)) {
      if (Array.isArray(val)) {
        sceneCount++;
        pointCount += val.length;
      }
    }
    return sceneCount > 0 ? { sceneCount, pointCount } : null;
  } catch {
    return null;
  }
}

async function writeStepSummary({ scenes, doneCount, model3dCount, evidenceCount = 0 }) {
  const summaryPath = process.env.GITHUB_STEP_SUMMARY?.trim();
  if (!summaryPath) return;

  const total = scenes.length;
  const pct = total > 0 ? Math.round((doneCount / total) * 100) : 0;

  const gardenSummary = ['圆明园', '长春园', '绮春园']
    .map((g) => {
      const inGarden = scenes.filter((s) => s.garden === g);
      const gDone = inGarden.filter((s) => s.status === 'done').length;
      return `${g} ${gDone}/${inGarden.length}`;
    })
    .join(' · ');

  const doneScenes = scenes.filter((s) => s.status === 'done');
  const tierA = doneScenes.filter((s) => s.tier === 'A').length;
  const tierB = doneScenes.filter((s) => s.tier === 'B').length;
  const tierUnset = doneScenes.filter((s) => !s.tier).length;
  const tierSummary =
    `A 级 ${tierA} 景 · B 级 ${tierB} 景` + (tierUnset > 0 ? ` · 未分级 ${tierUnset} 景` : '');

  const hotspotStats = await readModelHotspotsStats();

  const lines = [
    errors.length === 0
      ? '### ✅ 圆明园数字复原计划 · 数据与资源校验通过'
      : `### ❌ 圆明园数字复原计划 · 数据与资源校验未通过（${errors.length} 处错误）`,
    '',
    '| 指标 | 统计 |',
    '| --- | --- |',
    `| 复原进度 | **${doneCount} / ${total}** 景（${pct}%） |`,
    `| 三园分布 | ${gardenSummary} |`,
    `| 三维模型 | ${model3dCount} 景 |`,
    `| 考据分级 | ${tierSummary} |`,
  ];

  if (hotspotStats) {
    lines.push(`| 三维构件热点 | ${hotspotStats.sceneCount} 景 · ${hotspotStats.pointCount} 处 |`);
  }
  lines.push(`| 考据详情证据 | ${evidenceCount} 景 |`);
  lines.push(`| 校验结果 | 错误 **${errors.length}** · 提示 **${warnings.length}** |`);

  if (errors.length > 0) {
    lines.push('', `#### ❌ 需修复的错误（${errors.length}）`, '');
    for (const e of errors) lines.push(`- ${escapeMdInline(e)}`);
  }

  if (warnings.length > 0) {
    lines.push(
      '',
      '<details>',
      `<summary>⚠️ 校验提示（${warnings.length} 条，不影响通过）</summary>`,
      '',
    );
    for (const w of warnings) lines.push(`- ${escapeMdInline(w)}`);
    lines.push('', '</details>');
  }

  try {
    await fs.appendFile(summaryPath, lines.join('\n') + '\n\n', 'utf8');
  } catch (e) {
    console.warn(`[validate] 写入 GITHUB_STEP_SUMMARY 失败：${e.message}`);
  }
}

main().catch(async (e) => {
  console.error('[validate] 执行异常：', e);
  const summaryPath = process.env.GITHUB_STEP_SUMMARY?.trim();
  if (summaryPath) {
    const lines = [
      '### ❌ 圆明园数字复原计划 · 数据与资源校验执行异常',
      '',
      `- ${escapeMdInline(e?.message || e)}`,
    ];
    try {
      await fs.appendFile(summaryPath, lines.join('\n') + '\n\n', 'utf8');
    } catch {
      // 忽略摘要写入失败，保留原始异常退出码
    }
  }
  process.exit(1);
});
