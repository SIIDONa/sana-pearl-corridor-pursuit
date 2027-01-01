#!/usr/bin/env python3
"""Generates all character PBR textures (Hero face/suit/scarf, Enemy armor, Civilian) for SANA PEARL: CORRIDOR PURSUIT."""

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter

REF_HERO_IMG = "/home/antigravity/upload/26c92e59-4279-489c-bcaa-556b09c95f5b/file_0000000033e492119ef9426d4fce0003.png"
OUT_TEX_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/textures/characters"


def head_xyz_to_uv(x: float, y: float, z: float, scale: float = 1.0, theta_override: float = None) -> tuple[float, float]:
    """Canonical cylindrical-hybrid front projection UV mapping matching the 3D head mesh."""
    xs, ys, zs = x / scale, y / scale, z / scale
    theta = theta_override if theta_override is not None else math.atan2(-xs, ys)
    front_rad = math.radians(74.0)
    front_u_half = 0.34  # front [-74, +74] deg -> u in [0.16, 0.84]
    if abs(theta) <= front_rad:
        u = 0.5 + (theta / front_rad) * front_u_half
    elif theta > front_rad:
        t = (theta - front_rad) / (math.pi - front_rad)
        u = (0.5 + front_u_half) + t * (0.5 - front_u_half)
    else:
        t = (-theta - front_rad) / (math.pi - front_rad)
        u = (0.5 - front_u_half) - t * (0.5 - front_u_half)
    v = 0.04 + (zs - 1.485) / (1.805 - 1.485) * 0.84
    return max(0.0, min(1.0, u)), max(0.0, min(1.0, v))


def uv_to_px(u: float, v: float, size: int = 1024) -> tuple[float, float]:
    return u * (size - 1), (1.0 - v) * (size - 1)


def u_to_abs_deg(u: np.ndarray) -> np.ndarray:
    """Invert head_xyz_to_uv u -> |deg| in [0, 180] for seamless hair curve alignment."""
    front_deg = 74.0
    front_u_half = 0.34
    du = np.abs(u - 0.5)
    return np.where(
        du <= front_u_half,
        (du / front_u_half) * front_deg,
        front_deg + ((du - front_u_half) / (0.5 - front_u_half)) * (180.0 - front_deg)
    )


def hero_hairline_z_from_deg(abs_deg: np.ndarray | float) -> np.ndarray | float:
    """Smooth C1/C2 hairline Z height curve from forehead center -> temples -> sideburns -> ear arch -> nape."""
    # Control points in (|deg|, z):
    #   0: 1.744 (tall noble forehead)
    #  28: 1.740 (gentle forehead corner)
    #  48: 1.716 (temple taper)
    #  66: 1.658 (sideburn dip in front of ear)
    #  84: 1.692 (clean arch above ear)
    # 108: 1.640 (behind ear)
    # 145: 1.600 (nape taper)
    # 180: 1.594 (back center nape)
    xp = np.array([0.0, 28.0, 48.0, 66.0, 84.0, 108.0, 145.0, 180.0])
    fp = np.array([1.744, 1.740, 1.716, 1.658, 1.692, 1.640, 1.600, 1.594])
    return np.interp(abs_deg, xp, fp)


def generate_organic_curly_hair(size: int, seed: int = 19) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    for freq, amp, sigma in [(1.0, 0.45, 2.0), (1.8, 0.35, 1.4), (3.0, 0.25, 0.9)]:
        n1 = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
        n2 = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
        b1 = gaussian_filter(n1, sigma=sigma * 4.5, mode="wrap")
        b2 = gaussian_filter(n2, sigma=sigma * 2.2, mode="wrap")
        rings = np.sin(b1 * 18.0 * freq) * np.cos(b2 * 18.0 * freq)
        curl_hi = np.clip(rings * 0.5 + 0.5, 0.0, 1.0) ** 2.2
        acc += amp * curl_hi
    acc = acc / max(acc.max(), 1e-5)
    strands = gaussian_filter(rng.normal(0.0, 1.0, (size, size)).astype(np.float32), sigma=0.7, mode="wrap")
    strand_hi = np.clip(strands * 1.4, -0.02, 0.04)
    dark_col = np.array([0.018, 0.015, 0.014], dtype=np.float32)
    crest_col = np.array([0.132, 0.112, 0.100], dtype=np.float32)
    hair = dark_col[None, None, :] + acc[:, :, None] * (crest_col - dark_col)[None, None, :]
    return np.clip(hair + strand_hi[:, :, None], 0.012, 0.19)


