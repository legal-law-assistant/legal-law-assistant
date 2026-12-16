// ============================================================================
// LEGAL AI WORLD — Three.js 3D Interactive Campus & AI Assistant Character
// Stylized Isometric Futuristic Legal Campus with Cinematic Lighting,
// 5 Interactive Zones, 11 Legal Discovery Emblems, Animated Data Conduits,
// and Articulated 3D AI Guide (idle / greeting / pointing / walking / explaining)
// ============================================================================

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';

export class LegalWorldScene {
  constructor(container, labelsContainer, callbacks = {}) {
    this.container = container;
    this.labelsContainer = labelsContainer;
    this.callbacks = callbacks;

    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.composer = null;
    this.bloomPass = null;
    this.controls = null;
    this.clock = new THREE.Clock();
    this.rafId = null;
    this.disposed = false;
    this.paused = false;

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2(-99, -99);
    this.pointerDownPos = { x: 0, y: 0 };

    this.interactiveMeshes = [];
    this.zoneGroups = {};
    this.zoneAnchors = [];
    this.domainMeshes = [];
    this.domainPedestals = {};
    this.activeDomainId = null;
    this.hoveredObject = null;
    this.activeZoneId = 'overview';

    // Animated scene elements
    this.scalesBeam = null;
    this.centralRing = null;
    this.centralEnergyOrb = null;
    this.volumetricBeams = [];
    this.ragDocs = [];
    this.ragCube = null;
    this.agentCore = null;
    this.agentRings = [];
    this.agentBranchNodes = [];
    this.validatorShield = null;
    this.validatorScanner = null;
    this.validatorBeaconMat = null;
    this.arenaSatellites = null;
    this.dataPackets = [];
    this.ambientParticles = null;
    this.starDustParticles = null;

    // Camera animation state
    this.cameraAnim = null;

    // 3D AI Assistant Character state
    this.aiAgent = {
      group: null,
      body: null,
      head: null,
      visor: null,
      halo: null,
      leftArm: null,
      rightArm: null,
      tablet: null,
      baseRing: null,
      state: 'greeting',
      stateTimer: 0,
      pos: new THREE.Vector3(3.2, 0, 5.2),
      targetPos: new THREE.Vector3(3.2, 0, 5.2),
      lookTarget: new THREE.Vector3(0, 1.5, 10),
    };

    this._onResize = this._onResize.bind(this);
    this._onPointerMove = this._onPointerMove.bind(this);
    this._onPointerDown = this._onPointerDown.bind(this);
    this._onPointerUp = this._onPointerUp.bind(this);
    this._animate = this._animate.bind(this);
  }

  static isWebGLSupported() {
    try {
      const canvas = document.createElement('canvas');
      return !!(
        window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') || canvas.getContext('webgl') || canvas.getContext('experimental-webgl'))
      );
    } catch {
      return false;
    }
  }

  init() {
    if (!LegalWorldScene.isWebGLSupported()) {
      throw new Error('WebGL not supported');
    }

    const width = this.container.clientWidth || window.innerWidth;
    const height = this.container.clientHeight || window.innerHeight;

    // Scene & Mystical Dark Fantasy Atmospheric Fog (Midnight Navy #080B1E)
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x080b1e);
    this.scene.fog = new THREE.FogExp2(0x0a0d24, 0.0086);

