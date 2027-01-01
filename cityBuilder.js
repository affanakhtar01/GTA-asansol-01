// Asansol City Block Builder: Places multi-storey GLB buildings, Bengali + English
// shopfront signboards, vehicles + ambient cruisers, Neem & Ashoka trees, streetlights,
// electric poles with sagging catenary power wires, vendor carts, signals, and dust motes.

import {
  WORLD,
  ROAD_EDGE_X,
  BUILDING_LINE_X,
  SHOP_SIGN_TEXTURES,
  PLASTER_VARIANTS,
  QUALITY_PRESETS,
} from '../config.js';

// Building blueprint footprints matching scripts/build_assets.py
const BUILDING_SPECS = {
  shophouse_3f_heritage: { width: 10.0, depth: 10.2, signY: 3.46, signW: 6.8, signH: 1.45, signZOff: 5.58 },
  commercial_4f_modern:  { width: 12.0, depth: 11.0, signY: 4.46, signW: 8.6, signH: 1.40, signZOff: 5.95 },
  corner_bazaar_2f:      { width: 10.6, depth: 10.6, signY: 3.82, signW: 7.4, signH: 1.38, signZOff: 5.88 },
  midrise_apartment_5f:  { width: 13.6, depth: 11.2, signY: 3.30, signW: 8.4, signH: 1.42, signZOff: 6.18 },
};

