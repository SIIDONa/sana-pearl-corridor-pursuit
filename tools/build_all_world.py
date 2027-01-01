#!/usr/bin/env python3
"""
End-to-end native Python 3.12 orchestrator for SANA PEARL world assets:
1. Generates crisp textures via Pillow (outside Blender to avoid FreeType library conflict)
2. Runs Blender 4.0.2 to export all 7 GLBs and render 8 Cycles CPU preview panels
3. Stitches & labels the crisp contact sheet preview in scratch/world_assets_preview.png
"""

import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.append(TOOLS_DIR)

from world_textures import generate_all_textures

SCRATCH_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch"
TEX_DIR = os.path.join(SCRATCH_DIR, "tex_tmp")
PANEL_DIR = os.path.join(SCRATCH_DIR, "panels")
REPORT_JSON = os.path.join(SCRATCH_DIR, "world_glb_report.json")
PREVIEW_PATH = os.path.join(SCRATCH_DIR, "world_assets_preview.png")


def stitch_contact_sheet():
    with open(REPORT_JSON, "r") as f:
        reports = json.load(f)

    titles = [
        ("1. statue_of_liberty.glb", "statue_of_liberty.glb"),
        ("2. brooklyn_bridge.glb", "brooklyn_bridge.glb"),
        ("3. ny_taxi.glb", "ny_taxi.glb"),
        ("4. ny_police_car.glb", "ny_police_car.glb"),
        ("5. helicopter.glb", "helicopter.glb"),
        ("6. sana_pearl_pickup.glb", "sana_pearl_pickup.glb"),
        ("7. pearl_containment_case.glb", "pearl_containment_case.glb"),
        ("8. Scale Check (Taxi + Case + Pearl + Police)", None),
    ]

    pw, ph = 480, 500
    header_h = 40
    cols, rows = 4, 2
    sheet = Image.new("RGB", (cols * pw, rows * (ph + header_h)), (14, 18, 26))
    draw = ImageDraw.Draw(sheet)

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(font_path, 16) if os.path.exists(font_path) else ImageFont.load_default()
    font_sm = ImageFont.truetype(font_path, 13) if os.path.exists(font_path) else ImageFont.load_default()

    for idx, (title, fname) in enumerate(titles):
        p_png = os.path.join(PANEL_DIR, f"panel_{idx}.png")
        im = Image.open(p_png).convert("RGB")
        col = idx % cols
        row = idx // cols
        x0 = col * pw
        y0 = row * (ph + header_h)
        sheet.paste(im, (x0, y0 + header_h))
        draw.rectangle((x0, y0, x0 + pw - 1, y0 + header_h - 1), fill=(20, 26, 38))
        draw.line((x0, y0 + header_h - 1, x0 + pw, y0 + header_h - 1), fill=(225, 178, 62), width=2)
        draw.text((x0 + 12, y0 + 10), title, font=font, fill=(248, 224, 148))

        if fname and fname in reports:
            rep = reports[fname]
            b = rep["bbox_godot"]
            info_txt = f"{rep['tris']} tris | {b[0]:.2f}x{b[1]:.2f}x{b[2]:.2f}m"
            draw.rectangle((x0 + 8, y0 + header_h + ph - 30, x0 + pw - 8, y0 + header_h + ph - 6), fill=(12, 16, 24))
            draw.text((x0 + 14, y0 + header_h + ph - 25), info_txt, font=font_sm, fill=(225, 236, 248))

    sheet.save(PREVIEW_PATH)
    print(f"Stitched crisp contact sheet: {PREVIEW_PATH}")


def main():
    print("[1/3] Generating crisp textures with native Python Pillow...")
    generate_all_textures(TEX_DIR)

    print("[2/3] Running Blender 4.0.2 to export GLBs and render Cycles panels...")
    gen_script = os.path.join(TOOLS_DIR, "generate_world_assets.py")
    clean_env = {k: v for k, v in os.environ.items() if not k.startswith(("PYENV", "PYTHON", "_PYENV"))}
    subprocess.run(["blender", "-b", "--python", gen_script], env=clean_env, check=True)

    print("[3/3] Stitching labeled preview contact sheet...")
    stitch_contact_sheet()
    print("DONE!")


if __name__ == "__main__":
    main()
