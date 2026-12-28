import { defineConfig } from 'astro/config';
import { execSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

let localShortSha = 'dev';
try {
  localShortSha = execSync('git rev-parse --short=10 HEAD', { encoding: 'utf8' }).trim() || 'dev';
} catch {
  localShortSha = new Date().toISOString().slice(0, 10).replace(/-/g, '');
}

const ghSha = process.env.GITHUB_SHA || '';
const isUpstreamMainDeploy =
  process.env.GITHUB_ACTIONS === 'true' &&
  process.env.GITHUB_REPOSITORY === 'Ivan666jjj/yuanmingyuan-restoration' &&
  process.env.GITHUB_REF_NAME === 'main' &&
  /^[0-9a-f]{40}$/i.test(ghSha);

const cdnRef = isUpstreamMainDeploy ? ghSha : 'main';
const cdnVer = isUpstreamMainDeploy ? ghSha.slice(0, 10) : localShortSha;

const deployTarget = process.env.DEPLOY_TARGET || '';
const isCloudflare = deployTarget === 'cloudflare';

// Assets present locally under public/ are served same-origin on Cloudflare Pages; others stay on jsDelivr.
const scanLocalAssets = (dir, prefix) => {
  try {
    return fs
      .readdirSync(path.join(process.cwd(), 'public', dir))
      .filter((f) => !f.startsWith('.'))
      .map((f) => `/${prefix}/${f}`);
  } catch {
    return [];
  }
};
const localAssets = [
  ...scanLocalAssets('models', 'models'),
  ...scanLocalAssets('models-web', 'models-web'),
  ...scanLocalAssets('models-lod', 'models-lod'),
  ...scanLocalAssets('images/restorations', 'images/restorations'),
  ...scanLocalAssets('images/thumbs', 'images/thumbs'),
  ...scanLocalAssets('images/3d', 'images/3d'),
];

// 2026-12-28 图片缓存加固：Cloudflare Pages 静态资源默认 Cache-Control: max-age=604800（7 天），
// 图片 url 不带版本号时，改图后旧访客 7 天内仍看到旧图（“图册没更新 / 还是旧绘本”）。
// 构建时给 public/images、og 下每个文件算内容哈希，cdnUrl() 统一追加 ?v=<hash>，改图即换 URL。
const assetVer = {};
for (const dir of ['images/thumbs', 'images/restorations', 'images/hero', 'images/3d', 'images/silk', 'images/sources', 'images/maps', 'og']) {
  const abs = path.join(process.cwd(), 'public', dir);
  try {
    for (const f of fs.readdirSync(abs)) {
      if (f.startsWith('.')) continue;
      const h = crypto.createHash('md5').update(fs.readFileSync(path.join(abs, f))).digest('hex').slice(0, 8);
      assetVer[`/${dir}/${f}`] = h;
    }
  } catch {}
}

export default defineConfig({
  site: isCloudflare ? 'https://ymy-restoration.pages.dev' : 'https://Ivan666jjj.github.io',
  base: isCloudflare ? '/' : '/yuanmingyuan-restoration',
  output: 'static',
  build: { assets: 'assets', inlineStylesheets: 'always' },
  vite: {
    define: {
      __CDN_REF__: JSON.stringify(cdnRef),
      __CDN_VER__: JSON.stringify(cdnVer),
      __LOCAL_ASSETS__: JSON.stringify(isCloudflare ? localAssets : []),
      __ASSET_VER__: JSON.stringify(assetVer),
    },
    build: {
      chunkSizeWarningLimit: 650,
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              {
                name: 'three-vendor',
                test: /[\\/]node_modules[\\/]three[\\/]/,
              },
            ],
          },
        },
      },
    },
  },
});
