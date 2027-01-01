#!/usr/bin/env python3
"""Shared Blender 4.0.2 bmesh/material/glTF export utilities for SANA PEARL world assets."""

import json
import math
import os
import struct
import sys

# Ensure pyenv numpy & PIL are visible inside Blender's Python 3.12
PYENV_SITE = "/opt/pyenv/versions/3.12.16/lib/python3.12/site-packages"
if os.path.isdir(PYENV_SITE) and PYENV_SITE not in sys.path:
    sys.path.append(PYENV_SITE)

import bpy
import bmesh
from mathutils import Vector, Matrix


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(
    name: str,
    base_color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.5,
    tex_path=None,
    emissive_color=None,
    emissive_strength=0.0,
    emissive_tex_path=None,
    alpha=1.0,
    backface_culling=True,
    clamp_uv=False,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = backface_culling
    if alpha < 0.999:
        mat.blend_method = "BLEND"
    else:
        mat.blend_method = "OPAQUE"

    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha

    loaded_imgs = {}

    def _load_tex(path):
        if path in loaded_imgs:
            return loaded_imgs[path]
        img = bpy.data.images.load(path, check_existing=True)
        img.pack()
        loaded_imgs[path] = img
        return img

    if tex_path:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = _load_tex(tex_path)
        tex_node.extension = "CLIP" if clamp_uv else "REPEAT"
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    if emissive_tex_path:
        etex_node = nt.nodes.new("ShaderNodeTexImage")
        etex_node.image = _load_tex(emissive_tex_path)
        etex_node.extension = "CLIP" if clamp_uv else "REPEAT"
        nt.links.new(etex_node.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive_strength if emissive_strength > 0 else 1.5
    elif emissive_color is not None and emissive_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emissive_color
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    return mat


def create_mesh_object(name: str, bm: bmesh.types.BMesh, materials=None, smooth=True, auto_smooth_deg=42.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if materials:
        for m in materials:
            mesh.materials.append(m)

    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(auto_smooth_deg)
    else:
        for poly in mesh.polygons:
            poly.use_smooth = False

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bm_add_box(bm, uv_layer, cx, cy, cz, sx, sy, sz, mat_idx=0, uv_rect=(0.0, 0.0, 1.0, 1.0), bevel=0.0):
    """Add an axis-aligned box with optional chamfer/bevel and clean face UV mapping."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    for v in verts:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = cz + v.co.z * sz
    faces = list({f for v in verts for f in v.link_faces})
    if bevel > 0.0:
        edges = list({e for f in faces for e in f.edges})
        b_ret = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES")
        faces = list({f for g in b_ret["faces"] for f in [g]} | {f for v in verts if v.is_valid for f in v.link_faces})

    u0, v0, u1, v1 = uv_rect
    for f in faces:
        if not f.is_valid:
            continue
        f.material_index = mat_idx
        n = f.normal
        # Project onto dominant orthogonal plane inside uv_rect
        coords = []
        for loop in f.loops:
            co = loop.vert.co
            if abs(n.z) >= abs(n.x) and abs(n.z) >= abs(n.y):
                lx = (co.x - (cx - hx)) / max(sx, 1e-5)
                ly = (co.y - (cy - hy)) / max(sy, 1e-5)
            elif abs(n.x) >= abs(n.y):
                lx = (co.y - (cy - hy)) / max(sy, 1e-5)
                ly = (co.z - (cz - hz)) / max(sz, 1e-5)
            else:
                lx = (co.x - (cx - hx)) / max(sx, 1e-5)
                ly = (co.z - (cz - hz)) / max(sz, 1e-5)
            lx = max(0.0, min(1.0, lx))
            ly = max(0.0, min(1.0, ly))
            coords.append((u0 + lx * (u1 - u0), v0 + ly * (v1 - v0)))
        for loop, uv in zip(f.loops, coords):
            loop[uv_layer].uv = uv
    return faces


def bm_add_prism(
    bm,
    uv_layer,
    p0,
    p1,
    r0,
    r1=None,
    segs=6,
    mat_idx=0,
    uv_rect=(0.0, 0.0, 1.0, 1.0),
    cap_ends=True,
    twist=0.0,
):
    """Add a tapered cylinder/prism from p0 to p1 with radius r0 -> r1."""
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        return []
    z_dir = axis.normalized()
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.95 else Vector((1, 0, 0))
    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0 = []
    ring1 = []
    for i in range(segs):
        a = (2.0 * math.pi * i) / segs + twist
        ca, sa = math.cos(a), math.sin(a)
        off0 = (x_dir * ca + y_dir * sa) * r0
        off1 = (x_dir * ca + y_dir * sa) * r1
        ring0.append(bm.verts.new(v0 + off0))
        ring1.append(bm.verts.new(v1 + off1))

    u0, uv_v0, u1, uv_v1 = uv_rect
    faces = []
    for i in range(segs):
        ni = (i + 1) % segs
        f = bm.faces.new((ring0[i], ring0[ni], ring1[ni], ring1[i]))
        f.material_index = mat_idx
        ua = u0 + (i / segs) * (u1 - u0)
        ub = u0 + ((i + 1) / segs) * (u1 - u0)
        f.loops[0][uv_layer].uv = (ua, uv_v0)
        f.loops[1][uv_layer].uv = (ub, uv_v0)
        f.loops[2][uv_layer].uv = (ub, uv_v1)
        f.loops[3][uv_layer].uv = (ua, uv_v1)
        faces.append(f)

    if cap_ends:
        f_bot = bm.faces.new(list(reversed(ring0)))
        f_bot.material_index = mat_idx
        for loop in f_bot.loops:
            loop[uv_layer].uv = ((u0 + u1) * 0.5, (uv_v0 + uv_v1) * 0.5)
        f_top = bm.faces.new(ring1)
        f_top.material_index = mat_idx
        for loop in f_top.loops:
            loop[uv_layer].uv = ((u0 + u1) * 0.5, (uv_v0 + uv_v1) * 0.5)
        faces.extend([f_bot, f_top])
    return faces


def bm_add_loft(bm, uv_layer, rings, mat_idx=0, uv_rect=(0.0, 0.0, 1.0, 1.0), cap_bottom=True, cap_top=True):
    """Loft a list of vertex coordinate rings [(x,y,z), ...] with equal ring vertex count."""
    n_rings = len(rings)
    segs = len(rings[0])
    v_rings = [[bm.verts.new(pt) for pt in r] for r in rings]
    u0, v0, u1, v1 = uv_rect
    faces = []
    for r_i in range(n_rings - 1):
        va_bot = v0 + (r_i / (n_rings - 1)) * (v1 - v0)
        va_top = v0 + ((r_i + 1) / (n_rings - 1)) * (v1 - v0)
        for s_i in range(segs):
            ns = (s_i + 1) % segs
            f = bm.faces.new((v_rings[r_i][s_i], v_rings[r_i][ns], v_rings[r_i + 1][ns], v_rings[r_i + 1][s_i]))
            f.material_index = mat_idx
            ua = u0 + (s_i / segs) * (u1 - u0)
            ub = u0 + ((s_i + 1) / segs) * (u1 - u0)
            f.loops[0][uv_layer].uv = (ua, va_bot)
            f.loops[1][uv_layer].uv = (ub, va_bot)
            f.loops[2][uv_layer].uv = (ub, va_top)
            f.loops[3][uv_layer].uv = (ua, va_top)
            faces.append(f)
    if cap_bottom:
        fb = bm.faces.new(list(reversed(v_rings[0])))
        fb.material_index = mat_idx
        for lp in fb.loops:
            lp[uv_layer].uv = ((u0 + u1) * 0.5, v0)
        faces.append(fb)
    if cap_top:
        ft = bm.faces.new(v_rings[-1])
        ft.material_index = mat_idx
        for lp in ft.loops:
            lp[uv_layer].uv = ((u0 + u1) * 0.5, v1)
        faces.append(ft)
    return faces


def bm_add_torus(bm, uv_layer, major_r, minor_r, maj_segs=20, min_segs=6, mat_idx=0, uv_rect=(0.0, 0.0, 1.0, 1.0)):
    """Add a clean torus in XY plane centered at origin."""
    rings = []
    for i in range(maj_segs):
        theta = (2.0 * math.pi * i) / maj_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(min_segs):
            phi = (2.0 * math.pi * j) / min_segs
            cp, sp = math.cos(phi), math.sin(phi)
            rr = major_r + minor_r * cp
            ring.append(bm.verts.new((rr * ct, rr * st, minor_r * sp)))
        rings.append(ring)

    u0, v0, u1, v1 = uv_rect
    faces = []
    for i in range(maj_segs):
        ni = (i + 1) % maj_segs
        ua = u0 + (i / maj_segs) * (u1 - u0)
        ub = u0 + ((i + 1) / maj_segs) * (u1 - u0)
        for j in range(min_segs):
            nj = (j + 1) % min_segs
            va = v0 + (j / min_segs) * (v1 - v0)
            vb = v0 + ((j + 1) / min_segs) * (v1 - v0)
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = mat_idx
            f.loops[0][uv_layer].uv = (ua, va)
            f.loops[1][uv_layer].uv = (ub, va)
            f.loops[2][uv_layer].uv = (ub, vb)
            f.loops[3][uv_layer].uv = (ua, vb)
            faces.append(f)
    return faces


def bm_assign_quad_uvs(face, uv_layer, u0, v0, u1, v1):
    """Assign rectangular UVs to a 4-vert face."""
    uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv


def export_glb(filepath: str, apply_modifiers=True):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        export_yup=True,
        export_apply=apply_modifiers,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_image_format="AUTO",
    )


def inspect_glb(filepath: str):
    """Parse exported GLB JSON & accessors to report exact Godot-space bounds, nodes, and triangle counts."""
    with open(filepath, "rb") as f:
        data = f.read()
    magic, version, total_len = struct.unpack("<III", data[:12])
    assert magic == 0x46546C67, f"Invalid GLB magic in {filepath}"
    chunk_len = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20 : 20 + chunk_len].decode("utf-8"))

    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    accessors = gltf.get("accessors", [])
    images = gltf.get("images", [])

    # Compute world transforms for each node
    children_map = {}
    all_children = set()
    for idx, n in enumerate(nodes):
        for c in n.get("children", []):
            children_map.setdefault(idx, []).append(c)
            all_children.add(c)
    roots = [i for i in range(len(nodes)) if i not in all_children]

    def node_mat(n):
        if "matrix" in n:
            m = n["matrix"]
            return Matrix([m[0:4], m[4:8], m[8:12], m[12:16]]).transposed()
        t = Vector(n.get("translation", [0.0, 0.0, 0.0]))
        r = n.get("rotation", [0.0, 0.0, 0.0, 1.0])  # xyzw
        s = Vector(n.get("scale", [1.0, 1.0, 1.0]))
        from mathutils import Quaternion
        q = Quaternion((r[3], r[0], r[1], r[2]))
        mat = Matrix.Translation(t) @ q.to_matrix().to_4x4()
        mat = mat @ Matrix.Diagonal((s.x, s.y, s.z, 1.0))
        return mat

    total_tris = 0
    g_min = [float("inf")] * 3
    g_max = [float("-inf")] * 3

    def traverse(idx, parent_mat):
        nonlocal total_tris
        n = nodes[idx]
        cur_mat = parent_mat @ node_mat(n)
        if "mesh" in n:
            m = meshes[n["mesh"]]
            for prim in m.get("primitives", []):
                if "indices" in prim:
                    idx_acc = accessors[prim["indices"]]
                    total_tris += idx_acc["count"] // 3
                else:
                    pos_acc = accessors[prim["attributes"]["POSITION"]]
                    total_tris += pos_acc["count"] // 3
                pos_acc = accessors[prim["attributes"]["POSITION"]]
                mn, mx = pos_acc["min"], pos_acc["max"]
                for bx in (mn[0], mx[0]):
                    for by in (mn[1], mx[1]):
                        for bz in (mn[2], mx[2]):
                            pt = cur_mat @ Vector((bx, by, bz))
                            for k in range(3):
                                g_min[k] = min(g_min[k], pt[k])
                                g_max[k] = max(g_max[k], pt[k])
        for c in n.get("children", []):
            traverse(c, cur_mat)

    for r in roots:
        traverse(r, Matrix.Identity(4))

    size = [round(g_max[k] - g_min[k], 3) for k in range(3)]
    return {
        "file": filepath,
        "size_bytes": os.path.getsize(filepath),
        "tris": total_tris,
        "min_godot": [round(v, 3) for v in g_min],
        "max_godot": [round(v, 3) for v in g_max],
        "bbox_godot": size,
        "nodes": [
            {
                "name": n.get("name"),
                "translation": [round(x, 3) for x in n.get("translation", [0, 0, 0])],
                "rotation": [round(x, 3) for x in n.get("rotation", [0, 0, 0, 1])],
                "has_mesh": "mesh" in n,
                "children": [nodes[c].get("name") for c in n.get("children", [])],
            }
            for n in nodes
        ],
        "packed_images": len(images),
        "materials": [m.get("name") for m in gltf.get("materials", [])],
    }
