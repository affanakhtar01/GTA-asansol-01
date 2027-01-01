// Smooth Third-Person Camera Rig with mobile-friendly touch orbit/pinch-zoom,
// WASD / Arrow / virtual-joystick explorer movement, and Follow / Street / Aerial modes.

import { WORLD } from '../config.js';

export class CameraController {
  constructor(scene, canvas) {
    this.scene = scene;
    this.canvas = canvas;
    this.BABYLON = window.BABYLON;
    this.mode = 'follow';
    this.keys = {};
    this.joyVec = { x: 0, y: 0 };

    // Ground target anchor (starts on G.T. Road south of the intersection looking North toward the gantry & shops!)
    this.targetPos = new this.BABYLON.Vector3(-0.6, 1.8, -32.0);
    this.desiredPos = this.targetPos.clone();

    this.camera = new this.BABYLON.ArcRotateCamera(
      'thirdPersonCam',
      -Math.PI * 0.5, // looking straight North (+Z) down G.T. Road
      1.38,            // natural heroic third-person elevation
      13.5,
      this.targetPos.clone(),
      scene
    );
    this.camera.fov = 0.88;
    this.camera.minZ = 0.3;
    this.camera.maxZ = 520;
    this.camera.lowerBetaLimit = 0.25;
    this.camera.upperBetaLimit = Math.PI * 0.485; // never clips underground
    this.camera.lowerRadiusLimit = 2.6;
    this.camera.upperRadiusLimit = 72;
    this.camera.inertia = 0.86;
    this.camera.panningSensibility = 0; // keep clean orbit + joystick move
    this.camera.angularSensibilityX = 850;
    this.camera.angularSensibilityY = 850;
    this.camera.wheelPrecision = 24;
    this.camera.pinchPrecision = 40;
    this.camera.attachControl(canvas, true);

    this.goalRadius = this.camera.radius;
    this.goalBeta = this.camera.beta;
    this.transitioning = false;

    this._bindKeyboard();
  }

  _bindKeyboard() {
    window.addEventListener('keydown', (e) => {
      const k = e.key.toLowerCase();
      this.keys[k] = true;
    });
    window.addEventListener('keyup', (e) => {
      const k = e.key.toLowerCase();
      this.keys[k] = false;
    });
  }

  setJoystickVector(x, y) {
    this.joyVec.x = x;
    this.joyVec.y = y;
  }

  setMode(modeId) {
    this.mode = modeId;
    this.transitioning = true;
    if (modeId === 'follow') {
      this.goalRadius = 13.5;
      this.goalBeta = 1.38;
      this.desiredPos.y = 1.8;
    } else if (modeId === 'street') {
      this.goalRadius = 3.2;
      this.goalBeta = 1.48;
      this.desiredPos.y = 1.75;
    } else if (modeId === 'aerial') {
      this.goalRadius = 46.0;
      this.goalBeta = 0.88;
      this.desiredPos.y = 3.0;
    }
  }

  resetView() {
    this.desiredPos.set(-0.6, 1.8, -32.0);
    this.camera.alpha = -Math.PI * 0.5;
    this.setMode('follow');
  }

  update(dt) {
    const B = this.BABYLON;
    // Gather input from keyboard or virtual touch joystick
    let moveX = this.joyVec.x;
    let moveZ = this.joyVec.y;
    if (this.keys['w'] || this.keys['arrowup']) moveZ += 1;
    if (this.keys['s'] || this.keys['arrowdown']) moveZ -= 1;
    if (this.keys['a'] || this.keys['arrowleft']) moveX -= 1;
    if (this.keys['d'] || this.keys['arrowright']) moveX += 1;

    const mag = Math.hypot(moveX, moveZ);
    if (mag > 0.02) {
      if (mag > 1) { moveX /= mag; moveZ /= mag; }
      const speed = (this.keys['shift'] ? 16.0 : 9.0) * (this.mode === 'aerial' ? 1.8 : 1.0);
      // Move relative to current horizontal camera forward/right vectors
      const fwd = this.camera.getForwardRay().direction;
      fwd.y = 0;
      if (fwd.lengthSquared() < 1e-4) fwd.set(0, 0, 1);
      fwd.normalize();
      const right = B.Vector3.Cross(B.Axis.Y, fwd).normalize();

      this.desiredPos.x += (fwd.x * moveZ + right.x * moveX) * speed * dt;
      this.desiredPos.z += (fwd.z * moveZ + right.z * moveX) * speed * dt;

      // Smooth playable corridor bounds (wider near Burnpur cross-road intersection)
      const nearCross = Math.abs(this.desiredPos.z) < 7.5;
      const xLim = nearCross ? 36 : WORLD.bounds.xMax - 2.6;
      this.desiredPos.x = Math.max(-xLim, Math.min(xLim, this.desiredPos.x));
      this.desiredPos.z = Math.max(WORLD.bounds.zMin, Math.min(WORLD.bounds.zMax, this.desiredPos.z));
    }

    // Spring-smooth target tracking
    const damp = 1 - Math.exp(-8.5 * dt);
    this.targetPos.x += (this.desiredPos.x - this.targetPos.x) * damp;
    this.targetPos.y += (this.desiredPos.y - this.targetPos.y) * damp;
    this.targetPos.z += (this.desiredPos.z - this.targetPos.z) * damp;
    this.camera.target.copyFrom(this.targetPos);

    if (this.transitioning) {
      const td = 1 - Math.exp(-5.0 * dt);
      this.camera.radius += (this.goalRadius - this.camera.radius) * td;
      this.camera.beta += (this.goalBeta - this.camera.beta) * td;
      if (Math.abs(this.camera.radius - this.goalRadius) < 0.08 && Math.abs(this.camera.beta - this.goalBeta) < 0.01) {
        this.transitioning = false;
      }
    }
  }
}
