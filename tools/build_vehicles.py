#!/usr/bin/env python3
"""Builds ny_taxi.glb, ny_police_car.glb, and helicopter.glb for SANA PEARL: CORRIDOR PURSUIT."""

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
    bm_assign_quad_uvs,
    export_glb,
)


def _add_car_wheel(bm, uv, cx, cy, cz, radius=0.33, width=0.23, segs=16, mat_idx=0):
    """
    Build a 16-sided car wheel centered at (cx, cy, cz), axis along X.
    Bottom of tire rests cleanly at Z = cz - radius = 0.0.
    Maps outer & inner wheel caps cleanly to Bottom-Left wheel quadrant (u: 0..0.5, v: 0..0.5).
    """
    sx = 1.0 if cx >= 0 else -1.0
    x0 = cx - sx * width * 0.50
    x1 = cx - sx * width * 0.36
    x2 = cx + sx * width * 0.36
    x3 = cx + sx * width * 0.50

    rings = []
    for x_pos, r_fac in [(x0, 0.86), (x1, 1.0), (x2, 1.0), (x3, 0.86)]:
        ring = []
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            ring.append(bm.verts.new((x_pos, cy + radius * r_fac * math.cos(a), cz + radius * r_fac * math.sin(a))))
        rings.append(ring)

    # Tread & sidewall strips mapped to dark tire edge of wheel quadrant
    for r_i in range(3):
        for i in range(segs):
            ni = (i + 1) % segs
            if sx > 0:
                f = bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i]))
            else:
                f = bm.faces.new((rings[r_i + 1][i], rings[r_i + 1][ni], rings[r_i][ni], rings[r_i][i]))
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv].uv = (0.04, 0.04)

    # Inner & Outer circular wheel caps UV-mapped onto Bottom-Left rim/tire quadrant
    for ring, is_outer in [(rings[0], False), (rings[3], True)]:
        if (sx > 0 and is_outer) or (sx < 0 and not is_outer):
            f = bm.faces.new(ring)
        else:
            f = bm.faces.new(list(reversed(ring)))
        f.material_index = mat_idx
        for lp in f.loops:
            dy = (lp.vert.co.y - cy) / radius
            dz = (lp.vert.co.z - cz) / radius
            lp[uv].uv = (0.25 + dy * 0.215, 0.25 + dz * 0.215)


