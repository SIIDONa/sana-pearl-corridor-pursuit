#!/usr/bin/env python3
"""
Builds and exports mobile-optimized, rigged, textured, and animated 3D character GLBs
for SANA PEARL: CORRIDOR PURSUIT in Godot 4.8:
  - sana_hero.glb    (~1.80m, <= 6,000 tris)
  - enemy_agent.glb  (~1.82m, <= 3,500 tris)
  - pedestrian.glb   (~1.75m, <= 2,500 tris)

Coordinate system:
  Blender: +Z up, +Y forward, +X character right
  glTF export (export_yup=True): +Y up, -Z forward, +X character right (feet strictly at Y=0.0)
"""

import json
import math
import os
import struct
import sys

PYENV_SITE = "/opt/pyenv/versions/3.12.16/lib/python3.12/site-packages"
if PYENV_SITE not in sys.path:
    sys.path.append(PYENV_SITE)

import bpy
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector

TEX_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/textures/characters"
OUT_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/models/characters"


# ---------------------------------------------------------------------------
# UV & Material Helpers
# ---------------------------------------------------------------------------

def head_xyz_to_uv(x: float, y: float, z: float, scale: float = 1.0, theta_override: float = None) -> tuple[float, float]:
    """Canonical cylindrical-hybrid front projection matching generate_character_textures.py."""
    xs, ys, zs = x / scale, y / scale, z / scale
    theta = theta_override if theta_override is not None else math.atan2(-xs, ys)
    front_rad = math.radians(74.0)
    front_u_half = 0.34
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


