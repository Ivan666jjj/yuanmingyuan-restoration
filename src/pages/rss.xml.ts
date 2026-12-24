import type { APIRoute } from 'astro';
import scenes from '../data/scenes.json';

const SITE = 'https://ymy-restoration.pages.dev';
export const GET: APIRoute = () => {
  const done = scenes.scenes.filter((s) => s.status === 'done').slice(0, 30);
  const now = new Date().toUTCString();
  const items = done.map((s) => `    <item>\n      <title>${s.name} · ${s.en}</title>\n      <link>${SITE}/gallery/${s.id}/</link>\n      <guid>${SITE}/gallery/${s.id}/</guid>\n      <description>${(s.ref || '').replace(/[<&]/g, '')}</description>\n    </item>`).join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n  <channel>\n    <title>圆明园数字复原计划 · 更新</title>\n    <link>${SITE}/</link>\n    <description>逐景复原 1860 年前的圆明园，公开方法与出处。</description>\n    <language>zh-CN</language>\n    <lastBuildDate>${now}</lastBuildDate>\n${items}\n  </channel>\n</rss>\n`;
  return new Response(xml, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
};
