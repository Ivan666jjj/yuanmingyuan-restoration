import * as THREE from 'three';

function hash2(ix, iy, period) {
  const x = ((ix % period) + period) % period;
  const y = ((iy % period) + period) % period;
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
}

function periodicNoise(u, v, freq) {
  const x = u * freq;
  const y = v * freq;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx);
  const uy = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy, freq);
  const b = hash2(ix + 1, iy, freq);
  const c = hash2(ix, iy + 1, freq);
  const d = hash2(ix + 1, iy + 1, freq);
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}

/**
 * Converts a periodic Float32Array heightmap to a seamless RGBA DataTexture normal map.
 */
export function heightToNormalTexture(heightData, size, strength = 2.0) {
  const data = new Uint8Array(size * size * 4);
  const at = (x, y) => {
    const wx = ((x % size) + size) % size;
    const wy = ((y % size) + size) % size;
    return heightData[wy * size + wx];
  };
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const tl = at(x - 1, y - 1);
      const t = at(x, y - 1);
      const tr = at(x + 1, y - 1);
      const l = at(x - 1, y);
      const r = at(x + 1, y);
      const bl = at(x - 1, y + 1);
      const b = at(x, y + 1);
      const br = at(x + 1, y + 1);
      const gx = (tr + 2 * r + br - tl - 2 * l - bl) * strength;
      const gy = (bl + 2 * b + br - tl - 2 * t - tr) * strength;
      let nx = -gx;
      let ny = -gy;
      let nz = 1.0;
      const invLen = 1.0 / Math.hypot(nx, ny, nz);
      nx *= invLen;
      ny *= invLen;
      nz *= invLen;
      const idx = (y * size + x) * 4;
      data[idx] = Math.round((nx * 0.5 + 0.5) * 255);
      data[idx + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      data[idx + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Generates seamless 512x512 PBR meadow/earth detail albedo, normal, and roughness maps.
 */
export function makeTerrainPBRTextures() {
  const size = 512;
  const height = new Float32Array(size * size);
  const mapData = new Uint8Array(size * size * 4);
  const roughData = new Uint8Array(size * size * 4);

  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const n1 = periodicNoise(u, v, 6);
      const n2 = periodicNoise(u, v, 14);
      const n3 = periodicNoise(u, v, 32);
      const n4 = periodicNoise(u, v, 72);
      const blade = Math.sin((u * 48 + n2 * 2.4) * Math.PI * 2) * Math.cos((v * 52 - n3 * 2.1) * Math.PI * 2);
      const h = n1 * 0.36 + n2 * 0.28 + n3 * 0.20 + n4 * 0.16 + blade * 0.06;
      height[y * size + x] = h;

      // Neutral multiplicative detail around 0.86..1.12 so seasonal hues stay accurate
      const lum = Math.min(255, Math.max(175, Math.round((0.86 + (h - 0.35) * 0.42 + blade * 0.03) * 255)));
      const idx = (y * size + x) * 4;
      mapData[idx] = Math.min(255, Math.round(lum * 1.01));
      mapData[idx + 1] = lum;
      mapData[idx + 2] = Math.max(0, Math.round(lum * 0.96));
      mapData[idx + 3] = 255;

      const rVal = Math.min(250, Math.max(188, Math.round((0.79 + (1.0 - n2) * 0.11 + n4 * 0.06) * 255)));
      roughData[idx] = rVal;
      roughData[idx + 1] = rVal;
      roughData[idx + 2] = rVal;
      roughData[idx + 3] = 255;
    }
  }

  const map = new THREE.DataTexture(mapData, size, size, THREE.RGBAFormat);
  map.colorSpace = THREE.SRGBColorSpace;
  map.wrapS = THREE.RepeatWrapping;
  map.wrapT = THREE.RepeatWrapping;
  map.generateMipmaps = true;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.magFilter = THREE.LinearFilter;
  map.anisotropy = 4;
  map.needsUpdate = true;

  const normalMap = heightToNormalTexture(height, size, 2.2);
  normalMap.anisotropy = 4;

  const roughnessMap = new THREE.DataTexture(roughData, size, size, THREE.RGBAFormat);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;
  roughnessMap.generateMipmaps = true;
  roughnessMap.minFilter = THREE.LinearMipmapLinearFilter;
  roughnessMap.magFilter = THREE.LinearFilter;
  roughnessMap.anisotropy = 4;
  roughnessMap.needsUpdate = true;

  return { map, normalMap, roughnessMap };
}

/**
 * Generates a seamless 256x256 capillary ripple normal map for animated lake water.
 */
export function makeWaterNormalTexture() {
  const size = 256;
  const height = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const w1 = Math.sin((u * 4 + v * 3) * Math.PI * 2) * 0.25;
      const w2 = Math.cos((u * 7 - v * 5) * Math.PI * 2) * 0.18;
      const w3 = periodicNoise(u, v, 16) * 0.42 + periodicNoise(u, v, 32) * 0.26;
      height[y * size + x] = w1 + w2 + w3;
    }
  }
  const tex = heightToNormalTexture(height, size, 1.8);
  tex.anisotropy = 4;
  return tex;
}

