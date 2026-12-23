// Build a compact, public data digest used by the "Ask Xiaoyuan" guide.
// Run: node scripts/ai/build-digest.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const scenesData = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/data/scenes.json'), 'utf8'));
const evidence = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/data/sceneEvidence.json'), 'utf8'));
const scenes108 = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/data/scenes108.json'), 'utf8'));

const clip = (s, n) => {
  if (!s) return '';
  const t = String(s).replace(/\s+/g, ' ').trim();
  return t.length > n ? t.slice(0, n) + '…' : t;
};
const all = scenesData.scenes;
const byId = Object.fromEntries(all.map((s) => [s.id, s]));
const regIds = scenes108.groups.flatMap((g) => g.scenes.map((x) => x.sceneId)).filter((id) => byId[id]);
const regDone = regIds.filter((id) => byId[id].status === 'done').length;
const done = all.filter((s) => s.status === 'done').length;
const open = all.filter((s) => s.status === 'open').length;
const supplements = all.filter((s) => s.status === 'done' && s.supplement).length;

const digest = {
  generatedAt: new Date().toISOString().slice(0, 10),
  stats: {
    total: all.length,
    done,
    open,
    registerDone: regDone,
    registerTotal: regIds.length,
    supplements,
    with3d: all.filter((s) => s.model3d).length,
    gardens: scenes108.groups.map((g) => {
      const ids = g.scenes.map((x) => x.sceneId).filter((id) => byId[id]);
      return { garden: g.garden, done: ids.filter((id) => byId[id].status === 'done').length, total: g.count };
    }),
    openNames: all.filter((s) => s.status === 'open').map((s) => s.name),
    openByGarden: scenes108.groups.map((g) => ({
      garden: g.garden,
      names: g.scenes.map((x) => x.sceneId).map((id) => byId[id]).filter((s) => s && s.status === 'open').map((s) => s.name),
    })),
  },
  scenes: all.map((s) => {
    const ev = evidence[s.id] || {};
    const srcs = (ev.sources || []).map((x) => x.title).filter(Boolean).slice(0, 3);
    return {
      id: s.id,
      name: s.name,
      en: s.en,
      garden: s.garden,
      category: s.category,
      status: s.status,
      tier: s.tier || '',
      supplement: Boolean(s.supplement),
      ref: clip(s.ref, 60),
      model: clip(s.model, 70),
      annotation: clip(s.annotation || '', 200),
      confirmed: (ev.confirmed || []).slice(0, 2).map((x) => clip(x, 140)),
      inferred: (ev.inferred || []).slice(0, 1).map((x) => clip(x, 110)),
      sources: srcs.map((x) => clip(x, 60)),
      has3d: Boolean(s.model3d),
    };
  }),
};
const out = path.join(ROOT, 'public/ai-digest.json');
fs.writeFileSync(out, JSON.stringify(digest));
console.log('wrote', out, (fs.statSync(out).size / 1024).toFixed(1) + ' KB', `done=${done} open=${open} reg=${regDone}/${regIds.length}`);
