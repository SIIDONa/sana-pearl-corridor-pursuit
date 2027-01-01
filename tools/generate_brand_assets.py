#!/usr/bin/env python3
"""Generates crisp transparent PNG UI icons, logos, and tactical textures for SANA PEARL: CORRIDOR PURSUIT."""

import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_UI = "/home/antigravity/sana_pearl_corridor_pursuit/assets/ui"
OUT_TEX = "/home/antigravity/sana_pearl_corridor_pursuit/assets/textures"
os.makedirs(OUT_UI, exist_ok=True)
os.makedirs(OUT_TEX, exist_ok=True)


def get_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_glowing_pearl(base: Image.Image, cx: int, cy: int, radius: int, ring_scale: float = 1.85):
    w, h = base.size
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r_mult, alpha in [(2.6, 32), (2.0, 60), (1.45, 115), (1.15, 165)]:
        rr = int(radius * r_mult)
        gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(255, 205, 95, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(4, radius // 3)))
    base.alpha_composite(glow)

    # Orbital rings behind/around pearl
    rings = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rings)
    rw = int(radius * ring_scale)
    rh = int(radius * 0.62)
    for angle_deg in (-22, 26):
        ring_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        rld = ImageDraw.Draw(ring_layer)
        rld.ellipse(
            (cx - rw, cy - rh, cx + rw, cy + rh),
            outline=(255, 212, 102, 240),
            width=max(3, radius // 10),
        )
        rld.ellipse(
            (cx - rw + 2, cy - rh + 2, cx + rw - 2, cy + rh - 2),
            outline=(255, 245, 195, 200),
            width=max(1, radius // 20),
        )
        rotated = ring_layer.rotate(angle_deg, center=(cx, cy), resample=Image.BICUBIC)
        rings.alpha_composite(rotated)
    base.alpha_composite(rings)

    # Pearl sphere body with specular highlight
    pearl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pearl)
    pd.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(228, 175, 72, 255))
    pd.ellipse(
        (cx - int(radius * 0.92), cy - int(radius * 0.92), cx + int(radius * 0.88), cy + int(radius * 0.88)),
        fill=(248, 222, 152, 255),
    )
    pd.ellipse(
        (cx - int(radius * 0.72), cy - int(radius * 0.78), cx + int(radius * 0.50), cy + int(radius * 0.45)),
        fill=(255, 246, 224, 255),
    )
    pd.ellipse(
        (cx - int(radius * 0.52), cy - int(radius * 0.58), cx - int(radius * 0.08), cy - int(radius * 0.14)),
        fill=(255, 255, 255, 255),
    )
    base.alpha_composite(pearl)


def make_logo():
    w, h = 1024, 420
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_glowing_pearl(img, 512, 108, 60, ring_scale=2.25)

    draw = ImageDraw.Draw(img)
    title_font = get_font(96, bold=True)
    sub_font = get_font(38, bold=True)
    tag_font = get_font(24, bold=False)

    title = "SANA PEARL"
    tb = draw.textbbox((0, 0), title, font=title_font)
    tw = tb[2] - tb[0]
    tx = (w - tw) // 2
    ty = 175

    # Shadow & gold bevel feel
    for offset, col in [(5, (10, 14, 22, 220)), (3, (125, 82, 16, 255))]:
        draw.text((tx + offset, ty + offset), title, font=title_font, fill=col)
    draw.text((tx, ty), title, font=title_font, fill=(247, 204, 88, 255))
    draw.text((tx, ty - 2), title, font=title_font, fill=(255, 232, 148, 165))

    sub = "CORRIDOR PURSUIT"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    sw = sb[2] - sb[0]
    sx = (w - sw) // 2
    sy = 285
    line_y = sy + (sb[3] - sb[1]) // 2 + 4
    draw.line((130, line_y, sx - 24, line_y), fill=(229, 180, 75, 230), width=4)
    draw.line((sx + sw + 24, line_y, w - 130, line_y), fill=(229, 180, 75, 230), width=4)
    draw.text((sx + 2, sy + 2), sub, font=sub_font, fill=(8, 12, 18, 230))
    draw.text((sx, sy), sub, font=sub_font, fill=(240, 244, 250, 255))

    tag = "One Pearl. Six Cities. One Mission."
    gb = draw.textbbox((0, 0), tag, font=tag_font)
    gw = gb[2] - gb[0]
    draw.text(((w - gw) // 2, 348), tag, font=tag_font, fill=(235, 202, 118, 245))

    img.save(os.path.join(OUT_UI, "sana_pearl_logo.png"))


def make_pearl_icon():
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw_glowing_pearl(img, 128, 128, 56, ring_scale=1.95)
    img.save(os.path.join(OUT_UI, "pearl_icon.png"))


def make_siidona_badge():
    w, h = 520, 120
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Stylized controller icon
    d.rounded_rectangle((20, 28, 108, 86), radius=24, fill=(240, 244, 252, 245), outline=(235, 190, 82, 255), width=3)
    d.line((38, 57, 56, 57), fill=(18, 24, 38, 255), width=5)
    d.line((47, 48, 47, 66), fill=(18, 24, 38, 255), width=5)
    d.ellipse((78, 45, 86, 53), fill=(215, 152, 32, 255))
    d.ellipse((86, 58, 94, 66), fill=(215, 152, 32, 255))

    f1 = get_font(30, bold=True)
    f2 = get_font(17, bold=False)
    d.text((128, 26), "SIIDONA GAMES", font=f1, fill=(255, 255, 255, 250))
    d.text((128, 66), "SIIDONA ENTERTAINMENT  |  MELAX DIGITALS", font=f2, fill=(235, 194, 92, 240))
    img.save(os.path.join(OUT_UI, "siidona_badge.png"))


def make_touch_icons():
    # Joystick background & knob
    bg = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(bg)
    d.ellipse((12, 12, 244, 244), fill=(12, 17, 26, 130), outline=(229, 180, 75, 210), width=5)
    d.ellipse((34, 34, 222, 222), outline=(229, 180, 75, 90), width=2)
    bg.save(os.path.join(OUT_UI, "touch_joystick_bg.png"))

    knob = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    kd = ImageDraw.Draw(knob)
    kd.ellipse((10, 10, 118, 118), fill=(235, 188, 78, 215), outline=(255, 240, 190, 245), width=4)
    kd.ellipse((28, 24, 72, 68), fill=(255, 248, 225, 110))
    knob.save(os.path.join(OUT_UI, "touch_joystick_knob.png"))

    # Circular button frame + crisp vector icons
    def make_btn(name: str, label: str, draw_fn):
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        bd = ImageDraw.Draw(im)
        bd.ellipse((8, 8, 152, 152), fill=(14, 19, 30, 175), outline=(229, 180, 75, 235), width=5)
        draw_fn(bd)
        f = get_font(20, bold=True)
        tb = bd.textbbox((0, 0), label, font=f)
        bd.text(((160 - (tb[2] - tb[0])) // 2, 112), label, font=f, fill=(245, 235, 200, 240))
        im.save(os.path.join(OUT_UI, name))

    def draw_jump(bd):
        bd.polygon([(80, 32), (52, 70), (70, 70), (70, 98), (90, 98), (90, 70), (108, 70)], fill=(255, 220, 115, 245))

    def draw_run(bd):
        bd.polygon([(60, 38), (92, 66), (60, 94), (60, 80), (76, 66), (60, 52)], fill=(255, 220, 115, 245))
        bd.polygon([(84, 38), (116, 66), (84, 94), (84, 80), (100, 66), (84, 52)], fill=(255, 220, 115, 245))

    def draw_crouch(bd):
        bd.ellipse((70, 34, 90, 54), fill=(255, 220, 115, 245))
        bd.polygon([(64, 58), (96, 58), (104, 86), (88, 96), (72, 96), (56, 84)], fill=(255, 220, 115, 245))

    def draw_interact(bd):
        bd.ellipse((54, 42, 106, 94), outline=(255, 220, 115, 245), width=6)
        bd.ellipse((70, 58, 90, 78), fill=(255, 245, 200, 255))

    def draw_pause(bd):
        bd.rounded_rectangle((56, 40, 72, 98), radius=4, fill=(255, 220, 115, 245))
        bd.rounded_rectangle((88, 40, 104, 98), radius=4, fill=(255, 220, 115, 245))

    make_btn("btn_jump.png", "JUMP", draw_jump)
    make_btn("btn_run.png", "RUN", draw_run)
    make_btn("btn_crouch.png", "STEALTH", draw_crouch)
    make_btn("btn_interact.png", "USE", draw_interact)
    make_btn("btn_pause.png", "PAUSE", draw_pause)


def make_world_textures():
    # Asphalt road texture with lane markings (512x512)
    road = Image.new("RGB", (512, 512), (42, 46, 54))
    rd = ImageDraw.Draw(road)
    for y in range(0, 512, 4):
        for x in range(0, 512, 4):
            v = ((x * 37 + y * 91) % 13) - 6
            rd.rectangle((x, y, x + 3, y + 3), fill=(42 + v, 46 + v, 54 + v))
    # Yellow double center line
    rd.rectangle((246, 0, 252, 512), fill=(224, 178, 46))
    rd.rectangle((260, 0, 266, 512), fill=(224, 178, 46))
    # Side edge lines
    rd.rectangle((14, 0, 22, 512), fill=(215, 220, 226))
    rd.rectangle((490, 0, 498, 512), fill=(215, 220, 226))
    road.save(os.path.join(OUT_TEX, "ny_road.png"))

    # Sidewalk concrete slab grid (512x512)
    walk = Image.new("RGB", (512, 512), (146, 148, 150))
    wd = ImageDraw.Draw(walk)
    for y in range(0, 512, 4):
        for x in range(0, 512, 4):
            v = ((x * 19 + y * 53) % 11) - 5
            wd.rectangle((x, y, x + 3, y + 3), fill=(144 + v, 146 + v, 148 + v))
    for g in range(0, 512, 128):
        wd.line((g, 0, g, 512), fill=(102, 104, 108), width=4)
        wd.line((0, g, 512, g), fill=(102, 104, 108), width=4)
    walk.save(os.path.join(OUT_TEX, "ny_sidewalk.png"))

    # NY Building facade textures: brownstone & glass skyscraper
    brown = Image.new("RGB", (512, 512), (112, 66, 52))
    bd = ImageDraw.Draw(brown)
    for row in range(0, 512, 16):
        bd.line((0, row, 512, row), fill=(86, 48, 38), width=2)
    for wy in range(32, 480, 120):
        for wx in range(36, 480, 118):
            bd.rectangle((wx - 4, wy - 6, wx + 68, wy + 84), fill=(68, 42, 34))
            bd.rectangle((wx, wy, wx + 64, wy + 78), fill=(36, 48, 66))
            bd.rectangle((wx + 6, wy + 6, wx + 28, wy + 72), fill=(68, 92, 118))
            bd.rectangle((wx + 34, wy + 6, wx + 58, wy + 72), fill=(52, 72, 98))
            bd.rectangle((wx - 6, wy + 78, wx + 70, wy + 88), fill=(154, 128, 112))
    brown.save(os.path.join(OUT_TEX, "ny_brownstone.png"))

    glass = Image.new("RGB", (512, 512), (34, 52, 74))
    gd = ImageDraw.Draw(glass)
    for wy in range(8, 512, 64):
        for wx in range(8, 512, 64):
            lit = ((wx * 7 + wy * 13) % 5) == 0
            col = (210, 185, 118) if lit else (56, 86, 118)
            gd.rectangle((wx, wy, wx + 52, wy + 48), fill=col)
            gd.rectangle((wx + 4, wy + 4, wx + 24, wy + 44), fill=(90, 126, 162) if not lit else (240, 218, 152))
        gd.rectangle((0, wy + 52, 512, wy + 60), fill=(24, 30, 40))
    glass.save(os.path.join(OUT_TEX, "ny_skyscraper.png"))

    # Warehouse / brick wall for dock zone
    brick = Image.new("RGB", (512, 512), (76, 82, 92))
    kd = ImageDraw.Draw(brick)
    for x in range(0, 512, 32):
        kd.line((x, 0, x, 512), fill=(56, 62, 70), width=4)
    for y in range(0, 512, 128):
        kd.line((0, y, 512, y), fill=(44, 48, 56), width=5)
    brick.save(os.path.join(OUT_TEX, "ny_warehouse.png"))


if __name__ == "__main__":
    make_logo()
    make_pearl_icon()
    make_siidona_badge()
    make_touch_icons()
    make_world_textures()
    print("Generated all UI and world textures successfully.")
