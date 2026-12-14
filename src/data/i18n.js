export const GARDEN_EN = {
  圆明园: 'Yuanming Yuan',
  长春园: 'Changchun Yuan',
  绮春园: 'Qichun Yuan',
};

export const CATEGORY_EN = {
  书屋: 'Study',
  书斋: 'Studio',
  书院: 'Academy',
  佛城: 'Buddhist Citadel',
  卍字殿: 'Swastika Hall',
  园林: 'Garden',
  堂: 'Hall',
  寝宫: 'Imperial Quarters',
  寺庙: 'Temple',
  山景: 'Hillscape',
  戏台: 'Theatre Stage',
  戏楼: 'Opera Pavilion',
  村景: 'Pastoral Village',
  桃源: 'Peach-Blossom Valley',
  桥亭: 'Bridge Pavilion',
  楼台: 'Terrace Tower',
  楼阁: 'Pavilion Tower',
  正殿: 'Main Hall',
  水法: 'Waterworks',
  流杯亭: 'Cup-Floating Pavilion',
  湖景: 'Lakefront',
  田字殿: 'Cross-Shaped Hall',
  碑林: 'Stele Gallery',
  祖庙: 'Ancestral Shrine',
  福海: 'Fu Hai',
  藏书楼: 'Imperial Library',
  西洋楼: 'Western Mansions',
  馆: 'Lodge',
};

export const tGarden = (garden, lang = 'zh') =>
  lang === 'en' ? (GARDEN_EN[garden] || garden) : garden;

export const tCategory = (category, lang = 'zh') =>
  lang === 'en' ? (CATEGORY_EN[category] || category) : category;

// 三维页致谢名单：按 sceneIds 从 scenes.json 自动取中英文景名，避免两处手工同步
export const STANDARD_AUTHORS = [
  {
    name: 'synapse-dev0',
    url: 'https://github.com/synapse-dev0',
    sceneIds: [
      'shangaoshuichang',
      'zhengdaguangming',
      'wenyuange',
      'danbohingjing',
      'anyougong',
      'zuoshilinliu',
      'zhengjuesi',
      'shizilin',
      'fahuisi',
      'sheweicheng',
      'zhanshiyinglv',
      'shuimumingse',
      'jiuzhou',
      'hanjingtang',
      'xianfashan',
      'quyuanfenghe',
      'tiandiyijiachun',
      'xushuilou',
      'xianfahua',
      'fanghe',
      'qinzhengqinxian',
      'chunhuaxuan',
      'louyuekaiyun',
      'lianxilechu',
      'yuyueyuanfei',
      'huifangshuyuan',
      'beiyuanshancun',
      'kuorandagong',
      'changchunxianguan',
      'jiajingmingqin',
    ],
  },
  {
    name: 'superDCF',
    url: 'https://github.com/superDCF',
    sceneIds: ['huayuanmen'],
  },
];

export const TIER_META = {
  A: {
    zh: {
      code: 'A 级',
      short: 'A 级 · 形制确证',
      desc: '有精确历史图像（铜版画/彩绘本）或立样、烫样与原址实测支撑形制复原',
    },
    en: {
      code: 'Tier A',
      short: 'Tier A · Form verified',
      desc: 'Backed by precise historical imagery (copperplates/album), elevation drawings, scale models, or archaeological survey',
    },
  },
  B: {
    zh: {
      code: 'B 级',
      short: 'B 级 · 轮廓推演',
      desc: '有历史照片、遗址或局部平面图档，轮廓格局可靠，局部立面与装饰细节属合理推演',
    },
    en: {
      code: 'Tier B',
      short: 'Tier B · Outline & inference',
      desc: 'Backed by historic photos, ruins, or partial plans; outline reliable, elevation and ornament inferred',
    },
  },
};

export const tTier = (tier, lang = 'zh') =>
  TIER_META[tier]?.[lang === 'en' ? 'en' : 'zh'] || null;
