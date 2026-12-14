// ============================================================================
// LEGAL AI WORLD (UI_03) — Persistent-Cast 3D Story Theatre (Three.js)
// "MỘT HÀNH TRÌNH – 11 CÂU CHUYỆN PHÁP LUẬT"
// Keeps EVERY character's exact appearance, hair, outfit & proportions
// 100% consistent across all 11 legal scenes + finale; swaps ONLY the 3D
// scenery props, character placements/actions, and cinematic camera!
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
    this.activeSceneIdx = 0;
    this.waitForSpeech = true;
    this.sceneElapsed = 0;

    // Dynamic per-scene reading duration based on actual Vietnamese word count (never cuts off!)
    this.sceneDurations = (videoData.scenes || []).map((sc) => {
      const words = String(sc.caption || '').trim().split(/\s+/).filter(Boolean).length;
      return Math.max(14, Math.ceil(words / 2.4));
    });
    if (!this.sceneDurations.length) this.sceneDurations = [16];

    this.dynamicGroup = null;
    this.activeActors = [];
    this.animatedProps = [];
    this.particles = null;
    this.accentLight = null;
    this.cameraPosTarget = new THREE.Vector3(8, 4.6, 9.2);

    this._onResize = this._onResize.bind(this);
    this._tick = this._tick.bind(this);
  }

  init(initialSceneIdx = 0) {
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 450;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x080b1e);
    this.scene.fog = new THREE.FogExp2(0x080b1e, 0.024);

    this.camera = new THREE.PerspectiveCamera(42, w / h, 0.2, 120);
    const sc0 = this.videoData.scenes?.[initialSceneIdx] || this.videoData.scenes?.[0];
    const firstCam = sc0?.camera || [8, 4.6, 9.2];
    this.camera.position.set(...firstCam);
    this.cameraPosTarget.set(...firstCam);
    this.camera.lookAt(0, 1.75, 0);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.18;

    this.container.innerHTML = '';
    this.container.appendChild(this.renderer.domElement);

    this._setupLights();
    this._buildStaticStage();

    this.dynamicGroup = new THREE.Group();
    this.scene.add(this.dynamicGroup);

    this.activeSceneIdx = initialSceneIdx;
    const count = Math.max(1, (this.videoData.scenes || []).length);
    this.progress = (initialSceneIdx / count) * 100;
    this._mountStoryScene(initialSceneIdx);

    window.addEventListener('resize', this._onResize);
    this.clock.start();
    this._tick();
  }

  _setupLights() {
    this.scene.add(new THREE.HemisphereLight(0xd8b4fe, 0x080b1e, 1.15));
    const key = new THREE.DirectionalLight(0xfff5e4, 1.6);
    key.position.set(10, 16, 10);
    key.castShadow = true;
    this.scene.add(key);

    const rim = new THREE.DirectionalLight(0x35d9f2, 0.95);
    rim.position.set(-12, 8, -8);
    this.scene.add(rim);

    const violetFill = new THREE.PointLight(0x8b5cf6, 1.8, 26);
    violetFill.position.set(-6, 5.5, 5);
    this.scene.add(violetFill);

    this.accentLight = new THREE.PointLight(0x35d9f2, 2.0, 24);
    this.accentLight.position.set(0, 5.2, 2.5);
    this.scene.add(this.accentLight);
  }

  _buildStaticStage() {
    const stage = new THREE.Mesh(
      new THREE.CylinderGeometry(6.8, 7.3, 0.5, 40),
      new THREE.MeshStandardMaterial({ color: 0x21123f, roughness: 0.42, metalness: 0.35 })
    );
    stage.position.y = -0.25;
    stage.receiveShadow = true;
    this.scene.add(stage);

    const innerDisk = new THREE.Mesh(
      new THREE.CylinderGeometry(6.1, 6.2, 0.08, 40),
      new THREE.MeshStandardMaterial({ color: 0x140d30, roughness: 0.48, metalness: 0.25 })
    );
    innerDisk.position.y = 0.02;
    innerDisk.receiveShadow = true;
    this.scene.add(innerDisk);

    const rim = new THREE.Mesh(
      new THREE.TorusGeometry(6.82, 0.09, 10, 64),
      new THREE.MeshBasicMaterial({ color: 0x8b5cf6 })
    );
    rim.rotation.x = Math.PI / 2;
    rim.position.y = 0.03;
    this.scene.add(rim);

    const innerRim = new THREE.Mesh(
      new THREE.TorusGeometry(6.12, 0.045, 8, 64),
      new THREE.MeshBasicMaterial({ color: 0x35d9f2 })
    );
    innerRim.rotation.x = Math.PI / 2;
    innerRim.position.y = 0.07;
    this.scene.add(innerRim);

    const pCount = 180;
    const pos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 34;
      pos[i * 3 + 1] = 1 + Math.random() * 14;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 34;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    this.particles = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({ color: 0xc4b5fd, size: 0.16, transparent: true, opacity: 0.82 })
    );
    this.scene.add(this.particles);
  }

  // Persistent 3D Character Builder: ALWAYS builds the exact same look/outfit per character ID!
  _buildPersistentCharacter(charId) {
    const cast = window.LegalWorldData.STORY_CAST || {};
    const spec = cast[charId] || cast.minh;
    const g = new THREE.Group();

    const skinMat = new THREE.MeshStandardMaterial({ color: 0xf4c29f, roughness: 0.52 });
    const shirtMat = new THREE.MeshStandardMaterial({ color: spec.shirt, roughness: 0.42 });
    const pantsMat = new THREE.MeshStandardMaterial({ color: spec.pants, roughness: 0.58 });
    const hairMat = new THREE.MeshStandardMaterial({ color: spec.hair, roughness: 0.65 });
    const accentMat = new THREE.MeshStandardMaterial({ color: spec.accent, roughness: 0.3, metalness: 0.45 });

    const isFemale = ['linh', 'ba_hoa', 'chi_huong'].includes(charId);
    const heightScale = charId === 'linh' ? 0.94 : charId === 'ba_hoa' ? 0.96 : 1.0;
    g.scale.setScalar(heightScale);

    // Legs / Shoes
    [-0.18, 0.18].forEach((lx) => {
      const leg = new THREE.Mesh(new THREE.CapsuleGeometry(0.115, 0.7, 6, 10), pantsMat);
      leg.position.set(lx, 0.46, 0);
      leg.castShadow = true;
      g.add(leg);
    });

    // Torso / Dress silhouette (consistent per character!)
    const torso = new THREE.Mesh(
      isFemale
        ? new THREE.CylinderGeometry(0.27, 0.38, 0.98, 16)
        : new THREE.CylinderGeometry(0.35, 0.29, 0.96, 16),
      shirtMat
    );
    torso.position.y = 1.38;
    torso.castShadow = true;
    g.add(torso);

    // Signature Outfit Accessory (Collar/Scarf/Tie so user recognizes each character instantly!)
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.045, 8, 20), accentMat);
    collar.rotation.x = Math.PI / 2;
    collar.position.y = 1.84;
    g.add(collar);

    // Chị Hương (Luật sư) carries a signature legal briefcase
    if (charId === 'chi_huong') {
      const brief = new THREE.Mesh(
        new THREE.BoxGeometry(0.46, 0.32, 0.12),
        new THREE.MeshStandardMaterial({ color: 0x7c4a26, roughness: 0.45 })
      );
      brief.position.set(-0.56, 1.02, 0.15);
      g.add(brief);
    }

    // Arms
    const leftArm = new THREE.Group();
    leftArm.position.set(-0.44, 1.72, 0);
    const lMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.56, 6, 10), shirtMat);
    lMesh.position.y = -0.3;
    leftArm.add(lMesh);
    g.add(leftArm);

    const rightArm = new THREE.Group();
    rightArm.position.set(0.44, 1.72, 0);
    const rMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.56, 6, 10), shirtMat);
    rMesh.position.y = -0.3;
    rightArm.add(rMesh);
    g.add(rightArm);

    // Head
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.31, 18, 16), skinMat);
    head.position.y = 2.22;
    head.castShadow = true;
    g.add(head);

    // Signature Hairstyle per character
    const hairCap = new THREE.Mesh(
      new THREE.SphereGeometry(0.325, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.58),
      hairMat
    );
    hairCap.position.y = 2.26;
    g.add(hairCap);

    if (charId === 'ba_hoa') {
      // Elegant bun for Bà Hoa
      const bun = new THREE.Mesh(new THREE.SphereGeometry(0.14, 12, 12), hairMat);
      bun.position.set(0, 2.34, -0.32);
      g.add(bun);
    } else if (isFemale) {
      // Shoulder-length back hair for Linh, Chị Hương, Hân
      const backHair = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.52, 0.18), hairMat);
      backHair.position.set(0, 2.02, -0.22);
      g.add(backHair);
    }

    // Eyes
    [-0.095, 0.095].forEach((ex) => {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.028, 8, 8), new THREE.MeshBasicMaterial({ color: 0x0f172a }));
      eye.position.set(ex, 2.24, 0.285);
      g.add(eye);
    });

    // Subtle Character Nameplate Pedestal Ring under feet
    const footRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.42, 0.028, 6, 24),
      new THREE.MeshBasicMaterial({ color: spec.accent })
    );
    footRing.rotation.x = Math.PI / 2;
    footRing.position.y = 0.07;
    g.add(footRing);

    g.userData = { charId, leftArm, rightArm, head };
    return g;
  }

  // Domain-specific 3D Set & Props matching the 11 Legal Scenes!
  _buildSceneProps(theme) {
    const group = new THREE.Group();
    const paper = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.45 });
    const parchment = new THREE.MeshStandardMaterial({ color: 0xfef3c7, roughness: 0.52 });
    const wood = new THREE.MeshStandardMaterial({ color: 0x7c4a26, roughness: 0.5 });
    const redSeal = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.35 });
    const gold = new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.25, metalness: 0.82 });
    const navy = new THREE.MeshStandardMaterial({ color: 0x0f2544, roughness: 0.4, metalness: 0.3 });
    const cyan = new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x0891b2, emissiveIntensity: 0.65 });
    const tile = new THREE.MeshStandardMaterial({ color: 0xc2410c, roughness: 0.5 });

    if (theme === 'house_land') {
      // Old family house + Red Book (Sổ đỏ)
      const walls = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.9, 2.1), paper);
      walls.position.set(0, 0.95, -2.0);
      walls.castShadow = true;
      const roof = new THREE.Mesh(new THREE.ConeGeometry(2.1, 1.25, 4), tile);
      roof.position.set(0, 2.52, -2.0);
      roof.rotation.y = Math.PI / 4;
      const door = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.1, 0.08), wood);
      door.position.set(0, 0.55, -0.94);
      const redBook = new THREE.Mesh(new THREE.BoxGeometry(0.95, 1.3, 0.1), redSeal);
      redBook.position.set(0, 1.35, 0.4);
      redBook.rotation.y = 0.25;
      group.add(walls, roof, door, redBook);
      this.animatedProps.push({ mesh: redBook, kind: 'float', baseY: 1.35 });
    } else if (theme === 'inheritance') {
      // Grandpa's Will Scroll + Golden Heritage Chest
      const table = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.85, 1.3), wood);
      table.position.set(0, 0.42, -0.6);
      const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 1.4, 16), parchment);
      roll.rotation.z = Math.PI / 2;
      roll.position.set(-0.45, 1.15, -0.5);
      const wax = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.08, 14), redSeal);
      wax.position.set(-0.45, 1.39, -0.5);
      const chest = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.65, 0.65), wood);
      chest.position.set(0.65, 1.18, -0.6);
      const clasp = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.22, 0.08), gold);
      clasp.position.set(0.65, 1.25, -0.27);
      group.add(table, roll, wax, chest, clasp);
      this.animatedProps.push({ mesh: roll, kind: 'float', baseY: 1.25 });
    } else if (theme === 'family') {
      // Warm Golden Family Arch
      const arch = new THREE.Mesh(new THREE.TorusGeometry(2.6, 0.12, 10, 48, Math.PI), gold);
      arch.position.set(0, 0.6, -1.6);
      const heart = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.45, 0),
        new THREE.MeshStandardMaterial({ color: 0xf472b6, emissive: 0xec4899, emissiveIntensity: 0.7 })
      );
      heart.position.set(0, 3.3, -1.6);
      group.add(arch, heart);
      this.animatedProps.push({ mesh: heart, kind: 'float', baseY: 3.3 });
    } else if (theme === 'worker') {
      // Tech Company Office Desk + Labor Contract + Laptop
      const desk = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.9, 1.3), navy);
      desk.position.set(0, 0.45, -0.8);
      const laptop = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.6, 0.06), cyan);
      laptop.position.set(-0.6, 1.22, -0.9);
      laptop.rotation.x = -0.2;
      const contract = new THREE.Mesh(new THREE.BoxGeometry(0.85, 1.1, 0.06), paper);
      contract.position.set(0.65, 1.45, -0.6);
      group.add(desk, laptop, contract);
      this.animatedProps.push({ mesh: contract, kind: 'float', baseY: 1.45 });
    } else if (theme === 'traffic_light') {
      // Intersection Road Crosswalk + Tall Realistic Red Traffic Light
      for (let s = -2; s <= 2; s++) {
        const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.04, 2.2), paper);
        stripe.position.set(s * 1.05, 0.08, 0.6);
        group.add(stripe);
      }
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.15, 3.2, 12), new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7 }));
      pole.position.set(0, 1.6, -1.5);
      const box = new THREE.Mesh(new THREE.BoxGeometry(0.75, 1.85, 0.55), new THREE.MeshStandardMaterial({ color: 0x111827 }));
      box.position.set(0, 3.1, -1.5);
      const redLight = new THREE.Mesh(
        new THREE.SphereGeometry(0.22, 16, 16),
        new THREE.MeshStandardMaterial({ color: 0xef4444, emissive: 0xef4444, emissiveIntensity: 2.2 })
      );
      redLight.position.set(0, 3.65, -1.2);
      const yelLight = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 12), new THREE.MeshStandardMaterial({ color: 0x713f12 }));
      yelLight.position.set(0, 3.1, -1.2);
      const grnLight = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 12), new THREE.MeshStandardMaterial({ color: 0x14532d }));
      grnLight.position.set(0, 2.55, -1.2);
      group.add(pole, box, redLight, yelLight, grnLight);
      this.animatedProps.push({ mesh: redLight, kind: 'pulse' });
    } else if (theme === 'contract_pen') {
      // Giant Signed Contract Document + Pen
      const doc = new THREE.Mesh(new THREE.BoxGeometry(1.5, 2.0, 0.1), paper);
      doc.position.set(0, 1.85, -1.5);
      const stamp = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.12, 16), redSeal);
      stamp.rotation.x = Math.PI / 2;
      stamp.position.set(0.35, 1.25, -1.43);
      const pen = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 1.5, 10), gold);
      pen.position.set(0.95, 1.85, -1.2);
      pen.rotation.z = -0.45;
      group.add(doc, stamp, pen);
      this.animatedProps.push({ mesh: pen, kind: 'float', baseY: 1.85 });
    } else if (theme === 'business_office') {
      // Modern Glass Office Tower + 3D Growth Chart
      const tower = new THREE.Mesh(new THREE.BoxGeometry(1.6, 3.4, 1.4), navy);
      tower.position.set(-0.7, 1.7, -1.8);
      for (let f = 0; f < 4; f++) {
        const w = new THREE.Mesh(new THREE.BoxGeometry(1.65, 0.25, 1.45), cyan);
        w.position.set(-0.7, 0.6 + f * 0.75, -1.8);
        group.add(w);
      }
      [0.8, 1.5, 2.3].forEach((bh, i) => {
        const bar = new THREE.Mesh(
          new THREE.BoxGeometry(0.42, bh, 0.42),
          i === 2 ? gold : cyan
        );
        bar.position.set(0.8 + i * 0.58, bh / 2, -1.4);
        group.add(bar);
      });
      group.add(tower);
    } else if (theme === 'admin_docs') {
      // Administrative Folder + Citizen ID Card + Wooden Red Stamp
      const folder = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.35, 1.3), new THREE.MeshStandardMaterial({ color: 0x2563eb }));
      folder.position.set(0, 0.18, -1.3);
      const card = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.95, 0.08), paper);
      card.position.set(-0.3, 1.45, -1.3);
      const chip = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.2, 0.1), gold);
      chip.position.set(0.15, 1.52, -1.28);
      const stampBase = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.35, 0.22, 16), redSeal);
      stampBase.position.set(1.15, 0.5, -1.0);
      const stampGrip = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.2, 0.72, 12), wood);
      stampGrip.position.set(1.15, 0.95, -1.0);
      group.add(folder, card, chip, stampBase, stampGrip);
      this.animatedProps.push({ mesh: card, kind: 'float', baseY: 1.45 });
    } else if (theme === 'justice_gavel') {
      // Judge Gavel + Golden Justice Scales
      const gavelHead = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 1.15, 16), wood);
      gavelHead.rotation.z = Math.PI / 2;
      gavelHead.position.set(-0.6, 2.1, -1.4);
      const gavelHandle = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.12, 1.6, 10), wood);
      gavelHandle.position.set(-0.6, 1.25, -1.4);
      const sPost = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 2.2, 12), gold);
      sPost.position.set(0.95, 1.1, -1.4);
      const sBeam = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.09, 0.09), gold);
      sBeam.position.set(0.95, 2.1, -1.4);
      group.add(gavelHead, gavelHandle, sPost, sBeam);
      this.animatedProps.push({ mesh: sBeam, kind: 'spinY' });
    } else if (theme === 'tax_calc') {
      // Calculator + Golden Coin Stack + Invoice
      const calc = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.65, 0.18), navy);
      calc.position.set(-0.5, 1.45, -1.4);
      calc.rotation.x = -0.25;
      const lcd = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.36, 0.06), new THREE.MeshBasicMaterial({ color: 0x34d399 }));
      lcd.position.set(-0.5, 1.9, -1.28);
      lcd.rotation.x = -0.25;
      group.add(calc, lcd);
      for (let k = 0; k < 5; k++) {
        const coin = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 0.14, 18), gold);
        coin.position.set(0.95, 0.1 + k * 0.16, -1.2);
        group.add(coin);
      }
    } else if (theme === 'insurance_umbrella') {
      // Open Cyan Protective Umbrella + Insurance Shield
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 2.8, 10), new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7 }));
      shaft.position.set(0, 1.4, -1.5);
      const canopy = new THREE.Mesh(
        new THREE.SphereGeometry(1.65, 22, 12, 0, Math.PI * 2, 0, Math.PI * 0.45),
        new THREE.MeshStandardMaterial({ color: 0x0ea5e9, roughness: 0.28, side: THREE.DoubleSide })
      );
      canopy.position.set(0, 2.2, -1.5);
      group.add(shaft, canopy);
      this.animatedProps.push({ mesh: canopy, kind: 'spinY' });
    } else {
      // Finale: Grand Golden Scales Monument + 11 Glowing Domain Orbs Ring
      const monument = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.22, 2.8, 14), gold);
      monument.position.set(0, 1.4, -2.0);
      const beam = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.12, 0.12), gold);
      beam.position.set(0, 2.65, -2.0);
      group.add(monument, beam);
      this.animatedProps.push({ mesh: beam, kind: 'spinY' });
      for (let i = 0; i < 11; i++) {
        const ang = (i / 11) * Math.PI * 2;
        const orb = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 12), i % 2 === 0 ? cyan : gold);
        orb.position.set(Math.cos(ang) * 4.4, 2.8, Math.sin(ang) * 2.4 - 1.2);
        group.add(orb);
        this.animatedProps.push({ mesh: orb, kind: 'float', baseY: 2.8 + (i % 2) * 0.2 });
      }
    }

    return group;
  }

  _mountStoryScene(idx) {
    if (!this.dynamicGroup) return;
    while (this.dynamicGroup.children.length > 0) {
      this.dynamicGroup.remove(this.dynamicGroup.children[0]);
    }
    this.activeActors = [];
    this.animatedProps = [];

    const sc = this.videoData.scenes?.[idx] || this.videoData.scenes?.[0];
    if (!sc) return;

    if (sc.camera) this.cameraPosTarget.set(...sc.camera);
    if (this.accentLight) {
      const moodColors = { problem: 0x38bdf8, warning: 0xef4444, process: 0x22d3ee, solution: 0x60a5fa, success: 0x10b981 };
      this.accentLight.color.setHex(moodColors[sc.mood] || 0x38bdf8);
    }

    // Place persistent 3D cast cleanly in semicircle facing camera
    const actorIds = sc.actors || ['minh'];
    const total = actorIds.length;
    actorIds.forEach((cid, i) => {
      const actor = this._buildPersistentCharacter(cid);
      const spread = total <= 2 ? 2.8 : total <= 4 ? 2.1 : 1.55;
      const x = (i - (total - 1) / 2) * spread;
      const z = 1.65 + Math.abs(i - (total - 1) / 2) * 0.25;
      actor.position.set(x, 0, z);
      actor.rotation.y = -x * 0.14;
      this.dynamicGroup.add(actor);
      this.activeActors.push({ mesh: actor, isSpeaker: cid === sc.speakerId, phase: i * 0.8 });
    });

    // Mount matching 3D domain scenery props
    const propGroup = this._buildSceneProps(sc.propTheme || 'finale_plaza');
    this.dynamicGroup.add(propGroup);
  }

  setWaitForSpeech(enabled) {
    this.waitForSpeech = Boolean(enabled);
  }

  // Called by speech synthesizer ONLY after the VERY LAST sentence of the scene finishes speaking!
  notifySpeechFinished() {
    if (!this.playing || this.disposed) return;
    const scenes = this.videoData.scenes || [];
    if (this.activeSceneIdx < scenes.length - 1) {
      this.activeSceneIdx += 1;
      this.sceneElapsed = 0;
      this.progress = (this.activeSceneIdx / scenes.length) * 100;
      this._mountStoryScene(this.activeSceneIdx);
      if (this.callbacks.onProgress) this.callbacks.onProgress(this.progress);
      if (this.callbacks.onSceneChange) this.callbacks.onSceneChange(this.activeSceneIdx);
    } else {
      this.progress = 100;
      this.playing = false;
      if (this.callbacks.onProgress) this.callbacks.onProgress(100);
      if (this.callbacks.onEnded) this.callbacks.onEnded();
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
    this.sceneElapsed = 0;
    this._syncSceneIndex();
  }

  jumpToScene(idx) {
    const count = Math.max(1, (this.videoData.scenes || []).length);
    this.progress = Math.min(99.5, (idx / count) * 100 + 0.2);
    this.sceneElapsed = 0;
    this.activeSceneIdx = idx;
    this._mountStoryScene(idx);
    if (this.callbacks.onProgress) this.callbacks.onProgress(this.progress);
    if (this.callbacks.onSceneChange) this.callbacks.onSceneChange(idx);
  }

  _syncSceneIndex() {
    const scenes = this.videoData.scenes || [];
    if (!scenes.length) return;
    const idx = Math.min(scenes.length - 1, Math.floor((this.progress / 100) * scenes.length));
    if (idx !== this.activeSceneIdx) {
      this.activeSceneIdx = idx;
      this.sceneElapsed = 0;
      this._mountStoryScene(idx);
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
      const scenes = this.videoData.scenes || [];
      const count = Math.max(1, scenes.length);
      const curDur = this.sceneDurations[this.activeSceneIdx] || 18;
      this.sceneElapsed += dt;

      if (this.waitForSpeech) {
        // Visually advance progress smoothly within the current scene slice,
        // holding at 98% of the slice until speechSynthesis finishes EVERY sentence!
        const sliceStart = (this.activeSceneIdx / count) * 100;
        const sliceSize = 100 / count;
        const localFrac = Math.min(0.98, this.sceneElapsed / curDur);
        this.progress = sliceStart + sliceSize * localFrac;
        if (this.callbacks.onProgress) this.callbacks.onProgress(this.progress);
      } else {
        const sliceStart = (this.activeSceneIdx / count) * 100;
        const sliceSize = 100 / count;
        const localFrac = Math.min(1, this.sceneElapsed / curDur);
        this.progress = sliceStart + sliceSize * localFrac;
        if (this.callbacks.onProgress) this.callbacks.onProgress(this.progress);
        if (this.sceneElapsed >= curDur) {
          this.notifySpeechFinished();
        }
      }
    }

    // Smooth cinematic camera glide
    this.camera.position.lerp(this.cameraPosTarget, dt * 2.4);
    this.camera.lookAt(0, 1.65, -0.35);

    // Animate persistent characters (speaker gestures expressively, companions nod/listen!)
    this.activeActors.forEach((a) => {
      const u = a.mesh.userData;
      if (!u) return;
      if (a.isSpeaker) {
        u.rightArm.rotation.x = -0.65 + Math.sin(t * 4.2 + a.phase) * 0.28;
        u.leftArm.rotation.x = -0.35 - Math.sin(t * 3.4 + a.phase) * 0.18;
        u.head.rotation.y = Math.sin(t * 1.9 + a.phase) * 0.2;
      } else {
        u.rightArm.rotation.x = Math.sin(t * 1.6 + a.phase) * 0.08;
        u.leftArm.rotation.x = -Math.sin(t * 1.6 + a.phase) * 0.08;
        u.head.rotation.y = Math.sin(t * 1.1 + a.phase) * 0.14;
      }
    });

    // Animate domain props
    this.animatedProps.forEach((p, idx) => {
      if (p.kind === 'float') {
        p.mesh.position.y = p.baseY + Math.sin(t * 2.2 + idx) * 0.14;
        p.mesh.rotation.y = t * 0.55;
      } else if (p.kind === 'spinY') {
        p.mesh.rotation.y = t * 0.65;
      } else if (p.kind === 'pulse') {
        const s = 1 + Math.sin(t * 5.0) * 0.12;
        p.mesh.scale.setScalar(s);
      }
    });

    if (this.particles) this.particles.rotation.y = t * 0.035;

    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.disposed = true;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    window.removeEventListener('resize', this._onResize);
    if (this.renderer) this.renderer.dispose();
  }
}
