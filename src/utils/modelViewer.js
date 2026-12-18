export const MODEL_VIEWER_CDNS = [
  'https://testingcf.jsdelivr.net/npm/@google/model-viewer@4.1.0/dist/model-viewer.min.js',
  'https://gcore.jsdelivr.net/npm/@google/model-viewer@4.1.0/dist/model-viewer.min.js',
  'https://fastly.jsdelivr.net/npm/@google/model-viewer@4.1.0/dist/model-viewer.min.js',
  'https://unpkg.com/@google/model-viewer@4.1.0/dist/model-viewer.min.js',
];

let mvReady = null;

function loadScriptFrom(url, timeoutMs) {
  return new Promise((resolve, reject) => {
    const el = document.createElement('script');
    el.type = 'module';
    el.src = url;
    let settled = false;
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      el.remove();
      reject(new Error(`timeout: ${url}`));
    }, timeoutMs);
    el.onload = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve();
    };
    el.onerror = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      el.remove();
      reject(new Error(`error: ${url}`));
    };
    document.head.appendChild(el);
  });
}

/**
 * Load @google/model-viewer from a list of fallback CDNs sequentially.
 * Resets cached promise on complete failure so subsequent user retries can re-attempt.
 */
export function loadModelViewer({ timeoutMs = 10000 } = {}) {
  if (customElements.get('model-viewer')) return Promise.resolve();
  if (mvReady) return mvReady;
  mvReady = (async () => {
    let lastErr = new Error('model-viewer CDN unavailable');
    for (const url of MODEL_VIEWER_CDNS) {
      try {
        await loadScriptFrom(url, timeoutMs);
        return;
      } catch (err) {
        lastErr = err;
      }
    }
    throw lastErr;
  })().catch((err) => {
    mvReady = null;
    throw err;
  });
  return mvReady;
}
