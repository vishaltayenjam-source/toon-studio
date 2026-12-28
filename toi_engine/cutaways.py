#!/usr/bin/env python3
"""Generate exact bold TOI-style 512x512 RGBA transparent face decals (3x supersampled),
rich comic-polished 1920x1080 2D cutaways, HUD badges, and contact sheets."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def load_font(size, bold=True):
    p = FONT_BOLD if bold else FONT_REG
    return ImageFont.truetype(p, size) if Path(p).is_file() else ImageFont.load_default()


INK = (36, 22, 70, 255)         # #241646 bold indigo-violet ink
IRIS_PURP = (94, 62, 168, 255)  # sparkling iris lower glow like TOI babies/hero!
CREAM = (247, 239, 228, 255)
WHITE = (255, 255, 255, 255)
TEAL = (11, 132, 216, 255)
TEAL_DK = (7, 83, 158, 255)
GREEN = (34, 197, 94, 255)
BLUE = (37, 99, 235, 255)
RED = (239, 68, 68, 255)
RED_DK = (153, 27, 27, 255)
AMBER = (245, 184, 65, 255)
SLATE = (56, 66, 98, 255)
SLATE_DK = (30, 22, 56, 255)
MOUTH_DARK = (92, 34, 62, 255)
TONGUE = (244, 114, 138, 255)
SWEAT = (125, 211, 252, 255)

# ============================================================
# 1. EXACT BOLD TOI-STYLE FACE DECALS (512x512, 3x supersample!)
# ============================================================
SC = 3
SZ = 512 * SC


def _s(v):
    return int(round(v * SC))


def _pill_bar(draw, p1, p2, width=28, color=INK):
    """Bold solid rounded pill eyebrow / line matching TOI frames exactly!"""
    x1, y1, x2, y2 = _s(p1[0]), _s(p1[1]), _s(p2[0]), _s(p2[1])
    w = _s(width)
    draw.line([(x1, y1), (x2, y2)], fill=color, width=w)
    r = w / 2
    for px, py in ((x1, y1), (x2, y2)):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _curved_pill(draw, bbox, start, end, width=26, color=INK, steps=100):
    x0, y0, x1, y1 = [_s(v) for v in bbox]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    r = _s(width) / 2
    for i in range(steps + 1):
        ang = math.radians(start + (end - start) * (i / steps))
        px, py = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _soft_blush(img, cy=324, alpha=135):
    """Soft airbrushed radial pink blush glow (zero harsh hard ovals!)."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for cx in (110, 402):
        ld.ellipse([_s(cx - 46), _s(cy - 26), _s(cx + 46), _s(cy + 26)], fill=(255, 138, 146, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=_s(16)))
    img.alpha_composite(layer)


def _bold_solid_eye(draw, cx, cy, w=74, h=96, lid=0.0):
    """Signature TOI solid dark-indigo glossy pill eye (with optional flat heavy smug lid!)."""
    hw, hh = w / 2, h / 2
    box = [_s(cx - hw), _s(cy - hh), _s(cx + hw), _s(cy + hh)]
    draw.ellipse(box, fill=INK)
    if lid > 0.0:
        # Clean flat half-lid slice straight across the top of the bold solid oval!
        lid_y = _s(cy - hh + h * lid)
        draw.rectangle([box[0] - _s(10), box[1] - _s(10), box[2] + _s(10), lid_y], fill=(0, 0, 0, 0))
        _pill_bar(draw, (cx - hw - 10, cy - hh + h * lid), (cx + hw + 10, cy - hh + h * lid), width=18, color=INK)
    else:
        # Crisp glossy upper highlight glint inside solid eye
        draw.ellipse([_s(cx - hw * 0.48), _s(cy - hh * 0.56), _s(cx - hw * 0.02), _s(cy - hh * 0.08)], fill=WHITE)
        draw.ellipse([_s(cx + hw * 0.14), _s(cy + hh * 0.18), _s(cx + hw * 0.40), _s(cy + hh * 0.44)], fill=IRIS_PURP)


