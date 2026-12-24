// 三条主题路线（策展数据）。
// - 每条路线保存 id、中英文标题 / 导语 / 时长，以及按顺序排列的 stops。
// - stop 只保存 scene id 与「为什么停在这里」的中英文各一句；
//   景名、园区、类别与详情页链接由 RoutesPage.astro 按 src/data/scenes.json 校验后取用，
//   scenes.json 里不存在的 id 会被页面直接过滤掉，不会报错。
// - 「为什么停在这里」只转述各景详情页已有的考据信息（src/data/sceneEvidence.json），不新增史实；
//   第 3 条路线侧重「铜版画 / 老照片 / 复原」三者的关系，因此同一景的停留理由与第 1 条不同。

export const routes = [
  {
    id: 'waterworks',
    zh: {
      label: '路线一',
      title: '西洋楼水法',
      duration: '约 20 分钟',
      lead: '从铜版画到三维模型，沿中轴线看清代宫廷怎样把欧洲水法放进中国园林。',
    },
    en: {
      label: 'Route 1',
      title: 'Waterworks of Xiyang Lou',
      duration: 'about 20 minutes',
      lead: 'From copperplate to 3D model: follow the central axis and see how the Qing court set European waterworks inside a Chinese garden.',
    },
    stops: [
      {
        id: 'xieqiqu',
        zh: '西洋楼最早建成的一座巴洛克宫殿，南庭的海棠形喷水池是这条水法线的起点。',
        en: 'The first Baroque palace built at Xiyang Lou; the begonia-shaped fountain basin in its south court is where this water axis begins.',
      },
      {
        id: 'wanhuazhen',
        zh: '先看迷宫，再看中心的八柱圆亭：巴洛克石拱配中式琉璃瓦檐，中西合璧在这里最直白。',
        en: 'Read the maze first, then the eight-column round pavilion at its centre: a Baroque stone arcade under Chinese glazed-tile eaves — the fusion is at its plainest here.',
      },
      {
        id: 'yangquelong',
        zh: '同一座门楼的两面：西面是中式五楼琉璃牌坊，东面转成巴洛克汉白玉券门——停下来，两面各看一眼。',
        en: 'Two faces of one gatehouse: a five-roofed Chinese glazed-tile archway on the west, a Baroque white-marble arched gate on the east. Stop and look at both.',
      },
      {
        id: 'fangwaiguan',
        zh: '两层齐平的三开间方楼，顶上却是中式单檐琉璃瓦庑殿顶；两侧半环形室外石阶是它最好认的特征。',
        en: 'A square three-bay block, two identical storeys, capped by a single-eave Chinese glazed-tile roof; its pair of semi-circular outdoor staircases is the easiest feature to recognise.',
      },
      {
        id: 'haiyantang',
        zh: '西洋楼规模最大的工字形宫殿：阶心巨型扇贝喷泉、池旁十二尊兽首铜像按时辰依次喷水，整套水法的中枢停在这里。',
        en: 'The largest palace at Xiyang Lou, in an I-shaped plan: a giant shell fountain between the double stairs and twelve zodiac heads spouting in turn by the hour. The heart of the water system is here.',
      },
      {
        id: 'yuanyingguan',
        zh: '中轴北端的主殿立在高台上：一对汉白玉葡萄纹巨柱与两座钟楼阁亭，从高台往南看就是大水法广场。',
        en: 'The main hall at the north end of the axis stands on a high terrace: a pair of white-marble grape-carved columns and two belvedere turrets, with the Dashuifa square directly below to the south.',
      },
      {
        id: 'dashuifa',
        zh: '整套水法的核心：半圆拱形大龛、菊花式主池与两座十三级喷水塔；铜版画、老照片和遗址基座都叠在这一处。',
        en: 'The core of the system: a semi-circular arched grotto, a chrysanthemum-shaped main basin and two thirteen-tier fountain towers. Engraving, old photograph and surviving base all meet at this one spot.',
      },
      {
        id: 'guanshuifa',
        zh: '水法线的最南一站：坐南朝北的观瀑宝座，背后五扇汉白玉石雕屏风环抱，皇帝在这里看水。',
        en: 'The southern end of the water axis: a throne facing north to watch the fountains, backed by five curved white-marble screens carved on both faces with flags, armour, spears and cannon. The emperor watched the water from here.',
      },
    ],
  },
  {
    id: 'names-and-poems',
    zh: {
      label: '路线二',
      title: '题名与诗',
      duration: '约 20 分钟',
      lead: '先读名字和乾隆的诗，再看园子。',
    },
    en: {
      label: 'Route 2',
      title: 'Names and Poems',
      duration: 'about 20 minutes',
      lead: 'Read the names — and the emperor’s poems — before you look at the garden.',
    },
    stops: [
      {
        id: 'pengdao',
        zh: '名字取自东海三神山：福海中央的三座岛，用一道朱红栏杆木曲桥连起来。',
        en: 'The name comes from the three immortal isles of the Eastern Sea: three islands in the middle of Fu Hai, linked by a vermilion-railed timber zigzag bridge.',
      },
      {
        id: 'wanfang',
        zh: '先把「卍」字写在纸上，再看平面：三十三间殿宇沿卍字四向折线相连，整座殿建在水池中央。',
        en: 'Draw the character 卍 on paper first, then read the plan: thirty-three bays join along its four folded arms, and the whole hall stands on a white-marble base in the middle of a pond.',
      },
      {
        id: 'wulingchunse',
        zh: '名字直接来自《桃花源记》：山口石洞入景、夹岸山桃；乾隆为皇子时曾在此读书。',
        en: 'The name comes straight from Tao Yuanming’s “Peach Blossom Spring”: you enter through a cave at a mountain gap, peach trees line the stream, and the future Qianlong emperor studied here as a prince.',
      },
      {
        id: 'zuoshilinliu',
        zh: '从「流杯亭」到「坐石临流」，取兰亭曲水流觞之意；1779 年改建为八角亭，八根石柱刻《兰亭序》法帖。',
        en: 'First called the “cup-floating pavilion”, then named Zuoshi Linliu after the Orchid Pavilion gathering; rebuilt in 1779 as an octagonal pavilion whose eight stone columns carry copies of the Lanting Preface calligraphy.',
      },
      {
        id: 'quyuanfenghe',
        zh: '题名借自杭州西湖：荷湖东西横跨九孔汉白玉石拱桥，桥西「金鳌」、桥东「玉蝀」两座牌楼。',
        en: 'The title is borrowed from West Lake in Hangzhou: a nine-arch white-marble bridge crosses the lotus lake, with the Jin’ao archway on the west and the Yudong archway on the east.',
      },
      {
        id: 'bieyoudongtian',
        zh: '名字像一句题跋：经城关出入，临河五间敞宇，西有纳翠楼，西南有「水木清华」之阁。',
        en: 'The name reads like a colophon: pass through a gate tower to a five-bay hall facing the river, with Nacui Tower to the west and the “Shuimu Qinghua” pavilion to the south-west.',
      },
      {
        id: 'tianrantuhua',
        zh: '这里初名竹子院，雍正四年（1726）御书「天然图画」匾；先读这四个字，再看后湖东岸的方楼、朗吟阁与竹薖楼。',
        en: 'This was first the Bamboo Courtyard; in 1726 the Yongzheng emperor wrote the plaque “Tianran Tuhua” (A Picture of Nature). Read the four characters first, then the square hall, Langyin Pavilion and Zhuke Tower on the east bank of the Back Lake.',
      },
      {
        id: 'jiajingmingqin',
        zh: '名字是李白的一句诗：「两水夹明镜，双桥落彩虹」；单孔白石虹桥的桥心，凌空建起四面敞座的桥亭。',
        en: 'The name is a line by Li Bai: “two waters clasp a bright mirror, twin bridges fall like rainbows.” At the centre of the single-arch white-marble bridge, an open four-sided pavilion rises in mid-air.',
      },
    ],
  },
  {
    id: 'after-1860',
    zh: {
      label: '路线三',
      title: '1860 之后',
      duration: '约 20 分钟',
      lead: '铜版画画的是盛期，老照片拍的是废墟；把复原与遗址并排看，才知道复原在哪里停止、记忆从哪里开始。',
    },
    en: {
      label: 'Route 3',
      title: 'After 1860',
      duration: 'about 20 minutes',
      lead: 'The copperplates show the garden in its prime; the old photographs show the ruins. Set restoration and ruin side by side, and you see where reconstruction stops and memory begins.',
    },
    stops: [
      {
        id: 'xieqiqu',
        zh: '奥尔末在 1872–1873 年拍下了这里的石构残迹；把复原图与老照片并排，先看哪些是真拍到的，哪些是推出来的。',
        en: 'Ernst Ohlmer photographed the surviving stonework here in 1872–73. Set the restoration beside that photograph: see what was actually recorded, and what was inferred.',
      },
      {
        id: 'fangwaiguan',
        zh: '它只有 1786 年铜版画和图档，没有老照片；一张黑白版画要补多少推断，才能变成彩色立面？',
        en: 'It has a 1786 copperplate and archival plans, but no old photograph. How much inference does it take to turn a black-and-white engraving into a coloured elevation?',
      },
      {
        id: 'haiyantang',
        zh: '铜版画记下盛期的西立面，1902 年前的老照片只剩大台阶的残迹；十二尊兽首铜像的面貌，是依铜版画与现存兽首实物比例推演出来的。',
        en: 'The copperplate records the west front in its prime; the photograph taken before 1902 shows only the wreck of the great stair. The twelve zodiac heads are inferred from the engravings and the proportions of the surviving heads.',
      },
      {
        id: 'yuanyingguan',
        zh: '奥尔末与怀特的老照片留下了葡萄纹巨柱、石券与山花；屋顶和门窗在 1860 年后已无存，只能在铜版画、档案与比例里重建。',
        en: 'Old photographs by Ohlmer and Herbert White preserve the grape-carved columns, arches and pediments; the roof and windows were gone after 1860 and can only be rebuilt from the engraving, archives and proportion.',
      },
      {
        id: 'dashuifa',
        zh: '老照片里的大水法只剩石龛残墩与池台基座，铜版画里却有七级叠水、菊花式主池与两座喷水塔；并排看，缺的部分正是推断开始的地方。',
        en: 'In the old photograph only the stone base of the grotto and the basin terrace remain; the copperplate shows seven cascades, the chrysanthemum basin and two fountain towers. Side by side, the missing parts are where inference begins.',
      },
      {
        id: 'guanshuifa',
        zh: '查尔德 1875–1877 年的照片近摄了石券侧门的垂檐与浮雕；宝座和红金华盖没有实物存世，只能在铜版画与档案里推想。',
        en: 'Thomas Child’s photographs of 1875–77 record the carved archways and their projecting eaves up close; the throne and its red-and-gold canopy survive only in the engraving and the archives.',
      },
      {
        id: 'wuzhuting',
        zh: '五竹亭只有 1786 年铜版画和平面图，没有老照片；竹节雕花木构的彩画色调、彩色玻璃与螺钿的质感、琉璃瓦色，都是推演。',
        en: 'Wuzhuting has only the 1786 copperplate and a plan — no old photograph. The colours of its bamboo-carved timberwork, the sheen of its coloured glass and mother-of-pearl inlay, and its glazed roof tiles are all inferred.',
      },
      {
        id: 'wanhuazhen',
        zh: '铜版画上的黄花阵只有黑白线条：砖墙、汉白玉雕带、八方亭的琉璃檐与深秋林木的颜色，依西洋楼营造制度与同时期营建档案推演。',
        en: 'The Huanghuazhen engraving is only black-and-white line: the brick, the carved marble bands, the glazed eave of the eight-sided pavilion and the autumn trees are coloured from Xiyang Lou building practice and construction archives.',
      },
    ],
  },
];
