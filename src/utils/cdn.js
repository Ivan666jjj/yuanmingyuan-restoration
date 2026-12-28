/* global __CDN_REF__, __CDN_VER__, __LOCAL_ASSETS__, __ASSET_VER__ */
const CDN_REF = typeof __CDN_REF__ === 'string' && __CDN_REF__ ? __CDN_REF__ : 'main';
export const CDN_IMG_VERSION = typeof __CDN_VER__ === 'string' && __CDN_VER__ ? __CDN_VER__ : '20261222';
export const CDN_BASE = `https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@${CDN_REF}/public`;
const LOCAL_ASSETS = new Set(
  typeof __LOCAL_ASSETS__ !== 'undefined' && Array.isArray(__LOCAL_ASSETS__) ? __LOCAL_ASSETS__ : [],
);

// 构建时按文件内容生成的内容哈希（见 astro.config.mjs）：改图即换 ?v=，绕开 7 天强缓存。
const ASSET_VER = typeof __ASSET_VER__ === 'object' && __ASSET_VER__ ? __ASSET_VER__ : {};

export function cdnUrl(p) {
  const clean = p.startsWith('/') ? p : '/' + p;
  const ver = ASSET_VER[clean];
  const vq = ver ? `?v=${ver}` : '';
  if (LOCAL_ASSETS.has(clean)) {
    return clean + vq;
  }
  // On upstream main deployments CDN_REF is an immutable 40-char commit SHA (no ?v= needed).
  if (CDN_REF !== 'main') {
    return CDN_BASE + clean + vq;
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
