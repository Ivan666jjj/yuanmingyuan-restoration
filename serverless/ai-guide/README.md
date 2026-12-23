# 问小园 · AI 导览后端（Worker / Pages Functions）

Cloudflare Worker 代理，为站内右下角的「问小园」悬浮导览提供 AI 回答：
- 模型 API Key 只放服务端 Secret，不进前端仓库；
- 从站内 `public/ai-digest.json` 检索相关景点并拼上下文，支持当前页面景点（`sceneId`）；
- 关闭深度思考（`enable_thinking: false`）并流式返回（SSE），首字约 1–2 秒；
- 可选联网搜索（请求体 `web: true`，透传 `enable_search: true`），仍限制在圆明园话题内；
- 纯文本输出：提示词禁止 Markdown，前端再用 `plainify()` 清理并只用 `textContent` 渲染；
- 主题预检：与圆明园/本站无关的问题直接返回固定拒绝语，不调用模型；
- 安全：Origin 白名单、请求体 ≤16KB、问题 ≤300 字、历史 ≤4 条、按 IP 限流（默认 15 次/10 分钟；绑定 KV `RATE` 可跨实例持久化）、上游超时 28s、防提示词注入与越权规则。

## API

`GET /api/health` → `{ ok, model, stream, web }`

`POST /api/ask`（`Content-Type: application/json`，需允许的 `Origin`）

```json
{
  "question": "海晏堂有什么特点？",
  "lang": "zh",
  "sceneId": "haiyantang",
  "web": false,
  "stream": true,
  "history": [{ "role": "user", "content": "…" }, { "role": "assistant", "content": "…" }]
}
```

- `stream: true`（默认）返回 `text/event-stream`：`data: {"delta":"…"}` … `data: {"done":true}` / `data: [DONE]`。
- `stream: false` 返回 JSON：`{ answer, model, web, refused? }`。
- 错误码：`400` 参数错误、`403` 来源不允许、`413` 请求体过大、`429` 限流、`502/504` 上游异常、`503` 未配置 Key。

## 一次性部署

> 当前线上入口是 **Cloudflare Pages**：`https://ymy-ai-guide.pages.dev`（`workers.dev` 在国内网络常被墙）。`wrangler.toml` 的 Workers 部署保留作备用。

### Cloudflare Pages（推荐，当前线上）

```bash
cd serverless/ai-guide
npx wrangler login
npx wrangler pages project create ymy-ai-guide --production-branch=main
npx wrangler pages deploy pages --project-name=ymy-ai-guide --branch=main
printf "%s" "$AI_KEY" | npx wrangler pages secret put AI_API_KEY --project-name=ymy-ai-guide
npx wrangler pages deploy pages --project-name=ymy-ai-guide --branch=main   # 新增/修改 secret 后再部署一次才生效
```

### Cloudflare Workers（备用）

```bash
cd serverless/ai-guide
npx wrangler deploy
npx wrangler secret put AI_API_KEY
```

站点通过 `public/ai-config.json` 读取 `apiBase`。`serverless/ai-guide/pages/_worker.js` 与 `worker.js` 是同一份代码的两份副本，改完需同步。

## 环境变量 / Secret

| 名称 | 说明 |
| --- | --- |
| `AI_API_KEY` | 必填 Secret，模型服务 Key |
| `AI_MODEL` | 默认 `qwen3.6-flash` |
| `AI_BASE_URL` | 默认 Token Plan compatible-mode 地址 |
| `ALLOWED_ORIGINS` | 逗号分隔的来源白名单，默认站点域 + 本地 4321 |
| `RATE_LIMIT_PER_10MIN` | 每 IP 默认 `15`（10 分钟窗口） |
| `DAILY_LIMIT` | 全站每日额度，默认 `400`（UTC 自然日重置；KV 写入量按约 2 次/请求估算，免费额度 1000 写/日） |
| `RATE` | KV 绑定（已配置命名空间 `ymy-ai-guide-rate`），持久化限流与每日计数 |
| `DIGEST_URL` | 可选，覆盖 ai-digest.json 地址 |

## 本地测试

```bash
npx wrangler pages dev pages --port 8787
curl -s http://localhost:8787/api/health
curl -s -N -X POST http://localhost:8787/api/ask \
  -H "Origin: http://localhost:4321" -H "Content-Type: application/json" \
  -d '{"question":"还剩哪些景待修复？","stream":true}'
```

更新景点数据后重新生成摘要：`node scripts/ai/build-digest.mjs`（生成 `public/ai-digest.json`）。`deploy.yml` 每次构建前会自动执行该脚本，保证线上摘要与 `scenes.json` 同步。
