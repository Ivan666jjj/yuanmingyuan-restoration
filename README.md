# 圆明园数字复原计划

[![Deploy](https://github.com/Ivan666jjj/yuanmingyuan-restoration/actions/workflows/deploy.yml/badge.svg)](https://github.com/Ivan666jjj/yuanmingyuan-restoration/actions/workflows/deploy.yml)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green.svg)](LICENSE)
[![Images: CC BY-SA 4.0](https://img.shields.io/badge/images-CC%20BY--SA%204.0-lightgrey.svg)](LICENSE-IMAGES)
[![Scenes](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FIvan666jjj%2Fyuanmingyuan-restoration%2Fmain%2Fsrc%2Fdata%2Fscenes.json&query=%24.scenes.length&label=scenes%20listed&color=a52a20)](https://ivan666jjj.github.io/yuanmingyuan-restoration/)

把 1860 年前的圆明园，一块一块拼回来。

> **进度（2026-12-22）：116 景开放 —— 107 景已复原 / 9 景待修复；107 景带可旋转 3D 模型**（数据见 `src/data/scenes.json`）。按圆明三园 108 景体系持续扩充；每一景公开参考图出处、提示词、生成模型与考据依据；图片标注「AI 考据级复原，非考古测绘」。

> **Piecing the Yuanmingyuan back together, before 1860.** An open, checkable restoration atlas: 116 scenes listed, 107 restored and 9 open (107 with rotatable 3D models), continually expanding from the 108-scene register and rebuilt from the 1744 silk album, the 1786 copperplates and Lei-family drawings. Every image publishes its source, prompt and model. [English site](https://ivan666jjj.github.io/yuanmingyuan-restoration/en/) · [Corrections](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=revise-scene.yml)

<p align="center">
  <img src="public/images/restorations/dashuifa.webp" width="49%" />
  <img src="public/images/restorations/fanghu.webp" width="49%" />
</p>
<p align="center">
  <img src="public/images/restorations/haiyantang.webp" width="32%" />
  <img src="public/images/restorations/wanhuazhen.webp" width="32%" />
  <img src="public/images/restorations/pengdao.webp" width="32%" />
</p>
<p align="center"><sub>大水法 · 方壶胜境 · 海晏堂 · 万花阵 · 蓬岛瑶台（AI 考据级复原，非考古测绘）</sub></p>

一个开放的、可核验的圆明园数字复原图册：以《圆明园四十景图咏》绢本彩绘（1744）、《西洋楼二十景》铜版画（1786）、样式雷图档与考古照片为依据，逐景复原已毁的园林与建筑。每一景都附带参考图出处、提示词与生成模型，并标注“AI 考据级复原，非考古测绘”。

- 站点：https://Ivan666jjj.github.io/yuanmingyuan-restoration/
- 图册：`/gallery`
- 三维：`/3d`
- 方法：`/method`
- 参与：`/contribute`

**许可**：代码 MIT（`LICENSE`）· 复原图与三维内容 CC BY-SA 4.0（`LICENSE-IMAGES`）· 历史参考图为公有领域（每景详情标注来源）。


## 勘误记录

系统性错误与史实订正都记在 [ERRATA.md](ERRATA.md)，每条写明错在哪、为什么错、改成什么。最近一次是全站匾额文字的字序倒置，涉及六个景点。

## 社区

- [参与共建指南](https://ivan666jjj.github.io/yuanmingyuan-restoration/contribute/) · [贡献说明](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md)
- 正在被认领的景：[`label:claim`](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues?q=is%3Aissue+is%3Aopen+label%3Aclaim)
- 适合第一次参与的任务：[`good first issue`](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
- 有参与方式、评审机制或合作方面的想法：[开一个提案](https://github.com/Ivan666jjj/yuanmingyuan-restoration/issues/new?template=proposal.yml)
- 社区讨论：[社区指南与路线图](https://github.com/Ivan666jjj/yuanmingyuan-restoration/discussions/101) · Q&A / Ideas / Show and tell
- 评审节奏：一般在 48 小时内首次回应；复杂三维约 7 天给出结论。

## 数据与结构

```
src/data/scenes.json        景点清单（坐标、状态、分级、参考、双语与三维字段）
src/data/sceneEvidence.json 各景详情页结构化考据（确证/推断条文与参考来源）
src/data/modelHotspots.json 三维模型构件热点标注
src/data/contributors.json  贡献者墙与双语角色说明
public/images/restorations  复原图 WebP（1600px）
public/images/thumbs        缩略图 WebP（720px）
scripts/3d/ymy_kit/         Blender 清代官式建模公共库与 template_scene.py 新景模板
scripts/validate-data.mjs   数据完整性、双语字段、图片尺寸与 GLB 校验
scripts/smoke-test.mjs      Playwright 页面交互与三维沙盘冒烟测试
src/components/SceneMap.astro  景区分区地图、精确平面与三维沙盘入口
src/pages/*.astro           首页 / 图册 / 单景详情 / 三维 / 方法 / 参与（中英文）
```

新增一个景点 = 在 `scenes.json` 增加一条记录，并把两张 WebP 放进对应目录。

## 本地开发

```bash
npm install
npm run check    # 校验数据、双语字段、图片尺寸与 GLB
npm run thumb    # 从 restorations 生成 720px 缩略图
npm run dev      # http://localhost:4321/yuanmingyuan-restoration/
npm run build
npm run smoke    # 需 playwright-core；构建后跑交互冒烟测试
```

## 参与

见 [CONTRIBUTING.md](./CONTRIBUTING.md)。不会写代码也可以：

- **认领景点**：开一个“认领景点”Issue，附上复原图、提示词与出处；
- **提交三维复原**：交渲染图即可，附 glb 才会上“旋转查看”；
- **提交照片与影像**：历史照片、遗址现状实拍、馆藏档案翻拍都是考据依据，同等收录。一张 1870 年代的老照片可能胜过十段文字描述。

## 许可

- 代码：MIT（见 LICENSE）
- 复原图：CC BY-SA 4.0（见 LICENSE-IMAGES）
- 历史参考图：公有领域，来源在每景详情标注

## 免责声明

本站图像为 AI 生成的历史考据复原，非考古测绘成果，不可作为修复施工或学术论文插图使用。形制与配色力求有据，细节不保证逐寸对应。