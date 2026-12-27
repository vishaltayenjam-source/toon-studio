#!/usr/bin/env python3
"""Generate crisp painted storybook 2D textures for TOI-style 3D environments (zero flat boxes!)."""

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INK = (36, 22, 70, 255)  # #241646


def _font(sz):
    return ImageFont.truetype(FONT_BOLD, sz) if Path(FONT_BOLD).is_file() else ImageFont.load_default()


def make_wood_planks(out_path, base=(208, 152, 98), dark=(166, 112, 68), size=(1024, 1024)):
    W, H = size
    img = Image.new("RGB", size, base)
    d = ImageDraw.Draw(img)
    rng = random.Random(42)
    plank_h = 128
    for row in range(H // plank_h):
        y0 = row * plank_h
        offset = (row % 2) * 256 + rng.randint(-40, 40)
        for col in range(-1, 4):
            x0 = col * 512 + offset
            shade = rng.randint(-14, 14)
            c = tuple(max(0, min(255, base[i] + shade)) for i in range(3))
            d.rectangle([x0, y0, x0 + 512, y0 + plank_h], fill=c)
            # Soft subtle wood grain lines
            for _ in range(7):
                gy = y0 + rng.randint(10, plank_h - 10)
                gc = tuple(max(0, min(255, c[i] - rng.randint(8, 22))) for i in range(3))
                d.line([(x0 + 4, gy), (x0 + 508, gy + rng.randint(-5, 5))], fill=gc, width=2)
            # Plank seam
            d.line([(x0, y0), (x0, y0 + plank_h)], fill=dark, width=4)
        d.line([(0, y0), (W, y0)], fill=dark, width=4)
    img.save(out_path, "PNG")


def make_wainscot_wall(out_path, upper=(238, 222, 186), lower=(132, 186, 162), pattern="stars", size=(1024, 1024)):
    W, H = size
    img = Image.new("RGB", size, upper)
    d = ImageDraw.Draw(img)
    split = int(H * 0.62)
    # Soft upper wallpaper motif
    motif = tuple(max(0, c - 18) for c in upper)
    rng = random.Random(7 if pattern == "stars" else 13)
    for gy in range(44, split - 24, 128):
        for gx in range(44, W, 128):
            cx = gx + (64 if (gy // 128) % 2 else 0)
            if pattern == "stars":
                d.ellipse([cx - 6, gy - 6, cx + 6, gy + 6], fill=motif)
                d.line([(cx - 12, gy), (cx + 12, gy)], fill=motif, width=2)
                d.line([(cx, gy - 12), (cx, gy + 12)], fill=motif, width=2)
            else:
                # Tiny warm leaves
                d.ellipse([cx - 10, gy - 5, cx + 10, gy + 5], fill=motif)
                d.ellipse([cx - 5, gy - 10, cx + 5, gy + 10], fill=motif)
    # Lower painted beadboard wainscoting
    d.rectangle([0, split, W, H], fill=lower)
    groove = tuple(max(0, c - 26) for c in lower)
    hi = tuple(min(255, c + 18) for c in lower)
    for x in range(0, W, 64):
        d.line([(x, split), (x, H)], fill=groove, width=4)
        d.line([(x + 5, split), (x + 5, H)], fill=hi, width=2)
    # Chair rail molding
    d.rectangle([0, split - 18, W, split + 10], fill=(246, 240, 228))
    d.line([(0, split + 10), (W, split + 10)], fill=(175, 162, 145), width=4)
    # Baseboard
    d.rectangle([0, H - 56, W, H], fill=(242, 232, 214))
    d.line([(0, H - 56), (W, H - 56)], fill=(168, 152, 134), width=4)
    img.save(out_path, "PNG")


def make_kitchen_tiles(out_path, size=(1024, 1024)):
    W, H = size
    img = Image.new("RGB", size, (242, 232, 218))
    d = ImageDraw.Draw(img)
    c1, c2, grout = (242, 232, 218), (222, 198, 174), (192, 170, 148)
    ts = 128
    for r in range(H // ts):
        for c in range(W // ts):
            col = c1 if (r + c) % 2 == 0 else c2
            d.rectangle([c * ts, r * ts, (c + 1) * ts, (r + 1) * ts], fill=col, outline=grout, width=3)
    img.save(out_path, "PNG")


def make_rug_bedroom(out_path, size=(1024, 768)):
    W, H = size
    img = Image.new("RGB", size, (226, 236, 214))
    d = ImageDraw.Draw(img)
    # Cozy woven cream border + teal stripes + cute road/stars/clouds like TOI nursery rug!
    d.rounded_rectangle([12, 12, W - 12, H - 12], radius=36, fill=(224, 234, 206), outline=(126, 176, 158), width=26)
    d.rounded_rectangle([42, 42, W - 42, H - 42], radius=24, outline=(246, 236, 212), width=12)
    # Winding pastel track road
    d.arc([90, 140, 920, 620], start=180, end=360, fill=(216, 198, 168), width=92)
    d.arc([90, 140, 920, 620], start=180, end=360, fill=(246, 238, 222), width=6)
    # Soft geometric clouds / hills / planet motif
    d.ellipse([140, 420, 320, 560], fill=(168, 204, 158))
    d.ellipse([700, 440, 880, 590], fill=(168, 204, 158))
    d.ellipse([430, 310, 590, 470], fill=(245, 204, 122))
    # Tiny stitched golden stars
    for sx, sy in [(200, 180), (800, 170), (512, 140), (310, 610), (720, 615)]:
        d.ellipse([sx - 18, sy - 18, sx + 18, sy + 18], fill=(252, 216, 118))
    img.save(out_path, "PNG")


def make_window_view(out_path, mode="sunrise", size=(1024, 768)):
    W, H = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    if mode == "sunrise":
        top, bot = (128, 198, 245), (255, 232, 168)
        for y in range(H):
            t = y / H
            c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
            d.line([(0, y), (W, y)], fill=c)
        # Warm glowing sun
        d.ellipse([360, 260, 660, 560], fill=(255, 248, 204))
        d.ellipse([405, 305, 615, 515], fill=(255, 255, 236))
        # Fluffy white clouds
        for cx, cy, s in [(180, 190, 1.0), (820, 210, 1.15), (620, 130, 0.75)]:
            for ox, oy, r in [(-55, 10, 46), (0, -14, 58), (58, 8, 44)]:
                d.ellipse([cx + ox * s - r * s, cy + oy * s - r * s, cx + ox * s + r * s, cy + oy * s + r * s], fill=(255, 252, 244))
        # Lush rolling green hills & cozy distant house roof!
        d.ellipse([-120, 460, 680, 920], fill=(134, 196, 110))
        d.ellipse([420, 490, 1220, 940], fill=(108, 174, 92))
        d.rectangle([710, 445, 830, 540], fill=(246, 232, 208))
        d.polygon([(690, 448), (770, 385), (850, 448)], fill=(214, 104, 78))
    elif mode == "night":
        top, bot = (22, 30, 68), (64, 84, 138)
        for y in range(H):
            t = y / H
            c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
            d.line([(0, y), (W, y)], fill=c)
        # Crescent moon + soft stars
        d.ellipse([660, 110, 840, 290], fill=(255, 244, 196))
        d.ellipse([705, 90, 875, 260], fill=(38, 50, 94))
        rng = random.Random(21)
        for _ in range(45):
            sx, sy = rng.randint(40, W - 40), rng.randint(30, 460)
            r = rng.choice([2, 3, 4])
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 248, 224))
        d.ellipse([-120, 500, 680, 920], fill=(30, 42, 74))
        d.ellipse([420, 520, 1220, 940], fill=(24, 34, 62))
    else:  # stormy bridge sky
        top, bot = (88, 112, 152), (186, 202, 222)
        for y in range(H):
            t = y / H
            c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
            d.line([(0, y), (W, y)], fill=c)
        for cx, cy, s in [(200, 170, 1.3), (740, 200, 1.4), (500, 110, 1.1)]:
            for ox, oy, r in [(-75, 10, 56), (0, -20, 74), (78, 10, 54)]:
                d.ellipse([cx + ox * s - r * s, cy + oy * s - r * s, cx + ox * s + r * s, cy + oy * s + r * s], fill=(122, 138, 166))
        # Diagonal subtle rain streaks
        rng = random.Random(99)
        for _ in range(90):
            rx, ry = rng.randint(0, W), rng.randint(0, H)
            d.line([(rx, ry), (rx - 22, ry + 75)], fill=(224, 236, 248), width=2)
    img.save(out_path, "PNG")


def make_poster(out_path, kind="planet", size=(512, 640)):
    W, H = size
    img = Image.new("RGB", size, (248, 242, 230))
    d = ImageDraw.Draw(img)
    if kind == "planet":
        d.rectangle([26, 26, W - 26, H - 26], fill=(42, 54, 104))
        d.ellipse([146, 170, 366, 390], fill=(246, 186, 76))
        d.arc([70, 240, 442, 330], start=10, end=190, fill=(255, 240, 188), width=18)
        d.text((W // 2, 515), "0.1 G CLUB", font=_font(44), fill=(255, 242, 206), anchor="mm")
    elif kind == "smile":
        d.rectangle([26, 26, W - 26, H - 26], fill=(182, 224, 240))
        d.ellipse([116, 140, 396, 420], fill=(252, 248, 246), outline=INK[:3], width=10)
        d.ellipse([190, 235, 222, 275], fill=INK[:3])
        d.ellipse([290, 235, 322, 275], fill=INK[:3])
        d.arc([204, 285, 308, 355], start=15, end=165, fill=INK[:3], width=10)
        d.text((W // 2, 520), "LEO & DAD", font=_font(44), fill=INK[:3], anchor="mm")
    else:  # trophy / sun
        d.rectangle([26, 26, W - 26, H - 26], fill=(255, 226, 152))
        d.ellipse([136, 130, 376, 370], fill=(255, 162, 68))
        d.polygon([(40, 560), (240, 330), (472, 560)], fill=(116, 178, 122))
        d.text((W // 2, 520), "STAY STRONG", font=_font(38), fill=(255, 250, 238), anchor="mm")
    d.rectangle([10, 10, W - 10, H - 10], outline=(168, 120, 74), width=22)
    img.save(out_path, "PNG")


def make_clock_face(out_path, text="06:59", color=(255, 106, 90), size=(512, 256)):
    img = Image.new("RGB", size, (22, 26, 42))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([12, 12, size[0] - 12, size[1] - 12], radius=24, outline=(52, 62, 92), width=10)
    d.text((size[0] // 2, size[1] // 2), text, font=_font(124), fill=color, anchor="mm")
    img.save(out_path, "PNG")


def make_scoreboard(out_path, size=(1024, 384)):
    W, H = size
    img = Image.new("RGB", size, (28, 36, 58))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([16, 16, W - 16, H - 16], radius=24, outline=(245, 184, 65), width=12)
    d.text((W // 2, 90), "IRON-PULL QUALIFIER  •  250 KG", font=_font(44), fill=(255, 240, 200), anchor="mm")
    d.text((260, 225), "MARCO", font=_font(42), fill=(248, 113, 113), anchor="mm")
    d.text((260, 298), "12.40 s", font=_font(56), fill=(255, 255, 255), anchor="mm")
    d.text((764, 225), "LEO", font=_font(42), fill=(52, 211, 153), anchor="mm")
    d.text((764, 298), "02.11 s", font=_font(56), fill=(255, 224, 102), anchor="mm")
    d.line([(W // 2, 155), (W // 2, 345)], fill=(120, 140, 175), width=6)
    img.save(out_path, "PNG")


def make_gym_floor(out_path, size=(1024, 1024)):
    W, H = size
    img = Image.new("RGB", size, (224, 178, 116))
    d = ImageDraw.Draw(img)
    rng = random.Random(55)
    for r in range(0, H, 64):
        shade = rng.randint(-12, 12)
        c = tuple(max(0, min(255, [224, 178, 116][i] + shade)) for i in range(3))
        d.rectangle([0, r, W, r + 64], fill=c)
        d.line([(0, r), (W, r)], fill=(182, 134, 78), width=2)
    # Crisp painted red & white court lane lines
    d.rectangle([0, 340, W, 372], fill=(224, 72, 72))
    d.rectangle([0, 652, W, 684], fill=(224, 72, 72))
    d.rectangle([0, 504, W, 520], fill=(255, 250, 240))
    img.save(out_path, "PNG")


def make_asphalt(out_path, size=(1024, 1024)):
    W, H = size
    img = Image.new("RGB", size, (76, 86, 108))
    d = ImageDraw.Draw(img)
    rng = random.Random(31)
    for _ in range(2800):
        px, py = rng.randint(0, W - 4), rng.randint(0, H - 4)
        v = rng.randint(60, 115)
        d.rectangle([px, py, px + 3, py + 3], fill=(v, v + 8, v + 24))
    # Painted yellow double road stripes
    d.rectangle([0, 480, W, 504], fill=(246, 198, 56))
    d.rectangle([0, 524, W, 548], fill=(246, 198, 56))
    img.save(out_path, "PNG")


def generate_all_textures(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    make_wood_planks(out / "wood_bedroom.png", base=(212, 158, 104), dark=(162, 110, 66))
    make_wainscot_wall(out / "wall_bedroom.png", upper=(238, 224, 188), lower=(130, 186, 162), pattern="stars")
    make_wainscot_wall(out / "wall_bedroom_night.png", upper=(72, 82, 126), lower=(58, 88, 108), pattern="stars")
    make_wainscot_wall(out / "wall_kitchen.png", upper=(246, 232, 206), lower=(138, 194, 186), pattern="leaves")
    make_kitchen_tiles(out / "floor_kitchen.png")
    make_rug_bedroom(out / "rug_bedroom.png")
    make_window_view(out / "win_sunrise.png", "sunrise")
    make_window_view(out / "win_night.png", "night")
    make_window_view(out / "win_bridge.png", "storm")
    make_poster(out / "poster_planet.png", "planet")
    make_poster(out / "poster_smile.png", "smile")
    make_poster(out / "poster_sun.png", "sun")
    make_clock_face(out / "clock_659.png", "06:59", (255, 106, 90))
    make_clock_face(out / "clock_1158.png", "11:58", (125, 211, 252))
    make_scoreboard(out / "gym_scoreboard.png")
    make_gym_floor(out / "floor_gym.png")
    make_asphalt(out / "floor_asphalt.png")
    return sorted(out.glob("*.png"))


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "episodes" / "ep01_8min" / "assets" / "textures"
    files = generate_all_textures(root)
    print(f"Generated {len(files)} painted storybook textures under {root}")
