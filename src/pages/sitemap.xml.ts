import type { APIRoute } from 'astro';
import scenes from '../data/scenes.json';

const SITE = 'https://ymy-restoration.pages.dev';
const LASTMOD = new Date().toISOString().slice(0, 10);
const pairs: [string, string][] = [
  ['/', '/en/'],
  ['/gallery/', '/en/gallery/'],
  ['/3d/', '/en/3d/'],
  ['/method/', '/en/method/'],
  ['/contribute/', '/en/contribute/'],
  ['/app/', '/en/app/'],
  ['/visit/', '/en/visit/'],
  ['/start/', '/en/start/'],
  ['/routes/', '/en/routes/'],
  ['/learn/', '/en/learn/'],
  ['/about/', '/en/about/'],
  ['/cite/', '/en/cite/'],
  ['/data/', '/en/data/'],
  ['/accessibility/', '/en/accessibility/'],
];
const done = scenes.scenes.filter((s) => s.status === 'done');
for (const s of done) pairs.push([`/gallery/${s.id}/`, `/en/gallery/${s.id}/`]);

export const GET: APIRoute = () => {
  const urlTags = pairs
    .flatMap(([zh, en]) =>
      [zh, en].map((p) => {
        const alts = `    <xhtml:link rel="alternate" hreflang="zh-CN" href="${SITE}${zh}"/>\n    <xhtml:link rel="alternate" hreflang="en" href="${SITE}${en}"/>\n    <xhtml:link rel="alternate" hreflang="x-default" href="${SITE}${zh}"/>\n`;
        return `  <url>\n    <loc>${SITE}${p}</loc>\n    <lastmod>${LASTMOD}</lastmod>\n${alts}  </url>`;
      }),
    )
    .join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urlTags}\n</urlset>\n`;
  return new Response(xml, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
};
