# 参与共建

## 三种方式

### A. 不会写代码（推荐先用这个）

1. 打开 [认领 Issue](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=claim-scene.yml)。
2. 填写景点名、依据、制作计划。
3. 附成图（可选）。图片请先把文件存到本机，再任选一种上传：
   - 复制图片后直接在文本框里粘贴；
   - 点文本框下方的「Paste, drop, or click to add files」，选本地文件；
   - 把图片文件拖进文本框。
   上传时会出现 `<!-- Uploading "xxx.jpg"... -->`，几秒后变成 `github.com/user-attachments/...` 的链接，属于正常。
   **不要**粘贴小红书、微博、微信公众号的图片地址：这类链接有防盗链且会过期，GitHub 抓不到图，框里就会留下 `<!-- Failed to upload -->`。图片在网页上时，先存到本地或直接给出 Commons／馆藏页链接。
4. 完成后提交，维护者会合入并署名。

### B. 会 Git

1. Fork 仓库并新建分支。
2. 在 `src/data/scenes.json` 增加或更新一条记录（补齐 `refEn`、已复原景 `tier`，及英文字段 `modelEn`），并在 `src/data/sceneEvidence.json` 补齐详情页考据（`confirmed` / `confirmedEn`、`inferred` / `inferredEn` 与 `sources` 来源）。
3. 把图片放到：
   - `public/images/restorations/<id>.webp`（长边 ≥1600）
   - `public/images/thumbs/<id>.webp`（长边 720，可运行 `npm run thumb` 自动生成）
4. 本地运行 `npm run check && npm run build` 确认 0 错误、0 提示，再提交 PR 说明参考图出处与提示词。

### C. 三维复原（手工或程序化建模）

三维与二维同等收录：只交渲染图也算完成；多一份 glb，就能在图册里「旋转查看」。

1. 先开 [提交三维复原 Issue](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=submit-3d.yml)，写明景点、建模方式、软件版本与依据。
2. 准备交付物：
   - 主图 1 张（用于图册卡片）+ 正立面、侧面、斜俯视三视图，长边 ≥1600 的 WebP；
   - 可选 `glb`，**≤10MB**，单位米，原点在台基中心，导出 Y-up。Draco 可压到十分之一，但 `<model-viewer>` 的解码器默认从境外 CDN 取，国内可能加载失败，所以**优先不压缩**、靠精简几何控体积；确实要用 Draco 请在 Issue 里说明；
   - 材质说明：程序材质或公有领域/自制贴图，不使用来源不明的扫描图与网络贴图；
   - 逐项列出**哪些尺寸来自图档、哪些是估算**（柱网、开间、进深、檐高、装饰）。
3. 若使用 Blender 程序化建模，可直接复用仓库提供的清代官式建模公共库 [scripts/3d/ymy_kit/](scripts/3d/ymy_kit/) 与新景模板 [scripts/3d/template_scene.py](scripts/3d/template_scene.py)（用法见 [scripts/3d/README.md](scripts/3d/README.md)），内置标准琉璃/汉白玉/石板/水体材质、台基柱网屋顶构件及 Y-up 无压缩 GLB / 三视图导出封装。
4. 会 Git 的按 B 的方式提 PR，新增字段（同时建议在 `src/data/modelHotspots.json` 补齐构件热点标注）：

   ```json
   "modelEn": "Blender 4.5 LTS (parametric modeling)",
   "model3d": {
     "glb": "/models/<id>.glb",
     "hero": "/images/3d/<id>-hero.webp",
     "views": [
       "/images/3d/<id>-front.webp",
       "/images/3d/<id>-side.webp",
       "/images/3d/<id>-oblique.webp"
     ],
     "tool": "Blender 4.5 LTS · 参数化建模",
     "toolEn": "Blender 4.5 LTS · Parametric modeling",
     "basis": "柱网依样式雷图档 018-7；进深与檐高按图估算",
     "basisEn": "Column grid from Yangshi Lei 018-7; depth and eave height estimated from plate proportions.",
     "license": "CC BY-SA 4.0"
   }
   ```

   没有 glb 就省掉 `glb` 字段，保留 `hero`/`views`（正立面、侧面、斜俯视三视图）/`tool`/`toolEn`/`basis`/`basisEn`/`license`。
5. 不会 Git 的，把渲染图与 glb 附在 Issue 里，维护者替你合入并署名。

三维复原的读法：几何可检验，材质与彩画仍是推断。所以「像不像照片」不是标准，**柱网、开间、尺度能不能对回图档**才是。任何情况下都不得把模型宣称为测绘成果。

## 收录标准

- **尺寸**：母版 2940×1912 或长边 ≥1600。
- **必填**：`id`、`name`、`en`、`garden`、`category`、`x`/`y`（地图坐标）、`status`、`ref`、`refEn`（英文站用，≤140 字符）；已复原景还须提供 `tier`（`A`/`B`）、`image`、`thumb`、`model`、`modelEn`（`model` 含中文或有 `model3d` 时）、`prompt`，以及 `src/data/sceneEvidence.json` 中的 `confirmed`/`confirmedEn`、`inferred`/`inferredEn`。三维投稿另加 `model3d`（含 `tool`、`toolEn`、`basis`、`basisEn`、`hero`、至少 3 张 `views`、`license`）；如更新 `src/data/contributors.json`，须同时填全 `roleEn`。本地可通过 `npm run check` 一次性校验。
- **参考图**：必须为公有领域或已获授权，并在 `ref` 中写明来源。
- **提示词**：可复现，包含形制参数而非泛泛描述。
- **声明**：不得宣称是照片、测绘或“原貌确证”；统一标注 AI 生成。

## 物理自查清单

- 喷泉从明确出水口喷出，呈抛物线落回水面；
- 水面低于池沿、驳岸；
- 单一光源，阴影方向一致；
- 石构件有厚度与接缝，无悬空、无穿模；
- 瓦垄逐片，屋面有坡度；
- 水中倒影为水平镜像；
- 人物、动物比例正常；
- 画面无文字、印章、水印（匾额需能说明出处）。

## 社区与评审

- **评审节奏**：新 Issue / PR 一般在 48 小时内首次回应；复杂三维可能需要 7 天左右给出结论。评审以「证据分层、图模一致、可复现」为准，不评价「像不像照片」。
- **标签**：`claim` 表示已认领；`good first issue` 适合第一次参与；`help wanted` 是急缺人手的任务；`documentation` / `research` / `3d` / `photo` 按类型区分。
- **署名**：被收录的贡献会进入站点贡献者墙与三维页致谢；提交时请给出希望使用的名字或 GitHub ID。
- **讨论方式**：围绕形制、尺度、材料与证据就事论事；不同意评审意见可以据理说明。
- **纠错与考据补充**：对已复原景有形制、配色、比例纠偏或文献线索，可使用 [考据纠错与修订建议](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=revise-scene.yml)（不会占用景点认领状态；历史照片/遗址实拍原图请走 [提交照片与影像](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=submit-photo.yml)）。
- **行为准则**：参与即视为同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 许可

提交即表示你同意：复原图以 **CC BY-SA 4.0** 发布，代码以 **MIT** 发布，并对参考图的版权状态负责。