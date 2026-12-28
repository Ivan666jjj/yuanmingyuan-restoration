// 站点级配置（P0-3）：维护者、联系邮箱、版本与最后更新。
// 全站只在这里改一处；About 页与页脚都从这里读。
const buildDate = new Date().toISOString().slice(0, 10);

export const site = {
  maintainer: '严毓焕（中国人民大学文学院）',
  contactEmail: '1416578309@qq.com',
  version: '1.1',
  lastUpdated: buildDate,
};

// 不允许 TODO_CONTACT_EMAIL 进入构建产物：没填就直接让 build 失败
if (!site.contactEmail || /TODO/i.test(site.contactEmail)) {
  throw new Error('src/data/site.ts: contactEmail 未填写（TODO_CONTACT_EMAIL 不能进入构建产物）');
}

export default site;