def _build_sedan_common(bm, uv, length=4.34, width=1.80, is_police=False):
    """
    Build sleek sculpted NY sedan body (Taxi or Police Cruiser).
    Tires touch Z=0.0, facing +Y (Godot -Z), centered at X=0, Y=0.
    Material slots:
      0 = Body Atlas (512x512)
      1 = Car Glass (dark glossy tinted)
      2 = Glow Atlas (256x256 emissive)
    """
    hl = length * 0.5
    hw = width * 0.5

    UV_MAIN = (0.06, 0.56, 0.44, 0.94)
    UV_DARK_PANEL = (0.54, 0.46, 0.96, 0.53)
    UV_GRILLE = (0.52, 0.28, 0.98, 0.51)
    UV_TRIM = (0.54, 0.04, 0.96, 0.22)

    uv_hood_trunk = UV_DARK_PANEL if is_police else UV_MAIN
    uv_roof = UV_MAIN

    # 1. Sculpted Lower Chassis / Hood / Trunk (Z = 0.23 .. 0.89m)
    z_sill = 0.23
    stations = [
        (-hl,         0.28, 0.72, hw * 0.86, hw * 0.84),  # Rear bumper face
        (-hl + 0.16,  0.24, 0.84, hw * 0.96, hw * 0.93),  # Trunk lip
        (-1.02,       z_sill, 0.88, hw * 0.97, hw * 0.99),  # Rear window base / C-pillar
        (-0.02,       z_sill, 0.89, hw * 0.97, hw * 1.00),  # B-pillar mid
        (0.86,        z_sill, 0.88, hw * 0.97, hw * 0.99),  # Windshield base / A-pillar
        (hl - 0.18,   0.24, 0.76, hw * 0.95, hw * 0.91),  # Front hood nose
        (hl,          0.27, 0.63, hw * 0.85, hw * 0.82),  # Front bumper tip
    ]

    st_verts = []
    for y, zb, zt, xb, xt in stations:
        v_ring = [
            bm.verts.new((-xb, y, zb)),
            bm.verts.new((xb, y, zb)),
            bm.verts.new((xt, y, zt)),
            bm.verts.new((-xt, y, zt)),
        ]
        st_verts.append(v_ring)

    for s_i in range(len(st_verts) - 1):
        r0 = st_verts[s_i]
        r1 = st_verts[s_i + 1]
        is_door = (s_i in (2, 3))
        f_bot = bm.faces.new((r0[1], r0[0], r1[0], r1[1]))
        f_bot.material_index = 0
        bm_assign_quad_uvs(f_bot, uv, *UV_TRIM)

        f_top = bm.faces.new((r0[3], r0[2], r1[2], r1[3]))
        f_top.material_index = 0
        if s_i in (0, 1, 4, 5):
            bm_assign_quad_uvs(f_top, uv, *uv_hood_trunk)
        else:
            bm_assign_quad_uvs(f_top, uv, *UV_MAIN)

        # Right side (+X): looking from +X, viewer left is -Y (r0), viewer right is +Y (r1)
        f_r = bm.faces.new((r0[1], r1[1], r1[2], r0[2]))
        f_r.material_index = 0
        if is_door:
            if s_i == 2:  # Rear door (-1.02 to -0.02) = LEFT half of door graphic (u: 0.51..0.75)
                f_r.loops[0][uv].uv = (0.51, 0.57)
                f_r.loops[1][uv].uv = (0.75, 0.57)
                f_r.loops[2][uv].uv = (0.75, 0.98)
                f_r.loops[3][uv].uv = (0.51, 0.98)
            else:  # Front door (-0.02 to +0.86) = RIGHT half of door graphic (u: 0.75..0.99)
                f_r.loops[0][uv].uv = (0.75, 0.57)
                f_r.loops[1][uv].uv = (0.99, 0.57)
                f_r.loops[2][uv].uv = (0.99, 0.98)
                f_r.loops[3][uv].uv = (0.75, 0.98)
        else:
            bm_assign_quad_uvs(f_r, uv, *uv_hood_trunk)

        # Left side (-X): looking from -X, viewer left is +Y (r1), viewer right is -Y (r0)
        f_l = bm.faces.new((r1[0], r0[0], r0[3], r1[3]))
        f_l.material_index = 0
        if is_door:
            if s_i == 2:  # Rear door (-1.02 to -0.02) = RIGHT half of door graphic (u: 0.75..0.99)
                f_l.loops[0][uv].uv = (0.75, 0.57)
                f_l.loops[1][uv].uv = (0.99, 0.57)
                f_l.loops[2][uv].uv = (0.99, 0.98)
                f_l.loops[3][uv].uv = (0.75, 0.98)
            else:  # Front door (-0.02 to +0.86) = LEFT half of door graphic (u: 0.51..0.75)
                f_l.loops[0][uv].uv = (0.51, 0.57)
                f_l.loops[1][uv].uv = (0.75, 0.57)
                f_l.loops[2][uv].uv = (0.75, 0.98)
                f_l.loops[3][uv].uv = (0.51, 0.98)
        else:
            bm_assign_quad_uvs(f_l, uv, *uv_hood_trunk)

    f_rear = bm.faces.new((st_verts[0][0], st_verts[0][1], st_verts[0][2], st_verts[0][3]))
    f_rear.material_index = 0
    bm_assign_quad_uvs(f_rear, uv, *UV_TRIM)

    f_front = bm.faces.new((st_verts[-1][1], st_verts[-1][0], st_verts[-1][3], st_verts[-1][2]))
    f_front.material_index = 0
    bm_assign_quad_uvs(f_front, uv, *UV_GRILLE)

    # 2. Front & Rear Bumpers + Sculpted Fender Flare Arches + Side Trim + Exhaust
    bm_add_box(bm, uv, 0.0, hl - 0.03, 0.34, width * 0.94, 0.16, 0.18, mat_idx=0, uv_rect=UV_TRIM, bevel=0.02)
    bm_add_box(bm, uv, 0.0, -hl + 0.03, 0.35, width * 0.94, 0.16, 0.20, mat_idx=0, uv_rect=UV_TRIM, bevel=0.02)
    # Recessed lower grille intake & exhaust pipes
    bm_add_box(bm, uv, 0.0, hl + 0.01, 0.49, width * 0.50, 0.05, 0.16, mat_idx=0, uv_rect=UV_GRILLE)
    bm_add_prism(bm, uv, (-0.52, -hl + 0.04, 0.23), (-0.52, -hl - 0.04, 0.23), 0.038, 0.035, segs=6, mat_idx=0, uv_rect=UV_TRIM)
    bm_add_prism(bm, uv, (0.52, -hl + 0.04, 0.23), (0.52, -hl - 0.04, 0.23), 0.038, 0.035, segs=6, mat_idx=0, uv_rect=UV_TRIM)

    # Subtle flared wheel arch brows framing all 4 wheel wells (gives great car silhouette!)
    y_axle = 1.32
    for sx in (-1.0, 1.0):
        for wy in (-y_axle, y_axle):
            # 3-segment arch hood above wheel
            for k in range(3):
                a0 = math.radians(155 - k * 45)
                a1 = math.radians(110 - k * 45)
                p0 = (sx * (hw - 0.02), wy + 0.39 * math.cos(a0), 0.34 + 0.38 * math.sin(a0))
                p1 = (sx * (hw - 0.02), wy + 0.39 * math.cos(a1), 0.34 + 0.38 * math.sin(a1))
                bm_add_prism(bm, uv, p0, p1, 0.045, 0.045, segs=4, mat_idx=0, uv_rect=UV_TRIM, cap_ends=True)

    # 3. Sculpted Cabin Greenhouse (Z = 0.87 .. 1.40m) + Crisp A/B/C Pillars
    z_g_bot = 0.87
    z_g_top = 1.40
    cab_bot = [
        bm.verts.new((-hw * 0.94, -1.06, z_g_bot)),
        bm.verts.new((hw * 0.94, -1.06, z_g_bot)),
        bm.verts.new((hw * 0.94, 0.86, z_g_bot)),
        bm.verts.new((-hw * 0.94, 0.86, z_g_bot)),
    ]
    cab_top = [
        bm.verts.new((-hw * 0.74, -0.64, z_g_top)),
        bm.verts.new((hw * 0.74, -0.64, z_g_top)),
        bm.verts.new((hw * 0.74, 0.36, z_g_top)),
        bm.verts.new((-hw * 0.74, 0.36, z_g_top)),
    ]
    f_roof = bm.faces.new((cab_top[0], cab_top[1], cab_top[2], cab_top[3]))
    f_roof.material_index = 0
    bm_assign_quad_uvs(f_roof, uv, *uv_roof)

    f_cbot = bm.faces.new((cab_bot[3], cab_bot[2], cab_bot[1], cab_bot[0]))
    f_cbot.material_index = 0
    bm_assign_quad_uvs(f_cbot, uv, *UV_TRIM)

    for f_verts in [
        (cab_bot[2], cab_bot[3], cab_top[3], cab_top[2]),
        (cab_bot[0], cab_bot[1], cab_top[1], cab_top[0]),
        (cab_bot[1], cab_bot[2], cab_top[2], cab_top[1]),
        (cab_bot[3], cab_bot[0], cab_top[0], cab_top[3]),
    ]:
        fg = bm.faces.new(f_verts)
        fg.material_index = 1

    # A, B, C Pillars + Roof Side Rails + Compact Wing Mirrors (total width ~1.88m)
    uv_pillar = uv_hood_trunk if is_police else UV_MAIN
    for sx in (-1.0, 1.0):
        # A-pillar
        bm_add_prism(
            bm, uv,
            (sx * hw * 0.93, 0.85, z_g_bot),
            (sx * hw * 0.74, 0.36, z_g_top),
            0.042, 0.036, segs=4, mat_idx=0, uv_rect=uv_pillar,
        )
        # B-pillar
        bm_add_prism(
            bm, uv,
            (sx * hw * 0.93, -0.08, z_g_bot),
            (sx * hw * 0.74, -0.08, z_g_top),
            0.052, 0.044, segs=4, mat_idx=0, uv_rect=UV_TRIM,
        )
        # C-pillar
        bm_add_prism(
            bm, uv,
            (sx * hw * 0.93, -1.04, z_g_bot),
            (sx * hw * 0.74, -0.63, z_g_top),
            0.055, 0.042, segs=4, mat_idx=0, uv_rect=uv_pillar,
        )
        # Side mirrors tucked neatly at +-0.93m (total width = 1.86m)
        bm_add_box(bm, uv, sx * (hw + 0.01), 0.72, 0.92, 0.08, 0.08, 0.07, mat_idx=0, uv_rect=UV_TRIM)

    # 4. 4 Wheels touching Z=0.0 cleanly (radius = 0.33m, center Z = 0.33m)
    x_wheel = hw - 0.12
    for wx in (-x_wheel, x_wheel):
        for wy in (-y_axle, y_axle):
            _add_car_wheel(bm, uv, wx, wy, 0.33, radius=0.33, width=0.23, segs=16, mat_idx=0)

    # 5. Headlights (+Y) & Taillights (-Y) mapped to Glow Atlas (mat_idx=2)
    for sx in (-1.0, 1.0):
        bm_add_box(
            bm, uv, sx * (hw * 0.66), hl - 0.05, 0.54, 0.28, 0.09, 0.11,
            mat_idx=2, uv_rect=(0.06, 0.06, 0.44, 0.44)
        )
        bm_add_box(
            bm, uv, sx * (hw * 0.68), -hl + 0.05, 0.62, 0.30, 0.09, 0.12,
            mat_idx=2, uv_rect=(0.56, 0.06, 0.94, 0.44)
        )


