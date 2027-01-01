// G.T. Road (NH-19) Road Network, Cross-Intersection, Side Alleys,
// Interlocking Paver Sidewalks, Hazard Curbs, Raised Median, Highway Gantry & Horizon Skyline.

import { WORLD, ROAD_EDGE_X, SIDEWALK_OUTER_X } from '../config.js';

export function buildRoadNetwork(scene) {
  const B = window.BABYLON;

  // --- Shared PBR Ground Materials ---
  const asphaltMat = new B.PBRMaterial('asphaltPBR', scene);
  const aAlb = new B.Texture('public/textures/asphalt_albedo.png', scene);
  const aNrm = new B.Texture('public/textures/asphalt_normal.png', scene);
  const aOrm = new B.Texture('public/textures/asphalt_orm.png', scene);
  [aAlb, aNrm, aOrm].forEach((t) => { t.uScale = 3.2; t.vScale = 36; t.anisotropicFilteringLevel = 4; });
  asphaltMat.albedoTexture = aAlb;
  asphaltMat.bumpTexture = aNrm;
  asphaltMat.bumpTexture.level = 0.85;
  asphaltMat.metallicTexture = aOrm;
  asphaltMat.useAmbientOcclusionFromMetallicTextureRed = true;
  asphaltMat.useRoughnessFromMetallicTextureGreen = true;
  asphaltMat.useMetallnessFromMetallicTextureBlue = true;
  asphaltMat.roughness = 1.0;
  asphaltMat.metallic = 0.08;
  asphaltMat.freeze();

  const crossAsphaltMat = asphaltMat.clone('crossAsphaltPBR');
  crossAsphaltMat.albedoTexture = aAlb.clone();
  crossAsphaltMat.albedoTexture.uScale = 18;
  crossAsphaltMat.albedoTexture.vScale = 2.6;
  crossAsphaltMat.bumpTexture = aNrm.clone();
  crossAsphaltMat.bumpTexture.uScale = 18;
  crossAsphaltMat.bumpTexture.vScale = 2.6;
  crossAsphaltMat.freeze();

  const paverMat = new B.PBRMaterial('paverPBR', scene);
  const pAlb = new B.Texture('public/textures/paver_albedo.png', scene);
  const pNrm = new B.Texture('public/textures/paver_normal.png', scene);
  const pOrm = new B.Texture('public/textures/paver_orm.png', scene);
  [pAlb, pNrm, pOrm].forEach((t) => { t.uScale = 2.2; t.vScale = 24; t.anisotropicFilteringLevel = 4; });
  paverMat.albedoTexture = pAlb;
  paverMat.bumpTexture = pNrm;
  paverMat.metallicTexture = pOrm;
  paverMat.useAmbientOcclusionFromMetallicTextureRed = true;
  paverMat.useRoughnessFromMetallicTextureGreen = true;
  paverMat.useMetallnessFromMetallicTextureBlue = true;
  paverMat.roughness = 1.0;
  paverMat.metallic = 0.04;
  paverMat.freeze();

  const curbMat = new B.PBRMaterial('curbPBR', scene);
  const cAlb = new B.Texture('public/textures/curb_albedo.png', scene);
  const cNrm = new B.Texture('public/textures/curb_normal.png', scene);
  cAlb.uScale = 16; cAlb.vScale = 1;
  cNrm.uScale = 16; cNrm.vScale = 1;
  curbMat.albedoTexture = cAlb;
  curbMat.bumpTexture = cNrm;
  curbMat.roughness = 0.88;
  curbMat.metallic = 0.02;
  curbMat.freeze();

  const medianSoilMat = new B.PBRMaterial('medianSoilMat', scene);
  medianSoilMat.albedoColor = new B.Color3(0.28, 0.24, 0.16);
  medianSoilMat.roughness = 0.96;
  medianSoilMat.metallic = 0.0;
  medianSoilMat.freeze();

  const dirtMat = new B.PBRMaterial('surroundingEarth', scene);
  const dTex = new B.Texture('public/textures/plaster_concrete.png', scene);
  dTex.uScale = 40; dTex.vScale = 40;
  dirtMat.albedoTexture = dTex;
  dirtMat.albedoColor = new B.Color3(0.58, 0.50, 0.40);
  dirtMat.roughness = 0.95;
  dirtMat.metallic = 0.0;
  dirtMat.freeze();

  // --- Base Outer Earth Apron (prevents horizon void) ---
  const baseGround = B.MeshBuilder.CreateGround('outerTerrain', { width: 420, height: 420 }, scene);
  baseGround.position.y = -0.06;
  baseGround.material = dirtMat;
  baseGround.receiveShadows = true;
  baseGround.freezeWorldMatrix();

  // --- Main G.T. Road Carriageway ---
  const mainRoad = B.MeshBuilder.CreateGround(
    'gtRoadMain',
    { width: WORLD.carriagewayWidth + 0.4, height: WORLD.roadLength },
    scene
  );
  mainRoad.position.y = 0.0;
  mainRoad.material = asphaltMat;
  mainRoad.receiveShadows = true;
  mainRoad.freezeWorldMatrix();

  // --- Burnpur / Hutton Cross-Road (z = 0) ---
  const crossRoad = B.MeshBuilder.CreateGround(
    'burnpurCrossRoad',
    { width: WORLD.crossRoadSpan, height: WORLD.crossRoadWidth },
    scene
  );
  crossRoad.position.set(0, 0.008, WORLD.crossRoadZ);
  crossRoad.material = crossAsphaltMat;
  crossRoad.receiveShadows = true;
  crossRoad.freezeWorldMatrix();

  // --- Secondary Side Alleys (z = -52, +52) ---
  for (const az of WORLD.alleyZPositions) {
    const alley = B.MeshBuilder.CreateGround(
      `alley_${az}`,
      { width: 88, height: WORLD.alleyWidth },
      scene
    );
    alley.position.set(0, 0.006, az);
    alley.material = crossAsphaltMat;
    alley.receiveShadows = true;
    alley.freezeWorldMatrix();
  }

  // --- Crisp Weathered Thermoplastic Road Markings ---
  const paintMat = new B.PBRMaterial('roadPaint', scene);
  paintMat.albedoColor = new B.Color3(0.88, 0.85, 0.76);
  paintMat.roughness = 0.78;
  paintMat.metallic = 0.0;
  paintMat.zOffset = -1;
  paintMat.freeze();

  const yellowPaintMat = new B.PBRMaterial('roadYellowPaint', scene);
  yellowPaintMat.albedoColor = new B.Color3(0.88, 0.66, 0.16);
  yellowPaintMat.roughness = 0.78;
  yellowPaintMat.metallic = 0.0;
  yellowPaintMat.zOffset = -1;
  yellowPaintMat.freeze();

  const whiteStrips = [];
  const yellowStrips = [];

  // Dashed lane lines along both carriageways
  for (let z = -98; z <= 98; z += 6.2) {
    if (Math.abs(z - WORLD.crossRoadZ) < 8.5) continue;
    for (const lx of [-3.9, 3.9]) {
      const dash = B.MeshBuilder.CreateGround(`dash_${lx}_${z}`, { width: 0.18, height: 2.8 }, scene);
      dash.position.set(lx, 0.015, z);
      whiteStrips.push(dash);
    }
  }
  // Solid shoulder edge lines (broken across crossroad & alleys)
  const segs = [[-104, -56], [-48, -6.5], [6.5, 48], [56, 104]];
  for (const [z0, z1] of segs) {
    const len = z1 - z0;
    const zc = (z0 + z1) * 0.5;
    for (const ex of [-ROAD_EDGE_X + 0.35, ROAD_EDGE_X - 0.35]) {
      const line = B.MeshBuilder.CreateGround(`edge_${ex}_${zc}`, { width: 0.16, height: len }, scene);
      line.position.set(ex, 0.015, zc);
      whiteStrips.push(line);
    }
    // Yellow inner line next to central median
    for (const mx of [-1.05, 1.05]) {
      const yline = B.MeshBuilder.CreateGround(`ymed_${mx}_${zc}`, { width: 0.16, height: len }, scene);
      yline.position.set(mx, 0.015, zc);
      yellowStrips.push(yline);
    }
  }

  // Zebra crossings & stop bars around the main intersection
  for (const sz of [-6.8, 6.8]) {
    const stop = B.MeshBuilder.CreateGround(`stop_${sz}`, { width: WORLD.carriagewayWidth - 1.2, height: 0.42 }, scene);
    stop.position.set(0, 0.016, sz + (sz > 0 ? 2.4 : -2.4));
    whiteStrips.push(stop);
    for (let x = -5.8; x <= 5.8; x += 1.08) {
      if (Math.abs(x) < 0.85) continue;
      const bar = B.MeshBuilder.CreateGround(`zeb_${sz}_${x}`, { width: 0.52, height: 2.9 }, scene);
      bar.position.set(x, 0.016, sz);
      whiteStrips.push(bar);
    }
  }
  for (const sx of [-8.8, 8.8]) {
    for (let z = -4.6; z <= 4.6; z += 1.08) {
      const bar = B.MeshBuilder.CreateGround(`zebx_${sx}_${z}`, { width: 2.7, height: 0.52 }, scene);
      bar.position.set(sx, 0.017, z);
      whiteStrips.push(bar);
    }
  }

  const mergedWhite = B.Mesh.MergeMeshes(whiteStrips, true, true, undefined, false, true);
  if (mergedWhite) {
    mergedWhite.name = 'roadMarkingsWhite';
    mergedWhite.material = paintMat;
    mergedWhite.receiveShadows = true;
    mergedWhite.freezeWorldMatrix();
  }
  const mergedYellow = B.Mesh.MergeMeshes(yellowStrips, true, true, undefined, false, true);
  if (mergedYellow) {
    mergedYellow.name = 'roadMarkingsYellow';
    mergedYellow.material = yellowPaintMat;
    mergedYellow.receiveShadows = true;
    mergedYellow.freezeWorldMatrix();
  }

  // --- Raised Interlocking-Paver Sidewalks + Hazard Curbs (Segmented for crossroad/alleys) ---
  const curbMeshes = [];
  const sidewalkBlocks = [
    [-108, -55.4],
    [-48.6, -5.8],
    [5.8, 48.6],
    [55.4, 108],
  ];
  for (const [z0, z1] of sidewalkBlocks) {
    const len = z1 - z0;
    const zc = (z0 + z1) * 0.5;
    for (const side of [-1, 1]) {
      const sx = side * (ROAD_EDGE_X + WORLD.sidewalkWidth * 0.5);
      const sw = B.MeshBuilder.CreateBox(
        `sidewalk_${side}_${zc}`,
        { width: WORLD.sidewalkWidth, height: WORLD.sidewalkHeight, depth: len },
        scene
      );
      sw.position.set(sx, WORLD.sidewalkHeight * 0.5, zc);
      sw.material = paverMat;
      sw.receiveShadows = true;
      sw.freezeWorldMatrix();

      // Hazard painted curb face along carriageway edge
      const curb = B.MeshBuilder.CreateBox(
        `curb_${side}_${zc}`,
        { width: 0.28, height: WORLD.sidewalkHeight + 0.02, depth: len },
        scene
      );
      curb.position.set(side * (ROAD_EDGE_X + 0.14), (WORLD.sidewalkHeight + 0.02) * 0.5, zc);
      curbMeshes.push(curb);
    }
  }

  // --- Raised Central Median Divider (leaving open gap at main intersection & alleys) ---
  const medianSpans = [[-102, -56], [-48, -10.5], [10.5, 48], [56, 102]];
  for (const [z0, z1] of medianSpans) {
    const len = z1 - z0;
    const zc = (z0 + z1) * 0.5;
    const med = B.MeshBuilder.CreateBox(
      `median_${zc}`,
      { width: WORLD.medianWidth, height: 0.24, depth: len },
      scene
    );
    med.position.set(0, 0.12, zc);
    curbMeshes.push(med);

    const soil = B.MeshBuilder.CreateGround(
      `medSoil_${zc}`,
      { width: WORLD.medianWidth - 0.34, height: len - 0.5 },
      scene
    );
    soil.position.set(0, 0.248, zc);
    soil.material = medianSoilMat;
    soil.receiveShadows = true;
    soil.freezeWorldMatrix();
  }

  const mergedCurbs = B.Mesh.MergeMeshes(curbMeshes, true, true, undefined, false, true);
  if (mergedCurbs) {
    mergedCurbs.name = 'hazardCurbsAndMedians';
    mergedCurbs.material = curbMat;
    mergedCurbs.receiveShadows = true;
    mergedCurbs.freezeWorldMatrix();
  }

  // --- Overhead NH-19 G.T. Road Green Highway Gantry Sign ---
  _buildHighwayGantry(scene, 24.0);

  // --- Subtle Hazy Horizon Skyline Massing (prevents empty edge down far roads) ---
  _buildHorizonSkyline(scene);
}

