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
    ],
  },
  {
    name: 'YeeBy2019',
    url: 'https://github.com/YeeBy2019',
    sceneIds: ['tantandangdang'],
  },
  {
    name: 'superDCF',
    url: 'https://github.com/superDCF',
    sceneIds: ['huayuanmen'],
  },
  {
    name: 'panpanxu',
    url: 'https://github.com/panpanxu',
    sceneIds: ['jiajingmingqin'],
  },
];