def build_ny_taxi(out_path: str, tex_paths: dict):
    """
    Classic New York yellow taxi cab (~4.4m long x 1.85m wide x 1.55m tall).
    Centered X=0, Z=0, tires touching Y=0, facing -Z (Blender +Y).
    """
    reset_scene()

    mat_body = make_material(
        "TaxiBody",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.22,
        roughness=0.32,
        tex_path=tex_paths["taxi_atlas"],
    )
    mat_glass = make_material(
        "TaxiGlass",
        base_color=(0.06, 0.09, 0.13, 1.0),
        metallic=0.25,
        roughness=0.08,
    )
    mat_glow = make_material(
        "TaxiGlow",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.25,
        tex_path=tex_paths["taxi_glow"],
        emissive_tex_path=tex_paths["taxi_glow"],
        emissive_strength=2.4,
    )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    _build_sedan_common(bm, uv, length=4.34, width=1.80, is_police=False)

    # Illuminated Roof Taxi Medallion Sign (Z = 1.40 .. 1.55m)
    bm_add_box(bm, uv, 0.0, -0.05, 1.415, 0.56, 0.22, 0.03, mat_idx=0, uv_rect=(0.54, 0.04, 0.96, 0.22))
    med_v = [
        bm.verts.new((-0.26, -0.14, 1.43)),
        bm.verts.new((0.26, -0.14, 1.43)),
        bm.verts.new((0.26, 0.06, 1.43)),
        bm.verts.new((-0.26, 0.06, 1.43)),
        bm.verts.new((-0.22, -0.09, 1.55)),
        bm.verts.new((0.22, -0.09, 1.55)),
        bm.verts.new((0.22, 0.01, 1.55)),
        bm.verts.new((-0.22, 0.01, 1.55)),
    ]
    f_med_front = bm.faces.new((med_v[3], med_v[2], med_v[6], med_v[7]))
    f_med_front.material_index = 2
    for lp, uv_pt in zip(f_med_front.loops, [(0.98, 0.52), (0.02, 0.52), (0.02, 0.98), (0.98, 0.98)]):
        lp[uv].uv = uv_pt

    f_med_back = bm.faces.new((med_v[1], med_v[0], med_v[4], med_v[5]))
    f_med_back.material_index = 2
    for lp, uv_pt in zip(f_med_back.loops, [(0.98, 0.52), (0.02, 0.52), (0.02, 0.98), (0.98, 0.98)]):
        lp[uv].uv = uv_pt

    for f_verts in [
        (med_v[2], med_v[1], med_v[5], med_v[6]),
        (med_v[0], med_v[3], med_v[7], med_v[4]),
        (med_v[7], med_v[6], med_v[5], med_v[4]),
        (med_v[0], med_v[1], med_v[2], med_v[3]),
    ]:
        fm = bm.faces.new(f_verts)
        fm.material_index = 2
        bm_assign_quad_uvs(fm, uv, 0.04, 0.54, 0.12, 0.62)

    obj = create_mesh_object("NYTaxi", bm, [mat_body, mat_glass, mat_glow], smooth=True, auto_smooth_deg=36.0)
    export_glb(out_path, apply_modifiers=True)
    return obj


