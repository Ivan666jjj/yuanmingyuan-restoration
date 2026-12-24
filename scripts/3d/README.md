# 圆明园数字复原计划 · 三维建模公共库 (`ymy_kit`) 使用说明

`scripts/3d/ymy_kit/` 从既有 20 景脚本中抽离出通用的清代官式建材、bmesh 构件、金秋/暖光渲染环境与 GLB 导出工具，历史单景脚本保留原样以确保可独立复现；新接手的 43 景三维复原建议直接复用本套组件。

## 目录结构

- `ymy_kit/materials.py`
  - `clear_scene()`：重置空场景。
  - `build_standard_palette()`：返回统一官式 PBR 材质字典（`marble_white`、`glaze_yellow`、`glaze_green`、`glaze_blue`、`roof_gray`、`timber_red`、`wall_palace_red`、`water_lake`、四季树木等）。
  - `generate_plaque_texture(out_path, chars_rtl)`：零外部资产生成右起金字御书匾额。
- `ymy_kit/architecture.py`
  - `MeshGroup(name, mats)`：按逻辑建筑合并 faces 以控制 GLB 体积与 DrawCall：
    - `add_xumizuo_platform(...)`：汉白玉须弥座台基（带前御道缺口与踏跺）。
    - `add_courtyard_hall(...)`：面阔开间 + 柱网 + 凹曲举折屋面（支持卷棚 / 尖脊 / 琉璃剪边）。
    - `add_corridor(...)`：抄手/游廊。
    - `add_marble_bridge(...)`：单孔白石拱桥。
    - `add_tree_cluster(...)`：松柏、垂柳、金秋银杏树群。
- `ymy_kit/export_render.py`
  - `export_glb(path)`：严格按全站规范导出 **Y-up、应用变换、无 Draco 压缩（`≤ 7 MB`）** 的核心 glTF 2.0 文件；只导出未勾选 `hide_render` 的可见网格，仅用于主图渲染的远景背景（如 `Scene_Far_Env`）不会进入 GLB。
  - `render_standard_views(...)`：一键渲染 `2940×1912` 暖色主图 + 三张 `#F2EFE9` 纸色三视图（`1920×1200`）。

## 快速试用模板脚本

仅导出示例 GLB（用于验证环境与构件）：

```bash
blender --background --python scripts/3d/template_scene.py -- --glb-only --out /tmp/demo.glb
```

导出并渲染全套 4 张 WebP（主图 + 正立面/侧面/斜俯视）：

```bash
blender --background --python scripts/3d/template_scene.py
```

> 规范提醒：脚本内禁止写死本机绝对路径（须基于 `Path(__file__).resolve().parent`），提交前可运行 `npm run check` 检查路径洁净度与 GLB 体积规格。

## 早期 37 景精修重建

`scripts/3d/batch37_refine_20261224.py` 是宝相寺、别有洞天、方壶胜境等 37 景（原带 `Scene_Far_Env` 的早期参数化简模）的统一精修构建脚本。它从各旧脚本读取考据过的 `SCENE_SPEC`（院落布局、建筑尺寸、朝向与相机机位保持不变），重建时统一补入：

- 主殿金字匾额（右起繁体、贴图嵌入 GLB）、隔扇门窗竖梃与横枋、丹陛石与汉白玉石灯；
- 重檐楼阁楼层栏杆、亭榭坐凳栏杆、游廊挂落与矮栏、宫墙石基/墙帽/壁柱、石桥栏板与扶手；
- 层次化松/柳/银杏与灌木、太湖石叠山、田畴条带、水面荷叶与芦苇、远景雾色山峦（仅主图可见，不进 GLB）。

```bash
# 全量重跑 37 景（约 20 分钟）与 LOD
blender --background --python scripts/3d/batch37_refine_20261224.py -- --all
blender --background --python scripts/3d/make_lod.py -- <37 个 id>

# 单个场景
blender --background --python scripts/3d/batch37_refine_20261224.py -- --id baoxiangsi
```

三视图渲染时远景山峦会被隐藏（`render_standard_views(..., studio_hide=[env_obj])`），保持 #F2EFE9 纸色底；旧单景脚本保留作为 `SCENE_SPEC` 来源与最初版本记录。其中 `wanfang` 已升级为独立拟真脚本 `scripts/3d/wanfang.py`，批量脚本遇到 `wanfang` 时会自动转调该脚本，不再读取旧 `SCENE_SPEC`。
