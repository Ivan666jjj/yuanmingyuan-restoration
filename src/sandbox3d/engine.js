import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  GARDEN_POLYS,
  PRIORITY_IDS,
  SEASONS,
  TIME_PRESETS,
  VIEW_PRESETS,
  WATER_LABELS,
  formatShichen,
  mapXZ,
} from './constants.js';
import {
  computeAtmosphere,
  createIntroClouds,
  createLandscape,
  createSkyDome,
  createWaterSystem,
  registerScenePads,
} from './skyWater.js';
import { buildScenes3D } from './architecture.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { buildFoliage } from './foliage.js';
import { createWorldUniforms, enhanceArchitectureMaterial, enhanceTerrainMaterial } from './materials.js';
import { makeFoundationBlendTexture } from './textures.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { GARDEN_EN, CATEGORY_EN } from '../data/i18n.js';

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * Creates and mounts the custom Three.js Yuanmingyuan cinematic sandbox inside `container`.
 */
export function createYuanmingyuanSandbox({
  container,
  scenes,
  claimMap,
  repo = 'https://github.com/Ivan666jjj/yuanmingyuan-restoration',
  lang = 'zh',
  onSelectScene,
  onRequestPoster,
  onToggleMax,
  onContextLost,
  isMaximized = false,
  initialQuality,
  reducedMotion = false,
  loadStartMs = performance.now(),
}) {
  const en = lang === 'en';
  const byId = Object.fromEntries(scenes.map((s) => [s.id, s]));
  const sceneIndexMap = Object.fromEntries(scenes.map((s, idx) => [s.id, String(idx + 1).padStart(2, '0')]));

  // State
  let currentHour = 16.55; // 申时 16:33
  let seasonIdx = 0; // 金秋
  let qualityMode = initialQuality || (window.innerWidth < 768 ? 'medium' : 'high');
  let showLabels = true;
  let showOpen = true;
  let showBoats = true;
  let autoTour = false;
  let hudHidden = false;
  let hudFolded = false;
  let activePresetId = 'overview';
  let selectedSceneId = null;
  let paused = false;
  let pausedByVisibility = false;
  let disposed = false;

  // 1. Renderer & Scene
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = qualityMode === 'high';
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.className = 'sb-canvas';
  renderer.domElement.tabIndex = 0;
  renderer.domElement.setAttribute('role', 'application');
  renderer.domElement.setAttribute(
    'aria-label',
    en
      ? 'Interactive 3D Yuanmingyuan sandbox. Drag to orbit, scroll to zoom, press P or Space to toggle tour.'
      : '圆明三园交互式三维沙盘画布：可拖拽旋转、滚轮缩放，按 P 或空格键切换自动巡游。',
  );
  container.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0xcda97d, 0.00175);

  const camera = new THREE.PerspectiveCamera(36, 1.5, 0.5, 1500);
  camera.position.set(22, 38, 68);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(-2, 1.0, -5);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 7.5;
  controls.maxDistance = 175;
  controls.maxPolarAngle = Math.PI * 0.455;
  controls.minPolarAngle = 0.2;
  controls.update();

  // Lights
  const hemiLight = new THREE.HemisphereLight(0xb7c6d8, 0x61503c, 0.82);
  scene.add(hemiLight);

  const sunLight = new THREE.DirectionalLight(0xffc67c, 3.05);
  sunLight.castShadow = true;
  sunLight.shadow.camera.left = -56;
  sunLight.shadow.camera.right = 56;
  sunLight.shadow.camera.top = 56;
  sunLight.shadow.camera.bottom = -56;
  sunLight.shadow.camera.near = 4;
  sunLight.shadow.camera.far = 220;
  sunLight.shadow.bias = -0.0005;
  sunLight.shadow.normalBias = 0.04;
  scene.add(sunLight);
  scene.add(sunLight.target);

  // World Systems & shared zero-cost animation/atmosphere uniforms
  const worldUniforms = createWorldUniforms();
  const skyDome = createSkyDome();
  skyDome.userData.noGtao = true;
  scene.add(skyDome);
  registerScenePads(scenes.map((s) => mapXZ(s.x, s.y)));
  const landscape = createLandscape(scene, SEASONS[seasonIdx], worldUniforms);
  const useLod = qualityMode === 'high';
  const arch = buildScenes3D(scene, scenes, claimMap, { lod: useLod });
  const extraIslets = landscape.addLakesideIslets(arch.lodSlots || []);
  const water = createWaterSystem(scene, extraIslets, worldUniforms);
  const foliage = buildFoliage(scene, arch.occupied, SEASONS[seasonIdx], extraIslets, worldUniforms);

  // Post-processing pipeline (half-res GTAO + subtle Bloom + ACES OutputPass for high mode)
  const initW = container.clientWidth || 960;
  const initH = container.clientHeight || 640;
  const composerTarget = new THREE.WebGLRenderTarget(initW, initH, {
    type: THREE.HalfFloatType,
    samples: 4,
  });
  const composer = new EffectComposer(renderer, composerTarget);
  const renderPass = new RenderPass(scene, camera);
  const gtaoPass = new GTAOPass(
    scene,
    camera,
    Math.max(256, Math.round(initW * 0.5)),
    Math.max(256, Math.round(initH * 0.5)),
  );
  gtaoPass.output = GTAOPass.OUTPUT.Default;
  gtaoPass.blendIntensity = 0.64;
  gtaoPass.updateGtaoMaterial({
    radius: 1.35,
    distanceExponent: 1.5,
    thickness: 1.0,
    scale: 1.0,
    samples: 8,
  });
  gtaoPass.updatePdMaterial({
    lumaPhi: 10,
    depthPhi: 2,
    normalPhi: 3,
    radius: 4,
    rings: 2,
    samples: 8,
  });
  const origGtaoOverride = gtaoPass._overrideVisibility.bind(gtaoPass);
  gtaoPass._overrideVisibility = function () {
    origGtaoOverride();
    const cache = this._visibilityCache;
    this.scene.traverse((object) => {
      if (object.userData && object.userData.noGtao && object.visible) {
        object.visible = false;
        cache.push(object);
      }
    });
  };
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(initW, initH), 0.18, 0.45, 0.92);
  const outputPass = new OutputPass();
  composer.addPass(renderPass);
  composer.addPass(gtaoPass);
  composer.addPass(bloomPass);
  composer.addPass(outputPass);

  function syncPostSize(w, h) {
    const dpr = renderer.getPixelRatio();
    composer.setPixelRatio(dpr);
    composer.setSize(w, h);
    gtaoPass.setSize(Math.max(256, Math.round(w * dpr * 0.5)), Math.max(256, Math.round(h * dpr * 0.5)));
    bloomPass.setSize(w, h);
  }

  // Procedural Sky-IBL (gives glazed roofs, marble, and walls sky reflections)
  const pmremGen = new THREE.PMREMGenerator(renderer);
  pmremGen.compileEquirectangularShader();
  const envScene = new THREE.Scene();
  const envGeo = new THREE.SphereGeometry(20, 16, 12);
  const envMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uZenith: { value: new THREE.Color(0x3d5c84) },
      uMid: { value: new THREE.Color(0x8fa1b2) },
      uHorizon: { value: new THREE.Color(0xe6be8a) },
      uGround: { value: new THREE.Color(0x524636) },
      uSunDir: { value: new THREE.Vector3(-0.85, 0.25, -0.45).normalize() },
      uSunColor: { value: new THREE.Color(0xffc67c) },
      uNightFactor: { value: 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uZenith;
      uniform vec3 uMid;
      uniform vec3 uHorizon;
      uniform vec3 uGround;
      uniform vec3 uSunDir;
      uniform vec3 uSunColor;
      uniform float uNightFactor;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        vec3 col;
        if (d.y >= 0.0) {
          float h = clamp(d.y, 0.0, 1.0);
          col = mix(uHorizon, uMid, smoothstep(0.0, 0.28, h));
          col = mix(col, uZenith, smoothstep(0.24, 0.85, h));
          float s = max(dot(d, normalize(uSunDir)), 0.0);
          col += uSunColor * pow(s, 18.0) * 0.65 * (1.0 - uNightFactor * 0.85);
        } else {
          col = mix(uHorizon * 0.65, uGround, smoothstep(0.0, 0.35, -d.y));
        }
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  envScene.add(new THREE.Mesh(envGeo, envMat));
  let envRT = null;
  let lastEnvHour = null;
  let lastEnvSeason = -1;

  function updateEnvironment(atmo, force = false) {
    if (!force && lastEnvHour !== null && Math.abs(currentHour - lastEnvHour) < 0.35 && lastEnvSeason === seasonIdx) {
      return;
    }
    envMat.uniforms.uZenith.value.copy(atmo.skyZenith);
    envMat.uniforms.uMid.value.copy(atmo.skyMid);
    envMat.uniforms.uHorizon.value.copy(atmo.skyHorizon);
    envMat.uniforms.uGround.value.copy(atmo.hemiGround);
    envMat.uniforms.uSunDir.value.copy(atmo.sunDir);
    envMat.uniforms.uSunColor.value.copy(atmo.sunColor);
    envMat.uniforms.uNightFactor.value = atmo.nightFactor;

    const nextRT = pmremGen.fromScene(envScene, 0.04);
    scene.environment = nextRT.texture;
    scene.environmentIntensity = THREE.MathUtils.lerp(0.68, 0.36, atmo.nightFactor);
    if (envRT) envRT.dispose();
    envRT = nextRT;
    lastEnvHour = currentHour;
    lastEnvSeason = seasonIdx;
  }

  // ---- LOD 模型（Blender 底稿的轻量化版本）+ 近景多处完整 GLB 按需替换 ----
  const Y_BOOST = 1.12;
  const DETAIL_CACHE_LIMIT = 8;
  const LOD_SHA = '2790875bb44f0e694408ce0ab9f43c960f6c9ad3';
  const loadAbortCtrl = new AbortController();
  const lodState = { total: arch.lodSlots ? arch.lodSlots.length : 0, loaded: 0, failed: 0, on: useLod };

  function fetchGlbBuffer(cdnUrl, localUrl, { hedgeMs = 3000 } = {}) {
    if (disposed || loadAbortCtrl.signal.aborted) {
      return Promise.reject(new Error('aborted'));
    }
    const cdnAc = new AbortController();
    const localAc = new AbortController();
    const fetchOne = async (url, ac) => {
      const r = await fetch(url, { signal: ac.signal });
      if (!r.ok) throw new Error('http ' + r.status);
      const buf = await r.arrayBuffer();
      if (buf.byteLength < 12) throw new Error('empty glb');
      if (new DataView(buf).getUint32(0, true) !== 0x46546c67) throw new Error('not glb');
      return buf;
    };
    return new Promise((resolve, reject) => {
      let settled = false;
      let localStarted = false;
      let failures = 0;
      let totalStarted = 1;
      let hedgeTimer = null;

      const onParentAbort = () => {
        if (settled) return;
        settled = true;
        if (hedgeTimer) clearTimeout(hedgeTimer);
        cdnAc.abort();
        localAc.abort();
        reject(new Error('aborted'));
      };
      const cleanup = () => {
        if (hedgeTimer) {
          clearTimeout(hedgeTimer);
          hedgeTimer = null;
        }
        loadAbortCtrl.signal.removeEventListener('abort', onParentAbort);
      };
      const win = (buf, otherAc) => {
        if (settled) return;
        settled = true;
        cleanup();
        otherAc.abort();
        resolve(buf);
      };
      const startLocal = () => {
        if (localStarted || settled || loadAbortCtrl.signal.aborted) return;
        localStarted = true;
        totalStarted = 2;
        fetchOne(localUrl, localAc).then((b) => win(b, cdnAc), fail);
      };
      const fail = () => {
        if (settled) return;
        failures += 1;
        if (!localStarted) {
          if (hedgeTimer) {
            clearTimeout(hedgeTimer);
            hedgeTimer = null;
          }
          startLocal();
          return;
        }
        if (failures >= totalStarted) {
          settled = true;
          cleanup();
          reject(new Error('all failed'));
        }
      };

      loadAbortCtrl.signal.addEventListener('abort', onParentAbort, { once: true });
      hedgeTimer = setTimeout(startLocal, hedgeMs);
      fetchOne(cdnUrl, cdnAc).then((b) => win(b, localAc), fail);
    });
  }
  const lodMatteMat = enhanceArchitectureMaterial(
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.80, metalness: 0.02 }),
    { isGlaze: false, worldUniforms },
  );
  const lodGlazeMat = enhanceArchitectureMaterial(
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.24, metalness: 0.16, envMapIntensity: 1.25 }),
    { isGlaze: true, worldUniforms },
  );
  const lodTerraceTopMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({
      color: 0xa89b79,
      map: landscape.terrainPBR.map,
      normalMap: landscape.terrainPBR.normalMap,
      normalScale: new THREE.Vector2(0.75, 0.75),
      roughnessMap: landscape.terrainPBR.roughnessMap,
      roughness: 0.92,
      metalness: 0.02,
    }),
    { waterLevel: 0.505, snowUniform: landscape.snowUniform, isStoneBank: false, worldUniforms },
  );
  const lodTerraceSkirtMat = enhanceTerrainMaterial(
    new THREE.MeshStandardMaterial({ color: 0xa69c88, roughness: 0.82, metalness: 0.02 }),
    { waterLevel: 0.505, snowUniform: landscape.snowUniform, isStoneBank: true, worldUniforms },
  );
  const foundationBlendTex = makeFoundationBlendTexture();
  const lodContactAoMat = new THREE.MeshBasicMaterial({
    map: foundationBlendTex,
    transparent: true,
    opacity: 0.62,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
  });
  const slotById = Object.fromEntries((arch.lodSlots || []).map((s) => [s.id, s]));
  const lodMeshesById = {};
  const detailCache = new Map();
  const detailInflight = new Map();
  let sharedGltfLoader = null;
  const activeDetailIds = new Set();
  let desiredDetailIds = new Set();
  let lastProximityCheckMs = 0;
  function getPrimaryDetailId() {
    if (selectedSceneId && activeDetailIds.has(selectedSceneId)) return selectedSceneId;
    return activeDetailIds.values().next().value || null;
  }

  function syncLodSeasonMaterials(season) {
    const land = new THREE.Color(season.landGarden);
    const warmStone = new THREE.Color(season.id === 'winter' ? 0xcfd5dc : 0xb8ae96);
    lodTerraceTopMat.color.copy(land).lerp(warmStone, 0.16);
    lodTerraceSkirtMat.color.setHex(season.id === 'winter' ? 0xc8cfd6 : 0xa69c88);
    lodMatteMat.color.setHex(
      season.id === 'autumn' ? 0xfff7ea : season.id === 'winter' ? 0xf2f6fa : 0xfdfbf4,
    );
  }
  syncLodSeasonMaterials(SEASONS[seasonIdx]);

  const ENV_DROP_RE =
    /water|lake|pond|river|stream|canal|bed|grass|ground|lawn|turf|meadow|soil|earth|dirt|terrain|slope|shore|bank|revetment|far_env|水|湖|河|溪|池|草|地基|基底|坡地|草坡|土坡|河床|驳岸|墁地|泥|沙|稻田|农田/i;
  const KEEP_ARCH_RE =
    /wall|roof|tile|glaze|marble|timber|wood|column|pillar|door|window|eave|ridge|bracket|dougong|lantern|bronze|gold|plaster|pagoda|tower|pavilion|bridge|gate|plinth|statue|rock|taihu|cliff|pine|willow|tree|canopy|foliage|bark|leaf|flower|lotus|bamboo|墙|瓦|琉璃|汉白玉|木|柱|门|窗|檐|脊|斗栱|枋|须弥座|台基|桥|亭|楼|阁|殿|塔|叠石|假山|太湖石|峰|松|柳|树|叶|竹|荷/i;
  const PAVING_DROP_RE = /paving|brick.*court|pathstone|road|石板|园路|铺装|广场|砖地/i;

  function isEnvGroundSlab(matName, spanX, spanZ, spanY, minY, maxY, globalMinY, globalH) {
    const maxSpan = Math.max(spanX, spanZ);
    const keepArch = KEEP_ARCH_RE.test(matName);
    const isEnvNamed =
      ENV_DROP_RE.test(matName) && !keepArch && maxSpan > 0.62 && spanY < Math.max(0.09, globalH * 0.38);
    const isLowPaving =
      PAVING_DROP_RE.test(matName) &&
      !keepArch &&
      maxSpan > 0.70 &&
      spanY < Math.max(0.042, globalH * 0.16) &&
      minY - globalMinY < globalH * 0.45;
    const isFlatBottomSlab =
      spanY < Math.max(0.036, globalH * 0.15) && maxSpan > 0.78 && minY - globalMinY < globalH * 0.45;
    const isOversizedLowSlab =
      maxSpan > 1.32 && spanY < Math.max(0.085, globalH * 0.28) && maxY - globalMinY < globalH * 0.55;
    return isEnvNamed || isLowPaving || isFlatBottomSlab || isOversizedLowSlab;
  }

  function buildGroundingTerrace(bounds, slot) {
    const cx = (bounds.minX + bounds.maxX) * 0.5;
    const cz = (bounds.minZ + bounds.maxZ) * 0.5;
    const w = THREE.MathUtils.clamp(bounds.maxX - bounds.minX + 0.02, 0.34, 1.04);
    const d = THREE.MathUtils.clamp(bounds.maxZ - bounds.minZ + 0.02, 0.34, 1.04);
    const targetSize = (slot && slot.targetSize) || 2.5;
    const slopeDrop = (slot && slot.slopeDrop) || 0.42;
    const localSkirtH = Math.max(0.08, slopeDrop / (targetSize * Y_BOOST));

    const terrace = new THREE.Group();
    if (slot && slot.id === 'dashuifa') {
      const topGeo = new THREE.CylinderGeometry(1.0, 1.12, 0.014, 4);
      topGeo.rotateY(Math.PI * 0.25);
      topGeo.scale(w * 0.695, 1, d * 0.695);
      const topMesh = new THREE.Mesh(topGeo, lodTerraceTopMat);
      topMesh.position.set(cx, -0.005, cz);
      topMesh.receiveShadow = true;
      topMesh.castShadow = false;

      const skirtGeo = new THREE.CylinderGeometry(1.0, 1.14, localSkirtH, 4);
      skirtGeo.rotateY(Math.PI * 0.25);
      skirtGeo.scale((w + 0.02) * 0.70, 1, (d + 0.02) * 0.70);
      const skirtMesh = new THREE.Mesh(skirtGeo, lodTerraceSkirtMat);
      skirtMesh.position.set(cx, -0.012 - localSkirtH * 0.5, cz);
      skirtMesh.receiveShadow = true;
      skirtMesh.castShadow = true;
      terrace.add(topMesh, skirtMesh);
    } else {
      // Smooth 12-sided sloped organic earth berm with continuous world-space terrain UVs
      const bermGeo = new THREE.CylinderGeometry(0.96, 1.08, localSkirtH, 12);
      bermGeo.scale(w * 0.53, 1, d * 0.53);
      bermGeo.computeVertexNormals();
      const bPos = bermGeo.attributes.position;
      const bUv = bermGeo.attributes.uv;
      const sx = slot ? slot.x : 0;
      const sz = slot ? slot.z : 0;
      if (bPos && bUv) {
        for (let i = 0; i < bPos.count; i++) {
          const wx = sx + (bPos.getX(i) + cx) * targetSize;
          const wz = sz + (bPos.getZ(i) + cz) * targetSize;
          bUv.setXY(i, wx * 0.14, wz * 0.14);
        }
        bUv.needsUpdate = true;
      }
      const bermMesh = new THREE.Mesh(bermGeo, lodTerraceTopMat);
      bermMesh.position.set(cx, -0.006 - localSkirtH * 0.5, cz);
      bermMesh.receiveShadow = true;
      bermMesh.castShadow = false;
      terrace.add(bermMesh);
    }

    const aoGeo = new THREE.PlaneGeometry(w * 1.26, d * 1.26);
    aoGeo.rotateX(-Math.PI / 2);
    const aoMesh = new THREE.Mesh(aoGeo, lodContactAoMat);
    aoMesh.position.set(cx, 0.004, cz);
    aoMesh.receiveShadow = false;
    aoMesh.castShadow = false;
    aoMesh.userData.noGtao = true;

    terrace.add(aoMesh);
    return terrace;
  }

  function isGlazeMaterial(mat, col) {
    if (mat && ((typeof mat.roughness === 'number' && mat.roughness < 0.36) || (typeof mat.metalness === 'number' && mat.metalness > 0.15))) {
      return true;
    }
    const isYellowGold = col.r > 0.42 && col.g > 0.26 && col.b < 0.18;
    const isEmeraldGreen = col.g > 0.18 && col.g > col.r * 1.35 && col.g > col.b * 1.15;
    const isPeacockBlue = col.b > 0.22 && col.b > col.r * 1.4;
    return isYellowGold || isEmeraldGreen || isPeacockBlue;
  }

  // 把 GLTF 的各材质 primitive 拆为哑光/琉璃两组、剥离外围生硬地块、贴地并添加台基裙边
  function buildLodMesh(root, slot) {
    root.updateMatrixWorld(true);
    const items = [];
    let globalMinY = Infinity;
    let globalMaxY = -Infinity;
    const col = new THREE.Color();
    root.traverse((o) => {
      if (!o.isMesh) return;
      let g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone();
      for (const name of Object.keys(g.attributes)) {
        if (name !== 'position' && name !== 'normal') g.deleteAttribute(name);
      }
      if (!g.attributes.normal) g.computeVertexNormals();
      g.applyMatrix4(o.matrixWorld);
      const pos = g.attributes.position;
      let pMinX = Infinity;
      let pMaxX = -Infinity;
      let pMinY = Infinity;
      let pMaxY = -Infinity;
      let pMinZ = Infinity;
      let pMaxZ = -Infinity;
      for (let i = 0; i < pos.count; i++) {
        const x = pos.getX(i);
        const y = pos.getY(i);
        const z = pos.getZ(i);
        if (x < pMinX) pMinX = x;
        if (x > pMaxX) pMaxX = x;
        if (y < pMinY) pMinY = y;
        if (y > pMaxY) pMaxY = y;
        if (z < pMinZ) pMinZ = z;
        if (z > pMaxZ) pMaxZ = z;
        if (y < globalMinY) globalMinY = y;
        if (y > globalMaxY) globalMaxY = y;
      }
      const mat = Array.isArray(o.material) ? o.material[0] : o.material;
      const matName = mat && mat.name ? mat.name : '';
      if (mat && mat.color) col.copy(mat.color);
      else col.setHex(0x9a9a9a);
      items.push({
        geo: g,
        matName,
        col: col.clone(),
        glaze: isGlazeMaterial(mat, col),
        pMinX,
        pMaxX,
        pMinY,
        pMaxY,
        pMinZ,
        pMaxZ,
      });
    });
    if (!items.length) return null;

    const globalH = Math.max(globalMaxY - globalMinY, 1e-4);
    let kept = items.filter(
      (it) =>
        !isEnvGroundSlab(
          it.matName,
          it.pMaxX - it.pMinX,
          it.pMaxZ - it.pMinZ,
          it.pMaxY - it.pMinY,
          it.pMinY,
          it.pMaxY,
          globalMinY,
          globalH,
        ),
    );
    if (!kept.length) {
      kept = items;
    } else {
      for (const it of items) {
        if (!kept.includes(it)) it.geo.dispose();
      }
    }

    let totalVerts = 0;
    let absMinX = Infinity;
    let absMaxX = -Infinity;
    let absMinZ = Infinity;
    let absMaxZ = -Infinity;
    for (const it of kept) {
      totalVerts += it.geo.attributes.position.count;
      if (it.pMinX < absMinX) absMinX = it.pMinX;
      if (it.pMaxX > absMaxX) absMaxX = it.pMaxX;
      if (it.pMinZ < absMinZ) absMinZ = it.pMinZ;
      if (it.pMaxZ > absMaxZ) absMaxZ = it.pMaxZ;
    }
    const fitCx = Number.isFinite(absMinX) ? (absMinX + absMaxX) * 0.5 : 0;
    const fitCz = Number.isFinite(absMinZ) ? (absMinZ + absMaxZ) * 0.5 : 0;
    const absSpan = Number.isFinite(absMinX) ? Math.max(absMaxX - absMinX, absMaxZ - absMinZ, 1e-4) : 1.0;
    const fitScale = Math.min(1.0, 1.0 / absSpan);

    const stride = Math.max(1, Math.floor(totalVerts / 8000));
    const ys = [];
    const xs = [];
    const zs = [];
    let maxKeptY = -Infinity;
    for (const it of kept) {
      if (it.pMaxY > maxKeptY) maxKeptY = it.pMaxY;
      const pos = it.geo.attributes.position;
      for (let i = 0; i < pos.count; i += stride) {
        xs.push(pos.getX(i));
        ys.push(pos.getY(i));
        zs.push(pos.getZ(i));
      }
    }
    ys.sort((a, b) => a - b);
    xs.sort((a, b) => a - b);
    zs.sort((a, b) => a - b);
    const baseLocalY = ys.length ? ys[Math.floor(ys.length * 0.03)] : globalMinY;
    const loIdx = Math.floor(xs.length * 0.02);
    const hiIdx = Math.max(loIdx, Math.floor(xs.length * 0.98) - 1);
    const rawBounds = xs.length
      ? { minX: xs[loIdx], maxX: xs[hiIdx], minZ: zs[loIdx], maxZ: zs[hiIdx] }
      : { minX: -0.4, maxX: 0.4, minZ: -0.4, maxZ: 0.4 };
    const bounds = {
      minX: (rawBounds.minX - fitCx) * fitScale,
      maxX: (rawBounds.maxX - fitCx) * fitScale,
      minZ: (rawBounds.minZ - fitCz) * fitScale,
      maxZ: (rawBounds.maxZ - fitCz) * fitScale,
    };
    const rawTopLocalY = Math.max(0.12, maxKeptY - baseLocalY);
    const topLocalY = rawTopLocalY * fitScale;
    const hSpan = Math.max(rawTopLocalY, 0.01);

    const warmLime = new THREE.Color(0x9e9581);
    const hsl = { h: 0, s: 0, l: 0 };
    const matteGeos = [];
    const glazeGeos = [];
    for (const item of kept) {
      const { geo, col: c, glaze, pMaxY } = item;
      geo.translate(-fitCx, -baseLocalY, -fitCz);
      c.getHSL(hsl);
      const preLuma = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
      if (pMaxY - baseLocalY < 0.055 && hsl.s < 0.14 && hsl.l < 0.52) {
        c.lerp(warmLime, 0.42);
      } else if (preLuma > 0.58 && pMaxY - baseLocalY < 0.045) {
        c.lerp(warmLime, 0.28);
      }
      const pos = geo.attributes.position;
      const nrm = geo.attributes.normal;
      const count = pos.count;
      const colors = new Float32Array(count * 3);
      const luma = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
      const lift = luma > 0.55 ? 1.08 : 1.18;
      for (let i = 0; i < count; i++) {
        const py = pos.getY(i);
        const hy = THREE.MathUtils.clamp(py / hSpan, 0, 1);
        const t = THREE.MathUtils.clamp(hy / 0.35, 0, 1);
        const smooth = t * t * (3 - 2 * t);
        const ao = 0.84 + 0.16 * smooth;
        const contactT = THREE.MathUtils.clamp(py / 0.048, 0, 1);
        const contactAo = 0.78 + 0.22 * (contactT * contactT * (3 - 2 * contactT));
        const ny = nrm ? THREE.MathUtils.clamp(nrm.getY(i), 0, 1) : 0.4;
        const upBoost = 0.94 + 0.14 * ny;
        const factor = ao * contactAo * upBoost * lift;
        colors[i * 3] = Math.min(0.96, c.r * factor);
        colors[i * 3 + 1] = Math.min(0.96, c.g * factor);
        colors[i * 3 + 2] = Math.min(0.96, c.b * factor);
      }
      geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
      if (fitScale < 0.9999) geo.scale(fitScale, fitScale, fitScale);
      (glaze ? glazeGeos : matteGeos).push(geo);
    }
    const group = new THREE.Group();
    if (matteGeos.length) {
      const mGeo = mergeGeometries(matteGeos, false);
      if (mGeo) {
        const mMesh = new THREE.Mesh(mGeo, lodMatteMat);
        mMesh.castShadow = true;
        mMesh.receiveShadow = true;
        group.add(mMesh);
      }
    }
    if (glazeGeos.length) {
      const gGeo = mergeGeometries(glazeGeos, false);
      if (gGeo) {
        const gMesh = new THREE.Mesh(gGeo, lodGlazeMat);
        gMesh.castShadow = true;
        gMesh.receiveShadow = true;
        group.add(gMesh);
      }
    }
    if (!group.children.length) return null;
    group.add(buildGroundingTerrace(bounds, slot));
    return { group, topLocalY };
  }

  function disposeObject3D(obj) {
    if (!obj) return;
    obj.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (
            m === lodMatteMat ||
            m === lodGlazeMat ||
            m === lodTerraceTopMat ||
            m === lodTerraceSkirtMat ||
            m === lodContactAoMat
          ) {
            continue;
          }
          for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
            if (m[k] && typeof m[k].dispose === 'function') m[k].dispose();
          }
          m.dispose();
        }
      }
    });
  }

  // 与 make_lod.py 保持完全一致的「结构带」2%–98% 包围盒归一化，同时剥离外围地块并贴地对齐 LOD
  function normalizeFullGltfToLodSpace(gltfScene, slot) {
    gltfScene.traverse((o) => {
      if (o.name && o.name.includes('Far_Env')) o.visible = false;
    });
    gltfScene.updateMatrixWorld(true);
    let totalVerts = 0;
    const meshes = [];
    gltfScene.traverse((o) => {
      if (!o.isMesh) return;
      let vis = true;
      for (let p = o; p; p = p.parent) {
        if (!p.visible) {
          vis = false;
          break;
        }
      }
      if (!vis) return;
      o.castShadow = true;
      o.receiveShadow = true;
      const pos = o.geometry?.attributes?.position;
      if (pos) {
        totalVerts += pos.count;
        meshes.push(o);
      }
    });
    if (!meshes.length) return null;

    const stride = Math.max(1, Math.floor(totalVerts / 80000));
    const pts = [];
    const tmp = new THREE.Vector3();
    let minY = Infinity;
    let maxY = -Infinity;
    for (const m of meshes) {
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i += stride) {
        tmp.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        if (tmp.y < minY) minY = tmp.y;
        if (tmp.y > maxY) maxY = tmp.y;
        pts.push(tmp.x, tmp.y, tmp.z);
      }
    }
    if (!pts.length) return null;
    const hgt = Math.max(maxY - minY, 1e-6);
    let bandX = [];
    let bandZ = [];
    for (let i = 0; i < pts.length; i += 3) {
      if (pts[i + 1] - minY > 0.12 * hgt) {
        bandX.push(pts[i]);
        bandZ.push(pts[i + 2]);
      }
    }
    if (bandX.length < 12) {
      bandX = [];
      bandZ = [];
      for (let i = 0; i < pts.length; i += 3) {
        bandX.push(pts[i]);
        bandZ.push(pts[i + 2]);
      }
    }
    bandX.sort((a, b) => a - b);
    bandZ.sort((a, b) => a - b);
    const lo = Math.floor(bandX.length * 0.02);
    const hi = Math.max(lo + 1, Math.floor(bandX.length * 0.98) - 1);
    const x0 = bandX[lo];
    const x1 = bandX[Math.min(hi, bandX.length - 1)];
    const z0 = bandZ[Math.min(lo, bandZ.length - 1)];
    const z1 = bandZ[Math.min(hi, bandZ.length - 1)];
    const cx = (x0 + x1) * 0.5;
    const cz = (z0 + z1) * 0.5;
    const span = Math.max(x1 - x0, z1 - z0, 1e-6);
    const s = 1.0 / span;

    const globalHNorm = Math.max((maxY - minY) * s, 1e-4);
    const keptMeshes = [];
    const droppedMeshes = [];
    for (const m of meshes) {
      const pos = m.geometry.attributes.position;
      const mStride = Math.max(1, Math.floor(pos.count / 2000));
      let mMinX = Infinity;
      let mMaxX = -Infinity;
      let mMinY = Infinity;
      let mMaxY = -Infinity;
      let mMinZ = Infinity;
      let mMaxZ = -Infinity;
      for (let i = 0; i < pos.count; i += mStride) {
        tmp.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        const nx = (tmp.x - cx) * s;
        const ny = (tmp.y - minY) * s;
        const nz = (tmp.z - cz) * s;
        if (nx < mMinX) mMinX = nx;
        if (nx > mMaxX) mMaxX = nx;
        if (ny < mMinY) mMinY = ny;
        if (ny > mMaxY) mMaxY = ny;
        if (nz < mMinZ) mMinZ = nz;
        if (nz > mMaxZ) mMaxZ = nz;
      }
      const mat = Array.isArray(m.material) ? m.material[0] : m.material;
      const matName = mat && mat.name ? mat.name : '';
      if (
        isEnvGroundSlab(
          matName,
          mMaxX - mMinX,
          mMaxZ - mMinZ,
          mMaxY - mMinY,
          mMinY,
          mMaxY,
          0,
          globalHNorm,
        )
      ) {
        droppedMeshes.push(m);
      } else {
        keptMeshes.push(m);
      }
    }
    if (keptMeshes.length > 0) {
      for (const dm of droppedMeshes) dm.visible = false;
    }

    const activeMeshes = keptMeshes.length > 0 ? keptMeshes : meshes;
    let activeVerts = 0;
    for (const m of activeMeshes) activeVerts += m.geometry.attributes.position.count;
    const kStride = Math.max(1, Math.floor(activeVerts / 8000));
    const kXs = [];
    const kYs = [];
    const kZs = [];
    let absMinX = Infinity;
    let absMaxX = -Infinity;
    let absMinZ = Infinity;
    let absMaxZ = -Infinity;
    const matBounds = new Map();
    for (const m of activeMeshes) {
      const pos = m.geometry.attributes.position;
      let mMaxY = -Infinity;
      const mStride = Math.max(1, Math.floor(pos.count / 4000));
      for (let i = 0; i < pos.count; i += mStride) {
        tmp.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        const nx = (tmp.x - cx) * s;
        const ny = (tmp.y - minY) * s;
        const nz = (tmp.z - cz) * s;
        if (nx < absMinX) absMinX = nx;
        if (nx > absMaxX) absMaxX = nx;
        if (nz < absMinZ) absMinZ = nz;
        if (nz > absMaxZ) absMaxZ = nz;
        if (ny > mMaxY) mMaxY = ny;
      }
      const mats = Array.isArray(m.material) ? m.material : [m.material];
      for (const mat of mats) {
        if (!mat) continue;
        matBounds.set(mat, Math.max(matBounds.get(mat) ?? -Infinity, mMaxY));
      }
      for (let i = 0; i < pos.count; i += kStride) {
        tmp.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        kXs.push((tmp.x - cx) * s);
        kYs.push((tmp.y - minY) * s);
        kZs.push((tmp.z - cz) * s);
      }
    }
    kXs.sort((a, b) => a - b);
    kYs.sort((a, b) => a - b);
    kZs.sort((a, b) => a - b);
    const fitCx = Number.isFinite(absMinX) ? (absMinX + absMaxX) * 0.5 : 0;
    const fitCz = Number.isFinite(absMinZ) ? (absMinZ + absMaxZ) * 0.5 : 0;
    const absSpan = Number.isFinite(absMinX) ? Math.max(absMaxX - absMinX, absMaxZ - absMinZ, 1e-4) : 1.0;
    const fitScale = Math.min(1.0, 1.0 / absSpan);
    const baseLocalY = kYs.length ? kYs[Math.floor(kYs.length * 0.03)] : 0;
    const kLo = Math.floor(kXs.length * 0.02);
    const kHi = Math.max(kLo, Math.floor(kXs.length * 0.98) - 1);
    const rawKeptBounds = kXs.length
      ? { minX: kXs[kLo], maxX: kXs[kHi], minZ: kZs[kLo], maxZ: kZs[kHi] }
      : { minX: -0.4, maxX: 0.4, minZ: -0.4, maxZ: 0.4 };
    const keptBounds = {
      minX: (rawKeptBounds.minX - fitCx) * fitScale,
      maxX: (rawKeptBounds.maxX - fitCx) * fitScale,
      minZ: (rawKeptBounds.minZ - fitCz) * fitScale,
      maxZ: (rawKeptBounds.maxZ - fitCz) * fitScale,
    };

    const plinthHsl = { h: 0, s: 0, l: 0 };
    const clonedMats = new Map();
    for (const m of activeMeshes) {
      const replaceMat = (mat) => {
        if (!mat) return mat;
        if (clonedMats.has(mat)) return clonedMats.get(mat);
        const c = mat.clone();
        if (typeof c.envMapIntensity === 'number') c.envMapIntensity = 0.92;
        if (c.color && (matBounds.get(mat) ?? 1) - baseLocalY < 0.038) {
          c.color.getHSL(plinthHsl);
          if (plinthHsl.s < 0.15 && plinthHsl.l > 0.62) {
            c.color.multiplyScalar(0.86);
          }
        }
        clonedMats.set(mat, c);
        return c;
      };
      m.material = Array.isArray(m.material) ? m.material.map(replaceMat) : replaceMat(m.material);
    }

    const detailRoot = new THREE.Group();
    const sFit = s * fitScale;
    gltfScene.position.set(
      (-cx * s - fitCx) * fitScale,
      -(minY * s + baseLocalY) * fitScale,
      (-cz * s - fitCz) * fitScale,
    );
    gltfScene.scale.setScalar(sFit);
    detailRoot.add(gltfScene);
    detailRoot.add(buildGroundingTerrace(keptBounds, slot));
    return detailRoot;
  }

  function demoteDetailScene(id) {
    if (id) {
      if (!activeDetailIds.has(id)) return;
      const prev = detailCache.get(id);
      if (prev) prev.root.visible = false;
      const prevLod = lodMeshesById[id];
      if (prevLod) prevLod.visible = true;
      activeDetailIds.delete(id);
      if (typeof syncStats === 'function') syncStats();
      return;
    }
    if (!activeDetailIds.size) return;
    for (const aid of activeDetailIds) {
      const prev = detailCache.get(aid);
      if (prev) prev.root.visible = false;
      const prevLod = lodMeshesById[aid];
      if (prevLod) prevLod.visible = true;
    }
    activeDetailIds.clear();
    if (typeof syncStats === 'function') syncStats();
  }

  function applyDetailSwap(id, entry) {
    if (disposed || !desiredDetailIds.has(id)) return;
    if (activeDetailIds.has(id)) return;
    const lodMesh = lodMeshesById[id];
    if (lodMesh) lodMesh.visible = false;
    entry.root.visible = true;
    activeDetailIds.add(id);
    if (typeof syncStats === 'function') syncStats();
  }

  function evictDetailCacheIfNeeded() {
    while (detailCache.size > DETAIL_CACHE_LIMIT) {
      let evictKey = null;
      for (const k of detailCache.keys()) {
        if (!activeDetailIds.has(k) && !desiredDetailIds.has(k)) {
          evictKey = k;
          break;
        }
      }
      if (!evictKey) break;
      const old = detailCache.get(evictKey);
      detailCache.delete(evictKey);
      arch.lodGroup.remove(old.root);
      disposeObject3D(old.root);
    }
  }

  function promoteDetailScene(id, { activate = true } = {}) {
    if (!useLod || !id || !slotById[id]) return;
    if (activate) desiredDetailIds.add(id);
    if (detailCache.has(id)) {
      const entry = detailCache.get(id);
      detailCache.delete(id);
      detailCache.set(id, entry);
      if (activate) applyDetailSwap(id, entry);
      return;
    }
    if (!sharedGltfLoader) return;
    if (detailInflight.has(id)) {
      if (activate) {
        detailInflight.get(id).then((entry) => {
          if (entry && desiredDetailIds.has(id)) applyDetailSwap(id, entry);
        });
      }
      return;
    }
    const slot = slotById[id];
    const base = String((import.meta.env && import.meta.env.BASE_URL) || '/').replace(/\/?$/, '/');
    const fullCdn = `https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@${LOD_SHA}/public/models/`;
    const p = fetchGlbBuffer(fullCdn + id + '.glb', base + 'models/' + id + '.glb', { hedgeMs: 3000 })
      .then((buf) => {
        if (disposed) return null;
        return new Promise((resolve) => {
          sharedGltfLoader.parse(
            buf,
            '',
            (gltf) => {
              if (disposed) {
                disposeObject3D(gltf.scene);
                resolve(null);
                return;
              }
              const detailRoot = normalizeFullGltfToLodSpace(gltf.scene, slot);
              if (!detailRoot) {
                resolve(null);
                return;
              }
              detailRoot.name = `detail_${id}`;
              detailRoot.position.set(slot.x, slot.y - 0.008, slot.z);
              detailRoot.scale.set(slot.targetSize, slot.targetSize * Y_BOOST, slot.targetSize);
              detailRoot.visible = false;
              arch.lodGroup.add(detailRoot);
              const entry = { root: detailRoot };
              detailCache.set(id, entry);
              evictDetailCacheIfNeeded();
              resolve(entry);
            },
            () => resolve(null),
          );
        });
      })
      .catch(() => null)
      .finally(() => {
        detailInflight.delete(id);
      });
    detailInflight.set(id, p);
    if (activate) {
      p.then((entry) => {
        if (entry && desiredDetailIds.has(id)) applyDetailSwap(id, entry);
      });
    }
  }

  function syncProximityDetails(force = false) {
    if (!useLod || !sharedGltfLoader || disposed) return;
    const now = performance.now();
    if (!force && now - lastProximityCheckMs < 320) return;
    lastProximityCheckMs = now;

    const camDist = camera.position.distanceTo(controls.target);
    const nextDesired = new Set();
    const slots = arch.lodSlots || [];

    if (selectedSceneId && slotById[selectedSceneId]) {
      nextDesired.add(selectedSceneId);
      const selSlot = slotById[selectedSceneId];
      const neighbors = slots
        .filter((s) => s.id !== selectedSceneId)
        .map((s) => ({ id: s.id, d: Math.hypot(s.x - selSlot.x, s.z - selSlot.z) }))
        .filter((n) => n.d < 15.5)
        .sort((a, b) => a.d - b.d)
        .slice(0, 2);
      for (const n of neighbors) nextDesired.add(n.id);
    } else if (camDist < 34) {
      const tx = controls.target.x;
      const tz = controls.target.z;
      const nearby = slots
        .map((s) => ({ id: s.id, d: Math.hypot(s.x - tx, s.z - tz) }))
        .filter((n) => n.d < 16.0)
        .sort((a, b) => a.d - b.d)
        .slice(0, 3);
      for (const n of nearby) nextDesired.add(n.id);
    } else if (camDist < 48 && desiredDetailIds.size) {
      return;
    }

    desiredDetailIds = nextDesired;
    for (const activeId of [...activeDetailIds]) {
      if (!desiredDetailIds.has(activeId)) demoteDetailScene(activeId);
    }
    for (const wantId of desiredDetailIds) {
      if (!activeDetailIds.has(wantId)) promoteDetailScene(wantId, { activate: true });
    }
  }

  function startLodLoading() {
    if (!useLod || !arch.lodSlots || !arch.lodSlots.length) return;
    // jsDelivr（testingcf 国内节点）与 Pages 同时取，谁先到用谁；都失败才记 failed
    // 注意：jsDelivr 对 @main 分支有 12h 缓存（purge 也不一定立刻生效），所以这里钉死 commit sha；
    // 重新生成 public/models-lod 后要把 LOD_SHA 改成新的 main commit sha
    const CDN_BASE = `https://testingcf.jsdelivr.net/gh/Ivan666jjj/yuanmingyuan-restoration@${LOD_SHA}/public/models-lod/`;
    import('three/addons/loaders/GLTFLoader.js')
      .then(({ GLTFLoader }) => {
        const loader = new GLTFLoader();
        sharedGltfLoader = loader;
        if (desiredDetailIds.size) {
          for (const wantId of desiredDetailIds) promoteDetailScene(wantId, { activate: true });
        }
        const base = String((import.meta.env && import.meta.env.BASE_URL) || '/').replace(/\/?$/, '/');
        const queue = arch.lodSlots.slice();
        const MAX = 12;
        let active = 0;
        const pump = () => {
          if (disposed) return;
          while (active < MAX && queue.length) {
            const slot = queue.shift();
            active += 1;
            fetchGlbBuffer(CDN_BASE + slot.id + '.glb', base + 'models-lod/' + slot.id + '.glb', { hedgeMs: 3000 })
              .then((buf) => {
                if (disposed) {
                  active -= 1;
                  return;
                }
                loader.parse(
                  buf,
                  '',
                  (gltf) => {
                    active -= 1;
                    if (disposed) {
                      disposeObject3D(gltf.scene);
                      return;
                    }
                    const built = buildLodMesh(gltf.scene, slot);
                    if (built) {
                      built.group.name = `lod_${slot.id}`;
                      built.group.position.set(slot.x, slot.y - 0.008, slot.z);
                      built.group.scale.set(slot.targetSize, slot.targetSize * Y_BOOST, slot.targetSize);
                      if (activeDetailIds.has(slot.id)) built.group.visible = false;
                      lodMeshesById[slot.id] = built.group;
                      arch.lodGroup.add(built.group);
                      if (arch.sceneAnchors[slot.id]) {
                        arch.sceneAnchors[slot.id].set(
                          slot.x,
                          slot.y + built.topLocalY * slot.targetSize * Y_BOOST + 0.34,
                          slot.z,
                        );
                      }
                    }
                    lodState.loaded += 1;
                    pump();
                  },
                  () => {
                    active -= 1;
                    if (disposed) return;
                    lodState.failed += 1;
                    pump();
                  },
                );
              })
              .catch(() => {
                active -= 1;
                if (disposed) return;
                lodState.failed += 1;
                pump();
              });
          }
        };
        pump();
      })
      .catch(() => {});
  }
  startLodLoading();
  const introClouds = createIntroClouds(scene);

  // Quality application
  function applyQuality(mode) {
    qualityMode = mode;
    const isHigh = mode === 'high';
    const dpr = isHigh ? Math.min(window.devicePixelRatio || 1, 2) : Math.min(window.devicePixelRatio || 1, 1.25);
    renderer.setPixelRatio(dpr);
    renderer.shadowMap.enabled = isHigh;
    sunLight.castShadow = isHigh;
    const sSize = isHigh ? 2048 : 1024;
    if (sunLight.shadow.mapSize.width !== sSize) {
      sunLight.shadow.mapSize.set(sSize, sSize);
      if (sunLight.shadow.map) {
        sunLight.shadow.map.dispose();
        sunLight.shadow.map = null;
      }
    }
    if (!isHigh && sunLight.shadow.map) {
      sunLight.shadow.map.dispose();
      sunLight.shadow.map = null;
    }
    renderer.shadowMap.needsUpdate = isHigh;
    const w = container.clientWidth || 960;
    const h = container.clientHeight || 640;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
    syncPostSize(w, h);
  }

  // Atmosphere application
  let currentAtmo = computeAtmosphere(currentHour, SEASONS[seasonIdx]);
  function applyAtmosphere(hour) {
    currentHour = Math.max(4.5, Math.min(22.0, hour));
    const season = SEASONS[seasonIdx];
    const atmo = computeAtmosphere(currentHour, season);
    currentAtmo = atmo;

    sunLight.position.copy(sunLight.target.position).addScaledVector(atmo.sunDir, 95);
    sunLight.color.copy(atmo.sunColor);
    sunLight.intensity = atmo.sunIntensity;

    hemiLight.color.copy(atmo.hemiSky);
    hemiLight.groundColor.copy(atmo.hemiGround);
    hemiLight.intensity = atmo.hemiIntensity;

    scene.fog.color.copy(atmo.fogColor);
    scene.fog.density = atmo.fogDensity;

    renderer.toneMappingExposure = atmo.exposure;

    skyDome.material.uniforms.uSunDir.value.copy(atmo.sunDir);
    skyDome.material.uniforms.uZenithColor.value.copy(atmo.skyZenith);
    skyDome.material.uniforms.uMidColor.value.copy(atmo.skyMid);
    skyDome.material.uniforms.uHorizonColor.value.copy(atmo.skyHorizon);
    skyDome.material.uniforms.uSunColor.value.copy(atmo.sunColor);
    skyDome.material.uniforms.uNightFactor.value = atmo.nightFactor;

    updateEnvironment(atmo, false);
    worldUniforms.uCloudStrength.value = THREE.MathUtils.lerp(0.15, 0.0, atmo.nightFactor);
    worldUniforms.uMistColor.value.copy(atmo.mistColor);
    worldUniforms.uMistDensity.value = THREE.MathUtils.lerp(0.24, 0.14, atmo.nightFactor);
    worldUniforms.uNightFactor.value = atmo.nightFactor;
    bloomPass.strength = THREE.MathUtils.lerp(0.14, 0.30, atmo.nightFactor);
    bloomPass.threshold = THREE.MathUtils.lerp(0.90, 0.74, atmo.nightFactor);
    arch.setNightFactor(atmo.nightFactor);
    updateSunArcUI();
    try {
      window.dispatchEvent(new CustomEvent('ymy-hour', { detail: { hour: currentHour } }));
    } catch {}
  }

  // Camera flight
  let flight = null;
  let gardenTour = null;
  function flyTo(posArr, targetArr, durationMs = 1150, targetHour = null) {
    if (reducedMotion || durationMs <= 0) {
      flight = null;
      camera.position.set(...posArr);
      controls.target.set(...targetArr);
      controls.update();
      if (targetHour !== null) applyAtmosphere(targetHour);
      return;
    }
    flight = {
      startTime: performance.now(),
      duration: durationMs,
      fromPos: camera.position.clone(),
      toPos: new THREE.Vector3(...posArr),
      fromTarget: controls.target.clone(),
      toTarget: new THREE.Vector3(...targetArr),
      fromHour: currentHour,
      toHour: targetHour,
    };
  }

  // Cancel flight & autoTour on manual pointer drag / wheel
  const onUserControlStart = () => {
    flight = null;
    if (gardenTour) stopGardenTour();
    if (autoTour) {
      autoTour = false;
      syncToggleUI();
      announce(en ? 'Tour paused' : '已暂停巡游');
    }
  };
  controls.addEventListener('start', onUserControlStart);

  // Pause rendering cleanly when browser tab goes hidden
  const onVisibilityChange = () => {
    if (document.hidden) {
      if (!paused) {
        paused = true;
        pausedByVisibility = true;
      }
    } else if (pausedByVisibility) {
      pausedByVisibility = false;
      paused = false;
      lastFrame = performance.now();
    }
  };
  document.addEventListener('visibilitychange', onVisibilityChange);

  const onWebglContextLost = (e) => {
    e.preventDefault();
    paused = true;
    onContextLost?.();
  };
  renderer.domElement.addEventListener('webglcontextlost', onWebglContextLost);

  // -------------------------------------------------------------------------
  // Video-Style Floating HUD
  // -------------------------------------------------------------------------
  const hud = el('div', 'sb-hud');
  const vignette = el('div', 'sb-vignette');
  const labelsLayer = el('div', 'sb-labels');
  const liveAnnouncer = el('div', 'sb-sr-only');
  liveAnnouncer.setAttribute('aria-live', 'polite');
  liveAnnouncer.setAttribute('aria-atomic', 'true');
  const announce = (msg) => {
    if (liveAnnouncer) liveAnnouncer.textContent = msg;
  };
  hud.append(vignette, labelsLayer, liveAnnouncer);

  // Top-left seal & title
  const sealBox = el('div', 'sb-seal-box');
  const seal = el('span', 'sb-seal', '圆');
  const titleWrap = el('div', 'sb-title-wrap');
  const mainTitle = el('div', 'sb-title', en ? 'Yuanmingyuan' : '圆明三园');
  const subTitle = el('div', 'sb-subtitle', en ? 'Three Gardens · Before 1860' : '一八六〇年前的三维全景');
  titleWrap.append(mainTitle, subTitle);
  sealBox.append(seal, titleWrap);
  hud.append(sealBox);

  // 三园穿越 (garden-crossing tour) progress bar
  const tourBar = el('div', 'sb-tourbar');
  tourBar.hidden = true;
  tourBar.setAttribute('role', 'status');
  const tourBarTag = el('span', 'sb-tour-tag', en ? 'TOUR' : '穿越');
  const tourBarText = el('span', 'sb-tour-text');
  const tourBarExit = el('button', 'sb-tour-exit', en ? 'Exit' : '退出');
  tourBarExit.type = 'button';
  tourBar.append(tourBarTag, tourBarText, tourBarExit);
  hud.append(tourBar);

  // Top-right compass + max/poster quick buttons
  const topRight = el('div', 'sb-topright');
  topRight.setAttribute('role', 'group');
  topRight.setAttribute('aria-label', en ? 'Sandbox actions' : '沙盘窗口操作');
  const compassBtn = el('button', 'sb-compass');
  compassBtn.type = 'button';
  compassBtn.title = en ? 'Reset North' : '正北回正';
  compassBtn.setAttribute('aria-label', compassBtn.title);
  compassBtn.innerHTML = `<span class="sb-compass-ring"><i class="sb-compass-needle"></i><span class="sb-compass-n">${en ? 'N' : '北'}</span></span>`;
  compassBtn.addEventListener('click', () => {
    if (gardenTour) stopGardenTour();
    const dist = camera.position.distanceTo(controls.target);
    const dir = camera.position.clone().sub(controls.target);
    const polar = Math.acos(THREE.MathUtils.clamp(dir.y / Math.max(0.01, dist), -1, 1));
    const newPos = [
      controls.target.x,
      controls.target.y + dist * Math.cos(polar),
      controls.target.z + dist * Math.sin(polar),
    ];
    flyTo(newPos, [controls.target.x, controls.target.y, controls.target.z], 700);
  });

  const maxBtn = el('button', 'sb-top-btn', isMaximized ? (en ? 'Exit' : '退出全屏') : (en ? 'Fullscreen' : '全屏'));
  maxBtn.type = 'button';
  maxBtn.setAttribute('aria-pressed', String(Boolean(isMaximized)));
  maxBtn.addEventListener('click', () => onToggleMax?.());

  const posterBtn = el('button', 'sb-top-btn', en ? 'Poster' : '海报');
  posterBtn.type = 'button';
  posterBtn.addEventListener('click', () => onRequestPoster?.());

  const foldBtn = el('button', 'sb-top-btn sb-fold-btn');
  foldBtn.type = 'button';
  foldBtn.setAttribute('aria-label', en ? 'Collapse or expand HUD controls' : '收起或展开沙盘控件');
  foldBtn.addEventListener('click', () => setHudFolded(!hudFolded));

  topRight.append(foldBtn, posterBtn, maxBtn, compassBtn);
  hud.append(topRight);

  // Bottom-left presets (2 rows of 5)
  const presetsBox = el('div', 'sb-presets');
  presetsBox.setAttribute('role', 'group');
  presetsBox.setAttribute('aria-label', en ? 'Camera presets' : '视角预设');
  const presetBtns = {};
  for (let row = 0; row < 2; row++) {
    const rowEl = el('div', 'sb-preset-row');
    for (const p of VIEW_PRESETS.slice(row * 5, row * 5 + 5)) {
      const btn = el('button', 'sb-preset-btn', en ? p.en : p.zh);
      btn.type = 'button';
      btn.dataset.preset = p.id;
      btn.addEventListener('click', () => {
        if (gardenTour) stopGardenTour();
        activePresetId = p.id;
        if (autoTour) {
          autoTour = false;
          syncToggleUI();
          announce(en ? 'Tour paused' : '已暂停巡游');
        }
        syncPresetUI();
        flyTo(p.pos, p.target, 1200, p.hour ?? null);
        if (p.sceneId && byId[p.sceneId]) {
          selectSceneInternal(p.sceneId, { fly: false, notify: true });
        } else {
          selectedSceneId = null;
          desiredDetailIds.clear();
          demoteDetailScene();
        }
        announce((en ? p.en : p.zh) + (en ? ' viewpoint' : '视角'));
      });
      presetBtns[p.id] = btn;
      rowEl.append(btn);
    }
    presetsBox.append(rowEl);
  }
  hud.append(presetsBox);

  // Bottom-center SVG Sun-Arc & Shichen Time Dial
  const sunBox = el('div', 'sb-sunarc');
  sunBox.setAttribute('role', 'group');
  sunBox.setAttribute('aria-label', en ? 'Time of day' : '时辰光影');
  const svgNS = 'http://www.w3.org/2000/svg';
  const arcSvg = document.createElementNS(svgNS, 'svg');
  arcSvg.setAttribute('viewBox', '0 0 220 52');
  arcSvg.setAttribute('class', 'sb-arc-svg');
  arcSvg.setAttribute('role', 'slider');
  arcSvg.setAttribute('tabindex', '0');
  arcSvg.setAttribute('aria-label', en ? 'Shichen time of day' : '时辰太阳轨迹滑块');
  arcSvg.setAttribute('aria-valuemin', '4.5');
  arcSvg.setAttribute('aria-valuemax', '22');
  arcSvg.setAttribute('aria-valuenow', currentHour.toFixed(1));
  arcSvg.setAttribute('aria-valuetext', formatShichen(currentHour, en));

  // Horizon line
  const horizonLine = document.createElementNS(svgNS, 'line');
  horizonLine.setAttribute('x1', '12');
  horizonLine.setAttribute('y1', '40');
  horizonLine.setAttribute('x2', '208');
  horizonLine.setAttribute('y2', '40');
  horizonLine.setAttribute('class', 'sb-arc-horizon');

  // Night dotted under-arc
  const nightPath = document.createElementNS(svgNS, 'path');
  nightPath.setAttribute('d', 'M 14 40 Q 40 50 54 40 M 166 40 Q 180 50 206 40');
  nightPath.setAttribute('class', 'sb-arc-night');

  // Day parabolic sun arc
  const dayPath = document.createElementNS(svgNS, 'path');
  dayPath.setAttribute('d', 'M 54 40 Q 110 -14 166 40');
  dayPath.setAttribute('class', 'sb-arc-day');

  // Active sun/moon knob
  const knobGlow = document.createElementNS(svgNS, 'circle');
  knobGlow.setAttribute('r', '7');
  knobGlow.setAttribute('class', 'sb-arc-knob-glow');
  const knob = document.createElementNS(svgNS, 'circle');
  knob.setAttribute('r', '4');
  knob.setAttribute('class', 'sb-arc-knob');

  arcSvg.append(horizonLine, nightPath, dayPath, knobGlow, knob);

  const shichenEl = el('div', 'sb-shichen', formatShichen(currentHour, en));
  const timeRow = el('div', 'sb-time-row');
  const timeBtns = {};
  for (const tp of TIME_PRESETS) {
    const b = el('button', 'sb-time-btn', en ? tp.en : tp.zh);
    b.type = 'button';
    b.addEventListener('click', () => {
      flight = null;
      applyAtmosphere(tp.hour);
    });
    timeBtns[tp.id] = b;
    timeRow.append(b);
  }
  sunBox.append(arcSvg, shichenEl, timeRow);
  hud.append(sunBox);

  // Interactive sun-arc scrubbing
  function setHourFromArcPointer(clientX) {
    const rect = arcSvg.getBoundingClientRect();
    const u = THREE.MathUtils.clamp((clientX - rect.left) / Math.max(1, rect.width), 0, 1);
    const h = 4.5 + u * (22.0 - 4.5);
    flight = null;
    applyAtmosphere(h);
  }
  let draggingArc = false;
  arcSvg.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    draggingArc = true;
    arcSvg.setPointerCapture(e.pointerId);
    setHourFromArcPointer(e.clientX);
  });
  arcSvg.addEventListener('pointermove', (e) => {
    if (!draggingArc) return;
    setHourFromArcPointer(e.clientX);
  });
  arcSvg.addEventListener('pointerup', (e) => {
    if (!draggingArc) return;
    draggingArc = false;
    arcSvg.releasePointerCapture(e.pointerId);
  });
  arcSvg.addEventListener('keydown', (e) => {
    const step = e.shiftKey ? 1.5 : 0.5;
    let next = null;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') next = Math.max(4.5, currentHour - step);
    else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') next = Math.min(22.0, currentHour + step);
    else if (e.key === 'Home') next = 4.5;
    else if (e.key === 'End') next = 22.0;
    if (next !== null) {
      e.preventDefault();
      e.stopPropagation();
      flight = null;
      applyAtmosphere(next);
      announce(formatShichen(currentHour, en));
    }
  });

  function updateSunArcUI() {
    const u = THREE.MathUtils.clamp((currentHour - 4.5) / (22.0 - 4.5), 0, 1);
    // Map u in [0,1] onto svg x in [16..204], day arc peaks between 6:00 (u=0.085) and 17:45 (u=0.757)
    const x = 16 + u * 188;
    const dayU = (currentHour - 5.8) / (17.6 - 5.8);
    let y = 40;
    if (dayU >= 0 && dayU <= 1) {
      y = 40 - Math.sin(dayU * Math.PI) * 28;
    } else if (dayU < 0) {
      y = 40 + Math.sin(Math.min(1, -dayU * 2.5) * Math.PI * 0.5) * 6;
    } else {
      y = 40 + Math.sin(Math.min(1, (dayU - 1) * 1.4) * Math.PI * 0.5) * 6;
    }
    knob.setAttribute('cx', x.toFixed(1));
    knob.setAttribute('cy', y.toFixed(1));
    knobGlow.setAttribute('cx', x.toFixed(1));
    knobGlow.setAttribute('cy', y.toFixed(1));

    const isNight = currentAtmo.nightFactor > 0.55;
    sunBox.classList.toggle('is-night', isNight);
    const labelText = formatShichen(currentHour, en);
    shichenEl.textContent = labelText;
    arcSvg.setAttribute('aria-valuenow', currentHour.toFixed(1));
    arcSvg.setAttribute('aria-valuetext', labelText);

    let closestId = null;
    let bestDiff = 0.45;
    for (const tp of TIME_PRESETS) {
      const d = Math.abs(tp.hour - currentHour);
      if (d < bestDiff) {
        bestDiff = d;
        closestId = tp.id;
      }
    }
    for (const [id, b] of Object.entries(timeBtns)) {
      const active = id === closestId;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    }
  }

  // Bottom-right utility toggles
  const controlsBox = el('div', 'sb-controls');
  controlsBox.setAttribute('role', 'group');
  controlsBox.setAttribute('aria-label', en ? 'Sandbox display and quality toggles' : '沙盘显示与画质控制');
  const row1 = el('div', 'sb-ctrl-row');
  const row2 = el('div', 'sb-ctrl-row');

  const mkToggle = (labelZh, labelEn, initial, onToggle) => {
    const b = el('button', 'sb-toggle');
    b.type = 'button';
    b.innerHTML = `<i class="sb-sq"></i><span>${en ? labelEn : labelZh}</span>`;
    b.classList.toggle('on', initial);
    b.setAttribute('aria-pressed', String(Boolean(initial)));
    b.addEventListener('click', () => onToggle(b));
    return b;
  };

  const labelsBtn = mkToggle('地名', 'Labels', showLabels, () => {
    showLabels = !showLabels;
    labelsLayer.style.display = showLabels ? '' : 'none';
    syncToggleUI();
  });
  const openBtn = mkToggle('待复原', 'Unclaimed', showOpen, () => {
    showOpen = !showOpen;
    arch.setShowOpenPlinths(showOpen);
    syncToggleUI();
  });
  // 77/77 全部完成后没有「待复原」基座：隐藏这个开关
  if (!scenes.some((s) => s.status === 'open')) openBtn.hidden = true;
  const boatsBtn = mkToggle('画舫', 'Boats', showBoats, () => {
    showBoats = !showBoats;
    arch.setShowBoats(showBoats);
    syncToggleUI();
  });
  const tourBtn = mkToggle('巡游', 'Tour', autoTour, () => {
    autoTour = !autoTour;
    if (autoTour) flight = null;
    syncToggleUI();
    announce(autoTour ? (en ? 'Tour started' : '已开启自动巡游') : (en ? 'Tour paused' : '已暂停巡游'));
  });

  const seasonBtn = el('button', 'sb-ctrl-text');
  seasonBtn.type = 'button';
  seasonBtn.addEventListener('click', () => {
    seasonIdx = (seasonIdx + 1) % SEASONS.length;
    const next = SEASONS[seasonIdx];
    landscape.updateSeason(next);
    foliage.setSeason(next);
    syncLodSeasonMaterials(next);
    applyAtmosphere(currentHour);
    updateEnvironment(currentAtmo, true);
    syncToggleUI();
  });

  const qualityBtn = el('button', 'sb-ctrl-text');
  qualityBtn.type = 'button';
  qualityBtn.addEventListener('click', () => {
    if (!useLod && qualityMode !== 'high') {
      // 以流畅档初始化时没有构建 LOD 场景：切极致改为带 ?hq=1 重载并自动进入沙盘
      try {
        const nu = new URL(location.href);
        nu.searchParams.set('hq', '1');
        nu.hash = '#sandbox';
        location.href = nu.toString();
      } catch {}
      return;
    }
    applyQuality(qualityMode === 'high' ? 'medium' : 'high');
    syncToggleUI();
  });

  const hideUiBtn = el('button', 'sb-ctrl-text', en ? 'Hide UI' : '隐藏界面');
  hideUiBtn.type = 'button';

  const unhideBtn = el('button', 'sb-unhide', en ? 'Show UI' : '显示界面');
  unhideBtn.type = 'button';
  unhideBtn.hidden = true;

  hideUiBtn.addEventListener('click', () => {
    hudHidden = true;
    hud.classList.add('is-ui-hidden');
    unhideBtn.hidden = false;
  });
  unhideBtn.addEventListener('click', () => {
    hudHidden = false;
    hud.classList.remove('is-ui-hidden');
    unhideBtn.hidden = true;
  });

  row1.append(labelsBtn, openBtn, boatsBtn, tourBtn, seasonBtn);
  row2.append(qualityBtn, hideUiBtn);
  controlsBox.append(row1, row2);
  hud.append(controlsBox, unhideBtn);

  // ---- 三园穿越 (cross the three gardens, garden by garden) ----
  const TOUR_GARDENS = [
    {
      key: '圆明园', zh: '圆明园', en: 'Yuanmingyuan', poly: 0,
      scenes: ['zhengdaguangming', 'jiuzhou', 'tianrantuhua', 'wanfang', 'pengdao', 'anyougong'],
    },
    {
      key: '长春园', zh: '长春园', en: 'Changchun', poly: 1,
      scenes: ['xieqiqu', 'haiyantang', 'dashuifa', 'yuanyingguan', 'haiyuekaijin'],
    },
    {
      key: '绮春园', zh: '绮春园', en: 'Qichun', poly: 2,
      scenes: ['fuchuntang', 'tiandiyijiachun', 'zhanshiyinglv', 'zhengjuesi'],
    },
  ];

  function tourStops(kind) {
    const groups = kind === 'all' ? TOUR_GARDENS : TOUR_GARDENS.filter((g) => g.key === kind);
    const out = [];
    if (kind === 'all') {
      out.push({ kind: 'overview', zh: '三园全景', en: 'Three Gardens overview', pos: [2, 62, 86], target: [0, 0.5, -2], dwell: 2000 });
    }
    for (const g of groups) {
      const pts = [];
      for (const sid of g.scenes) {
        const s = byId[sid];
        if (!s) continue;
        const slot = slotById[sid];
        pts.push(slot ? { x: slot.x, z: slot.z } : mapXZ(s.x, s.y));
      }
      if (!pts.length) continue;
      const xs = pts.map((p) => p.x);
      const zs = pts.map((p) => p.z);
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
      const cz = (Math.min(...zs) + Math.max(...zs)) / 2;
      const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs), 24);
      out.push({
        kind: 'garden', zh: g.zh, en: g.en,
        pos: [cx, Math.max(28, span * 1.02), cz + span * 0.86],
        target: [cx, 1, cz], dwell: 1700,
      });
      g.scenes.forEach((sid, i) => {
        const s = byId[sid];
        if (!s) return;
        const slot = slotById[sid];
        const { x, z } = slot ? slot : mapXZ(s.x, s.y);
        const ang = 0.55 + i * 1.17 + g.poly * 0.69;
        const dist = 11.0 + (i % 3) * 1.8;
        const h = 5.8 + (i % 3) * 1.1;
        out.push({
          kind: 'scene', zh: s.name, en: s.en, sid: s.id,
          pos: [x + Math.cos(ang) * dist, h, z + Math.sin(ang) * dist],
          target: [x, 1.4, z], dwell: 2000,
        });
      });
    }
    return out;
  }

  function runTourStep() {
    if (!gardenTour) return;
    const st = gardenTour.stops[gardenTour.idx];
    const total = gardenTour.stops.length;
    tourBar.hidden = false;
    hud.classList.add('is-touring');
    tourBarTag.textContent = gardenTour.title;
    tourBarText.textContent = `${gardenTour.idx + 1} / ${total} · ${en ? st.en : st.zh}`;
    if (st.sid) {
      promoteDetailScene(st.sid, { activate: true });
    } else {
      desiredDetailIds.clear();
      demoteDetailScene();
    }
    const nextSt = gardenTour.stops[gardenTour.idx + 1];
    if (nextSt?.sid) {
      promoteDetailScene(nextSt.sid, { activate: false });
    }
    flyTo(st.pos, st.target, reducedMotion ? 0 : 2500, null);
    announce((en ? st.en : st.zh) + (en ? '' : ' · ') + `${gardenTour.idx + 1}/${total}`);
    gardenTour.timer = setTimeout(() => {
      if (!gardenTour) return;
      gardenTour.idx += 1;
      if (gardenTour.idx >= gardenTour.stops.length) {
        stopGardenTour();
        announce(en ? 'Garden tour finished' : '三园穿越结束');
        return;
      }
      runTourStep();
    }, reducedMotion ? 800 : 2500 + st.dwell);
  }

  function startGardenTour(kind) {
    stopGardenTour();
    if (autoTour) {
      autoTour = false;
      syncToggleUI();
    }
    const stops = tourStops(kind);
    if (!stops.length) return;
    const title = kind === 'all'
      ? (en ? 'Three gardens tour' : '三园穿越')
      : (en ? TOUR_GARDENS.find((g) => g.key === kind)?.en || kind : kind);
    gardenTour = { kind, stops, idx: 0, timer: 0, title };
    runTourStep();
    syncTourUI();
  }

  function stopGardenTour() {
    if (!gardenTour) return;
    clearTimeout(gardenTour.timer);
    gardenTour = null;
    tourBar.hidden = true;
    hud.classList.remove('is-touring');
    flight = null;
    syncTourUI();
  }

  tourBarExit.addEventListener('click', (e) => {
    e.stopPropagation();
    stopGardenTour();
    announce(en ? 'Tour stopped' : '已退出穿越');
  });

  const tourRow = el('div', 'sb-tour-row');
  tourRow.setAttribute('role', 'group');
  tourRow.setAttribute('aria-label', en ? 'Garden-crossing tours' : '三园穿越');
  const tourBtns = [];
  const mkTourBtn = (kind, label) => {
    const b = el('button', 'sb-preset-btn sb-tour-btn', label);
    b.type = 'button';
    b.dataset.tour = kind;
    b.addEventListener('click', () => {
      if (gardenTour && gardenTour.kind === kind) {
        stopGardenTour();
        announce(en ? 'Tour stopped' : '已退出穿越');
      } else {
        startGardenTour(kind);
      }
    });
    tourBtns.push({ kind, btn: b });
    return b;
  };
  tourRow.append(
    mkTourBtn('all', en ? 'Tour: three gardens' : '三园穿越'),
    mkTourBtn('圆明园', en ? 'Yuanmingyuan' : '穿越圆明园'),
    mkTourBtn('长春园', en ? 'Changchun' : '穿越长春园'),
    mkTourBtn('绮春园', en ? 'Qichun' : '穿越绮春园'),
  );
  hud.append(tourRow);

  function syncTourUI() {
    for (const { kind, btn } of tourBtns) {
      const on = Boolean(gardenTour && gardenTour.kind === kind);
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', String(on));
    }
  }

  function syncPresetUI() {
    for (const [id, b] of Object.entries(presetBtns)) {
      const active = id === activePresetId;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    }
  }

  function syncToggleUI() {
    labelsBtn.classList.toggle('on', showLabels);
    labelsBtn.setAttribute('aria-pressed', String(showLabels));
    openBtn.classList.toggle('on', showOpen);
    openBtn.setAttribute('aria-pressed', String(showOpen));
    boatsBtn.classList.toggle('on', showBoats);
    boatsBtn.setAttribute('aria-pressed', String(showBoats));
    tourBtn.classList.toggle('on', autoTour);
    tourBtn.setAttribute('aria-pressed', String(autoTour));
    const tourSpan = tourBtn.querySelector('span');
    if (tourSpan) tourSpan.textContent = autoTour ? (en ? 'Pause tour' : '暂停巡游') : (en ? 'Tour' : '巡游');
    const s = SEASONS[seasonIdx];
    seasonBtn.textContent = en ? `Season: ${s.en}` : `时节：${s.zh}`;
    qualityBtn.textContent = en
      ? `Quality: ${qualityMode === 'high' ? 'Ultra' : 'Smooth'}`
      : `画质：${qualityMode === 'high' ? '极致' : '流畅'}`;
    refreshHudRects();
  }

  let hudRects = [];
  function refreshHudRects() {
    const cr = container.getBoundingClientRect();
    if (!cr.width || !cr.height) return;
    const controlsList = hud.querySelectorAll(
      '.sb-seal-box,.sb-top-btn,.sb-compass,.sb-preset-btn,.sb-arc-svg,.sb-time-btn,.sb-toggle,.sb-ctrl-text,.sb-shichen,.sb-tour-btn,.sb-tourbar',
    );
    const next = [];
    for (const node of controlsList) {
      const r = node.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      next.push({
        left: r.left - cr.left,
        top: r.top - cr.top,
        right: r.right - cr.left,
        bottom: r.bottom - cr.top,
      });
    }
    hudRects = next;
  }

  function setHudFolded(v) {
    hudFolded = Boolean(v);
    hud.classList.toggle('is-hud-folded', hudFolded);
    foldBtn.setAttribute('aria-expanded', String(!hudFolded));
    foldBtn.textContent = hudFolded ? (en ? 'Controls' : '控制') : (en ? 'Collapse' : '收起');
    refreshHudRects();
  }

  function hitsHudControl(x, y, pad = 6) {
    for (const r of hudRects) {
      if (x >= r.left - pad && x <= r.right + pad && y >= r.top - pad && y <= r.bottom + pad) {
        return true;
      }
    }
    return false;
  }

  function hitsHudBox(x0, y0, x1, y1, pad = 4) {
    for (const r of hudRects) {
      if (!(x1 < r.left - pad || x0 > r.right + pad || y1 < r.top - pad || y0 > r.bottom + pad)) {
        return true;
      }
    }
    return false;
  }

  syncPresetUI();
  syncToggleUI();
  updateSunArcUI();

  // -------------------------------------------------------------------------
  // 3D Projected Pins (Vertical Callouts + Open Plinth Dots + Water Labels)
  // -------------------------------------------------------------------------
  const pinItems = [];
  for (const s of scenes) {
    const anchor = arch.sceneAnchors[s.id];
    if (!anchor) continue;
    const isDone = s.status === 'done';
    const claim = (claimMap[s.id] || [])[0];
    const isClaimed = Boolean(claim);
    const code = sceneIndexMap[s.id] || '';
    const sceneTitle = en ? s.en : s.name;
    const statusText = isDone
      ? en ? 'Catalogued' : '已建档'
      : isClaimed
        ? en ? 'Claimed' : '认领中'
        : en ? 'Open to claim' : '待认领';
    const pin = el(
      'button',
      `sb-pin ${isDone ? 'done' : 'open'}${isClaimed ? ' claimed' : ''}${PRIORITY_IDS.has(s.id) ? ' prio' : ''}`,
    );
    pin.type = 'button';
    pin.dataset.id = s.id;
    pin.setAttribute('aria-pressed', 'false');
    pin.setAttribute('aria-label', `#${code} ${sceneTitle} · ${statusText}`);
    pin.title = `#${code} ${sceneTitle} · ${statusText}`;

    const txt = el('span', 'sb-pin-txt', sceneTitle);
    const line = el('i', 'sb-pin-line');
    const dot = el('i', 'sb-pin-dot');
    if (!isDone && code) {
      const numBadge = el('span', 'sb-pin-num', `#${code}`);
      pin.append(txt, line, dot, numBadge);
    } else {
      pin.append(txt, line, dot);
    }

    pin.addEventListener('click', (e) => {
      e.stopPropagation();
      selectSceneInternal(s.id, { fly: true, notify: true });
    });

    labelsLayer.append(pin);
    pinItems.push({
      id: s.id,
      scene: s,
      anchor,
      el: pin,
      isDone,
      isClaimed,
      priority: PRIORITY_IDS.has(s.id) ? 2 : isDone ? 1 : 0,
      lastX: -9999,
      lastY: -9999,
      visible: true,
    });
  }

  const waterItems = WATER_LABELS.map((wl) => {
    const node = el('span', `sb-water-lbl ${wl.kind === 'garden' ? 'is-garden' : ''}`, en ? wl.en : wl.zh);
    labelsLayer.append(node);
    return {
      el: node,
      anchor: new THREE.Vector3(wl.x, wl.y, wl.z),
      kind: wl.kind,
    };
  });

  // Quick Claim Plinth floating card (shown inside HUD when selecting an open/claimed plinth)
  const claimCard = el('div', 'sb-claim-card');
  claimCard.hidden = true;
  claimCard.setAttribute('role', 'region');
  claimCard.setAttribute('aria-label', en ? 'Quick claim plinth card' : '待认领景位快捷卡片');

  const claimTop = el('div', 'sb-claim-top');
  const claimBadge = el('span', 'sb-claim-badge');
  const claimClose = el('button', 'sb-claim-close', '×');
  claimClose.type = 'button';
  claimClose.setAttribute('aria-label', en ? 'Close claim card' : '关闭认领卡');
  claimClose.addEventListener('click', (e) => {
    e.stopPropagation();
    claimCard.hidden = true;
  });
  claimTop.append(claimBadge, claimClose);

  const claimTitle = el('h4', 'sb-claim-title');
  const claimMeta = el('div', 'sb-claim-meta');
  const claimRef = el('p', 'sb-claim-ref');
  const claimNote = el('p', 'sb-claim-note');
  claimNote.hidden = true;
  const claimActions = el('div', 'sb-claim-actions');
  const claimLink = el('a', 'sb-claim-cta');
  claimLink.target = '_blank';
  claimLink.rel = 'noopener';
  const claimDetailBtn = el('button', 'sb-claim-more', en ? 'View details →' : '查看详情 →');
  claimDetailBtn.type = 'button';
  claimActions.append(claimLink, claimDetailBtn);
  claimCard.append(claimTop, claimTitle, claimMeta, claimRef, claimNote, claimActions);
  hud.append(claimCard);

  function updateClaimCard(s) {
    if (!s || s.status === 'done') {
      claimCard.hidden = true;
      return;
    }
    const code = sceneIndexMap[s.id] || '';
    const claim = (claimMap[s.id] || [])[0];
    const sceneTitle = en ? s.en : s.name;
    const gName = en ? GARDEN_EN[s.garden] || s.garden : s.garden;
    const cName = en ? CATEGORY_EN[s.category] || s.category : s.category;
    claimCard.classList.toggle('is-claimed', Boolean(claim));
    claimBadge.textContent = claim
      ? en ? `#${code} · Claimed @${claim.user}` : `#${code} · 认领中 @${claim.user}`
      : en ? `#${code} · Open plinth` : `#${code} · 虚位待认领`;
    claimTitle.textContent = sceneTitle;
    claimMeta.textContent = `${gName} · ${cName}`;
    claimRef.textContent = (en ? s.refEn || s.ref : s.ref) || '';
    const noteText = (en ? s.sameSiteNoteEn || s.sameSiteNote : s.sameSiteNote) || '';
    claimNote.textContent = noteText;
    claimNote.hidden = !noteText;
    if (claim) {
      claimLink.href = claim.url;
      claimLink.textContent = en ? `Claim Issue #${claim.issue} ↗` : `查看认领 Issue #${claim.issue} ↗`;
    } else {
      const titleParam = encodeURIComponent((en ? 'Claim: ' : '认领：') + sceneTitle);
      claimLink.href = `${repo}/issues/new?template=claim-scene.yml&title=${titleParam}`;
      claimLink.textContent = en ? 'Claim this scene ↗' : '认领此景 ↗';
    }
    claimDetailBtn.onclick = (e) => {
      e.stopPropagation();
      onSelectScene?.(s);
      document.getElementById('panel')?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'nearest' });
    };
    claimCard.hidden = false;
  }

  container.append(hud);
  requestAnimationFrame(refreshHudRects);

  const isSpace = (e) => e.code === 'Space' || e.key === ' ';
  const isTourKey = (e) =>
    isSpace(e) || ((e.key === 'p' || e.key === 'P') && !e.metaKey && !e.ctrlKey && !e.altKey);

  const onCanvasKeyDown = (e) => {
    if (isTourKey(e) && (e.target === renderer.domElement || e.target === container)) {
      e.preventDefault();
      e.stopPropagation();
      autoTour = !autoTour;
      if (autoTour) flight = null;
      syncToggleUI();
      announce(autoTour ? (en ? 'Tour started' : '已开启自动巡游') : (en ? 'Tour paused' : '已暂停巡游'));
    } else if (e.key === 'Escape' && gardenTour) {
      e.stopPropagation();
      stopGardenTour();
      announce(en ? 'Tour stopped' : '已退出穿越');
    } else if (e.key === 'Escape' && !claimCard.hidden) {
      e.stopPropagation();
      claimCard.hidden = true;
      announce(en ? 'Closed claim card' : '已关闭认领卡片');
    }
  };
  const onCanvasKeyPress = (e) => {
    if (isSpace(e) && (e.target === renderer.domElement || e.target === container)) {
      e.preventDefault();
      e.stopPropagation();
    }
  };
  container.addEventListener('keydown', onCanvasKeyDown, true);
  container.addEventListener('keypress', onCanvasKeyPress, true);

  // Canvas direct 3D picking (tap/click on building or plinth without dragging)
  let downPt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => {
    downPt = { x: e.clientX, y: e.clientY };
    renderer.domElement.focus({ preventScroll: true });
  });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!downPt) return;
    const distMoved = Math.hypot(e.clientX - downPt.x, e.clientY - downPt.y);
    downPt = null;
    if (distMoved > 6) return;

    const rect = renderer.domElement.getBoundingClientRect();
    const ndcX = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((e.clientY - rect.top) / rect.height) * 2 + 1;

    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), camera);
    const ray = raycaster.ray;

    let bestId = null;
    let bestDist = Infinity;
    const tmpPt = new THREE.Vector3();
    for (const hb of arch.sceneHitBounds) {
      if (!showOpen && byId[hb.id]?.status !== 'done') continue;
      tmpPt.set(hb.x, hb.y, hb.z);
      const dRay = ray.distanceSqToPoint(tmpPt);
      const rad = hb.r * 1.15;
      if (dRay <= rad * rad) {
        const dCam = camera.position.distanceToSquared(tmpPt);
        if (dCam < bestDist) {
          bestDist = dCam;
          bestId = hb.id;
        }
      }
    }
    if (bestId) {
      selectSceneInternal(bestId, { fly: true, notify: true });
    }
  });

  function selectSceneInternal(id, { fly = true, notify = true } = {}) {
    if (!byId[id]) return;
    if ((fly || notify) && gardenTour) stopGardenTour();
    selectedSceneId = id;
    if (autoTour) {
      autoTour = false;
      syncToggleUI();
    }
    arch.setSelected(id);
    for (const p of pinItems) {
      const active = p.id === id;
      p.el.classList.toggle('active', active);
      p.el.setAttribute('aria-pressed', String(active));
    }
    updateClaimCard(byId[id]);
    announce(`${en ? byId[id].en : byId[id].name}`);
    if (fly && arch.sceneAnchors[id]) {
      const a = arch.sceneAnchors[id];
      // Keep current camera angle offset, gently bring closer to inspect
      const offset = camera.position.clone().sub(controls.target);
      const curDist = offset.length();
      const targetDist = THREE.MathUtils.clamp(curDist, 10.5, 19);
      offset.normalize().multiplyScalar(targetDist);
      flyTo([a.x + offset.x, Math.max(4.5, a.y + offset.y), a.z + offset.z], [a.x, a.y * 0.6, a.z], 950);
    }
    if (fly || notify) {
      syncProximityDetails(true);
    }
    if (notify) {
      onSelectScene?.(byId[id]);
    }
  }

  // Projection & screen-space decluttering
  const projVec = new THREE.Vector3();
  function updateProjectedLabels(w, h) {
    if (!showLabels || hudHidden) return;

    // 1. Water & Garden horizontal labels
    const camDistOverview = camera.position.distanceTo(controls.target);
    for (const wl of waterItems) {
      projVec.copy(wl.anchor).project(camera);
      if (projVec.z > 1 || projVec.z < -1) {
        wl.el.style.opacity = '0';
        continue;
      }
      const sx = (projVec.x * 0.5 + 0.5) * w;
      const sy = (-projVec.y * 0.5 + 0.5) * h;
      const inView = sx > 20 && sx < w - 20 && sy > 20 && sy < h - 20;
      const gardenFade = wl.kind === 'garden' ? THREE.MathUtils.clamp((camDistOverview - 38) / 28, 0.25, 0.9) : 0.85;
      wl.el.style.transform = `translate3d(${sx.toFixed(1)}px, ${sy.toFixed(1)}px, 0) translate(-50%, -50%)`;
      wl.el.style.opacity = inView ? String(gardenFade) : '0';
    }

    // 2. Landmark pins with bounding-box decluttering
    const visibleCandidates = [];
    for (const p of pinItems) {
      if (!p.isDone && !showOpen) {
        p.el.style.opacity = '0';
        p.el.style.pointerEvents = 'none';
        continue;
      }
      projVec.copy(p.anchor).project(camera);
      if (projVec.z > 1 || projVec.z < -1) {
        p.el.style.opacity = '0';
        p.el.style.pointerEvents = 'none';
        continue;
      }
      const sx = (projVec.x * 0.5 + 0.5) * w;
      const sy = (-projVec.y * 0.5 + 0.5) * h;
      if (sx < 18 || sx > w - 18 || sy < 36 || sy > h - 24) {
        p.el.style.opacity = '0';
        p.el.style.pointerEvents = 'none';
        continue;
      }
      const dist = camera.position.distanceTo(p.anchor);
      const isActive = p.id === selectedSceneId;
      visibleCandidates.push({
        item: p,
        sx,
        sy,
        dist,
        score: (isActive ? 10000 : 0) + p.priority * 200 - dist,
      });
    }

    visibleCandidates.sort((a, b) => b.score - a.score);

    const occupiedBoxes = [];
    const maxPins = camDistOverview > 70 ? (w < 640 ? 6 : 10) : camDistOverview > 36 ? (w < 640 ? 9 : 16) : (w < 640 ? 12 : 22);
    const maxOpenBadges = w < 640 ? 8 : 16;
    let shownLabels = 0;
    let shownOpenBadges = 0;

    for (const c of visibleCandidates) {
      const p = c.item;
      p.el.style.transform = `translate3d(${c.sx.toFixed(1)}px, ${c.sy.toFixed(1)}px, 0)`;

      const isActive = p.id === selectedSceneId;
      // Hide non-active pins whose rendered box/dot would be covered by interactive HUD controls
      if (!isActive && (hitsHudControl(c.sx, c.sy + 18, 6) || hitsHudBox(c.sx - 10, c.sy, c.sx + 10, c.sy + 32, 4))) {
        p.el.style.opacity = '0';
        p.el.style.pointerEvents = 'none';
        continue;
      }
      // Open plinths show compact #NN atlas badges nearby without colliding, and full vertical callout on hover/active
      if (!p.isDone && !isActive) {
        p.el.classList.remove('hide-lbl');
        const badgeW = 30;
        const badgeH = 16;
        const badgeBox = {
          x0: c.sx - badgeW * 0.5,
          x1: c.sx + badgeW * 0.5,
          y0: c.sy - badgeH - 4,
          y1: c.sy + 6,
        };
        const badgeCollides = occupiedBoxes.some(
          (b) => !(badgeBox.x1 < b.x0 || badgeBox.x0 > b.x1 || badgeBox.y1 < b.y0 || badgeBox.y0 > b.y1),
        );
        const badgeHitsHud = hitsHudBox(c.sx - 16, c.sy + 16, c.sx + 16, c.sy + 40, 4);
        if (c.dist < 115 && !badgeCollides && !badgeHitsHud && shownOpenBadges < maxOpenBadges) {
          occupiedBoxes.push(badgeBox);
          shownOpenBadges++;
          p.el.classList.remove('hide-num');
          p.el.style.opacity = '0.94';
          p.el.style.pointerEvents = 'auto';
        } else {
          p.el.classList.add('hide-num');
          p.el.style.opacity = c.dist < 115 ? '0.68' : '0';
          p.el.style.pointerEvents = c.dist < 115 ? 'auto' : 'none';
        }
        continue;
      }

      // Check collision box for vertical label (above the dot)
      const boxW = (en ? 76 : 22) + 8;
      const boxH = (en ? 22 : 68) + 8;
      const box = {
        x0: c.sx - boxW * 0.5,
        x1: c.sx + boxW * 0.5,
        y0: c.sy - boxH - 12,
        y1: c.sy + 6,
      };

      const collides = occupiedBoxes.some(
        (b) => !(box.x1 < b.x0 || box.x0 > b.x1 || box.y1 < b.y0 || box.y0 > b.y1),
      );
      const hitsBottomHud = c.sy > h - 84 || (c.sy > h - 102 && c.sx > w * 0.30 && c.sx < w * 0.70);
      const hitsAnyHud = hitsHudBox(box.x0, box.y0, box.x1, box.y1, 4);

      if (isActive || (!collides && !hitsBottomHud && !hitsAnyHud && shownLabels < maxPins)) {
        occupiedBoxes.push(box);
        shownLabels++;
        p.el.classList.remove('hide-lbl');
        p.el.style.opacity = '1';
        p.el.style.pointerEvents = 'auto';
      } else {
        // Keep anchor dot visible for restored buildings when zoomed in, just hide tall text
        p.el.classList.add('hide-lbl');
        p.el.style.opacity = c.dist < 85 ? '0.68' : '0';
        p.el.style.pointerEvents = c.dist < 85 ? 'auto' : 'none';
      }
    }
  }

  // Compass rotation update
  const compassRing = compassBtn.querySelector('.sb-compass-ring');
  const camDir = new THREE.Vector3();
  function updateCompass() {
    camera.getWorldDirection(camDir);
    // North is -Z: azimuth relative to -Z
    const angleRad = Math.atan2(camDir.x, -camDir.z);
    const deg = THREE.MathUtils.radToDeg(angleRad);
    if (compassRing) {
      compassRing.style.transform = `rotate(${(-deg).toFixed(1)}deg)`;
    }
  }

  // Resize observer
  let stageW = container.clientWidth || 960;
  let stageH = container.clientHeight || 640;
  const ro = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const cr = entry.contentRect;
      if (cr.width > 10 && cr.height > 10) {
        stageW = cr.width;
        stageH = cr.height;
        renderer.setSize(stageW, stageH, false);
        camera.aspect = stageW / stageH;
        camera.updateProjectionMatrix();
        syncPostSize(stageW, stageH);
        refreshHudRects();
      }
    }
  });
  ro.observe(container);

  setHudFolded(Boolean(window.matchMedia && window.matchMedia('(max-width:740px)').matches));
  applyQuality(qualityMode);
  applyAtmosphere(currentHour);

  // Opening gentle swoop + intro clouds (instant settle for reduced-motion)
  flyTo([2, 62, 86], [0, 0.5, -2], reducedMotion ? 0 : 2100);

  // Runtime benchmark telemetry
  const initMs = Math.max(0, Math.round(performance.now() - loadStartMs));
  let firstFrameMs = null;
  let fps = 0;
  let frameCount = 0;
  let fpsWindowStart = performance.now();
  const getStats = () => ({
    initMs,
    firstFrameMs,
    fps,
    qualityMode,
    paused,
    reducedMotion,
    viewportW: stageW,
    viewportH: stageH,
    tour: gardenTour ? gardenTour.kind : null,
    tourStep: gardenTour ? gardenTour.idx : null,
    lod: lodState.on ? `${lodState.loaded}/${lodState.total}` : 'off',
    detail: getPrimaryDetailId(),
    drawCalls: renderer.info.render.calls,
    triangles: renderer.info.render.triangles,
    heapMB: performance.memory
      ? Math.round((performance.memory.usedJSHeapSize / (1024 * 1024)) * 10) / 10
      : null,
  });
  const syncStats = () => {
    const s = getStats();
    window.__ymySandboxStats = s;
    renderer.domElement.dataset.stats = JSON.stringify(s);
    return s;
  };
  syncStats();

  // Main render loop
  let rafId = 0;
  let startClock = null;
  let lastFrame = null;
  let lastShadowSpan = 56;

  function updateDynamicShadow() {
    if (qualityMode !== 'high' || !sunLight.castShadow) return;
    const camDist = camera.position.distanceTo(controls.target);
    const span = THREE.MathUtils.clamp(camDist * 0.58, 16, 58);
    const texel = (span * 2) / 2048;
    const sx = Math.round(controls.target.x / texel) * texel;
    const sz = Math.round(controls.target.z / texel) * texel;
    if (Math.abs(span - lastShadowSpan) > 0.5) {
      lastShadowSpan = span;
      sunLight.shadow.camera.left = -span;
      sunLight.shadow.camera.right = span;
      sunLight.shadow.camera.top = span;
      sunLight.shadow.camera.bottom = -span;
      sunLight.shadow.camera.updateProjectionMatrix();
      sunLight.shadow.normalBias = THREE.MathUtils.lerp(0.014, 0.038, (span - 16) / 42);
    }
    sunLight.target.position.set(sx, 0.5, sz);
    sunLight.position.copy(sunLight.target.position).addScaledVector(currentAtmo.sunDir, 95);
  }

  function tick(now) {
    if (disposed) return;
    if (startClock === null) {
      startClock = now;
      lastFrame = now;
    }
    if (!paused) {
      const dt = Math.min(0.05, Math.max(0, (now - lastFrame) * 0.001));
      lastFrame = now;
      const elapsed = Math.max(0, (now - startClock) * 0.001);

      if (flight) {
        const u = Math.min(1, Math.max(0, (now - flight.startTime) / flight.duration));
        const e = easeInOutCubic(u);
        camera.position.lerpVectors(flight.fromPos, flight.toPos, e);
        controls.target.lerpVectors(flight.fromTarget, flight.toTarget, e);
        if (flight.toHour !== null) {
          applyAtmosphere(THREE.MathUtils.lerp(flight.fromHour, flight.toHour, e));
        }
        if (u >= 1) flight = null;
      } else if (autoTour) {
        // Smooth cinematic orbit around target
        const offset = camera.position.clone().sub(controls.target);
        offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), dt * 0.11);
        camera.position.copy(controls.target).add(offset);
      }

      controls.update();
      updateDynamicShadow();
      if (!gardenTour) syncProximityDetails(false);
      worldUniforms.uTime.value = elapsed;
      skyDome.material.uniforms.uTime.value = elapsed;
      water.update(elapsed, currentAtmo);
      arch.update(elapsed, dt);
      introClouds.update(elapsed);

      if (qualityMode === 'high') {
        composer.render(dt);
      } else {
        renderer.render(scene, camera);
      }
      if (firstFrameMs === null) {
        firstFrameMs = Math.max(initMs, Math.round(performance.now() - loadStartMs));
      }
      frameCount++;
      if (now - fpsWindowStart >= 500) {
        fps = Math.round((frameCount * 1000) / (now - fpsWindowStart));
        frameCount = 0;
        fpsWindowStart = now;
        syncStats();
      } else if (frameCount === 1) {
        syncStats();
      }
      updateCompass();
      updateProjectedLabels(stageW, stageH);
    } else {
      lastFrame = now;
    }
    rafId = requestAnimationFrame(tick);
  }
  rafId = requestAnimationFrame(tick);

  // Public API
  return {
    pause() {
      paused = true;
      pausedByVisibility = false;
    },
    resume() {
      paused = false;
      pausedByVisibility = false;
      lastFrame = performance.now();
    },
    selectScene(id, { fly = true } = {}) {
      selectSceneInternal(id, { fly, notify: false });
    },
    setMaximizedState(on) {
      maxBtn.textContent = on ? (en ? 'Exit' : '退出全屏') : (en ? 'Fullscreen' : '全屏');
      maxBtn.setAttribute('aria-pressed', String(Boolean(on)));
      requestAnimationFrame(refreshHudRects);
    },
    getStats,
    startTour: startGardenTour,
    stopTour: stopGardenTour,
    resetView() {
      if (gardenTour) stopGardenTour();
      selectedSceneId = null;
      desiredDetailIds.clear();
      demoteDetailScene();
      activePresetId = 'overview';
      syncPresetUI();
      flyTo([2, 62, 86], [0, 0.5, -2], 950);
    },
    dispose() {
      disposed = true;
      loadAbortCtrl.abort();
      stopGardenTour();
      desiredDetailIds.clear();
      activeDetailIds.clear();
      detailInflight.clear();
      for (const entry of detailCache.values()) {
        arch.lodGroup.remove(entry.root);
        disposeObject3D(entry.root);
      }
      detailCache.clear();
      disposed = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      document.removeEventListener('visibilitychange', onVisibilityChange);
      container.removeEventListener('keydown', onCanvasKeyDown, true);
      container.removeEventListener('keypress', onCanvasKeyPress, true);
      renderer.domElement.removeEventListener('webglcontextlost', onWebglContextLost);
      controls.removeEventListener('start', onUserControlStart);
      controls.dispose();
      scene.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) {
          const arr = Array.isArray(obj.material) ? obj.material : [obj.material];
          arr.forEach((m) => m.dispose());
        }
      });
      if (envRT) envRT.dispose();
      pmremGen.dispose();
      envGeo.dispose();
      envMat.dispose();
      foundationBlendTex.dispose();
      lodMatteMat.dispose();
      lodGlazeMat.dispose();
      lodTerraceTopMat.dispose();
      lodTerraceSkirtMat.dispose();
      lodContactAoMat.dispose();
      if (typeof landscape.dispose === 'function') landscape.dispose();
      if (typeof water.dispose === 'function') water.dispose();
      if (typeof foliage.dispose === 'function') foliage.dispose();
      gtaoPass.dispose();
      bloomPass.dispose();
      outputPass.dispose();
      composer.dispose();
      composerTarget.dispose();
      renderer.dispose();
      renderer.domElement.remove();
      hud.remove();
    },
  };
}


