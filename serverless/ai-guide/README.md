# 问小园 · AI 导览 Worker（方案 B）

Cloudflare Worker 代理，用于网页版「问小园」：
- 隐藏模型 API Key（只放 Worker Secret，不进前端仓库）；
- 从站内 `public/ai-digest.json` 检索相关景点并拼进上下文，只回答站内资料；
- 按 IP 限流（默认 10 分钟 12 次；配置 KV 绑定 `RATE` 可跨实例持久化）；
- 仅允许 `ALLOWED_ORIGINS`（站点域与本地开发）跨域调用。

## 一次性部署

```bash
cd serverless/ai-guide
npx wrangler login                      # 浏览器登录 Cloudflare（本人操作）
npx wrangler deploy                     # 得到 https://ymy-ai-guide.<subdomain>.workers.dev
npx wrangler secret put AI_API_KEY      # 粘贴模型 Key（阿里云百炼 Token Plan 的 sk-sp Key 或兼容 OpenAI 的 Key）
# 可选：
npx wrangler secret put AI_BASE_URL     # 默认 https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1
npx wrangler secret put AI_MODEL        # 默认 qwen3.6-flash
```

部署后把 Worker 地址写进仓库根的 `public/ai-config.json`：

```json
{ "apiBase": "https://ymy-ai-guide.<subdomain>.workers.dev" }
```

提交后 `/ask/` 与 `/en/ask/` 会自动使用统一服务；未配置或服务不可用时，页面还支持访客填写自己的 DeepSeek API Key（只存浏览器 localStorage，直连 api.deepseek.com）。

## 本地测试

```bash
npx wrangler dev --local               # 默认 http://localhost:8787
curl -s http://localhost:8787/api/health
```

更新景点数据后重新生成摘要：`node scripts/ai/build-digest.mjs`（生成 `public/ai-digest.json`）。
