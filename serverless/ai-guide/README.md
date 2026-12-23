# 问小园 · AI 导览 Worker（方案 B）

Cloudflare Worker 代理，用于网页版「问小园」：
- 隐藏模型 API Key（只放 Worker Secret，不进前端仓库）；
- 从站内 `public/ai-digest.json` 检索相关景点并拼进上下文，只回答站内资料；
- 按 IP 限流（默认 10 分钟 12 次；配置 KV 绑定 `RATE` 可跨实例持久化）；
- 仅允许 `ALLOWED_ORIGINS`（站点域与本地开发）跨域调用。

## 一次性部署

> 当前线上实际使用的入口是 **Cloudflare Pages**：`https://ymy-ai-guide.pages.dev`（`workers.dev` 在国内网络常被墙）。`wrangler.toml` 的 workers 部署保留作备用。

### Cloudflare Pages（推荐，当前线上）

```bash
cd serverless/ai-guide
npx wrangler login                                   # 浏览器登录 Cloudflare（本人操作）
npx wrangler pages project create ymy-ai-guide --production-branch=main
npx wrangler pages deploy pages --project-name=ymy-ai-guide --branch=main
printf "%s" "$AI_KEY" | npx wrangler pages secret put AI_API_KEY --project-name=ymy-ai-guide
npx wrangler pages deploy pages --project-name=ymy-ai-guide --branch=main   # 新增/修改 secret 后再部署一次才生效
```

### Cloudflare Workers（备用）

```bash
cd serverless/ai-guide
npx wrangler deploy                     # https://ymy-ai-guide.<subdomain>.workers.dev
npx wrangler secret put AI_API_KEY
```

部署后把地址写进仓库根的 `public/ai-config.json`：

```json
{ "apiBase": "https://ymy-ai-guide.pages.dev" }
```

提交后 `/ask/` 与 `/en/ask/` 会自动使用统一服务；未配置或服务不可用时，页面还支持访客填写自己的 DeepSeek API Key（只存浏览器 localStorage，直连 api.deepseek.com）。
`serverless/ai-guide/pages/_worker.js` 是 Pages 用的同一份 Worker 代码副本。

## 本地测试

```bash
npx wrangler dev --local               # 默认 http://localhost:8787
curl -s http://localhost:8787/api/health
```

更新景点数据后重新生成摘要：`node scripts/ai/build-digest.mjs`（生成 `public/ai-digest.json`）。