function _buildHighwayGantry(scene, zPos) {
  const B = window.BABYLON;
  const steelMat = new B.PBRMaterial('gantrySteel', scene);
  steelMat.albedoColor = new B.Color3(0.46, 0.49, 0.52);
  steelMat.metallic = 0.78;
  steelMat.roughness = 0.42;
  steelMat.freeze();

  const spanX = SIDEWALK_OUTER_X - 2.6; // 8.4m each side (total 16.8m)
  const beamH = 6.9;
  const parts = [];
  for (const sx of [-spanX, spanX]) {
    const leg = B.MeshBuilder.CreateCylinder(`gLeg_${sx}`, { height: beamH + 0.4, diameter: 0.30, tessellation: 10 }, scene);
    leg.position.set(sx, (beamH + 0.4) * 0.5, zPos);
    parts.push(leg);
    const base = B.MeshBuilder.CreateBox(`gBase_${sx}`, { width: 0.72, height: 0.45, depth: 0.72 }, scene);
    base.position.set(sx, 0.225, zPos);
    parts.push(base);
  }
  const topBeam = B.MeshBuilder.CreateBox('gTopBeam', { width: spanX * 2 + 0.6, height: 0.28, depth: 0.32 }, scene);
  topBeam.position.set(0, beamH, zPos);
  parts.push(topBeam);
  const botBeam = B.MeshBuilder.CreateBox('gBotBeam', { width: spanX * 2 + 0.6, height: 0.22, depth: 0.32 }, scene);
  botBeam.position.set(0, beamH - 1.1, zPos);
  parts.push(botBeam);

  const mergedFrame = B.Mesh.MergeMeshes(parts, true, true, undefined, false, true);
  if (mergedFrame) {
    mergedFrame.name = 'gtRoadGantryFrame';
    mergedFrame.material = steelMat;
    mergedFrame.receiveShadows = true;
    mergedFrame.freezeWorldMatrix();
  }

  // Green bilingual NH-19 signboard facing BOTH travel directions
  const signMat = new B.PBRMaterial('gtHighwaySignMat', scene);
  const stex = new B.Texture('public/textures/sign_highway_gt.png', scene);
  stex.anisotropicFilteringLevel = 4;
  signMat.albedoTexture = stex;
  signMat.emissiveTexture = stex;
  signMat.emissiveColor = new B.Color3(0.28, 0.32, 0.28);
  signMat.roughness = 0.48;
  signMat.metallic = 0.15;
  signMat.freeze();

  const backingMat = new B.PBRMaterial('gtHighwayBackMat', scene);
  backingMat.albedoColor = new B.Color3(0.18, 0.22, 0.20);
  backingMat.metallic = 0.65;
  backingMat.roughness = 0.5;
  backingMat.freeze();

  const boardBack = B.MeshBuilder.CreateBox('gtHighwaySignBacking', { width: 9.8, height: 3.05, depth: 0.14 }, scene);
  boardBack.position.set(0, beamH - 0.55, zPos - 0.2);
  boardBack.material = backingMat;
  boardBack.freezeWorldMatrix();

  // South-facing plane (visible from hero camera looking North +Z)
  const frontSign = B.MeshBuilder.CreatePlane('gtHighwaySignSouth', { width: 9.7, height: 2.95 }, scene);
  frontSign.position.set(0, beamH - 0.55, zPos - 0.28);
  frontSign.material = signMat;
  frontSign.freezeWorldMatrix();

  // North-facing plane (visible when driving South -Z)
  const backSign = B.MeshBuilder.CreatePlane('gtHighwaySignNorth', { width: 9.7, height: 2.95 }, scene);
  backSign.position.set(0, beamH - 0.55, zPos - 0.12);
  backSign.rotation.y = Math.PI;
  backSign.material = signMat;
  backSign.freezeWorldMatrix();
}

function _buildHorizonSkyline(scene) {
  const B = window.BABYLON;
  const distMat = new B.PBRMaterial('horizonCityMat', scene);
  distMat.albedoColor = new B.Color3(0.66, 0.56, 0.46);
  distMat.roughness = 0.94;
  distMat.metallic = 0.0;
  distMat.freeze();

  const blocks = [];
  let seed = 42;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  for (let i = 0; i < 42; i++) {
    const ang = (i / 42) * Math.PI * 2;
    const rad = 118 + rand() * 52;
    const w = 12 + rand() * 18;
    const d = 12 + rand() * 16;
    const h = 11 + rand() * 24;
    const b = B.MeshBuilder.CreateBox(`skyline_${i}`, { width: w, height: h, depth: d }, scene);
    b.position.set(Math.cos(ang) * rad, h * 0.5 - 0.2, Math.sin(ang) * rad);
    b.rotation.y = rand() * Math.PI;
    blocks.push(b);
  }
  const merged = B.Mesh.MergeMeshes(blocks, true, true, undefined, false, true);
  if (merged) {
    merged.name = 'distantAsansolSkyline';
    merged.material = distMat;
    merged.isPickable = false;
    merged.receiveShadows = false;
    merged.freezeWorldMatrix();
  }
}