export function buildAsansolCity(scene, lib, lighting) {
  const B = window.BABYLON;
  const ambientVehicles = [];
  const poleAnchorsLeft = [];
  const poleAnchorsRight = [];

  // Shared materials for shopfront signboards & hanging blade signs
  const signMatCache = new Map();
  const getSignMat = (path) => {
    if (!signMatCache.has(path)) {
      const m = new B.PBRMaterial(`signMat_${path}`, scene);
      const t = new B.Texture(path, scene, true, false);
      t.anisotropicFilteringLevel = 4;
      m.albedoTexture = t;
      m.emissiveTexture = t;
      m.emissiveColor = new B.Color3(0.22, 0.20, 0.16);
      m.roughness = 0.56;
      m.metallic = 0.08;
      lighting.registerShopMaterial(m);
      signMatCache.set(path, m);
    }
    return signMatCache.get(path);
  };

  const signFrameMat = new B.PBRMaterial('signFrameSteel', scene);
  signFrameMat.albedoColor = new B.Color3(0.14, 0.15, 0.17);
  signFrameMat.metallic = 0.72;
  signFrameMat.roughness = 0.44;
  signFrameMat.freeze();

  let signIdx = 0;
  let plasterIdx = 0;

  const placeBuilding = (type, side, zCenter, extraRotY = 0) => {
    const spec = BUILDING_SPECS[type];
    // Buildings in GLB face +Z. On west side (-X), rotate +90deg (+PI/2) to face road (+X).
    // On east side (+X), rotate -90deg (-PI/2) to face road (-X).
    const baseRotY = side < 0 ? Math.PI * 0.5 : -Math.PI * 0.5;
    const rotY = baseRotY + extraRotY;
    const xPos = side * (BUILDING_LINE_X + spec.depth * 0.5 + 0.5);
    const plasterTex = PLASTER_VARIANTS[(plasterIdx++) % PLASTER_VARIANTS.length];
    // Hero buildings near the intersection cast crisp directional shadows
    const isHero = Math.abs(zCenter) <= 44;

    lib.place(type, {
      position: [xPos, 0.0, zCenter],
      rotationY: rotY,
      castShadow: isHero,
      cullDistance: 195,
      swapWallTex: type === 'commercial_4f_modern' ? null : plasterTex,
      label: `bldg_${type}_${side}_${zCenter}`,
    });

    // Mount crisp Bengali + English flex signboard flush to building front
    const signPath = SHOP_SIGN_TEXTURES[(signIdx++) % SHOP_SIGN_TEXTURES.length];
    const sinR = Math.sin(rotY);
    const cosR = Math.cos(rotY);
    const sx = xPos + sinR * spec.signZOff;
    const sz = zCenter + cosR * spec.signZOff;

    // Slim dark metal signboard frame
    const frame = B.MeshBuilder.CreateBox(
      `signFrame_${side}_${zCenter}`,
      { width: spec.signW + 0.16, height: spec.signH + 0.14, depth: 0.12 },
      scene
    );
    frame.position.set(sx, spec.signY, sz);
    frame.rotation.y = rotY;
    frame.material = signFrameMat;
    frame.receiveShadows = true;
    frame.freezeWorldMatrix();

    // Properly oriented CreatePlane front face (default plane faces -Z -> rotate -PI/2 on West, +PI/2 on East)
    const signFace = B.MeshBuilder.CreatePlane(
      `shopSign_${side}_${zCenter}`,
      { width: spec.signW, height: spec.signH },
      scene
    );
    signFace.position.set(sx + sinR * 0.075, spec.signY, sz + cosR * 0.075);
    signFace.rotation.y = side < 0 ? -Math.PI * 0.5 : Math.PI * 0.5;
    signFace.material = getSignMat(signPath);
    signFace.receiveShadows = true;
    signFace.freezeWorldMatrix();

    // Occasional perpendicular double-sided hanging Chai/Bazar blade sign
    if (signIdx % 3 === 1 && isHero) {
      const bx = xPos + sinR * (spec.signZOff + 0.58);
      const bz = zCenter + cosR * (spec.signZOff + 0.58) + 1.8;
      const bBack = B.MeshBuilder.CreateBox(
        `bladeFrame_${side}_${zCenter}`,
        { width: 0.94, height: 1.38, depth: 0.08 },
        scene
      );
      bBack.position.set(bx, spec.signY - 0.55, bz);
      bBack.material = signFrameMat;
      bBack.freezeWorldMatrix();
      for (const fdir of [-1, 1]) {
        const bFace = B.MeshBuilder.CreatePlane(
          `bladeFace_${side}_${zCenter}_${fdir}`,
          { width: 0.88, height: 1.32 },
          scene
        );
        bFace.position.set(bx, spec.signY - 0.55, bz + fdir * 0.048);
        bFace.rotation.y = fdir < 0 ? 0 : Math.PI;
        bFace.material = getSignMat('public/textures/sign_hanging_chai.png');
        bFace.freezeWorldMatrix();
      }
    }
  };

  // --- 1. Main G.T. Road Blocks (Both Sides, Respecting Cross-Road & Alleys) ---
  const westSlots = [
    ['midrise_apartment_5f', -84],
    ['shophouse_3f_heritage', -68],
    ['corner_bazaar_2f', -40],
    ['shophouse_3f_heritage', -28],
    ['commercial_4f_modern', -14],
    ['corner_bazaar_2f', 14],
    ['shophouse_3f_heritage', 27],
    ['midrise_apartment_5f', 41],
    ['commercial_4f_modern', 68],
    ['shophouse_3f_heritage', 84],
  ];
  const eastSlots = [
    ['commercial_4f_modern', -84],
    ['shophouse_3f_heritage', -68],
    ['midrise_apartment_5f', -40],
    ['commercial_4f_modern', -25],
    ['corner_bazaar_2f', -13],
    ['shophouse_3f_heritage', 14],
    ['commercial_4f_modern', 28],
    ['corner_bazaar_2f', 41],
    ['shophouse_3f_heritage', 68],
    ['midrise_apartment_5f', 84],
  ];

  for (const [t, z] of westSlots) placeBuilding(t, -1, z);
  for (const [t, z] of eastSlots) placeBuilding(t, 1, z);

  // --- 2. Flanking Buildings along Burnpur / Hutton Cross-Road (depth down side street!) ---
  const crossFlanks = [
    { type: 'shophouse_3f_heritage', x: -30, z: -12.8, rotY: 0 },
    { type: 'commercial_4f_modern',  x: -44, z: -13.2, rotY: 0 },
    { type: 'corner_bazaar_2f',      x: -30, z:  12.8, rotY: Math.PI },
    { type: 'shophouse_3f_heritage', x:  30, z: -12.8, rotY: 0 },
    { type: 'midrise_apartment_5f',  x:  44, z: -13.4, rotY: 0 },
    { type: 'shophouse_3f_heritage', x:  30, z:  12.8, rotY: Math.PI },
  ];
  for (const f of crossFlanks) {
    lib.place(f.type, {
      position: [f.x, 0, f.z],
      rotationY: f.rotY,
      castShadow: false,
      cullDistance: 170,
      swapWallTex: PLASTER_VARIANTS[(plasterIdx++) % PLASTER_VARIANTS.length],
    });
  }

  // --- 3. Streetlights (Central Median Dual-Arm + Sidewalk Corners) ---
  for (let z = -88; z <= 88; z += 22) {
    if (Math.abs(z) < 12) continue;
    if (Math.abs(Math.abs(z) - 52) < 6) continue;
    lib.place('streetlight_pole', { position: [0, 0.22, z], rotationY: Math.PI * 0.5, castShadow: Math.abs(z) <= 46 });
    lib.place('streetlight_pole', { position: [0, 0.22, z], rotationY: -Math.PI * 0.5, castShadow: false });
    if (Math.abs(z) <= 44) {
      lighting.registerLampLight(new B.Vector3(2.2, 6.8, z));
      lighting.registerLampLight(new B.Vector3(-2.2, 6.8, z));
    }
  }

  // --- 4. Electric Utility Poles + Sagging Catenary Power Wires ---
  const poleZs = [-78, -58, -38, -18, 12, 32, 46, 66, 86];
  for (const z of poleZs) {
    const px = ROAD_EDGE_X + 0.85;
    lib.place('electric_pole', { position: [-px, WORLD.sidewalkHeight, z], rotationY: Math.PI * 0.5, castShadow: Math.abs(z) <= 40 });
    lib.place('electric_pole', { position: [ px, WORLD.sidewalkHeight, z], rotationY: -Math.PI * 0.5, castShadow: Math.abs(z) <= 40 });
    poleAnchorsLeft.push(new B.Vector3(-px, WORLD.sidewalkHeight + 8.75, z));
    poleAnchorsRight.push(new B.Vector3( px, WORLD.sidewalkHeight + 8.75, z));
  }
  _buildCatenaryWires(scene, poleAnchorsLeft, poleAnchorsRight);

  // --- 5. Traffic Signals at Main Burnpur/Hutton Road Intersection ---
  const signals = [
    { pos: [-ROAD_EDGE_X - 0.8, WORLD.sidewalkHeight, -6.5], rotY: 0 },
    { pos: [ ROAD_EDGE_X + 0.8, WORLD.sidewalkHeight,  6.5], rotY: Math.PI },
    { pos: [ ROAD_EDGE_X + 0.8, WORLD.sidewalkHeight, -6.5], rotY: -Math.PI * 0.5 },
    { pos: [-ROAD_EDGE_X - 0.8, WORLD.sidewalkHeight,  6.5], rotY: Math.PI * 0.5 },
  ];
  for (const s of signals) {
    lib.place('traffic_signal', { position: s.pos, rotationY: s.rotY, castShadow: true });
  }

  // --- 6. Lush Neem Avenue Trees & Median Ashoka Palms ---
  const neemPositions = [
    [-9.6, -64], [-9.6, -34], [-9.8, -11], [-9.6, 20], [-9.7, 36], [-9.6, 64], [-9.5, 80],
    [ 9.6, -72], [ 9.7, -30], [ 9.6, -12], [ 9.6, 18], [ 9.8, 34], [ 9.6, 62], [ 9.7, 78],
  ];
  neemPositions.forEach(([x, z], i) => {
    const sc = 0.86 + (i % 3) * 0.14;
    lib.place('neem_tree', {
      position: [x, WORLD.sidewalkHeight, z],
      rotationY: (i * 1.9) % (Math.PI * 2),
      scale: sc,
      castShadow: Math.abs(z) <= 44,
    });
    lib.addContactAO(x, z, 3.8 * sc, 3.8 * sc, WORLD.sidewalkHeight + 0.015, 0.42);
  });

  // Slender Ashoka palms along the raised central median divider
  for (let z = -94; z <= 94; z += 16) {
    if (Math.abs(z) < 13 || Math.abs(Math.abs(z) - 52) < 8) continue;
    lib.place('ashoka_tree', {
      position: [0, 0.24, z],
      rotationY: (z * 0.4) % (Math.PI * 2),
      scale: 0.72 + ((Math.abs(z) % 5) * 0.04),
      castShadow: false,
    });
  }

  // --- 7. Parked Vehicles (Authentic Asansol Street Mix + Grounded Contact AO) ---
  const parked = [
    { type: 'auto_rickshaw',    x: -5.3, z: -18.5, rotY: 0.04,             ao: [1.7, 2.9] },
    { type: 'auto_rickshaw',    x:  5.4, z:  16.0, rotY: Math.PI - 0.05,   ao: [1.7, 2.9] },
    { type: 'toto_erickshaw',   x: -5.3, z: -26.5, rotY: 0.02,             ao: [1.6, 2.9] },
    { type: 'toto_erickshaw',   x:  5.4, z: -22.0, rotY: Math.PI,          ao: [1.6, 2.9] },
    { type: 'indian_sedan',     x: -5.3, z:  28.0, rotY: 0.0,              ao: [2.2, 4.6], tint: [0.84, 0.85, 0.87] },
    { type: 'indian_sedan',     x:  5.3, z: -34.0, rotY: Math.PI,          ao: [2.2, 4.6], tint: [0.58, 0.50, 0.40] },
    { type: 'indian_hatchback', x: -5.3, z:  14.8, rotY: 0.0,              ao: [2.1, 4.1], tint: [0.68, 0.14, 0.16] },
    { type: 'indian_hatchback', x:  5.3, z:  31.5, rotY: Math.PI,          ao: [2.1, 4.1], tint: [0.16, 0.30, 0.54] },
    { type: 'commuter_bike',    x: -6.1, z: -13.2, rotY: -0.45,            ao: [0.9, 2.0] },
    { type: 'commuter_bike',    x: -6.2, z: -14.6, rotY: -0.52,            ao: [0.9, 2.0] },
    { type: 'commuter_bike',    x:  6.1, z:  12.5, rotY: Math.PI + 0.4,    ao: [0.9, 2.0] },
    { type: 'commuter_bike',    x:  6.1, z: -15.5, rotY: Math.PI + 0.55,   ao: [0.9, 2.0] },
    { type: 'auto_rickshaw',    x: -5.3, z: -42.5, rotY: 0.05,             ao: [1.7, 2.9] },
    { type: 'toto_erickshaw',   x:  5.4, z:  42.0, rotY: Math.PI + 0.02,   ao: [1.6, 2.9] },
  ];
  for (const v of parked) {
    lib.place(v.type, {
      position: [v.x, 0, v.z],
      rotationY: v.rotY,
      castShadow: Math.abs(v.z) <= 44,
      tintMaterial: v.tint ? 'paint' : null,
      tintColor: v.tint || null,
    });
    lib.addContactAO(v.x, v.z, v.ao[0], v.ao[1], 0.018, 0.66, v.rotY);
  }

  // --- 8. Gently Cruising Ambient Vehicles (brings G.T. Road alive!) ---
  const cruiserSpecs = [
    { type: 'auto_rickshaw', x: -2.85, z: -55, dir: 1, speed: 6.2, rotY: 0 },
    { type: 'toto_erickshaw', x: 2.85, z: 58, dir: -1, speed: 5.0, rotY: Math.PI },
    { type: 'indian_sedan', x: -2.85, z: 18, dir: 1, speed: 8.4, rotY: 0, tint: [0.90, 0.88, 0.82] },
  ];
  for (const c of cruiserSpecs) {
    const node = lib.place(c.type, {
      position: [c.x, 0, c.z],
      rotationY: c.rotY,
      castShadow: true,
      tintMaterial: c.tint ? 'paint' : null,
      tintColor: c.tint || null,
      label: `cruiser_${c.type}_${c.z}`,
    });
    if (node) {
      // Unfreeze world matrices for moving vehicles
      node.getChildMeshes().forEach((m) => m.unfreezeWorldMatrix());
      const ao = lib.addContactAO(c.x, c.z, 2.0, 3.6, 0.02, 0.56, c.rotY);
      ao.unfreezeWorldMatrix();
      ambientVehicles.push({ node, ao, ...c });
    }
  }

  // --- 9. Chai Vendor Carts (Thelas), Benches, Bins, Barricades ---
  const carts = [
    { x: -8.9, z: -22.5, rotY: Math.PI * 0.5 + 0.08 },
    { x:  8.9, z:  24.2, rotY: -Math.PI * 0.5 - 0.06 },
    { x: -8.9, z:  29.5, rotY: Math.PI * 0.5 },
  ];
  for (const c of carts) {
    lib.place('vendor_cart', { position: [c.x, WORLD.sidewalkHeight, c.z], rotationY: c.rotY, castShadow: true });
    lib.addContactAO(c.x, c.z, 2.1, 2.7, WORLD.sidewalkHeight + 0.015, 0.56, c.rotY);
  }

  const furniture = [
    { x: -9.8, z: -15.5, rotY: Math.PI * 0.5 },
    { x:  9.8, z:  16.5, rotY: -Math.PI * 0.5 },
    { x: -9.8, z:  35.5, rotY: Math.PI * 0.5 },
    { x:  9.8, z: -38.5, rotY: -Math.PI * 0.5 },
  ];
  for (const f of furniture) {
    lib.place('street_furniture', { position: [f.x, WORLD.sidewalkHeight, f.z], rotationY: f.rotY, castShadow: false });
  }

  // Municipal police barricades near main intersection corners
  lib.place('road_barricade', { position: [-ROAD_EDGE_X + 0.4, 0, -10.4], rotationY: 0.14, castShadow: true });
  lib.place('road_barricade', { position: [ ROAD_EDGE_X - 0.4, 0,  10.4], rotationY: Math.PI + 0.12, castShadow: true });

  // Extra rooftop water tanks & DTH dishes for skyline richness
  lib.place('rooftop_props', { position: [-16.2, 10.25, -26.5], rotationY: 0.4 });
  lib.place('rooftop_props', { position: [ 16.4, 10.25,  15.2], rotationY: -0.7 });

  // --- 10. Subtle Golden Afternoon Floating Dust Motes ---
  const dustSystem = _buildDustParticles(scene);

  // Per-frame lightweight ambient animation update
  const update = (dt, qualityId) => {
    for (const v of ambientVehicles) {
      v.node.position.z += v.dir * v.speed * dt;
      if (v.dir > 0 && v.node.position.z > 98) v.node.position.z = -98;
      if (v.dir < 0 && v.node.position.z < -98) v.node.position.z = 98;
      v.ao.position.z = v.node.position.z;
    }
    const preset = QUALITY_PRESETS[qualityId] || QUALITY_PRESETS.balanced;
    if (dustSystem) {
      if (preset.enableParticles && !dustSystem.isStarted()) dustSystem.start();
      if (!preset.enableParticles && dustSystem.isStarted()) dustSystem.stop();
    }
  };

  return { update, ambientVehicles, dustSystem };
}