def build_hero_head_textures():
    im = Image.open(REF_HERO_IMG).convert("RGB")
    crop = np.array(im.crop((500, 0, 820, 360)), dtype=np.float32) / 255.0
    ch, cw, _ = crop.shape
    SIZE = 1024

    def cyl_pt(deg, z, rx=0.091, ry=0.096):
        rad = math.radians(deg)
        return (-rx * math.sin(rad), ry * math.cos(rad), z)

    # Wider, natural frontal landmark proportions matching our widened 3D head mesh (rx=0.091m)!
    pairs = [
        ((166, 28),  (0.0, 0.050, 1.798)),    # crown top
        ((166, 62),  (0.0, 0.088, 1.744)),    # hairline center
        ((167, 105), (0.0, 0.097, 1.716)),    # mid forehead
        ((170, 147), (0.0, 0.099, 1.696)),    # glabella
        ((170, 165), (0.0, 0.106, 1.684)),    # nose bridge
        ((175, 197), (0.0, 0.120, 1.648)),    # nose tip
        ((170, 217), (0.0, 0.101, 1.635)),    # subnasale
        ((166, 239), (0.0, 0.101, 1.620)),    # upper lip
        ((166, 256), (0.0, 0.098, 1.610)),    # mouth center
        ((165, 274), (0.0, 0.097, 1.598)),    # lower lip bottom
        ((165, 287), (0.0, 0.092, 1.588)),    # chin fold
        ((164, 326), (0.0, 0.088, 1.568)),    # goatee/chin bottom

        # Right eye & brow (wider natural spacing: pupil at x=0.036, outer at x=0.056!)
        ((144, 165), (0.018, 0.092, 1.684)),
        ((118, 162), (0.036, 0.090, 1.684)),
        ((92, 160),  (0.056, 0.080, 1.684)),
        ((118, 155), (0.036, 0.090, 1.690)),
        ((118, 169), (0.036, 0.090, 1.678)),
        ((154, 148), (0.015, 0.097, 1.696)),
        ((118, 142), (0.038, 0.092, 1.701)),
        ((78, 146),  (0.062, 0.074, 1.694)),

        # Left eye & brow (symmetric wider spacing)
        ((190, 165), (-0.018, 0.092, 1.684)),
        ((212, 167), (-0.036, 0.090, 1.684)),
        ((231, 168), (-0.056, 0.080, 1.684)),
        ((212, 160), (-0.036, 0.090, 1.690)),
        ((212, 174), (-0.036, 0.090, 1.678)),
        ((182, 150), (-0.015, 0.097, 1.696)),
        ((214, 148), (-0.038, 0.092, 1.701)),
        ((233, 152), (-0.062, 0.074, 1.694)),

        # Nose wings & mouth corners (wider!)
        ((146, 208), (0.022, 0.100, 1.640)),
        ((196, 210), (-0.022, 0.100, 1.640)),
        ((118, 258), (0.029, 0.088, 1.610)),
        ((208, 260), (-0.029, 0.088, 1.610)),

        # Lit right side extends all the way out to +-66 deg (using his real temple/cheek/jaw!);
        # Left side mapped cleanly without stretching blue sky
        ((82, 60),   cyl_pt(-42, 1.740)),
        ((206, 70),  cyl_pt(+29, 1.740)),
        ((52, 128),  cyl_pt(-62, 1.695)),
        ((228, 128), cyl_pt(+34, 1.695)),
        ((48, 182),  cyl_pt(-66, 1.662)),
        ((230, 182), cyl_pt(+35, 1.662)),
        ((54, 244),  cyl_pt(-62, 1.618)),
        ((218, 246), cyl_pt(+32, 1.618)),
        ((88, 294),  cyl_pt(-44, 1.584)),
        ((196, 296), cyl_pt(+25, 1.584)),
    ]

    src_pts = np.array([p[0] for p in pairs], dtype=np.float64)
    dst_pts = np.array([uv_to_px(*head_xyz_to_uv(*p[1]), SIZE) for p in pairs], dtype=np.float64)

    rbf = RBFInterpolator(dst_pts, src_pts, kernel="thin_plate_spline", smoothing=10.0)
    grid_y, grid_x = np.mgrid[0:SIZE, 0:SIZE]
    mapped = rbf(np.column_stack([grid_x.ravel(), grid_y.ravel()])).reshape(SIZE, SIZE, 2)

    mx, my = mapped[:, :, 0], mapped[:, :, 1]
    x0 = np.clip(np.floor(mx).astype(np.int32), 0, cw - 2)
    y0 = np.clip(np.floor(my).astype(np.int32), 0, ch - 2)
    fx = np.clip(mx - x0, 0.0, 1.0)[..., None]
    fy = np.clip(my - y0, 0.0, 1.0)[..., None]

    warped = (
        crop[y0, x0] * (1 - fx) * (1 - fy)
        + crop[y0, x0 + 1] * fx * (1 - fy)
        + crop[y0 + 1, x0] * (1 - fx) * fy
        + crop[y0 + 1, x0 + 1] * fx * fy
    )

    sky_bleed = np.clip((warped[:, :, 2] - warped[:, :, 0] - 0.02) / 0.12, 0.0, 1.0)
    lum = 0.299 * warped[:, :, 0] + 0.587 * warped[:, :, 1] + 0.114 * warped[:, :, 2]

    # Tight front mask avoiding left sky while extending full lit right cheek out to -65 deg
    mask_img = Image.new("L", (SIZE, SIZE), 0)
    outline_front = [
        uv_to_px(*head_xyz_to_uv(0.0, 0.050, 1.795), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+26, 1.755)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+33, 1.705)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+34, 1.660)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+30, 1.615)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+22, 1.578)), SIZE),
        uv_to_px(*head_xyz_to_uv(0.0, 0.088, 1.556), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-40, 1.578)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-60, 1.616)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-64, 1.660)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-58, 1.710)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-40, 1.758)), SIZE),
    ]
    ImageDraw.Draw(mask_img).polygon(outline_front, fill=255)
    face_mask = (np.array(mask_img.filter(ImageFilter.GaussianBlur(radius=24)), dtype=np.float32) / 255.0) * (1.0 - sky_bleed)

    skin_conf = np.clip((lum - 0.14) / 0.18, 0.0, 1.0) * face_mask * (1.0 - sky_bleed)
    smooth_skin = gaussian_filter(warped * skin_conf[:, :, None], sigma=(16, 16, 0)) / (gaussian_filter(skin_conf, sigma=16)[:, :, None] + 1e-5)

    # Sample his actual lit cheek & temple skin tone directly so surrounding skin matches imperceptibly!
    lit_cheek_sample = warped[450:580, 260:340]
    sampled_skin_col = np.median(lit_cheek_sample.reshape(-1, 3), axis=0).astype(np.float32)
    # Warm rich Ethiopian amber-brown target anchored to his real cheek tone
    target_skin = 0.65 * sampled_skin_col + 0.35 * np.array([0.82, 0.495, 0.300], dtype=np.float32)

    desired_smooth = 0.55 * smooth_skin[:, ::-1, :] + 0.45 * target_skin[None, None, :]
    ratio = np.clip(desired_smooth / np.maximum(smooth_skin, 0.16), 0.78, 1.72)

    x_norm = np.linspace(0.0, 1.0, SIZE, dtype=np.float32)[None, :]
    shade_weight = np.clip((x_norm - 0.47) / 0.11, 0.0, 1.0)
    glare_weight = np.clip((lum - 0.72) / 0.22, 0.0, 1.0) * 0.65
    apply_w = np.maximum(shade_weight * 0.94, glare_weight) * face_mask

    balanced = np.clip(warped * (1.0 - apply_w[:, :, None] + apply_w[:, :, None] * ratio), 0.0, 1.0)
    # Normalize outer lit cheek color slightly so it flows seamlessly into base canvas
    outer_r_calm = np.clip((0.36 - x_norm) / 0.14, 0.0, 1.0) * 0.35 * face_mask
    balanced = balanced * (1.0 - outer_r_calm[:, :, None]) + target_skin[None, None, :] * outer_r_calm[:, :, None]

    balanced_lit_mirror = balanced[:, ::-1, :]

    # Wide symmetric face mask out to +-65 deg with broad 40px feathering!
    sym_mask_img = Image.new("L", (SIZE, SIZE), 0)
    outline_sym = [
        uv_to_px(*head_xyz_to_uv(0.0, 0.050, 1.795), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+40, 1.758)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+62, 1.710)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+66, 1.660)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+62, 1.616)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(+40, 1.578)), SIZE),
        uv_to_px(*head_xyz_to_uv(0.0, 0.088, 1.556), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-40, 1.578)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-62, 1.616)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-66, 1.660)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-62, 1.710)), SIZE),
        uv_to_px(*head_xyz_to_uv(*cyl_pt(-40, 1.758)), SIZE),
    ]
    ImageDraw.Draw(sym_mask_img).polygon(outline_sym, fill=255)
    # Cosine-like ultra-wide soft Gaussian feather (radius=40!) so ZERO oval/box edge is visible!
    sym_mask_raw = np.array(sym_mask_img.filter(ImageFilter.GaussianBlur(radius=40)), dtype=np.float32) / 255.0
    sym_mask = 0.5 - 0.5 * np.cos(np.clip(sym_mask_raw, 0.0, 1.0) * math.pi)

    outer_l_blend = np.clip((x_norm - 0.590) / 0.045, 0.0, 1.0)
    eyebag_fix = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(eyebag_fix).ellipse((568, 476, 626, 528), fill=255)
    eb_w = np.array(eyebag_fix.filter(ImageFilter.GaussianBlur(radius=12)), dtype=np.float32) / 255.0 * 0.72
    outer_l_blend = np.maximum(outer_l_blend, eb_w)

    composite_face = balanced * (1.0 - outer_l_blend[:, :, None]) + balanced_lit_mirror * outer_l_blend[:, :, None]
    fill_left = np.clip(sym_mask - face_mask, 0.0, 1.0)
    final_face = composite_face * face_mask[:, :, None] + balanced_lit_mirror * fill_left[:, :, None]
    final_face_w = np.clip(np.maximum(face_mask, sym_mask), 0.0, 1.0)

    # --- SEAMLESS SKIN CANVAS MATCHING REAL PHOTO SKIN PORE & TONE ---
    rng = np.random.default_rng(42)
    base = np.full((SIZE, SIZE, 3), target_skin, dtype=np.float32)
    y_norm = np.linspace(0.0, 1.0, SIZE, dtype=np.float32)[:, None]
    # Soft natural shading under jawline/chin & down neck
    chin_ao = 1.0 - 0.14 * np.exp(-((y_norm - 0.77) / 0.055) ** 2) * np.exp(-((x_norm - 0.5) / 0.24) ** 2)
    neck_grad = 1.0 - 0.07 * np.clip((y_norm - 0.75) / 0.25, 0.0, 1.0)
    # Extract real skin micro-pore detail from lit cheek and tile seamlessly over base skin!
    pore_patch = lit_cheek_sample - gaussian_filter(lit_cheek_sample, sigma=(8, 8, 0))
    ph, pw, _ = pore_patch.shape
    p_tile = np.concatenate([
        np.concatenate([pore_patch, pore_patch[:, ::-1, :]], axis=1),
        np.concatenate([pore_patch[::-1, :, :], pore_patch[::-1, ::-1, :]], axis=1),
    ], axis=0)
    pore_full = np.tile(p_tile, (SIZE // (2 * ph) + 1, SIZE // (2 * pw) + 1, 1))[:SIZE, :SIZE]
    fine_grain = gaussian_filter(rng.normal(0.0, 0.018, (SIZE, SIZE)), sigma=1.1, mode="wrap")
    base = np.clip(
        base * chin_ao[:, :, None] * neck_grad[:, :, None]
        + pore_full * 0.65
        + fine_grain[:, :, None] * np.array([0.7, 0.45, 0.3]),
        0.0, 1.0
    )

    # --- SMOOTH NATURAL CURLY BLACK HAIR (matching hero_hairline_z_from_deg!) ---
    hair_tiled = generate_organic_curly_hair(SIZE, seed=19)
    u_grid = np.linspace(0.0, 1.0, SIZE, dtype=np.float32)
    abs_deg_grid = u_to_abs_deg(u_grid)[None, :]
    hair_z_bot = hero_hairline_z_from_deg(abs_deg_grid)
    # Convert hairline z -> py in [0, 1023]
    hair_v_bot = 0.04 + (hair_z_bot - 1.485) / (1.805 - 1.485) * 0.84
    hair_bottom_py = (1.0 - hair_v_bot) * (SIZE - 1)
    hair_bottom_py = hair_bottom_py + gaussian_filter(rng.normal(0.0, 6.0, (SIZE,)), sigma=5.0, mode="wrap")[None, :]
    hair_mask = np.clip((hair_bottom_py - grid_y) / 22.0, 0.0, 1.0)
    # Smooth sideburn taper fade (no sharp line!)
    sideburn_fade = 1.0 - 0.25 * np.exp(-((abs_deg_grid - 68.0) / 14.0) ** 2) * np.clip((grid_y - 310.0) / 80.0, 0.0, 1.0)
    hair_mask = hair_mask * sideburn_fade

    canvas = base * (1.0 - hair_mask[:, :, None]) + hair_tiled * hair_mask[:, :, None]

    # Clean Ears placed cleanly at ear UVs (|deg| ~ 86 -> u ~ 0.140 and 0.860)
    ear_crop = crop[162:234, 4:42].copy()
    eh, ew, _ = ear_crop.shape
    ear_sky = np.clip((ear_crop[:, :, 2] - ear_crop[:, :, 0] + 0.03) / 0.10, 0.0, 1.0)
    ear_crop = ear_crop * (1.0 - ear_sky[:, :, None]) + target_skin[None, None, :] * ear_sky[:, :, None]
    ear_crop = np.clip(ear_crop * np.array([0.92, 0.90, 0.96])[None, None, :], 0.0, 1.0)
    ey, ex = np.mgrid[0:eh, 0:ew]
    ear_alpha = np.clip(1.0 - (((ex - ew * 0.54) / (ew * 0.40)) ** 2 + ((ey - eh * 0.50) / (eh * 0.42)) ** 2), 0.0, 1.0) ** 1.3
    ear_arr = np.array(Image.fromarray((ear_crop * 255).astype(np.uint8)).resize((72, 136), Image.BICUBIC), dtype=np.float32) / 255.0
    ear_a = np.array(Image.fromarray((ear_alpha * 255).astype(np.uint8)).resize((72, 136), Image.BICUBIC), dtype=np.float32) / 255.0
    canvas[436:572, 108:180] = canvas[436:572, 108:180] * (1 - ear_a[:, :, None]) + ear_arr * ear_a[:, :, None]
    canvas[436:572, 844:916] = canvas[436:572, 844:916] * (1 - ear_a[:, ::-1, None]) + ear_arr[:, ::-1, :] * ear_a[:, ::-1, None]

    # Blend real photo face imperceptibly onto canvas, letting curly hair cover crown/temples/sideburns smoothly!
    top_hair_blend = np.clip((292.0 - grid_y) / 42.0, 0.0, 1.0)
    side_keep = np.clip(1.0 - (abs_deg_grid - 40.0) / 18.0, 0.0, 1.0)
    face_vs_hair = final_face_w * ((1.0 - top_hair_blend) + top_hair_blend * side_keep)
    # Also ensure sideburn/ear region blends cleanly over any face edge
    hair_over_side = hair_mask * np.clip((abs_deg_grid - 46.0) / 18.0, 0.0, 1.0)
    final_albedo = canvas * (1.0 - face_vs_hair[:, :, None]) + final_face * face_vs_hair[:, :, None]
    final_albedo = final_albedo * (1.0 - hair_over_side[:, :, None]) + hair_tiled * hair_over_side[:, :, None]
    final_albedo = np.clip(final_albedo, 0.0, 1.0)

    Image.fromarray((final_albedo * 255).astype(np.uint8)).save(f"{OUT_TEX_DIR}/hero_head_albedo.png")

    # Roughness map (soft 0.40 on eyes, 0.48 skin, 0.86 curly hair)
    rough = np.full((SIZE, SIZE), 0.48, dtype=np.float32)
    rough = rough * (1.0 - hair_mask) + 0.86 * hair_mask
    eye_r_px = uv_to_px(*head_xyz_to_uv(0.036, 0.090, 1.684), SIZE)
    eye_l_px = uv_to_px(*head_xyz_to_uv(-0.036, 0.090, 1.684), SIZE)
    mr_mask_img = Image.new("L", (SIZE, SIZE), 0)
    for ex, ey in [eye_r_px, eye_l_px]:
        ImageDraw.Draw(mr_mask_img).ellipse((ex - 26, ey - 14, ex + 26, ey + 14), fill=255)
    eye_gloss = np.array(mr_mask_img.filter(ImageFilter.GaussianBlur(radius=5)), dtype=np.float32) / 255.0
    rough = rough * (1.0 - eye_gloss) + 0.40 * eye_gloss

    lip_px = uv_to_px(*head_xyz_to_uv(0.0, 0.098, 1.610), SIZE)
    lip_img = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(lip_img).ellipse((lip_px[0] - 46, lip_px[1] - 18, lip_px[0] + 46, lip_px[1] + 22), fill=255)
    lip_w = np.array(lip_img.filter(ImageFilter.GaussianBlur(radius=8)), dtype=np.float32) / 255.0
    rough = rough * (1.0 - lip_w) + 0.34 * lip_w

    dark_hair_face = np.clip((0.18 - lum) / 0.10, 0.0, 1.0) * face_mask * (1.0 - eye_gloss)
    rough = rough * (1.0 - dark_hair_face) + 0.84 * dark_hair_face

    mr_arr = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    mr_arr[:, :, 0] = 255
    mr_arr[:, :, 1] = np.clip(rough * 255, 0, 255).astype(np.uint8)
    mr_arr[:, :, 2] = 0
    Image.fromarray(mr_arr).save(f"{OUT_TEX_DIR}/hero_head_mr.png")
    print("Saved polished hero_head_albedo.png & hero_head_mr.png")


def build_hero_suit_textures():
    SIZE = 512
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    u = xx / 8.0
    v = yy / 8.0
    weave = 0.5 + 0.5 * np.sin(u * math.pi) * np.sin(v * math.pi)
    diag = 0.5 + 0.5 * np.cos((u + v) * math.pi * 0.5)
    rng = np.random.default_rng(101)
    grain = gaussian_filter(rng.normal(0.0, 0.03, (SIZE, SIZE)), sigma=1.2, mode="wrap")

    val = 0.085 + 0.040 * weave + 0.018 * diag + grain
    suit = np.stack([val * 0.94, val * 0.97, val * 1.06], axis=-1)
    suit = np.clip(suit, 0.04, 0.22)
    Image.fromarray((suit * 255).astype(np.uint8)).save(f"{OUT_TEX_DIR}/hero_suit_albedo.png")

    rough = np.clip(0.68 - 0.16 * weave + grain * 0.5, 0.35, 0.85)
    mr = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    mr[:, :, 0] = 255
    mr[:, :, 1] = np.clip(rough * 255, 0, 255).astype(np.uint8)
    mr[:, :, 2] = 0
    Image.fromarray(mr).save(f"{OUT_TEX_DIR}/hero_suit_mr.png")
    print("Saved hero_suit_albedo.png & hero_suit_mr.png")


def build_hero_scarf_texture():
    SIZE = 1024
    rng = np.random.default_rng(77)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    linen = 0.5 + 0.5 * (np.sin(xx * 0.85) * 0.5 + np.sin(yy * 0.90) * 0.5)
    slub = gaussian_filter(rng.normal(0.0, 0.025, (SIZE, SIZE)), sigma=(1.0, 5.0), mode="wrap")

    img = Image.new("RGB", (SIZE, SIZE), (236, 228, 210))
    draw = ImageDraw.Draw(img)

    draw.rectangle((0, 0, SIZE, 512), fill=(238, 230, 212))
    for band_y, h in [(32, 8), (48, 4), (440, 8), (460, 4), (210, 6), (296, 6)]:
        draw.rectangle((0, band_y, SIZE, band_y + h), fill=(195, 140, 50))

    for center_y in (132, 372):
        draw.rectangle((0, center_y - 52, SIZE, center_y - 44), fill=(28, 118, 56))
        draw.rectangle((0, center_y - 42, SIZE, center_y - 36), fill=(224, 170, 38))
        draw.rectangle((0, center_y + 36, SIZE, center_y + 42), fill=(224, 170, 38))
        draw.rectangle((0, center_y + 44, SIZE, center_y + 52), fill=(186, 32, 40))
        step = 48
        for x0 in range(0, SIZE + step, step):
            cx = x0 + step // 2
            draw.polygon([(cx, center_y - 32), (cx + 20, center_y), (cx, center_y + 32), (cx - 20, center_y)], fill=(214, 152, 34))
            inner_col = (182, 30, 38) if (x0 // step) % 2 == 0 else (24, 115, 55)
            draw.polygon([(cx, center_y - 20), (cx + 12, center_y), (cx, center_y + 20), (cx - 12, center_y)], fill=inner_col)
            draw.polygon([(cx, center_y - 9), (cx + 5, center_y), (cx, center_y + 9), (cx - 5, center_y)], fill=(242, 234, 218))
            draw.rectangle((x0 - 2, center_y - 24, x0 + 2, center_y + 24), fill=(62, 42, 28))

    draw.rectangle((0, 512, SIZE, 682), fill=(20, 126, 56))
    draw.rectangle((0, 682, SIZE, 852), fill=(242, 194, 24))
    draw.rectangle((0, 852, SIZE, 1004), fill=(198, 28, 38))
    draw.rectangle((0, 994, SIZE, 1002), fill=(235, 185, 45))
    draw.rectangle((0, 1002, SIZE, 1024), fill=(238, 228, 208))
    for x0 in range(0, SIZE, 24):
        draw.polygon([(x0 + 12, 1005), (x0 + 20, 1013), (x0 + 12, 1021), (x0 + 4, 1013)], fill=(180, 32, 38))

    arr = np.array(img.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=np.float32) / 255.0
    weave_mod = 0.94 + 0.08 * linen + slub
    arr = np.clip(arr * weave_mod[:, :, None], 0.0, 1.0)
    Image.fromarray((arr * 255).astype(np.uint8)).save(f"{OUT_TEX_DIR}/hero_scarf_albedo.png")
    print("Saved hero_scarf_albedo.png")


def build_enemy_textures():
    SIZE = 512
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    weave = 0.5 + 0.5 * np.sin(xx / 4.0 * math.pi) * np.sin(yy / 4.0 * math.pi)
    rng = np.random.default_rng(202)
    grain = gaussian_filter(rng.normal(0.0, 0.02, (SIZE, SIZE)), sigma=1.0, mode="wrap")

    base_val = 0.14 + 0.03 * weave + grain
    albedo = np.stack([base_val * 0.92, base_val * 0.97, base_val * 1.10], axis=-1)
    img = Image.fromarray((np.clip(albedo, 0.05, 0.30) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for y in range(64, SIZE, 128):
        d.line([(0, y), (SIZE, y)], fill=(22, 25, 32), width=3)
        d.line([(0, y + 3), (SIZE, y + 3)], fill=(65, 72, 86), width=1)
    for x in range(64, SIZE, 128):
        d.line([(x, 0), (x, SIZE)], fill=(22, 25, 32), width=2)
    img.save(f"{OUT_TEX_DIR}/enemy_armor_albedo.png")

    rough = np.clip(0.46 - 0.10 * weave + grain * 0.4, 0.25, 0.72)
    mr = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    mr[:, :, 0] = 255
    mr[:, :, 1] = np.clip(rough * 255, 0, 255).astype(np.uint8)
    mr[:, :, 2] = 60
    Image.fromarray(mr).save(f"{OUT_TEX_DIR}/enemy_armor_mr.png")
    print("Saved enemy_armor_albedo.png & enemy_armor_mr.png")


def build_pedestrian_textures():
    SIZE = 512
    rng = np.random.default_rng(303)
    base = np.full((SIZE, SIZE, 3), np.array([0.42, 0.24, 0.15], dtype=np.float32))
    grain = gaussian_filter(rng.normal(0.0, 0.015, (SIZE, SIZE)), sigma=1.2, mode="wrap")
    base = np.clip(base + grain[:, :, None] * 0.5, 0.0, 1.0)
    head_img = Image.fromarray((base * 255).astype(np.uint8))

    u_grid = np.linspace(0.0, 1.0, SIZE, dtype=np.float32)[None, :]
    y_grid = np.arange(SIZE, dtype=np.float32)[:, None]
    d_back = np.abs(u_grid - 0.5) * 2.0
    t1 = np.clip((d_back - 0.30) / 0.24, 0.0, 1.0)
    t2 = np.clip((d_back - 0.54) / 0.46, 0.0, 1.0)
    hair_bottom = np.where(d_back < 0.30, 138.0, np.where(d_back < 0.54, 138.0 + t1 * 72.0, 210.0 + t2 * 115.0))
    hair_mask = np.clip((hair_bottom - y_grid) / 10.0, 0.0, 1.0)
    hair_col = generate_organic_curly_hair(SIZE, seed=88) * 0.85
    head_arr = np.array(head_img, dtype=np.float32) / 255.0
    head_arr = head_arr * (1.0 - hair_mask[:, :, None]) + hair_col * hair_mask[:, :, None]
    head_img = Image.fromarray((np.clip(head_arr, 0, 1) * 255).astype(np.uint8))
    hd = ImageDraw.Draw(head_img)

    nx_c, ny_c = uv_to_px(*head_xyz_to_uv(0.0, 0.105, 1.664), SIZE)
    hd.ellipse((nx_c - 7, ny_c - 22, nx_c + 7, ny_c + 18), fill=(122, 74, 48))
    for sx in (+0.044, -0.044):
        cx, cy = uv_to_px(*head_xyz_to_uv(sx, 0.080, 1.652), SIZE)
        hd.ellipse((cx - 16, cy - 12, cx + 16, cy + 12), fill=(116, 68, 44))
    jx, jy = uv_to_px(*head_xyz_to_uv(0.0, 0.086, 1.560), SIZE)
    hd.ellipse((jx - 56, jy - 4, jx + 56, jy + 26), fill=(76, 42, 26))
    for ex_u in (0.145, 0.855):
        epx = int(ex_u * SIZE)
        epy = int((1.0 - 0.50) * SIZE)
        hd.ellipse((epx - 10, epy - 20, epx + 10, epy + 20), fill=(96, 54, 34))
        hd.ellipse((epx - 5, epy - 12, epx + 5, epy + 12), fill=(72, 38, 22))

    for sx in (+0.028, -0.028):
        ex, ey = uv_to_px(*head_xyz_to_uv(sx, 0.090, 1.682), SIZE)
        hd.ellipse((ex - 20, ey - 12, ex + 20, ey + 12), fill=(84, 44, 28))
        hd.ellipse((ex - 14, ey - 7, ex + 14, ey + 7), fill=(232, 224, 214))
        hd.ellipse((ex - 7, ey - 7, ex + 7, ey + 7), fill=(42, 22, 14))
        hd.ellipse((ex - 3, ey - 3, ex + 3, ey + 3), fill=(12, 8, 6))
        hd.ellipse((ex - 4, ey - 4, ex - 1, ey - 1), fill=(255, 250, 240))
        hd.arc((ex - 15, ey - 8, ex + 15, ey + 8), start=185, end=355, fill=(18, 12, 10), width=3)
        bx, by = uv_to_px(*head_xyz_to_uv(sx, 0.092, 1.701), SIZE)
        hd.rounded_rectangle((bx - 20, by - 4, bx + 20, by + 4), radius=2, fill=(22, 14, 10))

    nx, ny = uv_to_px(*head_xyz_to_uv(0.0, 0.120, 1.646), SIZE)
    hd.ellipse((nx - 11, ny - 6, nx + 11, ny + 6), fill=(128, 76, 50))
    hd.ellipse((nx - 11, ny + 2, nx - 4, ny + 8), fill=(58, 28, 18))
    hd.ellipse((nx + 4, ny + 2, nx + 11, ny + 8), fill=(58, 28, 18))

    mx, my = uv_to_px(*head_xyz_to_uv(0.0, 0.097, 1.607), SIZE)
    hd.ellipse((mx - 22, my - 7, mx + 22, my + 1), fill=(84, 42, 32))
    hd.ellipse((mx - 20, my, mx + 20, my + 9), fill=(122, 68, 52))
    hd.line([(mx - 22, my), (mx + 22, my)], fill=(42, 20, 14), width=2)

    head_img = head_img.filter(ImageFilter.GaussianBlur(radius=0.6))
    head_img.save(f"{OUT_TEX_DIR}/pedestrian_head_albedo.png")

    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    herring = 0.5 + 0.5 * np.sin((xx + np.where((xx // 8) % 2 == 0, yy, -yy)) * 0.7)
    t_grain = gaussian_filter(rng.normal(0.0, 0.025, (SIZE, SIZE)), sigma=1.0, mode="wrap")
    coat_col = np.array([0.58, 0.44, 0.30], dtype=np.float32)[None, None, :]
    coat = np.clip(coat_col * (0.90 + 0.16 * herring[:, :, None] + t_grain[:, :, None]), 0.0, 1.0)
    Image.fromarray((coat * 255).astype(np.uint8)).save(f"{OUT_TEX_DIR}/pedestrian_coat_albedo.png")
    print("Saved pedestrian textures")


def main():
    os.makedirs(OUT_TEX_DIR, exist_ok=True)
    build_hero_head_textures()
    build_hero_suit_textures()
    build_hero_scarf_texture()
    build_enemy_textures()
    build_pedestrian_textures()
    print("ALL CHARACTER TEXTURES GENERATED!")


if __name__ == "__main__":
    main()
