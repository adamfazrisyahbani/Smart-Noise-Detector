/**
 * Algoritma penataan label komponen 2D anti-tumpang-tindih (non-overlapping)
 * dengan leader line ke titik jangkar 3D di kanvas.
 */

function relaxColumnY(items, minY, maxY, minGap) {
  if (items.length === 0) return [];
  const sorted = [...items].sort((a, b) => a.anchorY - b.anchorY);
  const ys = sorted.map((it) => Math.max(minY, Math.min(maxY, it.anchorY)));

  // Pass ke bawah: jaga jarak minimum antar label
  for (let i = 1; i < ys.length; i += 1) {
    if (ys[i] < ys[i - 1] + minGap) {
      ys[i] = ys[i - 1] + minGap;
    }
  }

  // Pass ke atas jika melebihi batas bawah kontainer
  if (ys[ys.length - 1] > maxY) {
    ys[ys.length - 1] = maxY;
    for (let i = ys.length - 2; i >= 0; i -= 1) {
      if (ys[i] > ys[i + 1] - minGap) {
        ys[i] = ys[i + 1] - minGap;
      }
    }
  }

  // Clamp akhir dan ulangi dorong ringan ke bawah agar tetap tidak bertumpuk
  for (let i = 0; i < ys.length; i += 1) {
    if (ys[i] < minY) ys[i] = minY;
    if (i > 0 && ys[i] < ys[i - 1] + minGap) {
      ys[i] = Math.min(maxY, ys[i - 1] + minGap);
    }
  }

  return sorted.map((item, idx) => ({
    ...item,
    labelY: Number(ys[idx].toFixed(1)),
  }));
}

/**
 * Menghitung posisi label kolom kiri & kanan yang bebas tumpang-tindih.
 * @param {Array<{id:string, label:string, status:string, anchorX:number, anchorY:number}>} anchors
 * @param {number} width
 * @param {number} height
 */
export function computeNonOverlappingLabels(anchors, width, height) {
  if (!Array.isArray(anchors) || anchors.length === 0 || width <= 0 || height <= 0) {
    return [];
  }

  const centerX = width / 2;
  const compact = width < 560;
  const padX = compact ? 10 : 16;
  const minY = compact ? 18 : 22;
  const maxY = Math.max(minY + 40, height - (compact ? 22 : 26));
  const maxItemsPerCol = Math.max(1, Math.floor((maxY - minY) / (compact ? 24 : 30)) + 1);

  const visible = anchors.filter(
    (a) =>
      Number.isFinite(a.anchorX) &&
      Number.isFinite(a.anchorY) &&
      a.anchorX >= -40 &&
      a.anchorX <= width + 40 &&
      a.anchorY >= -40 &&
      a.anchorY <= height + 40
  );

  // Bagi kiri/kanan berdasarkan sisi proyeksi X, seimbangkan jika salah satu penuh
  const sortedByX = [...visible].sort((a, b) => a.anchorX - b.anchorX);
  const left = [];
  const right = [];
  for (const item of sortedByX) {
    if (item.anchorX <= centerX && left.length < Math.ceil(sortedByX.length / 2)) {
      left.push({ ...item, side: "left" });
    } else if (right.length < Math.ceil(sortedByX.length / 2)) {
      right.push({ ...item, side: "right" });
    } else {
      left.push({ ...item, side: "left" });
    }
  }

  const leftCapped = left.slice(0, maxItemsPerCol);
  const rightCapped = right.slice(0, maxItemsPerCol);

  const minGapLeft = Math.min(
    compact ? 24 : 32,
    leftCapped.length > 1 ? (maxY - minY) / (leftCapped.length - 1) : 32
  );
  const minGapRight = Math.min(
    compact ? 24 : 32,
    rightCapped.length > 1 ? (maxY - minY) / (rightCapped.length - 1) : 32
  );

  const laidLeft = relaxColumnY(leftCapped, minY, maxY, minGapLeft).map((item) => ({
    ...item,
    side: "left",
    labelX: padX,
    lineStartX: Math.min(width * 0.36, padX + (compact ? 116 : 152)),
  }));

  const laidRight = relaxColumnY(rightCapped, minY, maxY, minGapRight).map((item) => ({
    ...item,
    side: "right",
    labelX: width - padX,
    lineStartX: Math.max(width * 0.64, width - padX - (compact ? 116 : 152)),
  }));

  return [...laidLeft, ...laidRight];
}
