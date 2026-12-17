import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CANALS, GARDEN_POLYS, ISLANDS, LAKES, mulberry32, pointInPoly } from './constants.js';
import { terrainHeightAt } from './skyWater.js';
import { makeSoftShadowTexture } from './materials.js';
import { makeLeafCardTextures } from './textures.js';

/**
 * Builds a merged multi-card foliage cluster with radial crown normals
 * and baked interior-to-tip AO vertex colors for continuous volumetric canopy shading.
 */
function makeLeafCardCluster(cards, crownCenter = [0, 0.54, 0]) {
  const parts = [];
  const dir = new THREE.Vector3();
  const up = new THREE.Vector3(0, 1, 0);
  const [ox, oy, oz] = crownCenter;

  for (const c of cards) {
    const g = new THREE.PlaneGeometry(c.w, c.h).toNonIndexed();
    g.rotateX(c.rx || 0);
    g.rotateY(c.ry || 0);
    g.rotateZ(c.rz || 0);
    g.translate(c.cx, c.cy, c.cz);

    const pos = g.attributes.position;
    const nrm = g.attributes.normal;
    const cols = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const vx = pos.getX(i);
      const vy = pos.getY(i);
      const vz = pos.getZ(i);
      dir.set(vx - ox, vy - oy, vz - oz);
      if (dir.lengthSq() < 1e-4) dir.set(0, 1, 0);
      else dir.normalize();
      dir.lerp(up, 0.36).normalize();
      nrm.setXYZ(i, dir.x, dir.y, dir.z);

      const hBoost = THREE.MathUtils.clamp((vy - c.cy) / Math.max(c.h, 0.1) + 0.5, 0, 1);
      const shade = c.ao * (0.86 + 0.24 * hBoost);
      cols[i * 3] = Math.min(1.16, shade * 1.02);
      cols[i * 3 + 1] = Math.min(1.16, shade);
      cols[i * 3 + 2] = Math.min(1.16, shade * 0.94);
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    parts.push(g);
  }
  return mergeGeometries(parts, false);
}

