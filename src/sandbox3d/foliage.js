import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CANALS, GARDEN_POLYS, ISLANDS, LAKES, mulberry32, pointInPoly } from './constants.js';
import { terrainHeightAt } from './skyWater.js';
import { makeSoftShadowTexture } from './materials.js';

/**
 * Generates an irregular smooth-shaded foliage cluster with baked top-sun / bottom-AO vertex colors.
 */
function makeOrganicBlob(cx, cy, cz, rx, ry, rz, seed, segW = 8, segH = 6) {
  const geo = new THREE.SphereGeometry(1, segW, segH).toNonIndexed();
  if (geo.attributes.uv) geo.deleteAttribute('uv');
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const vx = pos.getX(i);
    const vy = pos.getY(i);
    const vz = pos.getZ(i);
    const wobble =
      1.0 +
      0.16 * Math.sin(vx * 3.7 + seed * 1.3) * Math.cos(vy * 3.3 - seed * 0.9) +
      0.10 * Math.cos(vz * 4.9 + vx * 2.1 + seed);
    pos.setXYZ(i, cx + vx * rx * wobble, cy + vy * ry * wobble, cz + vz * rz * wobble);
  }
  geo.computeVertexNormals();

  let minY = Infinity;
  let maxY = -Infinity;
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i);
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  const spanY = Math.max(maxY - minY, 0.01);
  const colors = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    const hFrac = THREE.MathUtils.clamp((pos.getY(i) - minY) / spanY, 0, 1);
    const rDist = Math.hypot(pos.getX(i) - cx, pos.getZ(i) - cz) / Math.max(rx, rz, 0.01);
    const ao = 0.56 + 0.52 * Math.pow(hFrac, 0.85) + 0.08 * THREE.MathUtils.clamp(rDist, 0, 1);
    colors[i * 3] = Math.min(1.12, ao * 1.03);
    colors[i * 3 + 1] = Math.min(1.12, ao);
    colors[i * 3 + 2] = Math.min(1.12, ao * 0.93);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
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
 * Instanced organic Chinese garden trees (broadleaf, tiered ancient pines, lakeside willows,
 * courtyard-framing shrubs) with seasonal palettes and soft ground contact shadows.
 */
