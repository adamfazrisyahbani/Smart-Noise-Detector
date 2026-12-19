import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { COMPONENT_METADATA } from "./componentsMetadata.js";
import { computeNonOverlappingLabels } from "./labelLayout.js";

const DEFAULT_MODEL_URL = "/assets/models/cnms-device.glb";

const PRESET_VIEWS = {
  perspective: {
    pos: new THREE.Vector3(0.145, 0.082, 0.195),
    target: new THREE.Vector3(0, 0, 0),
  },
  front: {
    pos: new THREE.Vector3(0, 0.004, 0.225),
    target: new THREE.Vector3(0, 0, 0),
  },
  back: {
    pos: new THREE.Vector3(0, 0.004, -0.235),
    target: new THREE.Vector3(0, 0, 0),
  },
  side: {
    pos: new THREE.Vector3(0.225, 0.012, 0.015),
    target: new THREE.Vector3(0, 0, 0),
  },
  top: {
    pos: new THREE.Vector3(0, 0.235, 0.025),
    target: new THREE.Vector3(0, 0, 0),
  },
  exploded: {
    pos: new THREE.Vector3(0.195, 0.078, 0.215),
    target: new THREE.Vector3(0, 0, 0.008),
  },
  internal: {
    pos: new THREE.Vector3(0.115, 0.055, 0.165),
    target: new THREE.Vector3(0, 0.002, 0.002),
  },
};

export class ProductViewer3D {
  /**
   * @param {HTMLElement} mountEl Kontainer DOM tempat kanvas & overlay label dipasang
   * @param {Object} options
   * @param {string} [options.modelUrl]
   * @param {(meta: Object|null) => void} [options.onSelectComponent]
   * @param {(status: {type:string, message?:string}) => void} [options.onStatusChange]
   */
  constructor(mountEl, options = {}) {
    this.mountEl = mountEl;
    this.modelUrl = options.modelUrl || DEFAULT_MODEL_URL;
    this.onSelectComponent = options.onSelectComponent || (() => {});
    this.onStatusChange = options.onStatusChange || (() => {});

    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.controls = null;
    this.modelRoot = null;
    this.componentGroups = new Map();
    this.pickableMeshes = [];

    this.selectedId = null;
    this.viewMode = "assembled"; // "assembled" | "exploded" | "section"
    this.targetExplode = 0;
    this.currentExplode = 0;
    this.labelsEnabled = true;
    this.autoRotate = false;

    this.cameraAnim = null;
    this.rafId = null;
    this.resizeObserver = null;
    this.disposed = false;

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.pointerDownPos = { x: 0, y: 0 };

    this.svgOverlay = null;
    this.labelsLayer = null;
    this.labelElements = new Map();
    this.lineElements = new Map();
    this.dotElements = new Map();
  }