function _buildCatenaryWires(scene, leftAnchors, rightAnchors) {
  const B = window.BABYLON;
  const wireMat = new B.StandardMaterial('powerWireMat', scene);
  wireMat.diffuseColor = new B.Color3(0.08, 0.08, 0.09);
  wireMat.specularColor = new B.Color3(0.2, 0.2, 0.2);
  wireMat.freeze();

  const wireMeshes = [];
  const addSagSpan = (a, b, sag, offX, offY) => {
    const pts = [];
    const steps = 8;
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const x = a.x + (b.x - a.x) * t + offX;
      const z = a.z + (b.z - a.z) * t;
      const yBase = a.y + (b.y - a.y) * t + offY;
      const drop = Math.sin(t * Math.PI) * sag;
      pts.push(new B.Vector3(x, yBase - drop, z));
    }
    const tube = B.MeshBuilder.CreateTube(
      `wire_${wireMeshes.length}`,
      { path: pts, radius: 0.022, tessellation: 4 },
      scene
    );
    wireMeshes.push(tube);
  };

  for (const list of [leftAnchors, rightAnchors]) {
    for (let i = 0; i < list.length - 1; i++) {
      const a = list[i];
      const b = list[i + 1];
      if (Math.abs(b.z - a.z) > 36) continue;
      addSagSpan(a, b, 0.72, -0.02, 0.0);
      addSagSpan(a, b, 0.85, 0.08, -0.78);
      addSagSpan(a, b, 0.68, -0.08, -0.78);
    }
  }

  // Dramatic diagonal cross-road electric service drop near the intersection
  if (leftAnchors[3] && rightAnchors[3]) {
    addSagSpan(leftAnchors[3], rightAnchors[3], 1.1, 0, -0.35);
    addSagSpan(leftAnchors[4], rightAnchors[4], 1.0, 0, -0.35);
  }

  const merged = B.Mesh.MergeMeshes(wireMeshes, true, true, undefined, false, true);
  if (merged) {
    merged.name = 'overheadPowerWires';
    merged.material = wireMat;
    merged.isPickable = false;
    merged.receiveShadows = false;
    merged.freezeWorldMatrix();
  }
}

