#!/usr/bin/env python3
"""Generate crisp 512x512 RGBA transparent toon face decals for TeenHero."""

from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent / "assets" / "faces"

# Draw at 2x resolution and downsample with Lanczos for crisp anti-aliased outlines.
SCALE = 2
SIZE = 512 * SCALE

INK = (43, 27, 61, 255)          # #2B1B3D
WHITE = (255, 255, 255, 255)     # #FFFFFF
BLUSH = (240, 158, 138, 110)     # #F09E8A, alpha ~110
MOUTH_DARK = (74, 35, 52, 255)   # #4A2334
TONGUE = (229, 115, 115, 255)    # #E57373


def S(val):
    return int(round(val * SCALE))


def _new_canvas():
    return Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))


def _draw_blush(draw):
    # Soft warm peach blush ovals under the outer corners of the eyes
    for cx in (116, 396):
        rx, ry = 32, 18
        cy = 310
        draw.ellipse(
            [S(cx - rx), S(cy - ry), S(cx + rx), S(cy + ry)],
            fill=BLUSH,
        )


def _draw_open_eye(draw, cx, cy, w=95, h=115, pupil_w=46, pupil_h=58, outline_w=10):
    hw, hh = w / 2, h / 2
    box = [S(cx - hw), S(cy - hh), S(cx + hw), S(cy + hh)]
    draw.ellipse(box, fill=WHITE, outline=INK, width=S(outline_w))

    # Pupil centered slightly inward/downward for friendly expression
    px, py = cx, cy + 5
    pw, ph = pupil_w / 2, pupil_h / 2
    draw.ellipse(
        [S(px - pw), S(py - ph), S(px + pw), S(py + ph)],
        fill=INK,
    )

    # Bright white top-left highlight dot + tiny secondary glint
    hx, hy, hr = px - pupil_w * 0.22, py - pupil_h * 0.26, max(7, pupil_w * 0.19)
    draw.ellipse(
        [S(hx - hr), S(hy - hr), S(hx + hr), S(hy + hr)],
        fill=WHITE,
    )
    gx, gy, gr = px + pupil_w * 0.20, py + pupil_h * 0.22, max(4, pupil_w * 0.085)
    draw.ellipse(
        [S(gx - gr), S(gy - gr), S(gx + gr), S(gy + gr)],
        fill=WHITE,
    )


def _draw_thick_arc(draw, bbox, start, end, color=INK, width=12):
    """Draw a rounded thick arc by stroking with rounded end-cap dots."""
    import math

    x0, y0, x1, y1 = [S(v) for v in bbox]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    steps = 96
    r = S(width) / 2
    for i in range(steps + 1):
        t = i / steps
        ang = math.radians(start + (end - start) * t)
        px = cx + rx * math.cos(ang)
        py = cy + ry * math.sin(ang)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _draw_eyebrows(draw, lift=0, tilt=0):
    # Thick rounded #2B1B3D eyebrows above the eyes
    # Left eyebrow
    _draw_thick_arc(
        draw,
        [124, 126 - lift + tilt, 224, 178 - lift - tilt],
        start=205,
        end=335,
        color=INK,
        width=13,
    )
    # Right eyebrow
    _draw_thick_arc(
        draw,
        [288, 126 - lift - tilt, 388, 178 - lift + tilt],
        start=205,
        end=335,
        color=INK,
        width=13,
    )


