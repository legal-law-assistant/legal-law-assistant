// ============================================================================
// LEGAL AI WORLD (UI_02) — 3D Animated Storytelling Video Theatre (Three.js)
// Builds chapter-specific 3D character stories (matching the main 3D campus
// aesthetic) for Video 01 -> Video 05 with named 3D characters, animated props,
// cinematic camera pans, synced Vietnamese subtitles, and Play/Pause/Seek.
// ============================================================================

import * as THREE from 'three';

export class StoryVideo3DPlayer {
  constructor(container, videoData, callbacks = {}) {
    this.container = container;
    this.videoData = videoData;
    this.callbacks = callbacks;

    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.clock = new THREE.Clock();
    this.rafId = null;
    this.disposed = false;

    this.playing = false;
    this.progress = 0; // 0..100
    this.durationSec = 28; // smooth 7s per scene (4 scenes = 28s)
    this.activeSceneIdx = 0;

    // Animated actors & props
    this.heroChar = null;
    this.aiBot = null;
    this.props = [];
    this.particles = null;
    this.accentLight = null;
    this.cameraPosTarget = new THREE.Vector3(8, 4.8, 9.5);

    this._onResize = this._onResize.bind(this);
    this._tick = this._tick.bind(this);
  }

  init() {
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 450;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x050e24);
    this.scene.fog = new THREE.FogExp2(0x050e24, 0.025);

    this.camera = new THREE.PerspectiveCamera(42, w / h, 0.2, 120);
    const firstCam = this.videoData.scenes?.[0]?.camera || [8, 4.8, 9.5];
    this.camera.position.set(...firstCam);
    this.cameraPosTarget.set(...firstCam);
    this.camera.lookAt(0, 1.8, 0);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.18;

    this.container.innerHTML = '';
    this.container.appendChild(this.renderer.domElement);

    this._setupLights();
    this._buildStageAndStory(this.videoData.storyTheme || 'intro_story');

