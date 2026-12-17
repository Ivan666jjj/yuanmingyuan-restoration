import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { BOAT_ROUTES, CANALS, GARDEN_POLYS, ISLANDS, LAKES, mapXZ, pointInPoly } from './constants.js';
import { terrainHeightAt } from './skyWater.js';

function cleanGeo(geo) {
  const g = geo.index ? geo.toNonIndexed() : geo;
  if (g.attributes.uv) g.deleteAttribute('uv');
  if (g.attributes.color) g.deleteAttribute('color');
  g.computeVertexNormals();
  return g;
}

function makeBox(cx, cy, cz, w, h, d, rotY = 0) {
  const g = new THREE.BoxGeometry(w, h, d);
  if (rotY !== 0) g.rotateY(rotY);
  g.translate(cx, cy, cz);
  return cleanGeo(g);
}

function makeCyl(cx, y0, cz, rBottom, rTop, h, segs = 8) {
  const g = new THREE.CylinderGeometry(rTop, rBottom, h, segs);
  g.translate(cx, y0 + h * 0.5, cz);
  return cleanGeo(g);
}

/** Graceful pitched hip / xieshan roof with slight flared ridge */
function makeHipRoof(cx, y0, cz, w, d, h, rotY = 0) {
  const hw = w * 0.5;
  const hd = d * 0.5;
  const rl = Math.max(0.08, hw * 0.56);

  const verts = [
    [-hw, 0, hd], [hw, 0, hd], [rl, h, 0], [-rl, h, 0], // front slope
    [hw, 0, -hd], [-hw, 0, -hd], [-rl, h, 0], [rl, h, 0], // back slope
    [hw, 0, hd], [hw, 0, -hd], [rl, h, 0], // east slope
    [-hw, 0, -hd], [-hw, 0, hd], [-rl, h, 0], // west slope
  ];
  const indices = [
    0, 1, 2, 0, 2, 3,
    4, 5, 6, 4, 6, 7,
    8, 9, 10,
    11, 12, 13,
  ];
  const pos = [];
  for (const idx of indices) {
    pos.push(...verts[idx]);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  if (rotY !== 0) geo.rotateY(rotY);
  geo.translate(cx, y0, cz);
  geo.computeVertexNormals();
  return geo;
}

function makeGlowTexture() {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(32, 32, 1, 32, 32, 28);
  g.addColorStop(0.0, 'rgba(255, 238, 178, 1.0)');
  g.addColorStop(0.16, 'rgba(255, 198, 92, 0.72)');
  g.addColorStop(0.38, 'rgba(255, 152, 52, 0.18)');
  g.addColorStop(0.9, 'rgba(255, 120, 30, 0.0)');
  g.addColorStop(1.0, 'rgba(255, 120, 30, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

const LANDMARK_IDS = new Set([
  'zhengdaguangming',
  'jiuzhou',
  'anyougong',
  'hongciyonghu',
  'shangaoshuichang',
  'danbohingjing',
  'haiyantang',
  'xieqiqu',
  'dashuifa',
  'yuanyingguan',
  'fanghu',
  'pengdao',
  'wanfang',
  'hanjingtang',
  'fuchuntang',
  'tiandiyijiachun',
  'zhengjuesi',
  'wenyuange',
  'fahuisi',
  'sheweicheng',
  'shizilin',
]);

/**
 * Builds all 77 Yuanmingyuan scenes (restored miniatures / LOD anchors + open plinths),
 * warm night lanterns, animated boats, fountain sprays, and selection ring.
 */
export function buildScenes3D(scene, scenes, claimMap, opts = {}) {
  const useLod = Boolean(opts.lod);
  const lodSlots = [];
  const root = new THREE.Group();
  root.name = 'ThreeGardens_Scenes';

  const doneGroup = new THREE.Group();
  const openGroup = new THREE.Group();
  const lanternSpriteGroup = new THREE.Group();
  const boatsGroup = new THREE.Group();
  const lodGroup = new THREE.Group();
  lodGroup.name = 'ThreeGardens_LOD';
  root.add(doneGroup, openGroup, lanternSpriteGroup, boatsGroup, lodGroup);

  const mats = {
    gold: new THREE.MeshStandardMaterial({ color: 0xd19422, roughness: 0.28, metalness: 0.28 }),
    green: new THREE.MeshStandardMaterial({ color: 0x1e6b40, roughness: 0.32, metalness: 0.10 }),
    blue: new THREE.MeshStandardMaterial({ color: 0x203b66, roughness: 0.34, metalness: 0.12 }),
    grayRoof: new THREE.MeshStandardMaterial({ color: 0x3b3f46, roughness: 0.62 }),
    redWall: new THREE.MeshStandardMaterial({ color: 0x7c231a, roughness: 0.62 }),
    marble: new THREE.MeshStandardMaterial({ color: 0xe6dfd3, roughness: 0.45 }),
    stone: new THREE.MeshStandardMaterial({ color: 0x7a766d, roughness: 0.74 }),
    plaster: new THREE.MeshStandardMaterial({ color: 0xebe5d9, roughness: 0.70 }),
    lantern: new THREE.MeshStandardMaterial({
      color: 0xffd07a,
      emissive: new THREE.Color(0xffa938),
      emissiveIntensity: 0.1,
      roughness: 0.35,
    }),
    paving: new THREE.MeshStandardMaterial({ color: 0xc6bba2, roughness: 0.86 }),
    openPlinth: new THREE.MeshStandardMaterial({ color: 0xc2b9a8, roughness: 0.76 }),
    openBorder: new THREE.MeshStandardMaterial({ color: 0x99907f, roughness: 0.72 }),
    claimedBorder: new THREE.MeshStandardMaterial({
      color: 0xb95342,
      emissive: new THREE.Color(0x9a3222),
      emissiveIntensity: 0.15,
      roughness: 0.58,
    }),
  };

  const buckets = Object.fromEntries(Object.keys(mats).map((k) => [k, []]));
  const push = (bucket, geo) => buckets[bucket].push(geo);

  const occupied = [];
  const sceneAnchors = {};
  const sceneHitBounds = [];
  const lanternPoints = [];
  const fountainPositions = [];

  function isInWater(wx, wz) {
    return LAKES.some((lk) => pointInPoly(wx, wz, lk.pts)) || CANALS.some((c) => pointInPoly(wx, wz, c));
  }

  function isInGarden(wx, wz) {
    return GARDEN_POLYS.some((poly) => pointInPoly(wx, wz, poly));
  }

  function footprintSampleOffsets(half) {
    return [
      [0, 0],
      [half, 0],
      [-half, 0],
      [0, half],
      [0, -half],
      [half, half],
      [-half, half],
      [half, -half],
      [-half, -half],
    ];
  }

  function baseYFor(wx, wz, footprintR = 0) {
    for (const isl of ISLANDS) {
      if (pointInPoly(wx, wz, isl.pts) || Math.hypot(wx - isl.cx, wz - isl.cz) < isl.r * 0.92) {
        return { y: isl.y, slopeDrop: 0.35, overWater: false };
      }
    }
    const overWater = isInWater(wx, wz);
    const centerH = terrainHeightAt(wx, wz);
    let minEdgeH = overWater ? 0.505 : centerH;
    let sumEdgeH = 0;
    if (footprintR > 0) {
      const sr = footprintR * 0.52;
      const dirs = [[sr, 0], [-sr, 0], [0, sr], [0, -sr]];
      for (const [dx, dz] of dirs) {
        const ex = wx + dx;
        const ez = wz + dz;
        let eh = terrainHeightAt(ex, ez);
        const eInIsl = ISLANDS.some((isl) => pointInPoly(ex, ez, isl.pts));
        if (!eInIsl && isInWater(ex, ez)) {
          eh = Math.min(eh, 0.505);
        }
        minEdgeH = Math.min(minEdgeH, eh);
        sumEdgeH += eh;
      }
    }
    const avgEdgeH = footprintR > 0 ? sumEdgeH * 0.25 : centerH;
    const y = overWater ? 0.57 : Math.max(0.52, Math.min(centerH, avgEdgeH + 0.08));
    const slopeDrop = Math.max(0.32, y - Math.min(minEdgeH, overWater ? 0.35 : minEdgeH) + 0.22);
    return { y, slopeDrop, overWater };
  }

  function baseYSimple(wx, wz) {
    return baseYFor(wx, wz, 0).y;
  }

  // Pre-compute non-overlapping, water-aware LOD layout for all done scenes
  const lodLayoutById = new Map();
  if (useLod) {
    const lodLayout = [];
    for (const s of scenes) {
      if (s.status !== 'done') continue;
      const { x: x0, z: z0 } = mapXZ(s.x, s.y);
      const builtinIsl = ISLANDS.find((isl) => pointInPoly(x0, z0, isl.pts)) || null;
      const startsOverWater = !builtinIsl && isInWater(x0, z0);
      lodLayout.push({
        id: s.id,
        x0,
        z0,
        x: x0,
        z: z0,
        isLandmark: LANDMARK_IDS.has(s.id),
        builtinIsl,
        startsOverWater,
      });
    }

    function clampShiftFor(item, maxShift) {
      const ox = item.x - item.x0;
      const oz = item.z - item.z0;
      const oDist = Math.hypot(ox, oz);
      if (oDist > maxShift) {
        const sc = maxShift / oDist;
        item.x = item.x0 + ox * sc;
        item.z = item.z0 + oz * sc;
      }
    }

    function applyPairwiseSeparation(iters, keepDryOutOfWater) {
      const MIN_SEP = 2.15;
      for (let iter = 0; iter < iters; iter++) {
        for (let i = 0; i < lodLayout.length; i++) {
          const a = lodLayout[i];
          for (let j = i + 1; j < lodLayout.length; j++) {
            const b = lodLayout[j];
            let dx = b.x - a.x;
            let dz = b.z - a.z;
            let dist = Math.hypot(dx, dz);
            if (dist < MIN_SEP) {
              if (dist < 1e-4) {
                const ang = (i * 2.39996 + j * 1.1) % (Math.PI * 2);
                dx = Math.cos(ang);
                dz = Math.sin(ang);
                dist = 1;
              } else {
                dx /= dist;
                dz /= dist;
              }
              const pushDist = (MIN_SEP - dist) * 0.28;
              const prevAx = a.x;
              const prevAz = a.z;
              const prevBx = b.x;
              const prevBz = b.z;
              a.x -= dx * pushDist;
              a.z -= dz * pushDist;
              b.x += dx * pushDist;
              b.z += dz * pushDist;

              for (const [item, px, pz] of [[a, prevAx, prevAz], [b, prevBx, prevBz]]) {
                if (item.builtinIsl) {
                  clampShiftFor(item, 0.25);
                  if (!pointInPoly(item.x, item.z, item.builtinIsl.pts)) {
                    item.x = px;
                    item.z = pz;
                  }
                } else if (item.startsOverWater) {
                  clampShiftFor(item, 0.65);
                  if (!isInWater(item.x, item.z) || ISLANDS.some((isl) => pointInPoly(item.x, item.z, isl.pts))) {
                    item.x = px;
                    item.z = pz;
                  }
                } else {
                  clampShiftFor(item, keepDryOutOfWater ? 1.85 : 1.05);
                  if (isInWater(item.x, item.z) || !isInGarden(item.x, item.z)) {
                    item.x = px;
                    item.z = pz;
                  } else if (keepDryOutOfWater) {
                    const anyBad = footprintSampleOffsets(0.68).some(
                      ([fx, fz]) => isInWater(item.x + fx, item.z + fz) || !isInGarden(item.x + fx, item.z + fz),
                    );
                    if (anyBad) {
                      item.x = px;
                      item.z = pz;
                    }
                  }
                }
              }
            }
          }
        }
      }
    }

    function nearestNeighborDist(idx) {
      let minDist = Infinity;
      const item = lodLayout[idx];
      for (let j = 0; j < lodLayout.length; j++) {
        if (idx === j) continue;
        const d = Math.hypot(lodLayout[j].x - item.x, lodLayout[j].z - item.z);
        if (d < minDist) minDist = d;
      }
      return minDist;
    }

    applyPairwiseSeparation(18, false);

    // Dry-land shoreline & perimeter wall push-back pass
    for (let i = 0; i < lodLayout.length; i++) {
      const item = lodLayout[i];
      if (item.builtinIsl || item.startsOverWater) continue;
      const baseSize = item.isLandmark ? 3.45 : 2.80;
      const initSize = THREE.MathUtils.clamp(Math.min(baseSize, nearestNeighborDist(i) * 0.74), 1.45, baseSize);
      const padHalf = initSize * 0.55;
      const samples = footprintSampleOffsets(padHalf);
      for (let step = 0; step < 16; step++) {
        let vx = 0;
        let vz = 0;
        let hits = 0;
        for (const [fx, fz] of samples) {
          const sx = item.x + fx;
          const sz = item.z + fz;
          if (isInWater(sx, sz) || !isInGarden(sx, sz)) {
            vx -= fx;
            vz -= fz;
            hits++;
          }
        }
        if (hits === 0) break;
        const vLen = Math.hypot(vx, vz);
        if (vLen < 1e-4) break;
        const prevX = item.x;
        const prevZ = item.z;
        item.x += (vx / vLen) * 0.14;
        item.z += (vz / vLen) * 0.14;
        clampShiftFor(item, 1.85);
        if (isInWater(item.x, item.z) || !isInGarden(item.x, item.z)) {
          item.x = prevX;
          item.z = prevZ;
          break;
        }
      }
    }

    applyPairwiseSeparation(4, true);

    for (let i = 0; i < lodLayout.length; i++) {
      const item = lodLayout[i];
      const minNeighborDist = nearestNeighborDist(i);
      let targetSize;
      if (item.startsOverWater) {
        const baseMax = item.isLandmark ? 2.75 : 2.25;
        targetSize = THREE.MathUtils.clamp(Math.min(baseMax, minNeighborDist * 0.70), 1.35, baseMax);
      } else if (item.builtinIsl) {
        const baseSize = item.isLandmark ? 3.45 : 2.80;
        targetSize = THREE.MathUtils.clamp(Math.min(baseSize, minNeighborDist * 0.74), 1.45, baseSize);
        while (targetSize > 1.45) {
          const samples = footprintSampleOffsets(targetSize * 0.56);
          if (samples.every(([fx, fz]) => pointInPoly(item.x + fx, item.z + fz, item.builtinIsl.pts))) break;
          targetSize = Math.max(1.45, targetSize - 0.04);
        }
      } else {
        const baseSize = item.isLandmark ? 3.45 : 2.80;
        targetSize = THREE.MathUtils.clamp(Math.min(baseSize, minNeighborDist * 0.74), 1.40, baseSize);
        while (targetSize > 1.40) {
          const samples = footprintSampleOffsets(targetSize * 0.55);
          if (samples.every(([fx, fz]) => !isInWater(item.x + fx, item.z + fz) && isInGarden(item.x + fx, item.z + fz))) {
            break;
          }
          targetSize = Math.max(1.40, targetSize - 0.04);
        }
      }
      const occR = Math.max(1.05, targetSize * 0.58);
      const grounded = baseYFor(item.x, item.z, occR);
      lodLayoutById.set(item.id, {
        x: item.x,
        z: item.z,
        y0: grounded.y,
        slopeDrop: grounded.slopeDrop,
        overWater: item.startsOverWater,
        targetSize,
        occR,
        isLandmark: item.isLandmark,
      });
    }
  }

  function addCourtyard(wx, wz, y0, w, d, hWall, roofKey, wallKey = 'redWall', doubleEave = false, sideHalls = true) {
    push('marble', makeBox(wx, y0 + 0.16, wz, w + 0.75, 0.32, d + 0.65));
    const zb = y0 + 0.32;
    push(wallKey, makeBox(wx, zb + hWall * 0.5, wz, w, hWall, d));
    // Warm window strip recessed just proud of facade
    push('lantern', makeBox(wx, zb + hWall * 0.44, wz, w * 0.74, hWall * 0.36, d + 0.04));
    push(roofKey, makeHipRoof(wx, zb + hWall, wz, w + 0.45, d + 0.40, hWall * 0.85));
    let topY = zb + hWall + hWall * 0.85;

    if (doubleEave) {
      push(wallKey, makeBox(wx, zb + hWall + 0.24, wz, w * 0.72, 0.46, d * 0.68));
      push('lantern', makeBox(wx, zb + hWall + 0.22, wz, w * 0.54, 0.20, d * 0.71));
      push(roofKey, makeHipRoof(wx, zb + hWall + 0.48, wz, w * 0.86, d * 0.82, hWall * 0.68));
      topY = zb + hWall + 0.48 + hWall * 0.68;
    }

    if (sideHalls) {
      for (const sx of [-1, 1]) {
        const sw = 0.55;
        const sd = d * 0.92;
        const sh = hWall * 0.66;
        const hx = wx + sx * (w * 0.5 + 0.65);
        const hz = wz + 0.62;
        push(wallKey, makeBox(hx, zb + sh * 0.5, hz, sw, sh, sd));
        push('lantern', makeBox(hx, zb + sh * 0.45, hz, sw + 0.04, sh * 0.32, sd * 0.62));
        push('grayRoof', makeHipRoof(hx, zb + sh, hz, sd + 0.22, sw + 0.24, 0.38, Math.PI * 0.5));
      }
    }
    return topY;
  }

  for (const s of scenes) {
    const sid = s.id;
    const isDone = s.status === 'done';
    const isClaimed = Boolean(claimMap[sid]);

    if (isDone && useLod) {
      const layout = lodLayoutById.get(sid);
      const wx = layout.x;
      const wz = layout.z;
      const y0 = layout.y0;
      const targetSize = layout.targetSize;
      const occR = layout.occR;
      const topY = y0 + (layout.isLandmark ? 1.55 : 1.25);
      sceneAnchors[sid] = new THREE.Vector3(wx, topY + 0.35, wz);
      sceneHitBounds.push({ id: sid, x: wx, y: (y0 + topY) * 0.5, z: wz, r: occR * 0.92 });
      occupied.push({ x: wx, z: wz, r: occR });
      lanternPoints.push(new THREE.Vector3(wx, y0 + 0.46, wz));
      if (sid === 'dashuifa' || sid === 'haiyantang') {
        fountainPositions.push(new THREE.Vector3(wx, y0 + 0.38, wz + 0.9));
      }
      lodSlots.push({
        id: sid,
        x: wx,
        y: y0,
        z: wz,
        r: occR,
        targetSize,
        slopeDrop: layout.slopeDrop,
        overWater: layout.overWater,
      });
      continue;
    }

    const { x: wx, z: wz } = mapXZ(s.x, s.y);
    const y0 = baseYSimple(wx, wz);

    if (!isDone) {
      const pw = s.category === '西洋楼' ? 1.44 : 1.74;
      const pd = s.category === '西洋楼' ? 1.12 : 1.34;
      const rimT = 0.14;
      const borderBucket = isClaimed ? 'claimedBorder' : 'openBorder';

      push('openPlinth', makeBox(wx, y0 + 0.04, wz, pw, 0.08, pd));
      push(borderBucket, makeBox(wx, y0 + 0.10, wz - pd * 0.5, pw + rimT, 0.20, rimT));
      push(borderBucket, makeBox(wx, y0 + 0.10, wz + pd * 0.5, pw + rimT, 0.20, rimT));
      push(borderBucket, makeBox(wx + pw * 0.5, y0 + 0.10, wz, rimT, 0.20, pd - rimT));
      push(borderBucket, makeBox(wx - pw * 0.5, y0 + 0.10, wz, rimT, 0.20, pd - rimT));
      push(borderBucket, makeBox(wx, y0 + 0.095, wz, pw * 0.5, 0.03, 0.07));
      push(borderBucket, makeBox(wx, y0 + 0.095, wz, 0.07, 0.03, pd * 0.5));

      const topY = y0 + 0.25;
      sceneAnchors[sid] = new THREE.Vector3(wx, topY + 0.32, wz);
      sceneHitBounds.push({ id: sid, x: wx, y: y0 + 0.2, z: wz, r: 1.3 });
      occupied.push({ x: wx, z: wz, r: 1.55 });
      continue;
    }

    let topY = y0 + 1.5;
    let occR = 2.1;

    if (sid === 'zhengdaguangming') {
      topY = addCourtyard(wx, wz, y0, 3.05, 1.65, 0.84, 'grayRoof', 'redWall', false, true);
      // 出入贤良门 (South Gatehouse)
      push('redWall', makeBox(wx, y0 + 0.35, wz + 1.98, 1.85, 0.52, 0.75));
      push('lantern', makeBox(wx, y0 + 0.35, wz + 1.98, 1.2, 0.2, 0.78));
      push('grayRoof', makeHipRoof(wx, y0 + 0.60, wz + 1.98, 2.08, 0.96, 0.45));
      occR = 3.2;
    } else if (sid === 'anyougong') {
      topY = addCourtyard(wx, wz, y0, 2.8, 1.55, 0.86, 'gold', 'redWall', true, true);
      for (const sx of [-0.88, 0.88]) {
        push('marble', makeCyl(wx + sx, y0, wz + 1.68, 0.11, 0.08, 1.38, 6));
      }
      occR = 2.9;
    } else if (sid === 'fahuisi') {
      // 五彩八角琉璃塔
      push('stone', makeBox(wx, y0 + 0.16, wz, 2.4, 0.32, 2.6));
      let tz = y0 + 0.32;
      const tierMats = ['gold', 'green', 'blue', 'gold', 'green'];
      for (let k = 0; k < 5; k++) {
        const rad = 0.72 * (1 - k * 0.11);
        const hh = 0.56 * (1 - k * 0.06);
        push(k % 2 === 0 ? 'redWall' : 'plaster', makeCyl(wx, tz, wz, rad * 0.82, rad * 0.78, hh, 8));
        push('lantern', makeCyl(wx, tz + hh * 0.28, wz, rad * 0.84, rad * 0.84, hh * 0.34, 8));
        push(tierMats[k], makeCyl(wx, tz + hh - 0.04, wz, rad * 1.18, rad * 0.78, 0.20, 8));
        tz += hh + 0.10;
      }
      push('gold', makeCyl(wx, tz, wz, 0.12, 0.02, 0.55, 6));
      topY = tz + 0.55;
      occR = 2.5;
    } else if (sid === 'zhengjuesi') {
      push('stone', makeBox(wx, y0 + 0.14, wz, 2.3, 0.28, 3.3));
      push('redWall', makeBox(wx, y0 + 0.55, wz + 0.45, 1.85, 0.56, 0.95));
      push('lantern', makeBox(wx, y0 + 0.52, wz + 0.45, 1.35, 0.22, 0.98));
      push('gold', makeHipRoof(wx, y0 + 0.83, wz + 0.45, 2.1, 1.15, 0.52));
      // 文殊亭 (Octagonal gold pavilion)
      push('redWall', makeCyl(wx, y0 + 0.28, wz - 0.82, 0.68, 0.66, 0.78, 8));
      push('lantern', makeCyl(wx, y0 + 0.52, wz - 0.82, 0.70, 0.70, 0.25, 8));
      push('gold', makeCyl(wx, y0 + 1.02, wz - 0.82, 0.96, 0.52, 0.36, 8));
      push('gold', makeCyl(wx, y0 + 1.38, wz - 0.82, 0.68, 0.05, 0.70, 8));
      topY = y0 + 2.15;
      occR = 2.5;
    } else if (sid === 'wenyuange') {
      topY = addCourtyard(wx, wz, y0, 2.38, 1.32, 0.74, 'blue', 'green', true, false);
      occR = 2.4;
    } else if (sid === 'danbohingjing') {
      // 「田」字十字大殿
      push('marble', makeBox(wx, y0 + 0.16, wz, 2.7, 0.32, 2.7));
      const zb = y0 + 0.32;
      push('redWall', makeBox(wx, zb + 0.38, wz, 2.3, 0.76, 0.95));
      push('redWall', makeBox(wx, zb + 0.38, wz, 0.95, 0.76, 2.3));
      push('lantern', makeBox(wx, zb + 0.36, wz, 1.9, 0.28, 0.98));
      push('lantern', makeBox(wx, zb + 0.36, wz, 0.98, 0.28, 1.9));
      push('grayRoof', makeHipRoof(wx, zb + 0.76, wz, 2.6, 1.25, 0.68, 0));
      push('grayRoof', makeHipRoof(wx, zb + 0.76, wz, 2.6, 1.25, 0.68, Math.PI * 0.5));
      topY = zb + 1.52;
      occR = 2.5;
    } else if (sid === 'wanfang') {
      // 「卍」字水上殿宇
      push('marble', makeBox(wx, y0 + 0.14, wz, 2.4, 0.28, 2.4));
      const zb = y0 + 0.28;
      for (const ang of [0, Math.PI * 0.5]) {
        push('redWall', makeBox(wx, zb + 0.32, wz, 2.1, 0.64, 0.58, ang));
        push('lantern', makeBox(wx, zb + 0.30, wz, 1.75, 0.24, 0.62, ang));
        push('gold', makeHipRoof(wx, zb + 0.64, wz, 2.3, 0.78, 0.48, ang));
      }
      topY = zb + 1.20;
      occR = 2.4;
    } else if (sid === 'sheweicheng') {
      push('stone', makeBox(wx, y0 + 0.35, wz, 2.75, 0.70, 2.35));
      push('plaster', makeBox(wx, y0 + 0.42, wz, 2.15, 0.66, 1.75));
      push('redWall', makeBox(wx, y0 + 0.85, wz - 0.15, 1.45, 0.52, 0.85));
      push('lantern', makeBox(wx, y0 + 0.85, wz - 0.15, 1.05, 0.20, 0.88));
      push('gold', makeHipRoof(wx, y0 + 1.11, wz - 0.15, 1.68, 1.05, 0.48));
      push('redWall', makeBox(wx, y0 + 0.82, wz + 1.12, 0.95, 0.42, 0.52));
      push('grayRoof', makeHipRoof(wx, y0 + 1.03, wz + 1.12, 1.18, 0.68, 0.36));
      topY = y0 + 1.65;
      occR = 2.4;
    } else if (sid === 'pengdao' || sid === 'fanghu' || sid === 'haiyuekaijin') {
      topY = addCourtyard(wx, wz, y0, 2.25, 1.35, 0.74, 'gold', 'redWall', true, false);
      for (const sx of [-1.45, 1.45]) {
        push('redWall', makeCyl(wx + sx, y0 + 0.20, wz + 0.15, 0.38, 0.36, 0.65, 6));
        push('lantern', makeCyl(wx + sx, y0 + 0.45, wz + 0.15, 0.40, 0.40, 0.20, 6));
        push('gold', makeCyl(wx + sx, y0 + 0.85, wz + 0.15, 0.56, 0.04, 0.53, 6));
      }
      occR = 2.6;
    } else if (sid === 'shangaoshuichang' || sid === 'tongleyuan') {
      topY = addCourtyard(
        wx,
        wz,
        y0,
        2.45,
        1.35,
        0.85,
        sid === 'tongleyuan' ? 'green' : 'grayRoof',
        'redWall',
        true,
        false,
      );
      occR = 2.4;
    } else if (sid === 'shizilin') {
      push('plaster', makeBox(wx, y0 + 0.14, wz, 2.6, 0.28, 2.2));
      push('plaster', makeBox(wx - 0.45, y0 + 0.52, wz - 0.35, 1.35, 0.50, 0.75));
      push('lantern', makeBox(wx - 0.45, y0 + 0.50, wz - 0.35, 0.95, 0.20, 0.78));
      push('grayRoof', makeHipRoof(wx - 0.45, y0 + 0.77, wz - 0.35, 1.55, 0.92, 0.42));
      push('stone', makeCyl(wx + 0.65, y0 + 0.20, wz + 0.25, 0.68, 0.42, 0.85, 7));
      push('grayRoof', makeCyl(wx + 0.65, y0 + 1.05, wz + 0.25, 0.38, 0.04, 0.47, 6));
      topY = y0 + 1.58;
      occR = 2.4;
    } else if (sid === 'zhanshiyinglv') {
      push('redWall', makeBox(wx, y0 + 0.48, wz - 0.68, 2.15, 0.56, 0.88));
      push('lantern', makeBox(wx, y0 + 0.48, wz - 0.68, 1.65, 0.22, 0.91));
      push('green', makeHipRoof(wx, y0 + 0.76, wz - 0.68, 2.40, 1.08, 0.48));
      push('redWall', makeBox(wx, y0 + 0.62, wz + 0.75, 1.20, 0.78, 0.95));
      push('lantern', makeBox(wx, y0 + 0.56, wz + 0.75, 0.85, 0.28, 0.98));
      push('green', makeHipRoof(wx, y0 + 1.01, wz + 0.75, 1.48, 1.18, 0.42));
      push('redWall', makeBox(wx, y0 + 1.30, wz + 0.75, 0.85, 0.32, 0.70));
      push('green', makeHipRoof(wx, y0 + 1.46, wz + 0.75, 1.15, 0.94, 0.42));
      topY = y0 + 1.92;
      occR = 2.4;
    } else if (s.category === '西洋楼') {
      if (sid === 'wanhuazhen') {
        push('marble', makeCyl(wx, y0, wz, 1.05, 1.05, 0.36, 14));
        push('blue', makeCyl(wx, y0 + 0.36, wz, 0.32, 0.04, 0.59, 8));
        topY = y0 + 1.02;
      } else if (sid === 'haiyantang' || sid === 'dashuifa' || sid === 'xieqiqu' || sid === 'yuanyingguan') {
        const bw = sid === 'haiyantang' || sid === 'xieqiqu' ? 2.15 : 1.75;
        const bd = sid === 'haiyantang' || sid === 'xieqiqu' ? 1.10 : 0.95;
        const bh = 0.95;
        push('marble', makeBox(wx, y0 + 0.14, wz, bw + 0.45, 0.28, bd + 0.45));
        push('marble', makeBox(wx, y0 + 0.28 + bh * 0.5, wz, bw, bh, bd));
        push('lantern', makeBox(wx, y0 + 0.28 + bh * 0.48, wz, bw * 0.78, bh * 0.36, bd + 0.04));
        push(sid === 'dashuifa' ? 'marble' : 'blue', makeHipRoof(wx, y0 + 0.28 + bh, wz, bw + 0.18, bd + 0.18, 0.46));
        topY = y0 + 0.28 + bh + 0.52;
        if (sid === 'dashuifa' || sid === 'haiyantang') {
          fountainPositions.push(new THREE.Vector3(wx, y0 + 0.45, wz + 0.9));
        }
      } else if (sid === 'xianfashan') {
        push('redWall', makeCyl(wx, y0 + 1.85, wz, 0.45, 0.42, 0.55, 8));
        push('gold', makeCyl(wx, y0 + 2.40, wz, 0.65, 0.05, 0.45, 8));
        topY = y0 + 2.9;
      } else {
        push('marble', makeBox(wx, y0 + 0.42, wz, 1.30, 0.72, 0.85));
        push('lantern', makeBox(wx, y0 + 0.42, wz, 0.95, 0.28, 0.88));
        push('blue', makeHipRoof(wx, y0 + 0.78, wz, 1.48, 0.98, 0.36));
        topY = y0 + 1.18;
      }
      occR = 1.8;
    } else {
      topY = addCourtyard(wx, wz, y0, 1.95, 1.25, 0.62, 'grayRoof', 'redWall', false, false);
      occR = 2.0;
    }

    sceneAnchors[sid] = new THREE.Vector3(wx, topY + 0.38, wz);
    sceneHitBounds.push({ id: sid, x: wx, y: (y0 + topY) * 0.5, z: wz, r: occR * 0.9 });
    occupied.push({ x: wx, z: wz, r: occR });
    lanternPoints.push(new THREE.Vector3(wx, y0 + 0.72, wz));
  }

  // 园路 / 御道：仅在平滑程序化模式使用直连方砖路径，LOD 精细模式交由地形与台基衔接
  if (opts.roads !== false && !useLod) {
    const byGarden = new Map();
    for (const s of scenes) {
      if (s.status !== 'done') continue;
      if (!byGarden.has(s.garden)) byGarden.set(s.garden, []);
      byGarden.get(s.garden).push(s);
    }
    for (const arr of byGarden.values()) {
      for (let i = 0; i < arr.length - 1; i++) {
        const a = mapXZ(arr[i].x, arr[i].y);
        const b = mapXZ(arr[i + 1].x, arr[i + 1].y);
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        const len = Math.hypot(dx, dz);
        if (len < 1.6 || len > 14) continue;
        const ux = dx / len;
        const uz = dz / len;
        const ang = Math.atan2(ux, uz);
        const t0 = 1.15;
        const t1 = len - 1.15;
        if (t1 - t0 < 0.5) continue;
        const nSeg = Math.max(1, Math.ceil((t1 - t0) / 3.2));
        for (let k = 0; k < nSeg; k++) {
          const s0 = t0 + ((t1 - t0) * k) / nSeg;
          const s1 = t0 + ((t1 - t0) * (k + 1)) / nSeg;
          const sm = (s0 + s1) / 2;
          const mx = a.x + ux * sm;
          const mz = a.z + uz * sm;
          if (LAKES.some((lk) => pointInPoly(mx, mz, lk.pts))) continue; // 水面段不铺路，交给桥
          const y = baseYSimple(mx, mz);
          push('paving', makeBox(mx, y + 0.05, mz, 0.44, 0.06, s1 - s0 + 0.06, ang));
        }
      }
    }
  }

  // Merge geometry buckets into draw-call efficient meshes
  for (const [key, list] of Object.entries(buckets)) {
    if (list.length === 0) continue;
    const merged = mergeGeometries(list);
    const mesh = new THREE.Mesh(merged, mats[key]);
    const isOpen = key === 'openPlinth' || key === 'openBorder' || key === 'claimedBorder';
    mesh.castShadow = !isOpen && key !== 'lantern';
    mesh.receiveShadow = true;
    (isOpen ? openGroup : doneGroup).add(mesh);
  }

  // Additive lantern glow sprites for dusk/night warmth
  const glowTex = makeGlowTexture();
  const spriteMat = new THREE.SpriteMaterial({
    map: glowTex,
    color: 0xffc66e,
    transparent: true,
    opacity: 0.0,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  lanternSpriteGroup.userData.noGtao = true;
  for (const pt of lanternPoints) {
    const sp = new THREE.Sprite(spriteMat);
    sp.position.copy(pt);
    sp.scale.set(1.15, 1.15, 1);
    sp.userData.noGtao = true;
    lanternSpriteGroup.add(sp);
  }
  lanternSpriteGroup.visible = false;

  // Animated Imperial Boats (画舫)
  const boats = [];
  const boatHullMat = new THREE.MeshStandardMaterial({ color: 0x5c341d, roughness: 0.65 });
  const boatCanopyMat = new THREE.MeshStandardMaterial({ color: 0xb88022, roughness: 0.45 });
  const boatHullGeo = new THREE.BoxGeometry(0.24, 0.10, 0.68);
  const boatCanopyGeo = new THREE.BoxGeometry(0.18, 0.14, 0.36);

  BOAT_ROUTES.forEach((route, rIdx) => {
    const curvePts = route.map(([bx, bz]) => new THREE.Vector3(bx, 0.535, bz));
    const curve = new THREE.CatmullRomCurve3(curvePts, true, 'catmullrom', 0.5);
    const count = rIdx === 0 ? 3 : 2;
    for (let i = 0; i < count; i++) {
      const bGroup = new THREE.Group();
      const hull = new THREE.Mesh(boatHullGeo, boatHullMat);
      const canopy = new THREE.Mesh(boatCanopyGeo, boatCanopyMat);
      canopy.position.y = 0.10;
      const lantern = new THREE.Sprite(spriteMat);
      lantern.position.set(0, 0.24, 0.28);
      lantern.scale.set(0.52, 0.52, 1);
      lantern.userData.noGtao = true;
      bGroup.add(hull, canopy, lantern);
      boatsGroup.add(bGroup);
      boats.push({
        group: bGroup,
        curve,
        offset: i / count + rIdx * 0.13,
        speed: 0.011 + rIdx * 0.002,
      });
    }
  });

  // Animated Fountain Spray (大水法 & 海晏堂)
  const sprayCount = fountainPositions.length * 16;
  const sprayPos = new Float32Array(Math.max(1, sprayCount) * 3);
  const sprayGeo = new THREE.BufferGeometry();
  sprayGeo.setAttribute('position', new THREE.BufferAttribute(sprayPos, 3));
  const sprayMat = new THREE.PointsMaterial({
    color: 0xeef7ff,
    size: 0.18,
    transparent: true,
    opacity: 0.72,
    depthWrite: false,
  });
  const sprayPoints = new THREE.Points(sprayGeo, sprayMat);
  if (fountainPositions.length > 0) doneGroup.add(sprayPoints);

  // Subtle selection ring under selected scene
  const ringGeo = new THREE.RingGeometry(1.15, 1.42, 36);
  ringGeo.rotateX(-Math.PI / 2);
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0xa52a20,
    transparent: true,
    opacity: 0.88,
    side: THREE.DoubleSide,
  });
  const selectionRing = new THREE.Mesh(ringGeo, ringMat);
  selectionRing.visible = false;
  root.add(selectionRing);

  scene.add(root);

  let selectedId = null;

  function setNightFactor(nightFactor) {
    const n = Math.max(0, Math.min(1, nightFactor));
    mats.lantern.emissiveIntensity = 0.08 + n * 2.85;
    mats.claimedBorder.emissiveIntensity = 0.12 + n * 0.8;
    spriteMat.opacity = Math.max(0, (n - 0.18) / 0.82) * 0.48;
    lanternSpriteGroup.visible = n > 0.18;
    sprayMat.opacity = 0.75 - n * 0.35;
  }

  function setSelected(id) {
    selectedId = id;
    if (!id || !sceneAnchors[id]) {
      selectionRing.visible = false;
      return;
    }
    const hit = sceneHitBounds.find((h) => h.id === id);
    const slot = lodSlots.find((sl) => sl.id === id);
    const { x, z } = sceneAnchors[id];
    const baseY = slot ? slot.y : baseYSimple(x, z);
    selectionRing.position.set(x, baseY + 0.07, z);
    const sc = hit ? Math.max(0.85, hit.r * 0.78) : 1.0;
    selectionRing.scale.set(sc, 1, sc);
    selectionRing.visible = true;
  }

  function setShowBoats(on) {
    boatsGroup.visible = Boolean(on);
  }

  function setShowOpenPlinths(on) {
    openGroup.visible = Boolean(on);
  }

  function update(time) {
    // Boats cruise
    if (boatsGroup.visible) {
      for (const b of boats) {
        const rawU = (Math.max(0, time) * b.speed + b.offset) % 1.0;
        const u = Math.min(0.9999, rawU < 0 ? rawU + 1.0 : rawU);
        const pos = b.curve.getPointAt(u);
        const tangent = b.curve.getTangentAt(u);
        if (pos && tangent) {
          b.group.position.copy(pos);
          b.group.lookAt(pos.x + tangent.x, pos.y, pos.z + tangent.z);
        }
      }
    }

    // Fountain arcs
    if (fountainPositions.length > 0) {
      let idx = 0;
      for (let f = 0; f < fountainPositions.length; f++) {
        const origin = fountainPositions[f];
        for (let p = 0; p < 16; p++) {
          const phase = ((time * 1.15 + p / 16 + f * 0.3) % 1.0);
          const ang = (p / 16) * Math.PI * 2;
          const arcY = 4.0 * phase * (1.0 - phase) * 0.65;
          const rad = phase * 0.55;
          sprayPos[idx * 3] = origin.x + Math.cos(ang) * rad;
          sprayPos[idx * 3 + 1] = origin.y + arcY;
          sprayPos[idx * 3 + 2] = origin.z + Math.sin(ang) * rad;
          idx++;
        }
      }
      sprayGeo.attributes.position.needsUpdate = true;
    }

    // Gentle pulse on selection ring
    if (selectionRing.visible && selectedId) {
      ringMat.opacity = 0.55 + 0.35 * Math.sin(time * 3.2);
    }
  }

  return {
    group: root,
    lodGroup,
    lodSlots,
    sceneAnchors,
    sceneHitBounds,
    occupied,
    setNightFactor,
    setSelected,
    setShowBoats,
    setShowOpenPlinths,
    update,
  };
}
