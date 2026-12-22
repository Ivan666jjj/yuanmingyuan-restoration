/* global __CDN_REF__, __CDN_VER__ */
const CDN_REF = typeof __CDN_REF__ === 'string' && __CDN_REF__ ? __CDN_REF__ : 'main';
export const CDN_IMG_VERSION = typeof __CDN_VER__ === 'string' && __CDN_VER__ ? __CDN_VER__ : '20261222';
export const CDN_BASE = `https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@${CDN_REF}/public`;

export function cdnUrl(p) {
  const clean = p.startsWith('/') ? p : '/' + p;
  // On upstream main deployments CDN_REF is an immutable 40-char commit SHA (no ?v= needed).
  if (CDN_REF !== 'main') {
    return CDN_BASE + clean;
  }
  const needsVer =
    clean.startsWith('/images/') || clean.startsWith('/models/') || clean.startsWith('/models-lod/');
  return CDN_BASE + clean + (needsVer ? `?v=${CDN_IMG_VERSION}` : '');
}

export function imgFallback(localUrl) {
  return `this.onerror=null;this.removeAttribute('srcset');this.src='${localUrl}'`;
}

export function safeJson(value) {
  return JSON.stringify(value).replace(/</g, '\\u003c');
}
