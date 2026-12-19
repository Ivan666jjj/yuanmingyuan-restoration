export const CDN_BASE = 'https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@main/public';
export const CDN_IMG_VERSION = '20261219';
export const MODEL_SHA = 'e6897db626e2bc8724fe46aed4eb885bb1976572';
export const CDN_MODELS_BASE = `https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@${MODEL_SHA}/public`;

export function cdnUrl(p) {
  const clean = p.startsWith('/') ? p : '/' + p;
  if (clean.startsWith('/models/') || clean.startsWith('/models-lod/')) {
    return CDN_BASE + clean + `?v=${CDN_IMG_VERSION}`;
  }
  return CDN_BASE + clean + (clean.startsWith('/images/') ? `?v=${CDN_IMG_VERSION}` : '');
}

export function imgFallback(localUrl) {
  return `this.onerror=null;this.removeAttribute('srcset');this.src='${localUrl}'`;
}

export function safeJson(value) {
  return JSON.stringify(value).replace(/</g, '\\u003c');
}
