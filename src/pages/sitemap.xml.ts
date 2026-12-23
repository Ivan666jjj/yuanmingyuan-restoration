import type { APIRoute } from 'astro';
import scenes from '../data/scenes.json';

const SITE = 'https://Ivan666jjj.github.io';
const BASE = '/yuanmingyuan-restoration';

export const GET: APIRoute = () => {
  const done = scenes.scenes.filter((s) => s.status === 'done');
  const paths = [
    '/', '/gallery/', '/108/', '/3d/', '/method/', '/contribute/', '/app/', '/ask/',
    '/en/', '/en/gallery/', '/en/108/', '/en/3d/', '/en/method/', '/en/contribute/', '/en/app/', '/en/ask/',
    ...done.map((s) => `/gallery/${s.id}/`),
    ...done.map((s) => `/en/gallery/${s.id}/`),
  ];
  const urls = paths
    .map((p) => `  <url><loc>${SITE}${BASE}${p}</loc></url>`)
    .join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;
  return new Response(xml, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8' },
  });
};
