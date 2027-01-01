// Golden-hour sky dome, PBR IBL reflections, directional sun shadows,
// atmospheric haze fog, ACES tone mapping & live mood switching.

import { LIGHTING_MOODS, QUALITY_PRESETS } from '../config.js';

export class LightingAndSky {
  constructor(scene, engine) {
    this.scene = scene;
    this.engine = engine;
    this.BABYLON = window.BABYLON;
    this.currentMood = 'golden';
    this.currentQuality = 'balanced';
    this.lampLights = [];
    this.emissiveLampMaterials = [];
    this.shopEmissiveMaterials = [];
    this.shadowCasters = [];

    this._initLights();
    this._initSkyDome();
    this._initAtmosphere();
  }

  _initLights() {
    const B = this.BABYLON;
    const mood = LIGHTING_MOODS[this.currentMood];

    // Primary golden sun light casting crisp long afternoon shadows
    this.sun = new B.DirectionalLight(
      'sunLight',
      new B.Vector3(...mood.sunDir).normalize(),
      this.scene
    );
    this.sun.position = new B.Vector3(48, 36, 52);
    this.sun.diffuse = new B.Color3(...mood.sunColor);
    this.sun.specular = new B.Color3(1.0, 0.88, 0.68);
    this.sun.intensity = mood.sunIntensity;

    // Tightly fitted shadow frustum around G.T. Road hero corridor for crisp mobile shadows
    this.sun.autoCalcShadowZBounds = false;
    this.sun.shadowMinZ = 5;
    this.sun.shadowMaxZ = 165;
    this.sun.orthoLeft = -58;
    this.sun.orthoRight = 58;
    this.sun.orthoTop = 58;
    this.sun.orthoBottom = -58;

    // Cool sky / warm dusty ground ambient bounce fill
    this.hemi = new B.HemisphericLight('hemiLight', new B.Vector3(0, 1, 0), this.scene);
    this.hemi.diffuse = new B.Color3(...mood.hemiSky);
    this.hemi.groundColor = new B.Color3(...mood.hemiGround);
    this.hemi.intensity = mood.hemiIntensity;

    this._rebuildShadowGenerator(QUALITY_PRESETS[this.currentQuality]);
  }

  _rebuildShadowGenerator(preset) {
    const B = this.BABYLON;
    if (this.shadowGen) {
      this.shadowGen.dispose();
    }
    this.shadowGen = new B.ShadowGenerator(preset.shadowMapSize, this.sun);
    if (preset.shadowMode === 'pcf') {
      this.shadowGen.usePercentageCloserFiltering = true;
      this.shadowGen.filteringQuality =
        preset.id === 'high'
          ? B.ShadowGenerator.QUALITY_MEDIUM
          : B.ShadowGenerator.QUALITY_LOW;
    } else {
      this.shadowGen.usePoissonSampling = true;
    }
    this.shadowGen.bias = 0.0008;
    this.shadowGen.normalBias = 0.035;
    this.shadowGen.darkness = 0.34;
    this.shadowGen.setDarkness(0.32);

    // Re-register all shadow casters
    for (const mesh of this.shadowCasters) {
      if (mesh && !mesh.isDisposed()) {
        this.shadowGen.addShadowCaster(mesh, false);
      }
    }
  }

  addShadowCaster(mesh) {
    if (!mesh || mesh.isDisposed()) return;
    this.shadowCasters.push(mesh);
    if (this.shadowGen) {
      this.shadowGen.addShadowCaster(mesh, false);
    }
  }

  registerLampLight(pos) {
    const B = this.BABYLON;
    const pl = new B.PointLight(`streetLamp_${this.lampLights.length}`, pos, this.scene);
    pl.diffuse = new B.Color3(1.0, 0.78, 0.44);
    pl.specular = new B.Color3(1.0, 0.85, 0.56);
    pl.range = 19;
    pl.intensity = 0;
    pl.setEnabled(false);
    this.lampLights.push(pl);
  }

  registerLampMaterial(mat) {
    if (mat && !this.emissiveLampMaterials.includes(mat)) {
      this.emissiveLampMaterials.push(mat);
    }
  }

  registerShopMaterial(mat) {
    if (mat && !this.shopEmissiveMaterials.includes(mat)) {
      this.shopEmissiveMaterials.push(mat);
    }
  }

  _initSkyDome() {
    const B = this.BABYLON;
    this.skyDome = B.MeshBuilder.CreateSphere(
      'skyDome',
      { diameter: 420, segments: 24, sideOrientation: B.Mesh.BACKSIDE },
      this.scene
    );
    this.skyDome.infiniteDistance = true;
    this.skyDome.isPickable = false;
    this.skyDome.applyFog = false;

    this.skyMat = new B.StandardMaterial('skyDomeMat', this.scene);
    this.skyMat.backFaceCulling = false;
    this.skyMat.disableLighting = true;
    this.skyMat.specularColor = B.Color3.Black();
    this.skyDome.material = this.skyMat;
  }