def _sparkle_eye(draw, cx, cy, w=92, h=110, pupil_scale=1.0):
    """Giant sparkling dark-indigo + purple-iris anime eye matching TOI happy/shocked/cute shots."""
    hw, hh = w / 2, h / 2
    box = [_s(cx - hw), _s(cy - hh), _s(cx + hw), _s(cy + hh)]
    draw.ellipse(box, fill=INK)
    # Lower violet iris shimmer glow
    iw, ih = hw * 0.72 * pupil_scale, hh * 0.48 * pupil_scale
    draw.ellipse([_s(cx - iw), _s(cy + hh * 0.04), _s(cx + iw), _s(cy + hh * 0.86)], fill=IRIS_PURP)
    # Dark inner pupil core
    pw, ph = hw * 0.48 * pupil_scale, hh * 0.44 * pupil_scale
    draw.ellipse([_s(cx - pw), _s(cy - ph * 0.65), _s(cx + pw), _s(cy + ph * 1.1)], fill=INK)
    # Big crisp white primary catchlight + smaller sparkle dot
    draw.ellipse([_s(cx - hw * 0.52), _s(cy - hh * 0.62), _s(cx - hw * 0.02), _s(cy - hh * 0.10)], fill=WHITE)
    draw.ellipse([_s(cx + hw * 0.18), _s(cy + hh * 0.24), _s(cx + hw * 0.46), _s(cy + hh * 0.54)], fill=WHITE)


def _sweat_drop(draw, cx, cy, s=1.0):
    pts = [(_s(cx), _s(cy - 30 * s)), (_s(cx + 18 * s), _s(cy + 8 * s)), (_s(cx), _s(cy + 26 * s)), (_s(cx - 18 * s), _s(cy + 8 * s))]
    draw.polygon(pts, fill=SWEAT)
    draw.ellipse([_s(cx - 18 * s), _s(cy - 2 * s), _s(cx + 18 * s), _s(cy + 28 * s)], fill=SWEAT, outline=INK, width=_s(7))
    draw.line([pts[0], (_s(cx + 17 * s), _s(cy + 8 * s))], fill=INK, width=_s(7))
    draw.line([pts[0], (_s(cx - 17 * s), _s(cy + 8 * s))], fill=INK, width=_s(7))
    draw.ellipse([_s(cx - 7 * s), _s(cy + 2 * s), _s(cx + 2 * s), _s(cy + 13 * s)], fill=WHITE)


