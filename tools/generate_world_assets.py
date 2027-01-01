#!/usr/bin/env python3
"""
Blender worker script: builds all 7 SANA PEARL world .glb assets using pre-generated textures,
inspects GLB outputs, and renders 8 Cycles CPU preview panels to scratch/panels/.
"""

import json
import math
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.append(TOOLS_DIR)

from world_blender_utils import PYENV_SITE, reset_scene, inspect_glb
from world_textures import get_texture_paths
from build_landmarks import build_statue_of_liberty, build_brooklyn_bridge
from build_vehicles import build_ny_taxi, build_ny_police_car, build_helicopter
from build_props import build_sana_pearl_pickup, build_pearl_containment_case

import bpy
from mathutils import Vector

OUT_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/models/world"
SCRATCH_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch"
TEX_DIR = os.path.join(SCRATCH_DIR, "tex_tmp")
REPORT_JSON = os.path.join(SCRATCH_DIR, "world_glb_report.json")


def build_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    tex = get_texture_paths(TEX_DIR)

    targets = [
        ("statue_of_liberty.glb", lambda p: build_statue_of_liberty(p, tex)),
        ("brooklyn_bridge.glb", lambda p: build_brooklyn_bridge(p, tex)),
        ("ny_taxi.glb", lambda p: build_ny_taxi(p, tex)),
        ("ny_police_car.glb", lambda p: build_ny_police_car(p, tex)),
        ("helicopter.glb", lambda p: build_helicopter(p, tex)),
        ("sana_pearl_pickup.glb", lambda p: build_sana_pearl_pickup(p)),
        ("pearl_containment_case.glb", lambda p: build_pearl_containment_case(p, tex)),
    ]

    reports = {}
    for fname, fn in targets:
        fpath = os.path.join(OUT_DIR, fname)
        fn(fpath)
        reports[fname] = inspect_glb(fpath)

    with open(REPORT_JSON, "w") as f:
        json.dump(reports, f, indent=2)
    return reports


def _setup_studio_world(sky_rgb=(0.30, 0.48, 0.74), strength=1.1):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.view_settings.view_transform = (
        "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    )
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.15

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*sky_rgb, 1.0)
    bg.inputs["Strength"].default_value = strength

    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.95, 0.86)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(52), math.radians(15), math.radians(38))

    rim_data = bpy.data.lights.new("RimLight", type="SUN")
    rim_data.energy = 1.4
    rim_data.color = (0.72, 0.85, 1.0)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.rotation_euler = (math.radians(65), 0.0, math.radians(-140))


def _add_ground_disc(radius=10.0, color=(0.16, 0.18, 0.22, 1.0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=0.06, location=(0, 0, -0.03))
    g = bpy.context.active_object
    mat = bpy.data.materials.new("StudioGround")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.78
    g.data.materials.append(mat)
    return g


def _point_camera(cam_pos, target_pos, lens=42.0):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 1000.0
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(cam_pos)
    direction = Vector(target_pos) - Vector(cam_pos)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj
    return cam_obj


def render_panel(glb_files, cam_pos, target_pos, out_png, lens=42.0, sky_rgb=(0.24, 0.40, 0.66), ground_r=12.0, res=(480, 500), offsets=None):
    reset_scene()
    _setup_studio_world(sky_rgb=sky_rgb, strength=1.15)
    if ground_r > 0:
        _add_ground_disc(radius=ground_r)

    if offsets is None:
        offsets = [(0, 0, 0)] * len(glb_files)

    for glb_path, off in zip(glb_files, offsets):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        imported = [o for o in bpy.data.objects if o not in before]
        roots = [o for o in imported if o.parent is None]
        for r in roots:
            r.location += Vector(off)

    _point_camera(cam_pos, target_pos, lens=lens)
    scene = bpy.context.scene
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


def render_panels():
    panel_dir = os.path.join(SCRATCH_DIR, "panels")
    os.makedirs(panel_dir, exist_ok=True)

    panels_cfg = [
        {
            "glbs": [os.path.join(OUT_DIR, "statue_of_liberty.glb")],
            "cam": (34.0, 54.0, 25.0),
            "target": (0.0, 0.0, 22.5),
            "lens": 40.0,
            "sky": (0.28, 0.52, 0.84),
            "ground": 22.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "brooklyn_bridge.glb")],
            "cam": (90.0, 82.0, 36.0),
            "target": (0.0, 0.0, 18.0),
            "lens": 36.0,
            "sky": (0.28, 0.52, 0.84),
            "ground": 0.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "ny_taxi.glb")],
            "cam": (3.9, 4.1, 1.80),
            "target": (0.0, 0.0, 0.72),
            "lens": 46.0,
            "sky": (0.22, 0.34, 0.52),
            "ground": 8.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "ny_police_car.glb")],
            "cam": (-4.0, 4.2, 1.85),
            "target": (0.0, 0.0, 0.75),
            "lens": 46.0,
            "sky": (0.16, 0.24, 0.38),
            "ground": 8.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "helicopter.glb")],
            "cam": (-7.8, 7.6, 3.8),
            "target": (0.0, -0.5, 1.6),
            "lens": 38.0,
            "sky": (0.24, 0.44, 0.72),
            "ground": 12.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "sana_pearl_pickup.glb")],
            "cam": (0.85, 0.95, 0.65),
            "target": (0.0, 0.0, 0.40),
            "lens": 50.0,
            "sky": (0.08, 0.11, 0.18),
            "ground": 2.0,
        },
        {
            "glbs": [os.path.join(OUT_DIR, "pearl_containment_case.glb")],
            "cam": (1.25, 1.45, 1.15),
            "target": (0.0, 0.05, 0.65),
            "lens": 46.0,
            "sky": (0.08, 0.11, 0.18),
            "ground": 3.0,
        },
        {
            "glbs": [
                os.path.join(OUT_DIR, "ny_taxi.glb"),
                os.path.join(OUT_DIR, "ny_police_car.glb"),
                os.path.join(OUT_DIR, "pearl_containment_case.glb"),
                os.path.join(OUT_DIR, "sana_pearl_pickup.glb"),
            ],
            "offsets": [(-2.6, 0.0, 0.0), (2.6, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.68)],
            "cam": (4.2, 7.6, 2.8),
            "target": (0.0, 0.0, 0.85),
            "lens": 40.0,
            "sky": (0.14, 0.20, 0.30),
            "ground": 12.0,
        },
    ]

    for idx, cfg in enumerate(panels_cfg):
        p_png = os.path.join(panel_dir, f"panel_{idx}.png")
        render_panel(
            cfg["glbs"],
            cfg["cam"],
            cfg["target"],
            p_png,
            lens=cfg["lens"],
            sky_rgb=cfg["sky"],
            ground_r=cfg["ground"],
            res=(480, 500),
            offsets=cfg.get("offsets"),
        )


if __name__ == "__main__":
    reports = build_all()
    print("=== EXPORTED GLB REPORT ===")
    print(json.dumps(reports, indent=2))
    render_panels()