    window.addEventListener('resize', this._onResize);
    this.clock.start();
    this._tick();
  }

  _setupLights() {
    const hemi = new THREE.HemisphereLight(0xdbeafe, 0x09162e, 1.1);
    this.scene.add(hemi);

    const key = new THREE.DirectionalLight(0xfff7e6, 1.65);
    key.position.set(10, 16, 10);
    key.castShadow = true;
    this.scene.add(key);

    const rim = new THREE.DirectionalLight(0x22d3ee, 0.85);
    rim.position.set(-12, 8, -8);
    this.scene.add(rim);

    this.accentLight = new THREE.PointLight(0x38bdf8, 2.2, 22);
    this.accentLight.position.set(0, 4.5, 2);
    this.scene.add(this.accentLight);
  }

  _makeHumanCharacter(shirtColor, pantsColor, hairColor = 0x1e293b, hasHardHat = false) {
    const g = new THREE.Group();
    const skinMat = new THREE.MeshStandardMaterial({ color: 0xf6c7a1, roughness: 0.55 });
    const shirtMat = new THREE.MeshStandardMaterial({ color: shirtColor, roughness: 0.45 });
    const pantsMat = new THREE.MeshStandardMaterial({ color: pantsColor, roughness: 0.6 });
    const hairMat = new THREE.MeshStandardMaterial({ color: hairColor, roughness: 0.7 });

    // Legs
    [-0.2, 0.2].forEach((lx) => {
      const leg = new THREE.Mesh(new THREE.CapsuleGeometry(0.13, 0.72, 6, 10), pantsMat);
      leg.position.set(lx, 0.48, 0);
      leg.castShadow = true;
      g.add(leg);
    });

    // Torso
    const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.3, 0.95, 14), shirtMat);
    torso.position.y = 1.38;
    torso.castShadow = true;
    g.add(torso);

    // Arms
    const leftArm = new THREE.Group();
    leftArm.position.set(-0.46, 1.72, 0);
    const lMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.1, 0.58, 6, 10), shirtMat);
    lMesh.position.y = -0.32;
    leftArm.add(lMesh);
    g.add(leftArm);

    const rightArm = new THREE.Group();
    rightArm.position.set(0.46, 1.72, 0);
    const rMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.1, 0.58, 6, 10), shirtMat);
    rMesh.position.y = -0.32;
    rightArm.add(rMesh);
    g.add(rightArm);

    // Head
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.32, 18, 16), skinMat);
    head.position.y = 2.22;
    head.castShadow = true;
    g.add(head);

    // Hair cap or Hard Hat
    const cap = new THREE.Mesh(
      new THREE.SphereGeometry(0.335, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.55),
      hasHardHat ? new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.28, metalness: 0.25 }) : hairMat
    );
    cap.position.y = 2.26;
    g.add(cap);

    // Eyes
    [-0.1, 0.1].forEach((ex) => {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 8), new THREE.MeshBasicMaterial({ color: 0x0f172a }));
      eye.position.set(ex, 2.24, 0.29);
      g.add(eye);
    });

    g.userData = { leftArm, rightArm, head };
    return g;
  }

  _makeAIBot() {
    const g = new THREE.Group();
    const whiteMat = new THREE.MeshStandardMaterial({ color: 0xeef5ff, roughness: 0.3, metalness: 0.15 });
    const navyMat = new THREE.MeshStandardMaterial({ color: 0x0f2544, roughness: 0.35, metalness: 0.4 });
    const cyanMat = new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x06b6d4, emissiveIntensity: 1.4 });
    const goldMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.25, metalness: 0.85 });

    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.48, 0.045, 8, 24), cyanMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = 0.2;
    g.add(ring);

    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.2, 1.05, 16), whiteMat);
    body.position.y = 1.05;
    body.castShadow = true;
    g.add(body);

    const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.14, 0), cyanMat);
    core.position.set(0, 1.25, 0.36);
    g.add(core);

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.34, 18, 16), whiteMat);
    head.position.y = 1.95;
    g.add(head);

    const visor = new THREE.Mesh(
      new THREE.SphereGeometry(0.31, 14, 10, -Math.PI / 3, (Math.PI * 2) / 3, Math.PI / 3, Math.PI / 3),
      navyMat
    );
    visor.position.set(0, 1.95, 0.06);
    g.add(visor);

    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.3, 0.03, 8, 24), goldMat);
    halo.rotation.x = Math.PI / 2;
    halo.position.y = 2.42;
    g.add(halo);

    g.userData = { ring, halo };
    return g;
  }

  _buildStageAndStory(theme) {
    // Circular Galaxy Storytelling Stage
    const stage = new THREE.Mesh(
      new THREE.CylinderGeometry(6.4, 6.9, 0.5, 36),
      new THREE.MeshStandardMaterial({ color: 0x0f2544, roughness: 0.45, metalness: 0.3 })
    );
    stage.position.y = -0.25;
    stage.receiveShadow = true;
    this.scene.add(stage);

    const rim = new THREE.Mesh(
      new THREE.TorusGeometry(6.45, 0.09, 10, 64),
      new THREE.MeshBasicMaterial({ color: 0x22d3ee })
    );
    rim.rotation.x = Math.PI / 2;
    rim.position.y = 0.03;
    this.scene.add(rim);

    // Starfield particles
    const pCount = 140;
    const pos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 32;
      pos[i * 3 + 1] = 1 + Math.random() * 14;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 32;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    this.particles = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({ color: 0x7dd3fc, size: 0.16, transparent: true, opacity: 0.8 })
    );
    this.scene.add(this.particles);

    // Actors per chapter story
    const cyanMat = new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x06b6d4, emissiveIntensity: 0.9, wireframe: true });
    const goldMat = new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.25, metalness: 0.85 });
    const paperMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.5 });

    if (theme === 'rag_story') {
      // Anh Nam holding Red Book (Sổ đỏ) + Giant Qdrant Cube + Orbiting Chunks
      this.heroChar = this._makeHumanCharacter(0x0284c7, 0x1e293b);
      this.heroChar.position.set(-2.6, 0, 1.4);
      this.heroChar.rotation.y = 0.65;
      const redBook = new THREE.Mesh(
        new THREE.BoxGeometry(0.55, 0.72, 0.07),
        new THREE.MeshStandardMaterial({ color: 0xb91c1c, roughness: 0.4 })
      );
      redBook.position.set(0.48, 1.25, 0.4);
      this.heroChar.add(redBook);
      this.scene.add(this.heroChar);

      this.aiBot = this._makeAIBot();
      this.aiBot.position.set(2.6, 0, 1.2);
      this.aiBot.rotation.y = -0.6;
      this.scene.add(this.aiBot);

      const qCube = new THREE.Mesh(new THREE.BoxGeometry(2.1, 2.1, 2.1), cyanMat);
      qCube.position.set(0, 2.3, -1.2);
      this.scene.add(qCube);
      this.props.push({ mesh: qCube, kind: 'spin' });

      for (let i = 0; i < 6; i++) {
        const ang = (i / 6) * Math.PI * 2;
        const chunk = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.72, 0.06), paperMat);
        chunk.position.set(Math.cos(ang) * 2.5, 2.4, -1.2 + Math.sin(ang) * 1.8);
        this.scene.add(chunk);
        this.props.push({ mesh: chunk, kind: 'orbit', angle: ang, cx: 0, cz: -1.2, r: 2.3 });
      }
    } else if (theme === 'agent_story') {
      // Chị Lan + LangGraph Neural Core + 4 Colored Branch Satellites
      this.heroChar = this._makeHumanCharacter(0xec4899, 0x1e293b, 0x3b2314);
      this.heroChar.position.set(-2.8, 0, 1.5);
      this.heroChar.rotation.y = 0.7;
      this.scene.add(this.heroChar);

      this.aiBot = this._makeAIBot();
      this.aiBot.position.set(2.8, 0, 1.3);
      this.aiBot.rotation.y = -0.7;
      this.scene.add(this.aiBot);

      const core = new THREE.Mesh(
        new THREE.IcosahedronGeometry(0.95, 1),
        new THREE.MeshStandardMaterial({ color: 0x3b82f6, emissive: 0x1d4ed8, emissiveIntensity: 1.0 })
      );
      core.position.set(0, 2.5, -0.8);
      this.scene.add(core);
      this.props.push({ mesh: core, kind: 'spin' });

      const branchColors = [0x38bdf8, 0x22d3ee, 0x34d399, 0xfbbf24];
      branchColors.forEach((col, idx) => {
        const ang = (idx / 4) * Math.PI * 2;
        const node = new THREE.Mesh(
          new THREE.OctahedronGeometry(0.42, 0),
          new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 0.75 })
        );
        node.position.set(Math.cos(ang) * 2.4, 2.9, -0.8 + Math.sin(ang) * 2.0);
        this.scene.add(node);
        this.props.push({ mesh: node, kind: 'orbit', angle: ang, cx: 0, cz: -0.8, r: 2.3 });
      });
    } else if (theme === 'validator_story') {
      // Kỹ sư An + Giant Golden Validator Shield + Dual Comparison Tablets + Laser Scanner
      this.heroChar = this._makeHumanCharacter(0x0f766e, 0x0f172a, 0x1e293b, true);
      this.heroChar.position.set(-2.7, 0, 1.5);
      this.heroChar.rotation.y = 0.7;
      this.scene.add(this.heroChar);

      this.aiBot = this._makeAIBot();
      this.aiBot.position.set(2.7, 0, 1.5);
      this.aiBot.rotation.y = -0.7;
      this.scene.add(this.aiBot);

      const shield = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 0.75, 0.25, 6), goldMat);
      shield.rotation.x = Math.PI / 2;
      shield.position.set(0, 2.7, -1.0);
      this.scene.add(shield);
      this.props.push({ mesh: shield, kind: 'float', baseY: 2.7 });

      const laser = new THREE.Mesh(
        new THREE.BoxGeometry(2.6, 0.08, 0.22),
        new THREE.MeshBasicMaterial({ color: 0x22d3ee })
      );
      laser.position.set(0, 2.2, -0.4);
      this.scene.add(laser);
      this.props.push({ mesh: laser, kind: 'scan', baseY: 2.2 });
    } else {
      // Intro Story (Minh) & Demo Arena Story (Presenter + 3 Pillars RAG / Agent / Validator)
      this.heroChar = this._makeHumanCharacter(0x1d4ed8, 0x0f172a);
      this.heroChar.position.set(-2.5, 0, 1.5);
      this.heroChar.rotation.y = 0.65;
      this.scene.add(this.heroChar);

      this.aiBot = this._makeAIBot();
      this.aiBot.position.set(2.5, 0, 1.5);
      this.aiBot.rotation.y = -0.65;
      this.scene.add(this.aiBot);

      const pillars = [
        { x: -1.8, col: 0x22d3ee, geom: new THREE.BoxGeometry(0.85, 0.85, 0.85) },
        { x: 0, col: 0x60a5fa, geom: new THREE.IcosahedronGeometry(0.58, 0) },
        { x: 1.8, col: 0xf59e0b, geom: new THREE.OctahedronGeometry(0.58, 0) },
      ];
      pillars.forEach((p, idx) => {
        const ped = new THREE.Mesh(
          new THREE.CylinderGeometry(0.55, 0.65, 1.2, 16),
          new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.45 })
        );
        ped.position.set(p.x, 0.6, -1.4);
        this.scene.add(ped);

        const icon = new THREE.Mesh(
          p.geom,
          new THREE.MeshStandardMaterial({ color: p.col, emissive: p.col, emissiveIntensity: 0.7 })
        );
        icon.position.set(p.x, 2.0, -1.4);
        this.scene.add(icon);
        this.props.push({ mesh: icon, kind: 'float', baseY: 2.0 + idx * 0.1 });
      });
    }
  }

  play() {
    this.playing = true;
    this.clock.getDelta();
  }

  pause() {
    this.playing = false;
  }

  seek(pct) {
    this.progress = Math.max(0, Math.min(100, Number(pct) || 0));
    this._syncSceneIndex();
  }

  jumpToScene(idx) {
    const count = Math.max(1, (this.videoData.scenes || []).length);
    this.progress = Math.min(99.5, (idx / count) * 100 + 1);
    this._syncSceneIndex();
  }

  _syncSceneIndex() {
    const scenes = this.videoData.scenes || [];
    if (!scenes.length) return;
    const idx = Math.min(scenes.length - 1, Math.floor((this.progress / 100) * scenes.length));
    if (idx !== this.activeSceneIdx) {
      this.activeSceneIdx = idx;
      const sc = scenes[idx];
      if (sc.camera) this.cameraPosTarget.set(...sc.camera);
      if (this.accentLight) {
        const moodColors = { problem: 0x38bdf8, warning: 0xef4444, process: 0x22d3ee, solution: 0x60a5fa, success: 0x10b981 };
        this.accentLight.color.setHex(moodColors[sc.mood] || 0x38bdf8);
      }
      if (this.callbacks.onSceneChange) this.callbacks.onSceneChange(idx);
    }
  }

  _onResize() {
    if (!this.renderer || !this.camera || !this.container) return;
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 450;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  }

  _tick() {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(this._tick);

    const dt = Math.min(this.clock.getDelta(), 0.05);
    const t = this.clock.elapsedTime;

    if (this.playing) {
      this.progress += (dt / this.durationSec) * 100;
      if (this.progress >= 100) {
        this.progress = 100;
        this.playing = false;
        if (this.callbacks.onEnded) this.callbacks.onEnded();
      }
      this._syncSceneIndex();
      if (this.callbacks.onProgress) this.callbacks.onProgress(this.progress);
    }

    // Smooth cinematic camera glide
    this.camera.position.lerp(this.cameraPosTarget, dt * 2.2);
    this.camera.position.x += Math.sin(t * 0.45) * 0.008;
    this.camera.lookAt(0, 1.75, -0.3);

    // Animate hero character gestures
    if (this.heroChar?.userData) {
      this.heroChar.userData.rightArm.rotation.x = -0.55 + Math.sin(t * 3.2) * 0.25;
      this.heroChar.userData.leftArm.rotation.x = Math.sin(t * 2.4) * 0.15;
      this.heroChar.userData.head.rotation.y = Math.sin(t * 1.6) * 0.2;
    }

    // Animate AI Bot hover & halo
    if (this.aiBot) {
      this.aiBot.position.y = Math.sin(t * 2.6) * 0.12;
      if (this.aiBot.userData.halo) this.aiBot.userData.halo.rotation.z = t * 1.4;
      if (this.aiBot.userData.ring) this.aiBot.userData.ring.rotation.z = -t * 1.8;
    }

    // Animate story props
    this.props.forEach((p, idx) => {
      if (p.kind === 'spin') {
        p.mesh.rotation.y = t * 0.8;
        p.mesh.rotation.x = Math.sin(t * 0.6) * 0.2;
      } else if (p.kind === 'orbit') {
        const ang = p.angle + t * 0.65;
        p.mesh.position.x = p.cx + Math.cos(ang) * p.r;
        p.mesh.position.z = p.cz + Math.sin(ang) * (p.r * 0.78);
        p.mesh.rotation.y = -ang;
      } else if (p.kind === 'float') {
        p.mesh.position.y = p.baseY + Math.sin(t * 2.2 + idx) * 0.16;
        p.mesh.rotation.y = t * 0.9;
      } else if (p.kind === 'scan') {
        p.mesh.position.y = p.baseY + Math.sin(t * 3.0) * 0.75;
      }
    });

    if (this.particles) this.particles.rotation.y = t * 0.04;

    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.disposed = true;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    window.removeEventListener('resize', this._onResize);
    if (this.renderer) this.renderer.dispose();
  }
}