    // Camera (Isometric-inspired wide architectural perspective)
    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.5, 220);
    this.camera.position.set(30, 24, 30);

    // Renderer
    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    this.renderer.setSize(width, height);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    this.container.innerHTML = '';
    this.container.appendChild(this.renderer.domElement);

    // Subtle Selective Bloom (UnrealBloomPass) — dreamy mystical glow without washing out readability
    try {
      this.composer = new EffectComposer(this.renderer);
      this.composer.addPass(new RenderPass(this.scene, this.camera));
      this.bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), 0.36, 0.65, 0.72);
      this.composer.addPass(this.bloomPass);
    } catch (bloomErr) {
      console.warn('Bloom postprocessing skipped:', bloomErr);
      this.composer = null;
    }

    // OrbitControls
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.065;
    this.controls.maxPolarAngle = Math.PI / 2.15;
    this.controls.minPolarAngle = 0.25;
    this.controls.minDistance = 9;
    this.controls.maxDistance = 62;
    this.controls.target.set(0, 1.8, 0);
    this.controls.update();

    // Build shared materials
    this._initMaterials();

    // Setup cinematic lighting & sky dome
    this._setupLighting();
    this._buildSkyAndParticles();

    // Build campus terrain, pathways, landscaping
    this._buildCampusIsland();
    this._buildPathwaysAndDataFlows();
    this._buildLandscaping();

    // Build Central Legal Monument + 5 Core Zones
    this._buildCentralCitadel();
    this._buildZoneDiscovery();
    this._buildZoneRagLibrary();
    this._buildZoneAgentCenter();
    this._buildZoneCitationValidator();
    this._buildZoneDemoArena();

    // Build 3D AI Assistant Guide Character
    this._buildAIAssistant();

    // Build 2D Projected Labels
    this._createLabelsDOM();

    // Bind events
    window.addEventListener('resize', this._onResize);
    this.renderer.domElement.addEventListener('pointermove', this._onPointerMove);
    this.renderer.domElement.addEventListener('pointerdown', this._onPointerDown);
    this.renderer.domElement.addEventListener('pointerup', this._onPointerUp);

    // Start animation loop
    this.clock.start();
    this._animate();
  }

  _initMaterials() {
    // Mystical Dark Fantasy Palette: 65% Midnight (#080B1E), 20% Deep Purple (#21123F),
    // 10% Magic Cyan (#35D9F2) / Mystic Violet (#8B5CF6), 5% Royal Gold (#D6B36A) / Mystic Pink (#D946EF)
    this.mats = {
      marbleWhite: new THREE.MeshStandardMaterial({
        color: 0xe6e8fa,
        roughness: 0.34,
        metalness: 0.14,
      }),
      softIce: new THREE.MeshStandardMaterial({
        color: 0x2a1d4f,
        roughness: 0.38,
        metalness: 0.25,
      }),
      deepNavy: new THREE.MeshStandardMaterial({
        color: 0x10132e,
        roughness: 0.36,
        metalness: 0.42,
      }),
      deepPurple: new THREE.MeshStandardMaterial({
        color: 0x21123f,
        roughness: 0.4,
        metalness: 0.35,
      }),
      royalBlue: new THREE.MeshStandardMaterial({
        color: 0x4c1d95,
        roughness: 0.32,
        metalness: 0.38,
      }),
      slateBase: new THREE.MeshStandardMaterial({
        color: 0x12122e,
        roughness: 0.45,
        metalness: 0.36,
      }),
      legalGold: new THREE.MeshStandardMaterial({
        color: 0xd6b36a,
        roughness: 0.22,
        metalness: 0.88,
        emissive: 0x6b4e16,
        emissiveIntensity: 0.45,
      }),
      cyanGlow: new THREE.MeshStandardMaterial({
        color: 0x35d9f2,
        emissive: 0x35d9f2,
        emissiveIntensity: 1.45,
        roughness: 0.15,
        metalness: 0.25,
      }),
      violetGlow: new THREE.MeshStandardMaterial({
        color: 0x8b5cf6,
        emissive: 0x8b5cf6,
        emissiveIntensity: 1.35,
        roughness: 0.18,
        metalness: 0.25,
      }),
      pinkGlow: new THREE.MeshStandardMaterial({
        color: 0xd946ef,
        emissive: 0xd946ef,
        emissiveIntensity: 1.25,
        roughness: 0.2,
        metalness: 0.25,
      }),
      holoGlass: new THREE.MeshPhysicalMaterial({
        color: 0x8b5cf6,
        transparent: true,
        opacity: 0.32,
        roughness: 0.08,
        metalness: 0.15,
        transmission: 0.48,
      }),
      blueGlass: new THREE.MeshStandardMaterial({
        color: 0x35d9f2,
        transparent: true,
        opacity: 0.42,
        roughness: 0.12,
        metalness: 0.45,
        emissive: 0x8b5cf6,
        emissiveIntensity: 0.42,
      }),
      water: new THREE.MeshStandardMaterial({
        color: 0x110e2e,
        roughness: 0.08,
        metalness: 0.82,
        emissive: 0x21123f,
        emissiveIntensity: 0.52,
      }),
      treeFoliageA: new THREE.MeshStandardMaterial({
        color: 0x2e1f5e,
        emissive: 0x4c1d95,
        emissiveIntensity: 0.22,
        roughness: 0.52,
        metalness: 0.12,
      }),
      treeFoliageB: new THREE.MeshStandardMaterial({
        color: 0x164e63,
        emissive: 0x0891b2,
        emissiveIntensity: 0.24,
        roughness: 0.5,
        metalness: 0.14,
      }),
      treeTrunk: new THREE.MeshStandardMaterial({
        color: 0x4b384c,
        roughness: 0.8,
      }),
    };
  }

  _setupLighting() {
    // Mystical twilight hemisphere (soft silver-violet sky + deep midnight-purple bounce)
    const hemi = new THREE.HemisphereLight(0xc4b5fd, 0x080b1e, 1.05);
    hemi.position.set(0, 42, 0);
    this.scene.add(hemi);

    // Key moonlight / warm royal gold architectural sun
    const dirLight = new THREE.DirectionalLight(0xefe6ff, 1.5);
    dirLight.position.set(28, 44, 22);
    dirLight.castShadow = true;
    dirLight.shadow.mapSize.width = 2048;
    dirLight.shadow.mapSize.height = 2048;
    dirLight.shadow.camera.near = 5;
    dirLight.shadow.camera.far = 115;
    const d = 36;
    dirLight.shadow.camera.left = -d;
    dirLight.shadow.camera.right = d;
    dirLight.shadow.camera.top = d;
    dirLight.shadow.camera.bottom = -d;
    dirLight.shadow.bias = -0.0005;
    this.scene.add(dirLight);

    // Magic Cyan & Mystic Violet opposing rim lights
    const cyanRim = new THREE.DirectionalLight(0x35d9f2, 0.85);
    cyanRim.position.set(-30, 20, -24);
    this.scene.add(cyanRim);

    const violetRim = new THREE.DirectionalLight(0x8b5cf6, 0.72);
    violetRim.position.set(22, 16, -28);
    this.scene.add(violetRim);

    // Royal Gold & Mystic Violet central sanctuary lights
    const centerGold = new THREE.PointLight(0xd6b36a, 2.5, 24);
    centerGold.position.set(0, 9.8, 0);
    this.scene.add(centerGold);

    const centerViolet = new THREE.PointLight(0x8b5cf6, 2.2, 22);
    centerViolet.position.set(0, 4.2, 0);
    this.scene.add(centerViolet);

    // Zone accent lights harmonized to the Mystical Dark Fantasy palette
    const accents = [
      [0x8b5cf6, -15, 7.5, -10], // Legal Discovery (Mystic Violet + Cyan)
      [0x35d9f2, 15, 7.5, -10],  // RAG Library (Magic Cyan)
      [0xa78bfa, 15, 7.5, 12],   // AI Agent Center (Violet)
      [0xd6b36a, -15, 7.5, 12],  // Citation Validator (Royal Gold)
      [0xd946ef, 0, 8.2, -18],   // Demo Arena (Mystic Pink-Violet)
    ];
    accents.forEach(([col, x, y, z]) => {
      const pl = new THREE.PointLight(col, 1.8, 22);
      pl.position.set(x, y, z);
      this.scene.add(pl);
    });
  }

  _buildSkyAndParticles() {
    // Distant mystical horizon rings (Violet & Cyan)
    const outerRing = new THREE.Mesh(
      new THREE.RingGeometry(33, 33.28, 96),
      new THREE.MeshBasicMaterial({ color: 0x8b5cf6, transparent: true, opacity: 0.32, side: THREE.DoubleSide })
    );
    outerRing.rotation.x = -Math.PI / 2;
    outerRing.position.y = -0.35;
    this.scene.add(outerRing);

    const outerRing2 = new THREE.Mesh(
      new THREE.RingGeometry(37.5, 37.65, 96),
      new THREE.MeshBasicMaterial({ color: 0x35d9f2, transparent: true, opacity: 0.18, side: THREE.DoubleSide })
    );
    outerRing2.rotation.x = -Math.PI / 2;
    outerRing2.position.y = -0.6;
    this.scene.add(outerRing2);

    const grid = new THREE.GridHelper(115, 44, 0x4c1d95, 0x161233);
    grid.position.y = -2.2;
    grid.material.opacity = 0.25;
    grid.material.transparent = true;
    this.scene.add(grid);

    // Layer 1: Floating Mystical Arcane Motes (Violet, Cyan, Pink, Gold)
    const count = 240;
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const palette = [
      new THREE.Color(0x8b5cf6),
      new THREE.Color(0x35d9f2),
      new THREE.Color(0xd946ef),
      new THREE.Color(0xd6b36a),
    ];

    for (let i = 0; i < count; i++) {
      const r = 5 + Math.random() * 38;
      const theta = Math.random() * Math.PI * 2;
      positions[i * 3] = Math.cos(theta) * r;
      positions[i * 3 + 1] = 1.0 + Math.random() * 20;
      positions[i * 3 + 2] = Math.sin(theta) * r;

      const c = palette[i % palette.length];
      colors[i * 3] = c.r;
      colors[i * 3 + 1] = c.g;
      colors[i * 3 + 2] = c.b;
    }

    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    pGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    const pMat = new THREE.PointsMaterial({
      size: 0.24,
      vertexColors: true,
      transparent: true,
      opacity: 0.82,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.ambientParticles = new THREE.Points(pGeo, pMat);
    this.scene.add(this.ambientParticles);

    // Layer 2: High Cosmic Starfield Dome
    const sCount = 320;
    const sPos = new Float32Array(sCount * 3);
    for (let i = 0; i < sCount; i++) {
      const r = 58 + Math.random() * 45;
      const phi = Math.random() * Math.PI * 0.48;
      const theta = Math.random() * Math.PI * 2;
      sPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      sPos[i * 3 + 1] = 8 + r * Math.cos(phi) * 0.55;
      sPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    const sGeo = new THREE.BufferGeometry();
    sGeo.setAttribute('position', new THREE.BufferAttribute(sPos, 3));
    this.starDustParticles = new THREE.Points(
      sGeo,
      new THREE.PointsMaterial({ color: 0xe9d5ff, size: 0.3, transparent: true, opacity: 0.7 })
    );
    this.scene.add(this.starDustParticles);
  }

  _createVolumetricBeam(topR, bottomR, height, colorHex, opacity = 0.14) {
    const geo = new THREE.CylinderGeometry(topR, bottomR, height, 24, 1, true);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const mesh = new THREE.Mesh(geo, mat);
    this.volumetricBeams.push({ mesh, baseOpacity: opacity });
    return mesh;
  }

  _buildCampusIsland() {
    const islandGroup = new THREE.Group();

    // Sculpted floating campus base slab (chamfered octagonal cylinder)
    const lowerBase = new THREE.Mesh(
      new THREE.CylinderGeometry(28.5, 24.5, 2.0, 12),
      this.mats.deepNavy
    );
    lowerBase.position.y = -1.35;
    lowerBase.receiveShadow = true;
    islandGroup.add(lowerBase);

    // Upper clean architectural terrace
    const topDeck = new THREE.Mesh(
      new THREE.CylinderGeometry(27.6, 28.0, 0.5, 12),
      this.mats.slateBase
    );
    topDeck.position.y = -0.25;
    topDeck.receiveShadow = true;
    islandGroup.add(topDeck);

    // Luminous cyan bevel rim around island
    const rim = new THREE.Mesh(
      new THREE.TorusGeometry(27.8, 0.14, 10, 96),
      this.mats.cyanGlow
    );
    rim.rotation.x = Math.PI / 2;
    rim.position.y = 0.02;
    islandGroup.add(rim);

    // Decorative dark-obsidian & deep-purple mystical plaza floor
    const innerPlaza = new THREE.Mesh(
      new THREE.CylinderGeometry(25.6, 25.8, 0.08, 48),
      new THREE.MeshStandardMaterial({
        color: 0x0d0f28,
        roughness: 0.42,
        metalness: 0.35,
      })
    );
    innerPlaza.position.y = 0.01;
    innerPlaza.receiveShadow = true;
    islandGroup.add(innerPlaza);

    // Subtle reflective mystical moat ring around central citadel
    const moatOuter = new THREE.Mesh(
      new THREE.RingGeometry(5.6, 7.2, 48),
      this.mats.water
    );
    moatOuter.rotation.x = -Math.PI / 2;
    moatOuter.position.y = 0.06;
    islandGroup.add(moatOuter);

    const moatBorder = new THREE.Mesh(
      new THREE.TorusGeometry(7.25, 0.09, 8, 64),
      this.mats.violetGlow
    );
    moatBorder.rotation.x = Math.PI / 2;
    moatBorder.position.y = 0.1;
    islandGroup.add(moatBorder);

    // Subtle radial architectural lines
    const spokeAngles = [0, 0.65, 1.35, 2.1, 2.8, 3.6, 4.35, 5.2];
    spokeAngles.forEach((ang) => {
      const line = new THREE.Mesh(
        new THREE.BoxGeometry(0.12, 0.03, 18),
        new THREE.MeshBasicMaterial({ color: 0x1e3a8a, transparent: true, opacity: 0.55 })
      );
      line.position.set(Math.sin(ang) * 16.5, 0.06, Math.cos(ang) * 16.5);
      line.rotation.y = ang;
      islandGroup.add(line);
    });

    this.scene.add(islandGroup);
  }

  _buildPathwaysAndDataFlows() {
    const connections = [
      { from: [0, 0], to: [-15, -10], color: 0x8b5cf6 },
      { from: [0, 0], to: [15, -10], color: 0x35d9f2 },
      { from: [0, 0], to: [15, 12], color: 0xa78bfa },
      { from: [0, 0], to: [-15, 12], color: 0xd6b36a },
      { from: [0, 0], to: [0, -18], color: 0xd946ef },
      // Outer loop connectors between key pipeline stages
      { from: [15, -10], to: [15, 12], color: 0x35d9f2 },
      { from: [15, 12], to: [-15, 12], color: 0xd6b36a },
      { from: [-15, -10], to: [0, -18], color: 0x8b5cf6 },
      { from: [15, -10], to: [0, -18], color: 0xd946ef },
    ];

    connections.forEach((conn, idx) => {
      const start = new THREE.Vector3(conn.from[0], 0.1, conn.from[1]);
      const end = new THREE.Vector3(conn.to[0], 0.1, conn.to[1]);
      const dist = start.distanceTo(end);
      const mid = start.clone().add(end).multiplyScalar(0.5);

      // Paved alabaster walkway
      const walkway = new THREE.Mesh(
        new THREE.BoxGeometry(1.5, 0.08, dist),
        new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.5, metalness: 0.25 })
      );
      walkway.position.copy(mid);
      walkway.lookAt(end);
      walkway.receiveShadow = true;
      this.scene.add(walkway);

      // Glowing center fiber-optic rail
      const rail = new THREE.Mesh(
        new THREE.BoxGeometry(0.14, 0.11, dist),
        new THREE.MeshBasicMaterial({ color: conn.color, transparent: true, opacity: 0.85 })
      );
      rail.position.copy(mid);
      rail.position.y = 0.12;
      rail.lookAt(new THREE.Vector3(end.x, 0.12, end.z));
      this.scene.add(rail);

      // Animated data packets gliding along the rail
      for (let p = 0; p < 2; p++) {
        const packet = new THREE.Mesh(
          new THREE.SphereGeometry(0.18, 10, 10),
          new THREE.MeshBasicMaterial({ color: conn.color })
        );
        this.scene.add(packet);
        this.dataPackets.push({
          mesh: packet,
          start: start.clone().setY(0.24),
          end: end.clone().setY(0.24),
          t: (idx * 0.17 + p * 0.5) % 1,
          speed: 0.16 + (idx % 3) * 0.03,
        });
      }
    });
  }

  _buildLandscaping() {
    // Stylized architectural trees placed around walkways & island perimeter
    const treeCoords = [
      [-8.5, -2.2], [-9.2, 3.8], [8.6, -2.4], [9.4, 4.0],
      [-7.4, -14.8], [7.4, -14.8], [-22.5, -2.0], [22.5, -2.0],
      [-21.2, 6.5], [21.2, 6.5], [-7.5, 19.2], [7.5, 19.2],
      [0, 16.5], [-4.5, 15.8], [4.5, 15.8],
      [-11.5, -18.5], [11.5, -18.5],
    ];

    treeCoords.forEach(([x, z], idx) => {
      const tree = new THREE.Group();
      const scale = 0.8 + (idx % 3) * 0.18;

      // Planter ring
      const planter = new THREE.Mesh(
        new THREE.CylinderGeometry(0.65, 0.72, 0.22, 12),
        this.mats.marbleWhite
      );
      planter.position.y = 0.11;
      planter.receiveShadow = true;
      tree.add(planter);

      // Trunk
      const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(0.11, 0.16, 1.0, 8),
        this.mats.treeTrunk
      );
      trunk.position.y = 0.65;
      trunk.castShadow = true;
      tree.add(trunk);

      // Layered sleek low-poly canopy
      const foliageMat = idx % 2 === 0 ? this.mats.treeFoliageA : this.mats.treeFoliageB;
      if (idx % 3 === 0) {
        // Architectural cypress
        const c1 = new THREE.Mesh(new THREE.ConeGeometry(0.62, 1.9, 7), foliageMat);
        c1.position.y = 1.9;
        c1.castShadow = true;
        tree.add(c1);
      } else {
        // Stylized spherical icosahedron crown
        const crown = new THREE.Mesh(new THREE.IcosahedronGeometry(0.75, 1), foliageMat);
        crown.position.y = 1.65;
        crown.castShadow = true;
        tree.add(crown);
      }

      tree.position.set(x, 0, z);
      tree.scale.setScalar(scale);
      this.scene.add(tree);
    });

    // Warm architectural pathway bollard lamps
    const lampCoords = [
      [-6.5, -4.5], [6.5, -4.5], [-6.5, 5.2], [6.5, 5.2],
      [-2.2, -9.8], [2.2, -9.8], [-8.8, 12.2], [8.8, 12.2],
    ];
    lampCoords.forEach(([x, z]) => {
      const lamp = new THREE.Group();
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.08, 1.1, 8), this.mats.deepNavy);
      post.position.y = 0.55;
      lamp.add(post);
      const bulb = new THREE.Mesh(
        new THREE.SphereGeometry(0.13, 10, 10),
        new THREE.MeshBasicMaterial({ color: 0xfde68a })
      );
      bulb.position.y = 1.15;
      lamp.add(bulb);
      lamp.position.set(x, 0, z);
      this.scene.add(lamp);
    });
  }

  _registerInteractive(mesh, meta) {
    mesh.userData = { ...mesh.userData, ...meta };
    this.interactiveMeshes.push(mesh);
  }

  // --------------------------------------------------------------------------
  // CENTRAL MONUMENT: Vietnamese Legal AI Citadel + Gold Scales of Justice
  // --------------------------------------------------------------------------
  _buildCentralCitadel() {
    const group = new THREE.Group();

    // 3-tier white marble stepped podium
    const tier1 = new THREE.Mesh(new THREE.CylinderGeometry(5.2, 5.6, 0.5, 24), this.mats.marbleWhite);
    tier1.position.y = 0.25;
    tier1.receiveShadow = true;
    tier1.castShadow = true;
    group.add(tier1);

    const tier2 = new THREE.Mesh(new THREE.CylinderGeometry(4.4, 4.7, 0.45, 24), this.mats.softIce);
    tier2.position.y = 0.72;
    tier2.receiveShadow = true;
    tier2.castShadow = true;
    group.add(tier2);

    // Gold trim accent ring
    const goldTrim = new THREE.Mesh(new THREE.TorusGeometry(4.55, 0.08, 10, 48), this.mats.legalGold);
    goldTrim.rotation.x = Math.PI / 2;
    goldTrim.position.y = 0.96;
    group.add(goldTrim);

    // 8 classical fluted columns
    for (let i = 0; i < 8; i++) {
      const ang = (i / 8) * Math.PI * 2;
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 3.6, 12), this.mats.marbleWhite);
      col.position.set(Math.cos(ang) * 3.25, 2.75, Math.sin(ang) * 3.25);
      col.castShadow = true;
      col.receiveShadow = true;
      group.add(col);
    }

    // Inner glowing cyan AI Crystal Core
    const core = new THREE.Mesh(
      new THREE.CylinderGeometry(1.45, 1.65, 3.3, 16),
      this.mats.blueGlass
    );
    core.position.y = 2.65;
    group.add(core);

    const innerLightCore = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.95, 0),
      this.mats.cyanGlow
    );
    innerLightCore.position.y = 2.8;
    group.add(innerLightCore);

    // Architectural roof entablature + navy futuristic dome
    const roofBase = new THREE.Mesh(new THREE.CylinderGeometry(3.85, 3.95, 0.55, 24), this.mats.deepNavy);
    roofBase.position.y = 4.82;
    roofBase.castShadow = true;
    group.add(roofBase);

    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(3.1, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2),
      this.mats.marbleWhite
    );
    dome.position.y = 5.05;
    dome.castShadow = true;
    group.add(dome);

    const domeRibRing = new THREE.Mesh(new THREE.TorusGeometry(3.15, 0.09, 10, 48), this.mats.legalGold);
    domeRibRing.rotation.x = Math.PI / 2;
    domeRibRing.position.y = 5.12;
    group.add(domeRibRing);

    // Sculpted Gold Scales of Justice crowning the dome
    const scalesGroup = new THREE.Group();
    scalesGroup.position.y = 8.15;

    const pillar = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.18, 2.3, 12), this.mats.legalGold);
    pillar.position.y = 1.15;
    scalesGroup.add(pillar);

    const finial = new THREE.Mesh(new THREE.SphereGeometry(0.24, 12, 12), this.mats.legalGold);
    finial.position.y = 2.38;
    scalesGroup.add(finial);

    // Swaying crossbeam + 2 pans
    const beamGroup = new THREE.Group();
    beamGroup.position.y = 2.05;

    const beam = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.11, 0.11), this.mats.legalGold);
    beamGroup.add(beam);

    [-1.25, 1.25].forEach((xOff) => {
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.95, 6), this.mats.legalGold);
      rod.position.set(xOff, -0.48, 0);
      beamGroup.add(rod);

      const pan = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.22, 0.18, 16), this.mats.legalGold);
      pan.position.set(xOff, -0.95, 0);
      beamGroup.add(pan);
    });

    scalesGroup.add(beamGroup);
    this.scalesBeam = beamGroup;
    group.add(scalesGroup);

    // Tilted mystical Violet & Cyan orbital rings + Volumetric light shaft crowning Central Citadel
    const orbitRing = new THREE.Mesh(
      new THREE.TorusGeometry(5.1, 0.065, 8, 72),
      this.mats.violetGlow
    );
    orbitRing.position.y = 5.4;
    orbitRing.rotation.x = Math.PI / 2.6;
    group.add(orbitRing);
    this.centralRing = orbitRing;

    const volBeam = this._createVolumetricBeam(1.4, 4.8, 12.5, 0x8b5cf6, 0.11);
    volBeam.position.y = 6.8;
    group.add(volBeam);

    // Invisible click hitbox for smooth selection
    const hitbox = new THREE.Mesh(
      new THREE.CylinderGeometry(5.3, 5.3, 10.5, 16),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    hitbox.position.y = 5.2;
    group.add(hitbox);
    this._registerInteractive(hitbox, { type: 'zone', zoneId: 'overview', label: 'Quảng trường Trung tâm LEGAL AI' });

    this.scene.add(group);
    this.zoneGroups.overview = group;
    this.zoneAnchors.push({
      zoneId: 'overview',
      code: 'TRUNG TÂM',
      title: 'LEGAL AI CITADEL',
      pos: new THREE.Vector3(0, 11.4, 0),
      accent: '#D6B36A',
    });
  }

  // --------------------------------------------------------------------------
  // ZONE 01: LEGAL DISCOVERY PLAZA (11 Clickable 3D Domain Emblems)
  // --------------------------------------------------------------------------
  _buildZoneDiscovery() {
    const group = new THREE.Group();
    const [zx, , zz] = window.LegalWorldData.ZONES.discovery.position;
    group.position.set(zx, 0, zz);

    // Circular Mystical Dark Fantasy Discovery Plaza (EXACT same coordinates & 11 pedestal layout!)
    const base = new THREE.Mesh(new THREE.CylinderGeometry(6.3, 6.7, 0.45, 32), this.mats.deepNavy);
    base.position.y = 0.22;
    base.receiveShadow = true;
    group.add(base);

    const floor = new THREE.Mesh(
      new THREE.CylinderGeometry(5.95, 6.0, 0.1, 32),
      new THREE.MeshStandardMaterial({ color: 0x161234, roughness: 0.38, metalness: 0.35 })
    );
    floor.position.y = 0.48;
    floor.receiveShadow = true;
    group.add(floor);

    const glowRing = new THREE.Mesh(
      new THREE.TorusGeometry(5.85, 0.09, 10, 64),
      this.mats.violetGlow
    );
    glowRing.rotation.x = Math.PI / 2;
    glowRing.position.y = 0.54;
    group.add(glowRing);

    const innerCyanRing = new THREE.Mesh(
      new THREE.TorusGeometry(3.2, 0.05, 8, 48),
      this.mats.cyanGlow
    );
    innerCyanRing.rotation.x = Math.PI / 2;
    innerCyanRing.position.y = 0.54;
    group.add(innerCyanRing);

    // Central Glowing Energy Sphere & Golden Law Tome Monument
    const centerPed = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.35, 1.1, 16), this.mats.deepPurple);
    centerPed.position.y = 1.05;
    centerPed.castShadow = true;
    group.add(centerPed);

    const compassOrb = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.88, 1),
      new THREE.MeshStandardMaterial({
        color: 0x35d9f2,
        emissive: 0x8b5cf6,
        emissiveIntensity: 1.35,
        wireframe: true,
      })
    );
    compassOrb.position.y = 2.65;
    group.add(compassOrb);

    const innerEnergyCore = new THREE.Mesh(
      new THREE.SphereGeometry(0.45, 18, 16),
      new THREE.MeshStandardMaterial({
        color: 0xd946ef,
        emissive: 0x8b5cf6,
        emissiveIntensity: 1.6,
        roughness: 0.1,
      })
    );
    innerEnergyCore.position.y = 2.65;
    group.add(innerEnergyCore);
    this.centralEnergyOrb = innerEnergyCore;

    const plazaVolBeam = this._createVolumetricBeam(0.7, 2.2, 6.2, 0x35d9f2, 0.09);
    plazaVolBeam.position.y = 3.4;
    group.add(plazaVolBeam);

    const innerBook = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.22, 0.72), this.mats.legalGold);
    innerBook.position.y = 1.72;
    innerBook.rotation.x = 0.2;
    group.add(innerBook);

    // 11 Radial Pedestals with Realistic 3D Models + Violet/Cyan Aura Rings + Focus Spotlight Beam
    const domains = window.LegalWorldData.LEGAL_DOMAINS;
    const radius = 4.35;

    domains.forEach((dom, i) => {
      const ang = (i / domains.length) * Math.PI * 2 - Math.PI / 2;
      const ex = Math.cos(ang) * radius;
      const ez = Math.sin(ang) * radius;

      const pedGroup = new THREE.Group();
      pedGroup.position.set(ex, 0.52, ez);

      const col = new THREE.Color(dom.color);
      const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.56, 0.75, 14), this.mats.deepPurple);
      ped.position.y = 0.37;
      ped.castShadow = true;
      pedGroup.add(ped);

      const trimMat = new THREE.MeshStandardMaterial({
        color: col,
        emissive: col,
        emissiveIntensity: 1.25,
        roughness: 0.2,
      });
      const trim = new THREE.Mesh(new THREE.TorusGeometry(0.47, 0.048, 8, 24), trimMat);
      trim.rotation.x = Math.PI / 2;
      trim.position.y = 0.76;
      pedGroup.add(trim);

      // Subtle lower violet-cyan base halo + orbiting arcane spark
      const baseHaloMat = new THREE.MeshBasicMaterial({ color: i % 2 === 0 ? 0x8b5cf6 : 0x35d9f2, transparent: true, opacity: 0.45 });
      const baseHalo = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.024, 6, 24), baseHaloMat);
      baseHalo.rotation.x = Math.PI / 2;
      baseHalo.position.y = 0.04;
      pedGroup.add(baseHalo);

      const spark = new THREE.Mesh(new THREE.SphereGeometry(0.045, 8, 8), new THREE.MeshBasicMaterial({ color: col }));
      spark.position.set(0.55, 0.85, 0);
      pedGroup.add(spark);

      // Focus volumetric beam (intensifies when user selects this domain!)
      const focusBeamMat = new THREE.MeshBasicMaterial({
        color: col,
        transparent: true,
        opacity: 0.0,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const focusBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.72, 3.2, 16, 1, true), focusBeamMat);
      focusBeam.position.y = 1.65;
      pedGroup.add(focusBeam);

      // Realistic multi-part 3D domain model resting cleanly on pedestal
      const iconMat = new THREE.MeshStandardMaterial({
        color: col,
        emissive: col,
        emissiveIntensity: 0.16,
        roughness: 0.34,
        metalness: 0.35,
      });

      const emblem = this._createDomainEmblem(dom.emblemType, iconMat);
      emblem.position.y = 0.8;
      emblem.rotation.y = -ang + Math.PI / 2;
      pedGroup.add(emblem);

      // Hitbox for clicking this specific legal domain directly in 3D
      const dHit = new THREE.Mesh(
        new THREE.CylinderGeometry(0.74, 0.74, 2.35, 10),
        new THREE.MeshBasicMaterial({ visible: false })
      );
      dHit.position.y = 1.18;
      pedGroup.add(dHit);
      this._registerInteractive(dHit, {
        type: 'domain',
        zoneId: 'discovery',
        domainId: dom.id,
        label: `Lĩnh vực: ${dom.name}`,
        highlightMesh: emblem,
      });

      const worldPos = new THREE.Vector3(zx + ex, 1.35, zz + ez);
      this.domainPedestals[dom.id] = { trimMat, baseHaloMat, focusBeamMat, worldPos, ang };
      this.domainMeshes.push({ mesh: emblem, spark, baseY: 0.8, phase: i * 0.55 });
      group.add(pedGroup);
    });

    // Zone-level click hitbox on center monument
    const zoneHit = new THREE.Mesh(
      new THREE.CylinderGeometry(1.8, 1.8, 3.8, 12),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    zoneHit.position.y = 2.0;
    group.add(zoneHit);
    this._registerInteractive(zoneHit, { type: 'zone', zoneId: 'discovery', label: 'Khu vực 01 — Legal Discovery' });

    this.scene.add(group);
    this.zoneGroups.discovery = group;
    this.zoneAnchors.push({
      zoneId: 'discovery',
      code: 'KHU VỰC 01',
      title: 'Legal Discovery',
      pos: new THREE.Vector3(zx, 4.9, zz),
      accent: '#38BDF8',
    });
  }

  _createDomainEmblem(type, mat) {
    const g = new THREE.Group();
    const skin = new THREE.MeshStandardMaterial({ color: 0xf4c29f, roughness: 0.55 });
    const darkNavy = new THREE.MeshStandardMaterial({ color: 0x0f2544, roughness: 0.42, metalness: 0.25 });
    const uniformBlue = new THREE.MeshStandardMaterial({ color: 0x1e40af, roughness: 0.5 });
    const hiVisCyan = new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x0891b2, emissiveIntensity: 0.5 });
    const paper = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.48 });
    const parchment = new THREE.MeshStandardMaterial({ color: 0xfef3c7, roughness: 0.55 });
    const wood = new THREE.MeshStandardMaterial({ color: 0x7c4a26, roughness: 0.55, metalness: 0.1 });
    const redSeal = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.35, metalness: 0.15 });
    const roofTile = new THREE.MeshStandardMaterial({ color: 0xc2410c, roughness: 0.5 });
    const gold = this.mats.legalGold;
    const steel = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.3, metalness: 0.7 });

    switch (type) {
      case 'worker': {
        // 1. Lao động: Người lao động đội mũ bảo hộ vàng, mặc đồng phục xanh navy + dải phản quang
        [-0.1, 0.1].forEach((lx) => {
          const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.065, 0.36, 8), darkNavy);
          leg.position.set(lx, 0.18, 0);
          leg.castShadow = true;
          g.add(leg);
        });
        const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.15, 0.42, 12), uniformBlue);
        torso.position.y = 0.56;
        torso.castShadow = true;
        g.add(torso);
        // Reflective safety stripes
        const stripe = new THREE.Mesh(new THREE.CylinderGeometry(0.175, 0.165, 0.07, 12), hiVisCyan);
        stripe.position.y = 0.54;
        g.add(stripe);
        [-0.22, 0.22].forEach((ax) => {
          const arm = new THREE.Mesh(new THREE.CapsuleGeometry(0.05, 0.26, 4, 8), uniformBlue);
          arm.position.set(ax, 0.56, 0);
          arm.rotation.z = ax < 0 ? 0.18 : -0.18;
          g.add(arm);
        });
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 12), skin);
        head.position.y = 0.9;
        head.castShadow = true;
        g.add(head);
        // Yellow Safety Hard Hat with brim & ridge
        const hatMat = new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.28, metalness: 0.2 });
        const hatDome = new THREE.Mesh(new THREE.SphereGeometry(0.16, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.55), hatMat);
        hatDome.position.y = 0.94;
        const hatBrim = new THREE.Mesh(new THREE.CylinderGeometry(0.21, 0.21, 0.025, 16), hatMat);
        hatBrim.position.set(0, 0.95, 0.03);
        const hatRidge = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.06, 0.26), hatMat);
        hatRidge.position.y = 1.07;
        g.add(hatDome, hatBrim, hatRidge);
        break;
      }
      case 'house_land': {
        // 2. Đất đai & Nhà ở: Ngôi nhà 3D mái ngói + cửa sổ sáng + Sổ đỏ (GCN QSDĐ) bên cạnh
        const house = new THREE.Group();
        house.position.set(-0.1, 0, -0.04);
        const walls = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.38, 0.44), paper);
        walls.position.y = 0.19;
        walls.castShadow = true;
        const roof = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.3, 4), roofTile);
        roof.position.y = 0.53;
        roof.rotation.y = Math.PI / 4;
        roof.castShadow = true;
        const chimney = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.18, 0.08), roofTile);
        chimney.position.set(0.14, 0.56, -0.06);
        const door = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.22, 0.03), wood);
        door.position.set(-0.08, 0.11, 0.22);
        const win = new THREE.Mesh(
          new THREE.BoxGeometry(0.13, 0.12, 0.03),
          new THREE.MeshBasicMaterial({ color: 0x38bdf8 })
        );
        win.position.set(0.11, 0.2, 0.22);
        house.add(walls, roof, chimney, door, win);
        g.add(house);

        // Sổ đỏ (Red Land Certificate) leaning cleanly next to house
        const redBook = new THREE.Group();
        redBook.position.set(0.24, 0.23, 0.16);
        redBook.rotation.y = -0.35;
        redBook.rotation.x = -0.15;
        const cover = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.36, 0.045), redSeal);
        cover.castShadow = true;
        const emblem = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.05, 12), gold);
        emblem.rotation.x = Math.PI / 2;
        emblem.position.set(0, 0.04, 0.005);
        redBook.add(cover, emblem);
        g.add(redBook);
        break;
      }
      case 'family': {
        // 3. Hôn nhân & Gia đình: Cặp vợ chồng (Bố + Mẹ) và Em bé đứng nắm tay
        const makePerson = (h, shirtMat, xOff, zOff = 0) => {
          const p = new THREE.Group();
          p.position.set(xOff, 0, zOff);
          const body = new THREE.Mesh(new THREE.CylinderGeometry(0.09 * h, 0.11 * h, 0.45 * h, 10), shirtMat);
          body.position.y = 0.25 * h;
          body.castShadow = true;
          const head = new THREE.Mesh(new THREE.SphereGeometry(0.095 * h, 12, 10), skin);
          head.position.y = 0.58 * h;
          head.castShadow = true;
          p.add(body, head);
          return p;
        };
        const momDress = new THREE.MeshStandardMaterial({ color: 0xf472b6, roughness: 0.45 });
        const kidShirt = new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.45 });
        g.add(makePerson(1.25, darkNavy, -0.22, -0.02)); // Bố
        g.add(makePerson(1.12, momDress, 0.22, -0.02));  // Mẹ
        g.add(makePerson(0.75, kidShirt, 0, 0.12));      // Em bé ở giữa
        // Subtle warm golden ring arch symbolizing family bond
        const arch = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.025, 8, 24, Math.PI), gold);
        arch.position.set(0, 0.68, -0.04);
        g.add(arch);
        break;
      }
      case 'inheritance': {
        // 4. Thừa kế: Cuộn Di chúc giấy da có dấu sáp đỏ + Rương & Chìa khóa tài sản vàng đồng
        const scroll = new THREE.Group();
        scroll.position.set(-0.14, 0.22, 0.08);
        scroll.rotation.z = -0.35;
        const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.56, 14), parchment);
        roll.rotation.x = Math.PI / 2;
        roll.castShadow = true;
        const ribbon = new THREE.Mesh(new THREE.CylinderGeometry(0.098, 0.098, 0.08, 14), redSeal);
        ribbon.rotation.x = Math.PI / 2;
        const wax = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.04, 12), redSeal);
        wax.position.set(0, 0.09, 0);
        scroll.add(roll, ribbon, wax);
        g.add(scroll);

        // Treasure / Asset Chest (tài sản chuyển giao)
        const chest = new THREE.Group();
        chest.position.set(0.18, 0, -0.06);
        const box = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.22, 0.24), wood);
        box.position.y = 0.11;
        box.castShadow = true;
        const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.34, 10, 1, false, 0, Math.PI), wood);
        lid.rotation.z = Math.PI / 2;
        lid.position.y = 0.22;
        const clasp = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.09, 0.04), gold);
        clasp.position.set(0, 0.2, 0.12);
        chest.add(box, lid, clasp);
        g.add(chest);
        break;
      }
      case 'traffic_light': {
        // 5. Giao thông: Cột đèn giao thông 3D với 3 màu Đỏ - Vàng - Xanh rõ ràng & mái che
        const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.06, 0.45, 10), steel);
        pole.position.y = 0.22;
        pole.castShadow = true;
        const housing = new THREE.Mesh(
          new THREE.BoxGeometry(0.28, 0.66, 0.22),
          new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.4, metalness: 0.5 })
        );
        housing.position.y = 0.74;
        housing.castShadow = true;
        g.add(pole, housing);

        const lights = [
          { y: 0.94, col: 0xef4444 },
          { y: 0.74, col: 0xfacc15 },
          { y: 0.54, col: 0x22c55e },
        ];
        lights.forEach((lt) => {
          const bulb = new THREE.Mesh(
            new THREE.SphereGeometry(0.072, 12, 12),
            new THREE.MeshStandardMaterial({ color: lt.col, emissive: lt.col, emissiveIntensity: 1.5 })
          );
          bulb.position.set(0, lt.y, 0.105);
          // Realistic visor hood over each signal lamp
          const hood = new THREE.Mesh(
            new THREE.CylinderGeometry(0.085, 0.085, 0.09, 12, 1, true, -Math.PI / 2, Math.PI),
            darkNavy
          );
          hood.rotation.x = Math.PI / 2;
          hood.position.set(0, lt.y + 0.02, 0.13);
          g.add(bulb, hood);
        });
        break;
      }
      case 'contract_pen': {
        // 6. Hợp đồng & Dân sự: Tập văn bản hợp đồng có dòng chữ, chữ ký xanh, dấu đỏ + cây bút ký
        const doc = new THREE.Group();
        doc.position.set(-0.05, 0.34, 0);
        doc.rotation.x = -0.32;
        const page = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.6, 0.05), paper);
        page.castShadow = true;
        doc.add(page);
        // Text lines
        for (let l = 0; l < 4; l++) {
          const line = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.025, 0.015), darkNavy);
          line.position.set(0, 0.18 - l * 0.08, 0.03);
          doc.add(line);
        }
        // Blue ink signature bar & red stamp
        const sig = new THREE.Mesh(
          new THREE.BoxGeometry(0.18, 0.03, 0.016),
          new THREE.MeshBasicMaterial({ color: 0x2563eb })
        );
        sig.position.set(-0.08, -0.17, 0.03);
        const stamp = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.02, 14), redSeal);
        stamp.rotation.x = Math.PI / 2;
        stamp.position.set(0.11, -0.17, 0.03);
        doc.add(sig, stamp);
        g.add(doc);

        // Sleek fountain pen resting diagonally
        const pen = new THREE.Group();
        pen.position.set(0.22, 0.32, 0.14);
        pen.rotation.z = -0.5;
        pen.rotation.x = 0.25;
        const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.52, 10), darkNavy);
        const nib = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.12, 10), gold);
        nib.position.y = -0.32;
        nib.rotation.x = Math.PI;
        const clip = new THREE.Mesh(new THREE.BoxGeometry(0.015, 0.14, 0.04), gold);
        clip.position.set(0.04, 0.1, 0);
        pen.add(barrel, nib, clip);
        g.add(pen);
        break;
      }
      case 'business_office': {
        // 7. Kinh doanh & Doanh nghiệp: Tòa nhà văn phòng kính hiện đại + Biểu đồ cột tăng trưởng 3D
        const tower = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.86, 0.32), darkNavy);
        tower.position.set(-0.14, 0.43, -0.04);
        tower.castShadow = true;
        g.add(tower);
        // Illuminated cyan glass window floors
        for (let fl = 0; fl < 4; fl++) {
          const strip = new THREE.Mesh(new THREE.BoxGeometry(0.355, 0.07, 0.335), hiVisCyan);
          strip.position.set(-0.14, 0.16 + fl * 0.19, -0.04);
          g.add(strip);
        }
        // 3D Growth Bar Chart next to office building
        const bars = [
          { x: 0.14, h: 0.22, c: 0x38bdf8 },
          { x: 0.25, h: 0.38, c: 0x22d3ee },
          { x: 0.36, h: 0.56, c: 0xf59e0b },
        ];
        bars.forEach((b) => {
          const bm = new THREE.Mesh(
            new THREE.BoxGeometry(0.085, b.h, 0.12),
            new THREE.MeshStandardMaterial({ color: b.c, emissive: b.c, emissiveIntensity: 0.35 })
          );
          bm.position.set(b.x, b.h / 2, 0.12);
          bm.castShadow = true;
          g.add(bm);
        });
        break;
      }
      case 'admin_docs': {
        // 8. Hành chính & Giấy tờ: Bộ hồ sơ hành chính + Thẻ CCCD (ảnh & chip vàng) + Con dấu cán gỗ đỏ
        const folder = new THREE.Mesh(
          new THREE.BoxGeometry(0.5, 0.12, 0.38),
          new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.45 })
        );
        folder.position.set(0, 0.06, -0.05);
        folder.castShadow = true;
        g.add(folder);

        // CCCD (Citizen ID card) angled cleanly
        const card = new THREE.Group();
        card.position.set(-0.1, 0.32, 0.04);
        card.rotation.x = -0.3;
        const cardBody = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.29, 0.03), paper);
        cardBody.castShadow = true;
        const photo = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.14, 0.035), uniformBlue);
        photo.position.set(-0.13, 0, 0.005);
        const chip = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.06, 0.036), gold);
        chip.position.set(0.12, 0.04, 0.005);
        card.add(cardBody, photo, chip);
        g.add(card);

        // Official Wooden Stamp (Con dấu)
        const stampBase = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.12, 0.08, 14), redSeal);
        stampBase.position.set(0.24, 0.16, 0.14);
        const stampHandle = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.065, 0.24, 12), wood);
        stampHandle.position.set(0.24, 0.32, 0.14);
        const stampKnob = new THREE.Mesh(new THREE.SphereGeometry(0.065, 10, 10), wood);
        stampKnob.position.set(0.24, 0.45, 0.14);
        g.add(stampBase, stampHandle, stampKnob);
        break;
      }
      case 'justice_gavel': {
        // 9. Hình sự & Tố tụng: Búa thẩm phán gỗ nâu bóng đai vàng trên đế + Cán cân công lý mini
        const soundBlock = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.23, 0.08, 16), wood);
        soundBlock.position.set(-0.14, 0.04, 0.1);
        g.add(soundBlock);

        const gavel = new THREE.Group();
        gavel.position.set(-0.12, 0.32, 0.1);
        gavel.rotation.z = -0.45;
        const gHead = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.34, 14), wood);
        gHead.rotation.z = Math.PI / 2;
        gHead.position.y = 0.16;
        gHead.castShadow = true;
        const gBand = new THREE.Mesh(new THREE.CylinderGeometry(0.102, 0.102, 0.08, 14), gold);
        gBand.rotation.z = Math.PI / 2;
        gBand.position.y = 0.16;
        const gHandle = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.038, 0.48, 10), wood);
        gHandle.position.y = -0.08;
        gavel.add(gHead, gBand, gHandle);
        g.add(gavel);

        // Mini Golden Scales beside Gavel
        const sc = new THREE.Group();
        sc.position.set(0.22, 0, -0.08);
        const sBase = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.13, 0.06, 12), gold);
        sBase.position.y = 0.03;
        const sPost = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.028, 0.62, 10), gold);
        sPost.position.y = 0.35;
        const sBeam = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.03, 0.03), gold);
        sBeam.position.y = 0.62;
        [-0.18, 0.18].forEach((px) => {
          const pan = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.04, 0.045, 12), gold);
          pan.position.set(px, 0.43, 0);
          const str = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.19, 6), gold);
          str.position.set(px, 0.52, 0);
          sc.add(pan, str);
        });
        sc.add(sBase, sPost, sBeam);
        g.add(sc);
        break;
      }
      case 'tax_calc': {
        // 10. Thuế: Máy tính cầm tay (màn hình LCD xanh + phím bấm) + Hóa đơn thuế + Chồng đồng tiền vàng
        const calc = new THREE.Group();
        calc.position.set(-0.14, 0.24, 0.05);
        calc.rotation.x = -0.4;
        const cBody = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.44, 0.06), darkNavy);
        cBody.castShadow = true;
        const lcd = new THREE.Mesh(
          new THREE.BoxGeometry(0.25, 0.1, 0.015),
          new THREE.MeshBasicMaterial({ color: 0x34d399 })
        );
        lcd.position.set(0, 0.13, 0.032);
        calc.add(cBody, lcd);
        for (let r = 0; r < 3; r++) {
          for (let c = 0; c < 3; c++) {
            const btn = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.045, 0.02), paper);
            btn.position.set(-0.08 + c * 0.08, -0.02 - r * 0.075, 0.032);
            calc.add(btn);
          }
        }
        g.add(calc);

        // Receipt / Tax Invoice behind
        const invoice = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.42, 0.025), paper);
        invoice.position.set(0.14, 0.34, -0.14);
        invoice.rotation.y = -0.2;
        g.add(invoice);

        // Stack of golden coins
        for (let k = 0; k < 5; k++) {
          const coin = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.04, 16), gold);
          coin.position.set(0.22, 0.02 + k * 0.045, 0.14);
          coin.castShadow = true;
          g.add(coin);
        }
        break;
      }
      default: {
        // 11. Bảo hiểm: Chiếc ô bảo vệ mở tán xanh cyan-navy + Thẻ bảo hiểm có dấu thập y tế
        const umb = new THREE.Group();
        umb.position.set(-0.08, 0, -0.04);
        const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.72, 8), steel);
        shaft.position.y = 0.36;
        const canopy = new THREE.Mesh(
          new THREE.SphereGeometry(0.38, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.45),
          new THREE.MeshStandardMaterial({ color: 0x0ea5e9, roughness: 0.3, metalness: 0.2, side: THREE.DoubleSide })
        );
        canopy.position.y = 0.56;
        canopy.castShadow = true;
        const tip = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.12, 8), gold);
        tip.position.y = 0.98;
        umb.add(shaft, canopy, tip);
        g.add(umb);

        // Insurance Card with medical/protection cross
        const card = new THREE.Group();
        card.position.set(0.22, 0.2, 0.16);
        card.rotation.y = -0.35;
        card.rotation.x = -0.2;
        const cardBase = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.22, 0.03), paper);
        const crossV = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.12, 0.036), hiVisCyan);
        const crossH = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.04, 0.036), hiVisCyan);
        card.add(cardBase, crossV, crossH);
        g.add(card);
      }
    }
    return g;
  }

  // --------------------------------------------------------------------------
  // ZONE 02: RAG LIBRARY (Glass Bookshelves + Floating Docs + Qdrant Vector Cube)
  // --------------------------------------------------------------------------
  _buildZoneRagLibrary() {
    const group = new THREE.Group();
    const [zx, , zz] = window.LegalWorldData.ZONES.rag.position;
    group.position.set(zx, 0, zz);

    // Podium
    const base = new THREE.Mesh(new THREE.BoxGeometry(10.2, 0.55, 8.6), this.mats.deepNavy);
    base.position.y = 0.27;
    base.receiveShadow = true;
    base.castShadow = true;
    group.add(base);

    const floor = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.12, 8.0), this.mats.softIce);
    floor.position.y = 0.6;
    floor.receiveShadow = true;
    group.add(floor);

    // Modern Glass Library Pavilion Frame
    const roof = new THREE.Mesh(new THREE.BoxGeometry(9.4, 0.42, 7.6), this.mats.marbleWhite);
    roof.position.y = 5.1;
    roof.castShadow = true;
    group.add(roof);

    const roofRim = new THREE.Mesh(new THREE.BoxGeometry(9.55, 0.12, 7.75), this.mats.cyanGlow);
    roofRim.position.y = 5.36;
    group.add(roofRim);

    // 4 Corner Steel Columns
    [[-4.2, -3.3], [4.2, -3.3], [-4.2, 3.3], [4.2, 3.3]].forEach(([px, pz]) => {
      const col = new THREE.Mesh(new THREE.BoxGeometry(0.38, 4.5, 0.38), this.mats.deepNavy);
      col.position.set(px, 2.85, pz);
      col.castShadow = true;
      group.add(col);
    });

    // Illuminated Legal Bookshelves (Left & Right wings)
    [-3.1, 3.1].forEach((bx) => {
      const shelfFrame = new THREE.Mesh(new THREE.BoxGeometry(1.1, 3.8, 5.2), this.mats.deepNavy);
      shelfFrame.position.set(bx, 2.55, -0.3);
      shelfFrame.castShadow = true;
      group.add(shelfFrame);

      // Glowing shelves rows
      for (let r = 0; r < 4; r++) {
        const bar = new THREE.Mesh(
          new THREE.BoxGeometry(1.18, 0.16, 4.8),
          r % 2 === 0 ? this.mats.cyanGlow : this.mats.legalGold
        );
        bar.position.set(bx, 1.3 + r * 0.85, -0.3);
        group.add(bar);
      }
    });

    // Central Floating Qdrant Vector Search Cube
    const cubeGroup = new THREE.Group();
    cubeGroup.position.set(0, 3.1, -0.2);

    const outerCube = new THREE.Mesh(
      new THREE.BoxGeometry(2.1, 2.1, 2.1),
      new THREE.MeshStandardMaterial({
        color: 0x22d3ee,
        emissive: 0x06b6d4,
        emissiveIntensity: 0.9,
        wireframe: true,
      })
    );
    cubeGroup.add(outerCube);

    const innerGlass = new THREE.Mesh(new THREE.BoxGeometry(1.55, 1.55, 1.55), this.mats.holoGlass);
    cubeGroup.add(innerGlass);

    // Vector points inside Qdrant cube
    for (let v = 0; v < 8; v++) {
      const pt = new THREE.Mesh(
        new THREE.SphereGeometry(0.11, 8, 8),
        v % 2 === 0 ? this.mats.legalGold : this.mats.cyanGlow
      );
      pt.position.set(
        (v & 1 ? 0.55 : -0.55),
        (v & 2 ? 0.55 : -0.55),
        (v & 4 ? 0.55 : -0.55)
      );
      cubeGroup.add(pt);
    }
    this.ragCube = cubeGroup;
    group.add(cubeGroup);

    // Floating holographic legal documents orbiting above the library
    for (let d = 0; d < 6; d++) {
      const ang = (d / 6) * Math.PI * 2;
      const docMesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.72, 0.95, 0.08),
        new THREE.MeshStandardMaterial({
          color: 0xe0f2fe,
          emissive: 0x0ea5e9,
          emissiveIntensity: 0.45,
          transparent: true,
          opacity: 0.9,
        })
      );
      docMesh.position.set(Math.cos(ang) * 3.4, 6.2 + (d % 2) * 0.5, Math.sin(ang) * 2.8);
      group.add(docMesh);
      this.ragDocs.push({ mesh: docMesh, angle: ang, baseY: 6.2 + (d % 2) * 0.5 });
    }

    // Mini Holographic Video Billboard in front of RAG Library
    const videoBoard = this._buildMiniVideoScreen('VIDEO 02 · RAG', 0x06b6d4);
    videoBoard.position.set(0, 1.9, 4.75);
    group.add(videoBoard);
    const vHit = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.7, 0.4), new THREE.MeshBasicMaterial({ visible: false }));
    vHit.position.set(0, 1.9, 4.75);
    group.add(vHit);
    this._registerInteractive(vHit, { type: 'video', videoId: 'video-02', zoneId: 'rag', label: 'Xem Video 02 — RAG Retrieval' });

    // Zone hitbox
    const hit = new THREE.Mesh(new THREE.BoxGeometry(10.2, 6.8, 8.6), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.y = 3.4;
    group.add(hit);
    this._registerInteractive(hit, { type: 'zone', zoneId: 'rag', label: 'Khu vực 02 — RAG Library' });

    this.scene.add(group);
    this.zoneGroups.rag = group;
    this.zoneAnchors.push({
      zoneId: 'rag',
      code: 'KHU VỰC 02',
      title: 'RAG Library',
      pos: new THREE.Vector3(zx, 7.8, zz),
      accent: '#22D3EE',
    });
  }

  // --------------------------------------------------------------------------
  // ZONE 03: AI AGENT CENTER (Neural Core + 4 Multi-Issue Network Branches)
  // --------------------------------------------------------------------------
  _buildZoneAgentCenter() {
    const group = new THREE.Group();
    const [zx, , zz] = window.LegalWorldData.ZONES.agent.position;
    group.position.set(zx, 0, zz);

    // Octagonal High-Tech Platform
    const base = new THREE.Mesh(new THREE.CylinderGeometry(5.8, 6.3, 0.55, 8), this.mats.deepNavy);
    base.position.y = 0.27;
    base.receiveShadow = true;
    base.castShadow = true;
    group.add(base);

    const floor = new THREE.Mesh(new THREE.CylinderGeometry(5.3, 5.4, 0.1, 8), this.mats.marbleWhite);
    floor.position.y = 0.58;
    floor.receiveShadow = true;
    group.add(floor);

    // Sleek futuristic arching fins
    for (let i = 0; i < 4; i++) {
      const ang = (i / 4) * Math.PI * 2 + Math.PI / 4;
      const fin = new THREE.Mesh(new THREE.BoxGeometry(0.32, 4.2, 1.3), this.mats.deepNavy);
      fin.position.set(Math.cos(ang) * 4.2, 2.7, Math.sin(ang) * 4.2);
      fin.rotation.y = -ang;
      fin.castShadow = true;
      group.add(fin);

      const finLight = new THREE.Mesh(new THREE.BoxGeometry(0.36, 3.6, 0.16), this.mats.cyanGlow);
      finLight.position.set(Math.cos(ang) * 3.7, 2.7, Math.sin(ang) * 3.7);
      finLight.rotation.y = -ang;
      group.add(finLight);
    }

    // Levitating AI Core + Counter-Rotating Gyroscopic Rings
    const coreGroup = new THREE.Group();
    coreGroup.position.y = 3.6;

    const coreIco = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.15, 1),
      new THREE.MeshStandardMaterial({
        color: 0x3b82f6,
        emissive: 0x1d4ed8,
        emissiveIntensity: 1.0,
        roughness: 0.15,
        metalness: 0.6,
      })
    );
    coreGroup.add(coreIco);
    this.agentCore = coreIco;

    const r1 = new THREE.Mesh(new THREE.TorusGeometry(1.85, 0.065, 10, 48), this.mats.cyanGlow);
    const r2 = new THREE.Mesh(new THREE.TorusGeometry(2.35, 0.055, 10, 48), this.mats.legalGold);
    r2.rotation.x = Math.PI / 2.2;
    coreGroup.add(r1, r2);
    this.agentRings = [r1, r2];
    group.add(coreGroup);

    // 4 Radiating 3D Network Branch Nodes (Labor Termination Multi-Issue Decomposition)
    const branches = window.LegalWorldData.AGENT_FEATURED_SCENARIO.branches;
    branches.forEach((br, idx) => {
      const ang = (idx / branches.length) * Math.PI * 2;
      const bx = Math.cos(ang) * 4.55;
      const bz = Math.sin(ang) * 4.55;
      const by = 4.9 + (idx % 2) * 0.55;

      const bCol = new THREE.Color(br.color);
      const node = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.48, 0),
        new THREE.MeshStandardMaterial({
          color: bCol,
          emissive: bCol,
          emissiveIntensity: 0.85,
          roughness: 0.2,
          metalness: 0.4,
        })
      );
      node.position.set(bx, by, bz);
      group.add(node);
      this.agentBranchNodes.push({ mesh: node, baseY: by, phase: idx * 1.1 });

      // Luminous neural connection beam from Core to Branch Node
      const start = new THREE.Vector3(0, 3.6, 0);
      const end = new THREE.Vector3(bx, by, bz);
      const dist = start.distanceTo(end);
      const beam = new THREE.Mesh(
        new THREE.CylinderGeometry(0.045, 0.045, dist, 6),
        new THREE.MeshBasicMaterial({ color: bCol, transparent: true, opacity: 0.72 })
      );
      beam.position.copy(start.clone().add(end).multiplyScalar(0.5));
      beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), end.clone().sub(start).normalize());
      group.add(beam);
    });

    // Mini Video Screen for Video 03
    const videoBoard = this._buildMiniVideoScreen('VIDEO 03 · AGENT', 0x3b82f6);
    videoBoard.position.set(-4.6, 1.9, 3.8);
    videoBoard.rotation.y = -Math.PI / 4;
    group.add(videoBoard);
    const vHit = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.7, 0.4), new THREE.MeshBasicMaterial({ visible: false }));
    vHit.position.copy(videoBoard.position);
    vHit.rotation.copy(videoBoard.rotation);
    group.add(vHit);
    this._registerInteractive(vHit, { type: 'video', videoId: 'video-03', zoneId: 'agent', label: 'Xem Video 03 — AI Agent' });

    // Zone hitbox
    const hit = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 5.6, 6.8, 8), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.y = 3.4;
    group.add(hit);
    this._registerInteractive(hit, { type: 'zone', zoneId: 'agent', label: 'Khu vực 03 — AI Agent Center' });

    this.scene.add(group);
    this.zoneGroups.agent = group;
    this.zoneAnchors.push({
      zoneId: 'agent',
      code: 'KHU VỰC 03',
      title: 'AI Agent Center',
      pos: new THREE.Vector3(zx, 7.6, zz),
      accent: '#60A5FA',
    });
  }

  // --------------------------------------------------------------------------
  // ZONE 04: CITATION VALIDATOR (Hero Verification Fortress + Golden Shield + Scanner)
  // --------------------------------------------------------------------------
  _buildZoneCitationValidator() {
    const group = new THREE.Group();
    const [zx, , zz] = window.LegalWorldData.ZONES.validator.position;
    group.position.set(zx, 0, zz);

    // High-security Hexagonal Fortress Platform
    const base = new THREE.Mesh(new THREE.CylinderGeometry(6.0, 6.5, 0.6, 6), this.mats.deepNavy);
    base.position.y = 0.3;
    base.receiveShadow = true;
    base.castShadow = true;
    group.add(base);

    const innerFloor = new THREE.Mesh(new THREE.CylinderGeometry(5.4, 5.5, 0.12, 6), this.mats.marbleWhite);
    innerFloor.position.y = 0.65;
    innerFloor.receiveShadow = true;
    group.add(innerFloor);

    // Dynamic Status Beacon Ring (default gold, reacts to live PASS/FAIL/UNVERIFIED!)
    this.validatorBeaconMat = new THREE.MeshStandardMaterial({
      color: 0xf59e0b,
      emissive: 0xd97706,
      emissiveIntensity: 1.4,
    });
    const beaconRing = new THREE.Mesh(new THREE.TorusGeometry(5.55, 0.12, 10, 48), this.validatorBeaconMat);
    beaconRing.rotation.x = Math.PI / 2;
    beaconRing.position.y = 0.72;
    group.add(beaconRing);

    // 6 Fortress Pillars with Gold Caps
    for (let i = 0; i < 6; i++) {
      const ang = (i / 6) * Math.PI * 2;
      const px = Math.cos(ang) * 4.55;
      const pz = Math.sin(ang) * 4.55;
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 3.8, 6), this.mats.deepNavy);
      col.position.set(px, 2.6, pz);
      col.castShadow = true;
      group.add(col);

      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.3, 0.25, 6), this.mats.legalGold);
      cap.position.set(px, 4.6, pz);
      group.add(cap);
    }

    // Dual Holographic Comparison Screens (Left: Claim | Right: Legal Evidence)
    [-2.45, 2.45].forEach((sx, idx) => {
      const scrGroup = new THREE.Group();
      scrGroup.position.set(sx, 2.55, 0);
      scrGroup.rotation.y = idx === 0 ? 0.35 : -0.35;

      const frame = new THREE.Mesh(new THREE.BoxGeometry(2.2, 2.6, 0.14), this.mats.deepNavy);
      scrGroup.add(frame);

      const glass = new THREE.Mesh(
        new THREE.PlaneGeometry(1.96, 2.32),
        new THREE.MeshBasicMaterial({
          color: idx === 0 ? 0x38bdf8 : 0x34d399,
          transparent: true,
          opacity: 0.42,
          side: THREE.DoubleSide,
        })
      );
      glass.position.z = 0.08;
      scrGroup.add(glass);

      // Faux text bars on screens
      for (let line = 0; line < 5; line++) {
        const bar = new THREE.Mesh(
          new THREE.BoxGeometry(1.4 - (line % 2) * 0.35, 0.1, 0.04),
          this.mats.marbleWhite
        );
        bar.position.set(-0.1, 0.72 - line * 0.35, 0.1);
        scrGroup.add(bar);
      }
      group.add(scrGroup);
    });

    // Central Floating Legal Document Tablet + Animated Verification Scanner Plane
    const docTablet = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1.9, 0.14), this.mats.marbleWhite);
    docTablet.position.set(0, 2.35, 0);
    docTablet.castShadow = true;
    group.add(docTablet);

    const scanner = new THREE.Mesh(
      new THREE.BoxGeometry(1.85, 0.07, 0.55),
      this.mats.cyanGlow
    );
    scanner.position.set(0, 2.35, 0);
    this.validatorScanner = scanner;
    group.add(scanner);

    // Iconic Floating Golden & Cyan Protective Shield crowning Zone 04
    const shieldShape = new THREE.Shape();
    shieldShape.moveTo(0, 1.4);
    shieldShape.lineTo(1.15, 0.95);
    shieldShape.lineTo(1.0, -0.25);
    shieldShape.quadraticCurveTo(0.85, -1.05, 0, -1.55);
    shieldShape.quadraticCurveTo(-0.85, -1.05, -1.0, -0.25);
    shieldShape.lineTo(-1.15, 0.95);
    shieldShape.closePath();

    const shieldGeo = new THREE.ExtrudeGeometry(shieldShape, {
      depth: 0.24,
      bevelEnabled: true,
      bevelThickness: 0.08,
      bevelSize: 0.07,
      bevelSegments: 2,
    });
    shieldGeo.center();

    const shieldGroup = new THREE.Group();
    shieldGroup.position.set(0, 6.2, 0);

    const shieldMesh = new THREE.Mesh(shieldGeo, this.mats.legalGold);
    shieldMesh.castShadow = true;
    shieldGroup.add(shieldMesh);

    // Inner glowing cyan emblem on shield
    const innerDiamond = new THREE.Mesh(new THREE.OctahedronGeometry(0.48, 0), this.mats.cyanGlow);
    innerDiamond.position.z = 0.24;
    shieldGroup.add(innerDiamond);

    this.validatorShield = shieldGroup;
    group.add(shieldGroup);

    // Mini Video Screen for Video 04
    const videoBoard = this._buildMiniVideoScreen('VIDEO 04 · VALIDATOR', 0xf59e0b);
    videoBoard.position.set(4.5, 1.9, 3.8);
    videoBoard.rotation.y = Math.PI / 4;
    group.add(videoBoard);
    const vHit = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.7, 0.4), new THREE.MeshBasicMaterial({ visible: false }));
    vHit.position.copy(videoBoard.position);
    vHit.rotation.copy(videoBoard.rotation);
    group.add(vHit);
    this._registerInteractive(vHit, { type: 'video', videoId: 'video-04', zoneId: 'validator', label: 'Xem Video 04 — Citation Validator' });

    // Zone hitbox
    const hit = new THREE.Mesh(new THREE.CylinderGeometry(5.8, 5.8, 7.6, 6), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.y = 3.8;
    group.add(hit);
    this._registerInteractive(hit, { type: 'zone', zoneId: 'validator', label: 'Khu vực 04 — Citation Validator' });

    this.scene.add(group);
    this.zoneGroups.validator = group;
    this.zoneAnchors.push({
      zoneId: 'validator',
      code: 'KHU VỰC 04 · TRỌNG TÂM',
      title: 'Citation Validator',
      pos: new THREE.Vector3(zx, 8.6, zz),
      accent: '#F59E0B',
    });
  }

  // --------------------------------------------------------------------------
  // ZONE 05: DEMO ARENA (Grand Presentation Stage + Giant Curved Screen + 3 Satellites)
  // --------------------------------------------------------------------------
  _buildZoneDemoArena() {
    const group = new THREE.Group();
    const [zx, , zz] = window.LegalWorldData.ZONES.arena.position;
    group.position.set(zx, 0, zz);

    // Circular Amphitheater Stage
    const stage1 = new THREE.Mesh(new THREE.CylinderGeometry(6.8, 7.3, 0.5, 32), this.mats.deepNavy);
    stage1.position.y = 0.25;
    stage1.receiveShadow = true;
    group.add(stage1);

    const stage2 = new THREE.Mesh(new THREE.CylinderGeometry(5.2, 5.5, 0.45, 32), this.mats.marbleWhite);
    stage2.position.y = 0.7;
    stage2.receiveShadow = true;
    group.add(stage2);

    const stageRing = new THREE.Mesh(
      new THREE.TorusGeometry(5.35, 0.1, 10, 48),
      new THREE.MeshBasicMaterial({ color: 0x34d399 })
    );
    stageRing.rotation.x = Math.PI / 2;
    stageRing.position.y = 0.94;
    group.add(stageRing);

    // Giant Curved Cinema Screen at rear of stage
    const screenCanvas = document.createElement('canvas');
    screenCanvas.width = 1024;
    screenCanvas.height = 512;
    const ctx = screenCanvas.getContext('2d');
    const grad = ctx.createLinearGradient(0, 0, 1024, 512);
    grad.addColorStop(0, '#071A38');
    grad.addColorStop(0.5, '#0F3264');
    grad.addColorStop(1, '#083344');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1024, 512);

    // Subtle tech grid lines
    ctx.strokeStyle = 'rgba(34,211,238,0.16)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1024; x += 64) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 512); ctx.stroke();
    }
    for (let y = 0; y < 512; y += 64) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke();
    }

    // Screen Typography
    ctx.fillStyle = '#22D3EE';
    ctx.font = 'bold 28px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('DEMO ARENA · LIVE THESIS SHOWCASE', 512, 130);

    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 62px sans-serif';
    ctx.fillText('LEGAL AI ASSISTANT', 512, 225);

    ctx.fillStyle = '#FBBF24';
    ctx.font = '600 30px sans-serif';
    ctx.fillText('RAG  →  MULTI-AGENT  →  CITATION VALIDATOR', 512, 295);

    // Play pill visual
    ctx.fillStyle = 'rgba(34,211,238,0.22)';
    ctx.strokeStyle = '#22D3EE';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.roundRect(352, 345, 320, 74, 37);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 28px sans-serif';
    ctx.fillText('▶  CHẠY DEMO TRỰC TIẾP', 512, 392);

    const screenTex = new THREE.CanvasTexture(screenCanvas);
    const screenFrame = new THREE.Mesh(new THREE.BoxGeometry(8.6, 4.5, 0.36), this.mats.deepNavy);
    screenFrame.position.set(0, 3.6, -2.5);
    screenFrame.castShadow = true;
    group.add(screenFrame);

    const screenDisplay = new THREE.Mesh(
      new THREE.PlaneGeometry(8.1, 4.05),
      new THREE.MeshBasicMaterial({ map: screenTex })
    );
    screenDisplay.position.set(0, 3.6, -2.3);
    group.add(screenDisplay);

    // Orbiting Trio Satellites (RAG + Agent + Validator) around the stage
    const satGroup = new THREE.Group();
    satGroup.position.set(0, 4.2, 0.6);
    const satSpecs = [
      { ang: 0, color: 0x22d3ee, geom: new THREE.BoxGeometry(0.65, 0.65, 0.65) }, // RAG
      { ang: (Math.PI * 2) / 3, color: 0x60a5fa, geom: new THREE.IcosahedronGeometry(0.48, 0) }, // Agent
      { ang: (Math.PI * 4) / 3, color: 0xf59e0b, geom: new THREE.OctahedronGeometry(0.5, 0) }, // Validator
    ];
    satSpecs.forEach((s) => {
      const m = new THREE.Mesh(
        s.geom,
        new THREE.MeshStandardMaterial({
          color: s.color,
          emissive: s.color,
          emissiveIntensity: 0.9,
          roughness: 0.2,
          metalness: 0.5,
        })
      );
      m.position.set(Math.cos(s.ang) * 3.8, 0, Math.sin(s.ang) * 2.1);
      satGroup.add(m);
    });
    this.arenaSatellites = satGroup;
    group.add(satGroup);

    // Presenter Podium in center front
    const podium = new THREE.Mesh(new THREE.BoxGeometry(1.0, 1.25, 0.7), this.mats.deepNavy);
    podium.position.set(0, 1.5, 1.8);
    podium.castShadow = true;
    group.add(podium);

    const podiumGlow = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.08, 0.5), this.mats.cyanGlow);
    podiumGlow.position.set(0, 2.15, 1.8);
    group.add(podiumGlow);

    // Zone hitbox
    const hit = new THREE.Mesh(new THREE.CylinderGeometry(6.6, 6.6, 6.5, 16), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.y = 3.2;
    group.add(hit);
    this._registerInteractive(hit, { type: 'zone', zoneId: 'arena', label: 'Khu vực 05 — Demo Arena' });

    this.scene.add(group);
    this.zoneGroups.arena = group;
    this.zoneAnchors.push({
      zoneId: 'arena',
      code: 'KHU VỰC 05',
      title: 'Demo Arena',
      pos: new THREE.Vector3(zx, 7.2, zz),
      accent: '#34D399',
    });
  }

  _buildMiniVideoScreen(caption, accentHex) {
    const g = new THREE.Group();
    const stand = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.25, 1.1, 8), this.mats.deepNavy);
    stand.position.y = -0.9;
    g.add(stand);

    const frame = new THREE.Mesh(new THREE.BoxGeometry(2.5, 1.5, 0.14), this.mats.deepNavy);
    g.add(frame);

    const c = document.createElement('canvas');
    c.width = 512;
    c.height = 288;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#07142b';
    ctx.fillRect(0, 0, 512, 288);
    const hex = '#' + accentHex.toString(16).padStart(6, '0');
    ctx.strokeStyle = hex;
    ctx.lineWidth = 8;
    ctx.strokeRect(10, 10, 492, 268);

    // Play triangle
    ctx.fillStyle = hex;
    ctx.beginPath();
    ctx.arc(256, 122, 46, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#07142b';
    ctx.beginPath();
    ctx.moveTo(242, 100);
    ctx.lineTo(282, 122);
    ctx.lineTo(242, 144);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = '#F8FAFC';
    ctx.font = 'bold 28px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(caption, 256, 224);

    const screen = new THREE.Mesh(
      new THREE.PlaneGeometry(2.3, 1.3),
      new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c) })
    );
    screen.position.z = 0.08;
    g.add(screen);
    return g;
  }

  // --------------------------------------------------------------------------
  // 3D AI ASSISTANT GUIDE CHARACTER (Sleek Futuristic Tech Mentor)
  // Supports: idle, greeting, pointing, walking, explaining
  // --------------------------------------------------------------------------
  _buildAIAssistant() {
    const root = new THREE.Group();
    root.position.copy(this.aiAgent.pos);

    // Hover propulsion energy ring at feet
    const baseRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.62, 0.055, 8, 28),
      this.mats.cyanGlow
    );
    baseRing.rotation.x = Math.PI / 2;
    baseRing.position.y = 0.25;
    root.add(baseRing);

    // Articulated upper body group (bobs gently)
    const bodyGroup = new THREE.Group();
    bodyGroup.position.y = 0.65;

    // Tapered sleek futuristic torso (Porcelain white + Navy core)
    const lowerTorso = new THREE.Mesh(
      new THREE.CylinderGeometry(0.42, 0.22, 0.85, 16),
      this.mats.deepNavy
    );
    lowerTorso.position.y = 0.42;
    lowerTorso.castShadow = true;
    bodyGroup.add(lowerTorso);

    const chest = new THREE.Mesh(
      new THREE.CylinderGeometry(0.52, 0.42, 0.72, 16),
      this.mats.marbleWhite
    );
    chest.position.y = 1.15;
    chest.castShadow = true;
    bodyGroup.add(chest);

    // Chest Legal-Tech Cyan Core Emblem
    const chestCore = new THREE.Mesh(new THREE.OctahedronGeometry(0.15, 0), this.mats.cyanGlow);
    chestCore.position.set(0, 1.18, 0.48);
    bodyGroup.add(chestCore);

    // Gold Shoulder Collar
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.05, 8, 24), this.mats.legalGold);
    collar.rotation.x = Math.PI / 2;
    collar.position.y = 1.52;
    bodyGroup.add(collar);

    // Head Group
    const headGroup = new THREE.Group();
    headGroup.position.y = 1.92;

    const headShell = new THREE.Mesh(new THREE.SphereGeometry(0.42, 20, 18), this.mats.marbleWhite);
    headShell.scale.set(1.0, 1.06, 0.96);
    headShell.castShadow = true;
    headGroup.add(headShell);

    // Futuristic curved dark navy visor + glowing cyan eyes
    const visor = new THREE.Mesh(
      new THREE.SphereGeometry(0.37, 16, 12, -Math.PI / 3, (Math.PI * 2) / 3, Math.PI / 3.2, Math.PI / 3.2),
      this.mats.deepNavy
    );
    visor.position.z = 0.08;
    headGroup.add(visor);

    [-0.13, 0.13].forEach((ex) => {
      const eye = new THREE.Mesh(new THREE.CapsuleGeometry(0.035, 0.06, 4, 8), this.mats.cyanGlow);
      eye.rotation.z = Math.PI / 2;
      eye.position.set(ex, 0.02, 0.41);
      headGroup.add(eye);
    });

    // Floating Golden AI Halo Crown
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.035, 8, 24), this.mats.legalGold);
    halo.rotation.x = Math.PI / 2;
    halo.position.y = 0.56;
    headGroup.add(halo);

    bodyGroup.add(headGroup);

    // Articulated Left Arm
    const leftArm = new THREE.Group();
    leftArm.position.set(-0.62, 1.38, 0);
    const lUpper = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.52, 6, 10), this.mats.marbleWhite);
    lUpper.position.y = -0.32;
    lUpper.castShadow = true;
    const lHand = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 10), this.mats.cyanGlow);
    lHand.position.y = -0.68;
    leftArm.add(lUpper, lHand);
    bodyGroup.add(leftArm);

    // Articulated Right Arm
    const rightArm = new THREE.Group();
    rightArm.position.set(0.62, 1.38, 0);
    const rUpper = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.52, 6, 10), this.mats.marbleWhite);
    rUpper.position.y = -0.32;
    rUpper.castShadow = true;
    const rHand = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 10), this.mats.cyanGlow);
    rHand.position.y = -0.68;
    rightArm.add(rUpper, rHand);
    bodyGroup.add(rightArm);

    // Floating Holographic Explanation Tablet (visible during 'explaining')
    const tablet = new THREE.Mesh(
      new THREE.BoxGeometry(0.85, 0.55, 0.05),
      new THREE.MeshBasicMaterial({ color: 0x22d3ee, transparent: true, opacity: 0.72 })
    );
    tablet.position.set(0, 1.15, 0.95);
    tablet.rotation.x = -0.35;
    tablet.visible = false;
    bodyGroup.add(tablet);

    root.add(bodyGroup);

    // Click hitbox for AI Assistant
    const aHit = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, 3.0, 10), new THREE.MeshBasicMaterial({ visible: false }));
    aHit.position.y = 1.5;
    root.add(aHit);
    this._registerInteractive(aHit, { type: 'agent-guide', label: 'Trợ lý Hướng dẫn AI 3D' });

    this.scene.add(root);
    this.aiAgent.group = root;
    this.aiAgent.body = bodyGroup;
    this.aiAgent.head = headGroup;
    this.aiAgent.halo = halo;
    this.aiAgent.leftArm = leftArm;
    this.aiAgent.rightArm = rightArm;
    this.aiAgent.tablet = tablet;
    this.aiAgent.baseRing = baseRing;
  }

  // --------------------------------------------------------------------------
  // PUBLIC API FOR CONTROLLER
  // --------------------------------------------------------------------------
  focusDomain(domainId) {
    this.activeDomainId = domainId;
    Object.entries(this.domainPedestals).forEach(([id, info]) => {
      const isSelected = id === domainId;
      info.trimMat.emissiveIntensity = isSelected ? 2.6 : 1.15;
      info.baseHaloMat.opacity = isSelected ? 0.95 : 0.42;
      info.focusBeamMat.opacity = isSelected ? 0.2 : 0.0;
    });

    const ped = this.domainPedestals[domainId];
    if (ped) {
      const [zx, , zz] = window.LegalWorldData.ZONES.discovery.position;
      const outX = Math.cos(ped.ang);
      const outZ = Math.sin(ped.ang);
      this.cameraAnim = {
        startPos: this.camera.position.clone(),
        endPos: new THREE.Vector3(ped.worldPos.x + outX * 6.8, 6.2, ped.worldPos.z + outZ * 6.8),
        startTarget: this.controls.target.clone(),
        endTarget: new THREE.Vector3(ped.worldPos.x, 1.4, ped.worldPos.z),
        progress: 0,
        duration: 1.05,
      };
    }
  }

  focusZone(zoneId, customAgentAnim = null) {
    const zone = window.LegalWorldData.ZONES[zoneId];
    if (!zone) return;
    this.activeZoneId = zoneId;

    // Smooth camera fly-to
    this.cameraAnim = {
      startPos: this.camera.position.clone(),
      endPos: new THREE.Vector3(...zone.cameraPos),
      startTarget: this.controls.target.clone(),
      endTarget: new THREE.Vector3(...zone.target),
      progress: 0,
      duration: 1.25,
    };

    // Walk AI Assistant to the zone and transition to pointing/greeting/explaining
    if (zone.agentPos) {
      this.aiAgent.targetPos.set(...zone.agentPos);
      this.aiAgent.lookTarget.set(...zone.target);
      this.aiAgent.nextState = customAgentAnim || (zoneId === 'overview' ? 'greeting' : 'pointing');
      const dist = this.aiAgent.pos.distanceTo(this.aiAgent.targetPos);
      if (dist > 0.6) {
        this.setAgentAnimation('walking');
      } else {
        this.setAgentAnimation(this.aiAgent.nextState);
      }
    }

    this._updateActiveLabelClass();
  }

  setAgentAnimation(animName) {
    const valid = ['idle', 'greeting', 'pointing', 'walking', 'explaining'];
    const next = valid.includes(animName) ? animName : 'idle';
    this.aiAgent.state = next;
    this.aiAgent.stateTimer = 0;
    if (this.aiAgent.tablet) {
      this.aiAgent.tablet.visible = next === 'explaining';
    }
    if (this.callbacks.onAgentAnimChange) {
      this.callbacks.onAgentAnimChange(next);
    }
  }

  setValidatorStatus(status) {
    if (!this.validatorBeaconMat) return;
    const s = String(status || '').toUpperCase();
    if (s === 'PASS') {
      this.validatorBeaconMat.color.setHex(0x10b981);
      this.validatorBeaconMat.emissive.setHex(0x059669);
    } else if (s === 'FAIL') {
      this.validatorBeaconMat.color.setHex(0xef4444);
      this.validatorBeaconMat.emissive.setHex(0xdc2626);
    } else {
      this.validatorBeaconMat.color.setHex(0xf59e0b);
      this.validatorBeaconMat.emissive.setHex(0xd97706);
    }
  }

  zoom(deltaFactor) {
    if (!this.camera || !this.controls) return;
    const dir = this.camera.position.clone().sub(this.controls.target);
    const nextLen = THREE.MathUtils.clamp(dir.length() * deltaFactor, this.controls.minDistance, this.controls.maxDistance);
    dir.setLength(nextLen);
    this.camera.position.copy(this.controls.target).add(dir);
    this.controls.update();
  }

  setPaused(isPaused) {
    this.paused = isPaused;
  }

  // --------------------------------------------------------------------------
  // FLOATING 2D LABELS PROJECTED FROM 3D WORLD
  // --------------------------------------------------------------------------
  _createLabelsDOM() {
    if (!this.labelsContainer) return;
    this.labelsContainer.innerHTML = '';
    this.labelElements = this.zoneAnchors.map((anchor) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'world-3d-label';
      btn.dataset.zoneId = anchor.zoneId;
      btn.innerHTML = `
        <span class="world-3d-label-dot" style="background:${anchor.accent};box-shadow:0 0 10px ${anchor.accent}"></span>
        <span class="world-3d-label-text">
          <span class="world-3d-label-code">${anchor.code}</span>
          <span class="world-3d-label-title">${anchor.title}</span>
        </span>
      `;
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (this.callbacks.onSelectZone) this.callbacks.onSelectZone(anchor.zoneId);
      });
      this.labelsContainer.appendChild(btn);
      return { anchor, el: btn };
    });
    this._updateActiveLabelClass();
  }

  _updateActiveLabelClass() {
    if (!this.labelElements) return;
    this.labelElements.forEach(({ anchor, el }) => {
      el.classList.toggle('is-active', anchor.zoneId === this.activeZoneId);
    });
  }

  _updateLabelsProjection() {
    if (!this.labelElements || !this.camera || !this.renderer) return;
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    const v = new THREE.Vector3();

    this.labelElements.forEach(({ anchor, el }) => {
      v.copy(anchor.pos).project(this.camera);
      const visible = v.z < 1 && v.x >= -1.15 && v.x <= 1.15 && v.y >= -1.15 && v.y <= 1.15;
      if (!visible) {
        el.style.opacity = '0';
        el.style.pointerEvents = 'none';
        return;
      }
      const x = (v.x * 0.5 + 0.5) * width;
      const y = (-v.y * 0.5 + 0.5) * height;
      el.style.opacity = '1';
      el.style.pointerEvents = 'auto';
      el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) translate(-50%, -50%)`;
    });
  }

  // --------------------------------------------------------------------------
  // POINTER / RAYCASTING INTERACTION
  // --------------------------------------------------------------------------
  _updatePointerNDC(event) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  }

  _onPointerMove(event) {
    this._updatePointerNDC(event);
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(this.interactiveMeshes, false);

    if (hits.length > 0) {
      const obj = hits[0].object;
      this.hoveredObject = obj;
      this.renderer.domElement.style.cursor = 'pointer';
      if (this.callbacks.onHover) {
        this.callbacks.onHover(obj.userData.label || '', event.clientX, event.clientY);
      }
    } else {
      if (this.hoveredObject) {
        this.hoveredObject = null;
        this.renderer.domElement.style.cursor = 'grab';
        if (this.callbacks.onHover) this.callbacks.onHover('', 0, 0);
      }
    }
  }

  _onPointerDown(event) {
    this.pointerDownPos = { x: event.clientX, y: event.clientY };
    // Cancel camera auto-flight if user manually grabs the orbit view
    if (this.cameraAnim) this.cameraAnim = null;
  }

  _onPointerUp(event) {
    const dx = event.clientX - this.pointerDownPos.x;
    const dy = event.clientY - this.pointerDownPos.y;
    if (Math.hypot(dx, dy) > 6) return; // User was dragging to orbit

    this._updatePointerNDC(event);
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(this.interactiveMeshes, false);
    if (!hits.length) return;

    const meta = hits[0].object.userData;
    if (meta.type === 'domain' && this.callbacks.onSelectDomain) {
      this.callbacks.onSelectDomain(meta.domainId);
    } else if (meta.type === 'video' && this.callbacks.onOpenVideo) {
      this.callbacks.onOpenVideo(meta.videoId);
    } else if (meta.type === 'agent-guide' && this.callbacks.onClickAgent) {
      this.callbacks.onClickAgent();
    } else if (meta.type === 'zone' && this.callbacks.onSelectZone) {
      this.callbacks.onSelectZone(meta.zoneId);
    }
  }

  _onResize() {
    if (!this.renderer || !this.camera || !this.container) return;
    const w = this.container.clientWidth || window.innerWidth;
    const h = this.container.clientHeight || window.innerHeight;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    if (this.composer) this.composer.setSize(w, h);
    if (this.bloomPass) this.bloomPass.setSize(w, h);
  }

  // --------------------------------------------------------------------------
  // MAIN ANIMATION LOOP
  // --------------------------------------------------------------------------
  _animate() {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(this._animate);
    if (this.paused) return;

    const dt = Math.min(this.clock.getDelta(), 0.05);
    const t = this.clock.elapsedTime;

    // 1. Camera smooth fly-to transition
    if (this.cameraAnim) {
      this.cameraAnim.progress += dt / this.cameraAnim.duration;
      const p = Math.min(this.cameraAnim.progress, 1);
      // Cubic ease in-out
      const ease = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      this.camera.position.lerpVectors(this.cameraAnim.startPos, this.cameraAnim.endPos, ease);
      this.controls.target.lerpVectors(this.cameraAnim.startTarget, this.cameraAnim.endTarget, ease);
      if (p >= 1) this.cameraAnim = null;
    }

    this.controls.update();

    // 2. Central Citadel Animations
    if (this.scalesBeam) {
      this.scalesBeam.rotation.z = Math.sin(t * 1.1) * 0.07;
      this.scalesBeam.rotation.y = t * 0.28;
    }
    if (this.centralRing) {
      this.centralRing.rotation.z = t * 0.35;
    }

    // 3. Legal Discovery 11 Realistic Models gentle turntable + orbiting mystical sparks
    for (let i = 0; i < this.domainMeshes.length; i++) {
      const dm = this.domainMeshes[i];
      dm.mesh.position.y = dm.baseY;
      dm.mesh.rotation.y = t * 0.35 + dm.phase;
      if (dm.spark) {
        const sAng = t * 1.1 + dm.phase;
        dm.spark.position.set(Math.cos(sAng) * 0.56, 0.82 + Math.sin(t * 2 + dm.phase) * 0.08, Math.sin(sAng) * 0.56);
      }
    }
    if (this.centralEnergyOrb) {
      const pScale = 1 + Math.sin(t * 2.4) * 0.1;
      this.centralEnergyOrb.scale.setScalar(pScale);
    }
    for (let i = 0; i < this.volumetricBeams.length; i++) {
      const vb = this.volumetricBeams[i];
      vb.mesh.material.opacity = vb.baseOpacity * (0.85 + Math.sin(t * 1.6 + i) * 0.15);
    }

    // 4. RAG Library Qdrant Cube & Orbiting Legal Docs
    if (this.ragCube) {
      this.ragCube.rotation.y = t * 0.55;
      this.ragCube.rotation.x = Math.sin(t * 0.7) * 0.18;
    }
    for (let i = 0; i < this.ragDocs.length; i++) {
      const d = this.ragDocs[i];
      const ang = d.angle + t * 0.22;
      d.mesh.position.x = Math.cos(ang) * 3.4;
      d.mesh.position.z = Math.sin(ang) * 2.8;
      d.mesh.position.y = d.baseY + Math.sin(t * 2.2 + i) * 0.18;
      d.mesh.rotation.y = -ang;
    }

    // 5. AI Agent Center Neural Core & Branch Nodes
    if (this.agentCore) {
      this.agentCore.rotation.y = t * 0.65;
      this.agentCore.rotation.x = t * 0.35;
    }
    if (this.agentRings.length === 2) {
      this.agentRings[0].rotation.y = t * 1.05;
      this.agentRings[0].rotation.x = Math.sin(t * 0.6) * 0.5;
      this.agentRings[1].rotation.z = -t * 0.85;
    }
    for (let i = 0; i < this.agentBranchNodes.length; i++) {
      const bn = this.agentBranchNodes[i];
      bn.mesh.position.y = bn.baseY + Math.sin(t * 2.5 + bn.phase) * 0.16;
      bn.mesh.rotation.y = t * 1.1;
    }

    // 6. Citation Validator Shield & Verification Laser Scanner
    if (this.validatorShield) {
      this.validatorShield.rotation.y = Math.sin(t * 0.85) * 0.45;
      this.validatorShield.position.y = 6.25 + Math.sin(t * 1.8) * 0.16;
    }
    if (this.validatorScanner) {
      this.validatorScanner.position.y = 2.35 + Math.sin(t * 2.6) * 0.85;
    }

    // 7. Demo Arena Orbiting Satellites
    if (this.arenaSatellites) {
      this.arenaSatellites.rotation.y = t * 0.48;
    }

    // 8. Data Packets flowing along campus walkways
    for (let i = 0; i < this.dataPackets.length; i++) {
      const dp = this.dataPackets[i];
      dp.t = (dp.t + dt * dp.speed) % 1;
      dp.mesh.position.lerpVectors(dp.start, dp.end, dp.t);
    }

    // 9. Ambient mystical light motes & starfield slow drift
    if (this.ambientParticles) {
      this.ambientParticles.rotation.y = t * 0.022;
      this.ambientParticles.position.y = Math.sin(t * 0.4) * 0.35;
    }
    if (this.starDustParticles) {
      this.starDustParticles.rotation.y = -t * 0.008;
    }

    // 10. 3D AI Assistant Character Movement & Procedural Animations
    this._updateAIAssistant(dt, t);

    // 11. Render (Selective Bloom Composer when available) & Project 2D Labels
    if (this.composer) {
      this.composer.render();
    } else {
      this.renderer.render(this.scene, this.camera);
    }
    this._updateLabelsProjection();
  }

  _updateAIAssistant(dt, t) {
    const a = this.aiAgent;
    if (!a.group) return;
    a.stateTimer += dt;

    // Smooth locomotion when walking to target zone
    const dist = a.pos.distanceTo(a.targetPos);
    if (dist > 0.18) {
      const step = Math.min(dist, dt * 8.5);
      const dir = a.targetPos.clone().sub(a.pos).normalize();
      a.pos.addScaledVector(dir, step);
      a.group.position.copy(a.pos);

      // Face movement direction
      const targetYaw = Math.atan2(dir.x, dir.z);
      a.group.rotation.y = THREE.MathUtils.lerp(a.group.rotation.y, targetYaw, dt * 6);

      // Walking hover bob + subtle forward tilt
      a.body.position.y = 0.72 + Math.abs(Math.sin(t * 9.0)) * 0.14;
      a.body.rotation.x = 0.14;
      a.leftArm.rotation.x = Math.sin(t * 9.0) * 0.45;
      a.rightArm.rotation.x = -Math.sin(t * 9.0) * 0.45;
      a.leftArm.rotation.z = 0.08;
      a.rightArm.rotation.z = -0.08;
    } else {
      // Arrived -> transition from walking to nextState
      if (a.state === 'walking') {
        this.setAgentAnimation(a.nextState || 'pointing');
      }

      // Face camera gently or zone target
      const lookDir = this.camera.position.clone().sub(a.pos);
      const desiredYaw = Math.atan2(lookDir.x, lookDir.z);
      a.group.rotation.y = THREE.MathUtils.lerp(a.group.rotation.y, desiredYaw, dt * 3.2);
      a.body.rotation.x = THREE.MathUtils.lerp(a.body.rotation.x, 0, dt * 5);

      // Hover idle height
      a.body.position.y = 0.68 + Math.sin(t * 2.6) * 0.1;

      if (a.state === 'greeting') {
        // Right arm waves warmly
        a.rightArm.rotation.z = THREE.MathUtils.lerp(a.rightArm.rotation.z, -2.35 + Math.sin(t * 8.5) * 0.35, dt * 10);
        a.rightArm.rotation.x = THREE.MathUtils.lerp(a.rightArm.rotation.x, -0.25, dt * 8);
        a.leftArm.rotation.z = THREE.MathUtils.lerp(a.leftArm.rotation.z, 0.15, dt * 6);
        a.leftArm.rotation.x = THREE.MathUtils.lerp(a.leftArm.rotation.x, 0, dt * 6);
        a.head.rotation.z = Math.sin(t * 3.0) * 0.12;
        if (a.stateTimer > 5.0) this.setAgentAnimation('idle');
      } else if (a.state === 'pointing') {
        // Right arm extends cleanly outward pointing at the zone
        a.rightArm.rotation.x = THREE.MathUtils.lerp(a.rightArm.rotation.x, -1.25, dt * 7);
        a.rightArm.rotation.z = THREE.MathUtils.lerp(a.rightArm.rotation.z, -0.55, dt * 7);
        a.leftArm.rotation.x = THREE.MathUtils.lerp(a.leftArm.rotation.x, 0.12, dt * 6);
        a.leftArm.rotation.z = THREE.MathUtils.lerp(a.leftArm.rotation.z, 0.18, dt * 6);
        a.head.rotation.y = Math.sin(t * 1.4) * 0.18;
        a.head.rotation.z = THREE.MathUtils.lerp(a.head.rotation.z, 0, dt * 6);
      } else if (a.state === 'explaining') {
        // Dual-hand presentation gesture + pulsing holographic tablet
        a.leftArm.rotation.x = THREE.MathUtils.lerp(a.leftArm.rotation.x, -0.85 + Math.sin(t * 4.2) * 0.18, dt * 8);
        a.rightArm.rotation.x = THREE.MathUtils.lerp(a.rightArm.rotation.x, -0.85 - Math.sin(t * 4.2) * 0.18, dt * 8);
        a.leftArm.rotation.z = THREE.MathUtils.lerp(a.leftArm.rotation.z, -0.22, dt * 6);
        a.rightArm.rotation.z = THREE.MathUtils.lerp(a.rightArm.rotation.z, 0.22, dt * 6);
        a.head.rotation.y = Math.sin(t * 2.0) * 0.15;
        if (a.tablet) {
          a.tablet.position.y = 1.15 + Math.sin(t * 3.5) * 0.05;
        }
      } else {
        // Idle calm posture
        a.leftArm.rotation.x = THREE.MathUtils.lerp(a.leftArm.rotation.x, Math.sin(t * 1.4) * 0.08, dt * 5);
        a.rightArm.rotation.x = THREE.MathUtils.lerp(a.rightArm.rotation.x, -Math.sin(t * 1.4) * 0.08, dt * 5);
        a.leftArm.rotation.z = THREE.MathUtils.lerp(a.leftArm.rotation.z, 0.14, dt * 5);
        a.rightArm.rotation.z = THREE.MathUtils.lerp(a.rightArm.rotation.z, -0.14, dt * 5);
        a.head.rotation.y = Math.sin(t * 0.9) * 0.22;
        a.head.rotation.z = THREE.MathUtils.lerp(a.head.rotation.z, 0, dt * 5);
      }
    }

    // Halo & base propulsion ring rotation
    if (a.halo) a.halo.rotation.z = t * 1.2;
    if (a.baseRing) a.baseRing.rotation.z = -t * 1.8;
  }

  dispose() {
    this.disposed = true;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    window.removeEventListener('resize', this._onResize);
    if (this.renderer && this.renderer.domElement) {
      this.renderer.domElement.removeEventListener('pointermove', this._onPointerMove);
      this.renderer.domElement.removeEventListener('pointerdown', this._onPointerDown);
      this.renderer.domElement.removeEventListener('pointerup', this._onPointerUp);
    }
    if (this.controls) this.controls.dispose();
    if (this.renderer) this.renderer.dispose();
  }
}
