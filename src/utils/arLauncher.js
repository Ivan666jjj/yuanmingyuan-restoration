// Independent, on-demand mobile AR launcher (zero initial-load overhead, no @google/model-viewer CDN).
// - Android: launches native Google Scene Viewer via intent:// URL directly loading the GLB.
// - iOS / iPadOS Safari: dynamically imports Three.js GLTFLoader + USDZExporter only on click,
//   converts the GLB to a tabletop-scaled USDZ blob, and opens Quick Look via <a rel="ar">.
// - Desktop / unsupported: returns a clear status message without loading any 3D assets.

const TRANSPARENT_GIF = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
const MAX_USDZ_CACHE = 3;
const usdzCache = new Map();

export function detectArMode() {
  if (typeof document !== 'undefined') {
    const a = document.createElement('a');
    if (a.relList && typeof a.relList.supports === 'function' && a.relList.supports('ar')) {
      return 'ios-quicklook';
    }
  }
  if (typeof navigator !== 'undefined' && /Android/i.test(navigator.userAgent || '')) {
    return 'android-scene-viewer';
  }
  return 'unsupported';
}

export function buildSceneViewerIntentUrl({ glbUrl, fallbackUrl, title, pageUrl } = {}) {
  const fallbackPage = pageUrl || (typeof location !== 'undefined' ? location.href : 'https://ivan666jjj.github.io/yuanmingyuan-restoration/');
  const rawCandidate = glbUrl || fallbackUrl || '';
  const fileUrl = new URL(rawCandidate, fallbackPage).href;
  const label = title || 'Yuanmingyuan 3D';
  return (
    `intent://arvr.google.com/scene-viewer/1.0?file=${encodeURIComponent(fileUrl)}` +
    `&mode=ar_preferred&title=${encodeURIComponent(label)}` +
    `#Intent;scheme=https;package=com.google.ar.core;action=android.intent.action.VIEW;` +
    `S.browser_fallback_url=${encodeURIComponent(fallbackPage)};end;`
  );
}

export function createQuickLookAnchor(blobUrl, downloadName, labelText = '') {
  const a = document.createElement('a');
  a.setAttribute('rel', 'ar');
  a.setAttribute('href', blobUrl);
  if (downloadName) a.setAttribute('download', downloadName);
  const img = document.createElement('img');
  img.src = TRANSPARENT_GIF;
  img.alt = '';
  img.width = 1;
  img.height = 1;
  img.setAttribute('aria-hidden', 'true');
  a.appendChild(img);
  if (labelText) {
    const span = document.createElement('span');
    span.textContent = labelText;
    a.appendChild(span);
  }
  return a;
}

export async function exportGlbToUsdzBlob({ glbUrl, fallbackUrl }) {
  const [THREE, { GLTFLoader }, { USDZExporter }, { rescueLegacyMaterial }] = await Promise.all([
    import('three'),
    import('three/examples/jsm/loaders/GLTFLoader.js'),
    import('three/examples/jsm/exporters/USDZExporter.js'),
    import('./legacyMaterialRescue.js'),
  ]);

  const loader = new GLTFLoader();
  let gltf;
  try {
    gltf = await loader.loadAsync(glbUrl || fallbackUrl);
  } catch (err) {
    if (fallbackUrl && fallbackUrl !== glbUrl) {
      gltf = await loader.loadAsync(fallbackUrl);
    } else {
      throw err;
    }
  }

  const root = gltf.scene;
  root.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    if (Array.isArray(obj.material)) {
      obj.material.forEach((m) => rescueLegacyMaterial(m));
    } else {
      rescueLegacyMaterial(obj.material);
    }
  });

  // Normalize to tabletop AR scale (~0.8 m max dimension, centered on X/Z, resting on Y=0)
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  if (!box.isEmpty()) {
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);
    const maxDim = Math.max(size.x, size.y, size.z);
    if (maxDim > 0) {
      const s = 0.8 / maxDim;
      root.scale.multiplyScalar(s);
      root.position.set(
        root.position.x - center.x * s,
        root.position.y - box.min.y * s,
        root.position.z - center.z * s,
      );
      root.updateMatrixWorld(true);
    }
  }

  const exporter = new USDZExporter();
  const buffer = await exporter.parseAsync(root, {
    quickLookCompatible: true,
    maxTextureSize: 1024,
  });
  return new Blob([buffer], { type: 'model/vnd.usdz+zip' });
}

