/**
 * Generator model 3D glTF 2.0 biner (.glb) untuk perangkat prototype:
 * SMART CAMPUS NOISE MONITORING DEVICE (CNMS).
 *
 * Skala: 1 unit glTF = 1 meter (sesuai spesifikasi standar glTF 2.0).
 * Contoh: 0.084 = 84 mm, 0.118 = 118 mm, 0.042 = 42 mm.
 *
 * Menghasilkan: dashboard/assets/models/cnms-device.glb
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as THREE from "../node_modules/three/build/three.module.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const OUTPUT_PATH = path.resolve(__dirname, "../assets/models/cnms-device.glb");

const MM = 0.001;

function createRoundedRectShape(width, height, radius) {
  const w = width / 2;
  const h = height / 2;
  const r = Math.min(radius, w, h);
  const shape = new THREE.Shape();
  shape.moveTo(-w + r, -h);
  shape.lineTo(w - r, -h);
  shape.quadraticCurveTo(w, -h, w, -h + r);
  shape.lineTo(w, h - r);
  shape.quadraticCurveTo(w, h, w - r, h);
  shape.lineTo(-w + r, h);
  shape.quadraticCurveTo(-w, h, -w, h - r);
  shape.lineTo(-w, -h + r);
  shape.quadraticCurveTo(-w, -h, -w + r, -h);
  return shape;
}

function addCircleHole(shape, cx, cy, radius, segments = 32) {
  const hole = new THREE.Path();
  hole.absarc(cx, cy, radius, 0, Math.PI * 2, true);
  // Paksa titik cukup rapat
  hole.getPoints(segments);
  shape.holes.push(hole);
}

function addRoundedRectHole(shape, cx, cy, width, height, radius) {
  const w = width / 2;
  const h = height / 2;
  const r = Math.min(radius, w, h);
  const p = new THREE.Path();
  p.moveTo(cx - w + r, cy - h);
  p.quadraticCurveTo(cx - w, cy - h, cx - w, cy - h + r);
  p.lineTo(cx - w, cy + h - r);
  p.quadraticCurveTo(cx - w, cy + h, cx - w + r, cy + h);
  p.lineTo(cx + w - r, cy + h);
  p.quadraticCurveTo(cx + w, cy + h, cx + w, cy + h - r);
  p.lineTo(cx + w, cy - h + r);
  p.quadraticCurveTo(cx + w, cy - h, cx + w - r, cy - h);
  p.lineTo(cx - w + r, cy - h);
  shape.holes.push(p);
}

function makeMat(name, hex, { roughness = 0.5, metalness = 0.0, opacity = 1.0, emissive = 0x000000, emissiveIntensity = 0 } = {}) {
  const mat = new THREE.MeshStandardMaterial({
    name,
    color: hex,
    roughness,
    metalness,
    transparent: opacity < 1.0,
    opacity,
    emissive,
    emissiveIntensity,
  });
  return mat;
}

function buildMaterials() {
  return {
    frontAbs: makeMat("FrontABS_MatteWhite", 0xeaf0f6, { roughness: 0.42, metalness: 0.04 }),
    frontTrim: makeMat("FrontAccent_SlateBlue", 0x1e3a5f, { roughness: 0.35, metalness: 0.18 }),
    backAbs: makeMat("BackABS_DarkSlate", 0x263140, { roughness: 0.55, metalness: 0.08 }),
    bracketMetal: makeMat("WallBracket_AnodizedGray", 0x475569, { roughness: 0.4, metalness: 0.65 }),
    acousticRing: makeMat("AcousticBezel_DarkAlu", 0x1e293b, { roughness: 0.28, metalness: 0.78 }),
    acousticMesh: makeMat("AcousticMesh_FineSteel", 0x334155, { roughness: 0.55, metalness: 0.72 }),
    epdmGasket: makeMat("AcousticGasket_EPDM", 0x111827, { roughness: 0.9, metalness: 0.0 }),
    pcbCarrier: makeMat("CarrierPCB_Emerald", 0x14532d, { roughness: 0.42, metalness: 0.12 }),
    pcbEsp: makeMat("ESP32_MatteBlackPCB", 0x181c24, { roughness: 0.45, metalness: 0.1 }),
    pcbInmp: makeMat("INMP441_PurplePCB", 0x4c1d95, { roughness: 0.42, metalness: 0.12 }),
    pcbPower: makeMat("PowerModule_BluePCB", 0x1d4ed8, { roughness: 0.44, metalness: 0.12 }),
    goldPin: makeMat("GoldPlated_Header", 0xeab308, { roughness: 0.24, metalness: 0.92 }),
    nickelCan: makeMat("RFShield_BrushedNickel", 0xcbd5e1, { roughness: 0.26, metalness: 0.88 }),
    stainless: makeMat("Connector_Stainless", 0x94a3b8, { roughness: 0.3, metalness: 0.85 }),
    icBlack: makeMat("IC_EpoxyBlack", 0x0f172a, { roughness: 0.5, metalness: 0.08 }),
    plasticHeader: makeMat("Header_BlackPlastic", 0x1e293b, { roughness: 0.65, metalness: 0.02 }),
    terminalGreen: makeMat("TerminalBlock_Green", 0x15803d, { roughness: 0.5, metalness: 0.05 }),
    capBody: makeMat("ElectrolyticCap_Navy", 0x1e3a8a, { roughness: 0.35, metalness: 0.2 }),
    brassStandoff: makeMat("Standoff_Brass", 0xd97706, { roughness: 0.28, metalness: 0.86 }),
    ledLens: makeMat("StatusLED_Translucent", 0x38bdf8, {
      roughness: 0.2,
      metalness: 0.05,
      opacity: 0.88,
      emissive: 0x0ea5e9,
      emissiveIntensity: 0.9,
    }),
    ledOnboard: makeMat("OnboardLED_Green", 0x22c55e, {
      roughness: 0.25,
      metalness: 0.05,
      emissive: 0x16a34a,
      emissiveIntensity: 0.7,
    }),
    copperTrace: makeMat("PCB_CopperGoldTrace", 0xd4a017, { roughness: 0.3, metalness: 0.82 }),
    wireRed: makeMat("Wire_VDD_Red", 0xdc2626, { roughness: 0.55, metalness: 0.02 }),
    wireBlack: makeMat("Wire_GND_Black", 0x111827, { roughness: 0.55, metalness: 0.02 }),
    wireYellow: makeMat("Wire_SCK_Yellow", 0xfacc15, { roughness: 0.55, metalness: 0.02 }),
    wireBlue: makeMat("Wire_WS_Blue", 0x2563eb, { roughness: 0.55, metalness: 0.02 }),
    wireGreen: makeMat("Wire_SD_Green", 0x16a34a, { roughness: 0.55, metalness: 0.02 }),
    wireGray: makeMat("Wire_LR_Gray", 0x9ca3af, { roughness: 0.55, metalness: 0.02 }),
  };
}

function addMesh(parent, name, geometry, material, pos = [0, 0, 0], rot = [0, 0, 0]) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = name;
  mesh.position.set(pos[0], pos[1], pos[2]);
  mesh.rotation.set(rot[0], rot[1], rot[2]);
  parent.add(mesh);
  return mesh;
}

function createDeviceScene() {
  const m = buildMaterials();
  const root = new THREE.Group();
  root.name = "cnms_device_root";

  // Koordinat akustik pusat (atas-tengah perangkat)
  const MIC_Y = 30 * MM;
  const CASE_W = 84 * MM;
  const CASE_H = 118 * MM;
  const CASE_R = 9 * MM;

  // =========================================================================
  // 1. FRONT SHELL (Casing Depan) — Konseptual / Usulan
  // =========================================================================
  const frontShell = new THREE.Group();
  frontShell.name = "front_shell";
  frontShell.userData = {
    componentId: "front_shell",
    explodedOffset: [0, 0, 70 * MM],
    labelAnchor: [0, 44 * MM, 21 * MM],
  };

  // Pelat muka depan dengan lubang akustik nyata & lubang LED status
  const frontFaceShape = createRoundedRectShape(CASE_W, CASE_H, CASE_R);
  addCircleHole(frontFaceShape, 0, MIC_Y, 7.2 * MM, 40);
  addRoundedRectHole(frontFaceShape, 0, -40 * MM, 14 * MM, 3.6 * MM, 1.5 * MM);

  const frontFaceGeo = new THREE.ExtrudeGeometry(frontFaceShape, {
    depth: 3.2 * MM,
    bevelEnabled: true,
    bevelThickness: 1.4 * MM,
    bevelSize: 1.4 * MM,
    bevelSegments: 3,
    curveSegments: 24,
  });
  addMesh(frontShell, "front_face_plate", frontFaceGeo, m.frontAbs, [0, 0, 17.8 * MM]);

  // Dinding samping casing depan (perimeter frame)
  const frontWallShape = createRoundedRectShape(CASE_W, CASE_H, CASE_R);
  const frontInnerHole = createRoundedRectShape(CASE_W - 5.2 * MM, CASE_H - 5.2 * MM, CASE_R - 2.4 * MM);
  frontWallShape.holes.push(frontInnerHole);
  const frontWallGeo = new THREE.ExtrudeGeometry(frontWallShape, {
    depth: 17 * MM,
    bevelEnabled: false,
    curveSegments: 24,
  });
  addMesh(frontShell, "front_side_walls", frontWallGeo, m.frontAbs, [0, 0, 2.0 * MM]);

  // Aksen panel biru slate di area atas dan garis desain
  const accentRingShape = createRoundedRectShape(46 * MM, 46 * MM, 23 * MM);
  addCircleHole(accentRingShape, 0, 0, 10.5 * MM, 36);
  const accentRingGeo = new THREE.ExtrudeGeometry(accentRingShape, {
    depth: 1.0 * MM,
    bevelEnabled: true,
    bevelThickness: 0.4 * MM,
    bevelSize: 0.4 * MM,
    bevelSegments: 2,
    curveSegments: 32,
  });
  addMesh(frontShell, "front_acoustic_accent_plate", accentRingGeo, m.frontTrim, [0, MIC_Y, 21.0 * MM]);

  // Pelat identitas kecil bawah panel depan
  addMesh(
    frontShell,
    "front_brand_bar",
    new THREE.BoxGeometry(44 * MM, 5 * MM, 0.8 * MM),
    m.frontTrim,
    [0, -48 * MM, 22.1 * MM]
  );

  // Kisi ventilasi pasif di sisi kiri & kanan casing depan (louver visual)
  for (const side of [-1, 1]) {
    for (let i = 0; i < 5; i += 1) {
      const slotY = -22 * MM + i * 7.5 * MM;
      addMesh(
        frontShell,
        `front_vent_slot_${side > 0 ? "r" : "l"}_${i}`,
        new THREE.BoxGeometry(1.6 * MM, 3.2 * MM, 7.5 * MM),
        m.backAbs,
        [side * (CASE_W / 2 + 0.1 * MM), slotY, 10 * MM],
        [0, 0, side * 0.2]
      );
    }
  }
  root.add(frontShell);

  // =========================================================================
  // 2. ACOUSTIC GUARD & PORT (Pelindung & Lubang Akustik) — Usulan
  // =========================================================================
  const acousticGuard = new THREE.Group();
  acousticGuard.name = "acoustic_guard";
  acousticGuard.userData = {
    componentId: "acoustic_guard",
    explodedOffset: [0, 0, 46 * MM],
    labelAnchor: [16 * MM, MIC_Y + 6 * MM, 21 * MM],
  };

  // Ring bezel aluminium anodized di sekeliling lubang suara
  const bezelShape = new THREE.Shape();
  bezelShape.absarc(0, 0, 10.5 * MM, 0, Math.PI * 2, false);
  addCircleHole(bezelShape, 0, 0, 6.8 * MM, 36);
  const bezelGeo = new THREE.ExtrudeGeometry(bezelShape, {
    depth: 2.2 * MM,
    bevelEnabled: true,
    bevelThickness: 0.5 * MM,
    bevelSize: 0.5 * MM,
    bevelSegments: 2,
    curveSegments: 36,
  });
  addMesh(acousticGuard, "acoustic_bezel_ring", bezelGeo, m.acousticRing, [0, MIC_Y, 20.0 * MM]);

  // Grille/mesh akustik berlubang (menjaga sensitivitas suara tetap terbuka)
  const grilleRimShape = new THREE.Shape();
  grilleRimShape.absarc(0, 0, 6.8 * MM, 0, Math.PI * 2, false);
  // Lubang-lubang grille mikro simetris agar akustik tidak tertutup rapat
  addCircleHole(grilleRimShape, 0, 0, 1.3 * MM, 16);
  for (let a = 0; a < 6; a += 1) {
    const rad = (a * Math.PI) / 3;
    addCircleHole(grilleRimShape, Math.cos(rad) * 3.8 * MM, Math.sin(rad) * 3.8 * MM, 1.15 * MM, 14);
  }
  const grilleGeo = new THREE.ExtrudeGeometry(grilleRimShape, {
    depth: 0.7 * MM,
    bevelEnabled: false,
    curveSegments: 24,
  });
  addMesh(acousticGuard, "acoustic_perforated_mesh", grilleGeo, m.acousticMesh, [0, MIC_Y, 20.6 * MM]);

  // Gasket isolasi akustik internal (mencegah pantulan rongga casing)
  const gasketShape = new THREE.Shape();
  gasketShape.absarc(0, 0, 8.2 * MM, 0, Math.PI * 2, false);
  addCircleHole(gasketShape, 0, 0, 4.6 * MM, 28);
  const gasketGeo = new THREE.ExtrudeGeometry(gasketShape, {
    depth: 6.0 * MM,
    bevelEnabled: false,
    curveSegments: 28,
  });
  addMesh(acousticGuard, "acoustic_epdm_collar", gasketGeo, m.epdmGasket, [0, MIC_Y, 12.2 * MM]);
  root.add(acousticGuard);

  // =========================================================================
  // 3. INMP441 I2S MEMS SENSOR (Komponen Terpilih Proyek — 14 x 14 mm)
  // =========================================================================
  const inmpGroup = new THREE.Group();
  inmpGroup.name = "inmp441_sensor";
  inmpGroup.userData = {
    componentId: "inmp441_sensor",
    explodedOffset: [0, 14 * MM, 30 * MM],
    labelAnchor: [-14 * MM, MIC_Y, 10 * MM],
  };

  // Breakout PCB 14 x 14 x 1.6 mm sesuai dimensi modul standar INMP441
  addMesh(
    inmpGroup,
    "inmp441_breakout_pcb",
    new THREE.BoxGeometry(14.0 * MM, 14.0 * MM, 1.6 * MM),
    m.pcbInmp,
    [0, MIC_Y, 8.2 * MM]
  );
  // Paket kapsul logam MEMS INMP441 (4.72 x 3.76 x 1.0 mm) menghadap lubang akustik
  addMesh(
    inmpGroup,
    "inmp441_mems_package",
    new THREE.BoxGeometry(4.72 * MM, 3.76 * MM, 1.0 * MM),
    m.nickelCan,
    [0, MIC_Y, 9.5 * MM]
  );
  // Lubang port akustik pada kapsul MEMS (diameter ~1.0 mm visual)
  addMesh(
    inmpGroup,
    "inmp441_acoustic_port_aperture",
    new THREE.CylinderGeometry(0.65 * MM, 0.65 * MM, 0.4 * MM, 16),
    m.icBlack,
    [0, MIC_Y, 9.95 * MM],
    [Math.PI / 2, 0, 0]
  );
  // Kapasitor decoupling SMD + resistor pull-down L/R pada modul
  addMesh(
    inmpGroup,
    "inmp441_smd_cap",
    new THREE.BoxGeometry(1.6 * MM, 0.9 * MM, 0.8 * MM),
    m.goldPin,
    [-3.6 * MM, MIC_Y + 3.2 * MM, 9.4 * MM]
  );
  // Header 6 pin (2 sisi x 3 pin, pitch 2.54 mm)
  for (const sideY of [-5.2 * MM, 5.2 * MM]) {
    for (let px = -1; px <= 1; px += 1) {
      addMesh(
        inmpGroup,
        `inmp441_pin_${sideY > 0 ? "top" : "bot"}_${px + 1}`,
        new THREE.CylinderGeometry(0.32 * MM, 0.32 * MM, 6.2 * MM, 8),
        m.goldPin,
        [px * 2.54 * MM, MIC_Y + sideY, 5.5 * MM],
        [Math.PI / 2, 0, 0]
      );
    }
  }
  root.add(inmpGroup);

  // =========================================================================
  // 4. ESP32 DEVKITC V4 (Komponen Terpilih Proyek — 27.9 x 54.4 mm)
  // =========================================================================
  const espGroup = new THREE.Group();
  espGroup.name = "esp32_devkit";
  espGroup.userData = {
    componentId: "esp32_devkit",
    explodedOffset: [-14 * MM, 0, 26 * MM],
    labelAnchor: [-16 * MM, -16 * MM, 8 * MM],
  };

  const ESP_X = -11 * MM;
  const ESP_Y = -17 * MM;
  const ESP_Z = 2.0 * MM;

  // Board PCB utama ESP32-DevKitC V4 (27.9 x 54.4 x 1.6 mm)
  addMesh(
    espGroup,
    "esp32_main_pcb",
    new THREE.BoxGeometry(27.9 * MM, 54.4 * MM, 1.6 * MM),
    m.pcbEsp,
    [ESP_X, ESP_Y, ESP_Z]
  );
  // Kaleng RF shield ESP-WROOM-32 (18 x 16 x 3.2 mm) di sisi atas modul
  addMesh(
    espGroup,
    "esp_wroom32_rf_shield",
    new THREE.BoxGeometry(18.0 * MM, 16.0 * MM, 3.2 * MM),
    m.nickelCan,
    [ESP_X, ESP_Y + 13.5 * MM, ESP_Z + 2.4 * MM]
  );
  // Jejak antena meander PCB di ujung atas
  addMesh(
    espGroup,
    "esp_wroom32_pcb_antenna",
    new THREE.BoxGeometry(16.0 * MM, 5.2 * MM, 0.25 * MM),
    m.copperTrace,
    [ESP_X, ESP_Y + 24.4 * MM, ESP_Z + 0.9 * MM]
  );
  // Konektor Micro-USB menghadap ke bawah (-Y) sejajar bukaan casing bawah
  addMesh(
    espGroup,
    "esp32_micro_usb",
    new THREE.BoxGeometry(7.6 * MM, 5.8 * MM, 3.0 * MM),
    m.stainless,
    [ESP_X, ESP_Y - 25.4 * MM, ESP_Z + 2.2 * MM]
  );
  // Rongga USB hitam di ujung konektor
  addMesh(
    espGroup,
    "esp32_micro_usb_slot",
    new THREE.BoxGeometry(5.6 * MM, 1.2 * MM, 1.8 * MM),
    m.icBlack,
    [ESP_X, ESP_Y - 27.9 * MM, ESP_Z + 2.2 * MM]
  );
  // Chip USB-to-UART (CP2102) & Regulator AMS1117 onboard
  addMesh(
    espGroup,
    "esp32_cp2102_ic",
    new THREE.BoxGeometry(5.0 * MM, 5.0 * MM, 1.0 * MM),
    m.icBlack,
    [ESP_X, ESP_Y - 11.5 * MM, ESP_Z + 1.3 * MM]
  );
  addMesh(
    espGroup,
    "esp32_ams1117_reg",
    new THREE.BoxGeometry(6.5 * MM, 4.2 * MM, 1.6 * MM),
    m.icBlack,
    [ESP_X + 6.5 * MM, ESP_Y - 19.0 * MM, ESP_Z + 1.6 * MM]
  );
  // Tombol taktil EN dan BOOT
  for (const bx of [-7.5 * MM, 7.5 * MM]) {
    addMesh(
      espGroup,
      bx < 0 ? "esp32_btn_en" : "esp32_btn_boot",
      new THREE.BoxGeometry(3.2 * MM, 4.4 * MM, 1.6 * MM),
      m.stainless,
      [ESP_X + bx, ESP_Y - 23.5 * MM, ESP_Z + 1.6 * MM]
    );
  }
  // LED indikator daya onboard ESP32
  addMesh(
    espGroup,
    "esp32_power_led",
    new THREE.BoxGeometry(1.6 * MM, 1.2 * MM, 0.8 * MM),
    m.ledOnboard,
    [ESP_X - 7.0 * MM, ESP_Y - 17.5 * MM, ESP_Z + 1.2 * MM]
  );
  // 2 baris x 19 pin header (jarak antar baris 25.4 mm, pitch 2.54 mm)
  for (const rowX of [-12.7 * MM, 12.7 * MM]) {
    for (let i = 0; i < 19; i += 1) {
      const pinY = ESP_Y - 22.86 * MM + i * 2.54 * MM;
      addMesh(
        espGroup,
        `esp32_pin_${rowX < 0 ? "L" : "R"}_${i}`,
        new THREE.BoxGeometry(0.64 * MM, 0.64 * MM, 8.2 * MM),
        m.goldPin,
        [ESP_X + rowX, pinY, ESP_Z - 3.6 * MM]
      );
    }
  }
  root.add(espGroup);

  // =========================================================================
  // 5. POWER & PROTECTION MODULE (Usulan / Placeholder)
  // =========================================================================
  const powerGroup = new THREE.Group();
  powerGroup.name = "power_module";
  powerGroup.userData = {
    componentId: "power_module",
    explodedOffset: [24 * MM, -4 * MM, 26 * MM],
    labelAnchor: [23 * MM, -18 * MM, 6 * MM],
  };

  const PWR_X = 21 * MM;
  const PWR_Y = -20 * MM;
  const PWR_Z = -1.2 * MM;

  addMesh(
    powerGroup,
    "power_daughter_pcb",
    new THREE.BoxGeometry(18 * MM, 32 * MM, 1.6 * MM),
    m.pcbPower,
    [PWR_X, PWR_Y, PWR_Z]
  );
  // Terminal blok sekrup 5V DC opsional (usulan)
  addMesh(
    powerGroup,
    "power_screw_terminal_5v",
    new THREE.BoxGeometry(10 * MM, 8.5 * MM, 8.5 * MM),
    m.terminalGreen,
    [PWR_X, PWR_Y - 10 * MM, PWR_Z + 5.0 * MM]
  );
  // Kapasitor elektrolitik filter daya
  addMesh(
    powerGroup,
    "power_filter_cap",
    new THREE.CylinderGeometry(3.5 * MM, 3.5 * MM, 8.0 * MM, 18),
    m.capBody,
    [PWR_X - 3.2 * MM, PWR_Y + 3 * MM, PWR_Z + 4.8 * MM],
    [Math.PI / 2, 0, 0]
  );
  // Induktor / proteksi TVS polyfuse (konsep proteksi kelistrikan)
  addMesh(
    powerGroup,
    "power_protection_choke",
    new THREE.BoxGeometry(6.5 * MM, 6.5 * MM, 4.2 * MM),
    m.icBlack,
    [PWR_X + 4.0 * MM, PWR_Y + 6 * MM, PWR_Z + 2.8 * MM]
  );
  addMesh(
    powerGroup,
    "power_tvs_diode",
    new THREE.BoxGeometry(4.5 * MM, 2.8 * MM, 2.0 * MM),
    m.icBlack,
    [PWR_X - 2.0 * MM, PWR_Y + 12 * MM, PWR_Z + 1.8 * MM]
  );
  root.add(powerGroup);

  // =========================================================================
  // 6. STATUS LED & LIGHT PIPE (Usulan / Placeholder)
  // =========================================================================
  const ledGroup = new THREE.Group();
  ledGroup.name = "status_led";
  ledGroup.userData = {
    componentId: "status_led",
    explodedOffset: [0, -16 * MM, 44 * MM],
    labelAnchor: [8 * MM, -40 * MM, 19 * MM],
  };

  // LED SMD pada carrier PCB + light-pipe diffuser memanjang ke lubang panel depan
  addMesh(
    ledGroup,
    "status_led_emitter",
    new THREE.BoxGeometry(5.0 * MM, 2.4 * MM, 2.0 * MM),
    m.ledOnboard,
    [0, -40 * MM, -4.5 * MM]
  );
  addMesh(
    ledGroup,
    "status_led_light_pipe",
    new THREE.BoxGeometry(13.2 * MM, 3.0 * MM, 25.0 * MM),
    m.ledLens,
    [0, -40 * MM, 8.5 * MM]
  );
  root.add(ledGroup);

  // =========================================================================
  // 7. CARRIER / PROTOTYPE PCB (Usulan / Placeholder)
  // =========================================================================
  const carrierGroup = new THREE.Group();
  carrierGroup.name = "carrier_pcb";
  carrierGroup.userData = {
    componentId: "carrier_pcb",
    explodedOffset: [0, 0, -6 * MM],
    labelAnchor: [30 * MM, 14 * MM, -5 * MM],
  };

  addMesh(
    carrierGroup,
    "carrier_fr4_board",
    new THREE.BoxGeometry(70 * MM, 98 * MM, 1.6 * MM),
    m.pcbCarrier,
    [0, 0, -6.5 * MM]
  );
  // Socket header betina 2x19 untuk ESP32
  for (const rowX of [-12.7 * MM, 12.7 * MM]) {
    addMesh(
      carrierGroup,
      `carrier_esp_socket_${rowX < 0 ? "L" : "R"}`,
      new THREE.BoxGeometry(2.54 * MM, 49.0 * MM, 6.2 * MM),
      m.plasticHeader,
      [ESP_X + rowX, ESP_Y, -2.8 * MM]
    );
  }
  // Socket header I2S untuk modul INMP441
  for (const sideY of [-5.2 * MM, 5.2 * MM]) {
    addMesh(
      carrierGroup,
      `carrier_inmp_socket_${sideY > 0 ? "top" : "bot"}`,
      new THREE.BoxGeometry(8.2 * MM, 2.54 * MM, 9.6 * MM),
      m.plasticHeader,
      [0, MIC_Y + sideY, 1.2 * MM]
    );
  }
  // Jalur tembaga visual (trace I2S & bus daya)
  addMesh(
    carrierGroup,
    "carrier_i2s_trace_bus",
    new THREE.BoxGeometry(1.2 * MM, 26 * MM, 0.2 * MM),
    m.copperTrace,
    [-4 * MM, 12 * MM, -5.6 * MM]
  );
  addMesh(
    carrierGroup,
    "carrier_power_trace_bus",
    new THREE.BoxGeometry(22 * MM, 1.4 * MM, 0.2 * MM),
    m.copperTrace,
    [6 * MM, -24 * MM, -5.6 * MM]
  );
  root.add(carrierGroup);

  // =========================================================================
  // 8. MOUNTING HARDWARE & WIRING HARNESS (Dudukan, Kabel Jumper, Sekrup)
  // =========================================================================
  const hardwareGroup = new THREE.Group();
  hardwareGroup.name = "mounting_hardware";
  hardwareGroup.userData = {
    componentId: "mounting_hardware",
    explodedOffset: [0, 0, -24 * MM],
    labelAnchor: [-30 * MM, 38 * MM, -10 * MM],
  };

  // 4 standoff kuningan M2.5 penahan Carrier PCB ke casing belakang
  const standoffCoords = [
    [-30 * MM, 44 * MM],
    [30 * MM, 44 * MM],
    [-30 * MM, -44 * MM],
    [30 * MM, -44 * MM],
  ];
  standoffCoords.forEach(([sx, sy], idx) => {
    addMesh(
      hardwareGroup,
      `brass_standoff_${idx}`,
      new THREE.CylinderGeometry(2.4 * MM, 2.4 * MM, 10.0 * MM, 6),
      m.brassStandoff,
      [sx, sy, -12.3 * MM],
      [Math.PI / 2, 0, 0]
    );
    addMesh(
      hardwareGroup,
      `pcb_screw_m25_${idx}`,
      new THREE.CylinderGeometry(1.8 * MM, 1.8 * MM, 1.6 * MM, 12),
      m.stainless,
      [sx, sy, -4.9 * MM],
      [Math.PI / 2, 0, 0]
    );
  });

  // Kabel jumper I2S (6 warna: VDD, GND, SCK, WS, SD, L/R) dari modul INMP441 ke ESP32
  const jumperSpecs = [
    { name: "wire_vdd", mat: m.wireRed, x: -7.5 * MM },
    { name: "wire_gnd", mat: m.wireBlack, x: -5.5 * MM },
    { name: "wire_sck", mat: m.wireYellow, x: -3.5 * MM },
    { name: "wire_ws", mat: m.wireBlue, x: -1.5 * MM },
    { name: "wire_sd", mat: m.wireGreen, x: 0.5 * MM },
    { name: "wire_lr", mat: m.wireGray, x: 2.5 * MM },
  ];
  jumperSpecs.forEach((w) => {
    addMesh(
      hardwareGroup,
      w.name,
      new THREE.CylinderGeometry(0.55 * MM, 0.55 * MM, 20.0 * MM, 8),
      w.mat,
      [w.x, 14.5 * MM, -4.5 * MM]
    );
  });
  root.add(hardwareGroup);

  // =========================================================================
  // 9. BACK SHELL & MOUNTING BRACKET (Casing Belakang & Dudukan Dinding)
  // =========================================================================
  const backShell = new THREE.Group();
  backShell.name = "back_shell";
  backShell.userData = {
    componentId: "back_shell",
    explodedOffset: [0, 0, -54 * MM],
    labelAnchor: [28 * MM, -44 * MM, -20 * MM],
  };

  // Pelat belakang casing dengan 2 lubang keyhole untuk gantungan dinding
  const backPlateShape = createRoundedRectShape(CASE_W, CASE_H, CASE_R);
  addCircleHole(backPlateShape, 0, 36 * MM, 4.2 * MM, 20);
  addCircleHole(backPlateShape, 0, -34 * MM, 4.2 * MM, 20);
  const backPlateGeo = new THREE.ExtrudeGeometry(backPlateShape, {
    depth: 3.0 * MM,
    bevelEnabled: true,
    bevelThickness: 1.2 * MM,
    bevelSize: 1.2 * MM,
    bevelSegments: 3,
    curveSegments: 24,
  });
  addMesh(backShell, "back_face_plate", backPlateGeo, m.backAbs, [0, 0, -21.0 * MM]);

  // Dinding samping belakang casing + bukaan bawah untuk kabel USB/5V
  const backWallShape = createRoundedRectShape(CASE_W, CASE_H, CASE_R);
  const backInnerHole = createRoundedRectShape(CASE_W - 5.2 * MM, CASE_H - 5.2 * MM, CASE_R - 2.4 * MM);
  backWallShape.holes.push(backInnerHole);
  const backWallGeo = new THREE.ExtrudeGeometry(backWallShape, {
    depth: 19.5 * MM,
    bevelEnabled: false,
    curveSegments: 24,
  });
  addMesh(backShell, "back_side_walls", backWallGeo, m.backAbs, [0, 0, -18.0 * MM]);

  // Bos/kolom sekrup pojok M3 (sistem perawatan/buka casing)
  const cornerBosses = [
    [-34 * MM, 50 * MM],
    [34 * MM, 50 * MM],
    [-34 * MM, -50 * MM],
    [34 * MM, -50 * MM],
  ];
  cornerBosses.forEach(([bx, by], idx) => {
    addMesh(
      backShell,
      `back_corner_boss_${idx}`,
      new THREE.CylinderGeometry(3.2 * MM, 3.2 * MM, 18 * MM, 14),
      m.backAbs,
      [bx, by, -9 * MM],
      [Math.PI / 2, 0, 0]
    );
    addMesh(
      backShell,
      `back_service_screw_${idx}`,
      new THREE.CylinderGeometry(2.0 * MM, 2.0 * MM, 1.5 * MM, 12),
      m.stainless,
      [bx, by, -22.2 * MM],
      [Math.PI / 2, 0, 0]
    );
  });

  // Kanal potong/grommet bukaan USB di tepi bawah casing belakang
  addMesh(
    backShell,
    "back_usb_port_bezel",
    new THREE.BoxGeometry(13.0 * MM, 4.0 * MM, 7.5 * MM),
    m.epdmGasket,
    [ESP_X, -CASE_H / 2 + 0.5 * MM, -1.0 * MM]
  );

  // Pelat bracket dinding/tiang opsional di sisi belakang (-Z)
  addMesh(
    backShell,
    "wall_mounting_bracket_plate",
    new THREE.BoxGeometry(56 * MM, 86 * MM, 2.4 * MM),
    m.bracketMetal,
    [0, 0, -23.6 * MM]
  );
  for (const wy of [36 * MM, -34 * MM]) {
    addMesh(
      backShell,
      `wall_mount_anchor_pin_${wy > 0 ? "top" : "bot"}`,
      new THREE.CylinderGeometry(2.8 * MM, 2.8 * MM, 3.0 * MM, 14),
      m.stainless,
      [0, wy, -22.0 * MM],
      [Math.PI / 2, 0, 0]
    );
  }
  root.add(backShell);

  return root;
}

/**
 * Serializer glTF 2.0 biner (.glb) deterministik murni di Node.js.
 */