export function buildFoliage(scene, occupied, season) {
  const rand = mulberry32(202608);
  const lakePolys = [...LAKES.map((l) => l.pts), ...CANALS];

  function inLakeOrCanal(tx, tz) {
    for (let i = 0; i < lakePolys.length; i++) {
      if (pointInPoly(tx, tz, lakePolys[i])) return true;
    }
    return false;
  }

  function isValidTree(tx, tz, occScale = 0.88) {
    if (inLakeOrCanal(tx, tz)) return false;
    for (let i = 0; i < occupied.length; i++) {
      const o = occupied[i];
      const rad = o.r * occScale;
      const dx = tx - o.x;
      const dz = tz - o.z;
      if (dx * dx + dz * dz < rad * rad) return false;
    }
    return true;
  }

  const deciduousData = [];
  const pineData = [];
  const willowData = [];
  const shrubData = [];

  // 1. Dense scenic courtyard & woodland clusters inside the Three Gardens (~1,420 trees)
  const placed = [];
  for (let attempt = 0; attempt < 2600 && placed.length < 1420; attempt++) {
    const cx = -41.5 + rand() * 85.0;
    const cz = -30.5 + rand() * 61.0;
    const inGarden = GARDEN_POLYS.some((poly) => pointInPoly(cx, cz, poly));
    if (!inGarden || !isValidTree(cx, cz, 0.88)) continue;

    const clusterN = 2 + Math.floor(rand() * 4);
    for (let k = 0; k < clusterN && placed.length < 1420; k++) {
      const tx = cx + (k === 0 ? 0 : (rand() - 0.5) * 2.3);
      const tz = cz + (k === 0 ? 0 : (rand() - 0.5) * 2.3);
      if (!GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
      if (!isValidTree(tx, tz, 0.88)) continue;

      let tooClose = false;
      for (let j = Math.max(0, placed.length - 85); j < placed.length; j++) {
        const dx = tx - placed[j].x;
        const dz = tz - placed[j].z;
        if (dx * dx + dz * dz < 0.38) {
          tooClose = true;
          break;
        }
      }
      if (tooClose) continue;

      placed.push({ x: tx, z: tz });
      const y = terrainHeightAt(tx, tz);
      const scale = 0.44 + rand() * 0.34;
      const isPine = rand() < 0.35;
      const seedIdx = Math.floor(rand() * 1000);
      if (isPine) {
        pineData.push({ x: tx, y, z: tz, scale, seedIdx });
      } else {
        deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
      }
    }
  }

  // 2. Surrounding Haidian countryside & West Hills foothills (~760 trees)
  for (let attempt = 0; attempt < 2300 && deciduousData.length + pineData.length < 2180; attempt++) {
    const tx = -92 + rand() * 176;
    const tz = -76 + rand() * 144;
    if (GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
    if (!isValidTree(tx, tz, 1.0)) continue;
    const y = terrainHeightAt(tx, tz);
    if (y > 14.0) continue;

    const scale = 0.64 + rand() * 0.54;
    const isPine = rand() < 0.46 || y > 2.2;
    const seedIdx = Math.floor(rand() * 1000);
    if (isPine) {
      pineData.push({ x: tx, y, z: tz, scale, seedIdx });
    } else {
      deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
    }
  }

  // 3. Lakeside weeping willows framing main lakes & islands (~260 trees)
  for (const lake of LAKES) {
    const lcx = lake.pts.reduce((a, p) => a + p[0], 0) / lake.pts.length;
    const lcz = lake.pts.reduce((a, p) => a + p[1], 0) / lake.pts.length;
    for (let i = 0; i < lake.pts.length && willowData.length < 280; i++) {
      const p0 = lake.pts[i];
      const p1 = lake.pts[(i + 1) % lake.pts.length];
      const edgeLen = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
      const steps = Math.max(1, Math.min(4, Math.floor(edgeLen * 0.55)));
      for (let s = 0; s < steps && willowData.length < 280; s++) {
        if (rand() < 0.25) continue;
        const t = (s + 0.2 + rand() * 0.6) / steps;
        const ex = p0[0] + (p1[0] - p0[0]) * t;
        const ez = p0[1] + (p1[1] - p0[1]) * t;
        const dx = ex - lcx;
        const dz = ez - lcz;
        const dLen = Math.max(Math.hypot(dx, dz), 0.1);
        const out = 0.35 + rand() * 0.55;
        const wx = ex + (dx / dLen) * out;
        const wz = ez + (dz / dLen) * out;
        if (!GARDEN_POLYS.some((poly) => pointInPoly(wx, wz, poly))) continue;
        if (!isValidTree(wx, wz, 0.84)) continue;
        let closeW = false;
        for (let j = Math.max(0, willowData.length - 24); j < willowData.length; j++) {
          if (Math.hypot(wx - willowData[j].x, wz - willowData[j].z) < 0.78) {
            closeW = true;
            break;
          }
        }
        if (closeW) continue;
        const y = Math.max(0.51, terrainHeightAt(wx, wz));
        willowData.push({ x: wx, y, z: wz, scale: 0.48 + rand() * 0.26, seedIdx: Math.floor(rand() * 1000) });
      }
    }
  }
  for (const isl of ISLANDS) {
    const nPts = isl.pts.length;
    for (let i = 0; i < nPts && willowData.length < 300; i += 3) {
      const [px, pz] = isl.pts[i];
      const wx = isl.cx + (px - isl.cx) * 0.88;
      const wz = isl.cz + (pz - isl.cz) * 0.88;
      if (!isValidTree(wx, wz, 0.76)) continue;
      willowData.push({ x: wx, y: isl.y, z: wz, scale: 0.42 + rand() * 0.20, seedIdx: Math.floor(rand() * 1000) });
    }
  }

  // 4. Courtyard-framing low garden shrubs nestled around building perimeters (~920 bushes)
  for (const o of occupied) {
    const nShrub = 7 + Math.floor(rand() * 6);
    for (let k = 0; k < nShrub && shrubData.length < 960; k++) {
      const ang = (k / nShrub) * Math.PI * 2 + (rand() - 0.5) * 0.45;
      const rad = o.r * (0.94 + rand() * 0.52);
      const sx = o.x + Math.cos(ang) * rad;
      const sz = o.z + Math.sin(ang) * rad;
      if (!GARDEN_POLYS.some((poly) => pointInPoly(sx, sz, poly))) continue;
      if (inLakeOrCanal(sx, sz)) continue;
      let clipsOther = false;
      for (let i = 0; i < occupied.length; i++) {
        const other = occupied[i];
        if (other === o) continue;
        const rr = other.r * 0.88;
        const dx = sx - other.x;
        const dz = sz - other.z;
        if (dx * dx + dz * dz < rr * rr) {
          clipsOther = true;
          break;
        }
      }
      if (clipsOther) continue;
      let sy = Math.max(0.51, terrainHeightAt(sx, sz));
      for (const isl of ISLANDS) {
        if (pointInPoly(sx, sz, isl.pts)) {
          sy = isl.y;
          break;
        }
      }
      shrubData.push({ x: sx, y: sy, z: sz, scale: 0.34 + rand() * 0.26, seedIdx: Math.floor(rand() * 1000) });
    }
  }

  const totalTrunked = deciduousData.length + pineData.length + willowData.length;

  // Shared forked trunk geometry
  const trunkGeo = mergeGeometries(
    [
      makeBranchSegment(0, 0, 0, 0, 0.34, 0, 0.068, 0.042),
      makeBranchSegment(0, 0.26, 0, 0.11, 0.46, 0.05, 0.032, 0.014),
      makeBranchSegment(0, 0.24, 0, -0.10, 0.44, -0.06, 0.030, 0.014),
    ],
    false,
  );
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x4b3828, roughness: 0.92, metalness: 0.0 });
  const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, totalTrunked);
  trunkInst.castShadow = true;
  trunkInst.receiveShadow = true;

  // Archetype 1: Multi-cluster broadleaf garden tree
  const decGeo = mergeGeometries(
    [
      makeOrganicBlob(0.0, 0.56, 0.0, 0.30, 0.24, 0.29, 1.1, 8, 6),
      makeOrganicBlob(0.18, 0.50, 0.09, 0.23, 0.19, 0.22, 2.7, 7, 5),
      makeOrganicBlob(-0.17, 0.48, -0.08, 0.22, 0.19, 0.21, 4.3, 7, 5),
      makeOrganicBlob(0.03, 0.68, -0.05, 0.21, 0.18, 0.20, 5.9, 7, 5),
      makeOrganicBlob(-0.08, 0.54, 0.17, 0.20, 0.17, 0.19, 7.2, 7, 5),
    ],
    false,
  );
  const decMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    vertexColors: true,
    roughness: 0.88,
    metalness: 0.0,
  });
  const decInst = new THREE.InstancedMesh(decGeo, decMat, deciduousData.length);
  decInst.castShadow = true;
  decInst.receiveShadow = true;

  // Archetype 2: Tiered ancient Chinese pine (flat-topped spreading bough pads)
  const pineGeo = mergeGeometries(
    [
      makeOrganicBlob(0.0, 0.44, 0.0, 0.34, 0.11, 0.32, 8.1, 8, 5),
      makeOrganicBlob(0.12, 0.58, -0.07, 0.28, 0.10, 0.26, 9.4, 8, 5),
      makeOrganicBlob(-0.10, 0.70, 0.08, 0.24, 0.09, 0.22, 11.2, 7, 5),
      makeOrganicBlob(0.02, 0.82, 0.0, 0.16, 0.08, 0.16, 13.7, 7, 5),
    ],
    false,
  );
  const pineMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    vertexColors: true,
    roughness: 0.88,
    metalness: 0.0,
  });
  const pineInst = new THREE.InstancedMesh(pineGeo, pineMat, pineData.length);
  pineInst.castShadow = true;
  pineInst.receiveShadow = true;

  // Archetype 3: Lakeside weeping willow (arched crown + drooping curtains)
  const willowGeo = mergeGeometries(
    [
      makeOrganicBlob(0.0, 0.60, 0.0, 0.30, 0.18, 0.30, 15.1, 8, 5),
      makeOrganicBlob(0.18, 0.42, 0.04, 0.12, 0.24, 0.13, 16.3, 6, 5),
      makeOrganicBlob(-0.17, 0.40, -0.05, 0.12, 0.25, 0.12, 17.8, 6, 5),
      makeOrganicBlob(0.04, 0.41, 0.18, 0.13, 0.24, 0.12, 19.2, 6, 5),
      makeOrganicBlob(-0.05, 0.42, -0.17, 0.12, 0.23, 0.13, 20.6, 6, 5),
    ],
    false,
  );
  const willowMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    vertexColors: true,
    roughness: 0.90,
    metalness: 0.0,
  });
  const willowInst = new THREE.InstancedMesh(willowGeo, willowMat, willowData.length);
  willowInst.castShadow = true;
  willowInst.receiveShadow = true;

  // Archetype 4: Low compound-framing garden shrubs
  const shrubGeo = mergeGeometries(
    [
      makeOrganicBlob(0.0, 0.14, 0.0, 0.24, 0.14, 0.22, 22.1, 7, 5),
      makeOrganicBlob(0.14, 0.11, 0.07, 0.17, 0.11, 0.16, 23.4, 6, 4),
      makeOrganicBlob(-0.13, 0.12, -0.08, 0.16, 0.11, 0.17, 25.0, 6, 4),
    ],
    false,
  );
  const shrubMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    vertexColors: true,
    roughness: 0.92,
    metalness: 0.0,
  });
  const shrubInst = new THREE.InstancedMesh(shrubGeo, shrubMat, shrubData.length);
  shrubInst.castShadow = true;
  shrubInst.receiveShadow = true;

  // Soft ground contact-AO discs under all trees & willows
  const shadowTex = makeSoftShadowTexture();
  const shadowGeo = new THREE.PlaneGeometry(1.12, 1.12);
  shadowGeo.rotateX(-Math.PI / 2);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: shadowTex,
    transparent: true,
    opacity: 0.40,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });
  const shadowInst = new THREE.InstancedMesh(shadowGeo, shadowMat, totalTrunked);
  shadowInst.receiveShadow = false;
  shadowInst.castShadow = false;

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

  placeTreeList(deciduousData, decInst, 0.90, 0.01);
  placeTreeList(pineData, pineInst, 1.00, 0.012);
  placeTreeList(willowData, willowInst, 0.94, 0.008);

  shrubData.forEach((s, i) => {
    dummy.position.set(s.x, s.y - 0.015, s.z);
    dummy.rotation.set(0, (s.seedIdx % 628) * 0.01, 0);
    dummy.scale.set(s.scale, s.scale * (0.85 + (s.seedIdx % 18) * 0.012), s.scale);
    dummy.updateMatrix();
    shrubInst.setMatrixAt(i, dummy.matrix);
  });

  trunkInst.instanceMatrix.needsUpdate = true;
  decInst.instanceMatrix.needsUpdate = true;
  pineInst.instanceMatrix.needsUpdate = true;
  willowInst.instanceMatrix.needsUpdate = true;
  shrubInst.instanceMatrix.needsUpdate = true;
  shadowInst.instanceMatrix.needsUpdate = true;

  const group = new THREE.Group();
  group.name = 'ThreeGardens_Foliage';
  group.add(shadowInst, trunkInst, decInst, pineInst, willowInst, shrubInst);
  scene.add(group);

  const WILLOW_PALETTES = {
    autumn: [0xa69b3a, 0x8f8a36, 0xb89c3c, 0x767c35],
    spring: [0x82b349, 0x96c056, 0x6ea040, 0xa5c860],
    summer: [0x4c833a, 0x5b9444, 0x3f7230, 0x68a14c],
    winter: [0x7b8075, 0x93988e, 0xb8c1c5, 0x6d7369],
  };

  function setSeason(nextSeason) {
    const decColors = nextSeason.deciduousPalette.map((hx) => new THREE.Color(hx));
    const pineColors = nextSeason.pinePalette.map((hx) => new THREE.Color(hx));
    const willowColors = (WILLOW_PALETTES[nextSeason.id] || WILLOW_PALETTES.autumn).map((hx) => new THREE.Color(hx));
    const gardenBase = new THREE.Color(nextSeason.landGarden);

    for (let i = 0; i < deciduousData.length; i++) {
      decInst.setColorAt(i, decColors[deciduousData[i].seedIdx % decColors.length]);
    }
    for (let i = 0; i < pineData.length; i++) {
      pineInst.setColorAt(i, pineColors[pineData[i].seedIdx % pineColors.length]);
    }
    for (let i = 0; i < willowData.length; i++) {
      willowInst.setColorAt(i, willowColors[willowData[i].seedIdx % willowColors.length]);
    }
    const tmpCol = new THREE.Color();
    for (let i = 0; i < shrubData.length; i++) {
      const idx = shrubData[i].seedIdx;
      const accent = decColors[idx % decColors.length];
      tmpCol.copy(gardenBase).lerp(accent, nextSeason.id === 'winter' ? 0.35 : 0.42);
      shrubInst.setColorAt(i, tmpCol);
    }

    if (decInst.instanceColor) decInst.instanceColor.needsUpdate = true;
    if (pineInst.instanceColor) pineInst.instanceColor.needsUpdate = true;
    if (willowInst.instanceColor) willowInst.instanceColor.needsUpdate = true;
    if (shrubInst.instanceColor) shrubInst.instanceColor.needsUpdate = true;
    shadowMat.opacity = nextSeason.id === 'winter' ? 0.28 : 0.40;
  }

  setSeason(season);

  return { group, setSeason };
}