function _buildDustParticles(scene) {
  const B = window.BABYLON;
  const ps = new B.ParticleSystem('goldenDust', 90, scene);
  // Tiny soft procedural dot texture via DynamicTexture (no extra HTTP request)
  const dt = new B.DynamicTexture('dustTex', 32, scene, false);
  const ctx = dt.getContext();
  const g = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
  g.addColorStop(0, 'rgba(255,236,192,0.75)');
  g.addColorStop(1, 'rgba(255,220,160,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 32, 32);
  dt.update();

  ps.particleTexture = dt;
  ps.emitter = new B.Vector3(0, 4.5, 0);
  ps.minEmitBox = new B.Vector3(-14, -3.5, -36);
  ps.maxEmitBox = new B.Vector3(14, 5.5, 36);
  ps.color1 = new B.Color4(1.0, 0.90, 0.68, 0.28);
  ps.color2 = new B.Color4(1.0, 0.82, 0.56, 0.14);
  ps.minSize = 0.06;
  ps.maxSize = 0.16;
  ps.minLifeTime = 4.0;
  ps.maxLifeTime = 8.0;
  ps.emitRate = 14;
  ps.direction1 = new B.Vector3(-0.35, -0.05, 0.18);
  ps.direction2 = new B.Vector3(0.45, 0.18, 0.48);
  ps.minEmitPower = 0.2;
  ps.maxEmitPower = 0.6;
  ps.gravity = new B.Vector3(0, 0, 0);
  ps.blendMode = B.ParticleSystem.BLENDMODE_STANDARD;
  ps.start();
  return ps;
}
