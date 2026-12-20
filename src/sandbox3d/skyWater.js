import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import {
  BRIDGES,
  CANALS,
  GARDEN_POLYS,
  HILL_SPECS,
  ISLANDS,
  LAKES,
  ROADS,
  WALL_SEGS,
  ellipsePts,
  makeOrganicClosedPoly,
  mulberry32,
  pointInPoly,
} from './constants.js';
import { enhanceArchitectureMaterial, enhanceTerrainMaterial } from './materials.js';
import { SHORE_MAP_BOUNDS, makeShoreDistanceTexture, makeTerrainPBRTextures, makeWaterNormalTexture } from './textures.js';

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(edge0, edge1, x) {
  const t = clamp01((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

function lerpColorHex(hexA, hexB, t, out = new THREE.Color()) {
  const a = new THREE.Color(hexA);
  const b = new THREE.Color(hexB);
  return out.copy(a).lerp(b, clamp01(t));
}

/**
 * Computes physically cohesive sun vector, colors, fog, and nightFactor for a given hour (4.5..22.0) and season.
 */
export function computeAtmosphere(hour, season) {
  const h = Math.max(4.5, Math.min(22.0, hour));

  // Sun path: 6:00 East (+X), 12:30 South high (+Z), 17:15 WNW behind West Hills (-X, -Z)
  const daySpan = clamp01((h - 5.6) / 11.9); // 0 at ~5:36, 1 at ~17:30
  const elev = Math.sin(daySpan * Math.PI) * 1.08 + 0.04;
  // Azimuth sweeps from +0.25 rad (ENE/E) through +PI/2 (South) to PI + 0.38 (WNW)
  const az = 0.2 + daySpan * (Math.PI + 0.18);
  const cosE = Math.cos(Math.max(-0.25, elev - 0.06));
  const sunDir = new THREE.Vector3(
    Math.cos(az) * cosE,
    Math.sin(elev - 0.06),
    Math.sin(az) * cosE,
  );
  // Clamp sunset drop smoothly below horizon after 17:35
  if (h > 17.2) {
    const post = clamp01((h - 17.2) / 1.4);
    sunDir.y = THREE.MathUtils.lerp(0.06, -0.35, post);
    sunDir.x = -0.92;
    sunDir.z = -0.38;
  } else if (h < 5.9) {
    const pre = clamp01((5.9 - h) / 1.4);
    sunDir.y = THREE.MathUtils.lerp(0.05, -0.32, pre);
    sunDir.x = 0.94;
    sunDir.z = 0.24;
  }
  sunDir.normalize();

  // Keyframe palette stops by hour
  const stops = [
    { h: 4.5, skyZ: 0x0b101d, skyM: 0x162038, skyH: 0x2a334e, sunC: 0x8ea8d6, sunI: 0.25, hemiS: 0x3b4d74, hemiG: 0x1a1e28, hemiI: 0.48, fogC: 0x1a2236, fogD: 0.0022, night: 0.92, exp: 1.02, wDeep: 0x0d1726, wShal: 0x17283c },
    { h: 6.3, skyZ: 0x456b96, skyM: 0x8fa9be, skyH: 0xe7b68a, sunC: 0xffb778, sunI: 2.35, hemiS: 0xaac4de, hemiG: 0x564938, hemiI: 0.78, fogC: 0xd8b290, fogD: 0.0020, night: 0.08, exp: 1.05, wDeep: 0x1a4452, wShal: 0x2d6673 },
    { h: 12.2, skyZ: 0x3f71a6, skyM: 0x87b1d6, skyH: 0xd9e6ef, sunC: 0xfff8eb, sunI: 3.1, hemiS: 0xcfe4f7, hemiG: 0x655f4c, hemiI: 0.95, fogC: 0xd5e2ec, fogD: 0.0011, night: 0.0, exp: 1.00, wDeep: 0x174d5c, wShal: 0x2e7b88 },
    { h: 16.55, skyZ: 0x3d5c84, skyM: 0x8fa1b2, skyH: 0xe6be8a, sunC: 0xffc67c, sunI: 3.05, hemiS: 0xb7c6d8, hemiG: 0x4f4334, hemiI: 0.82, fogC: 0xcda97d, fogD: 0.00175, night: 0.0, exp: 1.06, wDeep: 0x194754, wShal: 0x2f6874 },
    { h: 17.15, skyZ: 0x344468, skyM: 0x8c7a7c, skyH: 0xf1a262, sunC: 0xff9f52, sunI: 2.65, hemiS: 0xa28b8c, hemiG: 0x46382b, hemiI: 0.72, fogC: 0xd99b6a, fogD: 0.00215, night: 0.10, exp: 1.08, wDeep: 0x1a3b48, wShal: 0x365963 },
    { h: 18.35, skyZ: 0x121d36, skyM: 0x27395c, skyH: 0x5c5c7a, sunC: 0x7b98cf, sunI: 0.72, hemiS: 0x526b9a, hemiG: 0x202430, hemiI: 0.72, fogC: 0x293652, fogD: 0.0020, night: 0.72, exp: 1.05, wDeep: 0x10273d, wShal: 0x1e3d57 },
    { h: 19.85, skyZ: 0x0a101e, skyM: 0x141d30, skyH: 0x232e46, sunC: 0x86a3d6, sunI: 0.58, hemiS: 0x3b5078, hemiG: 0x171b26, hemiI: 0.66, fogC: 0x182133, fogD: 0.0019, night: 1.0, exp: 1.04, wDeep: 0x0d1b2c, wShal: 0x182f48 },
    { h: 22.0, skyZ: 0x090e1b, skyM: 0x121a2b, skyH: 0x202a40, sunC: 0x849fd1, sunI: 0.55, hemiS: 0x394d72, hemiG: 0x151922, hemiI: 0.64, fogC: 0x161f30, fogD: 0.0019, night: 1.0, exp: 1.04, wDeep: 0x0d1b2c, wShal: 0x182f48 },
  ];

  let s0 = stops[0];
  let s1 = stops[stops.length - 1];
  for (let i = 0; i < stops.length - 1; i++) {
    if (h >= stops[i].h && h <= stops[i + 1].h) {
      s0 = stops[i];
      s1 = stops[i + 1];
      break;
    }
  }
  const t = s1.h === s0.h ? 0 : smoothstep(s0.h, s1.h, h);

  const skyZenith = lerpColorHex(s0.skyZ, s1.skyZ, t);
  const skyMid = lerpColorHex(s0.skyM, s1.skyM, t);
  const skyHorizon = lerpColorHex(s0.skyH, s1.skyH, t);
  const sunColor = lerpColorHex(s0.sunC, s1.sunC, t);
  const hemiSky = lerpColorHex(s0.hemiS, s1.hemiS, t);
  const hemiGround = lerpColorHex(s0.hemiG, s1.hemiG, t);
  const fogColor = lerpColorHex(s0.fogC, s1.fogC, t);
  const waterDeep = lerpColorHex(s0.wDeep, s1.wDeep, t);
  const waterShallow = lerpColorHex(s0.wShal, s1.wShal, t);

  if (season?.waterTint) {
    const wt = new THREE.Color(season.waterTint);
    waterDeep.lerp(wt, 0.25);
    waterShallow.lerp(wt, 0.2);
  }
  const nightVal = THREE.MathUtils.lerp(s0.night, s1.night, t);
  if (season?.id === 'winter') {
    fogColor.lerp(new THREE.Color(0xc8d2dc), 0.16 * (1 - nightVal));
  }
  const mistColor = skyHorizon.clone().lerp(skyMid, 0.28 + nightVal * 0.22);
  if (season?.id === 'winter') {
    mistColor.lerp(new THREE.Color(0xd2dbe3), 0.20 * (1 - nightVal));
  }

  return {
    hour: h,
    sunDir,
    sunColor,
    sunIntensity: THREE.MathUtils.lerp(s0.sunI, s1.sunI, t),
    hemiSky,
    hemiGround,
    hemiIntensity: THREE.MathUtils.lerp(s0.hemiI, s1.hemiI, t),
    fogColor,
    mistColor,
    fogDensity: THREE.MathUtils.lerp(s0.fogD, s1.fogD, t),
    skyZenith,
    skyMid,
    skyHorizon,
    waterDeep,
    waterShallow,
    nightFactor: nightVal,
    exposure: THREE.MathUtils.lerp(s0.exp, s1.exp, t),
  };
}

/**
 * Physical atmospheric dome with horizon scattering, sun disc, moon halo, and stars.
 */
export function createSkyDome() {
  const geo = new THREE.SphereGeometry(620, 40, 24);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {
      uSunDir: { value: new THREE.Vector3(-0.85, 0.25, -0.45).normalize() },
      uZenithColor: { value: new THREE.Color(0x3d5c84) },
      uMidColor: { value: new THREE.Color(0x8fa1b2) },
      uHorizonColor: { value: new THREE.Color(0xe6be8a) },
      uSunColor: { value: new THREE.Color(0xffc67c) },
      uNightFactor: { value: 0.0 },
      uTime: { value: 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldDir;
      void main() {
        vec4 worldPos = modelMatrix * vec4(position, 1.0);
        vWorldDir = normalize(worldPos.xyz);
        gl_Position = projectionMatrix * viewMatrix * worldPos;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      uniform vec3 uZenithColor;
      uniform vec3 uMidColor;
      uniform vec3 uHorizonColor;
      uniform vec3 uSunColor;
      uniform float uNightFactor;
      uniform float uTime;
      varying vec3 vWorldDir;

      float hash(vec3 p) {
        p = fract(p * 0.3183099 + 0.1);
        p *= 17.0;
        return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
      }

      void main() {
        vec3 dir = normalize(vWorldDir);
        float y = clamp(dir.y, -0.15, 1.0);
        float hGrad = smoothstep(-0.04, 0.26, y);
        float zGrad = smoothstep(0.18, 0.85, y);

        vec3 sky = mix(uHorizonColor, uMidColor, hGrad);
        sky = mix(sky, uZenithColor, zGrad);

        // Solar Mie glow + crisp sun disc
        float sunDot = max(dot(dir, normalize(uSunDir)), 0.0);
        float dayVis = 1.0 - smoothstep(0.25, 0.75, uNightFactor);
        float halo = pow(sunDot, 10.0) * 0.42 + pow(sunDot, 68.0) * 0.48;
        float disc = smoothstep(0.99955, 0.99988, sunDot) * 2.4;
        sky += uSunColor * (halo + disc) * dayVis * smoothstep(-0.08, 0.08, uSunDir.y + 0.06);

        // Night moon & subtle stars
        if (uNightFactor > 0.15) {
          vec3 moonDir = normalize(vec3(0.55, 0.42, -0.72));
          float mDot = max(dot(dir, moonDir), 0.0);
          float mDisc = smoothstep(0.9990, 0.9997, mDot) * 0.85;
          float mGlow = pow(mDot, 22.0) * 0.18;
          sky += vec3(0.76, 0.84, 0.98) * (mDisc + mGlow) * uNightFactor;

          if (y > 0.06) {
            vec3 cell = floor(dir * 210.0);
            float n = hash(cell);
            if (n > 0.9962) {
              float twinkle = 0.65 + 0.35 * sin(uTime * 1.8 + n * 120.0);
              sky += vec3(0.85, 0.90, 1.0) * smoothstep(0.06, 0.32, y) * uNightFactor * twinkle * 0.85;
            }
          }
        }

        gl_FragColor = vec4(sky, 1.0);
      }
    `,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  return mesh;
}

/** Smooth heightfield evaluation for continuous terrain + Haidian plain + distant West Hills (西山) */

// ---- OSM 水系几何工具：多边形外偏 / 岸线环 / 快速水域判定 ----
function polyBBox(pts) {
  let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
  for (let i = 0; i < pts.length; i++) {
    const x = pts[i][0], z = pts[i][1];
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (z < minZ) minZ = z;
    if (z > maxZ) maxZ = z;
  }
  return [minX, minZ, maxX, maxZ];
}

export function offsetPolygon(pts, d) {
  const n = pts.length;
  if (n < 3) return pts.map((p) => [p[0], p[1]]);
  let A = 0;
  for (let i = 0; i < n; i++) {
    const a = pts[i], b = pts[(i + 1) % n];
    A += a[0] * b[1] - b[0] * a[1];
  }
  const sgn = A >= 0 ? 1 : -1;
  const out = [];
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n];
    const e1x = p1[0] - p0[0], e1z = p1[1] - p0[1];
    const e2x = p2[0] - p1[0], e2z = p2[1] - p1[1];
    const l1 = Math.hypot(e1x, e1z) || 1e-6, l2 = Math.hypot(e2x, e2z) || 1e-6;
    const n1x = (e1z / l1) * sgn, n1z = (-e1x / l1) * sgn;
    const n2x = (e2z / l2) * sgn, n2z = (-e2x / l2) * sgn;
    let nx = n1x + n2x, nz = n1z + n2z;
    let nl = Math.hypot(nx, nz);
    if (nl < 1e-6) { nx = n1x; nz = n1z; nl = 1; }
    nx /= nl; nz /= nl;
    const cosHalf = n1x * nx + n1z * nz;
    const miter = Math.min(2.4, 1 / Math.max(0.42, cosHalf));
    out.push([p1[0] + nx * d * miter, p1[1] + nz * d * miter]);
  }
  return out;
}

function makeRingMesh(outer, inner, y0, y1, material) {
  const shape = new THREE.Shape();
  shape.moveTo(outer[0][0], -outer[0][1]);
  for (let i = 1; i < outer.length; i++) shape.lineTo(outer[i][0], -outer[i][1]);
  shape.closePath();
  const hole = new THREE.Path();
  hole.moveTo(inner[0][0], -inner[0][1]);
  for (let i = 1; i < inner.length; i++) hole.lineTo(inner[i][0], -inner[i][1]);
  hole.closePath();
  shape.holes.push(hole);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: y1 - y0, bevelEnabled: false, curveSegments: 1 });
  geo.rotateX(-Math.PI / 2);
  geo.translate(0, y0, 0);
  const mesh = new THREE.Mesh(geo, material);
  mesh.castShadow = false;
  mesh.receiveShadow = true;
  return mesh;
}

const LAKE_BOX = LAKES.map((l) => polyBBox(l.pts));
const CANAL_BOX = CANALS.map((c) => polyBBox(c));
const ISLAND_BOX = ISLANDS.map((i) => polyBBox(i.pts));

function boxHas(b, x, z) {
  return x >= b[0] && x <= b[2] && z >= b[1] && z <= b[3];
}

export function isWaterPoint(x, z) {
  for (let i = 0; i < LAKES.length; i++) {
    if (boxHas(LAKE_BOX[i], x, z) && pointInPoly(x, z, LAKES[i].pts)) return true;
  }
  for (let i = 0; i < CANALS.length; i++) {
    if (boxHas(CANAL_BOX[i], x, z) && pointInPoly(x, z, CANALS[i])) return true;
  }
  return false;
}

function isLakePoint(x, z) {
  for (let i = 0; i < LAKES.length; i++) {
    if (boxHas(LAKE_BOX[i], x, z) && pointInPoly(x, z, LAKES[i].pts)) return true;
  }
  return false;
}

export function isIslandPoint(x, z) {
  for (let i = 0; i < ISLANDS.length; i++) {
    if (boxHas(ISLAND_BOX[i], x, z) && pointInPoly(x, z, ISLANDS[i].pts)) return true;
  }
  return false;
}

// ---- 园内岸线距离与景点平缓台地抑制 LUT（防山体穿水、防埋楼悬空、保持 O(1) 查询）----
const LUT_MIN_X = -46;
const LUT_MAX_X = 48;
const LUT_MIN_Z = -32;
const LUT_MAX_Z = 34;
const LUT_STEP = 0.5;
const LUT_NX = Math.round((LUT_MAX_X - LUT_MIN_X) / LUT_STEP) + 1;
const LUT_NZ = Math.round((LUT_MAX_Z - LUT_MIN_Z) / LUT_STEP) + 1;

let waterDistLut = null;
let scenePadLut = null;
let registeredScenePads = [];

/** Registers scene (x, z) coordinates so terrain hills stay gently terraced beneath buildings. */
export function registerScenePads(positionsXZ) {
  registeredScenePads = Array.isArray(positionsXZ)
    ? positionsXZ.filter((p) => p && Number.isFinite(p.x) && Number.isFinite(p.z))
    : [];
  scenePadLut = null;
}

function buildWaterDistLut() {
  const n = LUT_NX * LUT_NZ;
  const dist = new Float32Array(n);
  const INF = 1e6;
  for (let iz = 0; iz < LUT_NZ; iz++) {
    const z = LUT_MIN_Z + iz * LUT_STEP;
    const rowOff = iz * LUT_NX;
    for (let ix = 0; ix < LUT_NX; ix++) {
      const x = LUT_MIN_X + ix * LUT_STEP;
      const wet = !isIslandPoint(x, z) && isWaterPoint(x, z);
      dist[rowOff + ix] = wet ? 0 : INF;
    }
  }
  const diag = LUT_STEP * Math.SQRT2;
  // Two-pass Chamfer Euclidean distance approximation
  for (let iz = 0; iz < LUT_NZ; iz++) {
    const rowOff = iz * LUT_NX;
    for (let ix = 0; ix < LUT_NX; ix++) {
      let d = dist[rowOff + ix];
      if (d === 0) continue;
      if (ix > 0) d = Math.min(d, dist[rowOff + ix - 1] + LUT_STEP);
      if (iz > 0) {
        const prev = rowOff - LUT_NX;
        d = Math.min(d, dist[prev + ix] + LUT_STEP);
        if (ix > 0) d = Math.min(d, dist[prev + ix - 1] + diag);
        if (ix < LUT_NX - 1) d = Math.min(d, dist[prev + ix + 1] + diag);
      }
      dist[rowOff + ix] = d;
    }
  }
  for (let iz = LUT_NZ - 1; iz >= 0; iz--) {
    const rowOff = iz * LUT_NX;
    for (let ix = LUT_NX - 1; ix >= 0; ix--) {
      let d = dist[rowOff + ix];
      if (d === 0) continue;
      if (ix < LUT_NX - 1) d = Math.min(d, dist[rowOff + ix + 1] + LUT_STEP);
      if (iz < LUT_NZ - 1) {
        const next = rowOff + LUT_NX;
        d = Math.min(d, dist[next + ix] + LUT_STEP);
        if (ix > 0) d = Math.min(d, dist[next + ix - 1] + diag);
        if (ix < LUT_NX - 1) d = Math.min(d, dist[next + ix + 1] + diag);
      }
      dist[rowOff + ix] = d;
    }
  }
  return dist;
}

function buildScenePadLut() {
  const n = LUT_NX * LUT_NZ;
  const pad = new Float32Array(n);
  pad.fill(1.0);
  if (!registeredScenePads.length) return pad;
  const R_FLAT = 1.45;
  const R_BLEND = 3.35;
  const rCells = Math.ceil(R_BLEND / LUT_STEP) + 1;
  for (let k = 0; k < registeredScenePads.length; k++) {
    const sp = registeredScenePads[k];
    const cx = Math.round((sp.x - LUT_MIN_X) / LUT_STEP);
    const cz = Math.round((sp.z - LUT_MIN_Z) / LUT_STEP);
    const ix0 = Math.max(0, cx - rCells);
    const ix1 = Math.min(LUT_NX - 1, cx + rCells);
    const iz0 = Math.max(0, cz - rCells);
    const iz1 = Math.min(LUT_NZ - 1, cz + rCells);
    for (let iz = iz0; iz <= iz1; iz++) {
      const z = LUT_MIN_Z + iz * LUT_STEP;
      const dz = z - sp.z;
      const rowOff = iz * LUT_NX;
      for (let ix = ix0; ix <= ix1; ix++) {
        const x = LUT_MIN_X + ix * LUT_STEP;
        const d = Math.hypot(x - sp.x, dz);
        if (d < R_BLEND) {
          const t = smoothstep(R_FLAT, R_BLEND, d);
          const f = 0.06 + 0.94 * t;
          if (f < pad[rowOff + ix]) pad[rowOff + ix] = f;
        }
      }
    }
  }
  return pad;
}

function sampleLutBilinear(lut, x, z, fallback) {
  if (x < LUT_MIN_X || x > LUT_MAX_X || z < LUT_MIN_Z || z > LUT_MAX_Z) return fallback;
  const fx = (x - LUT_MIN_X) / LUT_STEP;
  const fz = (z - LUT_MIN_Z) / LUT_STEP;
  const ix = Math.min(LUT_NX - 2, Math.max(0, Math.floor(fx)));
  const iz = Math.min(LUT_NZ - 2, Math.max(0, Math.floor(fz)));
  const tx = fx - ix;
  const tz = fz - iz;
  const r0 = iz * LUT_NX + ix;
  const r1 = r0 + LUT_NX;
  const a = lut[r0] + (lut[r0 + 1] - lut[r0]) * tx;
  const b = lut[r1] + (lut[r1 + 1] - lut[r1]) * tx;
  return a + (b - a) * tz;
}

function evalHillDelta(x, z) {
  let dh = 0;
  for (let i = 0; i < HILL_SPECS.length; i++) {
    const hs = HILL_SPECS[i];
    const dx = (x - hs.x) / hs.rx;
    const dz = (z - hs.z) / hs.rz;
    const d2 = dx * dx + dz * dz;
    if (d2 < 1.8) {
      const falloff = Math.exp(-d2 * 1.95);
      const ridge = 1.0 + 0.16 * Math.sin(x * 0.72 + i * 1.3) * Math.cos(z * 0.68 - i * 0.9);
      dh += hs.h * falloff * ridge;
    }
  }
  return dh;
}

export function terrainHeightAt(x, z) {
  if (!waterDistLut) waterDistLut = buildWaterDistLut();
  if (!scenePadLut) scenePadLut = buildScenePadLut();

  let h = 0.0;

  // Inside the Three Gardens base elevation
  const inGarden = GARDEN_POLYS.some((poly) => pointInPoly(x, z, poly));
  if (inGarden) {
    // 湖盆与河道强制下挖：水面 0.505 之下到 0.30（岛面由岛网格覆盖），绝不被山体抬升穿水
    if (!isIslandPoint(x, z) && isWaterPoint(x, z)) {
      return 0.30;
    }
    h = 0.46;
    const dh = evalHillDelta(x, z);
    if (dh > 0) {
      // Softly cap overlapping peaks so NW ridges stay proportional (~2.9–3.3) to palace scale
      const dhCapped = 2.85 * Math.tanh(dh / 2.85);
      const wDist = sampleLutBilinear(waterDistLut, x, z, 6.0);
      const shoreFade = smoothstep(0.30, 1.45, wDist);
      const padFade = sampleLutBilinear(scenePadLut, x, z, 1.0);
      h += dhCapped * shoreFade * padFade;
    }
  } else {
    // Gentle Haidian plain rolling earth outside walls
    h = 0.26 + Math.sin(x * 0.035) * Math.cos(z * 0.04) * 0.12;
    const dh = evalHillDelta(x, z);
    if (dh > 0) h += dh;
  }

  // Distant layered West Hills (西山) along West & Northwest horizon
  const distW = Math.max(0, -76 - x);
  const distNW = Math.max(0, (-92 - x * 0.78 - z * 0.62));
  const mDrive = Math.max(distW, distNW);
  if (mDrive > 0) {
    const t = smoothstep(0, 170, mDrive);
    const r1 = Math.abs(Math.sin(z * 0.022 + x * 0.014)) * 18.0;
    const r2 = Math.abs(Math.cos(z * 0.048 - x * 0.031)) * 9.5;
    const r3 = Math.sin(x * 0.09 + z * 0.07) * 3.0;
    const mainPeak = 14.0 + r1 + r2 + r3;
    h += t * mainPeak * (0.65 + 0.35 * Math.sin((z + 60) * 0.012));
  }

  // Subtle distant northern Yan foothills (燕山余脉) far to the north
  const distN = Math.max(0, -145 - z);
  if (distN > 0) {
    const tn = smoothstep(0, 160, distN);
    h += tn * (10.0 + Math.abs(Math.sin(x * 0.024 + 1.2)) * 11.0 + Math.cos(z * 0.04) * 4.0);
  }

  return h;
}

function makeShapeMesh(ptsXZ, y0, y1, material, castShadow = false, receiveShadow = true, bevel = true) {
  const shape = new THREE.Shape();
  // Shape lies in XY, rotateX(-PI/2) maps (x, y) -> (x, 0, -y), so pass (x, -z)
  shape.moveTo(ptsXZ[0][0], -ptsXZ[0][1]);
  for (let i = 1; i < ptsXZ.length; i++) {
    shape.lineTo(ptsXZ[i][0], -ptsXZ[i][1]);
  }
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: y1 - y0,
    bevelEnabled: bevel,
    bevelThickness: bevel ? 0.05 : 0,
    bevelSize: bevel ? 0.08 : 0,
    bevelSegments: bevel ? 2 : 0,
    curveSegments: 1,
  });
  geo.rotateX(-Math.PI / 2);
  geo.translate(0, y0, 0);
  const posAttr = geo.attributes.position;
  const uvAttr = geo.attributes.uv;
  if (posAttr && uvAttr) {
    for (let i = 0; i < posAttr.count; i++) {
      uvAttr.setXY(i, posAttr.getX(i) * 0.14, posAttr.getZ(i) * 0.14);
    }
    uvAttr.needsUpdate = true;
  }
  const mesh = new THREE.Mesh(geo, material);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = receiveShadow;
  return mesh;
}

function makeFlatShapeGeo(ptsXZ) {
  const shape = new THREE.Shape();
  shape.moveTo(ptsXZ[0][0], -ptsXZ[0][1]);
  for (let i = 1; i < ptsXZ.length; i++) {
    shape.lineTo(ptsXZ[i][0], -ptsXZ[i][1]);
  }
  shape.closePath();
  const geo = new THREE.ShapeGeometry(shape, 1);
  geo.rotateX(-Math.PI / 2);
  const nonIdx = geo.toNonIndexed();
  nonIdx.deleteAttribute('uv');
  nonIdx.computeVertexNormals();
  return nonIdx;
}

function makeBoxPart(w, h, d, x, y, z, rotY = 0, rotZ = 0) {
  const g = new THREE.BoxGeometry(w, h, d).toNonIndexed();
  g.deleteAttribute('uv');
  if (rotZ !== 0) g.rotateZ(rotZ);
  if (rotY !== 0) g.rotateY(rotY);
  g.translate(x, y, z);
  return g;
}

function makeArchedBridgeGeos(b) {
  const out = [];
  const segs = 7;
  const archH = Math.min(0.42, b.len * 0.16);
  const baseY = 0.56;
  const segLen = b.len / segs;
  const cosR = Math.cos(b.rotY);
  const sinR = Math.sin(b.rotY);
  const toWorld = (lx, ly, lz) => [b.x + lx * cosR + lz * sinR, ly, b.z - lx * sinR + lz * cosR];

  for (let i = 0; i < segs; i++) {
    const u0 = -0.5 + i / segs;
    const u1 = -0.5 + (i + 1) / segs;
    const um = (u0 + u1) * 0.5;
    const y0 = baseY + archH * (1.0 - 4.0 * u0 * u0);
    const y1 = baseY + archH * (1.0 - 4.0 * u1 * u1);
    const ym = (y0 + y1) * 0.5;
    const pitch = Math.atan2(y1 - y0, segLen);
    const chord = Math.hypot(segLen, y1 - y0) + 0.03;

    const [dx, dy, dz] = toWorld(um * b.len, ym, 0);
    out.push(makeBoxPart(chord, 0.13, b.w, dx, dy, dz, b.rotY, pitch));

    // Carved marble parapet railings + posts
    for (const side of [-1, 1]) {
      const lz = side * (b.w * 0.45);
      const [rx, ry, rz] = toWorld(um * b.len, ym + 0.12, lz);
      out.push(makeBoxPart(chord, 0.14, 0.05, rx, ry, rz, b.rotY, pitch));
      if (i % 2 === 0) {
        const [px, py, pz] = toWorld(u0 * b.len, y0 + 0.15, lz);
        out.push(makeBoxPart(0.065, 0.22, 0.065, px, py, pz, b.rotY, 0));
      }
    }
  }
  // End stone abutments / piers extending down into lake bed
  for (const end of [-1, 1]) {
    const [ax, ay, az] = toWorld(end * b.len * 0.48, 0.44, 0);
    out.push(makeBoxPart(0.24, 0.28, b.w + 0.08, ax, ay, az, b.rotY, 0));
  }
  return out;
}

function makeRockeryGeo() {
  const parts = [];
  const specs = [
    { cx: 0.0, cy: 0.16, cz: 0.0, rx: 0.34, ry: 0.22, rz: 0.28, seed: 1.7 },
    { cx: 0.18, cy: 0.24, cz: -0.06, rx: 0.22, ry: 0.26, rz: 0.20, seed: 4.1 },
    { cx: -0.16, cy: 0.19, cz: 0.10, rx: 0.24, ry: 0.18, rz: 0.22, seed: 7.3 },
  ];
  for (const sp of specs) {
    const g = new THREE.DodecahedronGeometry(1.0, 1).toNonIndexed();
    if (g.attributes.uv) g.deleteAttribute('uv');
    const pos = g.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const vx = pos.getX(i);
      const vy = pos.getY(i);
      const vz = pos.getZ(i);
      // Craggy stratified limestone folds
      const strata = 1.0 + 0.24 * Math.sin(vy * 5.2 + sp.seed) + 0.16 * Math.cos(vx * 3.8 - vz * 4.2 + sp.seed);
      pos.setXYZ(i, sp.cx + vx * sp.rx * strata, sp.cy + vy * sp.ry * strata, sp.cz + vz * sp.rz * strata);
    }
    g.computeVertexNormals();
    const cols = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const h = THREE.MathUtils.clamp((pos.getY(i) + 0.05) / 0.55, 0, 1);
      const v = 0.62 + 0.42 * h;
      cols[i * 3] = v;
      cols[i * 3 + 1] = v * 0.99;
      cols[i * 3 + 2] = v * 0.95;
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    parts.push(g);
  }
  return mergeGeometries(parts, false);
}

function makeWindingPathGeos() {
  // 真实园路：OSM 圆明园遗址公园步行路网，按山体地形自动细分并贴坡铺设（单 draw call 合批）
  const geos = [];
  const MAX_STEP = 1.0;
  for (const road of ROADS) {
    const { pts, w, bridge } = road;
    for (let i = 0; i < pts.length - 1; i++) {
      const [ax, az] = pts[i];
      const [bx, bz] = pts[i + 1];
      const totalLen = Math.hypot(bx - ax, bz - az);
      if (totalLen < 0.02) continue;
      const subs = bridge ? 1 : Math.max(1, Math.ceil(totalLen / MAX_STEP));
      for (let s = 0; s < subs; s++) {
        const t0 = s / subs;
        const t1 = (s + 1) / subs;
        const x0 = ax + (bx - ax) * t0;
        const z0 = az + (bz - az) * t0;
        const x1 = ax + (bx - ax) * t1;
        const z1 = az + (bz - az) * t1;
        const dx = x1 - x0;
        const dz = z1 - z0;
        const horizLen = Math.hypot(dx, dz);
        if (horizLen < 0.02) continue;
        const mx = (x0 + x1) * 0.5;
        const mz = (z0 + z1) * 0.5;
        const wet = isWaterPoint(mx, mz);
        if (wet && !bridge) continue;
        const ang = Math.atan2(-dz, dx);
        if (bridge) {
          const base = Math.max(0.548, terrainHeightAt(mx, mz) + 0.02);
          geos.push(makeBoxPart(horizLen + 0.06, 0.05, w, mx, base, mz, ang, 0));
        } else {
          const y0 = Math.max(0.49, terrainHeightAt(x0, z0)) + 0.022;
          const y1 = Math.max(0.49, terrainHeightAt(x1, z1)) + 0.022;
          const dy = y1 - y0;
          const segLen = Math.hypot(horizLen, dy);
          const pitch = Math.atan2(dy, horizLen);
          geos.push(makeBoxPart(segLen + 0.05, 0.036, w, mx, (y0 + y1) * 0.5, mz, ang, pitch));
        }
      }
    }
  }
  return geos;
}

/**
 * Creates continuous terrain + West Hills + islands + stone embankments + palace walls + arched bridges + rockeries + paths.
 */
export function createLandscape(scene, season, worldUniforms = null) {
  const group = new THREE.Group();
  group.name = 'ThreeGardens_Landscape';

  // 1. Continuous subdivided terrain (760x760) with ~0.78-unit resolution in gardens & PBR detail
  const size = 760;
  const segs = 224;
  const terrainGeo = new THREE.PlaneGeometry(size, size, segs, segs);
  terrainGeo.rotateX(-Math.PI / 2);

  const posAttr = terrainGeo.attributes.position;
  const uvAttr = terrainGeo.attributes.uv;
  const vCount = posAttr.count;
  const colors = new Float32Array(vCount * 3);
  const inGardenFlag = new Uint8Array(vCount);
  const fieldPatch = new Float32Array(vCount);
  const rand = mulberry32(1744);

  for (let i = 0; i < vCount; i++) {
    const ux = posAttr.getX(i) / 380;
    const uz = posAttr.getZ(i) / 380;
    const x = 85 * ux + 295 * ux * ux * ux;
    const z = 85 * uz + 295 * uz * uz * uz;
    const y = terrainHeightAt(x, z);
    posAttr.setXYZ(i, x, y, z);
    if (uvAttr) uvAttr.setXY(i, x * 0.14, z * 0.14);

    inGardenFlag[i] = GARDEN_POLYS.some((poly) => pointInPoly(x, z, poly)) ? 1 : 0;
    // Deterministic patchwork value for surrounding Haidian fields
    const px = Math.floor((x + 400) / 22);
    const pz = Math.floor((z + 400) / 18);
    fieldPatch[i] = ((Math.sin(px * 12.9898 + pz * 78.233) * 43758.5453) % 1 + 1) % 1;
  }
  terrainGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  terrainGeo.computeVertexNormals();

  const snowUniform = { value: season.snowMix || 0 };
  const terrainPBR = makeTerrainPBRTextures();

  const terrainMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({
      vertexColors: true,
      map: terrainPBR.map,
      normalMap: terrainPBR.normalMap,
      normalScale: new THREE.Vector2(0.75, 0.75),
      roughnessMap: terrainPBR.roughnessMap,
      roughness: 0.94,
      metalness: 0.02,
    }),
    { waterLevel: 0.505, snowUniform, isStoneBank: false, worldUniforms },
  );
  const terrainMesh = new THREE.Mesh(terrainGeo, terrainMat);
  terrainMesh.receiveShadow = true;
  group.add(terrainMesh);

  // 2. Islands & lake stone embankments
  const islandMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({
      color: season.landGarden,
      map: terrainPBR.map,
      normalMap: terrainPBR.normalMap,
      normalScale: new THREE.Vector2(0.75, 0.75),
      roughnessMap: terrainPBR.roughnessMap,
      roughness: 0.90,
    }),
    { waterLevel: 0.505, snowUniform, isStoneBank: false, worldUniforms },
  );
  const rimMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({ color: 0xb9b09f, roughness: 0.78 }),
    { waterLevel: 0.505, snowUniform, isStoneBank: true, worldUniforms },
  );

  for (const isl of ISLANDS) {
    // 岛缘石岸：沿多边形外偏移，顶面 0.545 高于水面 0.505
    const rimPts = offsetPolygon(isl.pts, 0.22);
    group.add(makeShapeMesh(rimPts, 0.40, 0.545, rimMat, false, true, false));
    group.add(makeShapeMesh(isl.pts, 0.46, isl.y, islandMat, true, true, true));
  }

  for (const lake of LAKES) {
    // 湖岸石驳岸环：外偏 0.30，顶 0.545 高于水面，内缘即水线
    const outerRim = offsetPolygon(lake.pts, 0.30);
    group.add(makeRingMesh(outerRim, lake.pts, 0.32, 0.545, rimMat));
  }

  // 3. Detailed perimeter imperial walls + arched marble bridges + winding stone paths + Taihu rockeries
  const wallGeos = [];
  const wallBaseGeos = [];
  const wallCapGeos = [];
  const bridgeGeos = [];

  for (const [[x0, z0], [x1, z1]] of WALL_SEGS) {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = Math.hypot(dx, dz);
    const ang = Math.atan2(-dz, dx);
    const mx = (x0 + x1) * 0.5;
    const mz = (z0 + z1) * 0.5;

    // Stone wall skirt plinth
    wallBaseGeos.push(makeBoxPart(len + 0.36, 0.14, 0.42, mx, 0.52, mz, ang, 0));
    // Crimson masonry wall body
    wallGeos.push(makeBoxPart(len + 0.32, 0.36, 0.30, mx, 0.72, mz, ang, 0));
    // Rhythmic wall pilasters
    const nPilasters = Math.floor(len / 5.5);
    for (let k = 1; k < nPilasters; k++) {
      const t = k / nPilasters;
      wallGeos.push(makeBoxPart(0.24, 0.38, 0.38, x0 + dx * t, 0.72, z0 + dz * t, ang, 0));
    }
    // Pitched dark tile coping cap (two tiered bevels)
    wallCapGeos.push(makeBoxPart(len + 0.40, 0.08, 0.44, mx, 0.92, mz, ang, 0));
    wallCapGeos.push(makeBoxPart(len + 0.42, 0.07, 0.24, mx, 0.98, mz, ang, 0));
  }

  for (const b of BRIDGES) {
    bridgeGeos.push(...makeArchedBridgeGeos(b));
  }

  const wallMat = enhanceArchitectureMaterial(
    new THREE.MeshStandardMaterial({ color: 0x7c2a21, roughness: 0.74 }),
    { isGlaze: false, worldUniforms },
  );
  const capMat = enhanceArchitectureMaterial(
    new THREE.MeshStandardMaterial({ color: 0x34383d, roughness: 0.65 }),
    { isGlaze: false, worldUniforms },
  );
  const marbleMat = enhanceArchitectureMaterial(
    new THREE.MeshStandardMaterial({ color: 0xe3ddd1, roughness: 0.54 }),
    { isGlaze: false, worldUniforms },
  );
  const pathMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({ color: 0x9c927d, roughness: 0.88 }),
    { waterLevel: 0.505, snowUniform, isStoneBank: true, worldUniforms },
  );

  const wallBaseMesh = new THREE.Mesh(mergeGeometries(wallBaseGeos), rimMat);
  wallBaseMesh.receiveShadow = true;
  group.add(wallBaseMesh);

  const wallMesh = new THREE.Mesh(mergeGeometries(wallGeos), wallMat);
  wallMesh.castShadow = true;
  wallMesh.receiveShadow = true;
  group.add(wallMesh);

  const capMesh = new THREE.Mesh(mergeGeometries(wallCapGeos), capMat);
  capMesh.castShadow = true;
  group.add(capMesh);

  const bridgeMesh = new THREE.Mesh(mergeGeometries(bridgeGeos), marbleMat);
  bridgeMesh.castShadow = true;
  bridgeMesh.receiveShadow = true;
  group.add(bridgeMesh);

  const pathGeos = makeWindingPathGeos();
  if (pathGeos.length) {
    const pathMesh = new THREE.Mesh(mergeGeometries(pathGeos), pathMat);
    pathMesh.receiveShadow = true;
    group.add(pathMesh);
  }

  // Sculpted Taihu Garden Rockeries (~360 clustered along lakeshores, islands & hills)
  const rockPlacements = [];
  for (const lake of LAKES) {
    if (lake.pts.length < 8) continue;
    const offPts = offsetPolygon(lake.pts, 0.52);
    for (let i = 0; i < lake.pts.length; i += 2) {
      if (rand() < 0.32) continue;
      const rx = offPts[i][0] + (rand() - 0.5) * 0.4;
      const rz = offPts[i][1] + (rand() - 0.5) * 0.4;
      if (isWaterPoint(rx, rz) || !GARDEN_POLYS.some((poly) => pointInPoly(rx, rz, poly))) continue;
      rockPlacements.push({
        x: rx,
        y: Math.max(0.49, terrainHeightAt(rx, rz)) - 0.04,
        z: rz,
        sx: 0.7 + rand() * 1.1,
        sy: 0.6 + rand() * 1.0,
        sz: 0.7 + rand() * 1.1,
        ry: rand() * Math.PI * 2,
      });
    }
  }
  for (const isl of ISLANDS) {
    for (let i = 0; i < isl.pts.length; i += 4) {
      const [px, pz] = isl.pts[i];
      const rx = isl.cx + (px - isl.cx) * 0.94;
      const rz = isl.cz + (pz - isl.cz) * 0.94;
      rockPlacements.push({
        x: rx,
        y: isl.y - 0.08,
        z: rz,
        sx: 0.6 + rand() * 0.8,
        sy: 0.55 + rand() * 0.75,
        sz: 0.6 + rand() * 0.8,
        ry: rand() * Math.PI * 2,
      });
    }
  }
  for (const hs of HILL_SPECS) {
    for (let k = 0; k < 10; k++) {
      const ang = rand() * Math.PI * 2;
      const rad = 0.25 + rand() * 0.55;
      const rx = hs.x + Math.cos(ang) * hs.rx * rad;
      const rz = hs.z + Math.sin(ang) * hs.rz * rad;
      rockPlacements.push({
        x: rx,
        y: terrainHeightAt(rx, rz) - 0.06,
        z: rz,
        sx: 0.8 + rand() * 1.3,
        sy: 0.7 + rand() * 1.2,
        sz: 0.8 + rand() * 1.3,
        ry: rand() * Math.PI * 2,
      });
    }
  }
  const rockGeo = makeRockeryGeo();
  const rockMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({ color: 0x8e877a, vertexColors: true, roughness: 0.88 }),
    { waterLevel: 0.505, snowUniform, isStoneBank: true, worldUniforms },
  );
  const rockInst = new THREE.InstancedMesh(rockGeo, rockMat, rockPlacements.length);
  rockInst.castShadow = true;
  rockInst.receiveShadow = true;
  const rDummy = new THREE.Object3D();
  rockPlacements.forEach((rp, idx) => {
    rDummy.position.set(rp.x, rp.y, rp.z);
    rDummy.rotation.set(0, rp.ry, 0);
    rDummy.scale.set(rp.sx, rp.sy, rp.sz);
    rDummy.updateMatrix();
    rockInst.setMatrixAt(idx, rDummy.matrix);
  });
  rockInst.instanceMatrix.needsUpdate = true;
  group.add(rockInst);

  function updateSeason(nextSeason) {
    const colAttr = terrainGeo.attributes.color;
    const normAttr = terrainGeo.attributes.normal;
    const cGarden = new THREE.Color(nextSeason.landGarden);
    const cHill = new THREE.Color(nextSeason.hillColor);
    const cRidge = new THREE.Color(
      nextSeason.id === 'winter' ? 0xd2dbe3 : nextSeason.id === 'autumn' ? 0x7a6544 : 0x5c6848,
    );
    const cMtnLow = new THREE.Color(nextSeason.id === 'winter' ? 0x7e8792 : 0x454e3c);
    const cMtnHigh = new THREE.Color(nextSeason.id === 'winter' ? 0xd9e1e8 : 0x5c6252);
    const fieldCols = nextSeason.fieldColors.map((hx) => new THREE.Color(hx));
    const tmp = new THREE.Color();

    for (let i = 0; i < vCount; i++) {
      const x = posAttr.getX(i);
      const y = posAttr.getY(i);
      const z = posAttr.getZ(i);

      if (inGardenFlag[i]) {
        const hillT = smoothstep(0.54, 1.95, y);
        const ridgeT = smoothstep(1.55, 3.2, y);
        const slope = normAttr ? 1.0 - Math.min(1.0, Math.max(0.0, normAttr.getY(i))) : 0;
        const micro = 0.5 + 0.5 * Math.sin(x * 0.19 + Math.cos(z * 0.17) * 1.4) * Math.cos(z * 0.21 - x * 0.08);
        tmp.copy(cGarden).lerp(cHill, hillT).lerp(cRidge, Math.min(0.65, ridgeT * 0.55 + slope * 0.45));
        tmp.offsetHSL((micro - 0.5) * 0.018, (micro - 0.5) * 0.05, (micro - 0.5) * 0.055);
      } else if (x < -72 || z < -135) {
        const mtnT = smoothstep(1.2, 22.0, y);
        const fIdx = Math.min(fieldCols.length - 1, Math.floor(fieldPatch[i] * fieldCols.length));
        tmp.copy(fieldCols[fIdx]).lerp(cMtnLow, smoothstep(0.5, 4.5, y)).lerp(cMtnHigh, mtnT);
      } else {
        const fIdx = Math.min(fieldCols.length - 1, Math.floor(fieldPatch[i] * fieldCols.length));
        tmp.copy(fieldCols[fIdx]);
      }
      colAttr.setXYZ(i, tmp.r, tmp.g, tmp.b);
    }
    colAttr.needsUpdate = true;

    islandMat.color.setHex(nextSeason.landGarden);
    rimMat.color.setHex(nextSeason.id === 'winter' ? 0xd0d6dc : 0xb9b09f);
    pathMat.color.setHex(nextSeason.id === 'winter' ? 0xbec5cc : 0x9c927d);
    rockMat.color.setHex(nextSeason.id === 'winter' ? 0xb8c0c8 : 0x8e877a);
    snowUniform.value = nextSeason.snowMix || 0;
  }

  function addLakesideIslets(lodSlots) {
    const extraIslets = [];
    const edgeRocks = [];
    let seedBase = 400;
    for (const slot of lodSlots || []) {
      seedBase += 13;
      const onBuiltinIsl = ISLANDS.some((isl) => pointInPoly(slot.x, slot.z, isl.pts));
      if (!slot.overWater && slot.slopeDrop > 0.38) {
        for (let k = 0; k < 4 && edgeRocks.length < 220; k++) {
          const ang = (k / 4) * Math.PI * 2 + rand() * 0.6;
          const bx = slot.x + Math.cos(ang) * slot.targetSize * 0.52;
          const bz = slot.z + Math.sin(ang) * slot.targetSize * 0.52;
          if (LAKES.some((lk) => pointInPoly(bx, bz, lk.pts))) continue;
          edgeRocks.push({
            x: bx,
            y: terrainHeightAt(bx, bz) - 0.05,
            z: bz,
            sx: 0.42 + rand() * 0.48,
            sy: 0.38 + rand() * 0.44,
            sz: 0.42 + rand() * 0.48,
            ry: rand() * Math.PI * 2,
          });
        }
      }
    }
    if (edgeRocks.length) {
      const eRockInst = new THREE.InstancedMesh(rockGeo, rockMat, edgeRocks.length);
      eRockInst.castShadow = true;
      eRockInst.receiveShadow = true;
      edgeRocks.forEach((rp, idx) => {
        rDummy.position.set(rp.x, rp.y, rp.z);
        rDummy.rotation.set(0, rp.ry, 0);
        rDummy.scale.set(rp.sx, rp.sy, rp.sz);
        rDummy.updateMatrix();
        eRockInst.setMatrixAt(idx, rDummy.matrix);
      });
      eRockInst.instanceMatrix.needsUpdate = true;
      group.add(eRockInst);
    }
    return extraIslets;
  }

  updateSeason(season);
  scene.add(group);

  return {
    group,
    updateSeason,
    snowUniform,
    terrainPBR,
    addLakesideIslets,
    dispose() {
      terrainPBR.map.dispose();
      terrainPBR.normalMap.dispose();
      terrainPBR.roughnessMap.dispose();
    },
  };
}

/**
 * Animated custom GLSL water across all 8 lakes, connecting canals, and outer Haidian river moat.
 */
export function createWaterSystem(scene, extraIslets = [], worldUniforms = null) {
  const parts = [];
  for (const lake of LAKES) {
    parts.push(makeFlatShapeGeo(lake.pts));
  }
  for (const canal of CANALS) {
    parts.push(makeFlatShapeGeo(canal));
  }
  const mergedWaterGeo = mergeGeometries(parts);

  const waterNormalTex = makeWaterNormalTexture();
  const shoreTex = makeShoreDistanceTexture(LAKES, CANALS, ISLANDS, extraIslets);
  const waterMat = new THREE.ShaderMaterial({
    transparent: false,
    uniforms: {
      uTime: { value: 0 },
      uNormalMap: { value: waterNormalTex },
      uShoreMap: { value: shoreTex },
      uShoreBounds: {
        value: new THREE.Vector4(
          SHORE_MAP_BOUNDS.minX,
          SHORE_MAP_BOUNDS.minZ,
          SHORE_MAP_BOUNDS.maxX - SHORE_MAP_BOUNDS.minX,
          SHORE_MAP_BOUNDS.maxZ - SHORE_MAP_BOUNDS.minZ,
        ),
      },
      uCloudStrength: worldUniforms ? worldUniforms.uCloudStrength : { value: 0.14 },
      uMistColor: worldUniforms ? worldUniforms.uMistColor : { value: new THREE.Color(0xdcc7a4) },
      uMistDensity: worldUniforms ? worldUniforms.uMistDensity : { value: 0.22 },
      uSunDir: { value: new THREE.Vector3(-0.85, 0.25, -0.45).normalize() },
      uSunColor: { value: new THREE.Color(0xffc67c) },
      uDeepColor: { value: new THREE.Color(0x144656) },
      uShallowColor: { value: new THREE.Color(0x236678) },
      uSkyMid: { value: new THREE.Color(0x5d7e9e) },
      uSkyHorizon: { value: new THREE.Color(0xe6be8a) },
      uFogColor: { value: new THREE.Color(0xcda97d) },
      uFogDensity: { value: 0.00175 },
      uNightFactor: { value: 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform sampler2D uNormalMap;
      uniform sampler2D uShoreMap;
      uniform vec4 uShoreBounds;
      uniform float uCloudStrength;
      uniform vec3 uMistColor;
      uniform float uMistDensity;
      uniform vec3 uSunDir;
      uniform vec3 uSunColor;
      uniform vec3 uDeepColor;
      uniform vec3 uShallowColor;
      uniform vec3 uSkyMid;
      uniform vec3 uSkyHorizon;
      uniform vec3 uFogColor;
      uniform float uFogDensity;
      uniform float uNightFactor;
      varying vec3 vWorldPos;

      float wHash(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
      }
      float wNoise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(mix(wHash(i), wHash(i + vec2(1.0, 0.0)), u.x), mix(wHash(i + vec2(0.0, 1.0)), wHash(i + vec2(1.0, 1.0)), u.x), u.y);
      }
      float wFbm(vec2 p) {
        float s = 0.0;
        float a = 0.5;
        for (int i = 0; i < 3; i++) {
          s += a * wNoise(p);
          p = p * 2.03 + vec2(17.1, 31.7);
          a *= 0.5;
        }
        return s;
      }

      void main() {
        vec2 p = vWorldPos.xz;
        float t = uTime * 0.55;

        // Dual-layer tiled capillary ripple normal map + gentle macro swell
        vec3 nA = texture2D(uNormalMap, p * 0.22 + vec2(t * 0.04, -t * 0.03)).xyz * 2.0 - 1.0;
        vec3 nB = texture2D(uNormalMap, p * 0.46 + vec2(-t * 0.03, t * 0.05)).xyz * 2.0 - 1.0;
        float swell = sin(p.x * 1.4 + t) * cos(p.y * 1.3 - t * 0.8) * 0.035;
        vec3 N = normalize(vec3(
          (nA.x + nB.x) * 0.14 + swell,
          1.0,
          (nA.y + nB.y) * 0.14 - swell
        ));

        vec3 V = normalize(cameraPosition - vWorldPos);
        float fresnel = pow(1.0 - max(dot(N, V), 0.0), 4.0);
        fresnel = clamp(fresnel * 0.52 + 0.06, 0.0, 0.58);

        // Baked shoreline distance: shallow jade shore -> deep lake center + bank reflection darkening
        bool inShoreBox = p.x > uShoreBounds.x && p.x < (uShoreBounds.x + uShoreBounds.z)
          && p.y > uShoreBounds.y && p.y < (uShoreBounds.y + uShoreBounds.w);
        vec2 sUv = (p - uShoreBounds.xy) / uShoreBounds.zw;
        float shoreT = inShoreBox ? texture2D(uShoreMap, clamp(sUv, 0.0, 1.0)).r : 1.0;

        float depthNoise = 0.5 + 0.5 * sin(p.x * 0.18 + cos(p.y * 0.21));
        vec3 shallowHue = uShallowColor * vec3(1.10, 1.24, 1.08);
        vec3 baseCol = mix(shallowHue, uDeepColor, smoothstep(0.0, 0.72, shoreT) * (0.76 + 0.24 * depthNoise));
        baseCol *= mix(0.66, 1.0, smoothstep(0.0, 0.30, shoreT));

        // Reflected sky & warm horizon reflection
        vec3 reflCol = mix(uSkyMid, uSkyHorizon, 0.34);
        vec3 col = mix(baseCol, reflCol, fresnel);

        // Animated shoreline meniscus ripple
        float lap = 0.5 + 0.5 * sin(shoreT * 28.0 - uTime * 2.2);
        float edgeMask = 1.0 - smoothstep(0.0, 0.14, shoreT);
        col = mix(col, mix(uSkyHorizon, vec3(0.92, 0.94, 0.92), 0.42), edgeMask * (0.12 + 0.12 * lap) * (1.0 - uNightFactor * 0.68));

        // Moving overhead cloud shadow
        float cloud = wFbm(p * 0.016 + vec2(uTime * 0.014, uTime * 0.008));
        col *= (1.0 - smoothstep(0.46, 0.78, cloud) * uCloudStrength);

        // Golden sun / moon specular glitter
        vec3 L = normalize(uSunDir);
        if (L.y > -0.12) {
          vec3 H = normalize(L + V);
          float specBroad = pow(max(dot(N, H), 0.0), 42.0) * 0.48;
          float specSharp = pow(max(dot(N, H), 0.0), 220.0) * 1.55;
          float vis = smoothstep(-0.10, 0.14, L.y);
          float specMask = mix(1.0, 0.35, uNightFactor);
          col += uSunColor * (specBroad + specSharp) * vis * specMask;
        }

        // Subtle warm night shore glow near central palaces
        if (uNightFactor > 0.1) {
          float centerGlow = exp(-dot(p - vec2(-4.0, -8.0), p - vec2(-4.0, -8.0)) * 0.0014);
          col += vec3(0.24, 0.14, 0.05) * centerGlow * uNightFactor * (0.4 + 0.6 * fresnel);
        }

        // Height-layered low lake mist + exponential squared fog
        float dist = length(cameraPosition - vWorldPos);
        float hMist = smoothstep(78.0, 185.0, dist) * uMistDensity * 0.78;
        col = mix(col, uMistColor, clamp(hMist, 0.0, 0.55));
        float fogFactor = 1.0 - exp(-uFogDensity * uFogDensity * dist * dist);
        float aerialMist = smoothstep(85.0, 260.0, dist) * 0.18;
        col = mix(col, uFogColor, clamp(fogFactor + aerialMist, 0.0, 1.0));

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const waterMesh = new THREE.Mesh(mergedWaterGeo, waterMat);
  waterMesh.position.y = 0.505;
  waterMesh.name = 'ThreeGardens_Water';
  waterMesh.userData.noGtao = true;
  scene.add(waterMesh);

  function update(time, atmo) {
    waterMat.uniforms.uTime.value = time;
    waterMat.uniforms.uSunDir.value.copy(atmo.sunDir);
    waterMat.uniforms.uSunColor.value.copy(atmo.sunColor);
    waterMat.uniforms.uDeepColor.value.copy(atmo.waterDeep);
    waterMat.uniforms.uShallowColor.value.copy(atmo.waterShallow);
    waterMat.uniforms.uSkyMid.value.copy(atmo.skyMid);
    waterMat.uniforms.uSkyHorizon.value.copy(atmo.skyHorizon);
    waterMat.uniforms.uFogColor.value.copy(atmo.fogColor);
    waterMat.uniforms.uFogDensity.value = atmo.fogDensity;
    waterMat.uniforms.uNightFactor.value = atmo.nightFactor;
  }

  return {
    mesh: waterMesh,
    update,
    dispose() {
      waterNormalTex.dispose();
      shoreTex.dispose();
    },
  };
}

/**
 * Intro cloud-parting mist planes that gently drift outward and fade in ~2.2 seconds.
 */
export function createIntroClouds(scene) {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createRadialGradient(128, 128, 12, 128, 128, 124);
  grad.addColorStop(0, 'rgba(252, 249, 243, 0.92)');
  grad.addColorStop(0.45, 'rgba(248, 243, 234, 0.65)');
  grad.addColorStop(1, 'rgba(248, 243, 234, 0.0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);

  const tex = new THREE.CanvasTexture(canvas);
  const group = new THREE.Group();
  group.userData.noGtao = true;
  const puffs = [
    { x: -18, y: 26, z: 34, s: 56, vx: -14, vz: 6 },
    { x: 16, y: 24, z: 36, s: 60, vx: 15, vz: 5 },
    { x: -4, y: 31, z: 24, s: 52, vx: -5, vz: -10 },
    { x: 22, y: 29, z: 18, s: 50, vx: 16, vz: -8 },
    { x: -24, y: 28, z: 16, s: 48, vx: -16, vz: -7 },
  ];

  const sprites = puffs.map((p) => {
    const mat = new THREE.SpriteMaterial({
      map: tex,
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
      fog: false,
    });
    const sp = new THREE.Sprite(mat);
    sp.userData.noGtao = true;
    sp.position.set(p.x, p.y, p.z);
    sp.scale.set(p.s, p.s * 0.55, 1);
    group.add(sp);
    return { sp, mat, ...p };
  });

  scene.add(group);
  let done = false;

  function update(elapsed) {
    if (done) return;
    const t = clamp01(elapsed / 2.2);
    const fade = 1.0 - smoothstep(0.12, 1.0, t);
    for (const p of sprites) {
      p.sp.position.x = p.x + p.vx * t;
      p.sp.position.z = p.z + p.vz * t;
      p.sp.position.y = p.y + t * 5.0;
      p.mat.opacity = 0.88 * fade;
    }
    if (t >= 1.0) {
      done = true;
      group.visible = false;
    }
  }

  function reset() {
    done = false;
    group.visible = true;
  }

  return { group, update, reset };
}

