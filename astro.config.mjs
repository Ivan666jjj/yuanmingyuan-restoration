import { defineConfig } from 'astro/config';
import { execSync } from 'node:child_process';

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

export default defineConfig({
  site: 'https://Ivan666jjj.github.io',
  base: '/yuanmingyuan-restoration',
  output: 'static',
  build: { assets: 'assets', inlineStylesheets: 'always' },
  vite: {
    define: {
      __CDN_REF__: JSON.stringify(cdnRef),
      __CDN_VER__: JSON.stringify(cdnVer),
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
