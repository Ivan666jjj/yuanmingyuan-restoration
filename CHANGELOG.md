# Changelog

## 2026-12-28 夜（8 景 3D + 2D 重制：茹古涵今 / 鉴碧亭 / 映清斋 / 如园 / 松风萝月 / 湛清轩 / 春泽斋 / 生冬室）
- 按《圆明园百景图志》本景条目与平面图（茹古涵今据《四十景图咏》绢本 + 乾隆中期平面图）整景重写 3D 脚本：
  `scripts/3d/{ruguhanjin,jianbiting,yingqingzhai,ruyuan,songfenglouyue,zhanqingxuan,chunzezhai,shengdongshi}.py`，
  新增共享环境构件库 `scripts/3d/ymy_env.py`；改为「水面 + 岛屿/堤岸 + 建筑群 + 花木山石 + 远景」全环境底稿（各 13–19 个顶层节点，GLB 1.6–2.4 MB）。
- 重渲 3D 主图（2940×1912）与三视图（1920×1200）；`models-web` meshopt 压缩（0.47–0.66 MB）、`models-lod` 3.2k 面 LOD。
- 用百炼 qwen-image-3.0-pro（按量计费，edit）以新 3D 主图为严格同视角底稿重绘 8 景 2D 复原图（2940×1912 webp）+ 缩略图 720×468 + OG 1200×630。
- `scenes.json` 8 景的 model / prompt / basis / camera 与 `modelHotspots.json` 热点（按新模型坐标与形制重写，如湛清轩改回「湖心小岛敞厅三间四围廊」）。
- 主要纠偏：湛清轩去掉黄琉璃大殿与红墙大院，改回湖心小岛三间敞厅 + 过河厅 + 正觉寺；茹古涵今补回方形重檐韶景轩与四面环水格局；映清斋改为池周九间斜向书斋 + 昭旷亭 + 晴望楼；如园改为江南式池沼亭榭园林；其余各景按平面图补齐桥、船坞、亭榭与水面。

## 2026-12-28 晚（背景音升级为完整版 v3）
- 背景音换成 happyshrimp-2.0 生成的 **完整版** 纯器乐（原始输出 3 分 45 秒、225.03 s、无人声，返回无 lyrics）：
  日间《圆明园福海·晨风松竹（完整版）》与夜间《圆明园福海·月夜静泊（完整版）》，提示词扩成「引子—A—B—A′—桥段—尾段—尾声」七段式（`scripts/audio/gen_bgm_happyshrimp.py`）。
- 新文件 `public/audio/garden-day-v3.mp3`（3 分 24 秒无缝循环，−21.4 LUFS）、`public/audio/garden-night-v3.mp3`（3 分 34 秒无缝循环，−22.9 LUFS）。
  循环改用「前卷（pre-roll）等功率交叉淡化」：循环末 8 秒与 x[a−8,a] 混合，回绕正好落在 x[a]，波形连续无爆点（旧 v2 的交叉淡化位置不连续，已由 v3 取代）。
- `Base.astro` 的 `<audio>` 指向 v3；方法页中英文「音频来源」表格与注记改为 v3 与 3:24 / 3:34；v2（90 秒短循环）与 v1（84 秒程序化）保留在 `public/audio/` 作备用。
- 并在桌面 `~/Desktop/圆明园背景音_完整版/` 放了一份完整版（−16 LUFS、192 kbps）与网站循环版。

## 2026-12-28（背景音改用百炼 happyshrimp-2.0 纯器乐）
- 全站背景音换成生成式音频模型制作的纯器乐：阿里云百炼（Model Studio）`happyshrimp-2.0`，按项目自写的中文提示词生成 90 秒、全程无人声（不传 lyrics）的两段音乐——日间《圆明园福海·晨风松竹》（古琴散板、洞箫、竹笛远声、松风竹叶、远水、稀疏鸟鸣）、夜间《圆明园福海·月夜静泊》（低音洞箫与低音古琴、夜风、远水、夏夜虫鸣）。
- 新文件 `public/audio/garden-day-v2.mp3`（70 s 无缝循环，−21 LUFS）、`public/audio/garden-night-v2.mp3`（76 s 无缝循环，−22.5 LUFS）：原始输出裁到稳态乐段，首尾 5 秒等功率交叉淡化闭环，ffmpeg loudnorm 两遍归一，MP3 128 kbps；改为 `-v2` 新文件名以绕过 Cloudflare Pages 7 天静态缓存。
- 新增 `scripts/audio/gen_bgm_happyshrimp.py`（提交→轮询→下载→裁剪/循环/归一/编码，全程可复现；key 只从 macOS 钥匙串读）；`scripts/audio/make_ambient.py` 与旧的 84 秒 `garden-day.mp3` / `garden-night.mp3` 保留为非 AI 备用。
- 方法页（中英文）「音频来源与署名」同步改写：如实标注 AI 生成、模型名、处理流程与许可；`<audio>` 指向新文件。

## 2026-12-24（高精度模型加速）
- 新增 Web 专用压缩模型 `public/models-web/<id>.glb`（116 景，WebP 贴图 + Meshopt 几何压缩）：模型总量 146.8 MB → 33.7 MB（-77%），最大景正大光明 8.24 → 2.49 MB；原始 `public/models/` 保留用于 GLB 下载、手机 AR 与数字沙盘。
- `threeViewer` 接入 `MeshoptDecoder`（three 自带模块，内嵌 wasm）；场景详情页与 `/3d/` 优先加载 `models-web`，失败自动回退原模型；`_headers` 为 `/models-web/*` 设置一年 immutable 缓存，CSP 增加 `'wasm-unsafe-eval'`。

