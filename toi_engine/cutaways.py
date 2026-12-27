#!/usr/bin/env python3
"""Generate crisp 512x512 RGBA transparent face decals, 1920x1080 2D cutaways, and HUD badges using Pillow."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]
FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]


def load_font(size, bold=True):
    cands = FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES
    for p in cands:
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


INK = (43, 27, 61, 255)         # #2B1B3D
CREAM = (245, 236, 224, 255)    # #F5ECE0
CREAM_ALT = (232, 220, 204, 255)
WHITE = (255, 255, 255, 255)
TEAL = (130, 212, 204, 255)     # #82D4CC
TEAL_DK = (58, 134, 138, 255)
GREEN = (52, 211, 153, 255)     # #34D399
BLUE = (59, 130, 246, 255)      # #3B82F6
RED = (239, 68, 68, 255)        # #EF4444
RED_DK = (153, 27, 27, 255)
AMBER = (245, 184, 65, 255)     # #F5B841
SLATE = (64, 69, 97, 255)       # #404561
SLATE_DK = (35, 38, 56, 255)
BLUSH = (240, 158, 138, 115)
MOUTH_DARK = (74, 35, 52, 255)
TONGUE = (229, 115, 115, 255)
SWEAT = (125, 211, 252, 255)


# ============================================================
# 1. 512x512 EXPRESSIVE TRANSPARENT FACE DECALS (2x supersample)
# ============================================================
SCALE = 2
FSIZE = 512 * SCALE


def _S(v):
    return int(round(v * SCALE))


def _arc(draw, bbox, start, end, color=INK, width=13, steps=96):
    x0, y0, x1, y1 = [_S(v) for v in bbox]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    r = _S(width) / 2
    for i in range(steps + 1):
        ang = math.radians(start + (end - start) * (i / steps))
        px, py = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _line_round(draw, p1, p2, color=INK, width=13):
    x1, y1, x2, y2 = _S(p1[0]), _S(p1[1]), _S(p2[0]), _S(p2[1])
    w = _S(width)
    draw.line([(x1, y1), (x2, y2)], fill=color, width=w)
    r = w / 2
    for px, py in ((x1, y1), (x2, y2)):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _blush(draw, cy=314):
    for cx in (114, 398):
        draw.ellipse([_S(cx - 32), _S(cy - 17), _S(cx + 32), _S(cy + 17)], fill=BLUSH)


def _open_eye(draw, cx, cy, w=94, h=114, pw=46, ph=58, lid=0.0, px_off=0, py_off=4, ow=10):
    hw, hh = w / 2, h / 2
    box = [_S(cx - hw), _S(cy - hh), _S(cx + hw), _S(cy + hh)]
    draw.ellipse(box, fill=WHITE, outline=INK, width=_S(ow))
    px, py = cx + px_off, cy + py_off
    draw.ellipse([_S(px - pw / 2), _S(py - ph / 2), _S(px + pw / 2), _S(py + ph / 2)], fill=INK)
    hx, hy, hr = px - pw * 0.22, py - ph * 0.26, max(7, pw * 0.20)
    draw.ellipse([_S(hx - hr), _S(hy - hr), _S(hx + hr), _S(hy + hr)], fill=WHITE)
    gx, gy, gr = px + pw * 0.22, py + ph * 0.22, max(4, pw * 0.09)
    draw.ellipse([_S(gx - gr), _S(gy - gr), _S(gx + gr), _S(gy + gr)], fill=WHITE)
    if lid > 0.0:
        # Transparent mask-free half-closed smug/bored lid using curved skin-tone cutout?
        # Keep decal transparent outside ink by clipping top sclera inside the eye!
        lid_y = _S(cy - hh + h * lid)
        draw.rectangle([box[0] + _S(ow // 2), box[1] - _S(4), box[2] - _S(ow // 2), lid_y], fill=(0, 0, 0, 0))
        draw.ellipse(box, outline=INK, width=_S(ow))
        _line_round(draw, (cx - hw + 2, cy - hh + h * lid), (cx + hw - 2, cy - hh + h * lid), INK, width=11)


def _sweat_drop(draw, cx, cy, s=1.0):
    pts = [
        (_S(cx), _S(cy - 28 * s)),
        (_S(cx + 17 * s), _S(cy + 8 * s)),
        (_S(cx), _S(cy + 24 * s)),
        (_S(cx - 17 * s), _S(cy + 8 * s)),
    ]
    draw.polygon(pts, fill=SWEAT, outline=INK)
    draw.ellipse([_S(cx - 17 * s), _S(cy - 2 * s), _S(cx + 17 * s), _S(cy + 26 * s)], fill=SWEAT, outline=INK, width=_S(5))
    draw.polygon([(pts[0]), (_S(cx + 15 * s), _S(cy + 8 * s)), (_S(cx - 15 * s), _S(cy + 8 * s))], fill=SWEAT)
    draw.ellipse([_S(cx - 6 * s), _S(cy + 2 * s), _S(cx + 2 * s), _S(cy + 12 * s)], fill=WHITE)


def _d_smile(img, cx=256, top_y=328, w=122, h=70, with_teeth=False):
    hw = w / 2
    mask = Image.new("L", (FSIZE, FSIZE), 0)
    md = ImageDraw.Draw(mask)
    box = [_S(cx - hw), _S(top_y - h * 0.72), _S(cx + hw), _S(top_y + h)]
    md.chord(box, start=0, end=180, fill=255)
    layer = Image.new("RGBA", (FSIZE, FSIZE), MOUTH_DARK)
    ml = ImageDraw.Draw(layer)
    ml.ellipse([_S(cx - w * 0.34), _S(top_y + h * 0.36), _S(cx + w * 0.34), _S(top_y + h * 1.24)], fill=TONGUE)
    if with_teeth:
        ml.rectangle([_S(cx - hw - 4), _S(top_y - 2), _S(cx + hw + 4), _S(top_y + h * 0.28)], fill=WHITE)
    img.paste(layer, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.arc(box, start=0, end=180, fill=INK, width=_S(9))
    _line_round(d, (cx - hw, top_y + h * 0.14), (cx + hw, top_y + h * 0.14), INK, width=9)


def _brows(draw, lift=0, tilt=0, asym=0):
    _arc(draw, [122, 134 - lift + tilt, 226, 184 - lift - tilt], 205, 335, INK, 13)
    _arc(draw, [286, 134 - lift - tilt - asym, 390, 184 - lift + tilt - asym], 205, 335, INK, 13)


def make_face(expr):
    img = Image.new("RGBA", (FSIZE, FSIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if expr == "happy":
        _blush(d)
        _open_eye(d, 174, 240, pw=48, ph=60)
        _open_eye(d, 338, 240, pw=48, ph=60)
        _brows(d, lift=4)
        _d_smile(img, top_y=328, w=122, h=70)
    elif expr == "blink":
        _blush(d)
        _arc(d, [126, 224, 222, 304], 195, 345, INK, 13)
        _arc(d, [290, 224, 386, 304], 195, 345, INK, 13)
        _brows(d, lift=-2)
        _d_smile(img, top_y=328, w=116, h=64)
    elif expr == "shocked":
        _blush(d)
        _open_eye(d, 174, 242, w=100, h=124, pw=28, ph=36)
        _open_eye(d, 338, 242, w=100, h=124, pw=28, ph=36)
        _brows(d, lift=26)
        box = [_S(222), _S(328), _S(290), _S(414)]
        d.ellipse(box, fill=MOUTH_DARK, outline=INK, width=_S(9))
        d.ellipse([_S(236), _S(374), _S(276), _S(406)], fill=TONGUE)
        d.ellipse(box, outline=INK, width=_S(9))
        _sweat_drop(d, 434, 170, 0.9)
    elif expr == "grin":
        _blush(d)
        _open_eye(d, 174, 240, pw=50, ph=62)
        _open_eye(d, 338, 240, pw=50, ph=62)
        _brows(d, lift=12, tilt=-2)
        _d_smile(img, top_y=320, w=148, h=86, with_teeth=True)
    elif expr == "bored":
        _open_eye(d, 174, 248, w=92, h=84, pw=40, ph=42, lid=0.45)
        _open_eye(d, 338, 248, w=92, h=84, pw=40, ph=42, lid=0.45)
        _line_round(d, (130, 172), (218, 176), INK, 12)
        _line_round(d, (294, 176), (382, 172), INK, 12)
        _line_round(d, (218, 358), (294, 358), INK, 11)
    elif expr == "smug":
        _blush(d)
        _open_eye(d, 174, 246, w=92, h=96, pw=44, ph=52, lid=0.32, px_off=10)
        _open_eye(d, 338, 246, w=92, h=96, pw=44, ph=52, lid=0.32, px_off=10)
        _line_round(d, (128, 170), (220, 178), INK, 12)
        _arc(d, [288, 122, 386, 174], 200, 340, INK, 13)
        _arc(d, [202, 304, 326, 376], 20, 155, INK, 12)
    elif expr == "strained":
        _open_eye(d, 174, 248, w=92, h=88, pw=34, ph=40, lid=0.25)
        _open_eye(d, 338, 248, w=92, h=88, pw=34, ph=40, lid=0.25)
        _line_round(d, (124, 156), (226, 190), INK, 14)
        _line_round(d, (286, 190), (388, 156), INK, 14)
        # Grit teeth box
        box = [_S(198), _S(332), _S(314), _S(386)]
        d.rounded_rectangle(box, radius=_S(18), fill=WHITE, outline=INK, width=_S(9))
        _line_round(d, (202, 359), (310, 359), INK, 5)
        for gx in (228, 256, 284):
            _line_round(d, (gx, 336), (gx, 382), INK, 4)
        _sweat_drop(d, 80, 186, 0.95)
        _sweat_drop(d, 434, 198, 0.78)
    elif expr == "sweat":
        _blush(d)
        _open_eye(d, 174, 242, w=96, h=116, pw=34, ph=42)
        _open_eye(d, 338, 242, w=96, h=116, pw=34, ph=42)
        _brows(d, lift=18, tilt=-12)
        _arc(d, [206, 338, 306, 396], 200, 340, INK, 11)
        _sweat_drop(d, 430, 168, 1.05)
        _sweat_drop(d, 84, 200, 0.75)
    elif expr == "determined":
        _open_eye(d, 174, 246, w=94, h=96, pw=44, ph=52, lid=0.22)
        _open_eye(d, 338, 246, w=94, h=96, pw=44, ph=52, lid=0.22)
        _line_round(d, (124, 152), (226, 184), INK, 14)
        _line_round(d, (286, 184), (388, 152), INK, 14)
        _arc(d, [212, 316, 300, 368], 20, 160, INK, 11)
    elif expr == "laugh":
        _blush(d)
        _arc(d, [126, 212, 224, 290], 195, 345, INK, 14)
        _arc(d, [288, 212, 386, 290], 195, 345, INK, 14)
        _brows(d, lift=18, tilt=-6)
        _d_smile(img, top_y=316, w=162, h=96, with_teeth=True)
    elif expr == "warm":
        _blush(d, cy=306)
        _arc(d, [130, 226, 220, 292], 195, 345, INK, 12)
        _arc(d, [292, 226, 382, 292], 195, 345, INK, 12)
        _brows(d, lift=2)
        _arc(d, [202, 308, 310, 368], 20, 160, INK, 11)
    elif expr == "wink":
        _blush(d)
        _open_eye(d, 174, 242, pw=46, ph=58)
        _arc(d, [292, 222, 384, 292], 195, 345, INK, 14)
        _brows(d, lift=6, asym=8)
        _arc(d, [198, 306, 316, 376], 18, 158, INK, 12)
    elif expr == "calm":
        _open_eye(d, 174, 248, w=90, h=84, pw=42, ph=44, lid=0.38)
        _open_eye(d, 338, 248, w=90, h=84, pw=42, ph=44, lid=0.38)
        _brows(d, lift=0)
        _arc(d, [212, 318, 300, 364], 25, 155, INK, 10)
    else:
        return make_face("happy")
    return img.resize((512, 512), Image.LANCZOS)


def generate_all_faces(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    exprs = [
        "happy", "blink", "shocked", "grin", "bored",
        "smug", "strained", "sweat", "determined", "laugh",
        "warm", "wink", "calm",
    ]
    for e in exprs:
        im = make_face(e)
        im.save(out_dir / f"{e}.png", "PNG")
    return exprs


# ============================================================
# 2. 1920x1080 CRISP 2D CUTAWAY INFOGRAPHICS (Comic Vector Style)
# ============================================================
def _bg_card(title, subtitle, accent=TEAL_DK, bg=CREAM):
    W, H = 1920, 1080
    img = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(img)
    # Subtle blueprint dot grid
    for gx in range(60, W, 64):
        for gy in range(60, H, 64):
            d.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=(43, 27, 61, 24))
    # Outer comic frame
    d.rounded_rectangle([38, 38, W - 38, H - 38], radius=36, outline=INK, width=10)
    # Top banner pill
    d.rounded_rectangle([84, 72, W - 84, 206], radius=26, fill=accent, outline=INK, width=8)
    d.text((126, 94), title, font=load_font(56, True), fill=WHITE)
    d.text((126, 158), subtitle, font=load_font(28, False), fill=(255, 248, 236, 255))
    return img, d


def _draw_meter_bar(d, x, y, w, h, frac, fill_col, label, val_text):
    d.rounded_rectangle([x, y, x + w, y + h], radius=22, fill=WHITE, outline=INK, width=7)
    fw = max(28, int(w * max(0.02, min(1.0, frac))))
    d.rounded_rectangle([x + 6, y + 6, x + fw - 6, y + h - 6], radius=16, fill=fill_col, outline=INK, width=4)
    d.text((x + 4, y - 52), label, font=load_font(33, True), fill=INK)
    if frac < 0.72:
        d.text((x + fw + 22, y + h // 2), val_text, font=load_font(36, True), fill=INK, anchor="lm")
    else:
        d.text((x + 28, y + h // 2), val_text, font=load_font(36, True), fill=WHITE, anchor="lm")


def _footer_pill(d, text, fill_col=AMBER, text_col=INK, y0=870, y1=975):
    d.rounded_rectangle([200, y0, 1720, y1], radius=28, fill=fill_col, outline=INK, width=8)
    d.text((960, (y0 + y1) // 2), text, font=load_font(38, True), fill=text_col, anchor="mm")


def _draw_arrow(d, p1, p2, col, width=16, head=36):
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    shaft_end = (p2[0] - head * 0.62 * math.cos(ang), p2[1] - head * 0.62 * math.sin(ang))
    d.line([p1, shaft_end], fill=INK, width=width + 10)
    d.line([p1, shaft_end], fill=col, width=width)
    a1 = (p2[0] - head * math.cos(ang - 0.52), p2[1] - head * math.sin(ang - 0.52))
    a2 = (p2[0] - head * math.cos(ang + 0.52), p2[1] - head * math.sin(ang + 0.52))
    d.polygon([p2, a1, a2], fill=col, outline=INK, width=5)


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
        d.rounded_rectangle([x, 285, x + 360, 800], radius=34, fill=col, outline=INK, width=9)
        d.rounded_rectangle([x + 28, 320, x + 332, 470], radius=22, fill=WHITE, outline=INK, width=6)
        d.text((cx, 395), big, font=load_font(68, True), fill=INK, anchor="mm")
        d.text((cx, 535), name, font=load_font(30, True), fill=WHITE, anchor="mm")
        d.text((cx, 625), wt, font=load_font(52, True), fill=INK, anchor="mm")
        d.text((cx, 715), sub, font=load_font(28, True), fill=WHITE, anchor="mm")
    _footer_pill(d, "CLASP LOCKS AT 7:00 AM  •  RESETS AT MIDNIGHT", SLATE, WHITE)
    return img


def make_cutaway_soccer_recoil():
    img, d = _bg_card("NEWTON'S 3RD LAW (0.1 G)", "EQUAL & OPPOSITE FORCE = LEO FLIES BACKWARD", BLUE)
    # Recoil arrow clearly to the LEFT of Leo's box (zero text overlap!)
    _draw_arrow(d, (410, 565), (125, 565), RED, width=22, head=56)
    d.text((260, 495), "RECOIL!", font=load_font(34, True), fill=RED_DK, anchor="mm")
    d.rounded_rectangle([420, 395, 790, 735], radius=48, fill=TEAL, outline=INK, width=10)
    d.text((605, 515), "LEO", font=load_font(76, True), fill=WHITE, anchor="mm")
    d.text((605, 625), "6.2 KG", font=load_font(52, True), fill=INK, anchor="mm")
    # Force badge between Leo and ball
    d.rounded_rectangle([855, 480, 1185, 650], radius=26, fill=AMBER, outline=INK, width=8)
    d.text((1020, 530), "KICK FORCE", font=load_font(36, True), fill=INK, anchor="mm")
    d.text((1020, 598), "140 N →", font=load_font(40, True), fill=RED_DK, anchor="mm")
    _draw_arrow(d, (1195, 565), (1380, 565), GREEN, width=22, head=54)
    d.ellipse([1390, 425, 1670, 705], fill=WHITE, outline=INK, width=10)
    d.text((1530, 530), "BALL", font=load_font(50, True), fill=INK, anchor="mm")
    d.text((1530, 602), "0.45 KG", font=load_font(34, True), fill=RED_DK, anchor="mm")
    _footer_pill(d, "AT 0.1 G, YOU DON'T KICK THE BALL — IT KICKS YOU.", WHITE, INK)
    return img


def make_cutaway_force_vector():
    img, d = _bg_card("FORCE LOAD: F = m × g", "SPINE & KNEE COMPRESSION — 1 G vs 10 G", TEAL_DK)
    # Left 1G card with clean character silhouette + arrow BELOW feet
    d.rounded_rectangle([120, 265, 900, 845], radius=34, fill=WHITE, outline=INK, width=9)
    d.text((510, 315), "1 G NORMAL", font=load_font(44, True), fill=BLUE, anchor="mm")
    d.ellipse([462, 370, 558, 462], fill=(242, 196, 166, 255), outline=INK, width=7)
    d.rounded_rectangle([442, 468, 578, 615], radius=30, fill=TEAL, outline=INK, width=7)
    _draw_arrow(d, (510, 632), (510, 718), BLUE, width=18, head=36)
    d.text((510, 780), "62 × 9.8 = 608 N", font=load_font(44, True), fill=INK, anchor="mm")
    # Right 10G card: arrows ABOVE head pressing down + floor compression arrows below!
    d.rounded_rectangle([1020, 265, 1800, 845], radius=34, fill=(255, 236, 236, 255), outline=INK, width=9)
    d.text((1410, 315), "10 G TRAINING", font=load_font(44, True), fill=RED_DK, anchor="mm")
    for ax in (1300, 1410, 1520):
        _draw_arrow(d, (ax, 360), (ax, 442), RED, width=14, head=28)
    d.ellipse([1362, 456, 1458, 536], fill=(242, 196, 166, 255), outline=INK, width=7)
    d.rounded_rectangle([1330, 540, 1490, 646], radius=28, fill=TEAL, outline=INK, width=7)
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
    img, d = _bg_card("RED ALERT — BRIDGE SHORTFALL", "FREE-BODY ANCHOR CHECK: 10 G IS NOT ENOUGH", RED_DK, bg=(255, 240, 236, 255))
    d.rounded_rectangle([120, 265, 1800, 630], radius=32, fill=WHITE, outline=INK, width=9)
    _draw_meter_bar(d, 175, 345, 1540, 86, 0.95, RED, "BUS LOAD PULLING OVER EDGE", "9,400 KG")
    _draw_meter_bar(d, 175, 505, 1540, 86, 0.14, AMBER, "LEO @ 10 G (ANCHOR WEIGHT)", "620 KG")
    d.rounded_rectangle([120, 668, 920, 855], radius=30, fill=RED, outline=INK, width=9)
    d.text((520, 725), "ANCHOR SHORTFALL", font=load_font(34, True), fill=WHITE, anchor="mm")
    d.text((520, 795), "−88%", font=load_font(72, True), fill=AMBER, anchor="mm")
    d.rounded_rectangle([990, 668, 1800, 855], radius=30, fill=SLATE_DK, outline=INK, width=9)
    d.text((1395, 725), "ONLY OPTION: BREAK SEAL", font=load_font(34, True), fill=WHITE, anchor="mm")
    d.text((1395, 795), "100 G = 6,200 KG", font=load_font(54, True), fill=GREEN, anchor="mm")
    _footer_pill(d, "WARNING: LOCKED FOR 8 HOURS UNTIL MIDNIGHT", AMBER, INK, y0=895, y1=985)
    return img


def make_cutaway_ep02_tease():
    img = Image.new("RGBA", (1920, 1080), (18, 16, 30, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([650, 165, 1270, 785], fill=(35, 32, 58, 255), outline=AMBER, width=18)
    d.ellipse([692, 207, 1228, 743], fill=(24, 22, 42, 255), outline=RED, width=10)
    d.text((960, 415), "0.00 G", font=load_font(102, True), fill=RED, anchor="mm")
    d.rounded_rectangle([770, 515, 1150, 610], radius=22, fill=RED, outline=WHITE, width=5)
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
        im = fn()
        p = out_dir / f"{name}.png"
        im.save(p, "PNG")
        paths[name] = p
    return paths


def make_hud_badge(text, color_hex="#34D399", size=(520, 96)):
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = tuple(int(color_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    d.rounded_rectangle([6, 6, w - 6, h - 6], radius=h // 2 - 4, fill=SLATE_DK, outline=INK, width=7)
    d.ellipse([22, 22, h - 22, h - 22], fill=col, outline=WHITE, width=4)
    d.text((h - 4, (h - 36) // 2 - 2), text, font=load_font(32, True), fill=WHITE)
    return img


def make_contact_sheet(image_paths, labels, out_path, cols=3, thumb_size=(640, 360)):
    n = len(image_paths)
    rows = (n + cols - 1) // cols
    tw, th = thumb_size
    pad = 18
    cap_h = 40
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
        d.text((x + 12, y + th + 7), lbl, font=font, fill=(255, 248, 236))
    sheet.save(out_path, "PNG")
    return Path(out_path)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "episodes" / "ep01_8min"
    faces = generate_all_faces(root / "assets" / "faces")
    cuts = generate_all_cutaways(root / "cutaways")
    print(f"Generated {len(faces)} faces and {len(cuts)} cutaways under {root}")
