import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { renderMhsCard } from './modelHotspots.js';
import { rescueLegacyMaterial } from './legacyMaterialRescue.js';

const ELEVATION_PRESETS = {
  eye: { polarDeg: 80, distMul: 0.86, targetYOffset: 0.8, label: '人视', labelEn: 'Eye' },
  oblique: { polarDeg: 64, distMul: 1.0, targetYOffset: 0.0, label: '微俯', labelEn: 'Low' },
  aerial: { polarDeg: 38, distMul: 1.18, targetYOffset: -0.6, label: '鸟瞰', labelEn: 'Aerial' },
};

const LIGHT_PRESETS = {
  afternoon: {
    label: '午后',
    labelEn: 'Day',
    elevationDeg: 24,
    azimuthDeg: 48,
    sunColor: 0xffdca8,
    sunIntensity: 4.4,
    hemiSky: 0xa2c8f0,
    hemiGround: 0x564c38,
    hemiIntensity: 0.56,
    envIntensity: 0.42,
    fillColor: 0xa0c2e8,
    fillIntensity: 0.28,
    fogColor: 0xd5e0ea,
    fogNear: 205,
    fogFar: 720,
    exposure: 0.94,
    skyTurbidity: 2.8,
    skyRayleigh: 1.4,
    skyMie: 0.0032,
    skyMieG: 0.78,
    gtaoBlend: 0.62,
    skyEnvScale: 0.26,
    waterColor: 0x26444a,
  },
  morning: {
    label: '晨雾',
    labelEn: 'Mist',
    elevationDeg: 19,
    azimuthDeg: 78,
    sunColor: 0xffe6c8,
    sunIntensity: 3.7,
    hemiSky: 0xbad0eb,
    hemiGround: 0x5a5244,
    hemiIntensity: 0.62,
    envIntensity: 0.46,
    fillColor: 0xc0d4e8,
    fillIntensity: 0.34,
    fogColor: 0xdde5eb,
    fogNear: 145,
    fogFar: 580,
    exposure: 0.96,
    skyTurbidity: 4.8,
    skyRayleigh: 1.15,
    skyMie: 0.006,
    skyMieG: 0.76,
    gtaoBlend: 0.58,
    skyEnvScale: 0.28,
    waterColor: 0x354d52,
  },
  sunset: {
    label: '夕阳',
    labelEn: 'Dusk',
    elevationDeg: 11.5,
    azimuthDeg: -64,
    sunColor: 0xff9f54,
    sunIntensity: 5.1,
    hemiSky: 0x90a2cc,
    hemiGround: 0x4f3828,
    hemiIntensity: 0.46,
    envIntensity: 0.34,
    fillColor: 0x849fcf,
    fillIntensity: 0.30,
    fogColor: 0xddb99c,
    fogNear: 175,
    fogFar: 660,
    exposure: 0.94,
    skyTurbidity: 8.2,
    skyRayleigh: 2.25,
    skyMie: 0.010,
    skyMieG: 0.84,
    gtaoBlend: 0.66,
    skyEnvScale: 0.22,
    waterColor: 0x383a3e,
  },
};

const WATER_INCLUDE_RE = /(water|lake|pond|canal|stream|brook|fountain|pool|moat|水|湖|池|河|溪|泉|荷塘)/i;
const WATER_EXCLUDE_RE = /(bed|silt|bank|revet|shore|wall|bridge|lotus|leaf|pad|boat|jet|spray|mist|底|泥|岸|驳|桥|荷叶|莲|船|喷)/i;
const FOLIAGE_MASK_RE = /(松冠|pine_bough)/i;

let cachedWaterNormal = null;
let cachedGroundTex = null;
let cachedOuterFoliageTex = null;
let cachedApronTex = null;

function degToRad(d) {
  return (d * Math.PI) / 180;
}

function sunDirFromAngles(elevDeg, azDeg) {
  const phi = degToRad(90 - elevDeg);
  const theta = degToRad(azDeg);
  return new THREE.Vector3().setFromSphericalCoords(1, phi, theta).normalize();
}

function makeSeededRng(seed = 1725) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function parseCameraSpec(spec) {
  if (!spec || typeof spec !== 'string') return { azimuthDeg: -34, distHint: null };
  const parts = spec.trim().split(/\s+/);
  const azMatch = parts[0]?.match(/^(-?\d+(?:\.\d+)?)deg$/i);
  const distMatch = parts[2]?.match(/^(\d+(?:\.\d+)?)m$/i);
  // Normalize model-viewer azimuth into Three.js [-180, 180]
  let az = azMatch ? parseFloat(azMatch[1]) : -34;
  while (az > 180) az -= 360;
  while (az < -180) az += 360;
  return { azimuthDeg: az, distHint: distMatch ? parseFloat(distMatch[1]) : null };
}

function parseTargetSpec(spec) {
  if (!spec || typeof spec !== 'string') return null;
  const nums = spec.trim().split(/\s+/).map((tok) => parseFloat(tok.replace(/m$/i, '')));
  if (nums.length === 3 && nums.every((n) => Number.isFinite(n))) {
    return new THREE.Vector3(nums[0], nums[1], nums[2]);
  }
  return null;
}