## 2026-12-24（3D 生长复原）
- 3D 查看器新增「生长复原」模式（用户主动点开，默认关闭）：按模型高度由下而上逐层揭示（台基 → 墙柱 → 梁架 → 屋顶 → 落成），配金色生长环与进度条；支持播放/暂停、拖动进度、退出完整态、Esc 退出与 `#growth` 深链；适用于全部 116 景，生长中热点随揭示高度出现。
- 场景详情页与 `/3d/` 三维卡片同步生效；移动端生长条自适应；`prefers-reduced-motion` 下不自动播放，仅保留手动拖动。

## 2026-12-24（Zenodo v1.1.0 · 无障碍修正）
- 发布 Zenodo 数据快照 v1.1.0：DOI `10.5281/zenodo.25588944`（https://zenodo.org/records/25588944），补充 37 景精修脚本与数据、热点坐标/文案、LOD 报告；v1.0.0 版本保留。
- 修复 Lighthouse 移动端发现的问题：页脚版权行对比度（0.48→0.74）、页头品牌链接移除与可见文本不一致的 `aria-label`。

## 2026-12-24（LOD 先行 · OG 卡片 · 热点文案）
- 场景详情页与 `/3d/` 的三维查看器改为 **LOD 先行**：先载入 `models-lod/<id>.glb`（约 200 KB）显示轻量预览，再后台换取精修 GLB；切换时保持用户当前方位角与相对缩放，精模就绪前隐藏热点，精模失败时保留轻量预览并提示。
- 沙盘 `LOD_SHA` 更新为 `2790875b`（包含 37 景精修后的 GLB 与 LOD）。
- 37 景三维热点说明按精修模型重写：面阔/单檐重檐/瓦色剪边/卷棚起脊/金字匾额，以及台基、丹陛石、石灯与庭院布置，中英同步。
- 新增每景 1200×630 Open Graph 分享图 `public/og/<id>.jpg`（共 116 张）与 `scripts/gen-og.py`；场景页 `og:image` 指向各自分享图，并补 `og:image:width/height/type` 与 `twitter:image:alt`。

## 2026-12-24 (37 景三维精修)
- 早期 37 景（宝相寺、别有洞天、方壶胜境、海岳开襟、万方安和等）三维模型由参数化简模升级为精修版：保留原考据布局与相机机位，统一补入金字匾额、隔扇门窗、丹陛踏跺、楼层栏杆、游廊挂落、宫墙石基与墙帽、桥栏板、层次化松/柳/银杏、太湖石叠山、田畴条带、荷叶芦苇与远景山峦。
- 新增 `scripts/3d/batch37_refine_20261224.py`（读取旧脚本 `SCENE_SPEC` 重建，含主图金色天光与纸色三视图）；`ymy_kit.export_render.render_standard_views` 支持 `studio_hide`，三视图隐藏远景山峦。
- 重新生成 37 套 GLB、主图＋三视图与 LOD，更新 `lod_report.json` 与 `scenes.json` 的建模工具标注。
- 修正这 37 景的三维热点坐标为 glTF (x, 高程, -y) 并按精修后的主殿屋脊与踏跺位置重算（原坐标沿用 Blender z-up 轴向，导致热点落在地面以下/偏离建筑）。

## 2026-12-24
- Added unofficial-project identity strip, About page and unified canonical domain (ymy-restoration.pages.dev).
- Added JSON-LD, Twitter/Open Graph metadata, sitemap hreflang/lastmod, `/llms.txt`, versioned `/api/v1/scenes.json` and single-scene JSON endpoints, RSS feed.
- Added `/visit`, `/start`, `/routes`, `/learn`, `/about`, `/cite`, `/data`, `/accessibility` pages (zh/en).
- AI guide now appends evidence links and official-information boundaries.
- All 107 GLB models served same-origin from Cloudflare Pages with jsDelivr fallback.
- Accessibility/performance: contrast tokens, keyboard controls for the 3D canvas, touch scrolling fix, offscreen hotspot tab indices, reduced-motion carousel stop, eager first-row images, search combobox semantics and focus trap.
- Fixed 37 models whose exported GLB included a hero-only far backdrop (visible as a grey ground with floating pins).

## 2026-12-25 (patch)
- Added strict CSP allowlist and HSTS includeSubDomains on Cloudflare Pages.
- 3D viewer: pause rendering when hidden/out of view, WebGL context-lost fallback message, load progress and slow-network hint, geometry/material/texture disposal.

## 2026-12-25 (visit)
- `/visit` 开放时间改为淡季/旺季分栏：旺季 4/1–10/31（大门 6:00–21:00，19:00 停止售票入园；西洋楼与全景模型展 7:00–19:00/21:00），淡季 11/1–3/31（大门 6:30–19:30，17:30 停止售票入园；园中园 7:00–17:30/19:30），补充通票停售与园中园售票规则。

## 2026-12-24 (九景收尾)
- 完成绮春园最后 9 景（心镜轩、天心水面、蔚藻堂、频香榭、卧云轩、含德园、喜雨山房、会心处、四宜书屋）的 2D 写实复原图与 3D 模型；百景图志中有复原图者以复原图为布局参考转译为写实摄影，无复原图者据条目文字与平面图生成；全部匾额素面、无文字/绘本重画。
- 新增 ymy_kit 场景脚本 `scripts/3d/batch9_20261225.py`，补齐 9 景 GLB、LOD、3D 三视图与热点、证据条目；ymy_kit 渲染兼容 Blender 4.5 LTS（Nishita/蓝天空回退）。
- 全站 116 条记录全部 done（108 景体系 108/108 + 8 补充景）；cdn 支持本地图像/模型/LOD 同源。

## 2026-12-24 (Zenodo)
- Published data snapshot v1.0.0 on Zenodo: DOI 10.5281/zenodo.25586891 (https://zenodo.org/records/25586891).
