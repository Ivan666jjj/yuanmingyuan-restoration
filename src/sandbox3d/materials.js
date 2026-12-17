import * as THREE from 'three';

const NOISE_GLSL = /* glsl */ `
float ymyHash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float ymyVnoise2(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = ymyHash21(i);
  float b = ymyHash21(i + vec2(1.0, 0.0));
  float c = ymyHash21(i + vec2(0.0, 1.0));
  float d = ymyHash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float ymyFbm2(vec2 p) {
  float sum = 0.0;
  float amp = 0.5;
  for (int i = 0; i < 3; i++) {
    sum += amp * ymyVnoise2(p);
    p = p * 2.03 + vec2(17.1, 31.7);
    amp *= 0.5;
  }
  return sum;
}
`;

/**
 * Shared dynamic world uniforms for synchronized cloud shadows, height mist, wind, and nightfall.
 */
export function createWorldUniforms() {
  return {
    uTime: { value: 0 },
    uCloudStrength: { value: 0.14 },
    uMistColor: { value: new THREE.Color(0xdcc7a4) },
    uMistDensity: { value: 0.22 },
    uNightFactor: { value: 0.0 },
  };
}

/**
 * Injects world-space Qing architectural surface micro-detail (tubular roof tile flutes,
 * overlap courses, masonry/plaster patina, under-eave depth darkening, cloud shadows, and roughness patina)
 * into a MeshStandardMaterial without altering any GLB geometry.
 */