function getWaterNormalTexture() {
  if (cachedWaterNormal) return cachedWaterNormal;
  const S = 256;
  const canvas = document.createElement('canvas');
  canvas.width = S;
  canvas.height = S;
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(S, S);
  const data = img.data;
  const tau = Math.PI * 2;
  for (let y = 0; y < S; y++) {
    const v = (y / S) * tau;
    for (let x = 0; x < S; x++) {
      const u = (x / S) * tau;
      // Seamless multi-frequency gentle lake ripples
      const dx =
        0.16 * Math.cos(u * 3 + v * 2) +
        0.12 * Math.cos(u * 7 - v * 4 + 0.8) +
        0.08 * Math.cos(u * 13 + v * 9 + 1.9);
      const dy =
        0.16 * Math.sin(u * 2 + v * 4 + 0.5) +
        0.11 * Math.sin(u * 6 - v * 8 + 1.4) +
        0.08 * Math.sin(u * 11 + v * 12 + 2.3);
      const dz = 1.0;
      const inv = 1 / Math.hypot(dx, dy, dz);
      const idx = (y * S + x) * 4;
      data[idx] = Math.round((dx * inv * 0.5 + 0.5) * 255);
      data[idx + 1] = Math.round((dy * inv * 0.5 + 0.5) * 255);
      data[idx + 2] = Math.round((dz * inv * 0.5 + 0.5) * 255);
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(16, 16);
  tex.anisotropy = 4;
  cachedWaterNormal = tex;
  return tex;
}

function getGardenGroundTexture() {
  if (cachedGroundTex) return cachedGroundTex;
  const S = 512;
  const canvas = document.createElement('canvas');
  canvas.width = S;
  canvas.height = S;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#4c5438';
  ctx.fillRect(0, 0, S, S);
  const rng = makeSeededRng(1744);
  for (let i = 0; i < 6500; i++) {
    const x = rng() * S;
    const y = rng() * S;
    const r = 2 + rng() * 18;
    const pick = rng();
    if (pick < 0.34) ctx.fillStyle = 'rgba(60, 70, 42, 0.22)';
    else if (pick < 0.62) ctx.fillStyle = 'rgba(90, 82, 54, 0.18)';
    else if (pick < 0.84) ctx.fillStyle = 'rgba(42, 52, 30, 0.20)';
    else if (pick < 0.94) ctx.fillStyle = 'rgba(116, 98, 62, 0.14)';
    else ctx.fillStyle = 'rgba(136, 114, 68, 0.10)';
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  for (let i = 0; i < 4200; i++) {
    const x = rng() * S;
    const y = rng() * S;
    ctx.fillStyle = rng() < 0.5 ? 'rgba(26, 32, 18, 0.30)' : 'rgba(94, 86, 50, 0.20)';
    ctx.fillRect(x, y, 2, 2);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(42, 42);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  cachedGroundTex = tex;
  return tex;
}

function getOuterFoliageTexture() {
  if (cachedOuterFoliageTex) return cachedOuterFoliageTex;
  const S = 256;
  const canvas = document.createElement('canvas');
  canvas.width = S;
  canvas.height = S;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, S, S);
  const rng = makeSeededRng(1752);
  const cx = S * 0.5;
  const cy = S * 0.52;

  ctx.strokeStyle = 'rgba(64, 48, 32, 0.9)';
  ctx.lineWidth = 3;
  for (let i = 0; i < 7; i++) {
    const a = (i / 7) * Math.PI * 2 + rng() * 0.5;
    const ln = 42 + rng() * 44;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(a) * ln, cy + Math.sin(a) * ln);
    ctx.stroke();
  }

  for (let i = 0; i < 520; i++) {
    const a = rng() * Math.PI * 2;
    const r = Math.pow(rng(), 0.56) * (S * 0.42);
    const lx = cx + Math.cos(a) * r;
    const ly = cy + Math.sin(a) * r * 0.92;
    const shade = Math.floor(175 + (1 - r / (S * 0.45)) * -28 + rng() * 72);
    const rx = 5 + rng() * 9;
    const ry = 2.6 + rng() * 4.8;
    ctx.save();
    ctx.translate(lx, ly);
    ctx.rotate(rng() * Math.PI * 2);
    ctx.fillStyle = `rgb(${Math.min(255, shade + 8)}, ${Math.min(255, shade + 8)}, ${Math.min(255, shade)})`;
    ctx.beginPath();
    ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  cachedOuterFoliageTex = tex;
  return tex;
}

function getPerimeterApronTexture() {
  if (cachedApronTex) return cachedApronTex;
  const S = 512;
  const canvas = document.createElement('canvas');
  canvas.width = S;
  canvas.height = S;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, S, S);
  const g = ctx.createRadialGradient(S / 2, S / 2, S * 0.28, S / 2, S / 2, S * 0.5);
  g.addColorStop(0.0, 'rgba(34, 30, 22, 0.68)');
  g.addColorStop(0.5, 'rgba(42, 38, 28, 0.36)');
  g.addColorStop(1.0, 'rgba(42, 38, 28, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, S, S);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  cachedApronTex = tex;
  return tex;
}

function isWaterMaterial(matName = '') {
  return WATER_INCLUDE_RE.test(matName) && !WATER_EXCLUDE_RE.test(matName);
}

/**
 * Create surrounding imperial landscape:
 * - Waterside scenes: seamless reflective ripple lake extending to distant tree-lined shores
 * - Land scenes: seamless autumn turf disc + soft earth apron + outer autumn grove
 * Both share the misty Western Hills (西山) horizon silhouette.
 */
function createSurroundingEnvironment(modelBox, envInfo, lightPreset) {
  const group = new THREE.Group();
  group.name = 'ymy_surrounding_env';

  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  modelBox.getSize(size);
  modelBox.getCenter(center);

  const surfaceY = envInfo.surfaceY;
  let outerWaterMat = null;

  if (envInfo.isWaterside) {
    outerWaterMat = new THREE.MeshStandardMaterial({
      color: lightPreset.waterColor,
      roughness: 0.14,
      metalness: 0.10,
      normalMap: getWaterNormalTexture().clone(),
      normalScale: new THREE.Vector2(0.22, 0.22),
      envMapIntensity: 1.45,
    });
    outerWaterMat.normalMap.needsUpdate = true;
    outerWaterMat.normalMap.repeat.set(42, 42);
    const lake = new THREE.Mesh(new THREE.CircleGeometry(720, 96), outerWaterMat);
    lake.rotation.x = -Math.PI / 2;
    lake.position.set(center.x, surfaceY, center.z);
    lake.receiveShadow = true;
    group.add(lake);
  } else {
    const groundMat = new THREE.MeshStandardMaterial({
      map: getGardenGroundTexture(),
      roughness: 0.96,
      metalness: 0.0,
      color: 0xffffff,
    });
    const ground = new THREE.Mesh(new THREE.CircleGeometry(720, 96), groundMat);
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(center.x, surfaceY, center.z);
    ground.receiveShadow = true;
    group.add(ground);

    const apron = new THREE.Mesh(
      new THREE.PlaneGeometry(size.x * 1.48, size.z * 1.48),
      new THREE.MeshBasicMaterial({
        map: getPerimeterApronTexture(),
        transparent: true,
        depthWrite: false,
      }),
    );
    apron.rotation.x = -Math.PI / 2;
    apron.position.set(center.x, surfaceY + 0.03, center.z);
    group.add(apron);
  }

  // Feathered outer autumn grove (soft upward-normal shader prevents dark double-sided card flips!)
  const rng = makeSeededRng(1736);
  const treeCount = envInfo.isWaterside ? 110 : 135;
  const trunkGeo = new THREE.CylinderGeometry(0.18, 0.34, 5.2, 6);
  trunkGeo.translate(0, 2.6, 0);
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x433528, roughness: 0.95 });

  const leafTex = getOuterFoliageTexture();
  const cardGeo = new THREE.PlaneGeometry(1.0, 1.0);
  const cardMat = new THREE.MeshStandardMaterial({
    map: leafTex,
    alphaTest: 0.38,
    side: THREE.DoubleSide,
    roughness: 0.95,
    metalness: 0.0,
  });
  // Keep foliage shading consistently upward-lit regardless of gl_FrontFacing flip
  cardMat.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <normal_fragment_begin>',
      `#include <normal_fragment_begin>
      normal = normalize( ( viewMatrix * vec4( 0.0, 0.90, 0.32, 0.0 ) ).xyz );
      nonPerturbedNormal = normal;`,
    );
  };

  const CARDS_PER_TREE = 12;
  const trunks = new THREE.InstancedMesh(trunkGeo, trunkMat, treeCount);
  const cards = new THREE.InstancedMesh(cardGeo, cardMat, treeCount * CARDS_PER_TREE);
  trunks.castShadow = false;
  trunks.receiveShadow = true;
  cards.castShadow = false;
  cards.receiveShadow = false;

  // For waterside scenes, wrap the outer horizon with a continuous soft undulating green shoreline ring
  // instead of isolated circular brown dots under individual trees!
  if (envInfo.isWaterside) {
    const shoreR = Math.max(108, Math.hypot(size.x, size.z) * 1.15);
    const shoreShape = new THREE.Shape();
    shoreShape.absarc(0, 0, 720, 0, Math.PI * 2, false);
    const hole = new THREE.Path();
    const hSegs = 96;
    for (let i = 0; i <= hSegs; i++) {
      const a = (i / hSegs) * Math.PI * 2;
      const r = shoreR + 18 * Math.sin(a * 3 + 0.5) + 12 * Math.cos(a * 5 - 0.8) + 7 * Math.sin(a * 9 + 1.4);
      const px = Math.cos(a) * r;
      const py = Math.sin(a) * r;
      if (i === 0) hole.moveTo(px, py);
      else hole.lineTo(px, py);
    }
    shoreShape.holes.push(hole);
    const shoreGeo = new THREE.ShapeGeometry(shoreShape, 48);
    const shoreMat = new THREE.MeshStandardMaterial({
      map: getGardenGroundTexture(),
      roughness: 0.96,
      metalness: 0.0,
      color: 0xffffff,
    });
    const shore = new THREE.Mesh(shoreGeo, shoreMat);
    shore.rotation.x = -Math.PI / 2;
    shore.position.set(center.x, surfaceY + 0.14, center.z);
    shore.receiveShadow = true;
    group.add(shore);
  }

  const palette = [
    new THREE.Color('#3b5f33'),
    new THREE.Color('#496d38'),
    new THREE.Color('#5d783b'),
    new THREE.Color('#a4883e'),
    new THREE.Color('#8d6034'),
    new THREE.Color('#6c5e36'),
  ];

  const clearHalfX = size.x * 0.5 + 12;
  const clearHalfZ = size.z * 0.5 + 12;
  const shoreBaseR = Math.max(108, Math.hypot(size.x, size.z) * 1.15);
  const minR = envInfo.isWaterside ? shoreBaseR + 14 : Math.max(54, Math.hypot(size.x, size.z) * 0.56);
  const dummy = new THREE.Object3D();
  let tIdx = 0;
  let cIdx = 0;
  let guard = 0;
  while (tIdx < treeCount && guard < 2400) {
    guard++;
    const ang = rng() * Math.PI * 2;
    let rad;
    if (envInfo.isWaterside) {
      const innerEdge = shoreBaseR + 18 * Math.sin(ang * 3 + 0.5) + 12 * Math.cos(ang * 5 - 0.8) + 7 * Math.sin(ang * 9 + 1.4);
      rad = innerEdge + 8 + Math.pow(rng(), 0.72) * 140;
    } else {
      rad = minR + Math.pow(rng(), 0.72) * 165;
    }
    const tx = center.x + Math.cos(ang) * rad;
    const tz = center.z + Math.sin(ang) * rad;
    if (!envInfo.isWaterside && Math.abs(tx - center.x) < clearHalfX && Math.abs(tz - center.z) < clearHalfZ) continue;
    if (tz > center.z + 18 && Math.abs(tx - center.x) < 30 && rad < minR + 55) continue;

    const sc = 1.0 + rng() * 1.35;
    dummy.position.set(tx, surfaceY + (envInfo.isWaterside ? 0.04 : -0.1), tz);
    dummy.rotation.set(0, rng() * Math.PI * 2, 0);
    dummy.scale.set(sc, sc * (0.95 + rng() * 0.45), sc);
    dummy.updateMatrix();
    trunks.setMatrixAt(tIdx++, dummy.matrix);

    const baseCol = palette[Math.floor(rng() * palette.length)];
    for (let k = 0; k < CARDS_PER_TREE; k++) {
      const layer = k < 4 ? 0 : k < 8 ? 1 : 2;
      const ca = (k / CARDS_PER_TREE) * Math.PI * 2 + rng() * 0.6;
      const cr = (layer === 2 ? 0.7 : 1.7 + rng() * 1.35) * sc;
      const cy = surfaceY + (4.2 + layer * 2.1 + rng() * 1.35) * sc;
      const cSize = (layer === 2 ? 4.6 : 5.6 + rng() * 2.2) * sc;
      dummy.position.set(tx + Math.cos(ca) * cr, cy, tz + Math.sin(ca) * cr);
      dummy.rotation.set(
        (k % 3 === 0 ? Math.PI * 0.36 : 0.25) + (rng() - 0.5) * 0.65,
        rng() * Math.PI * 2,
        (rng() - 0.5) * 0.45,
      );
      dummy.scale.set(cSize, cSize * (0.85 + rng() * 0.25), 1);
      dummy.updateMatrix();
      cards.setMatrixAt(cIdx, dummy.matrix);
      cards.setColorAt(
        cIdx,
        baseCol.clone().offsetHSL((rng() - 0.5) * 0.03, (rng() - 0.5) * 0.05, (layer - 1) * 0.04 + (rng() - 0.45) * 0.05),
      );
      cIdx++;
    }
  }
  trunks.count = tIdx;
  cards.count = cIdx;
  trunks.instanceMatrix.needsUpdate = true;
  cards.instanceMatrix.needsUpdate = true;
  if (cards.instanceColor) cards.instanceColor.needsUpdate = true;
  group.add(trunks, cards);

  // Distant layered Western Hills (西山) horizon silhouette
  const segR = 144;
  const hillGeo = new THREE.CylinderGeometry(490, 540, 1, segR, 1, true);
  const pos = hillGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    if (y > 0) {
      const ang = Math.atan2(z, x);
      const nwBoost = 0.55 + 0.90 * Math.max(0, Math.cos(ang + Math.PI * 0.72));
      const ridge =
        (28 +
          19 * Math.sin(ang * 3 + 0.4) +
          12 * Math.cos(ang * 7 - 0.9) +
          6 * Math.sin(ang * 13 + 1.8)) *
        nwBoost;
      pos.setY(i, Math.max(5, ridge));
    } else {
      pos.setY(i, -6);
    }
  }
  hillGeo.computeVertexNormals();
  const hillMat = new THREE.MeshStandardMaterial({
    color: 0x4b5f5e,
    roughness: 1.0,
    metalness: 0.0,
    side: THREE.BackSide,
  });
  const hills = new THREE.Mesh(hillGeo, hillMat);
  hills.position.set(center.x, surfaceY, center.z);
  group.add(hills);

  return { group, outerWaterMat };
}

