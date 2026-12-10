## 这个 PR 做了什么

<!-- 一句话说明；若是三维或图册条目，写明景点名与 id -->

## 对照清单

- [ ] 成图：2940×1912，或长边 ≥1600 的 WebP；缩略图长边 720（可用 `npm run thumb` 生成）
- [ ] `scenes.json` 字段完整：`id` / `name` / `en` / `garden` / `category` / `x` / `y` / `status` / `tier` / `ref` / `refEn` / `model` / `modelEn` / `prompt`
- [ ] `sceneEvidence.json` 考据完整：已补充 `confirmed` / `confirmedEn`、`inferred` / `inferredEn` 与可溯源 `sources`
- [ ] 三维：`glb` ≤7MB（硬上限 10MB，无 Draco），米制、Y-up；三视图齐全，`toolEn` / `basisEn` 完整
- [ ] 环境入模：庭院铺地、院墙、门、水体、树石与邻近建筑一并进入模型与成图
- [ ] 图模一致：图册主图与 3D 同视角、同形制、同色调
- [ ] `basis` 分层：哪些尺寸/环境要素来自图档或遗址，哪些是估算或推断
- [ ] 参考图可溯源（公有领域或已获授权），未使用来源不明的贴图
- [ ] 未把 AI 图宣称为照片、测绘或「原貌确证」
- [ ] 本地 `npm run check`（0 错误）与 `npm run build` 通过；涉及页面交互时已跑 `npm run smoke`
- [ ] 如适用，已更新 `contributors.json`（含 `roleEn`）与三维页致谢名单

## 关联 Issue

<!-- Closes #xx -->