function exportSceneToGlbBuffer(rootObject) {
  rootObject.updateMatrixWorld(true);

  const nodes = [];
  const meshes = [];
  const materials = [];
  const accessors = [];
  const bufferViews = [];
  const materialIndexMap = new Map();
  const binChunks = [];
  let binByteLength = 0;

  function align4(len) {
    return (len + 3) & ~3;
  }

  function appendBufferView(typedArray, target) {
    const rawBytes = new Uint8Array(typedArray.buffer, typedArray.byteOffset, typedArray.byteLength);
    const paddedLen = align4(rawBytes.byteLength);
    const padded = new Uint8Array(paddedLen);
    padded.set(rawBytes);

    const viewIdx = bufferViews.length;
    bufferViews.push({
      buffer: 0,
      byteOffset: binByteLength,
      byteLength: rawBytes.byteLength,
      ...(target ? { target } : {}),
    });
    binChunks.push(padded);
    binByteLength += paddedLen;
    return viewIdx;
  }

  function getOrAddMaterial(mat) {
    if (materialIndexMap.has(mat)) {
      return materialIndexMap.get(mat);
    }
    const idx = materials.length;
    const baseColorFactor = [
      Number(mat.color.r.toFixed(6)),
      Number(mat.color.g.toFixed(6)),
      Number(mat.color.b.toFixed(6)),
      Number((mat.opacity ?? 1.0).toFixed(4)),
    ];
    const gltfMat = {
      name: mat.name || `Material_${idx}`,
      pbrMetallicRoughness: {
        baseColorFactor,
        metallicFactor: Number((mat.metalness ?? 0).toFixed(4)),
        roughnessFactor: Number((mat.roughness ?? 0.5).toFixed(4)),
      },
      doubleSided: false,
    };
    if (mat.transparent && mat.opacity < 1.0) {
      gltfMat.alphaMode = "BLEND";
    }
    if (mat.emissive && (mat.emissive.r > 0 || mat.emissive.g > 0 || mat.emissive.b > 0)) {
      const intensity = mat.emissiveIntensity ?? 1.0;
      gltfMat.emissiveFactor = [
        Math.min(1, Number((mat.emissive.r * intensity).toFixed(6))),
        Math.min(1, Number((mat.emissive.g * intensity).toFixed(6))),
        Math.min(1, Number((mat.emissive.b * intensity).toFixed(6))),
      ];
    }
    materials.push(gltfMat);
    materialIndexMap.set(mat, idx);
    return idx;
  }

  function serializeMesh(threeMesh) {
    const geom = threeMesh.geometry;
    const posAttr = geom.getAttribute("position");
    if (!geom.getAttribute("normal")) {
      geom.computeVertexNormals();
    }
    const normAttr = geom.getAttribute("normal");

    const posArray = new Float32Array(posAttr.count * 3);
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < posAttr.count; i += 1) {
      const x = posAttr.getX(i);
      const y = posAttr.getY(i);
      const z = posAttr.getZ(i);
      posArray[i * 3] = x;
      posArray[i * 3 + 1] = y;
      posArray[i * 3 + 2] = z;
      if (x < min[0]) min[0] = x;
      if (y < min[1]) min[1] = y;
      if (z < min[2]) min[2] = z;
      if (x > max[0]) max[0] = x;
      if (y > max[1]) max[1] = y;
      if (z > max[2]) max[2] = z;
    }

    const normArray = new Float32Array(normAttr.count * 3);
    for (let i = 0; i < normAttr.count; i += 1) {
      normArray[i * 3] = normAttr.getX(i);
      normArray[i * 3 + 1] = normAttr.getY(i);
      normArray[i * 3 + 2] = normAttr.getZ(i);
    }

    const posView = appendBufferView(posArray, 34962); // ARRAY_BUFFER
    const posAccessor = accessors.length;
    accessors.push({
      bufferView: posView,
      componentType: 5126, // FLOAT
      count: posAttr.count,
      type: "VEC3",
      min,
      max,
    });

    const normView = appendBufferView(normArray, 34962);
    const normAccessor = accessors.length;
    accessors.push({
      bufferView: normView,
      componentType: 5126,
      count: normAttr.count,
      type: "VEC3",
    });

    const primitive = {
      attributes: {
        POSITION: posAccessor,
        NORMAL: normAccessor,
      },
      material: getOrAddMaterial(threeMesh.material),
      mode: 4, // TRIANGLES
    };

    if (geom.index) {
      const useUint32 = posAttr.count > 65535;
      const idxArray = useUint32
        ? new Uint32Array(geom.index.array)
        : new Uint16Array(geom.index.array);
      const idxView = appendBufferView(idxArray, 34963); // ELEMENT_ARRAY_BUFFER
      const idxAccessor = accessors.length;
      accessors.push({
        bufferView: idxView,
        componentType: useUint32 ? 5125 : 5123, // UNSIGNED_INT : UNSIGNED_SHORT
        count: idxArray.length,
        type: "SCALAR",
      });
      primitive.indices = idxAccessor;
    }

    const meshIdx = meshes.length;
    meshes.push({
      name: threeMesh.name || `Mesh_${meshIdx}`,
      primitives: [primitive],
    });
    return meshIdx;
  }

  function visitNode(obj) {
    const nodeIdx = nodes.length;
    const nodeDef = {
      name: obj.name || `Node_${nodeIdx}`,
    };
    nodes.push(nodeDef);

    if (obj.position.x !== 0 || obj.position.y !== 0 || obj.position.z !== 0) {
      nodeDef.translation = [
        Number(obj.position.x.toFixed(6)),
        Number(obj.position.y.toFixed(6)),
        Number(obj.position.z.toFixed(6)),
      ];
    }
    if (
      obj.quaternion.x !== 0 ||
      obj.quaternion.y !== 0 ||
      obj.quaternion.z !== 0 ||
      obj.quaternion.w !== 1
    ) {
      nodeDef.rotation = [
        Number(obj.quaternion.x.toFixed(6)),
        Number(obj.quaternion.y.toFixed(6)),
        Number(obj.quaternion.z.toFixed(6)),
        Number(obj.quaternion.w.toFixed(6)),
      ];
    }
    if (obj.scale.x !== 1 || obj.scale.y !== 1 || obj.scale.z !== 1) {
      nodeDef.scale = [
        Number(obj.scale.x.toFixed(6)),
        Number(obj.scale.y.toFixed(6)),
        Number(obj.scale.z.toFixed(6)),
      ];
    }
    if (obj.userData && Object.keys(obj.userData).length > 0) {
      nodeDef.extras = obj.userData;
    }
    if (obj.isMesh) {
      nodeDef.mesh = serializeMesh(obj);
    }
    if (obj.children && obj.children.length > 0) {
      nodeDef.children = obj.children.map((child) => visitNode(child));
    }
    return nodeIdx;
  }

  const rootNodeIdx = visitNode(rootObject);
  const gltfJson = {
    asset: {
      version: "2.0",
      generator: "CNMS Smart Campus Noise Monitoring Device Builder",
    },
    scene: 0,
    scenes: [{ name: "CNMS_Device_Scene", nodes: [rootNodeIdx] }],
    nodes,
    meshes,
    materials,
    accessors,
    bufferViews,
    buffers: [{ byteLength: binByteLength }],
  };

  const jsonRaw = Buffer.from(JSON.stringify(gltfJson), "utf8");
  const jsonPaddedLen = align4(jsonRaw.byteLength);
  const jsonChunk = Buffer.alloc(jsonPaddedLen, 0x20); // pad dengan spasi
  jsonRaw.copy(jsonChunk);

  const binBuffer = Buffer.concat(binChunks.map((u8) => Buffer.from(u8)));
  const totalLen = 12 + 8 + jsonChunk.byteLength + 8 + binBuffer.byteLength;

  const glb = Buffer.alloc(totalLen);
  let offset = 0;
  glb.writeUInt32LE(0x46546c67, offset); offset += 4; // 'glTF'
  glb.writeUInt32LE(2, offset); offset += 4; // version 2
  glb.writeUInt32LE(totalLen, offset); offset += 4;

  glb.writeUInt32LE(jsonChunk.byteLength, offset); offset += 4;
  glb.writeUInt32LE(0x4e4f534a, offset); offset += 4; // 'JSON'
  jsonChunk.copy(glb, offset); offset += jsonChunk.byteLength;

  glb.writeUInt32LE(binBuffer.byteLength, offset); offset += 4;
  glb.writeUInt32LE(0x004e4942, offset); offset += 4; // 'BIN\0'
  binBuffer.copy(glb, offset);

  return { glb, gltfJson };
}

const sceneRoot = createDeviceScene();
const { glb, gltfJson } = exportSceneToGlbBuffer(sceneRoot);
fs.mkdirSync(path.dirname(OUTPUT_PATH), { recursive: true });
fs.writeFileSync(OUTPUT_PATH, glb);

console.log(
  `GLB generated: ${OUTPUT_PATH} (${(glb.byteLength / 1024).toFixed(1)} KB, ${gltfJson.nodes.length} nodes, ${gltfJson.meshes.length} meshes, ${gltfJson.materials.length} materials)`
);
