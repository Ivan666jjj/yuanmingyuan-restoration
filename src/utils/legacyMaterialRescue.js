// Rescue colors (sRGB hex) + roughness/metalness for legacy Blender procedural materials
// whose Cycles nodes were dropped by glTF export (leaving baseColorFactor = pure white 1,1,1).
export const LEGACY_MAT_RESCUE = {
  Marble_White: ['#dfdace', 0.56, 0.0],
  Marble_Aged: ['#c8c0b2', 0.68, 0.0],
  Marble_Carved: ['#d4ccc0', 0.60, 0.0],
  Rock_Taihu: ['#726f69', 0.88, 0.0],
  Stone_Revetment: ['#888378', 0.86, 0.0],
  Bluestone_Revetment: ['#6b7375', 0.84, 0.0],
  Stone_Masonry_Backing: ['#827d73', 0.88, 0.0],
  Stone_Masonry_Base: ['#7d7870', 0.88, 0.0],
  Stone_Ashlar_Rusticated: ['#a69d8f', 0.82, 0.0],
  Stone_Ashlar_Base: ['#9c9487', 0.84, 0.0],
  Stone_Ashlar_Pale: ['#bfb7a8', 0.78, 0.0],
  Stone_Rusticated_Warm: ['#ad9d87', 0.82, 0.0],
  Stone_Terrace_Retaining: ['#8c8478', 0.86, 0.0],
  Granite_BlueGrey: ['#747c80', 0.78, 0.0],
  Ramp_Compacted_Stone: ['#9e9585', 0.88, 0.0],
  Paving_Courtyard_Brick: ['#6a6864', 0.86, 0.0],
  Paving_Imperial_Path: ['#8f897e', 0.74, 0.0],
  Paving_Light_Stone: ['#a9a396', 0.78, 0.0],
  Paving_Limestone: ['#a29b8e', 0.80, 0.0],
  Paving_Qing_Brick: ['#636866', 0.86, 0.0],
  Paving_Joint_Dark: ['#494743', 0.92, 0.0],
  Paving_Dark_Border: ['#4d4b48', 0.88, 0.0],
  Paving_Dark_Joint: ['#44423e', 0.92, 0.0],
  Paving_Joints: ['#4c4a46', 0.92, 0.0],
  Courtyard_Paving: ['#74716a', 0.84, 0.0],
  Wall_Palace_Red: ['#7c261f', 0.84, 0.0],
  Hall_Red_Wall: ['#7c261f', 0.84, 0.0],
  Polychrome_Archway_Red: ['#842a22', 0.68, 0.0],
  Wall_Plaster_Warm: ['#c6b8a2', 0.86, 0.0],
  Wall_Jiangnan_Plaster: ['#d6d1c6', 0.86, 0.0],
  Brick_Warm_Stucco: ['#a8765f', 0.86, 0.0],
  Brick_Gray: ['#787672', 0.86, 0.0],
  Brick_Gray_Wall: ['#7a7874', 0.86, 0.0],
  Brick_Garden_Wall: ['#85685d', 0.86, 0.0],
  Brick_Maze_PinkGrey: ['#9d857d', 0.86, 0.0],
  Stucco_Warm_Rose: ['#b89282', 0.84, 0.0],
  Stucco_Dusty_Rose: ['#ad887b', 0.84, 0.0],
  Mural_Euro_Cream: ['#c9bda4', 0.80, 0.0],
  Mural_Euro_Roof_Red: ['#883a2c', 0.72, 0.0],
  Mural_Euro_Ochre: ['#a9804b', 0.78, 0.0],
  Mural_Vista_Sky: ['#8ba1b5', 0.82, 0.0],
  Mural_Vista_Hill: ['#576b64', 0.88, 0.0],
  Roof_Gray_Tile: ['#4b5057', 0.60, 0.0],
  Roof_Gray_Cylindrical_Tile: ['#484d54', 0.58, 0.0],
  Tile_Glazed_Green: ['#286342', 0.36, 0.05],
  Tile_Glazed_Gold: ['#b3882b', 0.32, 0.15],
  Glaze_Peacock_Green: ['#1d6858', 0.34, 0.06],
  Glaze_Peacock_Turquoise: ['#237a76', 0.32, 0.06],
  Grass_Ground: ['#506139', 0.94, 0.0],
  Grass_Lawn: ['#526639', 0.94, 0.0],
  Grass_Early_Summer: ['#566d3a', 0.94, 0.0],
  Grass_Midsummer: ['#465f32', 0.94, 0.0],
  Grass_Midspring: ['#5c743f', 0.94, 0.0],
  Grass_Hill_Slope: ['#4c5e36', 0.94, 0.0],
  Pine_Canopy: ['#2e4729', 0.90, 0.0],
  Pine_Canopy_Dark: ['#22381f', 0.90, 0.0],
  Pine_Xianfa: ['#2c4628', 0.90, 0.0],
  Cypress_Pine: ['#2b4628', 0.90, 0.0],
  Cypress_Topiary: ['#2f4c2a', 0.88, 0.0],
  Clipped_Cypress_Hedge: ['#2f4a2a', 0.88, 0.0],
  Hedge_Trimmed_Evergreen: ['#324d2c', 0.88, 0.0],
  Willow_Foliage: ['#556d38', 0.88, 0.0],
  Willow_Canopy_Summer: ['#4f6b33', 0.88, 0.0],
  Spring_Willow_Green: ['#627a3d', 0.88, 0.0],
  Summer_Tree_Fresh: ['#446331', 0.88, 0.0],
  Ginkgo_Autumn: ['#b09234', 0.86, 0.0],
  Autumn_Canopy: ['#966734', 0.88, 0.0],
  Spring_Crabapple_Pink: ['#bf7c82', 0.84, 0.0],
  Spring_Magnolia_White: ['#dfd7cc', 0.80, 0.0],
  Lotus_Leaf_Pad: ['#3d5c32', 0.72, 0.0],
  Willow_Arbor: ['#4a5e33', 0.88, 0.0],
  Tree_Bark: ['#544030', 0.94, 0.0],
  Timber_Door_Dark: ['#4b241d', 0.56, 0.0],
  Timber_Lattice_Dark: ['#5a2920', 0.54, 0.0],
  Timber_Mullion_Dark: ['#4c281e', 0.58, 0.0],
  Timber_Dark: ['#432a1e', 0.66, 0.0],
  Timber_Bridge_Deck: ['#6a523c', 0.82, 0.0],
  Bamboo_Mottled: ['#8c7d4d', 0.68, 0.0],
  Bamboo_Fretwork: ['#7b6b42', 0.72, 0.0],
  Sculpture_Bronze: ['#4a3f2d', 0.36, 0.85],
  Incense_Bronze: ['#5c4728', 0.34, 0.88],
  Zodiac_Bronze: ['#4f422c', 0.36, 0.86],
  Fountain_Bronze: ['#4b412e', 0.38, 0.84],
  Cupola_Slate_Bronze: ['#464f4b', 0.42, 0.65],
  Aviary_Copper_Mesh_Iron: ['#3f4742', 0.52, 0.72],
  斗栱青绿彩饰: ['#265c52', 0.62, 0.0],
  朱红漆木构: ['#82261c', 0.42, 0.0],
  檐下青绿椽飞: ['#2b5446', 0.62, 0.0],
  贴金装饰线: ['#c49736', 0.28, 0.88],
  深枣红隔扇框: ['#4a1b16', 0.48, 0.0],
  山花木板: ['#633a28', 0.76, 0.0],
  灰瓦脊兽与博风: ['#4e535a', 0.64, 0.0],
  青灰筒瓦屋面: ['#484d54', 0.58, 0.0],
  糊窗素纸: ['#cbc2ad', 0.88, 0.0],
};