def build_ny_police_car(out_path: str, tex_paths: dict):
    """
    NYPD-inspired Patrol Cruiser (~4.5m long, facing -Z, tires touching Y=0).
    """
    reset_scene()

    mat_body = make_material(
        "PoliceBody",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.25,
        roughness=0.28,
        tex_path=tex_paths["police_atlas"],
    )
    mat_glass = make_material(
        "PoliceGlass",
        base_color=(0.05, 0.08, 0.12, 1.0),
        metallic=0.25,
        roughness=0.08,
    )
    mat_glow = make_material(
        "PoliceGlow",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.22,
        tex_path=tex_paths["police_glow"],
        emissive_tex_path=tex_paths["police_glow"],
        emissive_strength=2.8,
    )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    _build_sedan_common(bm, uv, length=4.38, width=1.82, is_police=True)

    # Heavy-duty front Police Push Bumper (ram bar extending to Y = +2.27 -> total ~4.50m)
    UV_TRIM = (0.54, 0.04, 0.96, 0.22)
    bm_add_box(bm, uv, -0.34, 2.20, 0.48, 0.07, 0.14, 0.44, mat_idx=0, uv_rect=UV_TRIM)
    bm_add_box(bm, uv, 0.34, 2.20, 0.48, 0.07, 0.14, 0.44, mat_idx=0, uv_rect=UV_TRIM)
    bm_add_box(bm, uv, 0.0, 2.24, 0.58, 0.78, 0.07, 0.07, mat_idx=0, uv_rect=UV_TRIM)
    bm_add_box(bm, uv, 0.0, 2.24, 0.36, 0.78, 0.07, 0.07, mat_idx=0, uv_rect=UV_TRIM)

    # Glowing Red-Blue Roof Lightbar (Z = 1.40 .. 1.56m)
    bm_add_box(bm, uv, 0.0, -0.05, 1.425, 1.18, 0.20, 0.05, mat_idx=0, uv_rect=UV_TRIM)
    bm_add_box(bm, uv, -0.36, -0.05, 1.50, 0.44, 0.22, 0.11, mat_idx=2, uv_rect=(0.08, 0.58, 0.42, 0.92), bevel=0.015)
    bm_add_box(bm, uv, 0.0, -0.05, 1.50, 0.26, 0.22, 0.11, mat_idx=2, uv_rect=(0.08, 0.08, 0.42, 0.42))
    bm_add_box(bm, uv, 0.36, -0.05, 1.50, 0.44, 0.22, 0.11, mat_idx=2, uv_rect=(0.58, 0.58, 0.92, 0.92), bevel=0.015)

    obj = create_mesh_object("NYPoliceCar", bm, [mat_body, mat_glass, mat_glow], smooth=True, auto_smooth_deg=36.0)
    export_glb(out_path, apply_modifiers=True)
    return obj