function makeBranchSegment(x0, y0, z0, x1, y1, z1, rBot, rTop) {
  const dx = x1 - x0;
  const dy = y1 - y0;
  const dz = z1 - z0;
  const len = Math.max(Math.hypot(dx, dy, dz), 0.01);
  const geo = new THREE.CylinderGeometry(rTop, rBot, len, 5).toNonIndexed();
  if (geo.attributes.uv) geo.deleteAttribute('uv');
  const dir = new THREE.Vector3(dx, dy, dz).normalize();
  const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  geo.applyQuaternion(quat);
  geo.translate((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5);
  return geo;
}

/**
 * Dense alpha-tested leaf-card Chinese woodland (~5,500 trees, lakeside willows,
 * courtyard-framing shrubs, and shallow-cove reeds) in 7 GPU draw calls.
 */
export function buildFoliage(scene, occupied, season, extraIslets = [], worldUniforms = null) {
  const rand = mulberry32(202608);
  const lakePolys = [...LAKES.map((l) => l.pts), ...CANALS];

  function inLakeOrCanal(tx, tz) {
    for (let i = 0; i < lakePolys.length; i++) {
      if (pointInPoly(tx, tz, lakePolys[i])) return true;
    }
    return false;
  }

  function findIsletAt(tx, tz) {
    for (let i = 0; i < ISLANDS.length; i++) {
      if (pointInPoly(tx, tz, ISLANDS[i].pts)) return ISLANDS[i];
    }
    for (let i = 0; i < extraIslets.length; i++) {
      if (pointInPoly(tx, tz, extraIslets[i].pts)) return extraIslets[i];
    }
    return null;
  }

  function isOutsideOccupied(tx, tz, occScale = 0.84) {
    for (let i = 0; i < occupied.length; i++) {
      const o = occupied[i];
      const rad = o.r * occScale;
      const dx = tx - o.x;
      const dz = tz - o.z;
      if (dx * dx + dz * dz < rad * rad) return false;
    }
    return true;
  }

  function isValidTree(tx, tz, occScale = 0.84) {
    if (inLakeOrCanal(tx, tz)) return false;
    return isOutsideOccupied(tx, tz, occScale);
  }

  const deciduousData = [];
  const pineData = [];
  const willowData = [];
  const shrubData = [];
  const reedData = [];

  // 1. Dense continuous Three Gardens woodland canopy (~2,600 trees)
  const placed = [];
  for (let attempt = 0; attempt < 4600 && placed.length < 2600; attempt++) {
    const cx = -42.0 + rand() * 86.0;
    const cz = -31.0 + rand() * 62.0;
    const inGarden = GARDEN_POLYS.some((poly) => pointInPoly(cx, cz, poly));
    if (!inGarden || !isValidTree(cx, cz, 0.84)) continue;

    const clusterN = 3 + Math.floor(rand() * 5);
    for (let k = 0; k < clusterN && placed.length < 2600; k++) {
      const tx = cx + (k === 0 ? 0 : (rand() - 0.5) * 2.5);
      const tz = cz + (k === 0 ? 0 : (rand() - 0.5) * 2.5);
      if (!GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
      if (!isValidTree(tx, tz, 0.84)) continue;

      let tooClose = false;
      for (let j = Math.max(0, placed.length - 96); j < placed.length; j++) {
        const dx = tx - placed[j].x;
        const dz = tz - placed[j].z;
        if (dx * dx + dz * dz < 0.22) {
          tooClose = true;
          break;
        }
      }
      if (tooClose) continue;

      placed.push({ x: tx, z: tz });
      const y = terrainHeightAt(tx, tz);
      const scale = 0.54 + rand() * 0.42;
      const isPine = rand() < 0.34;
      const seedIdx = Math.floor(rand() * 1000);
      if (isPine) {
        pineData.push({ x: tx, y, z: tz, scale, seedIdx });
      } else {
        deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
      }
    }
  }

  // 2. Surrounding Haidian countryside & West Hills foothills (~1,150 trees)
  for (let attempt = 0; attempt < 3400 && deciduousData.length + pineData.length < 3750; attempt++) {
    const tx = -95 + rand() * 184;
    const tz = -80 + rand() * 150;
    if (GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
    if (!isValidTree(tx, tz, 1.0)) continue;
    const y = terrainHeightAt(tx, tz);
    if (y > 14.5) continue;

    const scale = 0.72 + rand() * 0.62;
    const isPine = rand() < 0.46 || y > 2.2;
    const seedIdx = Math.floor(rand() * 1000);
    if (isPine) {
      pineData.push({ x: tx, y, z: tz, scale, seedIdx });
    } else {
      deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
    }
  }

  // 3. Lakeside & island weeping willows (~380 trees) + shallow reed clumps (~300 tufts)
  for (const lake of LAKES) {
    if (lake.id === 'xy_canal') continue;
    const lcx = lake.pts.reduce((a, p) => a + p[0], 0) / lake.pts.length;
    const lcz = lake.pts.reduce((a, p) => a + p[1], 0) / lake.pts.length;
    for (let i = 0; i < lake.pts.length; i++) {
      const p0 = lake.pts[i];
      const p1 = lake.pts[(i + 1) % lake.pts.length];
      const edgeLen = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
      const steps = Math.max(1, Math.min(4, Math.floor(edgeLen * 0.75)));
      for (let s = 0; s < steps; s++) {
        const t = (s + 0.15 + rand() * 0.7) / steps;
        const ex = p0[0] + (p1[0] - p0[0]) * t;
        const ez = p0[1] + (p1[1] - p0[1]) * t;
        const dx = ex - lcx;
        const dz = ez - lcz;
        const dLen = Math.max(Math.hypot(dx, dz), 0.1);

        // Shallow water reeds tucked right inside edge
        if (reedData.length < 320 && rand() < 0.55) {
          const rrx = ex - (dx / dLen) * (0.12 + rand() * 0.25);
          const rrz = ez - (dz / dLen) * (0.12 + rand() * 0.25);
          reedData.push({ x: rrx, y: 0.495, z: rrz, scale: 0.34 + rand() * 0.22, seedIdx: Math.floor(rand() * 1000) });
        }

        if (willowData.length >= 390 || rand() < 0.22) continue;
        const out = 0.28 + rand() * 0.62;
        const wx = ex + (dx / dLen) * out;
        const wz = ez + (dz / dLen) * out;
        if (!GARDEN_POLYS.some((poly) => pointInPoly(wx, wz, poly))) continue;
        if (!isValidTree(wx, wz, 0.80)) continue;
        let closeW = false;
        for (let j = Math.max(0, willowData.length - 30); j < willowData.length; j++) {
          if (Math.hypot(wx - willowData[j].x, wz - willowData[j].z) < 0.58) {
            closeW = true;
            break;
          }
        }
        if (closeW) continue;
        const y = Math.max(0.51, terrainHeightAt(wx, wz));
        willowData.push({ x: wx, y, z: wz, scale: 0.52 + rand() * 0.30, seedIdx: Math.floor(rand() * 1000) });
      }
    }
  }
  for (const isl of ISLANDS) {
    for (let i = 0; i < isl.pts.length && willowData.length < 440; i += 3) {
      const [px, pz] = isl.pts[i];
      const wx = isl.cx + (px - isl.cx) * 0.89;
      const wz = isl.cz + (pz - isl.cz) * 0.89;
      if (isOutsideOccupied(wx, wz, 0.72)) {
        willowData.push({ x: wx, y: isl.y, z: wz, scale: 0.44 + rand() * 0.22, seedIdx: Math.floor(rand() * 1000) });
      }
      if (reedData.length < 420 && i % 6 === 0) {
        const rrx = isl.cx + (px - isl.cx) * 1.07;
        const rrz = isl.cz + (pz - isl.cz) * 1.07;
        reedData.push({ x: rrx, y: 0.495, z: rrz, scale: 0.32 + rand() * 0.18, seedIdx: Math.floor(rand() * 1000) });
      }
    }
  }
  for (const isl of extraIslets) {
    let addedW = 0;
    for (let i = 0; i < isl.pts.length && willowData.length < 490; i += 3) {
      const [px, pz] = isl.pts[i];
      const wx = isl.cx + (px - isl.cx) * 0.90;
      const wz = isl.cz + (pz - isl.cz) * 0.90;
      if (addedW < 3 && isOutsideOccupied(wx, wz, 0.70) && rand() < 0.55) {
        willowData.push({ x: wx, y: isl.y, z: wz, scale: 0.38 + rand() * 0.18, seedIdx: Math.floor(rand() * 1000) });
        addedW++;
      }
      if (reedData.length < 480 && i % 6 === 0) {
        const rrx = isl.cx + (px - isl.cx) * 1.06;
        const rrz = isl.cz + (pz - isl.cz) * 1.06;
        reedData.push({ x: rrx, y: 0.495, z: rrz, scale: 0.30 + rand() * 0.18, seedIdx: Math.floor(rand() * 1000) });
      }
    }
  }

  // 4. Courtyard-framing low garden shrubs nestled tightly around foundation corners (~1,280 bushes)
  for (const o of occupied) {
    const nShrub = 10 + Math.floor(rand() * 6);
    for (let k = 0; k < nShrub && shrubData.length < 1320; k++) {
      const ang = (k / nShrub) * Math.PI * 2 + (rand() - 0.5) * 0.42;
      const rad = o.r * (0.78 + rand() * 0.52);
      const sx = o.x + Math.cos(ang) * rad;
      const sz = o.z + Math.sin(ang) * rad;
      if (!GARDEN_POLYS.some((poly) => pointInPoly(sx, sz, poly))) continue;
      const isletHit = findIsletAt(sx, sz);
      if (inLakeOrCanal(sx, sz) && !isletHit) continue;
      let clipsOther = false;
      for (let i = 0; i < occupied.length; i++) {
        const other = occupied[i];
        if (other === o) continue;
        const rr = other.r * 0.80;
        const dx = sx - other.x;
        const dz = sz - other.z;
        if (dx * dx + dz * dz < rr * rr) {
          clipsOther = true;
          break;
        }
      }
      if (clipsOther) continue;
      const sy = isletHit ? isletHit.y : Math.max(0.51, terrainHeightAt(sx, sz));
      shrubData.push({ x: sx, y: sy, z: sz, scale: 0.38 + rand() * 0.30, seedIdx: Math.floor(rand() * 1000) });
    }
  }

  const leafTex = makeLeafCardTextures();
  const totalTrunked = deciduousData.length + pineData.length + willowData.length;

  // Shared forked trunk geometry (keeps solid GTAO)
  const trunkGeo = mergeGeometries(
    [
      makeBranchSegment(0, 0, 0, 0, 0.36, 0, 0.068, 0.042),
      makeBranchSegment(0, 0.27, 0, 0.12, 0.48, 0.05, 0.032, 0.014),
      makeBranchSegment(0, 0.25, 0, -0.11, 0.46, -0.06, 0.030, 0.014),
    ],
    false,
  );
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x4b3828, roughness: 0.92, metalness: 0.0 });
  const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, totalTrunked);
  trunkInst.castShadow = true;
  trunkInst.receiveShadow = true;

  // Archetype 1: Broadleaf crossed leaf-card crown (11 cards = 22 tris/tree)
  const decGeo = makeLeafCardCluster(
    [
      { cx: 0.0, cy: 0.56, cz: 0.0, w: 0.72, h: 0.62, rx: 0, ry: 0.2, rz: 0.1, ao: 0.85 },
      { cx: 0.0, cy: 0.56, cz: 0.0, w: 0.72, h: 0.62, rx: 0, ry: 1.77, rz: -0.1, ao: 0.88 },
      { cx: 0.0, cy: 0.64, cz: 0.0, w: 0.76, h: 0.74, rx: -Math.PI * 0.42, ry: 0.5, rz: 0, ao: 1.06 },
      { cx: 0.16, cy: 0.52, cz: 0.12, w: 0.56, h: 0.48, rx: 0.35, ry: 0.9, rz: 0.2, ao: 0.95 },
      { cx: -0.16, cy: 0.50, cz: -0.12, w: 0.56, h: 0.48, rx: -0.35, ry: 2.1, rz: -0.2, ao: 0.92 },
      { cx: -0.15, cy: 0.53, cz: 0.15, w: 0.52, h: 0.46, rx: 0.3, ry: -0.7, rz: 0.15, ao: 0.96 },
      { cx: 0.15, cy: 0.51, cz: -0.15, w: 0.52, h: 0.46, rx: -0.3, ry: 0.6, rz: -0.15, ao: 0.90 },
      { cx: 0.04, cy: 0.72, cz: -0.03, w: 0.58, h: 0.52, rx: -Math.PI * 0.46, ry: 1.2, rz: 0, ao: 1.12 },
      { cx: 0.0, cy: 0.42, cz: 0.0, w: 0.64, h: 0.54, rx: Math.PI * 0.46, ry: 0.4, rz: 0, ao: 0.68 },
      { cx: 0.08, cy: 0.62, cz: 0.07, w: 0.48, h: 0.46, rx: 0.25, ry: 2.4, rz: 0.3, ao: 1.02 },
      { cx: -0.08, cy: 0.62, cz: -0.07, w: 0.48, h: 0.46, rx: -0.25, ry: 0.8, rz: -0.3, ao: 1.00 },
    ],
    [0, 0.54, 0],
  );

  // Archetype 2: Tiered ancient Chinese pine (9 tiered spreading needle-spray cards = 18 tris/tree)
  const pineGeo = makeLeafCardCluster(
    [
      { cx: 0.0, cy: 0.42, cz: 0.0, w: 0.84, h: 0.78, rx: -Math.PI * 0.47, ry: 0.2, rz: 0, ao: 0.78 },
      { cx: 0.0, cy: 0.43, cz: 0.0, w: 0.78, h: 0.36, rx: 0.15, ry: 0.8, rz: 0, ao: 0.74 },
      { cx: 0.10, cy: 0.57, cz: -0.06, w: 0.72, h: 0.68, rx: -Math.PI * 0.46, ry: 1.1, rz: 0.08, ao: 0.92 },
      { cx: 0.10, cy: 0.58, cz: -0.06, w: 0.68, h: 0.32, rx: -0.1, ry: 2.2, rz: 0, ao: 0.86 },
      { cx: -0.08, cy: 0.71, cz: 0.06, w: 0.58, h: 0.56, rx: -Math.PI * 0.48, ry: 2.1, rz: -0.06, ao: 1.04 },
      { cx: -0.08, cy: 0.72, cz: 0.06, w: 0.54, h: 0.28, rx: 0.12, ry: 0.4, rz: 0, ao: 0.98 },
      { cx: 0.02, cy: 0.84, cz: 0.0, w: 0.44, h: 0.42, rx: -Math.PI * 0.49, ry: 0.7, rz: 0, ao: 1.12 },
      { cx: 0.0, cy: 0.64, cz: 0.0, w: 0.62, h: 0.44, rx: 0.08, ry: 1.5, rz: 0, ao: 0.90 },
      { cx: 0.0, cy: 0.64, cz: 0.0, w: 0.62, h: 0.44, rx: -0.08, ry: -0.1, rz: 0, ao: 0.88 },
    ],
    [0, 0.60, 0],
  );

  // Archetype 3: Lakeside weeping willow (9 arched crown + hanging curtains = 18 tris/tree)
  const willowGeo = makeLeafCardCluster(
    [
      { cx: 0.0, cy: 0.66, cz: 0.0, w: 0.72, h: 0.68, rx: -Math.PI * 0.45, ry: 0.3, rz: 0, ao: 1.08 },
      { cx: 0.0, cy: 0.48, cz: 0.18, w: 0.62, h: 0.64, rx: 0.16, ry: 0.0, rz: 0, ao: 0.92 },
      { cx: 0.0, cy: 0.48, cz: -0.18, w: 0.62, h: 0.64, rx: -0.16, ry: Math.PI, rz: 0, ao: 0.88 },
      { cx: 0.18, cy: 0.48, cz: 0.0, w: 0.62, h: 0.64, rx: 0.16, ry: Math.PI * 0.5, rz: 0, ao: 0.94 },
      { cx: -0.18, cy: 0.48, cz: 0.0, w: 0.62, h: 0.64, rx: 0.16, ry: -Math.PI * 0.5, rz: 0, ao: 0.90 },
      { cx: 0.12, cy: 0.44, cz: 0.12, w: 0.54, h: 0.62, rx: 0.14, ry: Math.PI * 0.25, rz: 0, ao: 0.96 },
      { cx: -0.12, cy: 0.44, cz: -0.12, w: 0.54, h: 0.62, rx: 0.14, ry: -Math.PI * 0.75, rz: 0, ao: 0.86 },
      { cx: 0.0, cy: 0.52, cz: 0.0, w: 0.58, h: 0.58, rx: 0, ry: 0.8, rz: 0, ao: 0.74 },
      { cx: 0.0, cy: 0.52, cz: 0.0, w: 0.58, h: 0.58, rx: 0, ry: 2.4, rz: 0, ao: 0.74 },
    ],
    [0, 0.54, 0],
  );

  // Archetype 4: Low garden shrubs (5 crossed cards = 10 tris/shrub)
  const shrubGeo = makeLeafCardCluster(
    [
      { cx: 0.0, cy: 0.16, cz: 0.0, w: 0.56, h: 0.36, rx: 0, ry: 0.2, rz: 0, ao: 0.88 },
      { cx: 0.0, cy: 0.16, cz: 0.0, w: 0.56, h: 0.36, rx: 0, ry: 1.77, rz: 0, ao: 0.88 },
      { cx: 0.0, cy: 0.24, cz: 0.0, w: 0.58, h: 0.52, rx: -Math.PI * 0.45, ry: 0.7, rz: 0, ao: 1.06 },
      { cx: 0.12, cy: 0.14, cz: 0.08, w: 0.42, h: 0.30, rx: 0.3, ry: 0.9, rz: 0, ao: 0.94 },
      { cx: -0.12, cy: 0.14, cz: -0.08, w: 0.42, h: 0.30, rx: -0.3, ry: 2.3, rz: 0, ao: 0.92 },
    ],
    [0, 0.15, 0],
  );

  // Archetype 5: Shallow-cove lakeside reeds (3 crossed vertical cards = 6 tris/tuft)
  const reedGeo = makeLeafCardCluster(
    [
      { cx: 0.0, cy: 0.18, cz: 0.0, w: 0.44, h: 0.38, rx: 0, ry: 0.0, rz: 0, ao: 0.96 },
      { cx: 0.0, cy: 0.18, cz: 0.0, w: 0.44, h: 0.38, rx: 0, ry: Math.PI / 3, rz: 0, ao: 0.94 },
      { cx: 0.0, cy: 0.18, cz: 0.0, w: 0.44, h: 0.38, rx: 0, ry: (2 * Math.PI) / 3, rz: 0, ao: 0.98 },
    ],
    [0, 0.16, 0],
  );

  function attachWindShader(mat, amp, freq, key) {
    if (!worldUniforms || !worldUniforms.uTime) return;
    mat.customProgramCacheKey = () => key;
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uYmyTime = worldUniforms.uTime;
      shader.vertexShader = shader.vertexShader
        .replace(
          '#include <common>',
          /* glsl */ `
          #include <common>
          uniform float uYmyTime;
          `,
        )
        .replace(
          '#include <begin_vertex>',
          /* glsl */ `
          #include <begin_vertex>
          vec3 ymyInstPos = vec3(0.0);
          #ifdef USE_INSTANCING
            ymyInstPos = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]);
          #endif
          float ymyWPhase = ymyInstPos.x * 0.22 + ymyInstPos.z * 0.19 + position.y * 2.4;
          float ymySway = smoothstep(0.08, 0.72, position.y);
          float ymyGust = 0.72 + 0.28 * sin(uYmyTime * 0.45 + ymyInstPos.x * 0.06 - ymyInstPos.z * 0.05);
          transformed.x += sin(uYmyTime * ${freq.toFixed(2)} + ymyWPhase) * ${amp.toFixed(4)} * ymySway * ymyGust;
          transformed.z += cos(uYmyTime * ${(freq * 0.83).toFixed(2)} + ymyWPhase * 1.15) * ${(amp * 0.75).toFixed(4)} * ymySway * ymyGust;
          `,
        );
    };
    mat.needsUpdate = true;
  }

  function mkCardInst(geo, tex, count, windSpec) {
    const mat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      map: tex,
      alphaTest: 0.36,
      side: THREE.DoubleSide,
      vertexColors: true,
      roughness: 0.86,
      metalness: 0.0,
      envMapIntensity: 0.72,
    });
    if (windSpec) attachWindShader(mat, windSpec.amp, windSpec.freq, windSpec.key);
    const depthMat = new THREE.MeshDepthMaterial({
      depthPacking: THREE.RGBADepthPacking,
      map: tex,
      alphaTest: 0.36,
    });
    const inst = new THREE.InstancedMesh(geo, mat, count);
    inst.customDepthMaterial = depthMat;
    inst.castShadow = true;
    inst.receiveShadow = true;
    inst.userData.noGtao = true;
    return { inst, mat, depthMat };
  }

  const dec = mkCardInst(decGeo, leafTex.broadleafTex, deciduousData.length, { amp: 0.032, freq: 1.65, key: 'ymy-wind-dec' });
  const pine = mkCardInst(pineGeo, leafTex.pineTex, pineData.length, { amp: 0.016, freq: 1.25, key: 'ymy-wind-pine' });
  const willow = mkCardInst(willowGeo, leafTex.willowTex, willowData.length, { amp: 0.055, freq: 1.95, key: 'ymy-wind-willow' });
  const shrub = mkCardInst(shrubGeo, leafTex.broadleafTex, shrubData.length, { amp: 0.014, freq: 1.85, key: 'ymy-wind-shrub' });
  const reed = mkCardInst(reedGeo, leafTex.reedTex, reedData.length, { amp: 0.048, freq: 2.45, key: 'ymy-wind-reed' });

  // Soft ground contact-AO discs under all trees & willows
  const shadowTex = makeSoftShadowTexture();
  const shadowGeo = new THREE.PlaneGeometry(1.18, 1.18);
  shadowGeo.rotateX(-Math.PI / 2);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: shadowTex,
    transparent: true,
    opacity: 0.42,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });
  const shadowInst = new THREE.InstancedMesh(shadowGeo, shadowMat, totalTrunked);
  shadowInst.receiveShadow = false;
  shadowInst.castShadow = false;
  shadowInst.userData.noGtao = true;

  const dummy = new THREE.Object3D();
  const shadowDummy = new THREE.Object3D();
  let tIdx = 0;

  const placeTreeList = (list, inst, yStretchBase, yStretchVar) => {
    list.forEach((t, i) => {
      dummy.position.set(t.x, t.y, t.z);
      dummy.rotation.set(0, (t.seedIdx % 628) * 0.01, 0);
      dummy.scale.set(t.scale, t.scale * (yStretchBase + (t.seedIdx % 25) * yStretchVar), t.scale);
      dummy.updateMatrix();
      inst.setMatrixAt(i, dummy.matrix);
      trunkInst.setMatrixAt(tIdx, dummy.matrix);

      shadowDummy.position.set(t.x, t.y + 0.028, t.z);
      shadowDummy.rotation.set(0, 0, 0);
      shadowDummy.scale.set(t.scale * 1.15, 1, t.scale * 1.15);
      shadowDummy.updateMatrix();
      shadowInst.setMatrixAt(tIdx, shadowDummy.matrix);
      tIdx++;
    });
  };

  placeTreeList(deciduousData, dec.inst, 0.90, 0.01);
  placeTreeList(pineData, pine.inst, 1.00, 0.012);
  placeTreeList(willowData, willow.inst, 0.94, 0.008);

  shrubData.forEach((s, i) => {
    dummy.position.set(s.x, s.y - 0.01, s.z);
    dummy.rotation.set(0, (s.seedIdx % 628) * 0.01, 0);
    dummy.scale.set(s.scale, s.scale * (0.85 + (s.seedIdx % 18) * 0.012), s.scale);
    dummy.updateMatrix();
    shrub.inst.setMatrixAt(i, dummy.matrix);
  });

  reedData.forEach((r, i) => {
    dummy.position.set(r.x, r.y, r.z);
    dummy.rotation.set(0, (r.seedIdx % 628) * 0.01, 0);
    dummy.scale.set(r.scale, r.scale * (0.88 + (r.seedIdx % 20) * 0.012), r.scale);
    dummy.updateMatrix();
    reed.inst.setMatrixAt(i, dummy.matrix);
  });

  trunkInst.instanceMatrix.needsUpdate = true;
  dec.inst.instanceMatrix.needsUpdate = true;
  pine.inst.instanceMatrix.needsUpdate = true;
  willow.inst.instanceMatrix.needsUpdate = true;
  shrub.inst.instanceMatrix.needsUpdate = true;
  reed.inst.instanceMatrix.needsUpdate = true;
  shadowInst.instanceMatrix.needsUpdate = true;

  const group = new THREE.Group();
  group.name = 'ThreeGardens_Foliage';
  group.add(shadowInst, trunkInst, dec.inst, pine.inst, willow.inst, shrub.inst, reed.inst);
  scene.add(group);

  const WILLOW_PALETTES = {
    autumn: [0xa69b3a, 0x8f8a36, 0xb89c3c, 0x767c35],
    spring: [0x82b349, 0x96c056, 0x6ea040, 0xa5c860],
    summer: [0x4c833a, 0x5b9444, 0x3f7230, 0x68a14c],
    winter: [0x7b8075, 0x93988e, 0xb8c1c5, 0x6d7369],
  };

  const REED_PALETTES = {
    autumn: [0x9f8b52, 0x8d7b47, 0xb09a5c],
    spring: [0x6e9146, 0x7ea052, 0x5f823c],
    summer: [0x4a7635, 0x56843d, 0x3e662b],
    winter: [0x8e8673, 0xa29a86, 0xbec4c7],
  };

  function setSeason(nextSeason) {
    const decColors = nextSeason.deciduousPalette.map((hx) => new THREE.Color(hx));
    const pineColors = nextSeason.pinePalette.map((hx) => new THREE.Color(hx));
    const willowColors = (WILLOW_PALETTES[nextSeason.id] || WILLOW_PALETTES.autumn).map((hx) => new THREE.Color(hx));
    const reedColors = (REED_PALETTES[nextSeason.id] || REED_PALETTES.autumn).map((hx) => new THREE.Color(hx));
    const gardenBase = new THREE.Color(nextSeason.landGarden);

    for (let i = 0; i < deciduousData.length; i++) {
      dec.inst.setColorAt(i, decColors[deciduousData[i].seedIdx % decColors.length]);
    }
    for (let i = 0; i < pineData.length; i++) {
      pine.inst.setColorAt(i, pineColors[pineData[i].seedIdx % pineColors.length]);
    }
    for (let i = 0; i < willowData.length; i++) {
      willow.inst.setColorAt(i, willowColors[willowData[i].seedIdx % willowColors.length]);
    }
    const tmpCol = new THREE.Color();
    for (let i = 0; i < shrubData.length; i++) {
      const idx = shrubData[i].seedIdx;
      const accent = decColors[idx % decColors.length];
      tmpCol.copy(gardenBase).lerp(accent, nextSeason.id === 'winter' ? 0.35 : 0.42);
      shrub.inst.setColorAt(i, tmpCol);
    }
    for (let i = 0; i < reedData.length; i++) {
      reed.inst.setColorAt(i, reedColors[reedData[i].seedIdx % reedColors.length]);
    }

    if (dec.inst.instanceColor) dec.inst.instanceColor.needsUpdate = true;
    if (pine.inst.instanceColor) pine.inst.instanceColor.needsUpdate = true;
    if (willow.inst.instanceColor) willow.inst.instanceColor.needsUpdate = true;
    if (shrub.inst.instanceColor) shrub.inst.instanceColor.needsUpdate = true;
    if (reed.inst.instanceColor) reed.inst.instanceColor.needsUpdate = true;
    shadowMat.opacity = nextSeason.id === 'winter' ? 0.28 : 0.42;
  }

  setSeason(season);

  return {
    group,
    setSeason,
    dispose() {
      leafTex.broadleafTex.dispose();
      leafTex.pineTex.dispose();
      leafTex.willowTex.dispose();
      leafTex.reedTex.dispose();
      shadowTex.dispose();
      dec.depthMat.dispose();
      pine.depthMat.dispose();
      willow.depthMat.dispose();
      shrub.depthMat.dispose();
      reed.depthMat.dispose();
    },
  };
}