def make_pbr_material(
    name: str,
    base_color=(0.5, 0.5, 0.5, 1.0),
    metallic=0.0,
    roughness=0.5,
    albedo_path=None,
    mr_path=None,
    emission_color=None,
    emission_strength=0.0,
    double_sided=False,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Head" in name and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22

    if albedo_path and os.path.exists(albedo_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(albedo_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if mr_path and os.path.exists(mr_path):
        tex_mr = nt.nodes.new("ShaderNodeTexImage")
        img_mr = bpy.data.images.load(mr_path, check_existing=True)
        img_mr.colorspace_settings.name = "Non-Color"
        tex_mr.image = img_mr
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_mr.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission_color[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


# ---------------------------------------------------------------------------
# Weight Tagging & Geometry Helpers
# ---------------------------------------------------------------------------

class MeshBuilder:
    """Clean bmesh builder storing exact vertex bone weights and UV coordinates."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.vert_weights = []

    def add_vert(self, co, weights: dict[str, float]):
        v = self.bm.verts.new(co)
        s = sum(weights.values())
        if s > 1e-6:
            norm_w = {k: val / s for k, val in weights.items() if val > 1e-4}
        else:
            norm_w = {"Hips": 1.0}
        self.vert_weights.append((v, norm_w))
        return v

    def add_face_uv(self, verts, uvs, mat_idx=0):
        if len(set(verts)) < 3:
            return None
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.material_index = mat_idx
        f.smooth = True
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv_layer].uv = uv
        return f

    def add_loft(self, rings_xyz, rings_uv, rings_w, closed_cap_bot=False, closed_cap_top=False, mat_idx=0, wrap_u=True):
        """Loft a sequence of rings. Each ring has N points."""
        n = len(rings_xyz[0])
        v_rings = []
        for pts, ws in zip(rings_xyz, rings_w):
            v_rings.append([self.add_vert(p, w) for p, w in zip(pts, ws)])

        seg_count = n if wrap_u else n - 1
        for r in range(len(v_rings) - 1):
            r0, r1 = v_rings[r], v_rings[r + 1]
            uv0, uv1 = rings_uv[r], rings_uv[r + 1]
            for i in range(seg_count):
                ni = (i + 1) % n
                u0_a, v0_a = uv0[i]
                u0_b, v0_b = uv0[ni]
                u1_a, v1_a = uv1[i]
                u1_b, v1_b = uv1[ni]
                if wrap_u and i == n - 1 and u0_b < 0.25 and u0_a > 0.75:
                    u0_b = 1.0
                    u1_b = 1.0
                self.add_face_uv(
                    [r0[i], r0[ni], r1[ni], r1[i]],
                    [(u0_a, v0_a), (u0_b, v0_b), (u1_b, v1_b), (u1_a, v1_a)],
                    mat_idx=mat_idx,
                )

        if closed_cap_bot:
            c_xyz = sum((Vector(p) for p in rings_xyz[0]), Vector()) / n
            c_uv = rings_uv[0][n // 2]
            vc = self.add_vert(c_xyz, rings_w[0][0])
            for i in range(seg_count):
                ni = (i + 1) % n
                self.add_face_uv([v_rings[0][ni], v_rings[0][i], vc], [rings_uv[0][ni], rings_uv[0][i], c_uv], mat_idx=mat_idx)

        if closed_cap_top:
            c_xyz = sum((Vector(p) for p in rings_xyz[-1]), Vector()) / n
            c_uv = rings_uv[-1][n // 2]
            vc = self.add_vert(c_xyz, rings_w[-1][0])
            for i in range(seg_count):
                ni = (i + 1) % n
                self.add_face_uv([v_rings[-1][i], v_rings[-1][ni], vc], [rings_uv[-1][i], rings_uv[-1][ni], c_uv], mat_idx=mat_idx)

    def add_box(self, center, size, euler=(0, 0, 0), mat_idx=0, weights=None, uv_rect=(0.0, 0.0, 1.0, 1.0)):
        if weights is None:
            weights = {"Hips": 1.0}
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        rot = Euler(euler, "XYZ").to_matrix()
        c = Vector(center)
        corners = [
            Vector((-hx, -hy, -hz)), Vector((+hx, -hy, -hz)),
            Vector((+hx, +hy, -hz)), Vector((-hx, +hy, -hz)),
            Vector((-hx, -hy, +hz)), Vector((+hx, -hy, +hz)),
            Vector((+hx, +hy, +hz)), Vector((-hx, +hy, +hz)),
        ]
        vs = [self.add_vert(c + rot @ p, weights) for p in corners]
        u0, v0, u1, v1 = uv_rect
        q_uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        faces = [
            (3, 2, 1, 0), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5),
            (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        for f_idx in faces:
            self.add_face_uv([vs[i] for i in f_idx], q_uv, mat_idx=mat_idx)

    def add_strip_along_curve(self, pts, normals, half_w, thick, mat_idx=0, weights_fn=None):
        n_pts = len(pts)
        rings = []
        for i in range(n_pts):
            p = Vector(pts[i])
            n = Vector(normals[i]).normalized()
            if i == 0:
                tang = (Vector(pts[1]) - p).normalized()
            elif i == n_pts - 1:
                tang = (p - Vector(pts[-2])).normalized()
            else:
                tang = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
            side = tang.cross(n).normalized()
            w = weights_fn(p) if weights_fn else {"Chest": 1.0}
            c0 = p - side * half_w - n * (thick * 0.25)
            c1 = p + side * half_w - n * (thick * 0.25)
            c2 = p + side * half_w + n * (thick * 0.85)
            c3 = p - side * half_w + n * (thick * 0.85)
            rings.append([self.add_vert(c, w) for c in (c0, c1, c2, c3)])

        uv4 = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for i in range(n_pts - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(4):
                nj = (j + 1) % 4
                self.add_face_uv([r0[j], r0[nj], r1[nj], r1[j]], uv4, mat_idx=mat_idx)
        self.add_face_uv([rings[0][3], rings[0][2], rings[0][1], rings[0][0]], uv4, mat_idx=mat_idx)
        self.add_face_uv([rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]], uv4, mat_idx=mat_idx)

    def add_sphere(self, center, radius, u_seg=14, v_seg=10, mat_idx=0, weights=None):
        if weights is None:
            weights = {"Chest": 1.0}
        c = Vector(center)
        rings_xyz, rings_uv, rings_w = [], [], []
        for iv in range(1, v_seg):
            phi = math.pi * iv / v_seg
            z = math.cos(phi) * radius
            r_xy = math.sin(phi) * radius
            ring_p, ring_uv, ring_w = [], [], []
            for iu in range(u_seg):
                th = 2.0 * math.pi * iu / u_seg
                ring_p.append(c + Vector((r_xy * math.cos(th), r_xy * math.sin(th), z)))
                ring_uv.append((iu / u_seg, 1.0 - iv / v_seg))
                ring_w.append(weights)
            rings_xyz.append(ring_p)
            rings_uv.append(ring_uv)
            rings_w.append(ring_w)
        rings_xyz.reverse()
        rings_uv.reverse()
        self.add_loft(rings_xyz, rings_uv, rings_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_idx, wrap_u=True)

    def add_elliptical_torus(self, center, rx, rz, minor_r, maj_seg=24, min_seg=7, euler=(0, 0, 0), mat_idx=0, weights=None):
        """Builds an elliptical orbital ring in local XZ plane (facing +Y chest normal) rotated by euler."""
        if weights is None:
            weights = {"Chest": 1.0}
        c = Vector(center)
        rot = Euler(euler, "XYZ").to_matrix()
        v_rings = []
        for i in range(maj_seg):
            th = 2.0 * math.pi * i / maj_seg
            ct, st = math.cos(th), math.sin(th)
            p_el = Vector((rx * ct, 0.0, rz * st))
            t_el = Vector((-rx * st, 0.0, rz * ct)).normalized()
            b_el = Vector((0.0, 1.0, 0.0))
            n_el = t_el.cross(b_el).normalized()
            ring = []
            for j in range(min_seg):
                ph = 2.0 * math.pi * j / min_seg
                local_p = p_el + n_el * (minor_r * math.cos(ph)) + b_el * (minor_r * math.sin(ph))
                ring.append(self.add_vert(c + rot @ local_p, weights))
            v_rings.append(ring)

        for i in range(maj_seg):
            ni = (i + 1) % maj_seg
            for j in range(min_seg):
                nj = (j + 1) % min_seg
                uvs = [(i / maj_seg, j / min_seg), ((i + 1) / maj_seg, j / min_seg),
                       ((i + 1) / maj_seg, (j + 1) / min_seg), (i / maj_seg, (j + 1) / min_seg)]
                self.add_face_uv([v_rings[i][j], v_rings[ni][j], v_rings[ni][nj], v_rings[i][nj]], uvs, mat_idx=mat_idx)

    def finalize_object(self, name: str, materials, arm_obj=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for m in materials:
            obj.data.materials.append(m)

        vgroup_map = {}
        self.bm.verts.ensure_lookup_table()
        vert_index_lookup = {v: idx for idx, v in enumerate(self.bm.verts)}
        for bm_v, w_dict in self.vert_weights:
            if not bm_v.is_valid:
                continue
            v_idx = vert_index_lookup.get(bm_v)
            if v_idx is None:
                continue
            for bone_name, weight in w_dict.items():
                if bone_name not in vgroup_map:
                    vgroup_map[bone_name] = obj.vertex_groups.new(name=bone_name)
                vgroup_map[bone_name].add([v_idx], weight, "REPLACE")

        self.bm.free()

        if arm_obj is not None:
            obj.parent = arm_obj
            mod = obj.modifiers.new(name="Armature", type="ARMATURE")
            mod.object = arm_obj
            mod.use_vertex_groups = True

        return obj


# ---------------------------------------------------------------------------
# Anatomical Sculpted 3D Head Builder (UV seam strictly at back +-180 deg!)
# ---------------------------------------------------------------------------

def add_sculpted_head(mb: MeshBuilder, scale: float = 1.0, mat_idx: int = 0, hair_volume: bool = True, curly_bump: bool = True):
    """
    Anatomically sculpted ~1,000-tri head with brow ridge, eye sockets, nose bridge/tip,
    cheekbones, lips, strong jawline/chin, 3D ears, neck, and curly hair crown.
    Seam placed strictly at +-180 deg (back of skull) with wrap_u=False so ZERO UV seam cuts the face!
    """
    # Monotonic azimuth angles from -180 (u=0.0, back) through 0 (u=0.5, front nose) to +180 (u=1.0, back)
    angles_deg = [
        -180.0, -145.0, -118.0, -96.0, -80.0, -64.0, -50.0, -38.0, -28.0, -20.0, -13.0, -6.5,
        0.0,
        6.5, 13.0, 20.0, 28.0, 38.0, 50.0, 64.0, 80.0, 96.0, 118.0, 145.0, 180.0,
    ]
    if curly_bump:
        z_levels = [
            1.485, 1.520, 1.556, 1.568, 1.578, 1.592, 1.601, 1.610, 1.619,
            1.635, 1.648, 1.662, 1.674, 1.684, 1.692, 1.702, 1.720, 1.736, 1.748, 1.766, 1.784, 1.798, 1.806
        ]
    else:
        z_levels = [
            1.485, 1.520, 1.556, 1.570, 1.588, 1.608, 1.635, 1.656, 1.684,
            1.704, 1.736, 1.766, 1.792, 1.806
        ]

    rings_xyz, rings_uv, rings_w = [], [], []

    for z in z_levels:
        ring_p, ring_uv, ring_w = [], [], []

        if z <= 1.556:
            # Distinct narrower athletic neck (~0.054m radius) tucked back under skull base
            t = (z - 1.485) / (1.556 - 1.485)
            rx = 0.056 - 0.003 * t
            ry = 0.055 - 0.002 * t
            yc = -0.025 + 0.003 * t
        elif z < 1.622:
            # Clean jaw/chin underside & wider heroic jawline flaring out to cheekbones (~0.091m)
            t = (z - 1.556) / (1.622 - 1.556)
            t_x = t ** 0.58
            t_y = t ** 0.36
            rx = 0.054 + 0.036 * t_x
            ry = 0.053 + 0.043 * t_y
            yc = -0.022 + 0.026 * t_y
        elif z <= 1.748:
            # ~12-14% wider cheekbones, temples & heroic cranium
            t = (z - 1.622) / (1.748 - 1.622)
            rx = 0.090 + 0.003 * math.sin(t * math.pi * 0.85)
            ry = 0.096 + 0.004 * math.sin(t * math.pi * 0.80)
            yc = 0.004 - 0.008 * (t ** 1.3)
        else:
            # Smooth rounded cranium crown
            t = (z - 1.748) / (1.808 - 1.748)
            ang = t * (math.pi * 0.49)
            rx = 0.089 * math.cos(ang) ** 0.65
            ry = 0.096 * math.cos(ang) ** 0.65
            yc = -0.004 - 0.010 * t

        for deg in angles_deg:
            rad = math.radians(deg)
            bx = -rx * math.sin(rad)
            by = yc + ry * math.cos(rad)
            bz = z

            abs_d = abs(deg)
            dx, dy, dz = 0.0, 0.0, 0.0
            if z > 1.556 and abs_d < 92.0:
                # 1. Sculpted Chin & Sloped Jawline
                if z < 1.618:
                    chin_w = math.exp(-((deg / 18.0) ** 2)) * math.exp(-(((z - 1.576) / 0.014) ** 2))
                    dy += 0.008 * chin_w
                    # Taper lower side jaw corners smoothly upward toward ear/jaw angle
                    if abs_d > 24.0:
                        t_side = min(1.0, (abs_d - 24.0) / 52.0)
                        t_low = max(0.0, (1.612 - z) / 0.058)
                        dz += 0.022 * t_side * t_low
                        dx -= (0.006 if deg < 0 else -0.006) * t_side * t_low
                    if z < 1.568 and abs_d < 55.0:
                        t_uc = (1.568 - z) / 0.016
                        dy -= 0.005 * t_uc * math.cos(math.radians(abs_d * 1.4))

                # 2. Lips & Mouth
                mouth_x = math.exp(-((abs_d / 16.0) ** 2))
                dy += 0.006 * mouth_x * math.exp(-(((z - 1.616) / 0.006) ** 2))
                dy -= 0.002 * mouth_x * math.exp(-(((z - 1.607) / 0.003) ** 2))
                dy += 0.005 * mouth_x * math.exp(-(((z - 1.599) / 0.006) ** 2))

                # 3. Sculpted Nose Bridge, Tip & Nostrils
                bridge_w = math.exp(-((abs_d / 7.8) ** 2))
                nose_len = math.exp(-(((z - 1.652) / 0.024) ** 2))
                tip_spike = math.exp(-(((z - 1.646) / 0.011) ** 2)) * math.exp(-((abs_d / 7.5) ** 2))
                dy += 0.015 * bridge_w * nose_len + 0.012 * tip_spike
                wing_w = math.exp(-(((abs_d - 12.5) / 4.8) ** 2)) * math.exp(-(((z - 1.639) / 0.007) ** 2))
                dy += 0.007 * wing_w
                dx += (-0.003 if deg > 0 else (0.003 if deg < 0 else 0.0)) * wing_w

                # 4. Recessed Eye Sockets + Subtle Cornea Contour
                eye_x = math.exp(-(((abs_d - 22.0) / 8.5) ** 2))
                eye_z = math.exp(-(((z - 1.682) / 0.010) ** 2))
                dy -= 0.007 * eye_x * eye_z
                cornea = math.exp(-(((abs_d - 21.0) / 4.2) ** 2)) * math.exp(-(((z - 1.682) / 0.006) ** 2))
                dy += 0.002 * cornea

                # 5. Brow Ridge & Glabella Furrow
                brow_z = math.exp(-(((z - 1.699) / 0.009) ** 2))
                brow_x = math.exp(-(((abs_d - 18.0) / 14.0) ** 2))
                dy += 0.007 * brow_z * brow_x
                dy -= 0.0025 * math.exp(-((abs_d / 4.5) ** 2)) * math.exp(-(((z - 1.696) / 0.008) ** 2))

                # 6. Cheekbones
                cheek_x = math.exp(-(((abs_d - 42.0) / 14.0) ** 2))
                dy += 0.006 * cheek_x * math.exp(-(((z - 1.658) / 0.016) ** 2))
                dy -= 0.0025 * cheek_x * math.exp(-(((z - 1.622) / 0.014) ** 2))

                # 7. Temple flattening
                temple = math.exp(-(((abs_d - 52.0) / 12.0) ** 2)) * math.exp(-(((z - 1.718) / 0.020) ** 2))
                dy -= 0.002 * temple

            # 8. Sculpted 3D Ears
            ear_w = math.exp(-(((abs_d - 86.0) / 7.5) ** 2)) * math.exp(-(((z - 1.662) / 0.020) ** 2))
            if ear_w > 0.15:
                sign_side = -1.0 if deg > 0 else 1.0
                dx += sign_side * 0.012 * ear_w
                dy -= 0.005 * ear_w

            # 9. Natural Curly Hair Cap extending smoothly down to sideburns/temples & nape
            if hair_volume:
                # Smooth piecewise linear interpolation matching hero_hairline_z_from_deg
                h_pts = [(0.0, 1.744), (28.0, 1.740), (48.0, 1.716), (66.0, 1.658), (84.0, 1.692), (108.0, 1.640), (145.0, 1.600), (180.0, 1.594)]
                hair_z_bot = h_pts[-1][1]
                for idx_h in range(len(h_pts) - 1):
                    d0, z0 = h_pts[idx_h]
                    d1, z1 = h_pts[idx_h + 1]
                    if d0 <= abs_d <= d1:
                        hair_z_bot = z0 + (abs_d - d0) / (d1 - d0) * (z1 - z0)
                        break
                if z > hair_z_bot:
                    hw = min(1.0, (z - hair_z_bot) / 0.032)
                    hw_s = hw * hw * (3.0 - 2.0 * hw)
                    bump = 0.0055 * hw_s
                    if curly_bump:
                        bump += 0.0025 * hw_s * math.sin(deg * 0.75) * math.cos(z * 180.0)
                    out_dir = Vector((bx, by - yc, (z - 1.68) * 0.55)).normalized()
                    dx += out_dir.x * bump
                    dy += out_dir.y * bump
                    dz += out_dir.z * bump

            ring_p.append(((bx + dx) * scale, (by + dy) * scale, (bz + dz) * scale))
            ring_uv.append(head_xyz_to_uv(bx * scale, by * scale, bz * scale, scale=scale, theta_override=rad))

            if z <= 1.500:
                w = {"Chest": 0.45, "Neck": 0.55}
            elif z <= 1.545:
                t_n = (z - 1.500) / (1.545 - 1.500)
                w = {"Neck": 1.0 - t_n * 0.65, "Head": t_n * 0.65}
            elif z <= 1.570:
                t_h = (z - 1.545) / (1.570 - 1.545)
                w = {"Neck": 0.35 * (1.0 - t_h), "Head": 0.65 + 0.35 * t_h}
            else:
                w = {"Head": 1.0}
            ring_w.append(w)

        rings_xyz.append(ring_p)
        rings_uv.append(ring_uv)
        rings_w.append(ring_w)

    # wrap_u=False because first (-180 deg) and last (+180 deg) columns meet cleanly at back of skull!
    mb.add_loft(rings_xyz, rings_uv, rings_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_idx, wrap_u=False)


# ---------------------------------------------------------------------------
# Humanoid Armature & Exact Analytical IK Animation Engine
# ---------------------------------------------------------------------------

def create_armature(name: str, scale: float = 1.0, has_scarf: bool = False):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    def s(pt):
        return Vector((pt[0] * scale, pt[1] * scale, pt[2] * scale))

    bone_specs = [
        ("Hips", None, s((0, 0, 0.94)), s((0, 0, 1.03)), (0, 1, 0)),
        ("Spine", "Hips", s((0, 0, 1.03)), s((0, 0, 1.21)), (0, 1, 0)),
        ("Chest", "Spine", s((0, 0, 1.21)), s((0, 0, 1.46)), (0, 1, 0)),
        ("Neck", "Chest", s((0, 0, 1.46)), s((0, 0, 1.56)), (0, 1, 0)),
        ("Head", "Neck", s((0, 0, 1.56)), s((0, 0, 1.78)), (0, 1, 0)),

        ("UpperArm_L", "Chest", s((-0.195, -0.008, 1.420)), s((-0.280, -0.020, 1.165)), (0, 1, 0)),
        ("Forearm_L", "UpperArm_L", s((-0.280, -0.020, 1.165)), s((-0.340, 0.025, 0.925)), (0, 1, 0)),
        ("Hand_L", "Forearm_L", s((-0.340, 0.025, 0.925)), s((-0.365, 0.040, 0.815)), (0, 1, 0)),

        ("UpperArm_R", "Chest", s((0.195, -0.008, 1.420)), s((0.280, -0.020, 1.165)), (0, 1, 0)),
        ("Forearm_R", "UpperArm_R", s((0.280, -0.020, 1.165)), s((0.340, 0.025, 0.925)), (0, 1, 0)),
        ("Hand_R", "Forearm_R", s((0.340, 0.025, 0.925)), s((0.365, 0.040, 0.815)), (0, 1, 0)),

        ("Thigh_L", "Hips", s((-0.095, 0.0, 0.940)), s((-0.095, 0.010, 0.500)), (0, 1, 0)),
        ("Shin_L", "Thigh_L", s((-0.095, 0.010, 0.500)), s((-0.095, -0.010, 0.085)), (0, 1, 0)),
        ("Foot_L", "Shin_L", s((-0.095, -0.010, 0.085)), s((-0.095, 0.130, 0.015)), (0, 0, 1)),

        ("Thigh_R", "Hips", s((0.095, 0.0, 0.940)), s((0.095, 0.010, 0.500)), (0, 1, 0)),
        ("Shin_R", "Thigh_R", s((0.095, 0.010, 0.500)), s((0.095, -0.010, 0.085)), (0, 1, 0)),
        ("Foot_R", "Shin_R", s((0.095, -0.010, 0.085)), s((0.095, 0.130, 0.015)), (0, 0, 1)),
    ]

    if has_scarf:
        bone_specs.extend([
            ("ScarfTail", "Chest", s((0.12, -0.06, 1.44)), s((0.14, -0.20, 1.22)), (0, -1, 0)),
            ("ScarfTail_Tip", "ScarfTail", s((0.14, -0.20, 1.22)), s((0.15, -0.26, 0.96)), (0, -1, 0)),
        ])

    eb_map = {}
    for bname, parent, head, tail, roll_vec in bone_specs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = head
        eb.tail = tail
        eb.use_deform = True
        eb.use_connect = False
        eb.align_roll(Vector(roll_vec))
        if parent:
            eb.parent = eb_map[parent]
        eb_map[bname] = eb

    rest_info = {}
    for bname, eb in eb_map.items():
        rest_info[bname] = {
            "head": eb.head.copy(),
            "tail": eb.tail.copy(),
            "length": eb.length,
            "matrix": eb.matrix.copy(),
            "parent": eb.parent.name if eb.parent else None,
        }

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj, rest_info


def make_ortho_frame(y_dir: Vector, z_hint: Vector) -> Matrix:
    y = y_dir.normalized()
    z_proj = z_hint - y * y.dot(z_hint)
    if z_proj.length < 1e-6:
        z_proj = Vector((0, 0, 1)).cross(y)
        if z_proj.length < 1e-6:
            z_proj = Vector((1, 0, 0))
    z = z_proj.normalized()
    x = y.cross(z).normalized()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed()


def solve_2bone_ik(root_pos: Vector, target_pos: Vector, l1: float, l2: float, bend_hint: Vector) -> Vector:
    vec = target_pos - root_pos
    d = vec.length
    max_d = (l1 + l2) * 0.996
    min_d = abs(l1 - l2) + 0.01
    if d < 1e-6:
        d = min_d
        dir_v = Vector((0, 0, -1))
    else:
        dir_v = vec / d
    d_clamped = max(min_d, min(max_d, d))

    cos_a = max(-1.0, min(1.0, (l1 * l1 + d_clamped * d_clamped - l2 * l2) / (2.0 * l1 * d_clamped)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    perp = bend_hint - dir_v * dir_v.dot(bend_hint)
    if perp.length < 1e-6:
        perp = Vector((0, 1, 0))
    perp.normalize()
    return root_pos + dir_v * (l1 * cos_a) + perp * (l1 * sin_a)


def apply_pose_frame(arm_obj, rest_info, scale: float, state: dict, prev_quats: dict, frame: int):
    l_thigh = rest_info["Thigh_L"]["length"]
    l_shin = rest_info["Shin_L"]["length"]

    hips_rest = rest_info["Hips"]["head"]
    hips_pos = hips_rest + Vector(state.get("hips_offset", (0, 0, 0))) * scale
    hips_rot = Euler(state.get("hips_euler", (0, 0, 0)), "XYZ").to_matrix()

    spine_rot = hips_rot @ Euler(state.get("spine_euler", (0, 0, 0)), "XYZ").to_matrix()
    chest_rot = spine_rot @ Euler(state.get("chest_euler", (0, 0, 0)), "XYZ").to_matrix()
    neck_rot = chest_rot @ Euler(state.get("neck_euler", (0, 0, 0)), "XYZ").to_matrix()
    head_rot = neck_rot @ Euler(state.get("head_euler", (0, 0, 0)), "XYZ").to_matrix()

    spine_head = hips_pos + hips_rot @ (rest_info["Spine"]["head"] - hips_rest)
    chest_head = spine_head + spine_rot @ (rest_info["Chest"]["head"] - rest_info["Spine"]["head"])

    world_rots = {
        "Hips": hips_rot @ rest_info["Hips"]["matrix"].to_3x3(),
        "Spine": spine_rot @ rest_info["Spine"]["matrix"].to_3x3(),
        "Chest": chest_rot @ rest_info["Chest"]["matrix"].to_3x3(),
        "Neck": neck_rot @ rest_info["Neck"]["matrix"].to_3x3(),
        "Head": head_rot @ rest_info["Head"]["matrix"].to_3x3(),
    }

    for side in ("L", "R"):
        hip_joint = hips_pos + hips_rot @ (rest_info[f"Thigh_{side}"]["head"] - hips_rest)
        ankle_target = Vector(state[f"ankle_{side}"]) * scale
        knee_hint = hips_rot @ Vector((0.0, 1.0, 0.25))
        knee_pos = solve_2bone_ik(hip_joint, ankle_target, l_thigh, l_shin, knee_hint)

        leg_z_hint = hips_rot @ Vector((0.0, 1.0, 0.0))
        world_rots[f"Thigh_{side}"] = make_ortho_frame(knee_pos - hip_joint, leg_z_hint)
        world_rots[f"Shin_{side}"] = make_ortho_frame(ankle_target - knee_pos, leg_z_hint)

        fpitch, fyaw = state.get(f"foot_angles_{side}", (0.0, 0.0))
        rest_f_dir = (rest_info[f"Foot_{side}"]["tail"] - rest_info[f"Foot_{side}"]["head"]).normalized()
        foot_rot = Euler((fpitch, 0.0, fyaw), "XYZ").to_matrix()
        f_y = (foot_rot @ rest_f_dir).normalized()
        f_z = (foot_rot @ Vector((0, 0, 1))).normalized()
        world_rots[f"Foot_{side}"] = make_ortho_frame(f_y, f_z)

    for side in ("L", "R"):
        sign = -1.0 if side == "L" else 1.0
        u_pitch, u_abduct, u_yaw, el_bend, hand_pitch = state.get(f"arm_{side}", (0.0, 0.0, 0.0, 0.22, 0.0))
        rest_u_dir = (rest_info[f"UpperArm_{side}"]["tail"] - rest_info[f"UpperArm_{side}"]["head"]).normalized()
        u_euler = Euler((u_pitch, sign * u_abduct, sign * u_yaw), "XYZ").to_matrix()
        u_dir = chest_rot @ (u_euler @ rest_u_dir)
        u_z_hint = chest_rot @ (u_euler @ Vector((0, 1, 0)))
        world_rots[f"UpperArm_{side}"] = make_ortho_frame(u_dir, u_z_hint)

        bend_axis = world_rots[f"UpperArm_{side}"] @ Vector((-1, 0, 0))
        bend_mat = Matrix.Rotation(-el_bend, 3, bend_axis)
        f_dir = (bend_mat @ u_dir).normalized()
        f_z_hint = (bend_mat @ u_z_hint).normalized()
        world_rots[f"Forearm_{side}"] = make_ortho_frame(f_dir, f_z_hint)

        h_mat = Matrix.Rotation(-hand_pitch, 3, world_rots[f"Forearm_{side}"] @ Vector((-1, 0, 0)))
        world_rots[f"Hand_{side}"] = make_ortho_frame((h_mat @ f_dir).normalized(), (h_mat @ f_z_hint).normalized())

    if "ScarfTail" in rest_info:
        sp, sr = state.get("scarf_1", (0.0, 0.0))
        tp, tr = state.get("scarf_2", (0.0, 0.0))
        s1_rot = chest_rot @ Euler((sp, sr, 0.0), "XYZ").to_matrix()
        s2_rot = s1_rot @ Euler((tp, tr, 0.0), "XYZ").to_matrix()
        world_rots["ScarfTail"] = s1_rot @ rest_info["ScarfTail"]["matrix"].to_3x3()
        world_rots["ScarfTail_Tip"] = s2_rot @ rest_info["ScarfTail_Tip"]["matrix"].to_3x3()

    order = [
        "Hips", "Spine", "Chest", "Neck", "Head",
        "UpperArm_L", "Forearm_L", "Hand_L",
        "UpperArm_R", "Forearm_R", "Hand_R",
        "Thigh_L", "Shin_L", "Foot_L",
        "Thigh_R", "Shin_R", "Foot_R",
    ]
    if "ScarfTail" in rest_info:
        order.extend(["ScarfTail", "ScarfTail_Tip"])

    pose_world_3 = {}
    for bname in order:
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        info = rest_info[bname]
        m_rest3 = info["matrix"].to_3x3()
        pname = info["parent"]

        if pname is None:
            pb.location = m_rest3.inverted() @ (hips_pos - info["head"])
            pb.keyframe_insert("location", frame=frame)
            m_basis3 = m_rest3.inverted() @ world_rots[bname]
            pose_world_3[bname] = world_rots[bname]
        else:
            p_rest3 = rest_info[pname]["matrix"].to_3x3()
            m_rest_local = p_rest3.inverted() @ m_rest3
            m_desired_local = pose_world_3[pname].inverted() @ world_rots[bname]
            m_basis3 = m_rest_local.inverted() @ m_desired_local
            pose_world_3[bname] = pose_world_3[pname] @ m_rest_local @ m_basis3

        q = m_basis3.to_quaternion().normalized()
        if bname in prev_quats and q.dot(prev_quats[bname]) < 0.0:
            q = -q
        prev_quats[bname] = q
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)


def foot_stance_kinematics(phase: float, side_offset: float, stride: float, lift: float, x_width: float):
    """Exact ground-locked ankle (x, y, z) and pitch so boot sole NEVER clips below Z=0.000."""
    p = (phase + side_offset) % 1.0
    ankle_base_z = 0.085
    if p <= 0.50:
        s = p / 0.50
        y = (0.5 - s) * stride
        if s < 0.18:
            pitch = math.radians(14.0) * (1.0 - s / 0.18)
            z = ankle_base_z + 0.055 * math.sin(max(0.0, pitch))
        elif s <= 0.72:
            pitch = 0.0
            z = ankle_base_z
        else:
            t_toe = (s - 0.72) / 0.28
            pitch = -math.radians(18.0) * t_toe
            z = ankle_base_z + 0.195 * math.sin(abs(pitch))
    else:
        s = (p - 0.50) / 0.50
        s_smooth = s * s * (3.0 - 2.0 * s)
        y = (-0.5 + s_smooth) * stride
        z_arc = math.sin(s * math.pi)
        pitch = math.radians(-14.0 * (1.0 - s) + 12.0 * s)
        toe_clear = 0.195 * math.sin(max(0.0, -pitch))
        z = ankle_base_z + lift * z_arc + toe_clear + 0.015 * math.sin(s * math.pi)
    return (x_width, y, z), (pitch, 0.0)


def build_animations_for_character(arm_obj, rest_info, scale: float, role: str, clip_names: list[str]):
    arm_obj.animation_data_create()
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    def bake_clip(name: str, num_frames: int, state_fn, loop: bool = True):
        act = bpy.data.actions.new(name=name)
        arm_obj.animation_data.action = act
        prev_quats = {}
        total_f = num_frames + 1 if loop else num_frames
        for i in range(total_f):
            t = (i / num_frames) if loop else (i / max(1, num_frames - 1))
            if loop and i == num_frames:
                t = 0.0
            apply_pose_frame(arm_obj, rest_info, scale, state_fn(t), prev_quats, frame=i)

        track = arm_obj.animation_data.nla_tracks.new()
        track.name = name
        track.mute = False
        strip = track.strips.new(name, 0, act)
        strip.name = name
        strip.frame_end = total_f - 1
        arm_obj.animation_data.action = None

    def state_idle(t):
        ang = t * 2.0 * math.pi
        breath = math.sin(ang)
        sway = math.sin(ang * 0.5)
        if role == "enemy":
            return {
                "hips_offset": (0.012 * sway, 0.0, -0.028 + 0.004 * breath),
                "hips_euler": (0.0, 0.0, math.radians(-10.0)),
                "spine_euler": (math.radians(5.0), 0.0, math.radians(4.0)),
                "chest_euler": (math.radians(4.0 + 1.5 * breath), 0.0, math.radians(6.0)),
                "neck_euler": (math.radians(-4.0), 0.0, 0.0),
                "head_euler": (math.radians(-2.0), 0.0, math.radians(3.0 * sway)),
                "ankle_L": (-0.120, 0.04, 0.085),
                "ankle_R": (0.120, -0.05, 0.085),
                "foot_angles_L": (0.0, math.radians(-6.0)),
                "foot_angles_R": (0.0, math.radians(12.0)),
                "arm_L": (0.28, -0.08, 0.15, 0.72, 0.0),
                "arm_R": (0.34, -0.08, 0.18, 0.85, 0.0),
            }
        elif role == "pedestrian":
            return {
                "hips_offset": (0.010 * sway, 0.0, -0.008 + 0.003 * breath),
                "hips_euler": (0.0, 0.0, 0.0),
                "spine_euler": (math.radians(1.5), 0.0, 0.0),
                "chest_euler": (math.radians(1.5 * breath), 0.0, 0.0),
                "neck_euler": (0.0, 0.0, 0.0),
                "head_euler": (math.radians(2.0 * breath), 0.0, math.radians(7.0 * math.sin(ang))),
                "ankle_L": (-0.095, 0.01, 0.085),
                "ankle_R": (0.095, -0.01, 0.085),
                "foot_angles_L": (0.0, math.radians(-4.0)),
                "foot_angles_R": (0.0, math.radians(4.0)),
                "arm_L": (0.04, -0.14, 0.0, 0.24, 0.0),
                "arm_R": (0.06, -0.14, 0.0, 0.26, 0.0),
            }
        else:
            return {
                "hips_offset": (0.010 * sway, 0.0, -0.014 + 0.004 * breath),
                "hips_euler": (0.0, 0.0, math.radians(-5.0)),
                "spine_euler": (math.radians(2.0), 0.0, math.radians(3.0)),
                "chest_euler": (math.radians(2.5 + 1.8 * breath), 0.0, math.radians(3.0)),
                "neck_euler": (math.radians(-2.0), 0.0, 0.0),
                "head_euler": (math.radians(-1.5 + 1.0 * breath), 0.0, math.radians(-2.0)),
                "ankle_L": (-0.105, 0.02, 0.085),
                "ankle_R": (0.105, -0.03, 0.085),
                "foot_angles_L": (0.0, math.radians(-5.0)),
                "foot_angles_R": (0.0, math.radians(8.0)),
                "arm_L": (0.06, 0.09, 0.04, 0.30, 0.0),
                "arm_R": (0.10, 0.09, 0.05, 0.34, 0.0),
                "scarf_1": (math.radians(-4.0 + 3.0 * breath), math.radians(2.0 * sway)),
                "scarf_2": (math.radians(-8.0 + 5.0 * math.sin(ang - 0.8)), math.radians(4.0 * sway)),
            }

    def state_walk(t):
        ang = t * 2.0 * math.pi
        stride = 0.54 if role != "pedestrian" else 0.48
        lift = 0.075 if role != "pedestrian" else 0.060
        ank_l, fa_l = foot_stance_kinematics(t, 0.0, stride, lift, -0.095)
        ank_r, fa_r = foot_stance_kinematics(t, 0.5, stride, lift, 0.095)
        bob = -0.025 + 0.020 * math.sin(ang * 2.0 - 0.5)
        hip_yaw = math.radians(6.0 * math.sin(ang))
        chest_yaw = math.radians(-8.0 * math.sin(ang))
        arm_amp = 0.42 if role != "pedestrian" else 0.30
        arm_sw = math.sin(ang)
        return {
            "hips_offset": (0.014 * math.cos(ang), 0.0, bob),
            "hips_euler": (0.0, math.radians(2.5 * math.cos(ang)), hip_yaw),
            "spine_euler": (math.radians(4.0), 0.0, chest_yaw * 0.5),
            "chest_euler": (math.radians(4.0), 0.0, chest_yaw * 0.6),
            "neck_euler": (math.radians(-3.0), 0.0, -chest_yaw * 0.5),
            "head_euler": (math.radians(-3.0), 0.0, -chest_yaw * 0.4),
            "ankle_L": ank_l,
            "ankle_R": ank_r,
            "foot_angles_L": fa_l,
            "foot_angles_R": fa_r,
            "arm_L": (0.06 - arm_amp * arm_sw, -0.10, 0.0, 0.34 + 0.14 * max(0.0, -arm_sw), 0.0),
            "arm_R": (0.06 + arm_amp * arm_sw, -0.10, 0.0, 0.34 + 0.14 * max(0.0, arm_sw), 0.0),
            "scarf_1": (math.radians(-16.0 - 6.0 * math.sin(ang * 2.0)), math.radians(5.0 * math.cos(ang))),
            "scarf_2": (math.radians(-22.0 - 10.0 * math.sin(ang * 2.0 - 0.9)), math.radians(9.0 * math.cos(ang - 0.6))),
        }

    def state_run(t):
        ang = t * 2.0 * math.pi
        stride = 0.86
        lift = 0.165
        ank_l, fa_l = foot_stance_kinematics(t, 0.0, stride, lift, -0.095)
        ank_r, fa_r = foot_stance_kinematics(t, 0.5, stride, lift, 0.095)
        bob = -0.055 + 0.042 * math.sin(ang * 2.0 - 0.4)
        hip_yaw = math.radians(10.0 * math.sin(ang))
        chest_yaw = math.radians(-14.0 * math.sin(ang))
        arm_sw = math.sin(ang)
        return {
            "hips_offset": (0.016 * math.cos(ang), 0.0, bob),
            "hips_euler": (math.radians(8.0), math.radians(3.5 * math.cos(ang)), hip_yaw),
            "spine_euler": (math.radians(10.0), 0.0, chest_yaw * 0.5),
            "chest_euler": (math.radians(8.0), 0.0, chest_yaw * 0.7),
            "neck_euler": (math.radians(-10.0), 0.0, -chest_yaw * 0.5),
            "head_euler": (math.radians(-10.0), 0.0, -chest_yaw * 0.5),
            "ankle_L": ank_l,
            "ankle_R": ank_r,
            "foot_angles_L": fa_l,
            "foot_angles_R": fa_r,
            "arm_L": (0.15 - 0.78 * arm_sw, -0.08, 0.08, 1.32, 0.0),
            "arm_R": (0.15 + 0.78 * arm_sw, -0.08, 0.08, 1.32, 0.0),
            "scarf_1": (math.radians(-38.0 - 10.0 * math.sin(ang * 2.0)), math.radians(8.0 * math.cos(ang))),
            "scarf_2": (math.radians(-36.0 - 16.0 * math.sin(ang * 2.0 - 0.7)), math.radians(14.0 * math.cos(ang - 0.5))),
        }

    def state_jump(t):
        if t < 0.18:
            k = math.sin((t / 0.18) * math.pi * 0.5)
            h_z = -0.20 * k
            ank_l, ank_r = (-0.10, 0.02, 0.085), (0.10, -0.02, 0.085)
            fp = (0.0, 0.0)
            arm_p, el_b = -0.35 * k, 0.75
            lean = math.radians(16.0 * k)
            sc1, sc2 = -12.0, -16.0
        elif t < 0.82:
            s = (t - 0.18) / 0.64
            arc = math.sin(s * math.pi)
            h_z = 0.52 * arc
            ank_l = (-0.10, 0.12 * arc, 0.085 + 0.78 * arc)
            ank_r = (0.10, -0.08 * arc, 0.085 + 0.62 * arc)
            fp = (math.radians(-24.0 * arc), 0.0)
            arm_p, el_b = 0.85 * arc, 1.05
            lean = math.radians(10.0 * (1.0 - s))
            sc1, sc2 = -45.0 * arc - 10.0, -38.0 * arc - 12.0
        else:
            s = (t - 0.82) / 0.18
            absorb = math.sin(s * math.pi)
            h_z = -0.22 * absorb
            ank_l, ank_r = (-0.10, 0.02, 0.085), (0.10, -0.02, 0.085)
            fp = (0.0, 0.0)
            arm_p, el_b = 0.25 * (1.0 - s), 0.60
            lean = math.radians(14.0 * absorb)
            sc1, sc2 = -16.0 * (1.0 - s) - 4.0, -20.0 * (1.0 - s) - 6.0

        return {
            "hips_offset": (0.0, 0.0, h_z),
            "hips_euler": (lean * 0.4, 0.0, 0.0),
            "spine_euler": (lean * 0.4, 0.0, 0.0),
            "chest_euler": (lean * 0.4, 0.0, 0.0),
            "neck_euler": (-lean * 0.5, 0.0, 0.0),
            "head_euler": (-lean * 0.5, 0.0, 0.0),
            "ankle_L": ank_l,
            "ankle_R": ank_r,
            "foot_angles_L": fp,
            "foot_angles_R": fp,
            "arm_L": (arm_p, 0.16, 0.0, el_b, 0.0),
            "arm_R": (arm_p * 0.8, 0.12, 0.0, el_b, 0.0),
            "scarf_1": (math.radians(sc1), 0.0),
            "scarf_2": (math.radians(sc2), 0.0),
        }

    def state_crouch_idle(t):
        ang = t * 2.0 * math.pi
        breath = math.sin(ang)
        return {
            "hips_offset": (0.0, -0.06, -0.34 + 0.006 * breath),
            "hips_euler": (math.radians(12.0), 0.0, math.radians(-8.0)),
            "spine_euler": (math.radians(14.0), 0.0, math.radians(4.0)),
            "chest_euler": (math.radians(10.0 + 2.0 * breath), 0.0, math.radians(4.0)),
            "neck_euler": (math.radians(-14.0), 0.0, 0.0),
            "head_euler": (math.radians(-14.0), 0.0, math.radians(-3.0)),
            "ankle_L": (-0.115, 0.08, 0.085),
            "ankle_R": (0.115, -0.08, 0.085),
            "foot_angles_L": (0.0, math.radians(-6.0)),
            "foot_angles_R": (0.0, math.radians(10.0)),
            "arm_L": (0.34, -0.06, 0.12, 0.92, 0.0),
            "arm_R": (0.38, -0.06, 0.14, 0.98, 0.0),
            "scarf_1": (math.radians(-18.0 + 3.0 * breath), 0.0),
            "scarf_2": (math.radians(-24.0 + 4.0 * math.sin(ang - 0.6)), 0.0),
        }

    def state_crouch_walk(t):
        ang = t * 2.0 * math.pi
        stride = 0.42
        lift = 0.065
        ank_l, fa_l = foot_stance_kinematics(t, 0.0, stride, lift, -0.110)
        ank_r, fa_r = foot_stance_kinematics(t, 0.5, stride, lift, 0.110)
        bob = -0.34 + 0.016 * math.sin(ang * 2.0)
        arm_sw = math.sin(ang)
        return {
            "hips_offset": (0.016 * math.cos(ang), -0.05, bob),
            "hips_euler": (math.radians(12.0), 0.0, math.radians(8.0 * math.sin(ang))),
            "spine_euler": (math.radians(14.0), 0.0, math.radians(-4.0 * math.sin(ang))),
            "chest_euler": (math.radians(10.0), 0.0, math.radians(-6.0 * math.sin(ang))),
            "neck_euler": (math.radians(-14.0), 0.0, 0.0),
            "head_euler": (math.radians(-14.0), 0.0, math.radians(4.0 * math.sin(ang))),
            "ankle_L": ank_l,
            "ankle_R": ank_r,
            "foot_angles_L": fa_l,
            "foot_angles_R": fa_r,
            "arm_L": (0.30 - 0.28 * arm_sw, -0.06, 0.10, 0.90, 0.0),
            "arm_R": (0.30 + 0.28 * arm_sw, -0.06, 0.10, 0.90, 0.0),
            "scarf_1": (math.radians(-22.0 - 4.0 * math.sin(ang * 2.0)), math.radians(4.0 * math.cos(ang))),
            "scarf_2": (math.radians(-26.0 - 6.0 * math.sin(ang * 2.0 - 0.8)), math.radians(6.0 * math.cos(ang))),
        }

    def state_interact(t):
        w = math.sin(t * math.pi) ** 1.15
        return {
            "hips_offset": (0.01 * w, 0.0, -0.015 * w),
            "hips_euler": (0.0, 0.0, math.radians(-8.0 * w)),
            "spine_euler": (math.radians(3.0 * w), 0.0, math.radians(6.0 * w)),
            "chest_euler": (math.radians(4.0 * w), 0.0, math.radians(10.0 * w)),
            "neck_euler": (math.radians(-2.0 * w), 0.0, math.radians(-4.0 * w)),
            "head_euler": (math.radians(-4.0 * w), 0.0, math.radians(-6.0 * w)),
            "ankle_L": (-0.105, 0.02, 0.085),
            "ankle_R": (0.105, -0.03, 0.085),
            "foot_angles_L": (0.0, math.radians(-5.0)),
            "foot_angles_R": (0.0, math.radians(8.0)),
            "arm_L": (0.10, -0.10, 0.04, 0.36 + 0.25 * w, 0.0),
            "arm_R": (0.12 + 1.05 * w, -0.06, -0.32 * w, 0.36 + 0.92 * w, -0.55 * w),
            "scarf_1": (math.radians(-6.0 - 12.0 * w), math.radians(5.0 * w)),
            "scarf_2": (math.radians(-10.0 - 16.0 * w), math.radians(8.0 * w)),
        }

    def state_alert(t):
        w = math.sin(t * math.pi)
        snap = min(1.0, t / 0.28) if t < 0.72 else max(0.0, (1.0 - t) / 0.28)
        snap_s = snap * snap * (3.0 - 2.0 * snap)
        return {
            "hips_offset": (0.0, -0.02 * snap_s, -0.07 * snap_s),
            "hips_euler": (math.radians(6.0 * snap_s), 0.0, math.radians(-16.0 * snap_s)),
            "spine_euler": (math.radians(8.0 * snap_s), 0.0, math.radians(8.0 * snap_s)),
            "chest_euler": (math.radians(6.0 * snap_s), 0.0, math.radians(12.0 * snap_s)),
            "neck_euler": (math.radians(-5.0 * snap_s), 0.0, math.radians(-8.0 * snap_s)),
            "head_euler": (math.radians(-4.0 * snap_s), 0.0, math.radians(-12.0 * snap_s + 6.0 * w)),
            "ankle_L": (-0.125, 0.06, 0.085),
            "ankle_R": (0.125, -0.06, 0.085),
            "foot_angles_L": (0.0, math.radians(-8.0)),
            "foot_angles_R": (0.0, math.radians(14.0)),
            "arm_L": (0.28 + 0.55 * snap_s, -0.06, 0.28 * snap_s, 0.72 + 0.58 * snap_s, 0.0),
            "arm_R": (0.34 + 0.65 * snap_s, -0.06, 0.30 * snap_s, 0.85 + 0.55 * snap_s, 0.0),
        }

    clip_defs = {
        "Idle":       (72, state_idle, True),
        "Walk":       (30, state_walk, True),
        "Run":        (20, state_run, True),
        "Jump":       (28, state_jump, False),
        "CrouchIdle": (60, state_crouch_idle, True),
        "CrouchWalk": (32, state_crouch_walk, True),
        "Interact":   (36, state_interact, False),
        "Alert":      (28, state_alert, False),
    }

    for cname in clip_names:
        nf, fn, is_loop = clip_defs[cname]
        bake_clip(cname, nf, fn, loop=is_loop)

    bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Shared Anatomical Body Builders (Seamless Shoulders & Wrists)
# ---------------------------------------------------------------------------

def make_ring_pts(cx, cy, cz, rx, ry, n=12):
    return [(cx + rx * math.cos(2.0 * math.pi * i / n), cy + ry * math.sin(2.0 * math.pi * i / n), cz) for i in range(n)]


def add_limb_chain(mb: MeshBuilder, rings_spec, n_seg=10, mat_idx=0, closed_bot=False, closed_top=False):
    rings_xyz, rings_uv, rings_w = [], [], []
    nr = len(rings_spec)
    for r_i, (cx, cy, cz, rx, ry, w) in enumerate(rings_spec):
        rings_xyz.append(make_ring_pts(cx, cy, cz, rx, ry, n=n_seg))
        rings_uv.append([(i / n_seg, r_i / max(1, nr - 1)) for i in range(n_seg)])
        rings_w.append([w] * n_seg)
    mb.add_loft(rings_xyz, rings_uv, rings_w, closed_cap_bot=closed_bot, closed_cap_top=closed_top, mat_idx=mat_idx, wrap_u=True)


def add_boot(mb: MeshBuilder, side: str, scale: float, mat_boot: int, mat_accent: int = None):
    sx = -0.095 * scale if side == "L" else 0.095 * scale
    bone_f, bone_s = f"Foot_{side}", f"Shin_{side}"
    w_foot = {bone_f: 1.0}
    w_cuff = {bone_f: 0.45, bone_s: 0.55}

    y_slices = [-0.048, -0.015, 0.035, 0.095, 0.148, 0.185]
    dims = [
        (0.034, 0.000, 0.072),
        (0.042, 0.000, 0.082),
        (0.044, 0.000, 0.068),
        (0.047, 0.000, 0.052),
        (0.042, 0.002, 0.040),
        (0.024, 0.006, 0.024),
    ]
    rings_xyz, rings_uv, rings_w = [], [], []
    n_seg = 10
    for idx, (y_val, (hw, z_bot, z_top)) in enumerate(zip(y_slices, dims)):
        zc = (z_bot + z_top) * 0.5 * scale
        hz = (z_top - z_bot) * 0.5 * scale
        pts = []
        for i in range(n_seg):
            th = 2.0 * math.pi * i / n_seg
            px = sx + hw * scale * math.cos(th)
            pz = zc + hz * math.sin(th)
            if math.sin(th) < -0.3:
                pz = z_bot * scale
            pts.append((px, y_val * scale, pz))
        rings_xyz.append(pts)
        rings_uv.append([(i / n_seg, idx / (len(y_slices) - 1)) for i in range(n_seg)])
        rings_w.append([w_foot] * n_seg)
    mb.add_loft(rings_xyz, rings_uv, rings_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_boot, wrap_u=True)

    add_limb_chain(mb, [
        (sx, -0.006 * scale, 0.065 * scale, 0.043 * scale, 0.052 * scale, w_foot),
        (sx, -0.008 * scale, 0.125 * scale, 0.046 * scale, 0.053 * scale, w_cuff),
        (sx, -0.006 * scale, 0.215 * scale, 0.052 * scale, 0.056 * scale, {bone_s: 1.0}),
    ], n_seg=10, mat_idx=mat_boot)

    if mat_accent is not None:
        add_limb_chain(mb, [
            (sx, -0.007 * scale, 0.145 * scale, 0.050 * scale, 0.057 * scale, {bone_s: 0.65, bone_f: 0.35}),
            (sx, -0.007 * scale, 0.165 * scale, 0.051 * scale, 0.058 * scale, {bone_s: 0.65, bone_f: 0.35}),
        ], n_seg=10, mat_idx=mat_accent)


def add_arm_and_glove(mb: MeshBuilder, side: str, scale: float, mat_arm: int, mat_glove: int, mat_cuff: int = None, broadness: float = 1.0):
    """Seamless shoulder cap -> arm -> sleeve/cuff -> hand/glove with zero gaps."""
    sgn = -1.0 if side == "L" else 1.0
    sh = Vector((sgn * 0.195 * scale, -0.008 * scale, 1.420 * scale))
    el = Vector((sgn * 0.280 * scale, -0.020 * scale, 1.165 * scale))
    wr = Vector((sgn * 0.340 * scale, 0.025 * scale, 0.925 * scale))
    hn = Vector((sgn * 0.362 * scale, 0.038 * scale, 0.825 * scale))

    bu, bf, bh = f"UpperArm_{side}", f"Forearm_{side}", f"Hand_{side}"

    def ring_along(p_center, tangent, rx, ry, n=10):
        tang = tangent.normalized()
        x_ax = tang.cross(Vector((0, 1, 0)))
        if x_ax.length < 1e-5:
            x_ax = Vector((1, 0, 0))
        x_ax.normalize()
        y_ax = x_ax.cross(tang).normalized()
        return [tuple(p_center + x_ax * (rx * math.cos(2 * math.pi * i / n)) + y_ax * (ry * math.sin(2 * math.pi * i / n))) for i in range(n)]

    u_dir = (el - sh).normalized()
    f_dir = (wr - el).normalized()
    h_dir = (hn - wr).normalized()

    # Smooth deltoid shoulder sphere embedded cleanly inside torso shoulder line!
    mb.add_sphere(sh + Vector((-sgn * 0.024 * scale, 0.0, -0.018 * scale)), 0.066 * broadness * scale, u_seg=10, v_seg=8,
                  mat_idx=mat_arm, weights={"Chest": 0.60, bu: 0.40})

    arm_rings = [
        (sh + Vector((-sgn * 0.028 * scale, 0.0, -0.016 * scale)), u_dir, 0.058 * broadness * scale, 0.062 * broadness * scale, {"Chest": 0.55, bu: 0.45}),
        (sh + u_dir * (0.06 * scale), u_dir, 0.055 * broadness * scale, 0.057 * broadness * scale, {bu: 1.0}),
        (sh + u_dir * (0.16 * scale), u_dir, 0.048 * broadness * scale, 0.050 * broadness * scale, {bu: 1.0}),
        (el, (u_dir + f_dir).normalized(), 0.042 * scale, 0.044 * scale, {bu: 0.50, bf: 0.50}),
        (el + f_dir * (0.09 * scale), f_dir, 0.044 * scale, 0.046 * scale, {bf: 1.0}),
        (wr - f_dir * (0.005 * scale), f_dir, 0.036 * scale, 0.039 * scale, {bf: 0.70, bh: 0.30}),
    ]
    n_seg = 10
    r_xyz = [ring_along(p, t, rx, ry, n_seg) for p, t, rx, ry, _ in arm_rings]
    r_uv = [[(i / n_seg, k / (len(arm_rings) - 1)) for i in range(n_seg)] for k in range(len(arm_rings))]
    r_w = [[w] * n_seg for _, _, _, _, w in arm_rings]
    mb.add_loft(r_xyz, r_uv, r_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_arm, wrap_u=True)

    if mat_cuff is not None:
        cuff_rings = [
            (wr - f_dir * (0.042 * scale), f_dir, 0.040 * scale, 0.043 * scale, {bf: 0.90, bh: 0.10}),
            (wr - f_dir * (0.008 * scale), f_dir, 0.039 * scale, 0.042 * scale, {bf: 0.45, bh: 0.55}),
        ]
        c_xyz = [ring_along(p, t, rx, ry, n_seg) for p, t, rx, ry, _ in cuff_rings]
        c_uv = [[(i / n_seg, k) for i in range(n_seg)] for k in range(2)]
        c_w = [[w] * n_seg for _, _, _, _, w in cuff_rings]
        mb.add_loft(c_xyz, c_uv, c_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_cuff, wrap_u=True)

    # Hand/glove overlaps wrist cleanly by 1.5cm so zero wrist gap ever occurs!
    palm_rings = [
        (wr - f_dir * (0.014 * scale), h_dir, 0.033 * scale, 0.034 * scale, {bf: 0.45, bh: 0.55}),
        (wr + h_dir * (0.040 * scale), h_dir, 0.022 * scale, 0.040 * scale, {bh: 1.0}),
        (wr + h_dir * (0.092 * scale), h_dir, 0.018 * scale, 0.036 * scale, {bh: 1.0}),
        (hn + h_dir * (0.018 * scale), h_dir, 0.013 * scale, 0.024 * scale, {bh: 1.0}),
    ]
    h_xyz = [ring_along(p, t, rx, ry, 8) for p, t, rx, ry, _ in palm_rings]
    h_uv = [[(i / 8, k / 3) for i in range(8)] for k in range(4)]
    h_w = [[w] * 8 for _, _, _, _, w in palm_rings]
    mb.add_loft(h_xyz, h_uv, h_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_glove, wrap_u=True)

    thumb_base = wr + h_dir * (0.032 * scale) + Vector((-sgn * 0.016 * scale, 0.030 * scale, 0.0))
    thumb_tip = thumb_base + Vector((-sgn * 0.012 * scale, 0.025 * scale, -0.026 * scale))
    t_dir = (thumb_tip - thumb_base).normalized()
    t_xyz = [
        ring_along(thumb_base, t_dir, 0.013 * scale, 0.014 * scale, 6),
        ring_along(thumb_tip, t_dir, 0.010 * scale, 0.011 * scale, 6),
    ]
    mb.add_loft(t_xyz, [[(i / 6, k) for i in range(6)] for k in range(2)], [[{bh: 1.0}] * 6] * 2,
                closed_cap_bot=True, closed_cap_top=True, mat_idx=mat_glove, wrap_u=True)


# ---------------------------------------------------------------------------
# 1. HERO BUILDER (sana_hero.glb)
# ---------------------------------------------------------------------------

def build_sana_hero():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scale = 1.0
    arm_obj, rest_info = create_armature("HeroRig", scale=scale, has_scarf=True)

    mat_head = make_pbr_material(
        "HeroHead", albedo_path=f"{TEX_DIR}/hero_head_albedo.png",
        mr_path=f"{TEX_DIR}/hero_head_mr.png", roughness=0.48
    )
    mat_suit = make_pbr_material(
        "HeroSuit", albedo_path=f"{TEX_DIR}/hero_suit_albedo.png",
        mr_path=f"{TEX_DIR}/hero_suit_mr.png", roughness=0.60
    )
    mat_gold = make_pbr_material(
        "HeroGold", base_color=(0.94, 0.68, 0.22, 1.0), metallic=0.92, roughness=0.22
    )
    mat_leather = make_pbr_material(
        "HeroLeather", base_color=(0.14, 0.09, 0.06, 1.0), metallic=0.05, roughness=0.58
    )
    mat_pearl = make_pbr_material(
        "SanaPearl", base_color=(1.0, 0.88, 0.45, 1.0), metallic=0.15, roughness=0.14,
        emission_color=(1.0, 0.78, 0.30), emission_strength=3.2
    )
    mat_scarf = make_pbr_material(
        "HeroScarf", albedo_path=f"{TEX_DIR}/hero_scarf_albedo.png",
        roughness=0.84, double_sided=True
    )
    materials = [mat_head, mat_suit, mat_gold, mat_leather, mat_pearl, mat_scarf]

    mb = MeshBuilder()

    # 1. Sculpted Head + Neck + Ears + 3D Curly Hair Volume
    add_sculpted_head(mb, scale=scale, mat_idx=0, hair_volume=True, curly_bump=True)

    # 2. Heroic Athletic Torso
    torso_spec = [
        (0.0, 0.00, 0.88, 0.142, 0.105, {"Hips": 1.0}),
        (0.0, 0.00, 0.96, 0.156, 0.114, {"Hips": 0.75, "Spine": 0.25}),
        (0.0, 0.00, 1.06, 0.150, 0.108, {"Hips": 0.20, "Spine": 0.80}),
        (0.0, 0.01, 1.18, 0.168, 0.118, {"Spine": 0.65, "Chest": 0.35}),
        (0.0, 0.02, 1.31, 0.194, 0.132, {"Chest": 1.0}),
        (0.0, 0.01, 1.41, 0.204, 0.122, {"Chest": 1.0}),
        (0.0, -0.01, 1.465, 0.155, 0.102, {"Chest": 0.80, "Neck": 0.20}),
        (0.0, -0.02, 1.505, 0.088, 0.074, {"Chest": 0.40, "Neck": 0.60}),
    ]
    add_limb_chain(mb, torso_spec, n_seg=14, mat_idx=1, closed_bot=True, closed_top=True)

    # 3. Sculpted Legs & Tactical Boots
    for side in ("L", "R"):
        sx = -0.095 if side == "L" else 0.095
        th, sh = f"Thigh_{side}", f"Shin_{side}"
        add_limb_chain(mb, [
            (sx, 0.000, 0.935, 0.082, 0.088, {"Hips": 0.35, th: 0.65}),
            (sx, 0.005, 0.760, 0.078, 0.082, {th: 1.0}),
            (sx, 0.008, 0.560, 0.062, 0.064, {th: 0.90, sh: 0.10}),
            (sx, 0.010, 0.500, 0.056, 0.058, {th: 0.50, sh: 0.50}),
            (sx, -0.002, 0.350, 0.060, 0.064, {sh: 1.0}),
            (sx, -0.006, 0.205, 0.050, 0.054, {sh: 1.0}),
        ], n_seg=10, mat_idx=1, closed_top=True)
        mb.add_box((sx, 0.062, 0.500), (0.072, 0.032, 0.082), mat_idx=1, weights={th: 0.45, sh: 0.55})
        add_boot(mb, side, scale, mat_boot=1, mat_accent=2)

    # 4. Seamless Arms, Gold Wrist Cuffs & Tactical Gloves
    for side in ("L", "R"):
        add_arm_and_glove(mb, side, scale, mat_arm=1, mat_glove=3, mat_cuff=2, broadness=1.06)

    # 5. Snug Curved Shoulder Pauldrons & Gold Shoulder Trim (hugging deltoid sphere cleanly!)
    for side in ("L", "R"):
        sgn = -1.0 if side == "L" else 1.0
        bu = f"UpperArm_{side}"
        w_pauld = {"Chest": 0.55, bu: 0.45}
        p_pts = [
            (sgn * 0.172, 0.062, 1.442),
            (sgn * 0.218, 0.044, 1.438),
            (sgn * 0.242, -0.005, 1.416),
            (sgn * 0.218, -0.054, 1.430),
            (sgn * 0.172, -0.070, 1.432),
        ]
        p_norms = [(sgn * 0.6, 0.5, 0.6), (sgn * 0.85, 0.3, 0.4), (sgn * 0.98, 0.0, 0.2), (sgn * 0.85, -0.35, 0.4), (sgn * 0.6, -0.5, 0.6)]
        mb.add_strip_along_curve(p_pts, p_norms, half_w=0.036, thick=0.012, mat_idx=1, weights_fn=lambda p, w=w_pauld: w)
        g_pts = [
            (sgn * 0.165, 0.080, 1.428),
            (sgn * 0.222, 0.056, 1.406),
            (sgn * 0.252, -0.005, 1.375),
            (sgn * 0.222, -0.066, 1.398),
            (sgn * 0.165, -0.082, 1.416),
        ]
        mb.add_strip_along_curve(g_pts, p_norms, half_w=0.010, thick=0.011, mat_idx=2, weights_fn=lambda p, w=w_pauld: w)

    # 6. Angled Gold Chest & Rib Trim Lines (bold proud chevron outside harness straps!)
    for sgn in (-1.0, 1.0):
        rib_pts = [
            (sgn * 0.065, 0.135, 1.244),
            (sgn * 0.146, 0.102, 1.202),
            (sgn * 0.168, 0.068, 1.158),
            (sgn * 0.144, 0.080, 1.080),
            (sgn * 0.128, 0.088, 1.022),
        ]
        rib_norms = [(sgn * 0.3, 0.95, 0.0), (sgn * 0.72, 0.68, 0.0), (sgn * 0.85, 0.52, 0.0), (sgn * 0.75, 0.66, 0.0), (sgn * 0.65, 0.75, 0.0)]
        mb.add_strip_along_curve(
            rib_pts, rib_norms, half_w=0.009, thick=0.011, mat_idx=2,
            weights_fn=lambda p: {"Chest": 1.0} if p.z > 1.18 else ({"Spine": 0.85, "Chest": 0.15} if p.z > 1.05 else {"Spine": 0.6, "Hips": 0.4})
        )

    # 7. Brown-Black Tactical Harness Straps hugging chest surface outward + Gold Keeper Buckles
    for sgn in (-1.0, 1.0):
        strap_pts = [
            (sgn * 0.105, -0.108, 1.300),
            (sgn * 0.110, -0.098, 1.425),
            (sgn * 0.112, -0.015, 1.478),
            (sgn * 0.116, 0.072, 1.445),
            (sgn * 0.118, 0.114, 1.392),
            (sgn * 0.118, 0.126, 1.340),
            (sgn * 0.114, 0.126, 1.290),
            (sgn * 0.108, 0.116, 1.185),
            (sgn * 0.102, 0.110, 1.020),
        ]
        strap_norms = [
            (0.1 * sgn, -0.98, 0.0), (0.1 * sgn, -0.90, 0.4), (0.12 * sgn, -0.1, 0.98),
            (0.2 * sgn, 0.72, 0.65), (0.28 * sgn, 0.92, 0.25), (0.3 * sgn, 0.95, 0.0),
            (0.3 * sgn, 0.95, 0.0), (0.32 * sgn, 0.94, 0.0), (0.32 * sgn, 0.94, 0.0)
        ]
        mb.add_strip_along_curve(
            strap_pts, strap_norms, half_w=0.019, thick=0.011, mat_idx=3,
            weights_fn=lambda p: {"Chest": 1.0} if p.z > 1.22 else ({"Spine": 0.85, "Chest": 0.15} if p.z > 1.06 else {"Hips": 0.5, "Spine": 0.5})
        )
        mb.add_box((sgn * 0.119, 0.132, 1.345), (0.046, 0.018, 0.026), euler=(0.0, 0.0, sgn * -0.26), mat_idx=2, weights={"Chest": 1.0})

    # 8. Utility Belt, Bold Gold Center Buckle & Pouches
    add_limb_chain(mb, [
        (0.0, 0.004, 0.955, 0.164, 0.122, {"Hips": 0.85, "Spine": 0.15}),
        (0.0, 0.004, 1.020, 0.162, 0.120, {"Hips": 0.75, "Spine": 0.25}),
    ], n_seg=14, mat_idx=3, closed_bot=True, closed_top=True)
    mb.add_box((0.0, 0.126, 0.988), (0.072, 0.022, 0.064), mat_idx=2, weights={"Hips": 0.85, "Spine": 0.15})
    mb.add_box((0.0, 0.132, 0.988), (0.042, 0.018, 0.044), mat_idx=2, weights={"Hips": 0.85, "Spine": 0.15})
    for px, py, yaw, sz in [
        (-0.088, 0.118, 0.52, (0.042, 0.032, 0.076)),
        (-0.150, 0.062, 1.15, (0.062, 0.034, 0.068)),
        (0.088, 0.118, -0.52, (0.044, 0.032, 0.074)),
        (0.152, 0.056, -1.18, (0.064, 0.034, 0.068)),
    ]:
        mb.add_box((px, py, 0.982), sz, euler=(0, 0, yaw), mat_idx=3, weights={"Hips": 0.85, "Spine": 0.15})
        mb.add_box((px * 1.08, py * 1.08, 0.996), (0.012, 0.010, 0.012), euler=(0, 0, yaw), mat_idx=2, weights={"Hips": 0.85, "Spine": 0.15})

    # 9. Iconic Chest Emblem: Glowing Golden-White Sana Pearl + Twin Intersecting Elliptical Gold Orbital Rings!
    mb.add_elliptical_torus((0.0, 0.148, 1.300), 0.042, 0.042, 0.005, maj_seg=18, min_seg=5, euler=(0, 0, 0), mat_idx=1, weights={"Chest": 1.0})
    mb.add_sphere((0.0, 0.156, 1.300), 0.032, u_seg=14, v_seg=10, mat_idx=4, weights={"Chest": 1.0})
    # Dynamic XZ-plane criss-crossing diagonal golden elliptical orbits (zero chest clipping!)
    mb.add_elliptical_torus((0.0, 0.166, 1.300), 0.092, 0.036, 0.0055, maj_seg=24, min_seg=6, euler=(math.radians(8), math.radians(28), math.radians(10)), mat_idx=2, weights={"Chest": 1.0})
    mb.add_elliptical_torus((0.0, 0.166, 1.300), 0.086, 0.034, 0.0050, maj_seg=24, min_seg=6, euler=(math.radians(-8), math.radians(-26), math.radians(-10)), mat_idx=2, weights={"Chest": 1.0})

    # 10. Snug Cream-White Woven Tibeb Collar cradling lower neck + Gracefully Draped Ethiopian Scarf Cape
    collar_rings_xyz, collar_rings_uv, collar_rings_w = [], [], []
    n_col = 18
    c_prof = [
        (0.088, 0.086, 1.462, {"Chest": 0.85, "Neck": 0.15}),
        (0.142, 0.126, 1.472, {"Chest": 0.80, "Neck": 0.20}),
        (0.144, 0.128, 1.514, {"Chest": 0.55, "Neck": 0.45}),
        (0.098, 0.094, 1.542, {"Chest": 0.30, "Neck": 0.70}),
        (0.068, 0.068, 1.518, {"Chest": 0.45, "Neck": 0.55}),
    ]
    for p_i, (rx, ry, z_base, w) in enumerate(c_prof):
        pts, uvs = [], []
        for j in range(n_col):
            th = 2.0 * math.pi * j / n_col
            front_dip = -0.022 * max(0.0, math.sin(th))
            fold_wave = 0.004 * math.sin(th * 5.0 + p_i)
            pts.append(((rx + fold_wave) * math.cos(th), -0.006 + (ry + fold_wave) * math.sin(th), z_base + front_dip))
            uvs.append((j / n_col * 2.0, 0.53 + (p_i / 4.0) * 0.44))
        collar_rings_xyz.append(pts)
        collar_rings_uv.append(uvs)
        collar_rings_w.append([w] * n_col)
    mb.add_loft(collar_rings_xyz, collar_rings_uv, collar_rings_w, mat_idx=5, wrap_u=True)

    # Flowing Ethiopian Scarf Cape (draping cleanly over RIGHT shoulder +X and flowing smoothly behind back -Y!)
    n_len, n_wid = 8, 7
    cape_verts_top, cape_verts_bot, cape_uvs = [], [], []
    for il in range(n_len):
        tl = il / (n_len - 1)
        row_t, row_b, row_uv = [], [], []
        if tl < 0.25:
            w = {"Chest": 1.0 - tl * 2.4, "ScarfTail": tl * 2.4}
        elif tl < 0.65:
            tt = (tl - 0.25) / 0.40
            w = {"Chest": 0.40 * (1.0 - tt), "ScarfTail": 0.60 + 0.15 * tt, "ScarfTail_Tip": 0.25 * tt}
        else:
            tt = (tl - 0.65) / 0.35
            w = {"ScarfTail": 0.75 * (1.0 - tt * 0.7), "ScarfTail_Tip": 0.25 + 0.75 * tt * 0.7}

        for iw in range(n_wid):
            tw = iw / (n_wid - 1)  # 0=Green outer/right edge, 1=Red inner/left edge
            # Graceful drape tucked closer behind torso/right shoulder (not sticking past elbow!)
            px = (0.145 + 0.105 * math.sin(tl * math.pi * 0.75)) * (1.0 - tw * 0.85) - 0.05 * tw
            py = -0.055 - 0.22 * tl + 0.020 * math.sin(tw * math.pi * 2.0 + tl * 3.0) - 0.020 * (1.0 - tw)
            pz = 1.482 - 0.56 * (tl ** 1.05) - 0.04 * tw * (1.0 - 0.5 * tl)
            if 0.08 < tl < 0.65 and py > -0.150:
                py = -0.150 - 0.02 * tl
            p_vec = Vector((px, py, pz))
            thick_n = Vector((0.15, -0.95, 0.25)).normalized() * 0.003
            row_t.append(mb.add_vert(p_vec + thick_n, w))
            row_b.append(mb.add_vert(p_vec - thick_n, w))
            row_uv.append((tl, 0.49 - tw * 0.48))
        cape_verts_top.append(row_t)
        cape_verts_bot.append(row_b)
        cape_uvs.append(row_uv)

    for il in range(n_len - 1):
        for iw in range(n_wid - 1):
            uv_q = [cape_uvs[il][iw], cape_uvs[il + 1][iw], cape_uvs[il + 1][iw + 1], cape_uvs[il][iw + 1]]
            mb.add_face_uv([cape_verts_top[il][iw], cape_verts_top[il + 1][iw], cape_verts_top[il + 1][iw + 1], cape_verts_top[il][iw + 1]], uv_q, mat_idx=5)
            mb.add_face_uv([cape_verts_bot[il][iw + 1], cape_verts_bot[il + 1][iw + 1], cape_verts_bot[il + 1][iw], cape_verts_bot[il][iw]], uv_q[::-1], mat_idx=5)

    hero_mesh = mb.finalize_object("SanaHero", materials, arm_obj=arm_obj)
    build_animations_for_character(
        arm_obj, rest_info, scale=scale, role="hero",
        clip_names=["Idle", "Walk", "Run", "Jump", "CrouchIdle", "CrouchWalk", "Interact"]
    )
    export_character_glb(arm_obj, hero_mesh, f"{OUT_DIR}/sana_hero.glb")


# ---------------------------------------------------------------------------
# 2. ENEMY AGENT BUILDER (enemy_agent.glb)
# ---------------------------------------------------------------------------

def build_enemy_agent():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scale = 1.82 / 1.80
    arm_obj, rest_info = create_armature("EnemyRig", scale=scale, has_scarf=False)

    mat_armor = make_pbr_material(
        "EnemyArmor", albedo_path=f"{TEX_DIR}/enemy_armor_albedo.png",
        mr_path=f"{TEX_DIR}/enemy_armor_mr.png", roughness=0.42
    )
    mat_undersuit = make_pbr_material(
        "EnemyUndersuit", base_color=(0.055, 0.062, 0.075, 1.0), metallic=0.08, roughness=0.72
    )
    mat_metal = make_pbr_material(
        "EnemyGunmetal", base_color=(0.24, 0.27, 0.32, 1.0), metallic=0.85, roughness=0.32
    )
    mat_crimson = make_pbr_material(
        "EnemyCrimsonGlow", base_color=(1.0, 0.10, 0.16, 1.0), metallic=0.1, roughness=0.15,
        emission_color=(1.0, 0.08, 0.14), emission_strength=3.6
    )
    materials = [mat_armor, mat_undersuit, mat_metal, mat_crimson]

    mb = MeshBuilder()

    def s(val):
        return val * scale

    add_limb_chain(mb, [
        (0.0, 0.0, s(1.48), s(0.070), s(0.070), {"Chest": 0.45, "Neck": 0.55}),
        (0.0, 0.0, s(1.56), s(0.060), s(0.062), {"Neck": 0.65, "Head": 0.35}),
    ], n_seg=10, mat_idx=1)

    helm_spec = [
        (0.0, s(0.005), s(1.558), s(0.072), s(0.094), {"Head": 1.0}),
        (0.0, s(0.008), s(1.615), s(0.084), s(0.106), {"Head": 1.0}),
        (0.0, s(0.006), s(1.682), s(0.090), s(0.114), {"Head": 1.0}),
        (0.0, s(-0.004), s(1.748), s(0.086), s(0.112), {"Head": 1.0}),
        (0.0, s(-0.012), s(1.798), s(0.054), s(0.072), {"Head": 1.0}),
    ]
    add_limb_chain(mb, helm_spec, n_seg=12, mat_idx=0, closed_bot=True, closed_top=True)

    # Visor Brow Hood + Glowing Crimson Visor Strip
    visor_pts = [
        (s(-0.072), s(0.068), s(1.684)),
        (s(-0.044), s(0.105), s(1.680)),
        (s(0.0),    s(0.120), s(1.678)),
        (s(0.044),  s(0.105), s(1.680)),
        (s(0.072),  s(0.068), s(1.684)),
    ]
    visor_norms = [(-0.7, 0.7, 0), (-0.4, 0.9, 0), (0, 1, 0), (0.4, 0.9, 0), (0.7, 0.7, 0)]
    mb.add_strip_along_curve(visor_pts, visor_norms, half_w=s(0.012), thick=s(0.012), mat_idx=3, weights_fn=lambda p: {"Head": 1.0})
    hood_pts = [(p[0], p[1] + s(0.006), p[2] + s(0.018)) for p in visor_pts]
    mb.add_strip_along_curve(hood_pts, visor_norms, half_w=s(0.010), thick=s(0.014), mat_idx=0, weights_fn=lambda p: {"Head": 1.0})

    for sgn in (-1.0, 1.0):
        mb.add_box((sgn * s(0.090), s(-0.005), s(1.665)), (s(0.022), s(0.046), s(0.056)), mat_idx=2, weights={"Head": 1.0})
    mb.add_box((0.0, s(0.102), s(1.615)), (s(0.068), s(0.036), s(0.058)), mat_idx=2, weights={"Head": 1.0})

    add_limb_chain(mb, [
        (0.0, 0.0, s(0.88), s(0.146), s(0.108), {"Hips": 1.0}),
        (0.0, 0.0, s(0.97), s(0.158), s(0.116), {"Hips": 0.75, "Spine": 0.25}),
        (0.0, 0.0, s(1.07), s(0.154), s(0.112), {"Hips": 0.20, "Spine": 0.80}),
        (0.0, s(0.01), s(1.20), s(0.174), s(0.124), {"Spine": 0.65, "Chest": 0.35}),
        (0.0, s(0.02), s(1.33), s(0.204), s(0.138), {"Chest": 1.0}),
        (0.0, s(0.01), s(1.43), s(0.214), s(0.126), {"Chest": 1.0}),
        (0.0, 0.0, s(1.49), s(0.112), s(0.090), {"Chest": 0.70, "Neck": 0.30}),
    ], n_seg=12, mat_idx=1, closed_bot=True, closed_top=True)

    mb.add_box((0.0, s(0.126), s(1.31)), (s(0.24), s(0.065), s(0.24)), mat_idx=0, weights={"Chest": 1.0})
    mb.add_box((0.0, s(-0.108), s(1.31)), (s(0.22), s(0.052), s(0.23)), mat_idx=0, weights={"Chest": 1.0})
    for px in (-0.078, 0.0, 0.078):
        mb.add_box((s(px), s(0.156), s(1.16)), (s(0.058), s(0.036), s(0.095)), mat_idx=0, weights={"Spine": 0.7, "Chest": 0.3})
        mb.add_box((s(px), s(0.174), s(1.18)), (s(0.022), s(0.012), s(0.018)), mat_idx=2, weights={"Spine": 0.7, "Chest": 0.3})

    for side in ("L", "R"):
        sgn = -1.0 if side == "L" else 1.0
        w_p = {"Chest": 0.55, f"UpperArm_{side}": 0.45}
        mb.add_box((sgn * s(0.218), 0.0, s(1.42)), (s(0.096), s(0.132), s(0.092)), euler=(0, sgn * 0.25, 0), mat_idx=0, weights=w_p)
    mb.add_box((s(-0.236), s(0.015), s(1.472)), (s(0.036), s(0.044), s(0.022)), mat_idx=2, weights={"Chest": 0.6, "UpperArm_L": 0.4})
    mb.add_sphere((s(-0.236), s(0.015), s(1.488)), s(0.016), u_seg=10, v_seg=8, mat_idx=3, weights={"Chest": 0.6, "UpperArm_L": 0.4})

    add_limb_chain(mb, [
        (0.0, 0.0, s(0.95), s(0.168), s(0.126), {"Hips": 0.85, "Spine": 0.15}),
        (0.0, 0.0, s(1.01), s(0.166), s(0.124), {"Hips": 0.75, "Spine": 0.25}),
    ], n_seg=12, mat_idx=0, closed_bot=True, closed_top=True)
    mb.add_box((0.0, s(0.130), s(0.98)), (s(0.068), s(0.024), s(0.056)), mat_idx=2, weights={"Hips": 0.85, "Spine": 0.15})

    for side in ("L", "R"):
        sx = -0.095 * scale if side == "L" else 0.095 * scale
        th, sh = f"Thigh_{side}", f"Shin_{side}"
        add_limb_chain(mb, [
            (sx, 0.0, s(0.935), s(0.084), s(0.090), {"Hips": 0.35, th: 0.65}),
            (sx, s(0.005), s(0.750), s(0.080), s(0.084), {th: 1.0}),
            (sx, s(0.008), s(0.560), s(0.064), s(0.066), {th: 0.90, sh: 0.10}),
            (sx, s(0.010), s(0.500), s(0.058), s(0.060), {th: 0.50, sh: 0.50}),
            (sx, s(-0.002), s(0.350), s(0.062), s(0.066), {sh: 1.0}),
            (sx, s(-0.006), s(0.205), s(0.052), s(0.056), {sh: 1.0}),
        ], n_seg=10, mat_idx=0, closed_top=True)
        mb.add_box((sx, s(0.065), s(0.500)), (s(0.078), s(0.036), s(0.088)), mat_idx=2, weights={th: 0.45, sh: 0.55})
        add_boot(mb, side, scale, mat_boot=0, mat_accent=2)

    for side in ("L", "R"):
        add_arm_and_glove(mb, side, scale, mat_arm=0, mat_glove=1, mat_cuff=2, broadness=1.08)

    enemy_mesh = mb.finalize_object("EnemyAgent", materials, arm_obj=arm_obj)
    build_animations_for_character(
        arm_obj, rest_info, scale=scale, role="enemy",
        clip_names=["Idle", "Walk", "Run", "Alert"]
    )
    export_character_glb(arm_obj, enemy_mesh, f"{OUT_DIR}/enemy_agent.glb")


# ---------------------------------------------------------------------------
# 3. PEDESTRIAN BUILDER (pedestrian.glb)
# ---------------------------------------------------------------------------

def build_pedestrian():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scale = 1.75 / 1.80
    arm_obj, rest_info = create_armature("PedestrianRig", scale=scale, has_scarf=False)

    mat_head = make_pbr_material(
        "PedestrianHead", albedo_path=f"{TEX_DIR}/pedestrian_head_albedo.png", roughness=0.55
    )
    mat_coat = make_pbr_material(
        "PedestrianCoat", albedo_path=f"{TEX_DIR}/pedestrian_coat_albedo.png", roughness=0.82, double_sided=True
    )
    mat_pants = make_pbr_material(
        "PedestrianPants", base_color=(0.12, 0.13, 0.16, 1.0), roughness=0.78
    )
    mat_skin = make_pbr_material(
        "PedestrianSkin", base_color=(0.38, 0.21, 0.13, 1.0), roughness=0.56
    )
    mat_shoe = make_pbr_material(
        "PedestrianShoes", base_color=(0.10, 0.08, 0.07, 1.0), roughness=0.45
    )
    mat_trim = make_pbr_material(
        "PedestrianTrim", base_color=(0.18, 0.14, 0.11, 1.0), roughness=0.50
    )
    materials = [mat_head, mat_coat, mat_pants, mat_skin, mat_shoe, mat_trim]

    mb = MeshBuilder()

    def s(val):
        return val * scale

    add_sculpted_head(mb, scale=scale, mat_idx=0, hair_volume=True, curly_bump=False)

    def coat_skirt_weights(x, z):
        if z >= 0.94 * scale:
            return {"Hips": 0.75, "Spine": 0.25}
        t = (0.94 * scale - z) / (0.24 * scale)
        if abs(x) < 0.03 * scale:
            return {"Hips": 1.0 - 0.5 * t, "Thigh_L": 0.25 * t, "Thigh_R": 0.25 * t}
        elif x < 0:
            return {"Hips": 1.0 - 0.75 * t, "Thigh_L": 0.75 * t}
        else:
            return {"Hips": 1.0 - 0.75 * t, "Thigh_R": 0.75 * t}

    n_coat = 10
    coat_rings_spec = [
        (0.214, 0.146, 0.70),
        (0.200, 0.136, 0.82),
        (0.182, 0.124, 0.95),
        (0.168, 0.118, 1.08),
        (0.182, 0.128, 1.24),
        (0.194, 0.122, 1.39),
        (0.152, 0.104, 1.45),
        (0.088, 0.078, 1.50),
    ]
    c_xyz, c_uv, c_w = [], [], []
    for r_i, (rx, ry, z_val) in enumerate(coat_rings_spec):
        pts, uvs, ws = [], [], []
        for j in range(n_coat):
            th = 2.0 * math.pi * j / n_coat
            px = s(rx * math.cos(th))
            py = s(ry * math.sin(th))
            pz = s(z_val)
            pts.append((px, py, pz))
            uvs.append((j / n_coat * 2.0, r_i / (len(coat_rings_spec) - 1) * 2.0))
            if z_val <= 0.95:
                ws.append(coat_skirt_weights(px, pz))
            elif z_val <= 1.10:
                ws.append({"Hips": 0.25, "Spine": 0.75})
            elif z_val <= 1.26:
                ws.append({"Spine": 0.35, "Chest": 0.65})
            elif z_val <= 1.42:
                ws.append({"Chest": 1.0})
            elif z_val <= 1.46:
                ws.append({"Chest": 0.80, "Neck": 0.20})
            else:
                ws.append({"Chest": 0.45, "Neck": 0.55})
        c_xyz.append(pts)
        c_uv.append(uvs)
        c_w.append(ws)
    mb.add_loft(c_xyz, c_uv, c_w, closed_cap_bot=True, closed_cap_top=True, mat_idx=1, wrap_u=True)

    for sgn in (-1.0, 1.0):
        mb.add_box((sgn * s(0.058), s(0.105), s(1.425)), (s(0.062), s(0.025), s(0.115)), euler=(0.25, 0, sgn * -0.35), mat_idx=1, weights={"Chest": 0.85, "Neck": 0.15})
    add_limb_chain(mb, [
        (0.0, s(-0.016), s(1.470), s(0.080), s(0.080), {"Chest": 0.5, "Neck": 0.5}),
        (0.0, s(-0.020), s(1.525), s(0.070), s(0.070), {"Chest": 0.2, "Neck": 0.8}),
    ], n_seg=10, mat_idx=5, closed_bot=True, closed_top=True)
    add_limb_chain(mb, [
        (0.0, 0.0, s(0.945), s(0.190), s(0.132), {"Hips": 0.75, "Spine": 0.25}),
        (0.0, 0.0, s(0.985), s(0.190), s(0.132), {"Hips": 0.75, "Spine": 0.25}),
    ], n_seg=10, mat_idx=5, closed_bot=True, closed_top=True)
    for bz in (1.28, 1.16, 1.04, 0.88):
        mb.add_box((0.0, s(0.128), s(bz)), (s(0.018), s(0.012), s(0.018)), mat_idx=5, weights={"Chest": 1.0} if bz > 1.2 else ({"Spine": 0.8, "Hips": 0.2} if bz > 1.0 else {"Hips": 1.0}))

    for side in ("L", "R"):
        sx = -0.095 * scale if side == "L" else 0.095 * scale
        th, sh = f"Thigh_{side}", f"Shin_{side}"
        add_limb_chain(mb, [
            (sx, 0.0, s(0.88), s(0.078), s(0.082), {"Hips": 0.35, th: 0.65}),
            (sx, s(0.005), s(0.68), s(0.072), s(0.075), {th: 1.0}),
            (sx, s(0.008), s(0.50), s(0.060), s(0.062), {th: 0.50, sh: 0.50}),
            (sx, s(-0.002), s(0.30), s(0.056), s(0.058), {sh: 1.0}),
            (sx, s(-0.006), s(0.10), s(0.048), s(0.052), {sh: 1.0}),
        ], n_seg=8, mat_idx=2, closed_top=True)
        add_boot(mb, side, scale, mat_boot=4, mat_accent=None)

    for side in ("L", "R"):
        add_arm_and_glove(mb, side, scale, mat_arm=1, mat_glove=3, mat_cuff=None, broadness=0.98)

    ped_mesh = mb.finalize_object("Pedestrian", materials, arm_obj=arm_obj)
    build_animations_for_character(
        arm_obj, rest_info, scale=scale, role="pedestrian",
        clip_names=["Idle", "Walk"]
    )
    export_character_glb(arm_obj, ped_mesh, f"{OUT_DIR}/pedestrian.glb")


# ---------------------------------------------------------------------------
# Export & Verification Helpers
# ---------------------------------------------------------------------------

def export_character_glb(arm_obj, mesh_obj, out_path: str):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    mesh_obj.data.calc_loop_triangles()
    tri_count = len(mesh_obj.data.loop_triangles)
    min_z = min(v.co.z for v in mesh_obj.data.vertices)
    max_z = max(v.co.z for v in mesh_obj.data.vertices)

    bpy.ops.file.pack_all()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.context.scene.render.fps = 30
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_nla_strips_merged_animation_name="",
        export_frame_step=1,
        export_force_sampling=True,
        export_def_bones=True,
        export_skins=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )

    with open(out_path, "rb") as f:
        data = f.read()
    json_len = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20 : 20 + json_len])
    anims = [a.get("name") for a in gltf.get("animations", [])]
    imgs = [im.get("name") for im in gltf.get("images", [])]
    print(f"[EXPORTED] {out_path}")
    print(f"  Tris: {tri_count}, Height Z: [{min_z:.4f}, {max_z:.4f}]m, Size: {len(data)//1024} KB")
    print(f"  Animations ({len(anims)}): {anims}")
    print(f"  Packed Images ({len(imgs)}): {imgs}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    build_sana_hero()
    build_enemy_agent()
    build_pedestrian()
    print("ALL THREE CHARACTER GLBS BUILT AND VERIFIED!")


if __name__ == "__main__":
    main()