def build_helicopter(out_path: str, tex_paths: dict):
    """
    Sleek dark metallic pursuit helicopter (~10m long, facing -Z / Blender +Y, skids at Y=0 / Blender Z=0).
    Separate named child nodes:
      - MainRotor (centered at mast hub, spins around Godot local Y = Blender local Z)
      - TailRotor (centered at tail hub, spins around Godot local X = Blender local X)
    """
    reset_scene()

    mat_hull = make_material(
        "HeliHull",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.68,
        roughness=0.34,
        tex_path=tex_paths["heli_atlas"],
    )
    mat_glass = make_material(
        "HeliGlass",
        base_color=(0.04, 0.08, 0.13, 1.0),
        metallic=0.30,
        roughness=0.07,
    )
    mat_metal = make_material(
        "HeliDarkMetal",
        base_color=(0.11, 0.12, 0.14, 1.0),
        metallic=0.82,
        roughness=0.36,
    )
    mat_light = make_material(
        "HeliSearchlight",
        base_color=(1.0, 0.96, 0.85, 1.0),
        metallic=0.0,
        roughness=0.15,
        emissive_color=(1.0, 0.92, 0.72, 1.0),
        emissive_strength=3.0,
    )

    root = bpy.data.objects.new("Helicopter", None)
    bpy.context.scene.collection.objects.link(root)

    # =========================================================
    # 1. FUSELAGE, TAIL BOOM, SKIDS & ENGINE COWLING
    # =========================================================
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    # 12-sided sleek aerodynamic cabin loft (Rear Y=-1.65 .. Nose Y=+4.10)
    cabin_prof = [
        (-1.65, 1.56, 0.56, 0.56),
        (-1.10, 1.44, 0.88, 0.84),
        (-0.20, 1.38, 0.96, 0.88),
        (0.95,  1.34, 0.95, 0.86),
        (1.95,  1.24, 0.88, 0.76),
        (2.90,  1.08, 0.72, 0.58),
        (3.65,  0.96, 0.44, 0.36),
        (4.10,  0.90, 0.15, 0.15),
    ]
    segs = 12
    cab_rings = []
    for cy, cz, rx, rz in cabin_prof:
        ring = []
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            ring.append((rx * math.cos(a), cy, cz + rz * math.sin(a)))
        cab_rings.append(ring)

    cab_faces = bm_add_loft(bm, uv, cab_rings, mat_idx=0, uv_rect=(0.05, 0.40, 0.95, 0.95))
    # IMPORTANT: Compute outward normals before checking face normal orientation for glass!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in cab_faces:
        f.normal_update()
        c = f.calc_center_median()
        n = f.normal
        # Front wrap-around cockpit windshields (+Y & upward +Z)
        if 1.00 <= c.y <= 3.30 and n.z > 0.22 and n.y > 0.10:
            f.material_index = 1
        # Lower chin observation windows
        elif 2.30 <= c.y <= 3.45 and n.z < -0.15 and n.y > 0.15 and abs(c.x) < 0.55:
            f.material_index = 1
        # Side pilot & sliding cabin door windows
        elif -0.95 <= c.y <= 2.40 and abs(n.x) > 0.68 and c.z > 1.24:
            f.material_index = 1

    # Crisp Cockpit Center Mullion & Side Cabin Door Window Frames (matches poster chopper!)
    # Front center windshield pillar from nose cowl up to roof header
    bm_add_prism(bm, uv, (0.0, 3.18, 1.32), (0.0, 1.22, 2.08), 0.042, 0.038, segs=4, mat_idx=2)
    for sx in (-1.0, 1.0):
        # Diagonal A-pillar framing front windshield & side pilot door
        bm_add_prism(bm, uv, (sx * 0.72, 2.45, 1.25), (sx * 0.56, 1.25, 2.04), 0.035, 0.032, segs=4, mat_idx=2)
        # Vertical B-pillar separating pilot door from rear sliding cabin window
        bm_add_prism(bm, uv, (sx * 0.94, 0.62, 1.18), (sx * 0.78, 0.62, 2.02), 0.036, 0.034, segs=4, mat_idx=2)
        # Aft cabin window frame pillar
        bm_add_prism(bm, uv, (sx * 0.92, -0.58, 1.20), (sx * 0.74, -0.58, 2.00), 0.036, 0.034, segs=4, mat_idx=2)

    # Crisp tactical gold/slate accent stripe pods along lower fuselage flanks
    for sx in (-1.0, 1.0):
        bm_add_box(bm, uv, sx * 0.92, 0.20, 0.88, 0.12, 2.30, 0.14, mat_idx=0, uv_rect=(0.05, 0.26, 0.95, 0.36))
        # Cabin step-bar along side skids
        bm_add_prism(bm, uv, (sx * 0.98, -0.35, 0.56), (sx * 0.98, 0.95, 0.56), 0.032, 0.032, segs=6, mat_idx=2)

    # Top Twin-Turbine Engine Nacelle & Exhausts (Z = 2.04 .. 2.58)
    bm_add_box(bm, uv, 0.0, -0.35, 2.28, 1.08, 2.26, 0.50, mat_idx=0, uv_rect=(0.05, 0.45, 0.95, 0.95), bevel=0.10)
    # Recessed dark intake grille front + dual cylindrical exhausts rear
    bm_add_box(bm, uv, 0.0, 0.78, 2.32, 0.88, 0.08, 0.34, mat_idx=0, uv_rect=(0.54, 0.04, 0.96, 0.22))
    for sx in (-0.30, 0.30):
        bm_add_prism(bm, uv, (sx, 0.74, 2.34), (sx, 0.96, 2.32), 0.16, 0.14, segs=10, mat_idx=2)
        bm_add_prism(bm, uv, (sx, -1.42, 2.34), (sx * 1.15, -1.92, 2.37), 0.15, 0.13, segs=10, mat_idx=2)

    # Rotor Mast Shaft rising to MainRotor hub at (0, 0.15, 2.88)
    bm_add_prism(bm, uv, (0.0, 0.15, 2.45), (0.0, 0.15, 2.88), 0.15, 0.11, segs=10, mat_idx=2)

    # Tapered 8-sided Tail Boom (Y = -1.55 .. -5.50)
    boom_rings = []
    for by, bz, br in [(-1.55, 1.62, 0.46), (-3.50, 1.72, 0.29), (-5.45, 1.82, 0.17)]:
        ring = []
        for i in range(8):
            a = (2.0 * math.pi * i) / 8
            ring.append((br * math.cos(a), by, bz + br * math.sin(a)))
        boom_rings.append(ring)
    bm_add_loft(bm, uv, boom_rings, mat_idx=0, uv_rect=(0.05, 0.45, 0.95, 0.95))

    # Horizontal Stabilizer Winglets + vertical endplate fins at Y = -4.25m
    for sx in (-1.0, 1.0):
        bm_add_box(bm, uv, sx * 0.64, -4.25, 1.76, 1.06, 0.50, 0.06, mat_idx=0, uv_rect=(0.05, 0.45, 0.95, 0.95))
        bm_add_box(bm, uv, sx * 1.16, -4.28, 1.80, 0.05, 0.48, 0.34, mat_idx=0, uv_rect=(0.05, 0.45, 0.95, 0.95))

    # Swept Vertical Dorsal Tail Fin (Y = -4.75 .. -5.90, Z = 1.82 .. 3.04m)
    fin_v = [
        bm.verts.new((-0.07, -4.75, 1.82)),
        bm.verts.new((0.07, -4.75, 1.82)),
        bm.verts.new((0.07, -5.55, 1.82)),
        bm.verts.new((-0.07, -5.55, 1.82)),
        bm.verts.new((-0.05, -5.25, 3.04)),
        bm.verts.new((0.05, -5.25, 3.04)),
        bm.verts.new((0.05, -5.90, 2.98)),
        bm.verts.new((-0.05, -5.90, 2.98)),
    ]
    for fv in [
        (fin_v[0], fin_v[1], fin_v[5], fin_v[4]),
        (fin_v[1], fin_v[2], fin_v[6], fin_v[5]),
        (fin_v[2], fin_v[3], fin_v[7], fin_v[6]),
        (fin_v[3], fin_v[0], fin_v[4], fin_v[7]),
        (fin_v[4], fin_v[5], fin_v[6], fin_v[7]),
    ]:
        ff = bm.faces.new(fv)
        ff.material_index = 0
        bm_assign_quad_uvs(ff, uv, 0.1, 0.5, 0.9, 0.9)

    # Ventral tail skid guard + antenna spine
    bm_add_prism(bm, uv, (0.0, -5.15, 1.72), (0.0, -5.58, 1.18), 0.06, 0.03, segs=6, mat_idx=2)
    bm_add_prism(bm, uv, (0.0, -2.50, 2.00), (0.0, -3.50, 2.15), 0.025, 0.015, segs=4, mat_idx=2)

    # Twin Skid Landing Gear touching Z = 0.000m cleanly!
    # For an 8-sided prism rotated 22.5 deg (or vertical vertex aligned), min z is r*cos(pi/8) or r.
    # Let's use 8-sided prism with flat bottom at exact Z = 0.0 -> center Z = skid_r * cos(pi/8)
    skid_r = 0.048
    skid_cz = skid_r * math.cos(math.pi / 8.0)  # flat bottom exact at Z = 0.0!
    for sx in (-1.04, 1.04):
        bm_add_prism(bm, uv, (sx, -1.45, skid_cz), (sx, 2.25, skid_cz), skid_r, skid_r, segs=8, mat_idx=2, twist=math.pi / 8.0)
        bm_add_prism(bm, uv, (sx, 2.23, skid_cz), (sx, 2.66, 0.34), skid_r, skid_r * 0.85, segs=8, mat_idx=2, twist=math.pi / 8.0)
        bm_add_prism(bm, uv, (sx, 1.25, skid_cz), (sx * 0.72, 1.15, 0.76), 0.042, 0.042, segs=8, mat_idx=2)
        bm_add_prism(bm, uv, (sx, -0.55, skid_cz), (sx * 0.72, -0.45, 0.76), 0.042, 0.042, segs=8, mat_idx=2)

    # Chin FLIR / Tactical Searchlight pod under nose
    bm_add_prism(bm, uv, (0.0, 3.25, 0.62), (0.0, 3.55, 0.54), 0.14, 0.12, segs=8, mat_idx=2)
    bm_add_prism(bm, uv, (0.0, 3.55, 0.54), (0.0, 3.63, 0.52), 0.10, 0.09, segs=8, mat_idx=3)

    fuselage_obj = create_mesh_object("Fuselage", bm, [mat_hull, mat_glass, mat_metal, mat_light], smooth=True, auto_smooth_deg=42.0)
    fuselage_obj.parent = root

    # =========================================================
    # 2. CHILD NODE: MainRotor (Hub at Blender (0, 0.15, 2.88))
    # =========================================================
    bm_mr = bmesh.new()
    uv_mr = bm_mr.loops.layers.uv.verify()
    bm_add_prism(bm_mr, uv_mr, (0, 0, -0.10), (0, 0, 0.15), 0.25, 0.18, segs=12, mat_idx=1)
    bm_add_prism(bm_mr, uv_mr, (0, 0, 0.15), (0, 0, 0.22), 0.16, 0.06, segs=12, mat_idx=1)

    for b_i in range(4):
        ang = (math.pi * 0.5) * b_i + math.pi * 0.25
        ca, sa = math.cos(ang), math.sin(ang)
        rx_dir = Vector((ca, sa, 0.0))
        perp = Vector((-sa, ca, 0.0))
        bm_add_prism(bm_mr, uv_mr, rx_dir * 0.16, rx_dir * 0.52, 0.055, 0.045, segs=6, mat_idx=1)
        pts = [(0.50, 0.14, 0.022), (3.55, 0.13, 0.018), (4.15, 0.11, 0.014)]
        b_rings = []
        for r_dist, half_c, half_t in pts:
            c_pt = rx_dir * r_dist
            b_rings.append([
                c_pt - perp * half_c - Vector((0, 0, half_t)),
                c_pt + perp * half_c - Vector((0, 0, half_t)),
                c_pt + perp * half_c + Vector((0, 0, half_t)),
                c_pt - perp * half_c + Vector((0, 0, half_t)),
            ])
        b_verts = [[bm_mr.verts.new(p) for p in r] for r in b_rings]
        for s_idx, u_rng in [(0, (0.04, 0.34)), (1, (0.38, 0.48))]:
            r0, r1 = b_verts[s_idx], b_verts[s_idx + 1]
            for j in range(4):
                nj = (j + 1) % 4
                f = bm_mr.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
                f.material_index = 0
                f.loops[0][uv_mr].uv = (u_rng[0], 0.04)
                f.loops[1][uv_mr].uv = (u_rng[0], 0.20)
                f.loops[2][uv_mr].uv = (u_rng[1], 0.20)
                f.loops[3][uv_mr].uv = (u_rng[1], 0.04)
        ft = bm_mr.faces.new(b_verts[-1])
        ft.material_index = 0
        for lp in ft.loops:
            lp[uv_mr].uv = (0.44, 0.12)
        fb = bm_mr.faces.new(list(reversed(b_verts[0])))
        fb.material_index = 0
        for lp in fb.loops:
            lp[uv_mr].uv = (0.12, 0.12)

    main_rotor = create_mesh_object("MainRotor", bm_mr, [mat_hull, mat_metal], smooth=True, auto_smooth_deg=38.0)
    main_rotor.parent = root
    main_rotor.location = (0.0, 0.15, 2.88)
    main_rotor.rotation_euler = (0.0, 0.0, 0.0)

    # =========================================================
    # 3. CHILD NODE: TailRotor (Hub at Blender (-0.22, -5.42, 2.66))
    # =========================================================
    bm_tr = bmesh.new()
    uv_tr = bm_tr.loops.layers.uv.verify()
    bm_add_prism(bm_tr, uv_tr, (0.18, 0, 0), (-0.08, 0, 0), 0.07, 0.055, segs=8, mat_idx=1)
    for sign in (-1.0, 1.0):
        b_rings = []
        for r_dist, half_c, half_t in [(0.06, 0.055, 0.015), (0.58, 0.065, 0.014), (0.78, 0.055, 0.010)]:
            cz = sign * r_dist
            b_rings.append([
                Vector((-half_t, -half_c, cz)),
                Vector((half_t, -half_c, cz)),
                Vector((half_t, half_c, cz)),
                Vector((-half_t, half_c, cz)),
            ])
        b_verts = [[bm_tr.verts.new(p) for p in r] for r in b_rings]
        for s_idx, u_rng in [(0, (0.04, 0.34)), (1, (0.38, 0.48))]:
            r0, r1 = b_verts[s_idx], b_verts[s_idx + 1]
            for j in range(4):
                nj = (j + 1) % 4
                f = bm_tr.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
                f.material_index = 0
                f.loops[0][uv_tr].uv = (u_rng[0], 0.04)
                f.loops[1][uv_tr].uv = (u_rng[0], 0.20)
                f.loops[2][uv_tr].uv = (u_rng[1], 0.20)
                f.loops[3][uv_tr].uv = (u_rng[1], 0.04)
        ft = bm_tr.faces.new(b_verts[-1])
        ft.material_index = 0
        for lp in ft.loops:
            lp[uv_tr].uv = (0.44, 0.12)

    tail_rotor = create_mesh_object("TailRotor", bm_tr, [mat_hull, mat_metal], smooth=True, auto_smooth_deg=38.0)
    tail_rotor.parent = root
    tail_rotor.location = (-0.22, -5.42, 2.66)
    tail_rotor.rotation_euler = (0.0, 0.0, 0.0)

    export_glb(out_path, apply_modifiers=False)
    return root


if __name__ == "__main__":
    from world_textures import generate_all_textures
    from world_blender_utils import inspect_glb
    tex_dir = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch/tex_tmp"
    out_dir = "/home/antigravity/sana_pearl_corridor_pursuit/assets/models/world"
    tex = generate_all_textures(tex_dir)

    build_ny_taxi(os.path.join(out_dir, "ny_taxi.glb"), tex)
    build_ny_police_car(os.path.join(out_dir, "ny_police_car.glb"), tex)
    build_helicopter(os.path.join(out_dir, "helicopter.glb"), tex)

    print("TAXI:", inspect_glb(os.path.join(out_dir, "ny_taxi.glb")))
    print("POLICE:", inspect_glb(os.path.join(out_dir, "ny_police_car.glb")))
    print("HELI:", inspect_glb(os.path.join(out_dir, "helicopter.glb")))
