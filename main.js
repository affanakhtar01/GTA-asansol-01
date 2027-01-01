// GTA Asansol — Stage 1 Entry Point
// Boots Babylon.js WebGL2 engine, loads all 18 local PBR GLB assets, assembles G.T. Road,
// and wires responsive HUD controls, mobile virtual joystick, and Asset Manifest drawer.

import { QUALITY_PRESETS, MISSING_EXTERNAL_ASSETS } from './config.js';
import { LightingAndSky } from './systems/lightingAndSky.js';
import { AssetLibrary } from './systems/assetLibrary.js';
import { buildRoadNetwork } from './systems/roadNetwork.js';
import { buildAsansolCity } from './systems/cityBuilder.js';
import { CameraController } from './systems/cameraController.js';

const $ = (id) => document.getElementById(id);

function showError(msg) {
  const loader = $('loaderOverlay');
  if (!loader) return;
  loader.innerHTML = `
    <div class="loader-card error-card">
      <div class="brand-tag">NH-19 • WEST BENGAL</div>
      <h1>GTA ASANSOL</h1>
      <p class="err-msg">${msg}</p>
      <p class="err-hint">Run with internet access (or bundle <code>@babylonjs/core</code> + <code>@babylonjs/loaders</code> locally) to launch the WebGL scene. All 18 generated <code>.glb</code> models and 52 PBR textures are ready inside <code>public/</code>.</p>
    </div>
  `;
}

function detectDefaultQuality() {
  const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || window.innerWidth <= 820;
  return isMobile ? 'mobile' : 'balanced';
}

function initJoystick(onChange) {
  const zone = $('joystickZone');
  const knob = $('joystickKnob');
  if (!zone || !knob) return;
  let activeId = null;
  let origin = { x: 0, y: 0 };
  const maxR = 40;

  const setKnob = (dx, dy) => {
    knob.style.transform = `translate(${dx}px, ${dy}px)`;
    onChange(dx / maxR, -dy / maxR);
  };

  zone.addEventListener('pointerdown', (e) => {
    activeId = e.pointerId;
    zone.setPointerCapture(activeId);
    const rect = zone.getBoundingClientRect();
    origin = { x: rect.left + rect.width * 0.5, y: rect.top + rect.height * 0.5 };
    const dx = Math.max(-maxR, Math.min(maxR, e.clientX - origin.x));
    const dy = Math.max(-maxR, Math.min(maxR, e.clientY - origin.y));
    setKnob(dx, dy);
  });

  zone.addEventListener('pointermove', (e) => {
    if (e.pointerId !== activeId) return;
    let dx = e.clientX - origin.x;
    let dy = e.clientY - origin.y;
    const d = Math.hypot(dx, dy);
    if (d > maxR) { dx = (dx / d) * maxR; dy = (dy / d) * maxR; }
    setKnob(dx, dy);
  });

  const end = (e) => {
    if (e.pointerId !== activeId) return;
    activeId = null;
    setKnob(0, 0);
  };
  zone.addEventListener('pointerup', end);
  zone.addEventListener('pointercancel', end);
}

function populateAssetDrawer(stats) {
  const list = $('localAssetsList');
  const extList = $('externalAssetsList');
  const summary = $('assetSummaryText');

  if (summary) {
    summary.textContent =
      `${stats.templatesLoaded}/${stats.totalTemplates} local PBR .glb templates loaded • ` +
      `${stats.instancesPlaced} placed instances • ~${(stats.totalTrianglesPlaced / 1000).toFixed(0)}k scene tris`;
  }

  if (list) {
    list.innerHTML = stats.assets
      .map(
        (a) => `<li>
          <span class="asset-name">${a.file}</span>
          <span class="asset-meta">${a.triangles} tris • ${(a.bytes / 1024).toFixed(0)} KB</span>
        </li>`
      )
      .join('');
  }

  if (extList) {
    extList.innerHTML = MISSING_EXTERNAL_ASSETS.map(
      (m) => `<li>
        <div class="ext-title">${m.name}</div>
        <div class="ext-slot">Override slot: <code>${m.slot}</code></div>
        <div class="ext-reason">${m.reason}</div>
      </li>`
    ).join('');
  }
}

