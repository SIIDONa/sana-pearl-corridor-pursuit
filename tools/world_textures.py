#!/usr/bin/env python3
"""Generates compact, crisp 256/512px textures for SANA PEARL: CORRIDOR PURSUIT 3D world GLBs."""

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def get_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _noise_grid(h: int, w: int, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    coarse = rng.random((h // 4, w // 4), dtype=np.float32)
    fine = rng.random((h, w), dtype=np.float32)
    img_c = Image.fromarray((coarse * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    c_arr = np.asarray(img_c, dtype=np.float32) / 255.0
    return 0.65 * c_arr + 0.35 * fine


def make_statue_patina(out_path: str):
    """256x256 rich verdigris turquoise-seafoam oxidized copper texture matching key art."""
    w, h = 256, 256
    n1 = _noise_grid(h, w, seed=11)
    n2 = _noise_grid(h, w, seed=29)
    # Vertical streak weathering
    col_streaks = np.mean(n2, axis=1, keepdims=True)
    y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    # Base seafoam verdigris (82, 168, 148) -> light turquoise highlight (138, 212, 190) -> deep patina (44, 110, 98)
    mix = np.clip(0.55 * n1 + 0.30 * n2 + 0.15 * (1.0 - y_grad), 0.0, 1.0)
    r = 46 + mix * 86 + col_streaks * 10
    g = 116 + mix * 94 + col_streaks * 8
    b = 102 + mix * 82
    arr = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(out_path)


def make_ashlar_stone(out_path: str, base_rgb=(172, 158, 138), seed=7):
    """256x256 ashlar granite/limestone block masonry texture."""
    w, h = 256, 256
    n = _noise_grid(h, w, seed=seed)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = base_rgb[c] * (0.88 + 0.24 * n)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    rows = 8
    row_h = h // rows
    rng = np.random.default_rng(seed + 100)
    for r_idx in range(rows):
        y0 = r_idx * row_h
        tint = int(rng.integers(-10, 11))
        offset = (r_idx % 2) * 32
        for x0 in range(-32, w, 64):
            bx0 = x0 + offset
            bx1 = bx0 + 64
            bt = tint + int(rng.integers(-8, 9))
            # Subtle per-block tone variation inside mortar lines
            crop_box = (max(0, bx0 + 2), y0 + 2, min(w, bx1 - 2), y0 + row_h - 2)
            if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                sub = img.crop(crop_box)
                sub_arr = np.asarray(sub, dtype=np.int16) + bt
                sub_img = Image.fromarray(np.clip(sub_arr, 0, 255).astype(np.uint8))
                img.paste(sub_img, (crop_box[0], crop_box[1]))
            if 0 <= bx0 < w:
                d.line((bx0, y0, bx0, y0 + row_h), fill=(95, 86, 74), width=2)
        d.line((0, y0, w, y0), fill=(92, 83, 72), width=2)
    img.save(out_path)


def make_bridge_deck(out_path: str):
    """256x256 asphalt bridge deck with center double-yellow lines and edge curbs."""
    w, h = 256, 256
    n = _noise_grid(h, w, seed=55)
    base = 44 + (n * 18).astype(np.uint8)
    arr = np.stack([base, base + 2, base + 6], axis=-1)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)
    # Concrete sidewalk/shoulder borders
    d.rectangle((0, 0, 24, h), fill=(138, 134, 128))
    d.rectangle((w - 25, 0, w - 1, h), fill=(138, 134, 128))
    # Median strip & double yellow center lines
    d.rectangle((122, 0, 125, h), fill=(228, 178, 42))
    d.rectangle((130, 0, 133, h), fill=(228, 178, 42))
    # White lane dashes
    for y in range(8, h, 48):
        d.rectangle((72, y, 75, y + 24), fill=(220, 224, 230))
        d.rectangle((180, y, 183, y + 24), fill=(220, 224, 230))
    # Edge lines
    d.rectangle((28, 0, 31, h), fill=(215, 218, 224))
    d.rectangle((w - 32, 0, w - 29, h), fill=(215, 218, 224))
    img.save(out_path)


def _draw_wheel_quadrant(img: Image.Image, x0: int, y0: int, size: int, rim_color=(188, 194, 204), spokes=5):
    """Draws crisp tire tread + alloy rim into a square atlas quadrant."""
    d = ImageDraw.Draw(img)
    d.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), fill=(26, 28, 32))
    cx, cy = x0 + size // 2, y0 + size // 2
    r_outer = int(size * 0.46)
    r_rim = int(size * 0.30)
    r_inner = int(size * 0.25)
    r_hub = int(size * 0.08)

    d.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), fill=(32, 34, 38), outline=(18, 20, 24), width=3)
    d.ellipse((cx - r_rim, cy - r_rim, cx + r_rim, cy + r_rim), fill=rim_color, outline=(70, 76, 84), width=3)
    d.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(28, 32, 38))
    for i in range(spokes):
        ang = (2.0 * math.pi * i) / spokes
        px = cx + math.cos(ang) * r_inner
        py = cy + math.sin(ang) * r_inner
        d.line((cx, cy, px, py), fill=rim_color, width=max(5, size // 18))
    d.ellipse((cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub), fill=(110, 116, 126), outline=rim_color, width=2)


def make_taxi_atlas(base_path: str, glow_path: str):
    """
    512x512 Taxi Body Atlas + 256x256 Taxi Glow Atlas.
    UV regions (PIL y=0 top -> UV v=1.0 top; UV v = 1 - y/H):
      TaxiBody (512x512):
        - Top-Left (u: 0.02..0.48, v: 0.52..0.98): Rich NYC cab yellow body fill
        - Bottom-Left (u: 0.02..0.48, v: 0.02..0.48): Wheel & silver 5-spoke rim
        - Top-Right (u: 0.52..0.98, v: 0.55..0.95): Side door yellow + checkered band + NYC TAXI
        - Mid-Right (u: 0.52..0.98, v: 0.28..0.50): Front chrome grille + black trim + bumper
        - Bot-Right (u: 0.52..0.98, v: 0.02..0.24): Dark charcoal bumper / underbody trim
    """
    img = Image.new("RGB", (512, 512), (242, 178, 18))
    d = ImageDraw.Draw(img)

    # Top-Left: NYC Yellow paint with subtle panel shading
    d.rectangle((0, 0, 255, 255), fill=(244, 182, 16))
    # Subtle hood stripe accent near bottom of TL? Keep pure clean cab yellow so body faces stay uniform.

    # Bottom-Left: Wheel & 5-spoke silver rim (y: 256..511)
    _draw_wheel_quadrant(img, 0, 256, 256, rim_color=(196, 202, 212), spokes=5)

    # Top-Right (x: 256..511, y: 0..224 -> UV u: 0.5..1.0, v: 0.5625..1.0): Side door panel with checkered stripe
    d.rectangle((256, 0, 511, 224), fill=(244, 182, 16))
    # Door seam lines
    d.line((262, 12, 506, 12), fill=(185, 134, 12), width=2)
    d.line((384, 12, 384, 210), fill=(175, 126, 10), width=2)
    # Crisp Black & White checkered taxi stripe across y=112..154
    sq = 16
    for row_i, cy in enumerate([112, 128, 144]):
        for col_i, cx in enumerate(range(256, 512, sq)):
            is_black = (row_i + col_i) % 2 == 0
            col = (18, 20, 24) if is_black else (246, 246, 248)
            d.rectangle((cx, cy, min(511, cx + sq - 1), cy + sq - 1), fill=col)
    # Bold "NYC TAXI" lettering above checkered stripe
    f_taxi = get_font(40, bold=True)
    f_sub = get_font(17, bold=True)
    d.text((280, 44), "NYC TAXI", font=f_taxi, fill=(18, 20, 26))
    d.text((288, 172), "RATE $2.50 • 5214", font=f_sub, fill=(28, 30, 36))

    # Mid-Right (x: 256..511, y: 240..368 -> UV v: 0.28..0.53): Front chrome grille + NY plate
    d.rectangle((256, 232, 511, 376), fill=(24, 28, 34))
    for gy in range(256, 336, 14):
        d.rectangle((272, gy, 496, gy + 6), fill=(178, 186, 198))
    # Yellow/Orange NY license plate center
    d.rectangle((352, 338, 416, 362), fill=(238, 178, 34), outline=(22, 36, 78), width=2)

    # Bot-Right (x: 256..511, y: 384..511 -> UV v: 0.0..0.25): Dark matte black trim/bumper
    d.rectangle((256, 384, 511, 511), fill=(24, 26, 30))

    img.save(base_path)

    # Glow Atlas (256x256):
    # Top half (y: 0..127 -> v: 0.5..1.0): Roof "TAXI" glowing amber medallion
    # Bot-Left (x: 0..127, y: 128..255 -> u: 0..0.5, v: 0..0.5): Warm white headlight
    # Bot-Right (x: 128..255, y: 128..255 -> u: 0.5..1.0, v: 0..0.5): Ruby red taillight
    gimg = Image.new("RGB", (256, 256), (255, 200, 60))
    gd = ImageDraw.Draw(gimg)
    gd.rectangle((0, 0, 255, 127), fill=(255, 204, 56))
    gd.rectangle((6, 6, 249, 121), outline=(28, 22, 12), width=6)
    f_med = get_font(60, bold=True)
    tb = gd.textbbox((0, 0), "TAXI", font=f_med)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    gd.text(((256 - tw) // 2, (128 - th) // 2 - 8), "TAXI", font=f_med, fill=(20, 18, 14))

    # Headlight
    gd.rectangle((0, 128, 127, 255), fill=(255, 248, 224))
    gd.ellipse((14, 142, 114, 242), fill=(255, 255, 248))
    # Taillight
    gd.rectangle((128, 128, 255, 255), fill=(235, 28, 28))
    gd.rectangle((140, 140, 244, 244), fill=(255, 62, 42))
    gimg.save(glow_path)


def make_police_atlas(base_path: str, glow_path: str):
    """
    512x512 NYPD-inspired Patrol Cruiser Atlas + 256x256 Lightbar/Lights Glow Atlas.
      - Top-Left (u: 0..0.5, v: 0.5..1.0): Crisp tactical white body
      - Bot-Left (u: 0..0.5, v: 0..0.5): Wheel & dark tactical steelie/silver rim
      - Top-Right (u: 0.5..1.0, v: 0.55..0.95): White door + navy stripe + gold shield + POLICE
      - Mid-Right (u: 0.5..1.0, v: 0.28..0.52): Deep navy-black body panels + push-bar grille
      - Bot-Right (u: 0.5..1.0, v: 0.0..0.25): Matte tactical black bumper & push bar
    """
    img = Image.new("RGB", (512, 512), (236, 240, 246))
    d = ImageDraw.Draw(img)

    # Top-Left: Clean white roof/doors base
    d.rectangle((0, 0, 255, 255), fill=(236, 240, 246))

    # Bottom-Left: Tactical steel/silver cruiser wheel
    _draw_wheel_quadrant(img, 0, 256, 256, rim_color=(142, 148, 158), spokes=6)

    # Top-Right: Police side door livery
    d.rectangle((256, 0, 511, 224), fill=(236, 240, 246))
    # Deep navy lower sill & upper stripe
    d.rectangle((256, 156, 511, 224), fill=(16, 26, 48))
    d.rectangle((256, 102, 511, 134), fill=(18, 36, 82))
    d.rectangle((256, 134, 511, 140), fill=(224, 178, 56))  # Gold pin-stripe
    # Gold shield emblem on door
    shield = [(278, 36), (314, 36), (318, 68), (296, 92), (274, 68)]
    d.polygon(shield, fill=(226, 178, 52), outline=(18, 32, 68))
    f_pol = get_font(38, bold=True)
    f_unit = get_font(16, bold=True)
    d.text((330, 42), "POLICE", font=f_pol, fill=(16, 28, 58))
    d.text((274, 172), "CORRIDOR PATROL • 911", font=f_unit, fill=(228, 234, 244))

    # Mid-Right: Deep navy-black hood/fender/trunk panels
    d.rectangle((256, 232, 511, 376), fill=(16, 24, 42))
    for gy in range(256, 336, 14):
        d.rectangle((276, gy, 492, gy + 6), fill=(52, 60, 74))

    # Bot-Right: Matte black tactical bumper / push bar
    d.rectangle((256, 384, 511, 511), fill=(20, 22, 28))
    img.save(base_path)

    # Police Glow Atlas (256x256):
    # Top-Left (y: 0..127, x: 0..127): Red lightbar pod
    # Top-Right (y: 0..127, x: 128..255): Blue lightbar pod
    # Bot-Left (y: 128..255, x: 0..127): Bright white strobe / headlight
    # Bot-Right (y: 128..255, x: 128..255): Ruby red taillight
    gimg = Image.new("RGB", (256, 256), (255, 255, 255))
    gd = ImageDraw.Draw(gimg)
    gd.rectangle((0, 0, 127, 127), fill=(255, 28, 36))
    gd.rectangle((128, 0, 255, 127), fill=(28, 118, 255))
    gd.rectangle((0, 128, 127, 255), fill=(248, 252, 255))
    gd.rectangle((128, 128, 255, 255), fill=(235, 24, 28))
    gimg.save(glow_path)


def make_heli_atlas(out_path: str):
    """256x256 sleek dark gunmetal metallic chopper hull texture with panel lines & rotor safety tips."""
    w, h = 256, 256
    n = _noise_grid(h, w, seed=88)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 36 + n * 16
    arr[:, :, 1] = 40 + n * 18
    arr[:, :, 2] = 48 + n * 20
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)

    # Top half: Dark gunmetal fuselage panels with subtle seam lines & rivets
    for y in range(0, 160, 40):
        d.line((0, y, 255, y), fill=(24, 27, 34), width=2)
    for x in range(0, 256, 64):
        d.line((x, 0, x, 160), fill=(26, 29, 36), width=2)
    # Subtle tactical gold/slate accent stripe at y=160..192
    d.rectangle((0, 160, 255, 192), fill=(32, 36, 44))
    d.rectangle((0, 170, 255, 178), fill=(212, 168, 54))

    # Bottom-Left (x: 0..127, y: 192..255): Rotor blade dark carbon + yellow safety tip
    d.rectangle((0, 192, 127, 255), fill=(28, 30, 36))
    d.rectangle((98, 192, 127, 255), fill=(238, 190, 36))

    # Bottom-Right (x: 128..255, y: 192..255): Turbine intake/exhaust dark grill
    d.rectangle((128, 192, 255, 255), fill=(18, 20, 24))
    for gx in range(134, 250, 10):
        d.line((gx, 196, gx, 252), fill=(52, 56, 64), width=3)

    img.save(out_path)


def make_vault_screen(out_path: str):
    """256x256 holographic gold containment vault HUD screen texture."""
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (12, 14, 20))
    d = ImageDraw.Draw(img)

    gold = (248, 196, 64)
    gold_dim = (138, 102, 28)
    bright = (255, 238, 178)

    # Outer tactical border
    d.rectangle((8, 8, 247, 247), outline=gold, width=3)
    d.rectangle((14, 14, 241, 241), outline=gold_dim, width=1)
    # Header bar
    d.rectangle((16, 16, 239, 44), fill=(58, 44, 14))
    f_hdr = get_font(14, bold=True)
    f_sm = get_font(12, bold=True)
    d.text((22, 22), "SANA PEARL // VAULT 01", font=f_hdr, fill=bright)

    # Central orbital Pearl reticle schematic
    cx, cy = 128, 128
    d.ellipse((cx - 56, cy - 56, cx + 56, cy + 56), outline=gold_dim, width=2)
    d.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), outline=gold, width=2)
    # Tilted orbital ellipses
    d.arc((cx - 64, cy - 22, cx + 64, cy + 22), 0, 360, fill=gold, width=2)
    d.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=bright, outline=gold, width=2)

    # Bottom status bars
    d.text((22, 194), "CONTAINMENT FIELD: LOCKED", font=f_sm, fill=gold)
    for bx in range(22, 230, 18):
        col = bright if bx < 190 else gold_dim
        d.rectangle((bx, 214, bx + 12, 230), fill=col)

    img.save(out_path)