function seededRand(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeCanvasTexture(size, drawFn) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  drawFn(ctx, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = 4;
  return tex;
}

/**
 * Generates 4 alpha-tested botanical foliage cluster textures for crossed leaf cards.
 */
export function makeLeafCardTextures() {
  const broadleafTex = makeCanvasTexture(256, (ctx, S) => {
    const rand = seededRand(101);
    ctx.clearRect(0, 0, S, S);
    // Subtle dark woody sprigs connecting leaf clusters
    ctx.strokeStyle = '#5a534a';
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    for (const [bx, by, tx, ty] of [
      [128, 224, 128, 108],
      [128, 176, 72, 118],
      [128, 172, 184, 116],
    ]) {
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.lineTo(tx, ty);
      ctx.stroke();
    }

    const leaves = [];
    for (let i = 0; i < 62; i++) {
      const ang = rand() * Math.PI * 2;
      const dist = Math.pow(rand(), 0.65) * 86;
      const lx = S * 0.5 + Math.cos(ang) * dist * 1.05;
      const ly = S * 0.52 + Math.sin(ang) * dist * 0.92 - 4;
      const rot = ang + (rand() - 0.5) * 0.9;
      const rLen = 18 + rand() * 16;
      const rWid = 11 + rand() * 9;
      const radialNorm = dist / 86;
      const shade = Math.round(126 + radialNorm * 78 + (1 - ly / S) * 42 + (rand() - 0.5) * 26);
      leaves.push({ lx, ly, rot, rLen, rWid, shade: Math.min(248, Math.max(108, shade)), z: radialNorm + rand() * 0.3 });
    }
    leaves.sort((a, b) => a.z - b.z);
    for (const lf of leaves) {
      ctx.save();
      ctx.translate(lf.lx, lf.ly);
      ctx.rotate(lf.rot);
      const s = lf.shade;
      ctx.fillStyle = `rgb(${s}, ${s}, ${Math.max(96, s - 6)})`;
      ctx.beginPath();
      ctx.moveTo(-lf.rLen * 0.85, 0);
      ctx.quadraticCurveTo(-lf.rLen * 0.1, -lf.rWid, lf.rLen * 0.95, 0);
      ctx.quadraticCurveTo(-lf.rLen * 0.1, lf.rWid, -lf.rLen * 0.85, 0);
      ctx.fill();
      ctx.restore();
    }
  });

  const pineTex = makeCanvasTexture(256, (ctx, S) => {
    const rand = seededRand(202);
    ctx.clearRect(0, 0, S, S);
    const hubs = [
      [128, 128],
      [78, 114],
      [178, 118],
      [96, 166],
      [162, 162],
      [128, 78],
    ];
    for (const [hx, hy] of hubs) {
      for (let i = 0; i < 34; i++) {
        const ang = (i / 34) * Math.PI * 2 + (rand() - 0.5) * 0.25;
        const len = 26 + rand() * 24;
        const shade = Math.round(118 + rand() * 116);
        ctx.strokeStyle = `rgb(${shade}, ${shade}, ${Math.max(98, shade - 8)})`;
        ctx.lineWidth = 2.4 + rand() * 1.4;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(hx, hy);
        ctx.lineTo(hx + Math.cos(ang) * len, hy + Math.sin(ang) * len * 0.84);
        ctx.stroke();
      }
    }
  });

  const willowTex = makeCanvasTexture(256, (ctx, S) => {
    const rand = seededRand(303);
    ctx.clearRect(0, 0, S, S);
    for (let w = 0; w < 12; w++) {
      const xBase = 34 + (w / 11) * 188 + (rand() - 0.5) * 10;
      const yTop = 16 + rand() * 28;
      const yBot = 205 + rand() * 40;
      const bend = (rand() - 0.5) * 26;
      ctx.strokeStyle = 'rgba(130, 128, 112, 0.85)';
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(xBase, yTop);
      ctx.quadraticCurveTo(xBase + bend, (yTop + yBot) * 0.5, xBase + bend * 1.15, yBot);
      ctx.stroke();

      const steps = 16;
      for (let k = 0; k < steps; k++) {
        const t = k / steps;
        const omt = 1 - t;
        const px = omt * omt * xBase + 2 * omt * t * (xBase + bend) + t * t * (xBase + bend * 1.15);
        const py = omt * omt * yTop + 2 * omt * t * ((yTop + yBot) * 0.5) + t * t * yBot;
        const s = Math.round(145 + (1 - t) * 70 + (rand() - 0.5) * 28);
        ctx.save();
        ctx.translate(px + (k % 2 === 0 ? -4 : 4), py);
        ctx.rotate((k % 2 === 0 ? -0.35 : 0.35) + (rand() - 0.5) * 0.25);
        ctx.fillStyle = `rgb(${s}, ${s}, ${Math.max(110, s - 8)})`;
        ctx.beginPath();
        ctx.ellipse(0, 0, 3.8, 12.5, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    }
  });

  const reedTex = makeCanvasTexture(256, (ctx, S) => {
    const rand = seededRand(404);
    ctx.clearRect(0, 0, S, S);
    for (let i = 0; i < 24; i++) {
      const bx = 42 + rand() * 172;
      const topX = bx + (rand() - 0.5) * 44;
      const topY = 24 + rand() * 88;
      const s = Math.round(145 + (1 - topY / S) * 78);
      ctx.strokeStyle = `rgb(${s}, ${s}, ${Math.max(112, s - 10)})`;
      ctx.lineWidth = 4.2 + rand() * 2.5;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(bx, S - 6);
      ctx.quadraticCurveTo((bx + topX) * 0.5, (S + topY) * 0.5, topX, topY);
      ctx.stroke();
    }
  });

  return { broadleafTex, pineTex, willowTex, reedTex };
}

/**
 * Generates an organic scalloped & feathered courtyard earth apron + wall-root
 * contact-AO decal texture so land compounds melt seamlessly into the meadow.
 */
export function makeFoundationBlendTexture() {
  const size = 256;
  const tex = makeCanvasTexture(size, (ctx, S) => {
    const img = ctx.createImageData(S, S);
    const data = img.data;
    const half = S * 0.5;
    for (let y = 0; y < S; y++) {
      const dy = (y - half) / half;
      for (let x = 0; x < S; x++) {
        const dx = (x - half) / half;
        const r = Math.hypot(dx, dy);
        const ang = Math.atan2(dy, dx);
        const scallop =
          0.08 * Math.sin(ang * 5.0 + 1.2) +
          0.05 * Math.cos(ang * 9.0 - 0.7) +
          0.03 * Math.sin(ang * 14.0 + 2.4);
        const u = x / S;
        const v = y / S;
        const n1 = periodicNoise(u, v, 8);
        const n2 = periodicNoise(u, v, 24);
        const rn = r + scallop + (n1 - 0.5) * 0.14;

        let alpha = 0;
        let colR = 44;
        let colG = 38;
        let colB = 28;
        if (rn < 0.45) {
          const t = Math.max(0, rn / 0.45);
          alpha = 0.56 - t * 0.18;
          colR = 42;
          colG = 36;
          colB = 27;
        } else if (rn < 0.75) {
          const t = (rn - 0.45) / 0.30;
          alpha = 0.38 * (1 - t * 0.55);
          colR = Math.round(52 + n2 * 14);
          colG = Math.round(47 + n2 * 12);
          colB = Math.round(35 + n2 * 9);
        } else if (rn < 0.98) {
          const t = (rn - 0.75) / 0.23;
          const sm = t * t * (3 - 2 * t);
          alpha = 0.17 * (1 - sm);
          colR = Math.round(58 + n2 * 12);
          colG = Math.round(52 + n2 * 10);
          colB = Math.round(38 + n2 * 8);
        }
        const speck = 0.88 + n2 * 0.24;
        const idx = (y * S + x) * 4;
        data[idx] = Math.min(255, Math.round(colR * speck));
        data[idx + 1] = Math.min(255, Math.round(colG * speck));
        data[idx + 2] = Math.min(255, Math.round(colB * speck));
        data[idx + 3] = Math.max(0, Math.min(255, Math.round(alpha * 255)));
      }
    }
    ctx.putImageData(img, 0, 0);
  });
  return tex;
}