def _draw_d_smile(img, cx=256, top_y=328, w=124, h=76, with_teeth=False):
    """Open cheerful D-smile with #4A2334 interior, #E57373 tongue, and #2B1B3D outline."""
    hw = w / 2
    mask = Image.new("L", (SIZE, SIZE), 0)
    md = ImageDraw.Draw(mask)
    # D-shape: ellipse clipped below top_y
    ellipse_box = [S(cx - hw), S(top_y - h * 0.72), S(cx + hw), S(top_y + h)]
    md.chord(ellipse_box, start=0, end=180, fill=255)

    mouth_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ml = ImageDraw.Draw(mouth_layer)
    ml.rectangle([0, 0, SIZE, SIZE], fill=MOUTH_DARK)

    # Tongue oval at the bottom center of mouth
    tx, ty, trx, try_ = cx, top_y + h * 0.80, w * 0.34, h * 0.44
    ml.ellipse(
        [S(tx - trx), S(ty - try_), S(tx + trx), S(ty + try_)],
        fill=TONGUE,
    )

    if with_teeth:
        # Clean white upper teeth band for the big joyful grin
        ml.rectangle(
            [S(cx - hw - 4), S(top_y - 2), S(cx + hw + 4), S(top_y + h * 0.28)],
            fill=WHITE,
        )

    img.paste(mouth_layer, (0, 0), mask)

    # Thick crisp outline around the D-shape
    d = ImageDraw.Draw(img)
    outline_w = S(9)
    d.arc(ellipse_box, start=0, end=180, fill=INK, width=outline_w)
    d.line([S(cx - hw), S(top_y + h * 0.14), S(cx + hw), S(top_y + h * 0.14)], fill=INK, width=outline_w)
    # Rounded corner caps
    r = outline_w / 2
    for px in (S(cx - hw), S(cx + hw)):
        py = S(top_y + h * 0.14)
        d.ellipse([px - r, py - r, px + r, py + r], fill=INK)


def make_happy():
    img = _new_canvas()
    draw = ImageDraw.Draw(img)
    _draw_blush(draw)
    _draw_open_eye(draw, 174, 240, w=95, h=115, pupil_w=48, pupil_h=60)
    _draw_open_eye(draw, 338, 240, w=95, h=115, pupil_w=48, pupil_h=60)
    _draw_eyebrows(draw, lift=0, tilt=0)
    _draw_d_smile(img, cx=256, top_y=328, w=122, h=70, with_teeth=False)
    return img.resize((512, 512), Image.LANCZOS)


def make_blink():
    img = _new_canvas()
    draw = ImageDraw.Draw(img)
    _draw_blush(draw)
    # Happy curved closed eyes (^ ^)
    _draw_thick_arc(draw, [126, 224, 222, 304], start=195, end=345, color=INK, width=13)
    _draw_thick_arc(draw, [290, 224, 386, 304], start=195, end=345, color=INK, width=13)
    _draw_eyebrows(draw, lift=-4, tilt=0)
    _draw_d_smile(img, cx=256, top_y=328, w=116, h=64, with_teeth=False)
    return img.resize((512, 512), Image.LANCZOS)


def make_shocked():
    img = _new_canvas()
    draw = ImageDraw.Draw(img)
    _draw_blush(draw)
    # Wide eyes with smaller pupils
    _draw_open_eye(draw, 174, 242, w=100, h=124, pupil_w=30, pupil_h=38, outline_w=10)
    _draw_open_eye(draw, 338, 242, w=100, h=124, pupil_w=30, pupil_h=38, outline_w=10)
    # Raised eyebrows
    _draw_eyebrows(draw, lift=26, tilt=0)
    # Rounded open O-mouth with dark #4A2334 interior and tongue peek
    cx, cy, rx, ry = 256, 368, 34, 44
    box = [S(cx - rx), S(cy - ry), S(cx + rx), S(cy + ry)]
    draw.ellipse(box, fill=MOUTH_DARK, outline=INK, width=S(9))
    draw.ellipse(
        [S(cx - 20), S(cy + 8), S(cx + 20), S(cy + 36)],
        fill=TONGUE,
    )
    draw.ellipse(box, outline=INK, width=S(9))
    return img.resize((512, 512), Image.LANCZOS)


def make_grin():
    img = _new_canvas()
    draw = ImageDraw.Draw(img)
    _draw_blush(draw)
    _draw_open_eye(draw, 174, 240, w=95, h=115, pupil_w=50, pupil_h=62)
    _draw_open_eye(draw, 338, 240, w=95, h=115, pupil_w=50, pupil_h=62)
    _draw_eyebrows(draw, lift=10, tilt=-2)
    _draw_d_smile(img, cx=256, top_y=320, w=148, h=86, with_teeth=True)
    return img.resize((512, 512), Image.LANCZOS)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    faces = {
        "happy.png": make_happy(),
        "blink.png": make_blink(),
        "shocked.png": make_shocked(),
        "grin.png": make_grin(),
    }
    for filename, img in faces.items():
        path = OUT_DIR / filename
        img.save(path, "PNG")
        print(f"Saved {path} ({img.size[0]}x{img.size[1]} {img.mode})")


if __name__ == "__main__":
    main()
