// Asset Library: Loads real binary .glb 3D models via Babylon SceneLoader,
// supports optional external CC0 overrides in public/models/external/,
// provides GPU instancing, LOD culling, tint variants, and soft contact AO decals.

import { LOCAL_GLB_ASSETS, QUALITY_PRESETS } from '../config.js';

export class AssetLibrary {
  constructor(scene, lighting) {
    this.scene = scene;
    this.lighting = lighting;
    this.BABYLON = window.BABYLON;
    this.templates = new Map();
    this.loadedMeta = [];
    this.failedAssets = [];
    this.instanceCount = 0;
    this.totalTrianglesPlaced = 0;
    this._initContactAOMaterial();
    this._initVariantTextures();
  }

  _initContactAOMaterial() {
    const B = this.BABYLON;
    this.aoMat = new B.StandardMaterial('contactAOMat', this.scene);
    this.aoTex = new B.Texture('public/textures/contact_ao.png', this.scene, true, false);
    this.aoTex.hasAlpha = true;
    this.aoMat.diffuseTexture = this.aoTex;
    this.aoMat.useAlphaFromDiffuseTexture = true;
    this.aoMat.opacityTexture = this.aoTex;
    this.aoMat.specularColor = B.Color3.Black();
    this.aoMat.emissiveColor = B.Color3.Black();
    this.aoMat.disableLighting = true;
    this.aoMat.zOffset = -2;
    this.aoMat.freeze();
  }

  _initVariantTextures() {
    this.plasterCache = new Map();
  }

  getPlasterTexture(path) {
    if (!this.plasterCache.has(path)) {
      const tex = new this.BABYLON.Texture(path, this.scene, false, false);
      this.plasterCache.set(path, tex);
    }
    return this.plasterCache.get(path);
  }

  async loadAll(onProgress) {
    const B = this.BABYLON;
    // Fetch local build manifest for exact triangle/size reporting
    let manifestMap = new Map();
    try {
      const resp = await fetch('public/models/manifest.json');
      if (resp.ok) {
        const data = await resp.json();
        for (const a of data.assets || []) {
          manifestMap.set(a.file.replace('.glb', ''), a);
        }
      }
    } catch (_) { /* optional metadata */ }

    const total = LOCAL_GLB_ASSETS.length;
    for (let i = 0; i < total; i++) {
      const name = LOCAL_GLB_ASSETS[i];
      if (onProgress) {
        onProgress((i + 1) / total, `Loading ${name}.glb…`);
      }
      try {
        const res = await B.SceneLoader.ImportMeshAsync('', 'public/models/', `${name}.glb`, this.scene);
        const root = res.meshes[0];
        root.name = `tpl_${name}`;
        root.setEnabled(false);

        const subMeshes = [];
        for (const m of res.meshes) {
          if (m !== root && m.getTotalVertices && m.getTotalVertices() > 0) {
            m.receiveShadows = true;
            // Register emissive practical materials with lighting controller
            const mat = m.material;
            if (mat) {
              mat.maxSimultaneousLights = 6;
              if (mat.name && mat.name.includes('lamp_lens')) {
                this.lighting.registerLampMaterial(mat);
              }
              if (mat.name && mat.name.includes('shop_int')) {
                this.lighting.registerShopMaterial(mat);
              }
              if (mat.name && (mat.name.includes('neem_leaf') || mat.name.includes('frond'))) {
                mat.backFaceCulling = false;
                mat.transparencyMode = B.PBRMaterial.PBRMATERIAL_ALPHATEST;
                mat.alphaCutOff = 0.42;
              }
              if (mat.metallic !== undefined && mat.name.includes('paint')) {
                mat.clearCoat.isEnabled = true;
                mat.clearCoat.intensity = 0.42;
                mat.clearCoat.roughness = 0.14;
              }
            }
            subMeshes.push(m);
          }
        }

        const meta = manifestMap.get(name) || {
          file: `${name}.glb`,
          triangles: subMeshes.reduce((s, sm) => s + Math.floor(sm.getTotalIndices() / 3), 0),
          materials: new Set(subMeshes.map((sm) => sm.material?.name)).size,
          bytes: 0,
        };
        this.templates.set(name, { root, subMeshes, meta });
        this.loadedMeta.push({ name, ...meta });
      } catch (err) {
        console.error(`Failed to load GLB asset ${name}:`, err);
        this.failedAssets.push({ name, error: String(err) });
      }
    }
  }

