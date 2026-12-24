import type { APIRoute } from 'astro';
import scenesData from '../../../../data/scenes.json';
import evidence from '../../../../data/sceneEvidence.json';
import hotspots from '../../../../data/modelHotspots.json';

export function getStaticPaths() {
  return scenesData.scenes.map((s) => ({ params: { id: s.id } }));
}

export const GET: APIRoute = ({ params }) => {
  const scene = scenesData.scenes.find((s) => s.id === params.id);
  if (!scene) return new Response(JSON.stringify({ error: 'not_found' }), { status: 404, headers: { 'Content-Type': 'application/json' } });
  const payload = {
    api: 'v1',
    license: { images: 'CC BY-SA 4.0', code: 'MIT' },
    disclaimer: 'AI 考据级复原示意，非考古测绘，不作为考古或修复依据。',
    scene: { ...scene, url: `https://ymy-restoration.pages.dev/gallery/${scene.id}/`, image: scene.status === 'done' ? `https://ymy-restoration.pages.dev${scene.image}` : null, glb: scene.model3d?.glb ? `https://ymy-restoration.pages.dev${scene.model3d.glb}` : null },
    evidence: evidence[scene.id] || null,
    hotspots: hotspots[scene.id] || [],
  };
  return new Response(JSON.stringify(payload, null, 2), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
};
