# GTA Asansol — Stage 1 (3D City Environment Prototype)

A mobile-friendly, graphics-first **Babylon.js** 3D environment prototype inspired by **G.T. Road (NH-19), Asansol, West Bengal**, built for warm golden-hour atmosphere, real PBR materials, HarfBuzz-shaped Bengali + English shopfront signage, and stable 30 FPS performance on mid-range Android devices.

## Features

- **18 Reusable Binary `.glb` Assets (`public/models/`):** Multi-storey heritage and modern Indian commercial buildings, arched Bengal bazaar verandahs, balconies, rolling steel shutters, rooftop Sintex water tanks, AC units, yellow-green Auto-Rickshaws, blue Toto e-rickshaws, compact sedans & hatchbacks, commuter motorbikes, branching Neem & Ashoka trees with alpha-cutout leaf cards, streetlights, utility poles, chai vendor carts (thelas), traffic signals, barricades, and benches.
- **Wide G.T. Road Corridor & Side Streets:** Seamless PBR asphalt with normal + roughness/AO maps, thermoplastic lane markings, zebra crossings, interlocking-paver raised sidewalks, yellow-charcoal hazard curbs, central median divider, NH-19 green overhead highway gantry (`আসানসোল বাজার ১.২ কিমি`), and sagging catenary overhead electric power wires.
- **Authentic HarfBuzz Bengali + English Signage:** 12 ground-floor shopfront flex signboards + hanging chai blade signs + overhead highway gantry rendered with full conjunct shaping.
- **Golden-Hour Lighting & Zero-Heavy-Post-Process Pipeline:** Equirectangular golden sky dome + PBR IBL reflections (`EquirectangularCubeTexture`), ACES tone mapping, exponential atmospheric haze fog, soft directional shadows with tightly fitted frustum, grounded radial contact AO decals, and live mood switching (**Golden Hour**, **Afternoon**, **Dusk** with illuminated streetlamps & shopfronts).
- **Third-Person Camera & Mobile Controls:** Smooth damped `ArcRotateCamera` with touch drag orbit, pinch-to-zoom, wheel zoom, **WASD / Arrow keys**, on-screen **virtual joystick**, and **Follow / Street / Aerial** camera modes.
- **Mobile Optimization:** GPU instancing (`createInstance`), distance LOD culling, frozen static world matrices & materials, single-draw merged curbs/wires/markings, and quality presets (**Mobile 30**, **Balanced**, **High**).

## Run Locally

Zero npm install required to run (uses official Babylon.js CDN + included local `.glb` & `.png` assets):

```bash
cd gta-asansol
npm start
# Open http://localhost:8080
```

> **Note:** An active internet connection is required in the browser to load Babylon.js from `cdn.babylonjs.com`. All 18 `.glb` 3D models and 52 PBR textures are served locally from `public/`.

## Rebuild or Validate Assets

```bash
npm run build:textures   # Regenerate 52 PBR textures, skies & Bengali signs
npm run build:models     # Recompile 18 binary .glb models with embedded textures
npm run validate:models  # Validate glTF invariants & render scripts/asset_preview_sheet.png
```

## Asset Transparency

See [ASSET_MANIFEST.md](ASSET_MANIFEST.md) (and the in-app **Assets** drawer) for the full triangle/size breakdown and explicitly listed external CC0 assets that could not be fetched in the offline build environment.
