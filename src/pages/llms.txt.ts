import type { APIRoute } from 'astro';
import scenes from '../data/scenes.json';

export const GET: APIRoute = () => {
  const done = scenes.scenes.filter((s) => s.status === 'done');
  const open = scenes.scenes.filter((s) => s.status === 'open');
  const gradeA = scenes.scenes.filter((s) => s.tier === 'A').length;
  const gradeB = scenes.scenes.filter((s) => s.tier === 'B').length;
  const pending = scenes.scenes.length - gradeA - gradeB;
  const text = `# 圆明园数字复原计划 / Yuanmingyuan Digital Restoration

> 个人发起的非官方开源项目，非圆明园管理处官方站点，也不是清华大学“数字圆明园”或中央美术学院四十景复原项目。以公有领域图咏、铜版画、样式雷图档与历史照片为据，逐景复原 1860 年前的圆明园。

- 主站：https://ymy-restoration.pages.dev/
- 仓库：https://github.com/Ivan666jjj/yuanmingyuan-restoration
- 已建档 ${done.length} 景（A 级 ${gradeA} · B 级 ${gradeB} · 待复核 ${pending}），待建档 ${open.length} 景；共 ${scenes.scenes.length} 条记录。
- 图像许可：CC BY-SA 4.0；代码许可：MIT。
- 数据快照 v1.1.0 DOI：10.5281/zenodo.25588944（https://doi.org/10.5281/zenodo.25588944）。
- 重要声明：站点图片为 AI 考据级复原示意，非考古测绘，不作为考古或修复依据；若用于教学、评论或研究，请署名、标注 AI 复原属性并以相同方式共享。

## 核心页面

- [复原图册](https://ymy-restoration.pages.dev/gallery/)：按园林、类型、证据等级筛选全部景点。
- [三维模型](https://ymy-restoration.pages.dev/3d/)：${done.filter((s) => s.model3d).length} 个可旋转 GLB 模型。
- [复原方法](https://ymy-restoration.pages.dev/method/)：证据分级、确证/推断边界、许可与参考来源。
- [参与共建](https://ymy-restoration.pages.dev/contribute/)：认领待建档景点、提交三维/照片/考据修订。
- [5 分钟读懂](https://ymy-restoration.pages.dev/start/)：项目背景与术语表。
- [到访前](https://ymy-restoration.pages.dev/visit/)：开放时间、交通与官方购票路径说明（以官方为准）。
- [主题路线](https://ymy-restoration.pages.dev/routes/)：三条策展路线。
- [课堂与研学](https://ymy-restoration.pages.dev/learn/)：教师课例与学习单。
- [引用](https://ymy-restoration.pages.dev/cite/) 与 [数据](https://ymy-restoration.pages.dev/data/)：引用格式、版本化数据接口。

## 数据接口

- [景点索引 JSON](https://ymy-restoration.pages.dev/api/v1/scenes.json)
- 单景 JSON：https://ymy-restoration.pages.dev/api/v1/scenes/{id}.json
- 站内摘要数据：https://ymy-restoration.pages.dev/ai-digest.json

## 使用提示

- 复原图不是历史照片，也不是测绘成果；请勿将复原图作为史料原件或考古/修复依据。
- 引用时请注明“圆明园数字复原计划（严毓焕）”、页面 URL、访问日期与 AI 复原属性。
- 站内票务/开放时间信息仅为整理，请以圆明园遗址公园官方发布为准。
`;
  return new Response(text, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
