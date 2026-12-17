/**
 * Shared geography, coordinate transforms, historical Three Gardens geometry,
 * camera presets, time-of-day/shichen logic, and seasonal palettes.
 */

export function mapXZ(sx, sy) {
  return {
    x: (sx - 505.0) * 0.096,
    z: (sy - 410.0) * 0.098,
  };
}

export function mulberry32(seed) {
  let a = seed >>> 0;
  return function rand() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function makeOrganicClosedPoly(pts, subSegs = 3, wobble = 0.22, seed = 1) {
  const n = pts.length;
  if (n < 3) return pts;
  const out = [];
  const total = n * subSegs;
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const p3 = pts[(i + 2) % n];
    for (let s = 0; s < subSegs; s++) {
      const t = s / subSegs;
      const t2 = t * t;
      const t3 = t2 * t;
      const x =
        0.5 *
        (2 * p1[0] +
          (-p0[0] + p2[0]) * t +
          (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
          (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3);
      const z =
        0.5 *
        (2 * p1[1] +
          (-p0[1] + p2[1]) * t +
          (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
          (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3);
      const idx = i * subSegs + s;
      const ang = (idx / total) * Math.PI * 2;
      const tx = p2[0] - p1[0];
      const tz = p2[1] - p1[1];
      const tLen = Math.max(Math.hypot(tx, tz), 1e-4);
      const nx = -tz / tLen;
      const nz = tx / tLen;
      const amp =
        wobble *
        (0.55 * Math.sin(ang * 5 + seed * 1.7) +
          0.30 * Math.cos(ang * 11 - seed * 2.3) +
          0.15 * Math.sin(ang * 17 + seed * 0.9));
      out.push([x + nx * amp, z + nz * amp]);
    }
  }
  return out;
}

export function ellipsePts(cx, cz, rx, rz, n = 20, wobble = 0.0, seed = 1) {
  const rand = mulberry32(seed);
  const pts = [];
  for (let i = 0; i < n; i++) {
    const a = (2.0 * Math.PI * i) / n;
    const w = 1.0 + wobble * (Math.sin(a * 3.0 + seed) * 0.6 + (rand() * 0.8 - 0.4));
    pts.push([cx + rx * w * Math.cos(a), cz + rz * w * Math.sin(a)]);
  }
  return pts;
}

export function pointInPoly(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i];
    const [xj, zj] = poly[j];
    const intersect = (zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi + 1e-9) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

/** Three Gardens perimeter land polygons in (x, z) where North = -z, South = +z */
export const GARDEN_POLYS = [
  // 圆明园
  [
    [-42.5, -29.5],
    [14.5, -29.5],
    [14.5, 18.5],
    [-42.5, 18.5],
  ],
  // 长春园
  [
    [13.5, -31.2],
    [43.8, -31.2],
    [43.8, 1.0],
    [13.5, 1.0],
  ],
  // 绮春园
  [
    [9.5, 1.2],
    [40.5, 1.2],
    [40.5, 31.0],
    [9.5, 31.0],
  ],
];

/** Perimeter palace wall segments: [[x0, z0], [x1, z1]] */
export const WALL_SEGS = [
  [[-42.2, 18.2], [10.0, 18.2]],
  [[-42.2, 18.2], [-42.2, -29.2]],
  [[-42.2, -29.2], [14.2, -29.2]],
  [[14.2, -29.2], [14.2, -30.8]],
  [[14.2, -30.8], [43.4, -30.8]],
  [[43.4, -30.8], [43.4, 0.8]],
  [[43.4, 0.8], [40.2, 0.8]],
  [[40.2, 0.8], [40.2, 30.6]],
  [[40.2, 30.6], [9.8, 30.6]],
  [[9.8, 30.6], [9.8, 18.2]],
];

/** 8 major historical lakes + Baroque canal (North = -z) */
export const LAKES = [
  {
    id: 'fuhai',
    pts: makeOrganicClosedPoly(
      [
        [-6.8, -1.5],
        [10.2, -1.2],
        [11.2, -6.5],
        [10.8, -16.5],
        [8.8, -20.4],
        [-4.5, -20.6],
        [-7.4, -17.5],
        [-7.6, -6.0],
      ],
      4,
      0.26,
      10,
    ),
  },
  { id: 'houhu', pts: makeOrganicClosedPoly(ellipsePts(-17.4, -9.8, 8.2, 5.4, 24, 0.08, 11), 2, 0.16, 11) },
  { id: 'qianhu', pts: makeOrganicClosedPoly(ellipsePts(-18.2, 5.8, 7.2, 2.35, 20, 0.07, 12), 2, 0.12, 12) },
  { id: 'cc_west', pts: makeOrganicClosedPoly(ellipsePts(18.7, -14.7, 4.05, 4.15, 20, 0.06, 13), 2, 0.14, 13) },
  {
    id: 'cc_east',
    pts: makeOrganicClosedPoly(
      [
        [25.8, -11.2],
        [28.0, -11.2],
        [28.4, -3.2],
        [40.5, -3.4],
        [41.2, -12.5],
        [40.4, -19.6],
        [31.5, -20.2],
        [25.8, -19.4],
      ],
      4,
      0.22,
      14,
    ),
  },
  {
    id: 'xy_canal',
    pts: [
      [15.2, -22.4],
      [38.6, -22.4],
      [38.6, -23.4],
      [15.2, -23.4],
    ],
  },
  { id: 'qc_west', pts: makeOrganicClosedPoly(ellipsePts(19.0, 14.5, 7.4, 5.2, 24, 0.09, 15), 2, 0.18, 15) },
  { id: 'qc_east', pts: makeOrganicClosedPoly(ellipsePts(30.4, 9.4, 6.2, 4.6, 22, 0.09, 16), 2, 0.16, 16) },
];

/** Connecting waterways + outer Haidian river belt */
export const CANALS = [
  [[-10.0, -10.2], [-6.8, -10.2], [-6.8, -11.6], [-10.0, -11.6]],
  [[10.4, -13.8], [15.0, -13.8], [15.0, -15.2], [10.4, -15.2]],
  [[22.0, -17.1], [26.0, -17.1], [26.0, -18.0], [22.0, -18.0]],
  [[24.8, 12.2], [27.6, 10.8], [28.2, 12.0], [25.4, 13.4]],
  [[5.0, 13.0], [12.8, 13.0], [12.8, 12.1], [5.0, 12.1]],
  [[-17.2, 6.2], [-16.3, 6.2], [-16.3, -5.2], [-17.2, -5.2]],
  [[-15.7, -14.5], [-14.9, -14.5], [-14.9, -23.0], [-15.7, -23.0]],
  // Outer Wanquan river / Haidian moat ribbons
  [[-56.0, 22.0], [-45.5, 22.0], [-45.5, -33.0], [-56.0, -33.0], [-54.2, -33.0], [-47.2, -31.2], [-47.2, 20.4], [-56.0, 20.4]],
  [[-47.2, 20.4], [8.0, 25.0], [8.0, 38.0], [9.8, 38.0], [9.8, 23.4], [-45.5, 19.0]],
  [[46.0, -33.0], [47.8, -33.0], [47.8, 34.0], [46.0, 34.0]],
];

/** 9 Lake Islands with elevation */
export const ISLANDS = [
  { pts: makeOrganicClosedPoly(ellipsePts(1.9, -10.8, 2.55, 1.95, 18, 0.08, 31), 2, 0.08, 31), y: 0.78, cx: 1.9, cz: -10.8, r: 2.75 },
  { pts: makeOrganicClosedPoly(ellipsePts(-1.5, -11.4, 1.15, 0.95, 14, 0.06, 32), 2, 0.05, 32), y: 0.70, cx: -1.5, cz: -11.4, r: 1.3 },
  { pts: makeOrganicClosedPoly(ellipsePts(5.0, -10.1, 1.10, 0.90, 14, 0.06, 33), 2, 0.05, 33), y: 0.70, cx: 5.0, cz: -10.1, r: 1.2 },
  { pts: makeOrganicClosedPoly(ellipsePts(18.7, -14.7, 2.45, 2.25, 18, 0.04, 34), 2, 0.07, 34), y: 0.76, cx: 18.7, cz: -14.7, r: 2.6 },
  { pts: makeOrganicClosedPoly(ellipsePts(-19.7, -9.8, 2.60, 2.30, 16, 0.05, 35), 2, 0.07, 35), y: 0.74, cx: -19.7, cz: -9.8, r: 2.75 },
  { pts: makeOrganicClosedPoly(ellipsePts(18.7, 12.7, 2.80, 2.40, 18, 0.08, 36), 2, 0.08, 36), y: 0.72, cx: 18.7, cz: 12.7, r: 2.95 },
  { pts: makeOrganicClosedPoly(ellipsePts(30.2, 12.7, 2.75, 2.25, 18, 0.08, 37), 2, 0.08, 37), y: 0.74, cx: 30.2, cz: 12.7, r: 2.9 },
  { pts: makeOrganicClosedPoly(ellipsePts(30.2, 6.9, 2.30, 1.80, 16, 0.08, 38), 2, 0.06, 38), y: 0.70, cx: 30.2, cz: 6.9, r: 2.45 },
  { pts: makeOrganicClosedPoly(ellipsePts(31.2, -17.6, 3.05, 2.45, 18, 0.09, 39), 2, 0.08, 39), y: 0.74, cx: 31.2, cz: -17.6, r: 3.2 },
];

/** Stone marble bridges spanning lakes and islands */
export const BRIDGES = [
  { x: -0.2, z: -11.1, len: 1.8, w: 0.45, rotY: 0.0 },
  { x: 3.6, z: -10.4, len: 1.8, w: 0.45, rotY: 0.2 },
  { x: 15.5, z: -14.7, len: 2.3, w: 0.42, rotY: 0.0 },
  { x: 26.2, z: 11.4, len: 2.5, w: 0.45, rotY: -0.35 },
  { x: -16.75, z: -1.8, len: 1.9, w: 0.44, rotY: 0.0 },
  // 如意桥 (Ruyi Bridge across Qian Hu)
  { x: -14.2, z: 5.5, len: 2.1, w: 0.42, rotY: Math.PI * 0.42 },
];

/** Organic sculpted hills inside & around the Three Gardens */
export const HILL_SPECS = [
  { x: -39.0, z: -26.8, rx: 4.8, rz: 3.2, h: 2.1 },
  { x: -39.5, z: -8.5, rx: 3.6, rz: 4.6, h: 1.75 },
  { x: -39.2, z: 14.2, rx: 4.4, rz: 3.4, h: 1.65 },
  { x: -6.0, z: -27.2, rx: 5.4, rz: 2.4, h: 1.65 },
  { x: 8.5, z: -27.4, rx: 4.6, rz: 2.2, h: 1.55 },
  // 线法山 (Xianfashan spiral hill in NE Changchun Yuan; mound already in GLB so soften terrain cone)
  { x: 38.4, z: -27.4, rx: 4.2, rz: 3.1, h: 0.78 },
  { x: 37.2, z: 26.5, rx: 4.2, rz: 3.0, h: 1.55 },
  { x: 13.0, z: 27.2, rx: 3.8, rz: 2.6, h: 1.45 },
  { x: 12.2, z: 3.5, rx: 3.5, rz: 3.5, h: 0.62 },
];

/** Boat routes (closed loops on major lakes) */
export const BOAT_ROUTES = [
  // 福海环岛游船
  [
    [-3.0, -6.2], [5.8, -6.2], [6.6, -10.8], [5.6, -15.0], [-2.8, -15.0], [-4.0, -10.8],
  ],
  // 后湖
  [
    [-23.0, -7.8], [-15.5, -6.8], [-14.0, -10.2], [-15.6, -13.5], [-23.0, -12.6],
  ],
  // 长春园东湖
  [
    [30.5, -5.2], [37.6, -5.4], [38.6, -7.6], [34.5, -8.4], [30.2, -7.4],
  ],
  // 绮春园西湖
  [
    [15.8, 15.6], [18.8, 17.8], [21.8, 15.8], [21.8, 10.2], [18.8, 9.6], [15.8, 10.6],
  ],
];

/** Floating water & garden labels (horizontal, understated) */
export const WATER_LABELS = [
  { zh: '福 海', en: 'Fu Hai', x: 1.8, y: 0.4, z: -5.2, kind: 'water' },
  { zh: '后 湖', en: 'Hou Hu', x: -16.5, y: 0.4, z: -13.2, kind: 'water' },
  { zh: '前 湖', en: 'Qian Hu', x: -18.2, y: 0.4, z: 5.8, kind: 'water' },
  { zh: '西 湖', en: 'West Lake', x: 18.7, y: 0.4, z: -11.4, kind: 'water' },
  { zh: '长春东湖', en: 'East Lake', x: 34.0, y: 0.4, z: -11.2, kind: 'water' },
  { zh: '绮春湖', en: 'Qichun Lake', x: 19.0, y: 0.4, z: 16.8, kind: 'water' },
  { zh: '圆明园', en: 'Yuanming Yuan', x: -29.5, y: 0.6, z: -21.5, kind: 'garden' },
  { zh: '长春园', en: 'Changchun Yuan', x: 24.5, y: 0.6, z: -22.2, kind: 'garden' },
  { zh: '绮春园', en: 'Qichun Yuan', x: 24.5, y: 0.6, z: 23.5, kind: 'garden' },
];

/** Priority landmarks (restored scenes given highest label priority) */
export const PRIORITY_IDS = new Set([
  'zhengdaguangming',
  'jiuzhou',
  'pengdao',
  'fanghu',
  'wanfang',
  'haiyantang',
  'dashuifa',
  'xieqiqu',
  'fahuisi',
  'zhengjuesi',
  'wenyuange',
  'anyougong',
  'shangaoshuichang',
  'danbohingjing',
  'haiyuekaijin',
  'shizilin',
  'zhanshiyinglv',
  'sheweicheng',
  'tongleyuan',
]);

/** 10 Viewpoint Presets in 2 rows of 5 */
export const VIEW_PRESETS = [
  {
    id: 'sunset',
    zh: '西山落日',
    en: 'West Hills',
    pos: [58, 20, 28],
    target: [-14, 1.5, -10],
    hour: 17.05,
  },
  {
    id: 'overview',
    zh: '三园全景',
    en: 'Overview',
    pos: [2, 62, 86],
    target: [0, 0.5, -2],
  },
  {
    id: 'zhengdaguangming',
    zh: '正大光明',
    en: 'Main Court',
    sceneId: 'zhengdaguangming',
    pos: [-32, 16, 30],
    target: [-19.7, 1.4, 10.8],
  },
  {
    id: 'jiuzhou',
    zh: '九洲清晏',
    en: 'Nine Isles',
    sceneId: 'jiuzhou',
    pos: [-33, 18, 12],
    target: [-18.5, 1.2, -5.5],
  },
  {
    id: 'fuhai',
    zh: '福海蓬岛',
    en: 'Fu Hai',
    sceneId: 'pengdao',
    pos: [16, 19, 14],
    target: [2.2, 1.4, -12.2],
  },
  {
    id: 'xiyanglou',
    zh: '西洋楼',
    en: 'Xiyang Lou',
    sceneId: 'haiyantang',
    pos: [38, 15, -6],
    target: [26.5, 1.5, -27.5],
  },
  {
    id: 'changchun',
    zh: '长春园',
    en: 'Changchun',
    sceneId: 'fahuisi',
    pos: [48, 20, 6],
    target: [28.0, 1.6, -15.5],
  },
  {
    id: 'qichun',
    zh: '绮春园',
    en: 'Qichun',
    sceneId: 'zhanshiyinglv',
    pos: [42, 18, 36],
    target: [24.5, 1.2, 13.0],
  },
  {
    id: 'wenyuan',
    zh: '文源安佑',
    en: 'Wenyuan',
    sceneId: 'wenyuange',
    pos: [-26, 17, -4],
    target: [-26.5, 1.5, -24.0],
  },
  {
    id: 'night',
    zh: '夜色宫灯',
    en: 'Night',
    pos: [30, 32, 54],
    target: [-2, 1.0, -6],
    hour: 19.75,
  },
];

/** 6 Time-of-day quick presets */
export const TIME_PRESETS = [
  { id: 'dawn', zh: '清晨', en: 'Dawn', hour: 6.33 },
  { id: 'noon', zh: '正午', en: 'Noon', hour: 12.25 },
  { id: 'golden', zh: '金色时刻', en: 'Golden', hour: 16.55 },
  { id: 'sunset', zh: '落日', en: 'Sunset', hour: 17.15 },
  { id: 'blue', zh: '蓝调', en: 'Blue Hour', hour: 18.35 },
  { id: 'night', zh: '入夜', en: 'Night', hour: 19.85 },
];

const SHICHEN = [
  '子时', '丑时', '寅时', '卯时', '辰时', '巳时',
  '午时', '未时', '申时', '酉时', '戌时', '亥时',
];

export function formatShichen(hour, en = false) {
  const hNorm = ((hour % 24) + 24) % 24;
  const hh = Math.floor(hNorm);
  const mm = Math.floor((hNorm - hh) * 60);
  const timeStr = `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
  if (en) {
    return timeStr;
  }
  const idx = Math.floor(((hh + 1) % 24) / 2);
  return `${SHICHEN[idx]} ${timeStr}`;
}

/** 4 Seasonal themes */
export const SEASONS = [
  {
    id: 'autumn',
    zh: '金秋',
    en: 'Autumn',
    landBase: 0x7b7556,
    landGarden: 0x6b7049,
    hillColor: 0x626642,
    fieldColors: [0x6e6949, 0x7a714f, 0x5c6443, 0x847652],
    deciduousPalette: [0xd99b2e, 0xc97428, 0xb88f32, 0x6a783b, 0x8c7d38],
    pinePalette: [0x2c4727, 0x35522d, 0x243b20],
    snowMix: 0.0,
    waterTint: 0x1e4e58,
  },
  {
    id: 'spring',
    zh: '春和',
    en: 'Spring',
    landBase: 0x788459,
    landGarden: 0x647d4e,
    hillColor: 0x5a7346,
    fieldColors: [0x6d7d52, 0x7b895a, 0x5d7048, 0x848f60],
    deciduousPalette: [0x6e9c4c, 0x82ad58, 0x588642, 0xd89aa8, 0xe7bcc6],
    pinePalette: [0x2d512c, 0x365c32, 0x244224],
    snowMix: 0.0,
    waterTint: 0x205d67,
  },
  {
    id: 'summer',
    zh: '盛夏',
    en: 'Summer',
    landBase: 0x617347,
    landGarden: 0x4b6a3b,
    hillColor: 0x446136,
    fieldColors: [0x586b41, 0x4e643a, 0x657849, 0x54683d],
    deciduousPalette: [0x3d6d34, 0x4a7c3d, 0x315c2b, 0x5b8946, 0x3a6432],
    pinePalette: [0x1f4320, 0x274e26, 0x19361a],
    snowMix: 0.0,
    waterTint: 0x18525d,
  },
  {
    id: 'winter',
    zh: '瑞雪',
    en: 'Winter',
    landBase: 0xb9bec2,
    landGarden: 0xc9cfd4,
    hillColor: 0xd4dae0,
    fieldColors: [0xb4bac0, 0xc3c8cd, 0xa8afb6, 0xcfd4d9],
    deciduousPalette: [0x8b867e, 0xa29d94, 0xd9dfe3, 0x79746c, 0xc8cfd5],
    pinePalette: [0x263b2a, 0x314935, 0x7d9084],
    snowMix: 0.85,
    waterTint: 0x244252,
  },
];