  init() {
    this.mountEl.innerHTML = "";
    this.mountEl.style.position = "relative";

    const width = Math.max(this.mountEl.clientWidth, 320);
    const height = Math.max(this.mountEl.clientHeight, 360);

    try {
      this.renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch (err) {
      this.onStatusChange({
        type: "error",
        message: `WebGL tidak tersedia di browser ini: ${err?.message || "konteks gagal dibuat"}`,
      });
      return false;
    }

    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(width, height);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.domElement.style.display = "block";
    this.renderer.domElement.style.width = "100%";
    this.renderer.domElement.style.height = "100%";
    this.renderer.domElement.setAttribute("aria-label", "Viewport 3D Interaktif Perangkat CNMS");
    this.mountEl.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(36, width / height, 0.005, 12);
    this.camera.position.copy(PRESET_VIEWS.perspective.pos);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.075;
    this.controls.enablePan = true;
    this.controls.minDistance = 0.08;
    this.controls.maxDistance = 0.55;
    this.controls.target.copy(PRESET_VIEWS.perspective.target);
    this.controls.update();

    this.#setupStudioLighting();
    this.#setupOverlayDom();
    this.#bindPointerEvents();
    this.#observeResize();
    this.#loadGlbModel();
    this.#animate();
    return true;
  }

  #setupStudioLighting() {
    const hemi = new THREE.HemisphereLight(0xf8fafc, 0x94a3b8, 1.35);
    this.scene.add(hemi);

    const keyLight = new THREE.DirectionalLight(0xffffff, 1.9);
    keyLight.position.set(0.28, 0.36, 0.32);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 0.05;
    keyLight.shadow.camera.far = 1.2;
    const d = 0.18;
    keyLight.shadow.camera.left = -d;
    keyLight.shadow.camera.right = d;
    keyLight.shadow.camera.top = d;
    keyLight.shadow.camera.bottom = -d;
    keyLight.shadow.bias = -0.0005;
    this.scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xdbeafe, 0.85);
    fillLight.position.set(-0.28, 0.14, 0.22);
    this.scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0xe0f2fe, 1.05);
    rimLight.position.set(-0.12, 0.24, -0.32);
    this.scene.add(rimLight);

    // Alas bayangan halus di bawah perangkat agar produk terlihat menapak
    const shadowFloor = new THREE.Mesh(
      new THREE.CircleGeometry(0.16, 48),
      new THREE.ShadowMaterial({ opacity: 0.14 })
    );
    shadowFloor.rotation.x = -Math.PI / 2;
    shadowFloor.position.y = -0.068;
    shadowFloor.receiveShadow = true;
    this.scene.add(shadowFloor);

    const gridRing = new THREE.RingGeometry(0.085, 0.0865, 64);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0x94a3b8,
      transparent: true,
      opacity: 0.28,
      side: THREE.DoubleSide,
    });
    const ring = new THREE.Mesh(gridRing, ringMat);
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = -0.0675;
    this.scene.add(ring);
  }

  #setupOverlayDom() {
    const svgNS = "http://www.w3.org/2000/svg";
    this.svgOverlay = document.createElementNS(svgNS, "svg");
    this.svgOverlay.setAttribute("class", "viewer3d-leader-svg");
    Object.assign(this.svgOverlay.style, {
      position: "absolute",
      inset: "0",
      width: "100%",
      height: "100%",
      pointerEvents: "none",
      overflow: "visible",
    });
    this.mountEl.appendChild(this.svgOverlay);

    this.labelsLayer = document.createElement("div");
    this.labelsLayer.className = "viewer3d-labels-layer";
    Object.assign(this.labelsLayer.style, {
      position: "absolute",
      inset: "0",
      pointerEvents: "none",
      overflow: "hidden",
    });
    this.mountEl.appendChild(this.labelsLayer);
  }

  #bindPointerEvents() {
    const dom = this.renderer.domElement;
    dom.addEventListener("pointerdown", this.#handlePointerDown);
    dom.addEventListener("pointerup", this.#handlePointerUp);
    dom.addEventListener("pointermove", this.#handlePointerMove);
  }

  #handlePointerDown = (ev) => {
    this.pointerDownPos = { x: ev.clientX, y: ev.clientY };
    // Batalkan animasi kamera saat pengguna mulai menggeser manual
    this.cameraAnim = null;
  };

  #handlePointerMove = (ev) => {
    if (!this.modelRoot || this.pickableMeshes.length === 0) return;
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(this.pickableMeshes, false);
    const hitVisible = hits.find((h) => this.#isPickableTarget(h.object));
    this.renderer.domElement.style.cursor = hitVisible ? "pointer" : "grab";
  };

  #handlePointerUp = (ev) => {
    const dx = ev.clientX - this.pointerDownPos.x;
    const dy = ev.clientY - this.pointerDownPos.y;
    if (Math.hypot(dx, dy) > 6) return; // Drag orbit, bukan klik memilih

    if (!this.modelRoot || this.pickableMeshes.length === 0) return;
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;

    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(this.pickableMeshes, false);
    const hit = hits.find((h) => this.#isPickableTarget(h.object));
    if (hit) {
      const cid = hit.object.userData.componentId;
      this.selectComponent(cid === this.selectedId ? null : cid);
    }
  };

  #isPickableTarget(mesh) {
    if (!mesh.visible) return false;
    // Pada mode Potongan Internal, biarkan klik menembus front_shell transparan ke komponen dalam
    if (this.viewMode === "section" && mesh.userData.componentId === "front_shell") {
      return false;
    }
    return Boolean(mesh.userData.componentId);
  }

  #observeResize() {
    this.resizeObserver = new ResizeObserver(() => {
      if (this.disposed || !this.renderer || !this.camera) return;
      const w = Math.max(this.mountEl.clientWidth, 280);
      const h = Math.max(this.mountEl.clientHeight, 300);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h);
    });
    this.resizeObserver.observe(this.mountEl);
  }

  #loadGlbModel() {
    this.onStatusChange({ type: "loading", message: "Memuat model 3D perangkat (.glb)..." });
    const loader = new GLTFLoader();
    loader.load(
      this.modelUrl,
      (gltf) => {
        if (this.disposed) return;
        this.modelRoot = gltf.scene;
        this.#prepareLoadedModel(this.modelRoot);
        this.scene.add(this.modelRoot);
        this.#applyMaterialStates();
        this.onStatusChange({ type: "ready" });
      },
      undefined,
      (err) => {
        if (this.disposed) return;
        this.onStatusChange({
          type: "error",
          message: `Gagal memuat aset model 3D (${err?.message || "jaringan/berkas tidak ditemukan"}).`,
        });
      }
    );
  }

  #prepareLoadedModel(root) {
    // Temukan sub-rakitan berdasarkan userData.componentId (berasal dari extras glTF)
    root.traverse((obj) => {
      const cid = obj.userData?.componentId;
      if (cid && COMPONENT_METADATA[cid] && !this.componentGroups.has(cid)) {
        obj.userData.assembledPos = obj.position.clone();
        const offsetArr = Array.isArray(obj.userData.explodedOffset)
          ? obj.userData.explodedOffset
          : [0, 0, 0];
        obj.userData.explodedVec = new THREE.Vector3(offsetArr[0], offsetArr[1], offsetArr[2]);
        const anchorArr = Array.isArray(obj.userData.labelAnchor)
          ? obj.userData.labelAnchor
          : [0, 0, 0];
        obj.userData.anchorLocal = new THREE.Vector3(anchorArr[0], anchorArr[1], anchorArr[2]);
        this.componentGroups.set(cid, obj);
      }
    });

    // Klon material per mesh agar highlight & ghosting casing aman dan tidak memengaruhi mesh lain
    this.componentGroups.forEach((group, cid) => {
      group.traverse((child) => {
        if (!child.isMesh) return;
        child.castShadow = true;
        child.receiveShadow = true;
        child.userData.componentId = cid;
        child.material = child.material.clone();
        child.userData.baseMaterial = {
          emissive: child.material.emissive ? child.material.emissive.clone() : new THREE.Color(0x000000),
          emissiveIntensity: child.material.emissiveIntensity ?? 0,
          opacity: child.material.opacity ?? 1,
          transparent: Boolean(child.material.transparent),
          depthWrite: child.material.depthWrite !== false,
        };
        this.pickableMeshes.push(child);
      });
    });
  }

  setViewMode(mode) {
    this.viewMode = mode;
    if (mode === "exploded") {
      this.targetExplode = 1;
      this.setCameraPreset("exploded");
    } else if (mode === "section") {
      this.targetExplode = 0.08;
      this.setCameraPreset("internal");
    } else {
      this.targetExplode = 0;
    }
    this.#applyMaterialStates();
  }

  setExplodeProgress(value) {
    const clamped = Math.max(0, Math.min(1, Number(value) || 0));
    this.targetExplode = clamped;
    if (clamped > 0.02 && this.viewMode === "assembled") {
      this.viewMode = "exploded";
    } else if (clamped <= 0.02 && this.viewMode === "exploded") {
      this.viewMode = "assembled";
    }
    this.#applyMaterialStates();
  }

  setLabelsEnabled(enabled) {
    this.labelsEnabled = Boolean(enabled);
    if (this.svgOverlay) {
      this.svgOverlay.style.display = this.labelsEnabled ? "block" : "none";
    }
    if (this.labelsLayer) {
      this.labelsLayer.style.display = this.labelsEnabled ? "block" : "none";
    }
  }

  setAutoRotate(enabled) {
    this.autoRotate = Boolean(enabled);
    if (this.controls) {
      this.controls.autoRotate = this.autoRotate;
      this.controls.autoRotateSpeed = 1.4;
    }
  }

  setCameraPreset(presetId) {
    const preset = PRESET_VIEWS[presetId] || PRESET_VIEWS.perspective;
    this.cameraAnim = {
      startPos: this.camera.position.clone(),
      endPos: preset.pos.clone(),
      startTarget: this.controls.target.clone(),
      endTarget: preset.target.clone(),
      progress: 0,
    };
  }

  resetCamera() {
    this.setCameraPreset(
      this.viewMode === "exploded"
        ? "exploded"
        : this.viewMode === "section"
        ? "internal"
        : "perspective"
    );
  }

  selectComponent(componentId) {
    if (componentId && !COMPONENT_METADATA[componentId]) return;
    this.selectedId = componentId || null;
    this.#applyMaterialStates();
    const meta = this.selectedId ? COMPONENT_METADATA[this.selectedId] : null;
    this.onSelectComponent(meta);
  }

  #applyMaterialStates() {
    const isSection = this.viewMode === "section";
    this.componentGroups.forEach((group, cid) => {
      const isSelected = cid === this.selectedId;
      const isGhostFront = isSection && cid === "front_shell";

      group.traverse((child) => {
        if (!child.isMesh || !child.userData.baseMaterial) return;
        const base = child.userData.baseMaterial;
        const mat = child.material;

        if (isGhostFront) {
          mat.transparent = true;
          mat.opacity = 0.14;
          mat.depthWrite = false;
        } else {
          mat.transparent = base.transparent;
          mat.opacity = base.opacity;
          mat.depthWrite = base.depthWrite;
        }

        if (isSelected) {
          mat.emissive.setHex(0x2563eb);
          mat.emissiveIntensity = isGhostFront ? 0.25 : 0.45;
        } else {
          mat.emissive.copy(base.emissive);
          mat.emissiveIntensity = base.emissiveIntensity;
        }
        mat.needsUpdate = true;
      });
    });

    // Update gaya pill aktif
    this.labelElements.forEach((el, cid) => {
      el.classList.toggle("is-selected", cid === this.selectedId);
    });
  }

  #updateExplodePositions() {
    const diff = this.targetExplode - this.currentExplode;
    if (Math.abs(diff) > 0.0008) {
      this.currentExplode += diff * 0.12;
    } else {
      this.currentExplode = this.targetExplode;
    }

    // Ease cubic lembut untuk pergerakan bagian rakitan
    const t = this.currentExplode;
    const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

    this.componentGroups.forEach((group) => {
      const basePos = group.userData.assembledPos;
      const expVec = group.userData.explodedVec;
      if (basePos && expVec) {
        group.position.copy(basePos).addScaledVector(expVec, eased);
      }
    });
  }

  #updateCameraAnimation() {
    if (!this.cameraAnim) return;
    this.cameraAnim.progress = Math.min(1, this.cameraAnim.progress + 0.075);
    const p = this.cameraAnim.progress;
    const ease = 1 - Math.pow(1 - p, 3);
    this.camera.position.lerpVectors(this.cameraAnim.startPos, this.cameraAnim.endPos, ease);
    this.controls.target.lerpVectors(
      this.cameraAnim.startTarget,
      this.cameraAnim.endTarget,
      ease
    );
    if (p >= 1) {
      this.cameraAnim = null;
    }
  }

  #updateOverlayLabels() {
    if (!this.labelsEnabled || !this.modelRoot || !this.svgOverlay || !this.labelsLayer) return;

    const width = this.mountEl.clientWidth;
    const height = this.mountEl.clientHeight;
    if (width <= 0 || height <= 0) return;

    const anchors = [];
    const tmpVec = new THREE.Vector3();

    this.componentGroups.forEach((group, cid) => {
      const meta = COMPONENT_METADATA[cid];
      if (!meta) return;
      tmpVec.copy(group.userData.anchorLocal || new THREE.Vector3());
      group.localToWorld(tmpVec);
      tmpVec.project(this.camera);

      // Pastikan di depan kamera (NDC z <= 1)
      if (tmpVec.z > 1 || tmpVec.z < -1) return;
      const screenX = (tmpVec.x * 0.5 + 0.5) * width;
      const screenY = (-tmpVec.y * 0.5 + 0.5) * height;
      anchors.push({
        id: cid,
        label: meta.shortLabel,
        status: meta.status,
        anchorX: screenX,
        anchorY: screenY,
      });
    });

    const laidOut = computeNonOverlappingLabels(anchors, width, height);
    const visibleIds = new Set(laidOut.map((l) => l.id));
    const svgNS = "http://www.w3.org/2000/svg";

    // Sembunyikan label yang keluar viewport
    this.labelElements.forEach((el, id) => {
      if (!visibleIds.has(id)) {
        el.style.display = "none";
        const line = this.lineElements.get(id);
        const dot = this.dotElements.get(id);
        if (line) line.style.display = "none";
        if (dot) dot.style.display = "none";
      }
    });

    for (const item of laidOut) {
      let pill = this.labelElements.get(item.id);
      let line = this.lineElements.get(item.id);
      let dot = this.dotElements.get(item.id);

      if (!pill) {
        pill = document.createElement("button");
        pill.type = "button";
        pill.className = `viewer3d-label-pill status-${item.status}`;
        pill.textContent = item.label;
        pill.dataset.componentId = item.id;
        pill.style.pointerEvents = "auto";
        pill.addEventListener("click", (ev) => {
          ev.stopPropagation();
          this.selectComponent(item.id === this.selectedId ? null : item.id);
        });
        this.labelsLayer.appendChild(pill);
        this.labelElements.set(item.id, pill);

        line = document.createElementNS(svgNS, "polyline");
        line.setAttribute("class", "viewer3d-leader-line");
        this.svgOverlay.appendChild(line);
        this.lineElements.set(item.id, line);

        dot = document.createElementNS(svgNS, "circle");
        dot.setAttribute("class", "viewer3d-leader-dot");
        dot.setAttribute("r", "3.2");
        this.svgOverlay.appendChild(dot);
        this.dotElements.set(item.id, dot);
      }

      const isSelected = item.id === this.selectedId;
      pill.style.display = "inline-flex";
      pill.classList.toggle("is-selected", isSelected);

      if (item.side === "left") {
        pill.style.left = `${item.labelX}px`;
        pill.style.right = "auto";
        pill.style.transform = "translate(0, -50%)";
      } else {
        pill.style.left = "auto";
        pill.style.right = `${Math.max(8, width - item.labelX)}px`;
        pill.style.transform = "translate(0, -50%)";
      }
      pill.style.top = `${item.labelY}px`;

      const elbowX =
        item.side === "left"
          ? Math.min(item.anchorX, item.lineStartX + 18)
          : Math.max(item.anchorX, item.lineStartX - 18);

      line.style.display = "block";
      line.classList.toggle("is-selected", isSelected);
      line.setAttribute(
        "points",
        `${item.lineStartX},${item.labelY} ${elbowX},${item.labelY} ${item.anchorX.toFixed(1)},${item.anchorY.toFixed(1)}`
      );

      dot.style.display = "block";
      dot.classList.toggle("is-selected", isSelected);
      dot.setAttribute("cx", item.anchorX.toFixed(1));
      dot.setAttribute("cy", item.anchorY.toFixed(1));
    }
  }

  #animate = () => {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(this.#animate);
    this.#updateExplodePositions();
    this.#updateCameraAnimation();
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    this.#updateOverlayLabels();
  };

  dispose() {
    this.disposed = true;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.resizeObserver?.disconnect();
    const dom = this.renderer?.domElement;
    if (dom) {
      dom.removeEventListener("pointerdown", this.#handlePointerDown);
      dom.removeEventListener("pointerup", this.#handlePointerUp);
      dom.removeEventListener("pointermove", this.#handlePointerMove);
    }
    this.controls?.dispose();
    this.renderer?.dispose();
    this.mountEl.innerHTML = "";
  }
}
