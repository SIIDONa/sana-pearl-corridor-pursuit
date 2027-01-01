#!/usr/bin/env python3
"""Builds sana_pearl_pickup.glb and pearl_containment_case.glb for SANA PEARL: CORRIDOR PURSUIT."""

import math
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.append(TOOLS_DIR)

import bmesh
import bpy
from mathutils import Vector, Matrix

from world_blender_utils import (
    reset_scene,
    make_material,
    create_mesh_object,
    bm_add_box,
    bm_add_prism,
    bm_add_loft,
    bm_add_torus,
    bm_assign_quad_uvs,
    export_glb,
)


def build_sana_pearl_pickup(out_path: str):
    """
    Floating glowing golden-white Sana Pearl sphere surrounded by two tilted intersecting
    golden metallic orbital rings (~0.65-0.72m diameter) that can rotate cleanly.
    Child nodes:
      - PearlCore
      - OrbitalRing1
      - OrbitalRing2
    """
    reset_scene()

    mat_pearl = make_material(
        "SanaPearlCore",
        base_color=(1.0, 0.90, 0.62, 1.0),
        metallic=0.08,
        roughness=0.10,
        emissive_color=(1.0, 0.72, 0.22, 1.0),
        emissive_strength=0.85,
    )
    mat_gold = make_material(
        "SanaGoldRing",
        base_color=(0.98, 0.76, 0.22, 1.0),
        metallic=0.92,
        roughness=0.18,
        emissive_color=(0.95, 0.68, 0.16, 1.0),
        emissive_strength=0.35,
    )

    root = bpy.data.objects.new("SanaPearlPickup", None)
    bpy.context.scene.collection.objects.link(root)

    center_z = 0.40  # Hover height so tilted rings clear Y=0 cleanly

    # 1. PearlCore sphere (radius = 0.24m, 18x12 = ~396 tris)
    bm_p = bmesh.new()
    bm_p.loops.layers.uv.verify()
    bmesh.ops.create_uvsphere(bm_p, u_segments=18, v_segments=12, radius=0.24)
    pearl_obj = create_mesh_object("PearlCore", bm_p, [mat_pearl], smooth=True, auto_smooth_deg=60.0)
    pearl_obj.parent = root
    pearl_obj.location = (0.0, 0.0, center_z)

    # 2. OrbitalRing1 (major_r = 0.325m -> 0.65m centerline dia, ~240 tris)
    bm_r1 = bmesh.new()
    uv_r1 = bm_r1.loops.layers.uv.verify()
    bm_add_torus(bm_r1, uv_r1, major_r=0.325, minor_r=0.020, maj_segs=20, min_segs=6, mat_idx=0)
    ring1_obj = create_mesh_object("OrbitalRing1", bm_r1, [mat_gold], smooth=True, auto_smooth_deg=60.0)
    ring1_obj.parent = root
    ring1_obj.location = (0.0, 0.0, center_z)
    ring1_obj.rotation_euler = (math.radians(28.0), math.radians(22.0), 0.0)

    # 3. OrbitalRing2 (major_r = 0.352m -> avoids z-fighting when spinning, ~240 tris)
    bm_r2 = bmesh.new()
    uv_r2 = bm_r2.loops.layers.uv.verify()
    bm_add_torus(bm_r2, uv_r2, major_r=0.352, minor_r=0.018, maj_segs=20, min_segs=6, mat_idx=0)
    ring2_obj = create_mesh_object("OrbitalRing2", bm_r2, [mat_gold], smooth=True, auto_smooth_deg=60.0)
    ring2_obj.parent = root
    ring2_obj.location = (0.0, 0.0, center_z)
    ring2_obj.rotation_euler = (math.radians(-28.0), math.radians(-22.0), 0.0)

    export_glb(out_path, apply_modifiers=False)
    return root