async function boot() {
  if (!window.BABYLON) {
    showError('Babylon.js library failed to load from <code>cdn.babylonjs.com</code>.');
    return;
  }

  const B = window.BABYLON;
  const canvas = $('renderCanvas');
  const qualityId = detectDefaultQuality();
  const preset = QUALITY_PRESETS[qualityId];

  const engine = new B.Engine(canvas, true, {
    preserveDrawingBuffer: false,
    stencil: false,
    antialias: true,
    powerPreference: 'high-performance',
    adaptToDeviceRatio: true,
  });
  const dpr = Math.min(window.devicePixelRatio || 1, preset.maxDpr);
  engine.setHardwareScalingLevel(1 / dpr);

  const scene = new B.Scene(engine);
  scene.useRightHandedSystem = false;
  scene.blockMaterialDirtyMechanism = false;

  const progressBar = $('loaderFill');
  const progressText = $('loaderStatus');
  const setProgress = (pct, text) => {
    if (progressBar) progressBar.style.width = `${Math.round(pct * 100)}%`;
    if (progressText) progressText.textContent = text;
  };

  setProgress(0.05, 'Initializing golden-hour lighting & sky…');
  const lighting = new LightingAndSky(scene, engine);
  lighting.applyQuality(qualityId);

  setProgress(0.12, 'Building G.T. Road & sidewalks…');
  buildRoadNetwork(scene);

  const lib = new AssetLibrary(scene, lighting);
  await lib.loadAll((p, msg) => setProgress(0.15 + p * 0.72, msg));

  setProgress(0.92, 'Assembling Asansol city blocks, Bengali signage & vehicles…');
  const city = buildAsansolCity(scene, lib, lighting);

  const camCtrl = new CameraController(scene, canvas);
  initJoystick((x, y) => camCtrl.setJoystickVector(x, y));

  // Wire HUD Controls
  let currentQuality = qualityId;
  const setActiveBtn = (groupSelector, activeEl) => {
    document.querySelectorAll(groupSelector).forEach((b) => b.classList.remove('active'));
    activeEl.classList.add('active');
  };

  document.querySelectorAll('[data-cam]').forEach((btn) => {
    btn.addEventListener('click', () => {
      setActiveBtn('[data-cam]', btn);
      camCtrl.setMode(btn.dataset.cam);
    });
  });

  document.querySelectorAll('[data-mood]').forEach((btn) => {
    btn.addEventListener('click', () => {
      setActiveBtn('[data-mood]', btn);
      lighting.applyMood(btn.dataset.mood);
    });
  });

  document.querySelectorAll('[data-quality]').forEach((btn) => {
    if (btn.dataset.quality === qualityId) btn.classList.add('active');
    btn.addEventListener('click', () => {
      setActiveBtn('[data-quality]', btn);
      currentQuality = btn.dataset.quality;
      lighting.applyQuality(currentQuality);
    });
  });

  const resetBtn = $('btnResetCam');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      camCtrl.resetView();
      const followBtn = document.querySelector('[data-cam="follow"]');
      if (followBtn) setActiveBtn('[data-cam]', followBtn);
    });
  }

  const drawer = $('assetsDrawer');
  const toggleBtn = $('btnAssetsToggle');
  const closeBtn = $('btnCloseDrawer');
  if (toggleBtn && drawer) {
    toggleBtn.addEventListener('click', () => drawer.classList.toggle('open'));
  }
  if (closeBtn && drawer) {
    closeBtn.addEventListener('click', () => drawer.classList.remove('open'));
  }

  populateAssetDrawer(lib.getStats());

  // Render loop + throttled FPS readout
  const fpsEl = $('fpsBadge');
  let fpsTimer = 0;
  engine.runRenderLoop(() => {
    const dt = Math.min(0.05, engine.getDeltaTime() / 1000);
    camCtrl.update(dt);
    city.update(dt, currentQuality);
    scene.render();

    fpsTimer += dt;
    if (fpsTimer >= 0.4 && fpsEl) {
      fpsEl.textContent = `${Math.round(engine.getFps())} FPS`;
      fpsTimer = 0;
    }
  });

  window.addEventListener('resize', () => engine.resize());

  // Fade out loading screen once first frame compiles
  setProgress(1.0, 'Ready — Welcome to G.T. Road, Asansol');
  scene.executeWhenReady(() => {
    setTimeout(() => {
      const overlay = $('loaderOverlay');
      if (overlay) overlay.classList.add('hidden');
    }, 280);
  });
}

boot().catch((err) => {
  console.error(err);
  showError(`Unexpected initialization error: ${err.message || err}`);
});