function buildOutdoorEnvScene(preset, sunVec) {
  const envScene = new THREE.Scene();
  const skyGeo = new THREE.SphereGeometry(120, 32, 16);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    uniforms: {
      topColor: { value: new THREE.Color(preset.hemiSky).multiplyScalar(0.85) },
      horizonColor: { value: new THREE.Color(preset.fogColor).multiplyScalar(0.95) },
      bottomColor: { value: new THREE.Color(preset.hemiGround).multiplyScalar(0.65) },
      sunDir: { value: sunVec.clone() },
      sunTint: { value: new THREE.Color(preset.sunColor) },
      envScale: { value: preset.skyEnvScale ?? 0.26 },
    },
    vertexShader: `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = normalize(wp.xyz);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform vec3 topColor;
      uniform vec3 horizonColor;
      uniform vec3 bottomColor;
      uniform vec3 sunDir;
      uniform vec3 sunTint;
      uniform float envScale;
      varying vec3 vWorldPos;
      void main() {
        vec3 d = normalize(vWorldPos);
        float h = d.y;
        vec3 col = h >= 0.0
          ? mix(horizonColor, topColor, pow(clamp(h, 0.0, 1.0), 0.55))
          : mix(horizonColor * 0.65, bottomColor, pow(clamp(-h, 0.0, 1.0), 0.45));
        float sunDot = max(dot(d, normalize(sunDir)), 0.0);
        col += sunTint * (pow(sunDot, 24.0) * 0.65 + pow(sunDot, 180.0) * 1.4);
        gl_FragColor = vec4(col * (envScale * 4.0), 1.0);
      }
    `,
  });
  envScene.add(new THREE.Mesh(skyGeo, skyMat));
  return envScene;
}

/** Enhance all loaded GLB meshes (shadows, anisotropy, alpha-cutout pines, reflective water) and detect waterline. */
function enhanceLoadedModel(root, modelBox) {
  const modelSize = new THREE.Vector3();
  modelBox.getSize(modelSize);
  const modelArea = Math.max(1, modelSize.x * modelSize.z);
  let largestWaterArea = 0;
  let waterY = null;
  const waterNormal = getWaterNormalTexture();
  const tmpBox = new THREE.Box3();
  const tmpSize = new THREE.Vector3();

  root.traverse((obj) => {
    if (!obj.isMesh) return;
    obj.castShadow = true;
    obj.receiveShadow = true;

    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    let meshHasWater = false;
    mats.forEach((mat) => {
      if (!mat) return;
      const isAlphaMask = mat.alphaTest > 0 || FOLIAGE_MASK_RE.test(mat.name || '');
      if (isAlphaMask) {
        mat.alphaTest = 0.38;
        mat.side = THREE.DoubleSide;
        mat.transparent = false;
        mat.depthWrite = true;
        mat.roughness = 0.88;
        mat.metalness = 0.0;
        mat.color.setRGB(0.88, 0.90, 0.84);
        if (mat.map) {
          mat.map.anisotropy = 4;
          mat.map.wrapS = THREE.ClampToEdgeWrapping;
          mat.map.wrapT = THREE.ClampToEdgeWrapping;
        }
        if ('envMapIntensity' in mat) mat.envMapIntensity = 0.55;
        mat.needsUpdate = true;
        return;
      }

      if (isWaterMaterial(mat.name || '')) {
        meshHasWater = true;
        obj.castShadow = false;
        mat.color.setHex(0x26444a);
        mat.roughness = 0.14;
        mat.metalness = 0.10;
        if (!mat.normalMap) {
          mat.normalMap = waterNormal;
          mat.normalScale = new THREE.Vector2(0.22, 0.22);
        }
        if ('envMapIntensity' in mat) mat.envMapIntensity = 1.45;
        mat.needsUpdate = true;
        return;
      }

      // Rescue legacy procedural materials that lost baseColorFactor -> pure white on glTF export
      rescueLegacyMaterial(mat);

      if (mat.map) mat.map.anisotropy = 8;
      if (mat.normalMap) mat.normalMap.anisotropy = 8;
      if (mat.roughnessMap) mat.roughnessMap.anisotropy = 8;

      if (!mat.map && !mat.roughnessMap && (mat.metalness ?? 0) < 0.25) {
        if ((mat.roughness ?? 0.5) < 0.42) {
          mat.roughness = 0.50;
        }
      }
      if ('envMapIntensity' in mat) {
        mat.envMapIntensity = (mat.metalness ?? 0) > 0.5 ? 1.25 : 0.72;
      }
      mat.needsUpdate = true;
    });

    if (meshHasWater) {
      tmpBox.setFromObject(obj);
      tmpBox.getSize(tmpSize);
      const area = tmpSize.x * tmpSize.z;
      if (area > largestWaterArea && tmpSize.y < 1.5 && tmpBox.max.y <= 1.2) {
        largestWaterArea = area;
        waterY = tmpBox.max.y;
      }
    }
  });

  const isWaterside = waterY !== null && largestWaterArea >= modelArea * 0.14;
  let surfaceY;
  if (isWaterside) {
    surfaceY = Math.min(waterY - 0.06, -0.08);
  } else if (modelBox.min.y >= -1.2) {
    surfaceY = Math.min(-0.05, modelBox.min.y + 0.48);
  } else {
    surfaceY = -0.45;
  }
  return { isWaterside, waterY, surfaceY };
}

/**
 * Mount a photorealistic Three.js WebGL architectural viewer with:
 * - Physical Sky + controlled outdoor IBL + 2048 PCFSoft sun shadows + GTAO + AgX
 * - Auto water-material ripples & sky reflection for waterside scenes
 * - Seamless landscape/lake extension & Western Hills horizon
 * - Horizon-locked OrbitControls (360° horizontal spin only) + 3 elevation & 3 lighting presets
 * - Projected 3D hotspots compatible with modelHotspots.json
 */