function setCachedUsdz(key, entry) {
  if (usdzCache.has(key)) {
    usdzCache.delete(key);
  }
  usdzCache.set(key, entry);
  while (usdzCache.size > MAX_USDZ_CACHE) {
    const oldestKey = usdzCache.keys().next().value;
    const oldest = usdzCache.get(oldestKey);
    usdzCache.delete(oldestKey);
    if (oldest?.blobUrl) {
      try { URL.revokeObjectURL(oldest.blobUrl); } catch {}
    }
  }
}

export async function launchAr({ glbUrl, fallbackUrl, title, id, en = false, onStatus } = {}) {
  const mode = detectArMode();

  if (mode === 'android-scene-viewer') {
    const url = buildSceneViewerIntentUrl({ glbUrl, fallbackUrl, title });
    const ev = new CustomEvent('ymy:ar-launch', {
      cancelable: true,
      detail: { mode: 'android-scene-viewer', url, id, title },
    });
    const proceed = window.dispatchEvent(ev);
    if (proceed) {
      const a = document.createElement('a');
      a.href = url;
      a.rel = 'noopener';
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    return { ok: true, mode: 'android-scene-viewer', url };
  }

  if (mode === 'ios-quicklook') {
    const cacheKey = glbUrl || fallbackUrl || id || 'model';
    const downloadName = `${(id || 'yuanmingyuan-3d').replace(/[^a-zA-Z0-9_-]/g, '-')}.usdz`;
    let entry = usdzCache.get(cacheKey);
    if (!entry) {
      onStatus?.({
        state: 'loading',
        message: en ? 'Preparing AR model (USDZ)…' : '正在准备手机 AR 模型…',
      });
      try {
        const blob = await exportGlbToUsdzBlob({ glbUrl, fallbackUrl });
        const blobUrl = URL.createObjectURL(blob);
        entry = { blobUrl, downloadName };
        setCachedUsdz(cacheKey, entry);
      } catch (error) {
        onStatus?.({
          state: 'error',
          message: en ? 'Failed to prepare AR model — please retry.' : 'AR 模型准备失败，请重试。',
        });
        return { ok: false, mode: 'ios-quicklook', error };
      }
    } else {
      // Refresh LRU position
      setCachedUsdz(cacheKey, entry);
    }

    const ev = new CustomEvent('ymy:ar-launch', {
      cancelable: true,
      detail: { mode: 'ios-quicklook', blobUrl: entry.blobUrl, downloadName: entry.downloadName, id, title },
    });
    const proceed = window.dispatchEvent(ev);
    if (proceed) {
      const a = createQuickLookAnchor(entry.blobUrl, entry.downloadName);
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    onStatus?.({
      state: 'ready',
      blobUrl: entry.blobUrl,
      downloadName: entry.downloadName,
      message: en
        ? 'AR model ready — tap to open Quick Look.'
        : 'AR 模型已就绪，若未自动弹出请点此打开。',
    });
    return { ok: true, mode: 'ios-quicklook', blobUrl: entry.blobUrl, downloadName: entry.downloadName };
  }

  onStatus?.({
    state: 'unsupported',
    message: en
      ? 'Open this page on iOS Safari or Android Chrome to place the model in AR.'
      : '手机 AR 需在 iOS Safari 或 Android Chrome 中打开体验。',
  });
  return { ok: false, mode: 'unsupported' };
}
