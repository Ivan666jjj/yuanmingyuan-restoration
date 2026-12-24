import { defineConfig } from 'astro/config';
import { execSync } from 'node:child_process';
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
