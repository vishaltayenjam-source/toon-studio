#!/usr/bin/env python3
"""Prepare clean transparent RGBA chest-logo decal with zero AI redrawing.

- Preserves the original Meitei Mayek strokes, red brush circle, and red stamp seal intact.
- Performs soft distance-from-white matting to strip any jagged white fringe pixels.
- Adds a subtle 2px warm-ivory (#F4F1EA, ~75% opacity) outer print-edge halo ONLY around
  the black ink strokes so the emblem reads crisply against deep forest green (#14452F).
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import binary_dilation


def build_logo_decal(src_path, out_path, target_size=1024, halo_px=2):
    im = Image.open(src_path).convert("RGBA")
    if target_size and im.size != (target_size, target_size):
        # Downscale cleanly with premultiplied alpha so dark/red edges never fringe
        arr_f = np.array(im, dtype=np.float32) / 255.0
        a = arr_f[:, :, 3:4]
        premul = np.concatenate([arr_f[:, :, :3] * a, a], axis=2)
        im_pm = Image.fromarray((np.clip(premul, 0, 1) * 255).astype(np.uint8), "RGBA")
        im_pm = im_pm.resize((target_size, target_size), Image.LANCZOS)
        p = np.array(im_pm, dtype=np.float32) / 255.0
        pa = np.clip(p[:, :, 3:4], 0.0, 1.0)
        rgb = np.where(pa > 1e-4, p[:, :, :3] / np.maximum(pa, 1e-4), 0.0)
        arr = np.concatenate([np.clip(rgb, 0, 1) * 255.0, pa * 255.0], axis=2)
    else:
        arr = np.array(im, dtype=np.float32)

    r, g, b, a_orig = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]

    # Soft distance-from-white matting (preserves existing transparent regions too)
    dist_white = np.sqrt((255.0 - r) ** 2 + (255.0 - g) ** 2 + (255.0 - b) ** 2)
    # Fully transparent if distance < 18, smooth ramp up to 68 -> crisp anti-aliased edges
    white_matte = np.clip((dist_white - 18.0) / (68.0 - 18.0), 0.0, 1.0)
    alpha = (a_orig / 255.0) * white_matte

    # Detect black ink strokes ONLY (low luminance AND low chroma -> excludes red brush & seal!)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    black_ink_mask = (alpha > 0.28) & (lum < 95.0) & (chroma < 45.0)

    # Dilate black ink mask by exact halo_px (outer edge only)
    yy, xx = np.ogrid[-halo_px:halo_px + 1, -halo_px:halo_px + 1]
    struct = (xx * xx + yy * yy) <= (halo_px * halo_px)
    dilated = binary_dilation(black_ink_mask, structure=struct)
    halo_only = dilated & (~black_ink_mask)

    # Soften halo slightly for a realistic screen-printed edge
    halo_img = Image.fromarray((halo_only.astype(np.float32) * 255.0).astype(np.uint8), "L")
    halo_img = halo_img.filter(ImageFilter.GaussianBlur(radius=0.6))
    halo_a = (np.array(halo_img, dtype=np.float32) / 255.0) * 0.75  # ~75% opacity

    # Warm ivory halo layer (#F4F1EA = 244, 241, 234)
    h, w = r.shape
    halo_rgba = np.zeros((h, w, 4), dtype=np.float32)
    halo_rgba[:, :, 0] = 244.0
    halo_rgba[:, :, 1] = 241.0
    halo_rgba[:, :, 2] = 234.0
    halo_rgba[:, :, 3] = halo_a * 255.0

    # Original art layer with clean soft-matted alpha (zero redrawing!)
    fg_rgba = np.stack([r, g, b, alpha * 255.0], axis=2)

    base = Image.fromarray(np.clip(halo_rgba, 0, 255).astype(np.uint8), "RGBA")
    fg = Image.fromarray(np.clip(fg_rgba, 0, 255).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(base, fg)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, "PNG")
    print(
        f"Saved {out_path} ({out.size[0]}x{out.size[1]} RGBA, "
        f"black_ink_px={int(black_ink_mask.sum())}, halo_px={halo_px})"
    )
    return out_path


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--src", default="assets/branding/kei_logo.png")
    p.add_argument("--out", default="episodes/lookdev_v2_20s/assets/kei_logo_decal.png")
    p.add_argument("--size", type=int, default=1024)
    p.add_argument("--halo", type=int, default=2)
    args = p.parse_args()
    build_logo_decal(args.src, args.out, target_size=args.size, halo_px=args.halo)
