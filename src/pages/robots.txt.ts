import type { APIRoute } from 'astro';

export const GET: APIRoute = () => {
  const site = (import.meta.env.SITE || 'https://Ivan666jjj.github.io').replace(/\/$/, '');
  const base = (import.meta.env.BASE_URL || '/yuanmingyuan-restoration').replace(/\/$/, '');
  const body = `User-agent: *\nAllow: /\n\nSitemap: ${site}${base}/sitemap.xml\n`;
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