export function rescueLegacyMaterial(mat) {
  if (!mat || mat.map) return;
  const c = mat.color;
  // Only intervene if glTF export dropped procedural color to near-pure white
  if (!c || c.r < 0.96 || c.g < 0.96 || c.b < 0.96) return;
  const nm = mat.name || '';
  const hit = LEGACY_MAT_RESCUE[nm];
  if (hit) {
    mat.color.set(hit[0]);
    mat.roughness = hit[1];
    mat.metalness = hit[2];
    return;
  }
  // Safe keyword fallback for any future unnamed procedural material
  if (/marble|汉白玉|白石/i.test(nm)) { mat.color.set('#dfdace'); mat.roughness = 0.58; }
  else if (/grass|lawn|草/i.test(nm)) { mat.color.set('#506139'); mat.roughness = 0.94; }
  else if (/pine|cypress|松|柏/i.test(nm)) { mat.color.set('#2e4729'); mat.roughness = 0.90; }
  else if (/willow|canopy|foliage|tree|柳|树|叶/i.test(nm)) { mat.color.set('#526b36'); mat.roughness = 0.88; }
  else if (/ginkgo|autumn|银杏|秋/i.test(nm)) { mat.color.set('#a88934'); mat.roughness = 0.86; }
  else if (/roof|tile|瓦/i.test(nm)) { mat.color.set('#4a4f56'); mat.roughness = 0.60; }
  else if (/red|palace|朱红|红墙/i.test(nm)) { mat.color.set('#7c261f'); mat.roughness = 0.82; }
  else if (/paving|brick|青砖|墁地/i.test(nm)) { mat.color.set('#6a6864'); mat.roughness = 0.86; }
  else if (/stone|rock|石|山/i.test(nm)) { mat.color.set('#807b72'); mat.roughness = 0.86; }
  else if (/bark|timber|wood|木/i.test(nm)) { mat.color.set('#543c2c'); mat.roughness = 0.84; }
  else if (/bronze|gold|铜|金/i.test(nm)) { mat.color.set('#b88e32'); mat.roughness = 0.34; mat.metalness = 0.85; }
}