def get_texture_paths(tex_dir: str):
    return {
        "statue_patina": os.path.join(tex_dir, "statue_patina.png"),
        "stone_granite": os.path.join(tex_dir, "stone_granite.png"),
        "bridge_stone": os.path.join(tex_dir, "bridge_stone.png"),
        "bridge_deck": os.path.join(tex_dir, "bridge_deck.png"),
        "taxi_atlas": os.path.join(tex_dir, "taxi_atlas.png"),
        "taxi_glow": os.path.join(tex_dir, "taxi_glow.png"),
        "police_atlas": os.path.join(tex_dir, "police_atlas.png"),
        "police_glow": os.path.join(tex_dir, "police_glow.png"),
        "heli_atlas": os.path.join(tex_dir, "heli_atlas.png"),
        "vault_screen": os.path.join(tex_dir, "vault_screen.png"),
    }


def generate_all_textures(tex_dir: str):
    os.makedirs(tex_dir, exist_ok=True)
    paths = get_texture_paths(tex_dir)
    make_statue_patina(paths["statue_patina"])
    make_ashlar_stone(paths["stone_granite"], base_rgb=(176, 166, 152), seed=7)
    make_ashlar_stone(paths["bridge_stone"], base_rgb=(188, 164, 134), seed=19)
    make_bridge_deck(paths["bridge_deck"])
    make_taxi_atlas(paths["taxi_atlas"], paths["taxi_glow"])
    make_police_atlas(paths["police_atlas"], paths["police_glow"])
    make_heli_atlas(paths["heli_atlas"])
    make_vault_screen(paths["vault_screen"])
    return paths


if __name__ == "__main__":
    out = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch/tex_tmp"
    res = generate_all_textures(out)
    print("Textures generated:", len(res))
