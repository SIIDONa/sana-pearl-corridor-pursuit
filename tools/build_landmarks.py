#!/usr/bin/env python3
"""Builds statue_of_liberty.glb and brooklyn_bridge.glb for SANA PEARL: CORRIDOR PURSUIT."""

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
    export_glb,
)


def build_statue_of_liberty(out_path: str, tex_paths: dict):
    """
    Iconic verdigris copper-green Statue of Liberty (~46m tall total) on tiered granite stone pedestal.
    Base at Godot Y=0 (Blender Z=0), facing Godot -Z (Blender +Y).
    """
    reset_scene()

    mat_stone = make_material(
        "PedestalStone",
        base_color=(0.72, 0.67, 0.60, 1.0),
        metallic=0.0,
        roughness=0.86,
        tex_path=tex_paths["stone_granite"],
    )
    mat_copper = make_material(
        "CopperPatina",
        base_color=(0.35, 0.72, 0.62, 1.0),
        metallic=0.14,
        roughness=0.55,
        tex_path=tex_paths["statue_patina"],
    )
    mat_flame = make_material(
        "TorchFlame",
        base_color=(1.0, 0.45, 0.06, 1.0),
        metallic=0.0,
        roughness=0.25,
        emissive_color=(1.0, 0.36, 0.03, 1.0),
        emissive_strength=2.6,
    )
    mat_dark_stone = make_material(
        "PedestalNiche",
        base_color=(0.16, 0.15, 0.15, 1.0),
        metallic=0.0,
        roughness=0.92,
    )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    # =========================================================
    # 1. TIERED GRANITE STONE PEDESTAL (Blender Z = 0.0 .. 17.5m)
    # =========================================================
    # Tier 1: Fort Wood chamfered star-base plinth (Z = 0.0 .. 3.4m)
    star_segs = 16
    r_outer = 7.4
    r_inner = 5.9
    bot_ring = []
    top_ring = []
    for i in range(star_segs):
        a = (2.0 * math.pi * i) / star_segs + math.pi / star_segs
        rr = r_outer if i % 2 == 0 else r_inner
        bot_ring.append((rr * math.cos(a), rr * math.sin(a), 0.0))
        top_ring.append(((rr - 0.35) * math.cos(a), (rr - 0.35) * math.sin(a), 3.4))
    bm_add_loft(bm, uv, [bot_ring, top_ring], mat_idx=0, uv_rect=(0, 0, 2, 1))

    # Tier 2: Battered lower masonry block (Z = 3.4 .. 9.2m)
    sq_rings = []
    for z, hw in [(3.4, 5.2), (8.6, 4.55), (8.7, 4.85), (9.2, 4.85), (9.3, 4.45)]:
        sq_rings.append([(-hw, -hw, z), (hw, -hw, z), (hw, hw, z), (-hw, hw, z)])
    bm_add_loft(bm, uv, sq_rings, mat_idx=0, uv_rect=(0, 0, 2, 1.5), cap_bottom=False, cap_top=True)

    # Tier 3: Colonnade / pilaster gallery (Z = 9.3 .. 14.8m)
    bm_add_box(bm, uv, 0, 0, 12.05, 8.5, 8.5, 5.5, mat_idx=0, uv_rect=(0, 0, 2, 1.5))
    # Corner pilasters + 3 recessed dark arch niches per face
    for sx in (-1, 1):
        for sy in (-1, 1):
            bm_add_box(bm, uv, sx * 4.05, sy * 4.05, 12.05, 1.05, 1.05, 5.5, mat_idx=0, uv_rect=(0, 0, 0.5, 1.5))
    for side_rot in range(4):
        ang = side_rot * (math.pi * 0.5)
        ca, sa = math.cos(ang), math.sin(ang)
        for off in (-2.0, 0.0, 2.0):
            nx = ca * 4.28 - sa * off
            ny = sa * 4.28 + ca * off
            wx = 0.25 if abs(ca) > 0.5 else 1.15
            wy = 1.15 if abs(ca) > 0.5 else 0.25
            bm_add_box(bm, uv, nx, ny, 12.1, wx, wy, 3.3, mat_idx=3)
        for p_off in (-1.0, 1.0):
            px = ca * 4.32 - sa * p_off
            py = sa * 4.32 + ca * p_off
            wx = 0.45 if abs(ca) > 0.5 else 0.55
            wy = 0.55 if abs(ca) > 0.5 else 0.45
            bm_add_box(bm, uv, px, py, 12.05, wx, wy, 5.3, mat_idx=0, uv_rect=(0, 0, 0.3, 1.2))

    # Overhanging balcony cornice + top statue sub-pedestal (Z = 14.8 .. 17.5m)
    bm_add_box(bm, uv, 0, 0, 15.25, 9.8, 9.8, 0.9, mat_idx=0, uv_rect=(0, 0, 2, 0.4))
    bm_add_box(bm, uv, 0, 0, 16.55, 6.4, 6.4, 1.7, mat_idx=0, uv_rect=(0, 0, 1.5, 0.6))
    bm_add_box(bm, uv, 0, 0, 17.42, 6.9, 6.9, 0.22, mat_idx=0, uv_rect=(0, 0, 1.5, 0.2))

    # =========================================================
    # 2. STATUE BODY & DRAPED ROBE (Blender Z = 17.5 .. 33.6m)
    # =========================================================
    # Sculpted 18-sided draped robe with alternating folds + subtle contrapposto lean
    robe_segs = 18
    # (z, rx, ry, x_shift, y_shift, fold_amp)
    robe_profile = [
        (17.50, 2.35, 2.05, 0.00, 0.00, 0.14),
        (19.60, 2.15, 1.85, 0.05, 0.05, 0.16),
        (22.20, 1.92, 1.68, 0.10, 0.08, 0.15),
        (25.00, 1.72, 1.50, 0.12, 0.08, 0.13),
        (27.60, 1.52, 1.32, 0.08, 0.05, 0.11),  # hips
        (29.80, 1.28, 1.12, 0.02, 0.04, 0.09),  # waist
        (31.80, 1.52, 1.24, 0.00, 0.06, 0.07),  # bust/chest
        (33.20, 1.58, 1.18, 0.00, 0.04, 0.05),  # shoulders
        (33.80, 0.72, 0.68, 0.00, 0.02, 0.02),  # collar/neck base
    ]
    robe_rings = []
    for z, rx, ry, xs, ys, amp in robe_profile:
        ring = []
        for i in range(robe_segs):
            a = (2.0 * math.pi * i) / robe_segs
            fold = amp if (i % 2 == 0) else -amp * 0.6
            # Slightly flatten back, accentuate front folds
            r_x = rx + fold * 0.85
            r_y = ry + fold
            ring.append((xs + r_x * math.cos(a), ys + r_y * math.sin(a), z))
        robe_rings.append(ring)
    bm_add_loft(bm, uv, robe_rings, mat_idx=1, uv_rect=(0, 0, 2, 2))

    # Diagonal toga/mantle sash wrap from left shoulder (-X) across chest to right hip (+X)
    sash_rings = []
    sash_pts = [
        (1.15, 0.20, 26.8, 0.72),
        (0.65, 0.45, 28.6, 0.65),
        (0.05, 0.58, 30.4, 0.62),
        (-0.55, 0.52, 32.0, 0.60),
        (-1.12, 0.24, 33.1, 0.54),
    ]
    for sx, sy, sz, sr in sash_pts:
        ring = []
        for i in range(8):
            a = (2.0 * math.pi * i) / 8
            ring.append((sx + sr * 0.95 * math.cos(a), sy + sr * 0.85 * math.sin(a), sz + sr * 0.22 * math.sin(a)))
        sash_rings.append(ring)
    bm_add_loft(bm, uv, sash_rings, mat_idx=1, uv_rect=(0.1, 0.1, 0.9, 0.9))

    # =========================================================
    # 3. HEAD, HAIR & 7-RAY CROWN (Z = 33.7 .. 38.4m)
    # =========================================================
    # Neck
    bm_add_prism(bm, uv, (0.0, 0.02, 33.6), (0.0, 0.04, 34.6), 0.56, 0.48, segs=8, mat_idx=1)

    # Sculpted Head (10-sided oval)
    head_segs = 10
    head_profile = [
        (34.45, 0.46, 0.52, 0.08),
        (35.00, 0.72, 0.84, 0.14),
        (35.65, 0.78, 0.92, 0.14),
        (36.35, 0.74, 0.86, 0.10),
        (36.85, 0.48, 0.56, 0.04),
    ]
    head_rings = []
    for z, rx, ry, y_off in head_profile:
        ring = []
        for i in range(head_segs):
            a = (2.0 * math.pi * i) / head_segs
            # Nose/brow protrusion facing +Y (a ≈ pi/2)
            brow_push = 0.14 if (abs(a - math.pi * 0.5) < 0.35 and 35.1 <= z <= 36.1) else 0.0
            ring.append((rx * math.cos(a), y_off + (ry + brow_push) * math.sin(a), z))
        head_rings.append(ring)
    bm_add_loft(bm, uv, head_rings, mat_idx=1, uv_rect=(0, 0, 1, 1))

    # Back hair bun
    bm_add_prism(bm, uv, (0.0, -0.55, 35.2), (0.0, -1.02, 34.9), 0.52, 0.30, segs=8, mat_idx=1)

    # Crown headband + 7 iconic radiating rays fanning around front (+Y)
    bm_add_prism(bm, uv, (0.0, 0.08, 36.18), (0.0, 0.08, 36.55), 0.84, 0.88, segs=12, mat_idx=1)
    for k in range(7):
        ang = math.radians(-78.0 + k * 26.0)  # centered around +Y (0 deg = +Y in our sin/cos formula below)
        dx = math.sin(ang)
        dy = math.cos(ang)
        base_pt = (dx * 0.78, 0.12 + dy * 0.84, 36.46)
        tip_pt = (dx * 2.15, 0.12 + dy * 2.22, 37.55 + 0.35 * math.cos(ang))
        bm_add_prism(bm, uv, base_pt, tip_pt, 0.13, 0.015, segs=4, mat_idx=1)

    # =========================================================
    # 4. LEFT ARM & TABLET (-X side, facing +Y)
    # =========================================================
    # Shoulder -> elbow -> forearm cradling tablet
    bm_add_prism(bm, uv, (-1.28, 0.05, 32.7), (-1.78, 0.25, 29.6), 0.58, 0.44, segs=8, mat_idx=1)
    bm_add_prism(bm, uv, (-1.75, 0.25, 29.7), (-1.35, 1.02, 30.8), 0.42, 0.30, segs=8, mat_idx=1)
    # Sculpted Tabula Ansata tablet tilted cleanly at left side
    tab_bm = bmesh.new()
    tab_uv = tab_bm.loops.layers.uv.verify()
    bm_add_box(tab_bm, tab_uv, 0, 0, 0, 0.36, 1.45, 2.35, mat_idx=1, bevel=0.04)
    # Raised inner panel face
    bm_add_box(tab_bm, tab_uv, 0.16, 0, 0, 0.10, 1.15, 1.95, mat_idx=1)
    rot_tab = (
        Matrix.Translation((-1.55, 0.88, 31.35))
        @ Matrix.Rotation(math.radians(-22), 4, "Z")
        @ Matrix.Rotation(math.radians(14), 4, "X")
        @ Matrix.Rotation(math.radians(-10), 4, "Y")
    )
    bmesh.ops.transform(tab_bm, matrix=rot_tab, verts=tab_bm.verts)
    # Merge tablet into main bm
    tmp_mesh = bpy.data.meshes.new("_tmp_tab")
    tab_bm.to_mesh(tmp_mesh)
    tab_bm.free()
    bm.from_mesh(tmp_mesh)
    bpy.data.meshes.remove(tmp_mesh)

    # =========================================================
    # 5. RAISED RIGHT ARM & GLOWING TORCH (+X side, Z=32.8..46.0m)
    # =========================================================
    # Shoulder -> upper arm -> forearm -> clenched hand
    bm_add_prism(bm, uv, (1.28, 0.05, 32.8), (1.72, 0.30, 36.6), 0.56, 0.42, segs=8, mat_idx=1)
    bm_add_prism(bm, uv, (1.72, 0.30, 36.5), (1.76, 0.52, 40.4), 0.40, 0.28, segs=8, mat_idx=1)
    bm_add_prism(bm, uv, (1.76, 0.52, 40.2), (1.76, 0.52, 40.85), 0.34, 0.32, segs=8, mat_idx=1)

    # Torch handle, flared cup, observation gallery ring (Z = 40.8 .. 43.1m)
    tx, ty = 1.76, 0.52
    torch_rings = []
    for tz, tr in [(40.8, 0.24), (41.9, 0.30), (42.4, 0.72), (42.7, 0.78), (42.8, 0.55), (43.1, 0.46)]:
        ring = [(tx + tr * math.cos(2 * math.pi * i / 10), ty + tr * math.sin(2 * math.pi * i / 10), tz) for i in range(10)]
        torch_rings.append(ring)
    bm_add_loft(bm, uv, torch_rings, mat_idx=1, uv_rect=(0, 0, 1, 1))

    # Glowing Golden-Orange Torch Flame (Z = 43.0 .. 46.0m)
    flame_rings = []
    flame_segs = 10
    flame_prof = [
        (43.05, 0.36, 0.0, 0.0),
        (43.65, 0.58, 0.04, 0.04),
        (44.35, 0.48, -0.05, 0.06),
        (45.10, 0.30, 0.03, 0.02),
        (45.65, 0.14, 0.02, -0.02),
        (46.00, 0.02, 0.00, 0.00),
    ]
    for fz, fr, ox, oy in flame_prof:
        ring = []
        for i in range(flame_segs):
            a = (2.0 * math.pi * i) / flame_segs
            wave = 1.0 + 0.18 * math.sin(a * 3.0 + fz * 2.0)
            ring.append((tx + ox + fr * wave * math.cos(a), ty + oy + fr * wave * math.sin(a), fz))
        flame_rings.append(ring)
    bm_add_loft(bm, uv, flame_rings, mat_idx=2, uv_rect=(0, 0, 1, 1))

    obj = create_mesh_object("StatueOfLiberty", bm, [mat_stone, mat_copper, mat_flame, mat_dark_stone], smooth=True, auto_smooth_deg=38.0)
    export_glb(out_path, apply_modifiers=True)
    return obj