def build_pearl_containment_case(out_path: str, tex_paths: dict):
    """
    High-tech obsidian & gold vault terminal/containment pedestal
    (~1.1m wide x 0.7m deep x 1.25m tall, base at Y=0, facing -Z / Blender +Y).
    """
    reset_scene()

    mat_obsidian = make_material(
        "VaultObsidian",
        base_color=(0.06, 0.07, 0.09, 1.0),
        metallic=0.45,
        roughness=0.28,
    )
    mat_gold = make_material(
        "VaultGold",
        base_color=(0.94, 0.72, 0.22, 1.0),
        metallic=0.92,
        roughness=0.22,
    )
    mat_screen = make_material(
        "VaultHoloScreen",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.18,
        tex_path=tex_paths["vault_screen"],
        emissive_tex_path=tex_paths["vault_screen"],
        emissive_strength=2.2,
    )
    mat_glow_gold = make_material(
        "VaultGoldEmitter",
        base_color=(1.0, 0.82, 0.30, 1.0),
        metallic=0.0,
        roughness=0.20,
        emissive_color=(1.0, 0.78, 0.24, 1.0),
        emissive_strength=2.8,
    )
    mat_field = make_material(
        "VaultContainmentField",
        base_color=(1.0, 0.85, 0.42, 1.0),
        metallic=0.10,
        roughness=0.10,
        emissive_color=(1.0, 0.78, 0.25, 1.0),
        emissive_strength=0.9,
        alpha=0.24,
        backface_culling=False,
    )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    # =========================================================
    # 1. ARMORED OBSIDIAN & GOLD BASE (1.10m x 0.70m, Z = 0.00 .. 0.14m)
    # =========================================================
    bm_add_box(bm, uv, 0.0, 0.0, 0.055, 1.10, 0.70, 0.11, mat_idx=0, bevel=0.02)
    bm_add_box(bm, uv, 0.0, 0.0, 0.125, 0.96, 0.58, 0.04, mat_idx=1)
    # Corner armored gold clamps on base
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_add_box(bm, uv, sx * 0.49, sy * 0.29, 0.075, 0.12, 0.12, 0.14, mat_idx=1, bevel=0.015)

    # =========================================================
    # 2. ARMORED PODIUM COLUMN & COOLING RIBS (Z = 0.14 .. 0.88m)
    # =========================================================
    # Main tapered armored pedestal core
    col_rings = [
        [(-0.40, -0.24, 0.14), (0.40, -0.24, 0.14), (0.40, 0.24, 0.14), (-0.40, 0.24, 0.14)],
        [(-0.34, -0.20, 0.52), (0.34, -0.20, 0.52), (0.34, 0.20, 0.52), (-0.34, 0.20, 0.52)],
        [(-0.38, -0.23, 0.88), (0.38, -0.23, 0.88), (0.38, 0.23, 0.88), (-0.38, 0.23, 0.88)],
    ]
    bm_add_loft(bm, uv, col_rings, mat_idx=0)

    # Side armored gold ribs & cooling vent louvers
    for sx in (-1.0, 1.0):
        bm_add_box(bm, uv, sx * 0.39, 0.0, 0.51, 0.07, 0.34, 0.72, mat_idx=1, bevel=0.012)
        for vz in (0.28, 0.40, 0.52, 0.64):
            bm_add_box(bm, uv, sx * 0.41, 0.0, vz, 0.06, 0.22, 0.035, mat_idx=0)
        # Glowing vertical gold slit recessed cleanly along front bevel shoulder
        bm_add_box(bm, uv, sx * 0.28, 0.215, 0.44, 0.016, 0.022, 0.38, mat_idx=3)

    # Rear armored spine plate
    bm_add_box(bm, uv, 0.0, -0.24, 0.51, 0.44, 0.06, 0.70, mat_idx=1, bevel=0.012)
    bm_add_box(bm, uv, 0.0, -0.26, 0.51, 0.26, 0.04, 0.56, mat_idx=0)

    # =========================================================
    # 3. FRONT HOLOGRAPHIC GOLD DISPLAY CONSOLE (facing +Y / Godot -Z)
    # =========================================================
    # Tilted terminal housing & glowing holographic HUD screen
    scr_bm = bmesh.new()
    scr_uv = scr_bm.loops.layers.uv.verify()
    # Housing bezel centered at local (0,0,0), screen facing +Z before rotation
    bm_add_box(scr_bm, scr_uv, 0.0, 0.0, 0.0, 0.52, 0.34, 0.055, mat_idx=0, bevel=0.012)
    bm_add_box(scr_bm, scr_uv, 0.0, 0.0, 0.018, 0.47, 0.29, 0.025, mat_idx=1)
    # Screen quad on top face (+Z normal -> rotated to face +Y & upward!)
    sv = [
        scr_bm.verts.new((-0.21, -0.125, 0.032)),
        scr_bm.verts.new((0.21, -0.125, 0.032)),
        scr_bm.verts.new((0.21, 0.125, 0.032)),
        scr_bm.verts.new((-0.21, 0.125, 0.032)),
    ]
    sf = scr_bm.faces.new(sv)
    sf.material_index = 2
    # After -52 deg X rotation, sv[0]=(-X,-Y) is top-right, sv[1]=(+X,-Y) is top-left,
    # sv[2]=(+X,+Y) is bottom-left, sv[3]=(-X,+Y) is bottom-right when viewed from +Y!
    for lp, uv_pt in zip(sf.loops, [(1.0, 1.0), (0.0, 1.0), (0.0, 0.0), (1.0, 0.0)]):
        lp[scr_uv].uv = uv_pt

    # Rotate 52 deg around X so +Z face tilts toward +Y (front) & upward
    scr_xf = (
        Matrix.Translation((0.0, 0.23, 0.72))
        @ Matrix.Rotation(math.radians(-52.0), 4, "X")
    )
    bmesh.ops.transform(scr_bm, matrix=scr_xf, verts=scr_bm.verts)
    tmp_s = bpy.data.meshes.new("_tmp_scr")
    scr_bm.to_mesh(tmp_s)
    scr_bm.free()
    bm.from_mesh(tmp_s)
    bpy.data.meshes.remove(tmp_s)

    # =========================================================
    # 4. TOP VAULT PLATFORM & RECESSED PEARL CONTAINMENT CHAMBER (Z = 0.88 .. 1.25m)
    # =========================================================
    # Build upper deck plate with a REAL octagonal recessed chamber cavity (Z_well = 0.83 .. 0.96m)!
    segs = 8
    r_inner = 0.22   # Recessed cavity radius
    r_lip = 0.26     # Inner bevel collar
    r_outer_x = 0.48
    r_outer_y = 0.31

    # Outer rectangular/chamfered deck perimeter (8 verts matching octagon angles)
    outer_pts = []
    inner_top_pts = []
    inner_bot_pts = []
    for i in range(segs):
        a = (2.0 * math.pi * i) / segs + math.pi / segs
        ca, sa = math.cos(a), math.sin(a)
        # Rectangular clamp for outer vault deck profile
        ox = max(-r_outer_x, min(r_outer_x, ca * 0.56))
        oy = max(-r_outer_y, min(r_outer_y, sa * 0.38))
        outer_pts.append((ox, oy))
        inner_top_pts.append((r_lip * ca, r_lip * sa))
        inner_bot_pts.append((r_inner * ca, r_inner * sa))

    v_out_bot = [bm.verts.new((x, y, 0.88)) for x, y in outer_pts]
    v_out_top = [bm.verts.new((x, y, 0.96)) for x, y in outer_pts]
    v_in_top = [bm.verts.new((x, y, 0.96)) for x, y in inner_top_pts]
    v_in_well = [bm.verts.new((x, y, 0.84)) for x, y in inner_bot_pts]

    for i in range(segs):
        ni = (i + 1) % segs
        # Outer deck side wall (obsidian)
        fo = bm.faces.new((v_out_bot[i], v_out_bot[ni], v_out_top[ni], v_out_top[i]))
        fo.material_index = 0
        # Top deck rim connecting outer deck to chamber lip (gold collar!)
        ft = bm.faces.new((v_out_top[i], v_out_top[ni], v_in_top[ni], v_in_top[i]))
        ft.material_index = 1
        # Bottom underside of overhang
        fb = bm.faces.new((v_out_bot[ni], v_out_bot[i], v_in_well[i], v_in_well[ni]))
        fb.material_index = 0
        # Inner recessed chamber wall sloping down to Z=0.84
        fw = bm.faces.new((v_in_top[i], v_in_top[ni], v_in_well[ni], v_in_well[i]))
        fw.material_index = 0

    # Recessed chamber floor (obsidian) + glowing golden emitter cradle ring inside recess
    f_well_floor = bm.faces.new(v_in_well)
    f_well_floor.material_index = 0
    bm_add_prism(bm, uv, (0, 0, 0.84), (0, 0, 0.865), 0.16, 0.14, segs=8, mat_idx=3)
    bm_add_prism(bm, uv, (0, 0, 0.865), (0, 0, 0.875), 0.11, 0.10, segs=8, mat_idx=0)

    # 4 Armored Obsidian & Gold Containment Claws framing the chamber (Z = 0.94 .. 1.25m)
    for k in range(4):
        ang = math.radians(42.0 + k * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        p_base = (ca * 0.28, sa * 0.24, 0.94)
        p_mid = (ca * 0.30, sa * 0.26, 1.12)
        p_tip = (ca * 0.22, sa * 0.20, 1.24)
        bm_add_prism(bm, uv, p_base, p_mid, 0.045, 0.038, segs=4, mat_idx=0, twist=ang)
        bm_add_prism(bm, uv, p_mid, p_tip, 0.036, 0.024, segs=4, mat_idx=1, twist=ang)
        bm_add_prism(bm, uv, p_tip, (ca * 0.19, sa * 0.17, 1.25), 0.022, 0.015, segs=4, mat_idx=3, twist=ang)

    # Top octagonal translucent golden containment field cylinder/dome (Z = 0.92 .. 1.22m)
    field_rings = [
        [(0.21 * math.cos(2 * math.pi * i / 8), 0.21 * math.sin(2 * math.pi * i / 8), 0.92) for i in range(8)],
        [(0.21 * math.cos(2 * math.pi * i / 8), 0.21 * math.sin(2 * math.pi * i / 8), 1.16) for i in range(8)],
        [(0.13 * math.cos(2 * math.pi * i / 8), 0.13 * math.sin(2 * math.pi * i / 8), 1.22) for i in range(8)],
    ]
    bm_add_loft(bm, uv, field_rings, mat_idx=4, cap_bottom=False, cap_top=True)

    obj = create_mesh_object(
        "PearlContainmentCase",
        bm,
        [mat_obsidian, mat_gold, mat_screen, mat_glow_gold, mat_field],
        smooth=True,
        auto_smooth_deg=35.0,
    )
    export_glb(out_path, apply_modifiers=True)
    return obj


if __name__ == "__main__":
    from world_textures import generate_all_textures
    from world_blender_utils import inspect_glb
    tex_dir = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch/tex_tmp"
    out_dir = "/home/antigravity/sana_pearl_corridor_pursuit/assets/models/world"
    tex = generate_all_textures(tex_dir)

    build_sana_pearl_pickup(os.path.join(out_dir, "sana_pearl_pickup.glb"))
    build_pearl_containment_case(os.path.join(out_dir, "pearl_containment_case.glb"), tex)

    print("PEARL:", inspect_glb(os.path.join(out_dir, "sana_pearl_pickup.glb")))
    print("CASE:", inspect_glb(os.path.join(out_dir, "pearl_containment_case.glb")))
