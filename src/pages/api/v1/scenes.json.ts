import type { APIRoute } from 'astro';
import scenes from '../../../data/scenes.json';

export const GET: APIRoute = () => {
  const list = scenes.scenes;
  const done = list.filter((s) => s.status === 'done');
  const open = list.filter((s) => s.status === 'open');
  const payload = {
    api: 'v1',
    updated: new Date().toISOString().slice(0, 10),
    license: { images: 'CC BY-SA 4.0', code: 'MIT' },
    disclaimer: 'AI 考据级复原示意，非考古测绘，不作为考古或修复依据。',
    stats: { total: list.length, done: done.length, open: open.length, with3d: done.filter((s) => s.model3d).length },
    scenes: list.map((s) => ({
      id: s.id, name: s.name, en: s.en, garden: s.garden, category: s.category,
      status: s.status, tier: s.tier || null, x: s.x, y: s.y, ref: s.ref,
      url: `https://ymy-restoration.pages.dev/gallery/${s.id}/`,
      image: s.status === 'done' ? `https://ymy-restoration.pages.dev${s.image}` : null,
      glb: s.model3d?.glb ? `https://ymy-restoration.pages.dev${s.model3d.glb}` : null,
    })),
  };
  return new Response(JSON.stringify(payload, null, 2), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
};