def build_brooklyn_bridge(out_path: str, tex_paths: dict):
    """
    Dramatic Brooklyn-style suspension bridge segment (~160m long, ~22m wide, ~38m tall stone towers).
    Base at Godot Y=0 (Blender Z=0), length along Godot Z (Blender Y: -80..+80m), width along X (-11..+11m).
    """
    reset_scene()

    mat_stone = make_material(
        "BridgeLimestone",
        base_color=(0.76, 0.66, 0.54, 1.0),
        metallic=0.0,
        roughness=0.84,
        tex_path=tex_paths["bridge_stone"],
    )
    mat_steel = make_material(
        "BridgeSteel",
        base_color=(0.20, 0.24, 0.29, 1.0),
        metallic=0.68,
        roughness=0.46,
    )
    mat_deck = make_material(
        "BridgeAsphalt",
        base_color=(0.35, 0.37, 0.40, 1.0),
        metallic=0.0,
        roughness=0.88,
        tex_path=tex_paths["bridge_deck"],
    )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    # =========================================================
    # 1. TWIN NEO-GOTHIC STONE TOWERS (at Y = -40m and Y = +40m)
    # =========================================================
    def add_tower(ty: float):
        # Underwater/base stepped masonry pier (Z = 0.0 .. 10.4m)
        bm_add_box(bm, uv, 0.0, ty, 1.1, 22.4, 8.6, 2.2, mat_idx=0, uv_rect=(0, 0, 3, 0.5))
        bm_add_box(bm, uv, 0.0, ty, 6.2, 21.4, 7.6, 8.2, mat_idx=0, uv_rect=(0, 0, 3, 1.5))
        bm_add_box(bm, uv, 0.0, ty, 10.4, 22.0, 8.2, 0.6, mat_idx=0, uv_rect=(0, 0, 3, 0.25))

        # 3 Vertical masonry piers (Left outer, Center, Right outer) rising Z = 10.7 .. 29.6m
        pier_specs = [
            (-9.3, 2.8, 6.6),   # left pier: X in [-10.7, -7.9]
            (0.0, 2.4, 6.4),    # center pier: X in [-1.2, +1.2]
            (9.3, 2.8, 6.6),    # right pier: X in [+7.9, +10.7]
        ]
        for px, pw, pd in pier_specs:
            bm_add_box(bm, uv, px, ty, 20.15, pw, pd, 18.9, mat_idx=0, uv_rect=(0, 0, 1.2, 3.0))
            # Stepped front/back buttress ribs on each pier
            bm_add_box(bm, uv, px, ty, 18.5, pw * 0.58, pd + 0.9, 15.6, mat_idx=0, uv_rect=(0, 0, 0.8, 2.5))

        # Two Pointed Gothic Arch Headers spanning portals:
        # Left portal X in [-7.9, -1.2], Right portal X in [+1.2, +7.9]
        for x_left, x_right in [(-7.9, -1.2), (1.2, 7.9)]:
            x_mid = 0.5 * (x_left + x_right)
            half_span = 0.5 * (x_right - x_left)
            z_spring = 23.2
            z_peak = 29.2
            z_spandrel_top = 30.0
            # Build 4 arched segments forming a crisp pointed Gothic arch soffit up to Z = 30.0
            arch_x = [
                x_left,
                x_left + half_span * 0.36,
                x_mid,
                x_right - half_span * 0.36,
                x_right,
            ]
            arch_z = [
                z_spring,
                z_spring + (z_peak - z_spring) * 0.72,
                z_peak,
                z_spring + (z_peak - z_spring) * 0.72,
                z_spring,
            ]
            hy_arch = 3.1
            for s in range(4):
                xa, xb = arch_x[s], arch_x[s + 1]
                za, zb = arch_z[s], arch_z[s + 1]
                verts_f = [
                    bm.verts.new((xa, ty - hy_arch, za)),
                    bm.verts.new((xb, ty - hy_arch, zb)),
                    bm.verts.new((xb, ty - hy_arch, z_spandrel_top)),
                    bm.verts.new((xa, ty - hy_arch, z_spandrel_top)),
                ]
                verts_b = [
                    bm.verts.new((xa, ty + hy_arch, za)),
                    bm.verts.new((xb, ty + hy_arch, zb)),
                    bm.verts.new((xb, ty + hy_arch, z_spandrel_top)),
                    bm.verts.new((xa, ty + hy_arch, z_spandrel_top)),
                ]
                # Front, Back, Soffit, Top
                f1 = bm.faces.new((verts_f[0], verts_f[1], verts_f[2], verts_f[3]))
                f2 = bm.faces.new((verts_b[3], verts_b[2], verts_b[1], verts_b[0]))
                f3 = bm.faces.new((verts_b[0], verts_b[1], verts_f[1], verts_f[0]))
                f4 = bm.faces.new((verts_f[3], verts_f[2], verts_b[2], verts_b[3]))
                for ff in (f1, f2, f3, f4):
                    ff.material_index = 0
                    for lp in ff.loops:
                        co = lp.vert.co
                        lp[uv].uv = (co.x * 0.15, co.z * 0.15)

        # Upper spandrel wall & overhanging Gothic cornice cap (Z = 30.0 .. 38.0m)
        bm_add_box(bm, uv, 0.0, ty, 33.2, 21.4, 6.4, 6.4, mat_idx=0, uv_rect=(0, 0, 3.0, 1.0))
        # Pier pilasters rising cleanly across upper spandrel
        for px in (-9.3, 0.0, 9.3):
            bm_add_box(bm, uv, px, ty, 33.3, 1.7, 7.2, 6.6, mat_idx=0, uv_rect=(0, 0, 0.6, 1.0))
        # Crown cornice ledges at Z = 36.4 .. 38.0m
        bm_add_box(bm, uv, 0.0, ty, 36.75, 22.0, 7.4, 0.75, mat_idx=0, uv_rect=(0, 0, 3.0, 0.25))
        bm_add_box(bm, uv, 0.0, ty, 37.55, 22.4, 7.8, 0.90, mat_idx=0, uv_rect=(0, 0, 3.0, 0.25))

    add_tower(-40.0)
    add_tower(40.0)

    # =========================================================
    # 2. STEEL ROADWAY DECK & SIDE TRUSSES (Y = -80 .. +80m)
    # =========================================================
    # Roadway deck top at Z = 10.9m, under-deck girder Z = 9.6..10.6m
    # Build in 8 bays of 20m so UVs tile cleanly without stretching
    for b_i in range(8):
        yc = -70.0 + b_i * 20.0
        bm_add_box(bm, uv, 0.0, yc, 10.75, 20.8, 20.0, 0.35, mat_idx=2, uv_rect=(0.0, 0.0, 1.0, 2.0))
        bm_add_box(bm, uv, 0.0, yc, 10.10, 20.4, 20.0, 0.95, mat_idx=1)

    # Continuous outer side barrier trusses + center median barrier (Z = 10.9 .. 12.2m)
    for rx in (-10.35, 10.35):
        bm_add_box(bm, uv, rx, 0.0, 12.15, 0.32, 160.0, 0.22, mat_idx=1)
        bm_add_box(bm, uv, rx, 0.0, 11.15, 0.30, 160.0, 0.32, mat_idx=1)
        for py in range(-80, 81, 10):
            bm_add_box(bm, uv, rx, float(py), 11.65, 0.22, 0.22, 0.95, mat_idx=1)
    # Center divider rail
    bm_add_box(bm, uv, 0.0, 0.0, 11.35, 0.36, 160.0, 0.65, mat_idx=1)

    # =========================================================
    # 3. MAIN CATENARY CABLES, VERTICAL SUSPENDERS & DIAGONAL STAYS
    # =========================================================
    def catenary_z(y: float) -> float:
        ay = abs(y)
        if ay <= 40.0:
            t = ay / 40.0
            return 14.2 + (37.55 - 14.2) * (t * t)
        else:
            t = (80.0 - ay) / 40.0
            return 12.2 + (37.55 - 12.2) * (t * t)

    cable_xs = [-9.3, -1.0, 1.0, 9.3]
    y_stations = [-80, -70, -60, -50, -40, -30, -20, -10, 0, 10, 20, 30, 40, 50, 60, 70, 80]

    # 4 Main Catenary Cables (4-sided rotated diamond tubes -> smooth shaded)
    for cx in cable_xs:
        for i in range(len(y_stations) - 1):
            ya = float(y_stations[i])
            yb = float(y_stations[i + 1])
            bm_add_prism(
                bm,
                uv,
                (cx, ya, catenary_z(ya)),
                (cx, yb, catenary_z(yb)),
                r0=0.34,
                r1=0.34,
                segs=4,
                mat_idx=1,
                cap_ends=(i == 0 or i == len(y_stations) - 2),
                twist=math.pi * 0.25,
            )

    # Vertical Suspender Cables (3-sided prisms = 6 tris each!)
    for y in y_stations:
        if abs(y) == 40 or abs(y) == 80:
            continue
        cz = catenary_z(float(y))
        for cx in cable_xs:
            bm_add_prism(
                bm,
                uv,
                (cx, float(y), 11.15),
                (cx, float(y), cz),
                r0=0.07,
                r1=0.07,
                segs=3,
                mat_idx=1,
                cap_ends=False,
            )

    # Iconic Brooklyn Bridge Diagonal Stay Fan Cables radiating from tower saddles
    for ty in (-40.0, 40.0):
        for sx in (-9.6, 9.6):
            top_pt = (sx, ty, 36.2)
            for dy in (-30.0, -20.0, -10.0, 10.0, 20.0, 30.0):
                deck_pt = (sx, ty + dy, 12.15)
                bm_add_prism(
                    bm,
                    uv,
                    top_pt,
                    deck_pt,
                    r0=0.065,
                    r1=0.065,
                    segs=3,
                    mat_idx=1,
                    cap_ends=False,
                )

    obj = create_mesh_object("BrooklynBridge", bm, [mat_stone, mat_steel, mat_deck], smooth=True, auto_smooth_deg=35.0)
    export_glb(out_path, apply_modifiers=True)
    return obj


if __name__ == "__main__":
    from world_textures import generate_all_textures
    tex_dir = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch/tex_tmp"
    out_dir = "/home/antigravity/sana_pearl_corridor_pursuit/assets/models/world"
    tex = generate_all_textures(tex_dir)
    build_statue_of_liberty(os.path.join(out_dir, "statue_of_liberty.glb"), tex)
    build_brooklyn_bridge(os.path.join(out_dir, "brooklyn_bridge.glb"), tex)
    from world_blender_utils import inspect_glb
    print("STATUE:", inspect_glb(os.path.join(out_dir, "statue_of_liberty.glb")))
    print("BRIDGE:", inspect_glb(os.path.join(out_dir, "brooklyn_bridge.glb")))