export function enhanceArchitectureMaterial(mat, { isGlaze = false, worldUniforms = null } = {}) {
  mat.customProgramCacheKey = () => (isGlaze ? 'ymy-arch-glaze-v2' : 'ymy-arch-matte-v2');
  const uTimeRef = worldUniforms ? worldUniforms.uTime : { value: 0 };
  const uCloudRef = worldUniforms ? worldUniforms.uCloudStrength : { value: 0 };
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uYmyTime = uTimeRef;
    shader.uniforms.uYmyCloudStrength = uCloudRef;
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        varying vec3 vYmyWPos;
        varying vec3 vYmyWNrm;
        varying vec3 vYmyHorizView;
        `,
      )
      .replace(
        '#include <worldpos_vertex>',
        /* glsl */ `
        #include <worldpos_vertex>
        vec4 ymyWp = vec4(transformed, 1.0);
        vec3 ymyWn = objectNormal;
        #ifdef USE_INSTANCING
          ymyWp = instanceMatrix * ymyWp;
          ymyWn = mat3(instanceMatrix) * ymyWn;
        #endif
        vYmyWPos = (modelMatrix * ymyWp).xyz;
        vYmyWNrm = normalize(mat3(modelMatrix) * ymyWn);
        vec2 ymyHz2 = vec2(-vYmyWNrm.z, vYmyWNrm.x);
        float ymyHzLen = length(ymyHz2);
        vec3 ymyWHoriz = ymyHzLen > 1e-4 ? vec3(ymyHz2.x / ymyHzLen, 0.0, ymyHz2.y / ymyHzLen) : vec3(1.0, 0.0, 0.0);
        vYmyHorizView = normalize((viewMatrix * vec4(ymyWHoriz, 0.0)).xyz);
        `,
      );

    const roughnessPatch = isGlaze
      ? 'roughnessFactor = clamp(roughnessFactor + (ymyCoarse - 0.5) * 0.14 - ymyFlute * 0.06 * ymyRoofMask, 0.14, 0.52);'
      : 'roughnessFactor = clamp(roughnessFactor + (ymyFine - 0.5) * 0.14 + (ymyCoarse - 0.5) * 0.10, 0.45, 0.96);';

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uYmyTime;
        uniform float uYmyCloudStrength;
        varying vec3 vYmyWPos;
        varying vec3 vYmyWNrm;
        varying vec3 vYmyHorizView;
        ${NOISE_GLSL}
        `,
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        vec3 ymyWN = normalize(vYmyWNrm);
        vec2 ymyHoriz = length(vec2(-ymyWN.z, ymyWN.x)) > 1e-4
          ? normalize(vec2(-ymyWN.z, ymyWN.x))
          : vec2(1.0, 0.0);

        float ymyRoofMask = smoothstep(0.20, 0.42, ymyWN.y) * (1.0 - smoothstep(0.84, 0.94, ymyWN.y));
        float ymyWallMask = 1.0 - smoothstep(0.25, 0.55, abs(ymyWN.y));
        float ymyFlatMask = smoothstep(0.86, 0.96, ymyWN.y);
        float ymyUnderMask = smoothstep(0.0, -0.35, ymyWN.y);

        float ymyUTile = dot(vYmyWPos.xz, ymyHoriz) * 26.0;
        float ymyVCourse = vYmyWPos.y * 20.0;
        float ymyFlute = sin(ymyUTile * 6.2831853);
        float ymyCourse = smoothstep(0.0, 0.25, fract(ymyVCourse));

        float ymyCoarse = ymyFbm2(vYmyWPos.xz * 2.2 + vYmyWPos.y * 1.6);
        float ymyFine = ymyVnoise2(vYmyWPos.xz * 18.0 + vYmyWPos.y * 14.0);

        // Tubular roof tile ribs & overlap courses
        float ymyTone = 1.0 + ymyFlute * 0.10 * ymyRoofMask - (1.0 - ymyCourse) * 0.065 * ymyRoofMask;

        // Masonry brick courses, plaster mottling & ground dampness
        float ymyBrick = sin(vYmyWPos.y * 38.0) * 0.028;
        float ymyDamp = mix(0.86, 1.0, smoothstep(0.50, 0.92, vYmyWPos.y));
        ymyTone *= mix(1.0, (0.94 + ymyCoarse * 0.12 + ymyBrick) * ymyDamp, ymyWallMask);

        // Carved plinth / marble stone grain
        ymyTone *= mix(1.0, 0.94 + ymyFine * 0.12, ymyFlatMask);

        // Under-eave depth darkening
        ymyTone *= mix(1.0, 0.72, ymyUnderMask);

        // Subtle per-compound weathering tone variation
        float ymyCompound = ymyFbm2(vYmyWPos.xz * 0.35);
        ymyTone *= (0.94 + ymyCoarse * 0.08 + (ymyCompound - 0.5) * 0.08);
        diffuseColor.rgb = clamp(diffuseColor.rgb * ymyTone, 0.0, 1.0);

        // Low ground-contact earth/moss patina where plinths & walls meet soil
        float ymyBaseMoss = (1.0 - smoothstep(0.50, 0.84, vYmyWPos.y)) * smoothstep(0.38, 0.72, ymyCoarse);
        diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.86, 0.88, 0.78), ymyBaseMoss * 0.45);

        // Moving overhead cloud shadows
        float ymyCloud = ymyFbm2(vYmyWPos.xz * 0.016 + vec2(uYmyTime * 0.014, uYmyTime * 0.008));
        diffuseColor.rgb *= (1.0 - smoothstep(0.46, 0.78, ymyCloud) * uYmyCloudStrength);
        `,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        ${roughnessPatch}
        `,
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        float ymyTileSlope = cos(ymyUTile * 6.2831853) * 0.26 * ymyRoofMask;
        normal = normalize(normal + vYmyHorizView * ymyTileSlope);
        `,
      );
  };
  mat.needsUpdate = true;
  return mat;
}

/**
 * Injects continuous world-space terrain/meadow/shoreline/stone-embankment micro-texture
 * across terrain, lake islands, stone revetments, and building terrace tops.
 */
export function enhanceTerrainMaterial(
  mat,
  { waterLevel = 0.505, snowUniform = { value: 0.0 }, isStoneBank = false, worldUniforms = null } = {},
) {
  mat.customProgramCacheKey = () => (isStoneBank ? 'ymy-stone-bank-v2' : 'ymy-terrain-v2');
  const uTimeRef = worldUniforms ? worldUniforms.uTime : { value: 0 };
  const uCloudRef = worldUniforms ? worldUniforms.uCloudStrength : { value: 0 };
  const uMistColRef = worldUniforms ? worldUniforms.uMistColor : { value: new THREE.Color(0xdcc7a4) };
  const uMistDensRef = worldUniforms ? worldUniforms.uMistDensity : { value: 0 };
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uSnow = snowUniform;
    shader.uniforms.uYmyTime = uTimeRef;
    shader.uniforms.uYmyCloudStrength = uCloudRef;
    shader.uniforms.uYmyMistColor = uMistColRef;
    shader.uniforms.uYmyMistDensity = uMistDensRef;
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        varying vec3 vYmyWPos;
        varying vec3 vYmyWNrm;
        `,
      )
      .replace(
        '#include <worldpos_vertex>',
        /* glsl */ `
        #include <worldpos_vertex>
        vec4 ymyWp = vec4(transformed, 1.0);
        vec3 ymyWn = objectNormal;
        #ifdef USE_INSTANCING
          ymyWp = instanceMatrix * ymyWp;
          ymyWn = mat3(instanceMatrix) * ymyWn;
        #endif
        vYmyWPos = (modelMatrix * ymyWp).xyz;
        vYmyWNrm = normalize(mat3(modelMatrix) * ymyWn);
        `,
      );

    const bodyPatch = isStoneBank
      ? /* glsl */ `
        vec3 ymyWN = normalize(vYmyWNrm);
        float ymyRow = floor(vYmyWPos.y * 7.5);
        float ymyCourseY = fract(vYmyWPos.y * 7.5);
        float ymyRun = vYmyWPos.x + vYmyWPos.z + ymyRow * 0.45;
        float ymyJointX = fract(ymyRun * 1.45);
        float ymyMortar = smoothstep(0.0, 0.12, ymyCourseY) * smoothstep(0.0, 0.08, ymyJointX);
        float ymyGrain = ymyFbm2(vYmyWPos.xz * 4.5 + vYmyWPos.y * 3.2);
        float ymyBlockVar = 0.90 + 0.18 * ymyHash21(vec2(floor(ymyRun * 1.45), ymyRow));
        float ymyMoss = 1.0 - smoothstep(${(waterLevel - 0.02).toFixed(3)}, ${(waterLevel + 0.16).toFixed(3)}, vYmyWPos.y);
        diffuseColor.rgb *= (0.86 + ymyGrain * 0.22) * ymyBlockVar * mix(0.84, 1.0, ymyMortar);
        diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.68, 0.74, 0.62), ymyMoss * 0.65);
        float ymyBankSnow = uSnow * smoothstep(0.62, 0.88, ymyWN.y) * smoothstep(0.32, 0.72, ymyGrain);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.88, 0.91, 0.94), ymyBankSnow * 0.72);
        float ymyWetRough = mix(0.84, 0.50, ymyMoss);
        `
      : /* glsl */ `
        vec3 ymyWN = normalize(vYmyWNrm);
        vec2 ymyP = vYmyWPos.xz;
        float ymyFbmLow = ymyFbm2(ymyP * 0.24);
        float ymyFbmMid = ymyFbm2(ymyP * 1.35);
        float ymyFine = ymyVnoise2(ymyP * 8.5);
        float ymyRich = 0.88 + ymyFbmLow * 0.14 + (ymyFbmMid - 0.5) * 0.14 + (ymyFine - 0.5) * 0.08;
        diffuseColor.rgb *= ymyRich;
        diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.06, 0.98, 0.90), smoothstep(0.42, 0.75, ymyFbmMid) * 0.35);

        // Exposed loess/rock strata on steeper hills & West Hills slopes
        float ymySlopeMask = 1.0 - smoothstep(0.68, 0.93, ymyWN.y);
        float ymyStrata = 0.86 + 0.22 * sin(vYmyWPos.y * 4.2 + ymyFbmMid * 3.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.95, 0.91, 0.84) * ymyStrata, ymySlopeMask * 0.65);

        // Damp lakeside earth darkening
        float ymyWetMask = 1.0 - smoothstep(${(waterLevel - 0.01).toFixed(3)}, ${(waterLevel + 0.14).toFixed(3)}, vYmyWPos.y);
        diffuseColor.rgb *= mix(1.0, 0.76, ymyWetMask);

        // Winter organic snow patches
        float ymySnowPatch = uSnow * smoothstep(0.62, 0.88, ymyWN.y) * smoothstep(0.28, 0.72, ymyFbmMid * 0.7 + ymyFbmLow * 0.3);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.88, 0.91, 0.94), ymySnowPatch * 0.78);
        float ymyWetRough = mix(0.92 + (ymyFine - 0.5) * 0.10, 0.42, ymyWetMask);
        ymyWetRough = mix(ymyWetRough, 0.78, ymySnowPatch * 0.6);
        `;

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uSnow;
        uniform float uYmyTime;
        uniform float uYmyCloudStrength;
        uniform vec3 uYmyMistColor;
        uniform float uYmyMistDensity;
        varying vec3 vYmyWPos;
        varying vec3 vYmyWNrm;
        ${NOISE_GLSL}
        `,
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        ${bodyPatch}
        float ymyTerrainCloud = ymyFbm2(vYmyWPos.xz * 0.016 + vec2(uYmyTime * 0.014, uYmyTime * 0.008));
        diffuseColor.rgb *= (1.0 - smoothstep(0.46, 0.78, ymyTerrainCloud) * uYmyCloudStrength);
        `,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = clamp(ymyWetRough, 0.35, 0.98);
        `,
      )
      .replace(
        '#include <fog_fragment>',
        /* glsl */ `
        #include <fog_fragment>
        float ymyCamDist = length(cameraPosition - vYmyWPos);
        float ymyLowMist = exp(-max(0.0, vYmyWPos.y - 0.50) * 0.52) * smoothstep(78.0, 185.0, ymyCamDist) * uYmyMistDensity;
        float ymyMtnHaze = smoothstep(95.0, 245.0, ymyCamDist) * smoothstep(2.0, 15.0, vYmyWPos.y) * 0.42;
        gl_FragColor.rgb = mix(gl_FragColor.rgb, uYmyMistColor, clamp(ymyLowMist + ymyMtnHaze, 0.0, 0.72));
        `,
      );
  };
  mat.needsUpdate = true;
  return mat;
}

/**
 * Generates a soft warm-charcoal radial contact-AO shadow texture for buildings & trees.
 */
export function makeSoftShadowTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(64, 64, 6, 64, 64, 62);
  g.addColorStop(0.0, 'rgba(20, 17, 13, 0.56)');
  g.addColorStop(0.45, 'rgba(20, 17, 13, 0.28)');
  g.addColorStop(0.78, 'rgba(20, 17, 13, 0.08)');
  g.addColorStop(1.0, 'rgba(20, 17, 13, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