def _d_mouth(img, cx=256, top_y=334, w=122, h=74, teeth=False):
    hw = w / 2
    mask = Image.new("L", (SZ, SZ), 0)
    md = ImageDraw.Draw(mask)
    box = [_s(cx - hw), _s(top_y - h * 0.72), _s(cx + hw), _s(top_y + h)]
    md.chord(box, start=0, end=180, fill=255)
    layer = Image.new("RGBA", (SZ, SZ), MOUTH_DARK)
    ml = ImageDraw.Draw(layer)
    ml.ellipse([_s(cx - w * 0.34), _s(top_y + h * 0.34), _s(cx + w * 0.34), _s(top_y + h * 1.24)], fill=TONGUE)
    if teeth:
        ml.rectangle([_s(cx - hw - 4), _s(top_y - 2), _s(cx + hw + 4), _s(top_y + h * 0.30)], fill=WHITE)
    img.paste(layer, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.arc(box, start=0, end=180, fill=INK, width=_s(13))
    _pill_bar(d, (cx - hw, top_y + h * 0.14), (cx + hw, top_y + h * 0.14), width=13, color=INK)


def make_face(expr):
    img = Image.new("RGBA", (SZ, SZ), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if expr == "smug":
        # EXACT signature TOI look from ref frames dld7es / j8q1rj / m1hapq!
        _soft_blush(img, alpha=110)
        _bold_solid_eye(d, 174, 248, w=78, h=100, lid=0.38)
        _bold_solid_eye(d, 338, 248, w=78, h=100, lid=0.38)
        _pill_bar(d, (124, 152), (218, 162), width=26)            # bold flat left brow
        _curved_pill(d, [288, 114, 392, 168], 200, 340, width=25) # bold cocked right brow
        _curved_pill(d, [212, 314, 304, 368], 24, 156, width=20)  # confident simple smile
    elif expr == "bored":
        _bold_solid_eye(d, 174, 252, w=78, h=96, lid=0.48)
        _bold_solid_eye(d, 338, 252, w=78, h=96, lid=0.48)
        _pill_bar(d, (126, 164), (220, 170), width=26)
        _pill_bar(d, (292, 170), (386, 164), width=26)
        _pill_bar(d, (220, 358), (292, 358), width=20)
    elif expr == "happy":
        _soft_blush(img, alpha=145)
        _sparkle_eye(d, 174, 246, w=92, h=110)
        _sparkle_eye(d, 338, 246, w=92, h=110)
        _curved_pill(d, [126, 128, 224, 176], 205, 335, width=24)
        _curved_pill(d, [288, 128, 386, 176], 205, 335, width=24)
        _d_mouth(img, top_y=334, w=122, h=70)
    elif expr == "grin":
        _soft_blush(img, alpha=155)
        _sparkle_eye(d, 174, 246, w=92, h=112)
        _sparkle_eye(d, 338, 246, w=92, h=112)
        _curved_pill(d, [122, 118, 222, 168], 200, 340, width=24)
        _curved_pill(d, [290, 118, 390, 168], 200, 340, width=24)
        _d_mouth(img, top_y=326, w=156, h=88, teeth=True)
    elif expr == "blink":
        _soft_blush(img, alpha=140)
        _curved_pill(d, [128, 224, 222, 304], 195, 345, width=24)
        _curved_pill(d, [290, 224, 384, 304], 195, 345, width=24)
        _curved_pill(d, [128, 140, 222, 184], 205, 335, width=22)
        _curved_pill(d, [290, 140, 384, 184], 205, 335, width=22)
        _d_mouth(img, top_y=334, w=116, h=64)
    elif expr == "shocked":
        _soft_blush(img, alpha=95)
        # Wide white sclera + bold thick ring + tiny dark pupils for extreme shock pop!
        for cx in (174, 338):
            d.ellipse([_s(cx - 56), _s(182), _s(cx + 56), _s(314)], fill=WHITE, outline=INK, width=_s(15))
            d.ellipse([_s(cx - 19), _s(230), _s(cx + 19), _s(276)], fill=INK)
            d.ellipse([_s(cx - 10), _s(236), _s(cx - 1), _s(248)], fill=WHITE)
        _curved_pill(d, [122, 102, 222, 152], 205, 335, width=24)
        _curved_pill(d, [290, 102, 390, 152], 205, 335, width=24)
        box = [_s(216), _s(334), _s(296), _s(426)]
        d.ellipse(box, fill=MOUTH_DARK, outline=INK, width=_s(13))
        d.ellipse([_s(232), _s(384), _s(280), _s(416)], fill=TONGUE)
        d.ellipse(box, outline=INK, width=_s(13))
        _sweat_drop(d, 434, 174, 1.05)
    elif expr == "strained":
        _bold_solid_eye(d, 174, 250, w=78, h=96, lid=0.28)
        _bold_solid_eye(d, 338, 250, w=78, h=96, lid=0.28)
        _pill_bar(d, (120, 140), (222, 184), width=28)
        _pill_bar(d, (290, 184), (392, 140), width=28)
        box = [_s(190), _s(334), _s(322), _s(398)]
        d.rounded_rectangle(box, radius=_s(22), fill=WHITE, outline=INK, width=_s(13))
        _pill_bar(d, (194, 366), (318, 366), width=8)
        for gx in (224, 256, 288):
            _pill_bar(d, (gx, 340), (gx, 392), width=7)
        _sweat_drop(d, 78, 190, 1.05)
        _sweat_drop(d, 434, 198, 0.90)
    elif expr == "sweat":
        _soft_blush(img, alpha=110)
        _sparkle_eye(d, 174, 248, w=88, h=104, pupil_scale=0.72)
        _sparkle_eye(d, 338, 248, w=88, h=104, pupil_scale=0.72)
        _pill_bar(d, (124, 166), (220, 134), width=24)
        _pill_bar(d, (292, 134), (388, 166), width=24)
        _curved_pill(d, [206, 344, 306, 404], 200, 340, width=18)
        _sweat_drop(d, 430, 170, 1.1)
    elif expr == "determined":
        _bold_solid_eye(d, 174, 248, w=80, h=96, lid=0.22)
        _bold_solid_eye(d, 338, 248, w=80, h=96, lid=0.22)
        _pill_bar(d, (122, 138), (224, 178), width=28)
        _pill_bar(d, (288, 178), (390, 138), width=28)
        _curved_pill(d, [212, 326, 300, 376], 20, 160, width=20)
    elif expr == "laugh":
        _soft_blush(img, alpha=155)
        _curved_pill(d, [126, 212, 224, 290], 195, 345, width=26)
        _curved_pill(d, [288, 212, 386, 290], 195, 345, width=26)
        _curved_pill(d, [126, 122, 224, 170], 205, 335, width=24)
        _curved_pill(d, [288, 122, 386, 170], 205, 335, width=24)
        _d_mouth(img, top_y=320, w=164, h=96, teeth=True)
    elif expr == "warm":
        _soft_blush(img, cy=312, alpha=130)
        _curved_pill(d, [130, 226, 220, 292], 195, 345, width=24)
        _curved_pill(d, [292, 226, 382, 292], 195, 345, width=24)
        _curved_pill(d, [128, 138, 222, 182], 205, 335, width=22)
        _curved_pill(d, [290, 138, 384, 182], 205, 335, width=22)
        _curved_pill(d, [202, 314, 310, 374], 20, 160, width=20)
    elif expr == "wink":
        _soft_blush(img, alpha=145)
        _sparkle_eye(d, 174, 246, w=88, h=106)
        _curved_pill(d, [290, 224, 386, 296], 195, 345, width=26)
        _curved_pill(d, [124, 126, 222, 174], 205, 335, width=24)
        _curved_pill(d, [290, 136, 386, 180], 205, 335, width=22)
        _curved_pill(d, [200, 312, 314, 380], 18, 158, width=20)
    elif expr == "calm":
        _bold_solid_eye(d, 174, 250, w=74, h=90, lid=0.35)
        _bold_solid_eye(d, 338, 250, w=74, h=90, lid=0.35)
        _curved_pill(d, [128, 144, 222, 186], 205, 335, width=22)
        _curved_pill(d, [290, 144, 384, 186], 205, 335, width=22)
        _curved_pill(d, [212, 326, 300, 374], 25, 155, width=18)
    elif expr == "deadpan_flat":
        # Ultra-clean TOI deadpan hero face: heavy flat indigo brows, half-lidded glossy eyes, flat line mouth
        _bold_solid_eye(d, 172, 252, w=78, h=94, lid=0.46)
        _bold_solid_eye(d, 340, 252, w=78, h=94, lid=0.46)
        _pill_bar(d, (118, 162), (222, 166), width=28)
        _pill_bar(d, (290, 166), (394, 162), width=28)
        _pill_bar(d, (218, 356), (294, 356), width=19)
    elif expr == "deadpan_blink":
        # Single slow neutral closed-eye blink for deadpan beats (no goofy grin!)
        _pill_bar(d, (130, 258), (216, 258), width=22)
        _pill_bar(d, (296, 258), (382, 258), width=22)
        _pill_bar(d, (118, 168), (222, 172), width=28)
        _pill_bar(d, (290, 172), (394, 168), width=28)
        _pill_bar(d, (218, 356), (294, 356), width=19)
    elif expr == "smug_smirk":
        # Cocky rival smirk: tilted heavy brows, sharp half-lids, asymmetric smirk
        _bold_solid_eye(d, 172, 248, w=78, h=96, lid=0.36)
        _bold_solid_eye(d, 340, 248, w=78, h=96, lid=0.36)
        _pill_bar(d, (118, 148), (222, 164), width=28)
        _curved_pill(d, [286, 114, 396, 168], 198, 342, width=28)
        _curved_pill(d, [218, 326, 316, 372], 14, 142, width=20)
    elif expr == "skeptical_brow":
        # Confused/rattled reaction: one brow shot way up, one narrowed flat, tight uncertain mouth
        _bold_solid_eye(d, 172, 254, w=76, h=88, lid=0.36)
        _bold_solid_eye(d, 340, 244, w=82, h=104, lid=0.06)
        _pill_bar(d, (118, 174), (222, 180), width=28)
        _curved_pill(d, [286, 98, 396, 154], 198, 342, width=28)
        _pill_bar(d, (216, 360), (296, 350), width=19)
    elif expr == "talk_open":
        # Clean deadpan talking open mouth (for RMS lip-sync on Kei/Devon)
        _bold_solid_eye(d, 172, 250, w=78, h=94, lid=0.40)
        _bold_solid_eye(d, 340, 250, w=78, h=94, lid=0.40)
        _pill_bar(d, (118, 158), (222, 164), width=28)
        _pill_bar(d, (290, 164), (394, 158), width=28)
        box = [_s(216), _s(336), _s(296), _s(388)]
        d.rounded_rectangle(box, radius=_s(20), fill=MOUTH_DARK, outline=INK, width=_s(13))
        d.ellipse([_s(232), _s(364), _s(280), _s(384)], fill=TONGUE)
        d.rounded_rectangle(box, radius=_s(20), outline=INK, width=_s(13))
    elif expr == "talk_closed":
        _bold_solid_eye(d, 172, 250, w=78, h=94, lid=0.40)
        _bold_solid_eye(d, 340, 250, w=78, h=94, lid=0.40)
        _pill_bar(d, (118, 158), (222, 164), width=28)
        _pill_bar(d, (290, 164), (394, 158), width=28)
        _pill_bar(d, (224, 358), (288, 358), width=19)
    elif expr == "devon_talk_open":
        _bold_solid_eye(d, 172, 248, w=78, h=96, lid=0.34)
        _bold_solid_eye(d, 340, 248, w=78, h=96, lid=0.34)
        _pill_bar(d, (118, 148), (222, 164), width=28)
        _curved_pill(d, [286, 114, 396, 168], 198, 342, width=28)
        box = [_s(212), _s(330), _s(306), _s(392)]
        d.rounded_rectangle(box, radius=_s(22), fill=MOUTH_DARK, outline=INK, width=_s(13))
        d.rectangle([_s(220), _s(336), _s(298), _s(350)], fill=WHITE)
        d.ellipse([_s(232), _s(364), _s(286), _s(388)], fill=TONGUE)
        d.rounded_rectangle(box, radius=_s(22), outline=INK, width=_s(13))
    elif expr == "devon_talk_closed":
        return make_face("smug_smirk")
    else:
        return make_face("smug")

    return img.resize((512, 512), Image.LANCZOS)


def generate_all_faces(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    exprs = [
        "happy", "blink", "shocked", "grin", "bored",
        "smug", "strained", "sweat", "determined", "laugh",
        "warm", "wink", "calm",
        "deadpan_flat", "deadpan_blink", "smug_smirk", "skeptical_brow",
        "talk_open", "talk_closed", "devon_talk_open", "devon_talk_closed",
    ]
    for e in exprs:
        make_face(e).save(out_dir / f"{e}.png", "PNG")
    return exprs


# ============================================================
# 2. RICH COMIC-POLISHED 1920x1080 2D CUTAWAYS
# ============================================================
def _bg_card(title, subtitle, accent=TEAL_DK, bg=(250, 242, 228, 255)):
    W, H = 1920, 1080
    img = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(img)
    # Soft gradient depth stripes + subtle blueprint dots
    for y in range(0, H, 12):
        tint = int(12 * (y / H))
        c = (max(0, bg[0] - tint), max(0, bg[1] - tint), max(0, bg[2] - tint // 2), 255)
        d.rectangle([0, y, W, y + 12], fill=c)
    for gx in range(60, W, 64):
        for gy in range(60, H, 64):
            d.ellipse([gx - 3, gy - 3, gx + 3, gy + 3], fill=(36, 22, 70, 28))
    # Outer crisp frame over warm cream blueprint background (zero dark fill hiding labels!)
    d.rounded_rectangle([36, 36, W - 40, H - 40], radius=40, outline=INK, width=14)
    # Bold header banner with offset solid indigo drop shadow
    d.rounded_rectangle([94, 82, W - 78, 216], radius=28, fill=INK)
    d.rounded_rectangle([84, 72, W - 88, 206], radius=28, fill=accent, outline=INK, width=10)
    d.text((130, 92), title, font=load_font(58, True), fill=WHITE)
    d.text((130, 158), subtitle, font=load_font(28, False), fill=(255, 248, 234, 255))
    return img, d


def _draw_meter_bar(d, x, y, w, h, frac, fill_col, label, val_text):
    d.rounded_rectangle([x + 8, y + 8, x + w + 8, y + h + 8], radius=24, fill=INK)
    d.rounded_rectangle([x, y, x + w, y + h], radius=24, fill=WHITE, outline=INK, width=9)
    fw = max(32, int(w * max(0.02, min(1.0, frac))))
    d.rounded_rectangle([x + 8, y + 8, x + fw - 8, y + h - 8], radius=16, fill=fill_col, outline=INK, width=5)
    d.text((x + 6, y - 54), label, font=load_font(34, True), fill=INK)
    if frac < 0.72:
        d.text((x + fw + 24, y + h // 2), val_text, font=load_font(38, True), fill=INK, anchor="lm")
    else:
        d.text((x + 32, y + h // 2), val_text, font=load_font(38, True), fill=WHITE, anchor="lm")


def _footer_pill(d, text, fill_col=AMBER, text_col=INK, y0=866, y1=972):
    d.rounded_rectangle([208, y0 + 10, 1728, y1 + 10], radius=30, fill=INK)
    d.rounded_rectangle([200, y0, 1720, y1], radius=30, fill=fill_col, outline=INK, width=10)
    d.text((960, (y0 + y1) // 2), text, font=load_font(38, True), fill=text_col, anchor="mm")


def _draw_arrow(d, p1, p2, col, width=18, head=38):
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    shaft_end = (p2[0] - head * 0.62 * math.cos(ang), p2[1] - head * 0.62 * math.sin(ang))
    d.line([p1, shaft_end], fill=INK, width=width + 12)
    d.line([p1, shaft_end], fill=col, width=width)
    a1 = (p2[0] - head * math.cos(ang - 0.52), p2[1] - head * math.sin(ang - 0.52))
    a2 = (p2[0] - head * math.cos(ang + 0.52), p2[1] - head * math.sin(ang + 0.52))
    d.polygon([p2, a1, a2], fill=col, outline=INK, width=6)


def make_cutaway_weight_10g():
    img, d = _bg_card("10 G GRAVITY IMPACT", "SAME BODY MASS — 10X DOWNWARD WEIGHT", RED_DK)
    _draw_meter_bar(d, 140, 325, 1620, 98, 0.10, BLUE, "NORMAL MORNING (1 G)", "62 KG")
    _draw_meter_bar(d, 140, 515, 1620, 98, 0.70, TEAL_DK, "GRAND PIANO", "480 KG")
    _draw_meter_bar(d, 140, 705, 1620, 98, 0.96, RED, "LEO AT 10 G [LOCKED]", "620 KG !!")
    _footer_pill(d, "LOCKED UNTIL 12:00 AM  •  17 HOURS LEFT", AMBER, INK)
    return img


def make_cutaway_watch_rules():
    img, d = _bg_card("BRASS GRAVITY DIAL — RULES", "EVERY MORNING AT 6:59 AM, PICK ONE SETTING", SLATE_DK)
    cards = [
        (110, GREEN, "0.1 G", "FEATHER MODE", "6.2 KG", "Float & bounce"),
        (560, BLUE, "1 G", "NORMAL MODE", "62 KG", "Everyday life"),
        (1010, AMBER, "10 G", "IRON MODE", "620 KG", "Cracks tiles"),
        (1460, RED, "100 G", "GLASS SEAL", "6,200 KG", "DO NOT BREAK"),
    ]
    for x, col, big, name, wt, sub in cards:
        cx = x + 180
        d.rounded_rectangle([x + 10, 297, x + 370, 812], radius=36, fill=INK)
        d.rounded_rectangle([x, 285, x + 360, 800], radius=36, fill=col, outline=INK, width=10)
        d.rounded_rectangle([x + 28, 320, x + 332, 470], radius=24, fill=WHITE, outline=INK, width=7)
        d.text((cx, 395), big, font=load_font(68, True), fill=INK, anchor="mm")
        d.text((cx, 535), name, font=load_font(30, True), fill=WHITE, anchor="mm")
        d.text((cx, 625), wt, font=load_font(52, True), fill=INK, anchor="mm")
        d.text((cx, 715), sub, font=load_font(28, True), fill=WHITE, anchor="mm")
    _footer_pill(d, "CLASP LOCKS AT 7:00 AM  •  RESETS AT MIDNIGHT", SLATE, WHITE)
    return img


def make_cutaway_soccer_recoil():
    img, d = _bg_card("NEWTON'S 3RD LAW (0.1 G)", "EQUAL & OPPOSITE FORCE = LEO FLIES BACKWARD", BLUE)
    _draw_arrow(d, (410, 565), (125, 565), RED, width=22, head=56)
    d.text((260, 492), "RECOIL!", font=load_font(36, True), fill=RED_DK, anchor="mm")
    d.rounded_rectangle([430, 405, 800, 745], radius=48, fill=INK)
    d.rounded_rectangle([420, 395, 790, 735], radius=48, fill=TEAL, outline=INK, width=12)
    d.text((605, 515), "LEO", font=load_font(76, True), fill=WHITE, anchor="mm")
    d.text((605, 625), "6.2 KG", font=load_font(52, True), fill=AMBER, anchor="mm")
    d.rounded_rectangle([865, 490, 1195, 660], radius=28, fill=INK)
    d.rounded_rectangle([855, 480, 1185, 650], radius=28, fill=AMBER, outline=INK, width=10)
    d.text((1020, 530), "KICK FORCE", font=load_font(36, True), fill=INK, anchor="mm")
    d.text((1020, 598), "140 N →", font=load_font(40, True), fill=RED_DK, anchor="mm")
    _draw_arrow(d, (1195, 565), (1380, 565), GREEN, width=22, head=54)
    d.ellipse([1400, 435, 1680, 715], fill=INK)
    d.ellipse([1390, 425, 1670, 705], fill=WHITE, outline=INK, width=12)
    d.text((1530, 530), "BALL", font=load_font(50, True), fill=INK, anchor="mm")
    d.text((1530, 602), "0.45 KG", font=load_font(34, True), fill=RED_DK, anchor="mm")
    _footer_pill(d, "AT 0.1 G, YOU DON'T KICK THE BALL — IT KICKS YOU.", WHITE, INK)
    return img


def make_cutaway_force_vector():
    img, d = _bg_card("FORCE LOAD: F = m × g", "SPINE & KNEE COMPRESSION — 1 G vs 10 G", TEAL_DK)
    d.rounded_rectangle([130, 275, 910, 855], radius=36, fill=INK)
    d.rounded_rectangle([120, 265, 900, 845], radius=36, fill=WHITE, outline=INK, width=10)
    d.text((510, 315), "1 G NORMAL", font=load_font(44, True), fill=BLUE, anchor="mm")
    d.ellipse([458, 365, 562, 469], fill=(252, 248, 248, 255), outline=INK, width=9)
    d.rounded_rectangle([442, 470, 578, 615], radius=30, fill=TEAL, outline=INK, width=9)
    _draw_arrow(d, (510, 632), (510, 718), BLUE, width=18, head=36)
    d.text((510, 780), "62 × 9.8 = 608 N", font=load_font(44, True), fill=INK, anchor="mm")
    d.rounded_rectangle([1030, 275, 1810, 855], radius=36, fill=INK)
    d.rounded_rectangle([1020, 265, 1800, 845], radius=36, fill=(255, 234, 234, 255), outline=INK, width=10)
    d.text((1410, 315), "10 G TRAINING", font=load_font(44, True), fill=RED_DK, anchor="mm")
    for ax in (1300, 1410, 1520):
        _draw_arrow(d, (ax, 360), (ax, 442), RED, width=14, head=28)
    d.ellipse([1356, 454, 1464, 540], fill=(252, 248, 248, 255), outline=INK, width=9)
    d.rounded_rectangle([1330, 542, 1490, 646], radius=28, fill=TEAL, outline=INK, width=9)
    for ax in (1350, 1410, 1470):
        _draw_arrow(d, (ax, 658), (ax, 725), RED, width=13, head=26)
    d.text((1410, 780), "62 × 98 = 6,080 N", font=load_font(44, True), fill=RED_DK, anchor="mm")
    _footer_pill(d, "ZERO WEIGHTS NEEDED — PURE GRAVITY", AMBER, INK, y0=885, y1=980)
    return img


def make_cutaway_stairs_math():
    img, d = _bg_card("MONTH 2 — DAILY STAIR VOLUME", "480 STEPS/DAY AT 620 KG BODY WEIGHT", AMBER)
    bars = [
        ("ONE STAIR STEP", 0.08, BLUE, "620 KG"),
        ("SCHOOL BUS (EMPTY)", 0.35, SLATE, "9,400 KG"),
        ("1 DAY OF STAIRS (480×)", 0.94, RED, "297,600 KG !"),
    ]
    y = 330
    for lbl, frac, col, val in bars:
        _draw_meter_bar(d, 140, y, 1620, 108, frac, col, lbl, val)
        y += 188
    _footer_pill(d, "480 × 620 KG = 31.6 SCHOOL BUSES LIFTED DAILY", SLATE_DK, AMBER, y0=885, y1=985)
    return img


def make_cutaway_bus_physics():
    img, d = _bg_card("RED ALERT — BRIDGE SHORTFALL", "FREE-BODY ANCHOR CHECK: 10 G IS NOT ENOUGH", RED_DK, bg=(255, 238, 234, 255))
    d.rounded_rectangle([130, 275, 1810, 640], radius=34, fill=INK)
    d.rounded_rectangle([120, 265, 1800, 630], radius=34, fill=WHITE, outline=INK, width=10)
    _draw_meter_bar(d, 175, 345, 1540, 86, 0.95, RED, "BUS LOAD PULLING OVER EDGE", "9,400 KG")
    _draw_meter_bar(d, 175, 505, 1540, 86, 0.14, AMBER, "LEO @ 10 G (ANCHOR WEIGHT)", "620 KG")
    d.rounded_rectangle([130, 678, 930, 865], radius=32, fill=INK)
    d.rounded_rectangle([120, 668, 920, 855], radius=32, fill=RED, outline=INK, width=10)
    d.text((520, 725), "ANCHOR SHORTFALL", font=load_font(34, True), fill=WHITE, anchor="mm")
    d.text((520, 795), "−88%", font=load_font(72, True), fill=AMBER, anchor="mm")
    d.rounded_rectangle([1000, 678, 1810, 865], radius=32, fill=INK)
    d.rounded_rectangle([990, 668, 1800, 855], radius=32, fill=SLATE_DK, outline=INK, width=10)
    d.text((1395, 725), "ONLY OPTION: BREAK SEAL", font=load_font(34, True), fill=WHITE, anchor="mm")
    d.text((1395, 795), "100 G = 6,200 KG", font=load_font(54, True), fill=GREEN, anchor="mm")
    _footer_pill(d, "WARNING: LOCKED FOR 8 HOURS UNTIL MIDNIGHT", AMBER, INK, y0=895, y1=985)
    return img


def make_cutaway_ep02_tease():
    img = Image.new("RGBA", (1920, 1080), (20, 14, 42, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([640, 155, 1280, 795], fill=(42, 28, 80, 255), outline=AMBER, width=20)
    d.ellipse([686, 201, 1234, 749], fill=(24, 18, 48, 255), outline=RED, width=12)
    d.text((960, 415), "0.00 G", font=load_font(102, True), fill=RED, anchor="mm")
    d.rounded_rectangle([770, 515, 1150, 610], radius=24, fill=RED, outline=WHITE, width=6)
    d.text((960, 562), "UNLOCKED", font=load_font(48, True), fill=WHITE, anchor="mm")
    d.text((960, 880), "0.1 G   •   1 G   •   10 G   —   WHICH DO YOU PICK?", font=load_font(44, True), fill=CREAM, anchor="mm")
    d.text((960, 955), "COMMENT BELOW  •  EPISODE 02 NEXT", font=load_font(30, False), fill=AMBER, anchor="mm")
    return img


def generate_all_cutaways(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    makers = {
        "cutaway_weight_10g": make_cutaway_weight_10g,
        "cutaway_watch_rules": make_cutaway_watch_rules,
        "cutaway_soccer_recoil": make_cutaway_soccer_recoil,
        "cutaway_force_vector": make_cutaway_force_vector,
        "cutaway_stairs_math": make_cutaway_stairs_math,
        "cutaway_bus_physics": make_cutaway_bus_physics,
        "cutaway_ep02_tease": make_cutaway_ep02_tease,
    }
    paths = {}
    for name, fn in makers.items():
        p = out_dir / f"{name}.png"
        fn().save(p, "PNG")
        paths[name] = p
    return paths


def _hex_rgb(hex_str):
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def make_hud_badge(text, color_hex="#3B82F6", size=(660, 92)):
    """Bold TOI-style corner HUD pill with thick #241646 outline, solid drop shadow, and auto-sized text."""
    W, H = size
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r, g, b = _hex_rgb(color_hex)
    fill = (r, g, b, 255)
    # Bright colors take dark indigo ink text for crisp readability; darker pills take cream-white text
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    text_fill = INK if lum > 165 else (255, 250, 232, 255)
    pad_sh = 7
    box = [4, 4, W - 4 - pad_sh, H - 4 - pad_sh]
    rad = (box[3] - box[1]) // 2
    # Solid offset drop shadow
    d.rounded_rectangle([box[0] + pad_sh, box[1] + pad_sh, box[2] + pad_sh, box[3] + pad_sh], radius=rad, fill=INK)
    # Pill body + bold ink border
    d.rounded_rectangle(box, radius=rad, fill=fill, outline=INK, width=6)
    # Left indicator dot
    dot_r = 13
    dot_cx = box[0] + 34
    dot_cy = (box[1] + box[3]) // 2
    dot_fill = (255, 255, 255, 255) if lum <= 165 else (255, 248, 224, 255)
    d.ellipse([dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r], fill=dot_fill, outline=INK, width=4)
    # Auto-size bold text to fit inside pill with comfortable margins
    max_tw = (box[2] - box[0]) - 88
    fs = 32
    font = load_font(fs, True)
    while fs > 18:
        font = load_font(fs, True)
        tw = d.textlength(text, font=font)
        if tw <= max_tw:
            break
        fs -= 2
    tx = dot_cx + 28 + max_tw // 2
    d.text((tx, dot_cy - 1), text, font=font, fill=text_fill, anchor="mm")
    return img


def make_contact_sheet(image_paths, labels, out_path, cols=3, thumb_size=(640, 360)):
    n = len(image_paths)
    rows = (n + cols - 1) // cols
    tw, th = thumb_size
    pad, cap_h = 18, 42
    W = cols * tw + (cols + 1) * pad
    H = rows * (th + cap_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (242, 234, 224))
    d = ImageDraw.Draw(sheet)
    font = load_font(22, True)
    for i, (p, lbl) in enumerate(zip(image_paths, labels)):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + cap_h + pad)
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + tw, y + th], outline=INK[:3], width=4)
        d.rectangle([x, y + th, x + tw, y + th + cap_h], fill=INK[:3])
        d.text((x + 12, y + th + 8), lbl, font=font, fill=(255, 248, 236))
    sheet.save(out_path, "PNG")
    return Path(out_path)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "episodes" / "ep01_8min"
    faces = generate_all_faces(root / "assets" / "faces")
    cuts = generate_all_cutaways(root / "cutaways")
    print(f"Generated {len(faces)} bold TOI faces and {len(cuts)} polished cutaways under {root}")
