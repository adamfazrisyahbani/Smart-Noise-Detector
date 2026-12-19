import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  COMPONENT_LIST,
  COMPONENT_METADATA,
  ENCLOSURE_ENVIRONMENTS,
  PRODUCT_BRANDING,
} from "../src/viewer3d/componentsMetadata.js";
import { computeNonOverlappingLabels } from "../src/viewer3d/labelLayout.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const DASHBOARD_DIR = path.resolve(__dirname, "..");

test("File binary GLB valid dan memuat seluruh sub-rakitan CNMS", () => {
  const glbPath = path.join(DASHBOARD_DIR, "assets/models/cnms-device.glb");
  assert.equal(fs.existsSync(glbPath), true, "cnms-device.glb harus tersedia");

  const buf = fs.readFileSync(glbPath);
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  assert.equal(buf.readUInt32LE(4), 2);
  assert.equal(buf.readUInt32LE(8), buf.byteLength);

  const jsonLen = buf.readUInt32LE(12);
  assert.equal(buf.toString("ascii", 16, 20), "JSON");
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));

  const rootNode = gltf.nodes[0];
  assert.equal(rootNode.name, "cnms_device_root");
  const childNames = new Set(rootNode.children.map((idx) => gltf.nodes[idx].name));

  for (const meta of COMPONENT_LIST) {
    assert.equal(childNames.has(meta.id), true, `Node ${meta.id} wajib ada di GLB`);
    const node = gltf.nodes.find((n) => n.name === meta.id);
    assert.ok(node.extras?.componentId === meta.id);
    assert.equal(Array.isArray(node.extras?.explodedOffset), true);
    assert.equal(node.extras.explodedOffset.length, 3);
    assert.equal(Array.isArray(node.extras?.labelAnchor), true);
  }
});

test("Metadata membedakan komponen terpilih vs usulan tanpa klaim palsu", () => {
  assert.equal(PRODUCT_BRANDING.title, "SMART CAMPUS NOISE MONITORING DEVICE");
  assert.equal(COMPONENT_METADATA.inmp441_sensor.status, "confirmed");
  assert.equal(COMPONENT_METADATA.esp32_devkit.status, "confirmed");

  const proposedIds = [
    "acoustic_guard",
    "carrier_pcb",
    "power_module",
    "status_led",
    "mounting_hardware",
    "front_shell",
    "back_shell",
  ];
  for (const id of proposedIds) {
    assert.equal(COMPONENT_METADATA[id].status, "proposed", `${id} harus berstatus usulan`);
  }

  const serialized = JSON.stringify({ COMPONENT_METADATA, ENCLOSURE_ENVIRONMENTS }).toLowerCase();
  assert.equal(serialized.includes("tersertifikasi"), false);
  assert.equal(serialized.includes("lulus uji ip"), false);
});

test("Algoritma label anti-tumpang-tindih memisahkan titik yang berdekatan", () => {
  // Simulasikan seluruh jangkar berkumpul di koordinat tengah yang sama
  const clusteredAnchors = COMPONENT_LIST.map((c, idx) => ({
    id: c.id,
    label: c.shortLabel,
    status: c.status,
    anchorX: 400 + (idx % 2 === 0 ? -5 : 5),
    anchorY: 270,
  }));

  const laid = computeNonOverlappingLabels(clusteredAnchors, 800, 540);
  assert.equal(laid.length, COMPONENT_LIST.length);

  for (const side of ["left", "right"]) {
    const col = laid.filter((item) => item.side === side).sort((a, b) => a.labelY - b.labelY);
    for (let i = 1; i < col.length; i += 1) {
      const gap = col[i].labelY - col[i - 1].labelY;
      assert.ok(gap >= 24, `Jarak antar label sisi ${side} terlalu rapat: ${gap}px`);
    }
  }
});

test("Halaman Alternatif A & B memakai vendor Three.js lokal tanpa CDN eksternal", () => {
  const indexHtml = fs.readFileSync(path.join(DASHBOARD_DIR, "index.html"), "utf8");
  const standaloneHtml = fs.readFileSync(
    path.join(DASHBOARD_DIR, "product-3d-viewer/index.html"),
    "utf8"
  );

  for (const html of [indexHtml, standaloneHtml]) {
    assert.match(html, /type="importmap"/);
    assert.match(html, /\/vendor\/three\/build\/three\.module\.js/);
    assert.doesNotMatch(html, /https:\/\/unpkg\.com|https:\/\/cdn\.jsdelivr\.net/);
  }
  assert.match(indexHtml, /data-route="product-preview"/);
  assert.match(indexHtml, /\/product-3d-viewer\//);
});
