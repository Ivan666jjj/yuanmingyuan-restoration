import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  PRIORITY_IDS,
  SEASONS,
  TIME_PRESETS,
  VIEW_PRESETS,
  WATER_LABELS,
  formatShichen,
} from './constants.js';
import {
  computeAtmosphere,
  createIntroClouds,
  createLandscape,
  createSkyDome,
  createWaterSystem,
} from './skyWater.js';
import { buildScenes3D } from './architecture.js';
import { buildFoliage } from './foliage.js';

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
  lang = 'zh',
  onSelectScene,
  onRequestPoster,
  onToggleMax,
  isMaximized = false,
}) {
  const en = lang === 'en';
  const byId = Object.fromEntries(scenes.map((s) => [s.id, s]));

  // State
  let currentHour = 16.55; // 申时 16:33
  let seasonIdx = 0; // 金秋
  let qualityMode = window.innerWidth < 768 ? 'medium' : 'high';
  let showLabels = true;
  let showOpen = true;
  let showBoats = true;
  let autoTour = false;
  let hudHidden = false;
  let activePresetId = 'overview';
  let selectedSceneId = null;
  let paused = false;
  let disposed = false;

  // 1. Renderer & Scene
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.className = 'sb-canvas';
  container.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0xcda97d, 0.00175);

  const camera = new THREE.PerspectiveCamera(36, 1.5, 0.5, 1500);
  camera.position.set(22, 38, 68);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(-2, 1.0, -5);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 14;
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

  // World Systems
  const skyDome = createSkyDome();
  scene.add(skyDome);
  const landscape = createLandscape(scene, SEASONS[seasonIdx]);
  const water = createWaterSystem(scene);
  const arch = buildScenes3D(scene, scenes, claimMap);
  const foliage = buildFoliage(scene, arch.occupied, SEASONS[seasonIdx]);
  const introClouds = createIntroClouds(scene);

  // Quality application
  function applyQuality(mode) {
    qualityMode = mode;
    const dpr = mode === 'high' ? Math.min(window.devicePixelRatio || 1, 2) : Math.min(window.devicePixelRatio || 1, 1.25);
    renderer.setPixelRatio(dpr);
    const sSize = mode === 'high' ? 2048 : 1024;
    if (sunLight.shadow.mapSize.width !== sSize) {
      sunLight.shadow.mapSize.set(sSize, sSize);
      if (sunLight.shadow.map) {
        sunLight.shadow.map.dispose();
        sunLight.shadow.map = null;
      }
    }
    const w = container.clientWidth || 960;
    const h = container.clientHeight || 640;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
  }

  // Atmosphere application
  let currentAtmo = computeAtmosphere(currentHour, SEASONS[seasonIdx]);
  function applyAtmosphere(hour) {
    currentHour = Math.max(4.5, Math.min(22.0, hour));
    const season = SEASONS[seasonIdx];
    const atmo = computeAtmosphere(currentHour, season);
    currentAtmo = atmo;

    sunLight.position.copy(atmo.sunDir).multiplyScalar(95);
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

    arch.setNightFactor(atmo.nightFactor);
    updateSunArcUI();
  }

  // Camera flight
  let flight = null;
  function flyTo(posArr, targetArr, durationMs = 1150, targetHour = null) {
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
    if (autoTour) {
      autoTour = false;
      syncToggleUI();
    }
  };
  controls.addEventListener('start', onUserControlStart);

  // -------------------------------------------------------------------------
  // Video-Style Floating HUD
  // -------------------------------------------------------------------------
  const hud = el('div', 'sb-hud');
  const vignette = el('div', 'sb-vignette');
  const labelsLayer = el('div', 'sb-labels');
  hud.append(vignette, labelsLayer);

  // Top-left seal & title
  const sealBox = el('div', 'sb-seal-box');
  const seal = el('span', 'sb-seal', '圆');
  const titleWrap = el('div', 'sb-title-wrap');
  const mainTitle = el('div', 'sb-title', en ? 'Yuanmingyuan' : '圆明三园');
  const subTitle = el('div', 'sb-subtitle', en ? 'Three Gardens · Before 1860' : '一八六〇年前的三维全景');
  titleWrap.append(mainTitle, subTitle);
  sealBox.append(seal, titleWrap);
  hud.append(sealBox);

  // Top-right compass + max/poster quick buttons
  const topRight = el('div', 'sb-topright');
  const compassBtn = el('button', 'sb-compass');
  compassBtn.type = 'button';
  compassBtn.title = en ? 'Reset North' : '正北回正';
  compassBtn.setAttribute('aria-label', compassBtn.title);
  compassBtn.innerHTML = `<span class="sb-compass-ring"><i class="sb-compass-needle"></i><span class="sb-compass-n">${en ? 'N' : '北'}</span></span>`;
  compassBtn.addEventListener('click', () => {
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
  maxBtn.addEventListener('click', () => onToggleMax?.());

  const posterBtn = el('button', 'sb-top-btn', en ? 'Poster' : '海报');
  posterBtn.type = 'button';
  posterBtn.addEventListener('click', () => onRequestPoster?.());

  topRight.append(posterBtn, maxBtn, compassBtn);
  hud.append(topRight);

  // Bottom-left presets (2 rows of 5)
  const presetsBox = el('div', 'sb-presets');
  const presetBtns = {};
  for (let row = 0; row < 2; row++) {
    const rowEl = el('div', 'sb-preset-row');
    for (const p of VIEW_PRESETS.slice(row * 5, row * 5 + 5)) {
      const btn = el('button', 'sb-preset-btn', en ? p.en : p.zh);
      btn.type = 'button';
      btn.dataset.preset = p.id;
      btn.addEventListener('click', () => {
        activePresetId = p.id;
        syncPresetUI();
        flyTo(p.pos, p.target, 1200, p.hour ?? null);
        if (p.sceneId && byId[p.sceneId]) {
          selectSceneInternal(p.sceneId, { fly: false, notify: true });
        }
      });
      presetBtns[p.id] = btn;
      rowEl.append(btn);
    }
    presetsBox.append(rowEl);
  }
  hud.append(presetsBox);

  // Bottom-center SVG Sun-Arc & Shichen Time Dial
  const sunBox = el('div', 'sb-sunarc');
  const svgNS = 'http://www.w3.org/2000/svg';
  const arcSvg = document.createElementNS(svgNS, 'svg');
  arcSvg.setAttribute('viewBox', '0 0 220 52');
  arcSvg.setAttribute('class', 'sb-arc-svg');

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
    shichenEl.textContent = formatShichen(currentHour, en);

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
      b.classList.toggle('active', id === closestId);
    }
  }

  // Bottom-right utility toggles
  const controlsBox = el('div', 'sb-controls');
  const row1 = el('div', 'sb-ctrl-row');
  const row2 = el('div', 'sb-ctrl-row');

  const mkToggle = (labelZh, labelEn, initial, onToggle) => {
    const b = el('button', 'sb-toggle');
    b.type = 'button';
    b.innerHTML = `<i class="sb-sq"></i><span>${en ? labelEn : labelZh}</span>`;
    b.classList.toggle('on', initial);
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
  const boatsBtn = mkToggle('画舫', 'Boats', showBoats, () => {
    showBoats = !showBoats;
    arch.setShowBoats(showBoats);
    syncToggleUI();
  });
  const tourBtn = mkToggle('巡游', 'Tour', autoTour, () => {
    autoTour = !autoTour;
    if (autoTour) flight = null;
    syncToggleUI();
  });

  const seasonBtn = el('button', 'sb-ctrl-text');
  seasonBtn.type = 'button';
  seasonBtn.addEventListener('click', () => {
    seasonIdx = (seasonIdx + 1) % SEASONS.length;
    const next = SEASONS[seasonIdx];
    landscape.updateSeason(next);
    foliage.setSeason(next);
    applyAtmosphere(currentHour);
    syncToggleUI();
  });

  const qualityBtn = el('button', 'sb-ctrl-text');
  qualityBtn.type = 'button';
  qualityBtn.addEventListener('click', () => {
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

  function syncPresetUI() {
    for (const [id, b] of Object.entries(presetBtns)) {
      b.classList.toggle('active', id === activePresetId);
    }
  }

  function syncToggleUI() {
    labelsBtn.classList.toggle('on', showLabels);
    openBtn.classList.toggle('on', showOpen);
    boatsBtn.classList.toggle('on', showBoats);
    tourBtn.classList.toggle('on', autoTour);
    const s = SEASONS[seasonIdx];
    seasonBtn.textContent = en ? `Season: ${s.en}` : `时节：${s.zh}`;
    qualityBtn.textContent = en
      ? `Quality: ${qualityMode === 'high' ? 'Ultra' : 'Smooth'}`
      : `画质：${qualityMode === 'high' ? '极致' : '流畅'}`;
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
    const isClaimed = Boolean(claimMap[s.id]);
    const pin = el(
      'button',
      `sb-pin ${isDone ? 'done' : 'open'}${isClaimed ? ' claimed' : ''}${PRIORITY_IDS.has(s.id) ? ' prio' : ''}`,
    );
    pin.type = 'button';
    pin.dataset.id = s.id;
    pin.setAttribute('aria-label', en ? s.en : s.name);

    const txt = el('span', 'sb-pin-txt', en ? s.en : s.name);
    const line = el('i', 'sb-pin-line');
    const dot = el('i', 'sb-pin-dot');
    pin.append(txt, line, dot);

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

  container.append(hud);

  // Canvas direct 3D picking (tap/click on building or plinth without dragging)
  let downPt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => {
    downPt = { x: e.clientX, y: e.clientY };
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
    selectedSceneId = id;
    arch.setSelected(id);
    for (const p of pinItems) {
      p.el.classList.toggle('active', p.id === id);
    }
    if (fly && arch.sceneAnchors[id]) {
      const a = arch.sceneAnchors[id];
      // Keep current camera angle offset, gently bring closer to inspect
      const offset = camera.position.clone().sub(controls.target);
      const curDist = offset.length();
      const targetDist = THREE.MathUtils.clamp(curDist, 22, 42);
      offset.normalize().multiplyScalar(targetDist);
      flyTo([a.x + offset.x, Math.max(8, a.y + offset.y), a.z + offset.z], [a.x, a.y * 0.6, a.z], 950);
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
    const maxPins = w < 640 ? 16 : 28;
    let shownLabels = 0;

    for (const c of visibleCandidates) {
      const p = c.item;
      p.el.style.transform = `translate3d(${c.sx.toFixed(1)}px, ${c.sy.toFixed(1)}px, 0)`;

      const isActive = p.id === selectedSceneId;
      // Open dots stay tiny and subtle unless hovered/active; restored pins show vertical callouts if space allows
      if (!p.isDone && !isActive) {
        p.el.classList.remove('hide-lbl');
        p.el.style.opacity = c.dist < 90 ? '0.78' : '0';
        p.el.style.pointerEvents = c.dist < 90 ? 'auto' : 'none';
        continue;
      }

      // Check collision box for vertical label (above the dot)
      const boxW = en ? 76 : 22;
      const boxH = en ? 22 : 68;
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

      if (isActive || (!collides && !hitsBottomHud && shownLabels < maxPins)) {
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
      }
    }
  });
  ro.observe(container);

  applyQuality(qualityMode);
  applyAtmosphere(currentHour);

  // Opening gentle swoop + intro clouds
  flyTo([2, 62, 86], [0, 0.5, -2], 2100);

  // Main render loop
  let rafId = 0;
  let startClock = null;
  let lastFrame = null;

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
      skyDome.material.uniforms.uTime.value = elapsed;
      water.update(elapsed, currentAtmo);
      arch.update(elapsed, dt);
      introClouds.update(elapsed);

      renderer.render(scene, camera);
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
    },
    resume() {
      paused = false;
      lastFrame = performance.now();
    },
    selectScene(id, { fly = true } = {}) {
      selectSceneInternal(id, { fly, notify: false });
    },
    setMaximizedState(on) {
      maxBtn.textContent = on ? (en ? 'Exit' : '退出全屏') : (en ? 'Fullscreen' : '全屏');
      maxBtn.setAttribute('aria-pressed', String(Boolean(on)));
    },
    resetView() {
      activePresetId = 'overview';
      syncPresetUI();
      flyTo([2, 62, 86], [0, 0.5, -2], 950);
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      controls.removeEventListener('start', onUserControlStart);
      controls.dispose();
      scene.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) {
          const arr = Array.isArray(obj.material) ? obj.material : [obj.material];
          arr.forEach((m) => m.dispose());
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
      hud.remove();
    },
  };
}