  /**
   * Place a GLB asset instance into the scene.
   * Uses lightweight Babylon GPU instances when no material override is requested,
   * or material-cloned meshes when applying per-building plaster or car-paint tints.
   */
  place(name, opts = {}) {
    const B = this.BABYLON;
    const tpl = this.templates.get(name);
    if (!tpl) return null;

    const {
      position = [0, 0, 0],
      rotationY = 0,
      scale = 1,
      castShadow = false,
      cullDistance = 175,
      tintMaterial = null,
      tintColor = null,
      swapWallTex = null,
      label = `${name}_${this.instanceCount}`,
    } = opts;

    const holder = new B.TransformNode(label, this.scene);
    holder.position.set(position[0], position[1], position[2]);
    holder.rotation.y = rotationY;
    if (Array.isArray(scale)) {
      holder.scaling.set(scale[0], scale[1], scale[2]);
    } else {
      holder.scaling.set(scale, scale, scale);
    }

    const needsCustomMat = Boolean(tintColor || swapWallTex);
    const lodFactor = QUALITY_PRESETS[this.lighting.currentQuality]?.lodFactor || 1.0;

    for (let i = 0; i < tpl.subMeshes.length; i++) {
      const src = tpl.subMeshes[i];
      let mesh;
      if (needsCustomMat && src.material && (
        (tintMaterial && src.material.name.includes(tintMaterial)) ||
        (swapWallTex && src.material.name.startsWith('wall_'))
      )) {
        mesh = src.clone(`${label}_p${i}`, holder, true);
        const clonedMat = src.material.clone(`${label}_mat_${i}`);
        if (tintColor && tintMaterial && src.material.name.includes(tintMaterial)) {
          clonedMat.albedoColor = new B.Color3(...tintColor);
        }
        if (swapWallTex && src.material.name.startsWith('wall_')) {
          clonedMat.albedoTexture = this.getPlasterTexture(swapWallTex);
        }
        mesh.material = clonedMat;
        mesh.material.freeze();
      } else {
        mesh = src.createInstance(`${label}_i${i}`);
        mesh.parent = holder;
      }

      mesh.setEnabled(true);
      mesh.isPickable = false;
      mesh.receiveShadows = true;
      mesh.freezeWorldMatrix();

      if (cullDistance > 0 && !mesh.isAnInstance) {
        mesh.addLODLevel(cullDistance * lodFactor, null);
      }
      if (castShadow) {
        this.lighting.addShadowCaster(mesh);
      }
    }

    this.instanceCount += 1;
    this.totalTrianglesPlaced += tpl.meta.triangles || 0;
    return holder;
  }

  /**
   * Zero-cost soft radial contact ambient occlusion blob under vehicles, carts & trees.
   */
  addContactAO(x, z, width, depth, y = 0.018, alpha = 0.62, rotY = 0) {
    const B = this.BABYLON;
    const plane = B.MeshBuilder.CreateGround(
      `ao_${Math.round(x * 10)}_${Math.round(z * 10)}`,
      { width, height: depth },
      this.scene
    );
    plane.position.set(x, y, z);
    plane.rotation.y = rotY;
    plane.material = this.aoMat;
    plane.visibility = alpha;
    plane.isPickable = false;
    plane.receiveShadows = false;
    plane.freezeWorldMatrix();
    return plane;
  }

  getStats() {
    return {
      templatesLoaded: this.templates.size,
      totalTemplates: LOCAL_GLB_ASSETS.length,
      instancesPlaced: this.instanceCount,
      totalTrianglesPlaced: this.totalTrianglesPlaced,
      failedAssets: this.failedAssets,
      assets: this.loadedMeta,
    };
  }
}