  _initAtmosphere() {
    const B = this.BABYLON;
    this.scene.fogMode = B.Scene.FOGMODE_EXP2;
    this.scene.imageProcessingConfiguration.toneMappingEnabled = true;
    this.scene.imageProcessingConfiguration.toneMappingType =
      B.ImageProcessingConfiguration.TONEMAPPING_ACES;
    this.scene.imageProcessingConfiguration.vignetteEnabled = true;
    this.scene.imageProcessingConfiguration.vignetteStretch = 0.5;
    this.scene.imageProcessingConfiguration.vignetteCameraFov = 0.85;
    this.scene.imageProcessingConfiguration.vignetteColor = new B.Color4(0.18, 0.12, 0.08, 0.0);

    this.applyMood(this.currentMood);
  }

  _applySkyAndEnv(mood) {
    const B = this.BABYLON;
    const preset = QUALITY_PRESETS[this.currentQuality];

    if (this.skyTex) this.skyTex.dispose();
    const equirect = new B.Texture(mood.skyTexture, this.scene, true, false);
    this.skyTex = equirect;
    this.skyTex.coordinatesMode = B.Texture.FIXED_EQUIRECTANGULAR_MODE;
    this.skyMat.emissiveTexture = this.skyTex;
    this.skyMat.emissiveColor = new B.Color3(1, 1, 1);

    // Pre-filtered PBR environment reflections from the same golden-hour sky panorama
    if (this.envTex) this.envTex.dispose();
    try {
      this.envTex = new B.EquirectangularCubeTexture(mood.skyTexture, this.scene, preset.envSize);
      this.scene.environmentTexture = this.envTex;
      this.scene.environmentIntensity = mood.envIntensity;
    } catch (err) {
      console.warn('Equirectangular IBL fallback skipped:', err);
    }
  }

  applyMood(moodId) {
    const B = this.BABYLON;
    const mood = LIGHTING_MOODS[moodId] || LIGHTING_MOODS.golden;
    this.currentMood = mood.id;

    const dir = new B.Vector3(...mood.sunDir).normalize();
    this.sun.direction = dir;
    this.sun.position = dir.scale(-82);
    this.sun.diffuse = new B.Color3(...mood.sunColor);
    this.sun.intensity = mood.sunIntensity;

    this.hemi.diffuse = new B.Color3(...mood.hemiSky);
    this.hemi.groundColor = new B.Color3(...mood.hemiGround);
    this.hemi.intensity = mood.hemiIntensity;

    this.scene.fogColor = new B.Color3(...mood.fogColor);
    this.scene.fogDensity = mood.fogDensity;
    this.scene.clearColor = new B.Color4(...mood.fogColor, 1.0);

    const ip = this.scene.imageProcessingConfiguration;
    ip.exposure = mood.exposure;
    ip.contrast = mood.contrast;
    ip.vignetteWeight = mood.vignetteWeight;

    this._applySkyAndEnv(mood);
    this._updatePracticalLights(mood);
  }

  _updatePracticalLights(mood) {
    const B = this.BABYLON;
    const preset = QUALITY_PRESETS[this.currentQuality];
    this.lampLights.forEach((pl, idx) => {
      const active = mood.lampsOn && idx < preset.maxLampLights;
      pl.setEnabled(active);
      pl.intensity = active ? mood.lampIntensity : 0;
    });
    for (const mat of this.emissiveLampMaterials) {
      if (mat.emissiveColor) {
        mat.emissiveColor = mood.lampsOn
          ? new B.Color3(1.0, 0.85, 0.52)
          : new B.Color3(0.32, 0.28, 0.16);
      }
    }
    for (const mat of this.shopEmissiveMaterials) {
      if (mat.emissiveColor) {
        const s = mood.shopEmissiveScale;
        mat.emissiveColor = new B.Color3(0.18 * s, 0.13 * s, 0.06 * s);
      }
    }
  }

  applyQuality(qualityId) {
    const preset = QUALITY_PRESETS[qualityId] || QUALITY_PRESETS.balanced;
    this.currentQuality = preset.id;
    const dpr = Math.min(window.devicePixelRatio || 1, preset.maxDpr);
    this.engine.setHardwareScalingLevel(1 / dpr);
    this._rebuildShadowGenerator(preset);
    this._applySkyAndEnv(LIGHTING_MOODS[this.currentMood]);
    this._updatePracticalLights(LIGHTING_MOODS[this.currentMood]);
  }
}
