import { mountProductViewerPanel } from "/src/viewer3d/ViewerPanelUI.js";

const root = document.getElementById("standalone-viewer-root");
if (root) {
  mountProductViewerPanel(root, {
    standalone: true,
    cssHref: "/src/viewer3d/viewer3d.css",
    modelUrl: "/assets/models/cnms-device.glb",
  });
}
