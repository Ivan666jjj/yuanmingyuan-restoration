import * as THREE from 'three';
import { CANALS, GARDEN_POLYS, LAKES, mulberry32, pointInPoly } from './constants.js';
import { terrainHeightAt } from './skyWater.js';

/**
 * Instanced seasonal forest across the Three Gardens & surrounding Haidian landscape.
 * Strictly excludes lake surfaces, canals, and all 77 scene footprints.
 */
export function buildFoliage(scene, occupied, season) {
  const rand = mulberry32(202608);
  const lakePolys = [...LAKES.map((l) => l.pts), ...CANALS];

  function isValidTree(tx, tz) {
    for (let i = 0; i < lakePolys.length; i++) {
      if (pointInPoly(tx, tz, lakePolys[i])) return false;
    }
    for (let i = 0; i < occupied.length; i++) {
      const o = occupied[i];
      const dx = tx - o.x;
      const dz = tz - o.z;
      if (dx * dx + dz * dz < o.r * o.r) return false;
    }
    return true;
  }

  const deciduousData = [];
  const pineData = [];

  // 1. Dense scenic clusters inside the Three Gardens (~1,450 trees)
  const placed = [];
  for (let attempt = 0; attempt < 2400 && placed.length < 1450; attempt++) {
    const cx = -41.5 + rand() * 85.0;
    const cz = -30.5 + rand() * 61.0;
    const inGarden = GARDEN_POLYS.some((poly) => pointInPoly(cx, cz, poly));
    if (!inGarden || !isValidTree(cx, cz)) continue;

    const clusterN = 2 + Math.floor(rand() * 4);
    for (let k = 0; k < clusterN && placed.length < 1450; k++) {
      const tx = cx + (k === 0 ? 0 : (rand() - 0.5) * 2.4);
      const tz = cz + (k === 0 ? 0 : (rand() - 0.5) * 2.4);
      if (!GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
      if (!isValidTree(tx, tz)) continue;

      let tooClose = false;
      for (let j = Math.max(0, placed.length - 80); j < placed.length; j++) {
        const dx = tx - placed[j].x;
        const dz = tz - placed[j].z;
        if (dx * dx + dz * dz < 0.42) {
          tooClose = true;
          break;
        }
      }
      if (tooClose) continue;

      placed.push({ x: tx, z: tz });
      const y = terrainHeightAt(tx, tz);
      const scale = 0.72 + rand() * 0.62;
      const isPine = rand() < 0.36;
      const seedIdx = Math.floor(rand() * 1000);
      if (isPine) {
        pineData.push({ x: tx, y, z: tz, scale, seedIdx });
      } else {
        deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
      }
    }
  }

  // 2. Surrounding Haidian countryside & West Hills foothills (~750 trees)
  for (let attempt = 0; attempt < 2200 && deciduousData.length + pineData.length < 2200; attempt++) {
    const tx = -92 + rand() * 176;
    const tz = -76 + rand() * 144;
    if (GARDEN_POLYS.some((poly) => pointInPoly(tx, tz, poly))) continue;
    if (!isValidTree(tx, tz)) continue;
    const y = terrainHeightAt(tx, tz);
    if (y > 14.0) continue; // keep upper West Hills rocky/misty

    const scale = 0.8 + rand() * 0.75;
    const isPine = rand() < 0.44 || y > 2.2;
    const seedIdx = Math.floor(rand() * 1000);
    if (isPine) {
      pineData.push({ x: tx, y, z: tz, scale, seedIdx });
    } else {
      deciduousData.push({ x: tx, y, z: tz, scale, seedIdx });
    }
  }

  const totalTrees = deciduousData.length + pineData.length;

  // Shared geometries & materials (color=0xffffff so instanceColor controls exact hue)
  const trunkGeo = new THREE.CylinderGeometry(0.055, 0.085, 0.48, 5);
  trunkGeo.translate(0, 0.24, 0);
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x4b3928, roughness: 0.9 });
  const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, totalTrees);
  trunkInst.castShadow = true;
  trunkInst.receiveShadow = true;

  const decGeo = new THREE.IcosahedronGeometry(0.44, 1);
  decGeo.translate(0, 0.62, 0);
  const decMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.86, flatShading: true });
  const decInst = new THREE.InstancedMesh(decGeo, decMat, deciduousData.length);
  decInst.castShadow = true;
  decInst.receiveShadow = true;

  const pineGeo = new THREE.ConeGeometry(0.38, 0.96, 6);
  pineGeo.translate(0, 0.72, 0);
  const pineMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.86, flatShading: true });
  const pineInst = new THREE.InstancedMesh(pineGeo, pineMat, pineData.length);
  pineInst.castShadow = true;
  pineInst.receiveShadow = true;

  const dummy = new THREE.Object3D();
  let tIdx = 0;

  deciduousData.forEach((t, i) => {
    dummy.position.set(t.x, t.y, t.z);
    dummy.rotation.set(0, (t.seedIdx % 628) * 0.01, 0);
    dummy.scale.set(t.scale, t.scale * (0.9 + (t.seedIdx % 25) * 0.01), t.scale);
    dummy.updateMatrix();
    decInst.setMatrixAt(i, dummy.matrix);
    trunkInst.setMatrixAt(tIdx++, dummy.matrix);
  });

  pineData.forEach((t, i) => {
    dummy.position.set(t.x, t.y, t.z);
    dummy.rotation.set(0, (t.seedIdx % 628) * 0.01, 0);
    dummy.scale.set(t.scale, t.scale * (1.0 + (t.seedIdx % 20) * 0.012), t.scale);
    dummy.updateMatrix();
    pineInst.setMatrixAt(i, dummy.matrix);
    trunkInst.setMatrixAt(tIdx++, dummy.matrix);
  });

  trunkInst.instanceMatrix.needsUpdate = true;
  decInst.instanceMatrix.needsUpdate = true;
  pineInst.instanceMatrix.needsUpdate = true;

  const group = new THREE.Group();
  group.name = 'ThreeGardens_Foliage';
  group.add(trunkInst, decInst, pineInst);
  scene.add(group);

  function setSeason(nextSeason) {
    const decColors = nextSeason.deciduousPalette.map((hx) => new THREE.Color(hx));
    const pineColors = nextSeason.pinePalette.map((hx) => new THREE.Color(hx));

    for (let i = 0; i < deciduousData.length; i++) {
      const c = decColors[deciduousData[i].seedIdx % decColors.length];
      decInst.setColorAt(i, c);
    }
    for (let i = 0; i < pineData.length; i++) {
      const c = pineColors[pineData[i].seedIdx % pineColors.length];
      pineInst.setColorAt(i, c);
    }
    if (decInst.instanceColor) decInst.instanceColor.needsUpdate = true;
    if (pineInst.instanceColor) pineInst.instanceColor.needsUpdate = true;
  }

  setSeason(season);

  return { group, setSeason };
}