export function mountThreeViewer(container, options = {}) {
  const {
    glbUrl,
    fallbackUrl = null,
    lodUrl = null,
    lodFallbackUrl = null,
    hotspots = [],
    en = false,
    cameraSpec = '',
    targetSpec = '',
    initialElevation = 'oblique',
    initialLight = 'afternoon',
    initialAzimuthDeg = null,
    groundY = null,
    autoRotate = false,
    showControls = true,
    showHotspotToggle = true,
    growth: growthOption = true,
    compact = false,
    onLoad = null,
    onError = null,
  } = options;

  const parsedCam = parseCameraSpec(cameraSpec);
  const parsedTarget = parseTargetSpec(targetSpec);
  const startAzimuth = initialAzimuthDeg ?? parsedCam.azimuthDeg;

  container.innerHTML = '';
  container.classList.add('tv-root');
  container.classList.toggle('tv-compact', Boolean(compact));

  const width = container.clientWidth || 1280;
  const height = container.clientHeight || 720;

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(width, height);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = LIGHT_PRESETS[initialLight]?.exposure ?? 0.94;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.localClippingEnabled = true;
  renderer.domElement.className = 'tv-canvas';
  renderer.domElement.tabIndex = 0;
  renderer.domElement.setAttribute('role', 'img');
  renderer.domElement.setAttribute('aria-label', en ? 'Interactive 3D model. Drag to rotate; arrow keys rotate; plus and minus zoom; Home resets.' : '可交互三维模型。拖动旋转；方向键旋转；加减号缩放；Home 重置视角。');
  container.appendChild(renderer.domElement);
  let contextLost = false;
  renderer.domElement.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    contextLost = true;
    const el = container.querySelector('.tv-loading');
    if (el) {
      el.style.display = '';
      el.textContent = en ? 'WebGL context lost — reload the page to restore the 3D view.' : 'WebGL 上下文丢失，请刷新页面恢复三维视图。';
    }
  });
  renderer.domElement.addEventListener('webglcontextrestored', () => {
    contextLost = false;
    dirty = true;
  });

  const scene = new THREE.Scene();
  const initL = LIGHT_PRESETS[initialLight] || LIGHT_PRESETS.afternoon;
  const fog = new THREE.Fog(initL.fogColor, initL.fogNear, initL.fogFar);
  scene.fog = fog;

  const camera = new THREE.PerspectiveCamera(34, width / height, 0.5, 2200);
  camera.position.set(-54, 34, 62);

  const sky = new Sky();
  sky.scale.setScalar(1800);
  scene.add(sky);

  const sunLight = new THREE.DirectionalLight(initL.sunColor, initL.sunIntensity);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.bias = -0.00032;
  sunLight.shadow.normalBias = 0.036;
  sunLight.shadow.radius = 2.0;
  scene.add(sunLight);
  scene.add(sunLight.target);

  const fillLight = new THREE.DirectionalLight(initL.fillColor, initL.fillIntensity);
  scene.add(fillLight);

  const hemiLight = new THREE.HemisphereLight(initL.hemiSky, initL.hemiGround, initL.hemiIntensity);
  scene.add(hemiLight);

  const pmrem = new THREE.PMREMGenerator(renderer);
  let envRT = null;
  let outerWaterMat = null;
  let mixer = null;
  const clock = new THREE.Clock();

  const controls = new OrbitControls(camera, renderer.domElement);
  renderer.domElement.style.touchAction = 'pan-y';
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.enablePan = false;
  controls.enableRotate = true;
  controls.enableZoom = true;
  controls.autoRotate = Boolean(autoRotate);
  controls.autoRotateSpeed = 0.35;

  let modelRoot = null;
  let envGroup = null;
  let previewActive = false;
  let fullReady = false;
  let modelCenter = parsedTarget ? parsedTarget.clone() : new THREE.Vector3(0, 4.0, 0);
  let modelRadius = 46;
  let defaultDist = 92;
  let currentElevation = ELEVATION_PRESETS[initialElevation] ? initialElevation : 'oblique';
  let currentLight = LIGHT_PRESETS[initialLight] ? initialLight : 'afternoon';
  let hotspotsVisible = true;
  let transition = null;
  let disposed = false;
  let dirty = true;
  let rafId = 0;
  const apiCleanup = [];
  let inView = true;

  // 生长复原（Growth restoration）：按模型高度由下而上逐层揭示，适用于任意 GLB 结构。
  const growth = {
    enabled: growthOption !== false,
    active: false,
    playing: false,
    progress: 1,
    available: false,
    minY: 0,
    maxY: 1,
    cutY: 1,
    box: null,
    center: new THREE.Vector3(),
    radius: 10,
    meshes: [],
    pieces: [],
    saved: new Map(),
    clippingOn: false,
    lastTick: 0,
    sweep: null,
    ringMat: null,
    discMat: null,
    reduced: typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false,
  };
  const growthPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e6);
  const GROWTH_MS = 7600;
  const growthText = en
    ? {
        start: 'Build-up', play: 'Play build-up restoration', pause: 'Pause build-up restoration', exit: 'Complete',
        range: 'Build-up progress (site, halls, then garden)',
        stages: ['Base', 'Columns', 'Beams', 'Roofs', 'Landscape'],
        cuts: [0.14, 0.4, 0.64, 0.86, 1.01],
      }
    : {
        start: '搭建复原', play: '播放搭建复原', pause: '暂停搭建复原', exit: '完整',
        range: '搭建复原进度（台基 → 殿宇 → 花木逐件落位）',
        stages: ['台基', '立柱', '梁架', '覆瓦', '成景'],
        cuts: [0.14, 0.4, 0.64, 0.86, 1.01],
      };

  let pageVisible = typeof document === 'undefined' ? true : !document.hidden;
  if (typeof document !== 'undefined') {
    const onVis = () => {
      pageVisible = !document.hidden;
      if (pageVisible) scheduleRender();
    };
    document.addEventListener('visibilitychange', onVis);
    apiCleanup.push(() => document.removeEventListener('visibilitychange', onVis));
  }
  const viewIO = typeof IntersectionObserver !== 'undefined'
    ? new IntersectionObserver((entries) => {
        inView = Boolean(entries[0] && entries[0].isIntersecting);
        if (inView) scheduleRender();
      }, { threshold: 0.01 })
    : null;

  // Post-processing (AgX OutputPass + GTAOPass + very subtle bloom)
  let composer = null;
  let gtaoPass = null;
  let bloomPass = null;
  try {
    const rt = new THREE.WebGLRenderTarget(width, height, {
      type: THREE.HalfFloatType,
      samples: renderer.capabilities.isWebGL2 ? 4 : 0,
    });
    composer = new EffectComposer(renderer, rt);
    composer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    composer.setSize(width, height);
    composer.addPass(new RenderPass(scene, camera));

    gtaoPass = new GTAOPass(scene, camera, width, height);
    gtaoPass.output = GTAOPass.OUTPUT.Default;
    gtaoPass.blendIntensity = initL.gtaoBlend;
    gtaoPass.updateGtaoMaterial({
      radius: 1.05,
      distanceExponent: 1.65,
      thickness: 1.4,
      scale: 1.0,
      samples: 10,
      distanceFallOff: 0.75,
      screenSpaceRadius: false,
    });
    gtaoPass.updatePdMaterial({
      lumaPhi: 10,
      depthPhi: 2,
      normalPhi: 3,
      radius: 3.0,
      radiusExponent: 2,
      rings: 2,
      samples: 8,
    });
    composer.addPass(gtaoPass);

    bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), 0.035, 0.24, 1.65);
    composer.addPass(bloomPass);

    composer.addPass(new OutputPass());
  } catch (err) {
    console.warn('[threeViewer] postprocessing fallback to direct render:', err);
    composer = null;
    gtaoPass = null;
    bloomPass = null;
  }

  // Hotspots overlay & card
  const hsLayer = document.createElement('div');
  hsLayer.className = 'tv-hotspots';
  const hsCard = document.createElement('div');
  hsCard.className = 'mhs-card tv-hs-card';
  hsCard.hidden = true;
  container.append(hsLayer, hsCard);

  const hsItems = [];
  const clearActiveHotspot = () => {
    hsItems.forEach((it) => {
      it.btn.classList.remove('active');
      it.btn.setAttribute('aria-pressed', 'false');
    });
    hsCard.hidden = true;
  };
  renderer.domElement.addEventListener('pointerdown', () => clearActiveHotspot());
  renderer.domElement.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      const delta = e.key === 'ArrowLeft' ? 15 : -15;
      const cur = THREE.MathUtils.radToDeg(controls.getAzimuthalAngle());
      setAzimuthDeg(cur + delta);
    } else if (e.key === '+' || e.key === '=' || e.key === '-') {
      e.preventDefault();
      const dist = controls.getDistance();
      const next = Math.max(controls.minDistance, Math.min(controls.maxDistance, dist * (e.key === '-' ? 1.12 : 0.9)));
      const polar = degToRad(ELEVATION_PRESETS[currentElevation].polarDeg);
      const off = new THREE.Vector3().setFromSphericalCoords(next, polar, controls.getAzimuthalAngle());
      camera.position.copy(controls.target).add(off);
      controls.update();
      renderOnce();
    } else if (e.key === 'Home') {
      e.preventDefault();
      setCameraView({ elevation: currentElevation, azimuthDeg: startAzimuth, distanceMul: ELEVATION_PRESETS[currentElevation].distMul });
    }
  });

  if (Array.isArray(hotspots)) {
    hotspots.forEach((h, i) => {
      const title = en ? h.labelEn || h.label : h.label;
      const note = en ? h.noteEn || h.note : h.note;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mhs tv-mhs';
      btn.setAttribute('aria-pressed', 'false');
      btn.setAttribute('aria-label', title);
      const num = document.createElement('span');
      num.className = 'mhs-num';
      num.textContent = String(i + 1);
      const lbl = document.createElement('span');
      lbl.className = 'mhs-lbl';
      lbl.textContent = title;
      btn.append(num, lbl);
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const wasActive = btn.classList.contains('active');
        clearActiveHotspot();
        if (!wasActive) {
          btn.classList.add('active');
          btn.setAttribute('aria-pressed', 'true');
          renderMhsCard(hsCard, `${i + 1}. ${title}`, note, en ? 'Close' : '关闭', clearActiveHotspot);
        }
      });
      hsLayer.appendChild(btn);
      hsItems.push({ btn, worldPos: new THREE.Vector3(h.pos[0], h.pos[1], h.pos[2]) });
    });
  }

  // Minimal toolbar UI
  const hudBtns = { elev: {}, light: {}, hs: null };
  if (showControls) {
    const bar = document.createElement('div');
    bar.className = 'tv-toolbar';

    const elevGrp = document.createElement('div');
    elevGrp.className = 'tv-pill-group';
    elevGrp.setAttribute('role', 'group');
    elevGrp.setAttribute('aria-label', en ? 'Elevation presets' : '视角高度');
    Object.entries(ELEVATION_PRESETS).forEach(([key, cfg]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'tv-pill';
      b.textContent = en ? cfg.labelEn : cfg.label;
      b.setAttribute('aria-pressed', String(key === currentElevation));
      b.addEventListener('click', () => setElevationPreset(key, true));
      elevGrp.appendChild(b);
      hudBtns.elev[key] = b;
    });

    const lightGrp = document.createElement('div');
    lightGrp.className = 'tv-pill-group';
    lightGrp.setAttribute('role', 'group');
    lightGrp.setAttribute('aria-label', en ? 'Lighting mood' : '天光氛围');
    Object.entries(LIGHT_PRESETS).forEach(([key, cfg]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'tv-pill';
      b.textContent = en ? cfg.labelEn : cfg.label;
      b.setAttribute('aria-pressed', String(key === currentLight));
      b.addEventListener('click', () => setLightPreset(key));
      lightGrp.appendChild(b);
      hudBtns.light[key] = b;
    });

    bar.append(elevGrp, lightGrp);

    if (showHotspotToggle && hsItems.length > 0) {
      const hsBtn = document.createElement('button');
      hsBtn.type = 'button';
      hsBtn.className = 'tv-pill tv-pill-solo';
      hsBtn.setAttribute('aria-pressed', 'true');
      hsBtn.textContent = en ? 'Hide pins' : '隐藏标注';
      hsBtn.addEventListener('click', () => setHotspotsVisible(!hotspotsVisible));
      bar.appendChild(hsBtn);
      hudBtns.hs = hsBtn;
    }

    const hint = document.createElement('div');
    hint.className = 'tv-hint';
    hint.textContent = compact
      ? en
        ? '360° horizon orbit · Zoom'
        : '水平 360° 旋转 · 缩放'
      : en
        ? 'Horizontal 360° orbit locked · Scroll to zoom · Switch elevation & light top-right'
        : '仅地平线水平 360° 旋转 · 滚轮缩放 · 右上角切换高度与天光';

    container.append(bar, hint);
  }

  const loadingEl = document.createElement('div');
  loadingEl.className = 'tv-loading';
  loadingEl.textContent = en ? 'Loading 3D scene…' : '正在加载高精度实景三维模型…';
  container.appendChild(loadingEl);

  // 生长复原控件（用户主动开启）
  const growthUI = document.createElement('div');
  growthUI.className = 'tv-growth';
  growthUI.hidden = true;
  let gStartBtn = null;
  let gPanel = null;
  let gPlayBtn = null;
  let gRange = null;
  let gStageEl = null;
  let gPctEl = null;
  let gExitBtn = null;
  if (growth.enabled) {
    gStartBtn = document.createElement('button');
    gStartBtn.type = 'button';
    gStartBtn.className = 'tv-growth-start';
    gStartBtn.textContent = `▷ ${growthText.start}`;
    gStartBtn.setAttribute('aria-label', en ? 'Start growth restoration' : '开始生长复原');
    gStartBtn.addEventListener('click', () => startGrowth(!growth.reduced));

    gPanel = document.createElement('div');
    gPanel.className = 'tv-growth-panel';
    gPanel.hidden = true;

    gPlayBtn = document.createElement('button');
    gPlayBtn.type = 'button';
    gPlayBtn.className = 'tv-growth-play';
    gPlayBtn.textContent = '▶';
    gPlayBtn.setAttribute('aria-label', growthText.play);
    gPlayBtn.addEventListener('click', () => {
      if (!growth.active) return;
      if (growth.progress >= 0.999) growth.progress = 0;
      growth.playing = !growth.playing;
      growth.lastTick = performance.now();
      updateGrowthVisual();
      updateGrowthUI();
      scheduleRender();
    });

    gRange = document.createElement('input');
    gRange.type = 'range';
    gRange.min = '0';
    gRange.max = '1000';
    gRange.step = '1';
    gRange.value = '0';
    gRange.className = 'tv-growth-range';
    gRange.setAttribute('aria-label', growthText.range);
    gRange.addEventListener('input', () => setGrowthProgress(Number(gRange.value) / 1000, true));

    gStageEl = document.createElement('span');
    gStageEl.className = 'tv-growth-stage';
    gPctEl = document.createElement('output');
    gPctEl.className = 'tv-growth-pct';

    gExitBtn = document.createElement('button');
    gExitBtn.type = 'button';
    gExitBtn.className = 'tv-growth-exit';
    gExitBtn.textContent = growthText.exit;
    gExitBtn.setAttribute('aria-label', en ? 'Exit growth mode and show the complete model' : '退出生长模式，显示完整模型');
    gExitBtn.addEventListener('click', () => exitGrowth());

    gPanel.append(gPlayBtn, gRange, gStageEl, gPctEl, gExitBtn);
    growthUI.append(gStartBtn, gPanel);
    container.appendChild(growthUI);
  }

  function scheduleRender() {
    dirty = true;
  }
  if (viewIO) { viewIO.observe(container); apiCleanup.push(() => viewIO.disconnect()); }
  controls.addEventListener('change', scheduleRender);

  function applyLightPreset(key) {
    const preset = LIGHT_PRESETS[key] || LIGHT_PRESETS.afternoon;
    currentLight = key;
    const sunVec = sunDirFromAngles(preset.elevationDeg, preset.azimuthDeg);

    const su = sky.material.uniforms;
    su.turbidity.value = preset.skyTurbidity;
    su.rayleigh.value = preset.skyRayleigh;
    su.mieCoefficient.value = preset.skyMie;
    su.mieDirectionalG.value = preset.skyMieG;
    su.sunPosition.value.copy(sunVec);

    if (envRT) envRT.dispose();
    const envScene = buildOutdoorEnvScene(preset, sunVec);
    envRT = pmrem.fromScene(envScene, 0.03);
    scene.environment = envRT.texture;
    scene.environmentIntensity = preset.envIntensity;

    sunLight.color.setHex(preset.sunColor);
    sunLight.intensity = preset.sunIntensity;
    const sunDist = Math.max(120, modelRadius * 3.0);
    sunLight.position.copy(modelCenter).addScaledVector(sunVec, sunDist);
    sunLight.target.position.copy(modelCenter);
    sunLight.target.updateMatrixWorld();

    fillLight.color.setHex(preset.fillColor);
    fillLight.intensity = preset.fillIntensity;
    fillLight.position.copy(modelCenter).addScaledVector(sunVec, -sunDist * 0.7).add(new THREE.Vector3(0, sunDist * 0.5, 0));

    hemiLight.color.setHex(preset.hemiSky);
    hemiLight.groundColor.setHex(preset.hemiGround);
    hemiLight.intensity = preset.hemiIntensity;

    if (outerWaterMat) outerWaterMat.color.setHex(preset.waterColor);

    fog.color.setHex(preset.fogColor);
    fog.near = preset.fogNear;
    fog.far = preset.fogFar;
    renderer.toneMappingExposure = preset.exposure;
    if (gtaoPass) gtaoPass.blendIntensity = preset.gtaoBlend;

    renderer.shadowMap.needsUpdate = true;
    Object.entries(hudBtns.light).forEach(([k, b]) => b.setAttribute('aria-pressed', String(k === key)));
    scheduleRender();
  }

  function applyShadowFrustum() {
    const r = Math.max(24, modelRadius * 1.15);
    const sc = sunLight.shadow.camera;
    sc.left = -r;
    sc.right = r;
    sc.top = r;
    sc.bottom = -r;
    sc.near = 10;
    sc.far = Math.max(280, modelRadius * 6.5);
    sc.updateProjectionMatrix();
    renderer.shadowMap.needsUpdate = true;
  }

  function lockPolar(polarRad, dist, targetVec) {
    controls.minPolarAngle = polarRad;
    controls.maxPolarAngle = polarRad;
    if (targetVec) controls.target.copy(targetVec);
    const az = controls.getAzimuthalAngle();
    const curDist = dist ?? controls.getDistance();
    const off = new THREE.Vector3().setFromSphericalCoords(curDist, polarRad, az);
    camera.position.copy(controls.target).add(off);
    controls.update();
  }

  function setElevationPreset(key, animate = true) {
    const cfg = ELEVATION_PRESETS[key];
    if (!cfg) return;
    currentElevation = key;
    Object.entries(hudBtns.elev).forEach(([k, b]) => b.setAttribute('aria-pressed', String(k === key)));

    const toPolar = degToRad(cfg.polarDeg);
    const toDist = defaultDist * cfg.distMul;
    const toTarget = modelCenter.clone().add(new THREE.Vector3(0, cfg.targetYOffset, 0));

    if (!animate) {
      transition = null;
      lockPolar(toPolar, toDist, toTarget);
      scheduleRender();
      return;
    }

    transition = {
      start: performance.now(),
      duration: 520,
      fromPolar: controls.getPolarAngle(),
      toPolar,
      fromDist: controls.getDistance(),
      toDist,
      fromTarget: controls.target.clone(),
      toTarget,
    };
    scheduleRender();
  }

  function setLightPreset(key) {
    if (!LIGHT_PRESETS[key]) return;
    applyLightPreset(key);
    applyShadowFrustum();
    renderOnce();
  }

  function setAzimuthDeg(deg) {
    transition = null;
    const polar = degToRad(ELEVATION_PRESETS[currentElevation].polarDeg);
    const dist = controls.getDistance();
    const off = new THREE.Vector3().setFromSphericalCoords(dist, polar, degToRad(deg));
    camera.position.copy(controls.target).add(off);
    controls.update();
    renderOnce();
  }

  function setCameraView({ elevation, azimuthDeg, distanceMul } = {}) {
    transition = null;
    if (elevation && ELEVATION_PRESETS[elevation]) {
      currentElevation = elevation;
      Object.entries(hudBtns.elev).forEach(([k, b]) => b.setAttribute('aria-pressed', String(k === elevation)));
    }
    const cfg = ELEVATION_PRESETS[currentElevation];
    const polar = degToRad(cfg.polarDeg);
    const az = azimuthDeg !== undefined ? degToRad(azimuthDeg) : controls.getAzimuthalAngle();
    const dist = defaultDist * (distanceMul ?? cfg.distMul);
    const tgt = modelCenter.clone().add(new THREE.Vector3(0, cfg.targetYOffset, 0));
    controls.target.copy(tgt);
    controls.minPolarAngle = polar;
    controls.maxPolarAngle = polar;
    camera.position.copy(tgt).add(new THREE.Vector3().setFromSphericalCoords(dist, polar, az));
    controls.update();
    renderOnce();
  }

  function setHotspotsVisible(visible) {
    hotspotsVisible = Boolean(visible);
    const blocked = previewActive && !fullReady;
    hsLayer.hidden = blocked || !hotspotsVisible;
    container.classList.toggle('hide-hotspots', blocked || !hotspotsVisible);
    if (!hotspotsVisible) clearActiveHotspot();
    if (hudBtns.hs) {
      hudBtns.hs.setAttribute('aria-pressed', String(hotspotsVisible));
      hudBtns.hs.textContent = en
        ? hotspotsVisible ? 'Hide pins' : 'Show pins'
        : hotspotsVisible ? '隐藏标注' : '显示标注';
    }
  }

  const tmpProj = new THREE.Vector3();
  function updateHotspotPositions() {
    if (!hotspotsVisible || !hsItems.length) return;
    const w = container.clientWidth || 1280;
    const h = container.clientHeight || 720;
    for (const item of hsItems) {
      tmpProj.copy(item.worldPos).project(camera);
      const cutOff = growth.active && item.worldPos.y > growth.cutY + 0.02;
      const visible = !cutOff && tmpProj.z >= -1 && tmpProj.z <= 1 && tmpProj.x >= -1.04 && tmpProj.x <= 1.04 && tmpProj.y >= -1.04 && tmpProj.y <= 1.04;
      if (!visible) {
        item.btn.style.opacity = '0';
        item.btn.style.pointerEvents = 'none';
        item.btn.tabIndex = -1;
        item.btn.setAttribute('aria-hidden', 'true');
        continue;
      }
      const sx = (tmpProj.x * 0.5 + 0.5) * w;
      const sy = (-tmpProj.y * 0.5 + 0.5) * h;
      item.btn.style.opacity = '1';
      item.btn.style.pointerEvents = 'auto';
      item.btn.tabIndex = 0;
      item.btn.removeAttribute('aria-hidden');
      item.btn.style.left = `${sx.toFixed(1)}px`;
      item.btn.style.top = `${sy.toFixed(1)}px`;
    }
  }

  function growthStageName(p) {
    const cuts = growthText.cuts;
    let idx = 0;
    while (idx < cuts.length - 1 && p >= cuts[idx]) idx += 1;
    return growthText.stages[Math.min(idx, growthText.stages.length - 1)];
  }

  function updateGrowthUI() {
    if (!growth.enabled || !growthUI) return;
    growthUI.hidden = !growth.available;
    if (!growth.available) return;
    const on = growth.active;
    if (gStartBtn) gStartBtn.hidden = on;
    if (gPanel) gPanel.hidden = !on;
    if (!on) return;
    const pct = Math.round(growth.progress * 100);
    if (gRange) {
      gRange.value = String(Math.round(growth.progress * 1000));
      gRange.setAttribute('aria-valuetext', `${growthStageName(growth.progress)}，${pct}%`);
    }
    if (gStageEl) gStageEl.textContent = growthStageName(growth.progress);
    if (gPctEl) gPctEl.textContent = `${pct}%`;
    if (gPlayBtn) {
      gPlayBtn.textContent = growth.playing ? '❚❚' : '▶';
      gPlayBtn.setAttribute('aria-label', growth.playing ? growthText.pause : growthText.play);
    }
  }

  // —— 搭建式复原：把模型拆成若干“构件”（GLB 顶层节点），按 台基 → 殿宇 → 花木 的顺序逐件落位 ——
  const growthEase = (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3);

  function growthKindOf(name) {
    const n = String(name || '').toLowerCase();
    // 显式建筑/构件前缀归殿宇（避免 Bldg_WestHillHall 等误命中 hill）
    if (/^(bldg|arch|plaque|detail)_/.test(n)) return 1;
    // 花木山石先于地形判定（避免 Landscape_* 被地形正则中的 land 误吞）
    if (/landscape|tree|trees|rock|garden|foliage|pine|willow|blossom|plant|woods/.test(n)) return 2;
    if (/terrain|water|ground|(^|[^a-z])land([^a-z]|$)|island|hill|mound|env|pond|lake|field|bank|plinth/.test(n)) return 0;
    return 1;
  }

  function buildGrowthSchedule() {
    const pieces = growth.pieces;
    const n = pieces.length;
    if (!n) return;
    // 排序：先台基（kind 0），再殿宇墙廊（kind 1，按底标高自下而上、再按近中心优先），最后花木山石（kind 2）
    pieces.sort((a, b) => (a.kind - b.kind) || (a.kind === 1 ? (a.minY - b.minY) || (a.dist - b.dist) : (a.dist - b.dist)));
    const span = 0.86;                       // 最后 14% 留给落定后的沉静
    const per = n > 1 ? span / n : span;
    pieces.forEach((pc, i) => {
      pc.t0 = i * per;
      pc.dur = Math.min(0.24, Math.max(0.055, per * (pc.kind === 0 ? 2.2 : 1.9)));
    });
  }

  function resetGrowthPieces() {
    for (const pc of growth.pieces) {
      pc.obj.position.y = pc.baseY;
      pc.obj.scale.y = pc.scaleY;
      pc.obj.visible = true;
    }
  }

  function updateGrowthVisual() {
    if (!growth.available) return;
    growth.cutY = growth.maxY;               // 不再做高度裁切：所有标注随构件落位直接可见
    if (!growth.active) return;
    const p = growth.progress;
    for (const pc of growth.pieces) {
      const t = Math.max(0, Math.min(1, (p - pc.t0) / pc.dur));
      if (pc.kind === 0) {
        // 台基、水面：自下而上升起
        const e = growthEase(t);
        pc.obj.visible = t > 0;
        pc.obj.scale.y = Math.max(0.002, pc.scaleY * e);
        pc.obj.position.y = pc.baseY;
      } else {
        // 殿宇、花木：从上方落位（缓出）
        const e = growthEase(t);
        pc.obj.visible = t > 0;
        pc.obj.position.y = pc.baseY + (1 - e) * pc.localDrop;
      }
    }
    renderer.shadowMap.needsUpdate = true;
  }

  function setGrowthProgress(p, fromUser = false) {
    if (!growth.available) return;
    growth.progress = Math.max(0, Math.min(1, Number(p) || 0));
    if (fromUser) growth.playing = false;
    growth.lastTick = performance.now();
    updateGrowthVisual();
    updateGrowthUI();
    scheduleRender();
  }

  function startGrowth(autoPlay = true) {
    if (!growth.available || !fullReady) return;
    growth.active = true;
    growth.progress = 0;
    growth.playing = Boolean(autoPlay) && !growth.reduced;
    growth.lastTick = performance.now();
    container.classList.add('growth-mode');
    clearActiveHotspot();
    updateGrowthVisual();
    updateGrowthUI();
    scheduleRender();
  }

  function exitGrowth() {
    if (!growth.active) return;
    growth.active = false;
    growth.playing = false;
    growth.progress = 1;
    growth.cutY = 1e6;
    resetGrowthPieces();
    container.classList.remove('growth-mode');
    renderer.shadowMap.needsUpdate = true;
    updateGrowthUI();
    scheduleRender();
  }

  function setupGrowthForModel() {
    growth.active = false;
    growth.playing = false;
    growth.progress = 1;
    growth.meshes = [];
    growth.pieces = [];
    growth.saved.clear();
    growth.clippingOn = false;
    container.classList.remove('growth-mode');
    if (growth.sweep) growth.sweep.visible = false;
    if (!growth.enabled || !modelRoot) {
      growth.available = false;
      growthUI.hidden = true;
      return;
    }
    const box = new THREE.Box3();
    const meshes = [];
    const pieces = [];
    const seen = new Set();
    modelRoot.updateMatrixWorld(true);
    const scaleY = Math.abs(modelRoot.scale.y) || 1;
    modelRoot.traverse((o) => {
      if (!o.isMesh || !o.geometry) return;
      let n = o;
      let far = false;
      let top = o;
      while (n && n !== modelRoot) {
        if (/far[_\- ]?env/i.test(n.name || '')) { far = true; break; }
        top = n;
        n = n.parent;
      }
      if (far) return;
      const b = new THREE.Box3().setFromObject(o);
      if (b.isEmpty()) return;
      box.union(b);
      meshes.push(o);
      if (!seen.has(top)) {
        seen.add(top);
        pieces.push({ obj: top, box: new THREE.Box3().setFromObject(top) });
      }
    });
    const h = box.max.y - box.min.y;
    if (!meshes.length || !pieces.length || box.isEmpty() || !(h > 0.05)) {
      growth.available = false;
      growthUI.hidden = true;
      return;
    }
    const c = new THREE.Vector3();
    box.getCenter(c);
    const size = new THREE.Vector3();
    box.getSize(size);
    const g = growth;
    g.available = true;
    g.meshes = meshes;
    g.minY = box.min.y;
    g.maxY = box.max.y;
    g.box = box;
    g.center.copy(c);
    g.radius = Math.max(4, Math.hypot(size.x, size.z) * 0.46);
    g.pieces = pieces.map(({ obj, box: pb }) => {
      const kind = growthKindOf(obj.name);
      const sph = new THREE.Vector3();
      pb.getCenter(sph);
      return {
        obj,
        kind,
        baseY: obj.position.y,
        scaleY: obj.scale.y,
        minY: pb.min.y,
        dist: Math.hypot(sph.x - c.x, sph.z - c.z),
        // 落位高度（换算到父级局部坐标）：体量越大落得越高，最低 3 个场景单位
        localDrop: (Math.max(2.6, pb.max.y - pb.min.y) * 0.9 + 3.2) / scaleY,
        t0: 0,
        dur: 0.1,
      };
    });
    buildGrowthSchedule();
    resetGrowthPieces();
    updateGrowthUI();
  }

  function renderOnce() {
    if (composer) composer.render();
    else renderer.render(scene, camera);
    updateHotspotPositions();
    dirty = false;
  }

  const lastCamPos = new THREE.Vector3();
  const lastTarget = new THREE.Vector3();
  function animate(now) {
    if (disposed) return;
    rafId = requestAnimationFrame(animate);
    if (contextLost || !inView || !pageVisible) return;
    if (mixer) {
      mixer.update(clock.getDelta());
      dirty = true;
    }
    if (transition) {
      const t = Math.min(1, (now - transition.start) / transition.duration);
      const ease = 1 - Math.pow(1 - t, 3);
      const polar = transition.fromPolar + (transition.toPolar - transition.fromPolar) * ease;
      const dist = transition.fromDist + (transition.toDist - transition.fromDist) * ease;
      const tgt = transition.fromTarget.clone().lerp(transition.toTarget, ease);
      lockPolar(polar, dist, tgt);
      dirty = true;
      if (t >= 1) transition = null;
    } else if (controls.enableDamping || controls.autoRotate) {
      controls.update();
    }

    if (growth.active && growth.playing) {
      const dt = Math.min(0.06, Math.max(0, (now - growth.lastTick) / 1000));
      growth.lastTick = now;
      growth.progress = Math.min(1, growth.progress + (dt * 1000) / GROWTH_MS);
      if (growth.progress >= 1) growth.playing = false;
      updateGrowthVisual();
      updateGrowthUI();
      dirty = true;
    } else if (growth.active) {
      growth.lastTick = now;
    }

    if (
      dirty ||
      lastCamPos.distanceToSquared(camera.position) > 1e-6 ||
      lastTarget.distanceToSquared(controls.target) > 1e-6
    ) {
      lastCamPos.copy(camera.position);
      lastTarget.copy(controls.target);
      renderOnce();
    }
  }

  const onResize = () => {
    if (disposed) return;
    const w = container.clientWidth || 1280;
    const h = container.clientHeight || 720;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
    if (composer) {
      composer.setSize(w, h);
      if (gtaoPass) gtaoPass.setSize(w, h);
      if (bloomPass) bloomPass.setSize(w, h);
    }
    renderOnce();
  };
  const ro = new ResizeObserver(onResize);
  ro.observe(container);

  applyLightPreset(currentLight);

  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  let isReady = false;
  let previewLoaded = false;

  const disposeObject = (root) => {
    if (!root) return;
    root.traverse((o) => {
      if (o.isMesh) {
        o.geometry?.dispose();
        const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
        mats.forEach((m) => {
          if (!m) return;
          Object.values(m).forEach((v) => { if (v && v.isTexture) v.dispose(); });
          m.dispose?.();
        });
      }
    });
  };

  const handleLoadSuccess = (gltf, { preview = false } = {}) => {
    if (disposed) return;
    growth.active = false;
    growth.playing = false;
    growth.progress = 1;
    growth.clippingOn = false;
    growth.saved.clear();
    growth.meshes = [];
    container.classList.remove('growth-mode');
    if (growth.sweep) growth.sweep.visible = false;
    if (growth.enabled) growthUI.hidden = true;
    const wasPreview = previewActive && Boolean(modelRoot) && !preview;
    const keepAz = wasPreview ? controls.getAzimuthalAngle() : null;
    const keepRatio = wasPreview ? controls.getDistance() / Math.max(1e-6, modelRadius) : null;
    if (modelRoot) {
      scene.remove(modelRoot);
      disposeObject(modelRoot);
      modelRoot = null;
    }
    if (mixer) {
      mixer.stopAllAction();
      mixer = null;
    }
    modelRoot = gltf.scene;

    if (preview) {
      // LOD mirrors are normalized to a unit box; rescale so preview framing approximates the full model.
      modelRoot.updateMatrixWorld(true);
      const rb = new THREE.Box3().setFromObject(modelRoot);
      const rs = rb.getSize(new THREE.Vector3());
      const rr = Math.max(1e-4, Math.hypot(rs.x, rs.z) * 0.52);
      const wantR = Math.max(18, (parsedCam.distHint || 47) * 1.18);
      modelRoot.scale.multiplyScalar(wantR / rr);
      modelRoot.updateMatrixWorld(true);
    }

    const box = new THREE.Box3().setFromObject(modelRoot);
    const envInfo = enhanceLoadedModel(modelRoot, box);
    if (groundY !== null && Number.isFinite(groundY)) {
      envInfo.surfaceY = groundY;
    }
    scene.add(modelRoot);

    if (Array.isArray(gltf.animations) && gltf.animations.length > 0) {
      mixer = new THREE.AnimationMixer(modelRoot);
      gltf.animations.forEach((clip) => mixer.clipAction(clip).play());
    }

    const size = new THREE.Vector3();
    box.getSize(size);
    const boxCenter = new THREE.Vector3();
    box.getCenter(boxCenter);
    modelCenter = parsedTarget ? parsedTarget.clone() : boxCenter.clone();
    if (!parsedTarget) {
      modelCenter.y = Math.max(2.0, box.min.y + size.y * 0.34);
    }
    modelRadius = Math.max(12, Math.hypot(size.x, size.z) * 0.52);
    defaultDist = parsedCam.distHint
      ? Math.max(modelRadius * 1.15, Math.min(modelRadius * 2.45, parsedCam.distHint * 1.12))
      : modelRadius * 2.0;

    if (!preview) {
      const { group: eg, outerWaterMat: wm } = createSurroundingEnvironment(box, envInfo, LIGHT_PRESETS[currentLight]);
      envGroup = eg;
      outerWaterMat = wm;
      scene.add(envGroup);
    }

    controls.minDistance = modelRadius * 0.40;
    controls.maxDistance = modelRadius * 2.45;

    applyLightPreset(currentLight);
    applyShadowFrustum();
    if (preview) {
      previewActive = true;
      fullReady = false;
      hsLayer.hidden = true;
      container.classList.add('hide-hotspots');
      setCameraView({
        elevation: currentElevation,
        azimuthDeg: startAzimuth,
        distanceMul: ELEVATION_PRESETS[currentElevation].distMul,
      });
      loadingEl.textContent = en ? 'Lightweight preview ready · loading full model…' : '轻量预览已就绪，正在加载精细模型…';
      growth.available = false;
      updateGrowthUI();
      renderOnce();
      return;
    }

    previewActive = false;
    fullReady = true;
    if (wasPreview && keepAz !== null) {
      const cfg = ELEVATION_PRESETS[currentElevation];
      const polar = degToRad(cfg.polarDeg);
      const tgt = modelCenter.clone().add(new THREE.Vector3(0, cfg.targetYOffset, 0));
      const dist = Math.max(controls.minDistance, Math.min(controls.maxDistance, keepRatio * modelRadius));
      controls.target.copy(tgt);
      controls.minPolarAngle = polar;
      controls.maxPolarAngle = polar;
      camera.position.copy(tgt).add(new THREE.Vector3().setFromSphericalCoords(dist, polar, keepAz));
      controls.update();
      hsLayer.hidden = !hotspotsVisible;
      container.classList.toggle('hide-hotspots', !hotspotsVisible);
    } else {
      setCameraView({
        elevation: currentElevation,
        azimuthDeg: startAzimuth,
        distanceMul: ELEVATION_PRESETS[currentElevation].distMul,
      });
    }

    loadingEl.remove();
    isReady = true;
    lastCamPos.copy(camera.position);
    lastTarget.copy(controls.target);
    setupGrowthForModel();
    renderOnce();
    if (onLoad) onLoad({ box, size, center: modelCenter, radius: modelRadius, isWaterside: envInfo.isWaterside });
  };

  const slowTimer = setTimeout(() => {
    if (!isReady && !previewLoaded && !disposed) {
      loadingEl.textContent = en ? 'Still loading — you can switch back to the still image if the network is slow.' : '模型加载较慢，可先切回复原图查看。';
    }
  }, 12000);
  apiCleanup.push(() => clearTimeout(slowTimer));

  const setProgress = (phase, pct) => {
    if (phase === 'preview') {
      loadingEl.textContent = en ? `Loading lightweight preview… ${pct}%` : `正在加载轻量预览… ${pct}%`;
    } else {
      loadingEl.textContent = en ? `Loading full 3D scene… ${pct}%` : `正在加载高精度实景三维模型… ${pct}%`;
    }
  };

  const loadFull = () => {
    let tried = false;
    const tryUrl = (url) => {
      loader.load(
        url,
        (gltf) => { clearTimeout(slowTimer); handleLoadSuccess(gltf, { preview: false }); },
        (ev) => {
          if (ev && ev.total && !fullReady) {
            setProgress('full', Math.min(99, Math.round((ev.loaded / ev.total) * 100)));
          }
        },
        (err) => {
          clearTimeout(slowTimer);
          if (disposed) return;
          if (!tried && fallbackUrl && fallbackUrl !== url) {
            tried = true;
            tryUrl(fallbackUrl);
            return;
          }
          loadingEl.textContent = previewLoaded
            ? (en ? 'Full model failed to load — showing lightweight preview.' : '精细模型加载失败，当前显示轻量预览。')
            : (en ? 'Failed to load 3D model.' : '三维模型加载失败');
          console.error('[threeViewer] load error:', err);
          if (onError) onError(err);
        },
      );
    };
    tryUrl(glbUrl);
  };

  if (lodUrl && lodUrl !== glbUrl) {
    let triedLod = false;
    const tryLod = (url) => {
      loader.load(
        url,
        (gltf) => {
          if (disposed) return;
          previewLoaded = true;
          clearTimeout(slowTimer);
          handleLoadSuccess(gltf, { preview: true });
          loadFull();
        },
        (ev) => {
          if (ev && ev.total && !previewLoaded) {
            setProgress('preview', Math.min(99, Math.round((ev.loaded / ev.total) * 100)));
          }
        },
        () => {
          if (!triedLod && lodFallbackUrl && lodFallbackUrl !== url) {
            triedLod = true;
            tryLod(lodFallbackUrl);
            return;
          }
          loadFull();
        },
      );
    };
    tryLod(lodUrl);
  } else {
    loadFull();
  }

  rafId = requestAnimationFrame(animate);

  const api = {
    isReady: () => isReady,
    hotspotCount: hsItems.length,
    clearActiveHotspot,
    setElevationPreset,
    setLightPreset,
    setAzimuthDeg,
    setCameraView,
    setHotspotsVisible,
    startGrowth,
    exitGrowth,
    setGrowthProgress,
    isGrowthActive: () => growth.active,
    isGrowthAvailable: () => growth.available,
    renderOnce,
    getCameraState: () => ({
      elevation: currentElevation,
      light: currentLight,
      polarRad: controls.getPolarAngle(),
      polarDeg: (controls.getPolarAngle() * 180) / Math.PI,
      azimuthRad: controls.getAzimuthalAngle(),
      azimuthDeg: (controls.getAzimuthalAngle() * 180) / Math.PI,
      distance: controls.getDistance(),
      minPolarRad: controls.minPolarAngle,
      maxPolarRad: controls.maxPolarAngle,
      cameraPos: camera.position.toArray(),
      target: controls.target.toArray(),
      hasPostProcessing: Boolean(composer),
      hasGtao: Boolean(gtaoPass),
    }),
    dispose: () => {
      disposed = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      apiCleanup.forEach((fn) => { try { fn(); } catch {} });
      if (modelRoot) {
        modelRoot.traverse((o) => {
          if (o.isMesh) {
            o.geometry?.dispose();
            const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
            mats.forEach((m) => {
              Object.values(m).forEach((v) => { if (v && v.isTexture) v.dispose(); });
              m.dispose?.();
            });
          }
        });
      }
      controls.dispose();
      if (growth.sweep) {
        growth.sweep.traverse((o) => {
          if (o.isMesh) {
            o.geometry?.dispose();
            if (Array.isArray(o.material)) o.material.forEach((m) => m?.dispose?.());
            else o.material?.dispose?.();
          }
        });
        scene.remove(growth.sweep);
        growth.sweep = null;
      }
      if (outerWaterMat) {
        outerWaterMat.normalMap?.dispose();
        outerWaterMat.dispose();
      }
      if (envRT) envRT.dispose();
      pmrem.dispose();
      if (composer) composer.dispose();
      renderer.dispose();
      container.innerHTML = '';
      delete container.__threeViewer;
    },
  };
  container.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && growth.active) {
      e.preventDefault();
      exitGrowth();
    }
  });
  container.__threeViewer = api;
  return api;
}
