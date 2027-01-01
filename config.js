// GTA Asansol (Stage 1) — World layout, lighting moods, quality presets & asset manifest

export const WORLD = {
  roadLength: 220,
  carriagewayWidth: 14.0,     // 2 lanes each direction + central median
  medianWidth: 1.5,
  sidewalkWidth: 4.0,
  sidewalkHeight: 0.22,
  crossRoadZ: 0,              // Main Burnpur / Hutton Road intersection
  crossRoadWidth: 11.0,
  crossRoadSpan: 110,
  alleyZPositions: [-52, 52], // Secondary side alleys for realistic city blocks
  alleyWidth: 6.5,
  bounds: { xMin: -13.0, xMax: 13.0, zMin: -96, zMax: 96 },
};

// Derived convenient X coordinates
export const ROAD_EDGE_X = WORLD.carriagewayWidth * 0.5;                 // 7.0 m
export const SIDEWALK_OUTER_X = ROAD_EDGE_X + WORLD.sidewalkWidth;       // 11.0 m
export const BUILDING_LINE_X = SIDEWALK_OUTER_X + 0.1;                   // 11.1 m

export const LIGHTING_MOODS = {
  golden: {
    id: 'golden',
    label: 'Golden Hour',
    skyTexture: 'public/textures/sky_golden.png',
    sunDir: [-0.62, -0.44, -0.65],
    sunColor: [1.0, 0.80, 0.54],
    sunIntensity: 2.35,
    hemiSky: [0.76, 0.85, 1.0],
    hemiGround: [0.46, 0.34, 0.24],
    hemiIntensity: 0.85,
    fogColor: [0.91, 0.76, 0.58],
    fogDensity: 0.0044,
    exposure: 1.06,
    contrast: 1.13,
    envIntensity: 0.88,
    lampsOn: false,
    lampIntensity: 0.0,
    shopEmissiveScale: 0.35,
    vignetteWeight: 0.22,
  },
  afternoon: {
    id: 'afternoon',
    label: 'Afternoon',
    skyTexture: 'public/textures/sky_afternoon.png',
    sunDir: [-0.42, -0.78, -0.46],
    sunColor: [1.0, 0.94, 0.82],
    sunIntensity: 2.45,
    hemiSky: [0.72, 0.86, 1.0],
    hemiGround: [0.48, 0.42, 0.34],
    hemiIntensity: 0.95,
    fogColor: [0.85, 0.86, 0.84],
    fogDensity: 0.0034,
    exposure: 1.00,
    contrast: 1.08,
    envIntensity: 0.92,
    lampsOn: false,
    lampIntensity: 0.0,
    shopEmissiveScale: 0.18,
    vignetteWeight: 0.16,
  },
  dusk: {
    id: 'dusk',
    label: 'Dusk',
    skyTexture: 'public/textures/sky_dusk.png',
    sunDir: [-0.78, -0.18, -0.58],
    sunColor: [1.0, 0.52, 0.28],
    sunIntensity: 1.35,
    hemiSky: [0.34, 0.36, 0.58],
    hemiGround: [0.22, 0.15, 0.14],
    hemiIntensity: 0.72,
    fogColor: [0.40, 0.31, 0.36],
    fogDensity: 0.0056,
    exposure: 1.18,
    contrast: 1.16,
    envIntensity: 0.65,
    lampsOn: true,
    lampIntensity: 14.0,
    shopEmissiveScale: 1.45,
    vignetteWeight: 0.30,
  },
};

export const QUALITY_PRESETS = {
  mobile: {
    id: 'mobile',
    label: 'Mobile 30',
    maxDpr: 1.15,
    shadowMapSize: 1024,
    shadowMode: 'poisson',
    envSize: 128,
    enableParticles: false,
    maxLampLights: 2,
    lodFactor: 0.75,
  },
  balanced: {
    id: 'balanced',
    label: 'Balanced',
    maxDpr: 1.5,
    shadowMapSize: 1536,
    shadowMode: 'pcf',
    envSize: 256,
    enableParticles: true,
    maxLampLights: 4,
    lodFactor: 1.0,
  },
  high: {
    id: 'high',
    label: 'High',
    maxDpr: 2.0,
    shadowMapSize: 2048,
    shadowMode: 'pcf',
    envSize: 512,
    enableParticles: true,
    maxLampLights: 6,
    lodFactor: 1.35,
  },
};

// Local binary GLB assets built by scripts/build_assets.py (all PBR-textured, UV-mapped, multi-material)
export const LOCAL_GLB_ASSETS = [
  'shophouse_3f_heritage',
  'commercial_4f_modern',
  'corner_bazaar_2f',
  'midrise_apartment_5f',
  'auto_rickshaw',
  'toto_erickshaw',
  'indian_sedan',
  'indian_hatchback',
  'commuter_bike',
  'neem_tree',
  'ashoka_tree',
  'streetlight_pole',
  'electric_pole',
  'vendor_cart',
  'traffic_signal',
  'street_furniture',
  'road_barricade',
  'rooftop_props',
];

// Clearly documented external CC0 assets NOT downloadable inside the offline build sandbox.
// Drop any matching .glb into public/models/external/ to auto-override cleanly!
export const MISSING_EXTERNAL_ASSETS = [
  {
    name: 'Photoscanned Indian Vehicles (Ambassador / Maruti / Tata Bus)',
    slot: 'public/models/external/hero_sedan.glb',
    reason: 'Outbound network disabled in build sandbox; local sculpted GLB vehicles active.',
  },
  {
    name: 'Rigged Animated Indian Pedestrians (Mixamo / Quaternius CC0)',
    slot: 'public/models/external/pedestrian_walk.glb',
    reason: 'No external download available offline; omitted rather than using primitive capsule figures.',
  },
  {
    name: 'Poly Haven 4K Scanned HDRI Environment (.env / .hdr)',
    slot: 'public/textures/sky_golden.hdr',
    reason: 'Replaced with procedural golden-hour equirectangular sky & IBL panorama.',
  },
  {
    name: 'Photoscanned Hero Banyan / Peepal Tree (Poly Haven)',
    slot: 'public/models/external/hero_banyan.glb',
    reason: 'Replaced with multi-branch tubular GLB Neem & Ashoka trees using alpha-cutout leaf cards.',
  },
];

export const SHOP_SIGN_TEXTURES = [
  'public/textures/sign_mistanna.png',
  'public/textures/sign_medical.png',
  'public/textures/sign_hardware.png',
  'public/textures/sign_bastralaya.png',
  'public/textures/sign_electronics.png',
  'public/textures/sign_tea.png',
  'public/textures/sign_jewellers.png',
  'public/textures/sign_books.png',
  'public/textures/sign_motors.png',
  'public/textures/sign_hotel.png',
  'public/textures/sign_bakery.png',
  'public/textures/sign_bank.png',
];

export const PLASTER_VARIANTS = [
  'public/textures/plaster_cream.png',
  'public/textures/plaster_ochre.png',
  'public/textures/plaster_terracotta.png',
  'public/textures/plaster_sage.png',
  'public/textures/plaster_powder_blue.png',
  'public/textures/plaster_warm_pink.png',
  'public/textures/plaster_mustard.png',
  'public/textures/plaster_concrete.png',
];
