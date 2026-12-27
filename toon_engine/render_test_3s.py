#!/usr/bin/env python3
"""Render a clean 3-second (36 frames @ 12fps) toon-3D TeenHero test in Blender 5.2 LTS EEVEE."""

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler

# Ensure repository root is importable regardless of working directory
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toon_engine.teen_hero import build_teen_hero


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Render 3-second TeenHero toon test")
    parser.add_argument("--out_dir", default="toon_engine/out_3s", help="Output directory for PNG frames")
    parser.add_argument("--res", type=int, default=540, choices=[540, 1080], help="Vertical resolution (540 or 1080)")
    return parser.parse_args(argv)


def srgb_hex_to_linear_rgba(hex_str):
    h = hex_str.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], 1.0)


def setup_render_engine(scene, res_h):
    # Runtime EEVEE check: Blender 5.2 LTS uses 'BLENDER_EEVEE', Blender 4.2-4.5 used 'BLENDER_EEVEE_NEXT'
    available = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE" in available:
        scene.render.engine = "BLENDER_EEVEE"
    elif "BLENDER_EEVEE_NEXT" in available:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    else:
        try:
            scene.render.engine = "BLENDER_EEVEE"
        except TypeError:
            scene.render.engine = "BLENDER_EEVEE_NEXT"

    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 2

    if res_h == 1080:
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080
    else:
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    scene.render.fps = 12
    scene.frame_start = 1
    scene.frame_end = 36

    # Color management: crisp toon palette without blown-out highlights
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0


def setup_world_and_lighting(scene):
    world = bpy.data.worlds.new("ToonWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.95, 0.91, 0.87, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Matte warm-cream floor plane at Z = 0.0 (#EFE6DE) catching soft shadow
    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "StageFloor"
    floor_mat = bpy.data.materials.new("Mat_StageFloor")
    floor_mat.use_nodes = True
    fnt = floor_mat.node_tree
    bsdf = fnt.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba("#EFE6DE")
        bsdf.inputs["Roughness"].default_value = 1.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.0
    floor.data.materials.append(floor_mat)

    # 1 Sun light for crisp 2-tone cel shading split
    sun_data = bpy.data.lights.new(name="KeySun", type="SUN")
    sun_data.energy = 2.0
    if hasattr(sun_data, "angle"):
        sun_data.angle = math.radians(4.0)
    sun_obj = bpy.data.objects.new(name="KeySun", object_data=sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler(
        (math.radians(42.0), math.radians(12.0), math.radians(-28.0)),
        "XYZ",
    )


def setup_camera(scene):
    target = bpy.data.objects.new("CameraTarget", None)
    target.location = (0.0, 0.0, 0.92)
    scene.collection.objects.link(target)

    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Full-body framing with ~18% margin, smooth push-in to Y = -2.95 by frame 36
    cam_obj.location = (0.32, -3.55, 1.02)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.location = (0.32, -2.95, 1.02)
    cam_obj.keyframe_insert(data_path="location", frame=36)
    return cam_obj


def _kf_bone(pb, frame, loc=None, rot_deg=None, scale=None):
    if loc is not None:
        pb.location = loc
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot_deg is not None:
        pb.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    if scale is not None:
        pb.scale = scale
        pb.keyframe_insert(data_path="scale", frame=frame)


def _kf_obj_scale(obj, frame, scale):
    obj.scale = scale
    obj.keyframe_insert(data_path="scale", frame=frame)


def _kf_obj_rot(obj, frame, rot_deg):
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def animate_hero(arm_obj, spark_obj):
    pb = arm_obj.pose.bones
    for bone_name in ("Root", "Pelvis", "Torso", "Head", "UpperArm.L", "ForeArm.L", "UpperArm.R", "ForeArm.R"):
        if bone_name in pb:
            pb[bone_name].rotation_mode = "XYZ"

    root = pb["Root"]
    torso = pb["Torso"]
    head = pb["Head"]
    u_l = pb["UpperArm.L"]
    f_l = pb["ForeArm.L"]
    u_r = pb["UpperArm.R"]
    f_r = pb["ForeArm.R"]

    # --- Frames 1-12: Natural breathing bounce on Root + subtle arm sway ---
    _kf_bone(root, 1, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))
    _kf_bone(root, 6, loc=(0.0, 0.0, 0.0), scale=(1.015, 1.015, 0.985))
    _kf_bone(root, 12, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))

    _kf_bone(torso, 1, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(torso, 6, rot_deg=(2.0, 0.0, 0.0))
    _kf_bone(torso, 12, rot_deg=(0.0, 0.0, 0.0))

    _kf_bone(head, 1, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(head, 6, rot_deg=(2.0, 0.0, -4.0))
    _kf_bone(head, 12, rot_deg=(0.0, 0.0, 2.0))

    _kf_bone(u_l, 1, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(u_l, 6, rot_deg=(0.0, 0.0, 6.0))
    _kf_bone(u_l, 12, rot_deg=(0.0, 0.0, 0.0))

    _kf_bone(u_r, 1, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(u_r, 6, rot_deg=(0.0, 0.0, -6.0))
    _kf_bone(u_r, 12, rot_deg=(0.0, 0.0, 0.0))

    _kf_bone(f_l, 1, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(f_r, 1, rot_deg=(0.0, 0.0, 0.0))

    # --- Frames 13-24: 3-frame squash crouch -> energetic pop up + ComicSpark pop ---
    _kf_bone(root, 13, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))
    _kf_bone(root, 15, loc=(0.0, 0.0, 0.0), scale=(1.07, 1.07, 0.88))
    _kf_bone(root, 18, loc=(0.0, 0.0, 0.0), scale=(0.95, 0.95, 1.08))
    _kf_bone(root, 22, loc=(0.0, 0.0, 0.0), scale=(1.02, 1.02, 0.98))
    _kf_bone(root, 24, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))

    _kf_bone(torso, 15, rot_deg=(6.0, 0.0, 0.0))
    _kf_bone(torso, 18, rot_deg=(-5.0, 0.0, 0.0))
    _kf_bone(torso, 24, rot_deg=(0.0, 0.0, 0.0))

    _kf_bone(head, 15, rot_deg=(-6.0, 0.0, 0.0))
    _kf_bone(head, 18, rot_deg=(4.0, 0.0, 5.0))
    _kf_bone(head, 24, rot_deg=(0.0, 0.0, 0.0))

    # Both UpperArm.L/R raise cleanly at shoulder pivots on pop-up
    _kf_bone(u_l, 15, rot_deg=(12.0, 0.0, 10.0))
    _kf_bone(u_l, 18, rot_deg=(-18.0, 0.0, 52.0))
    _kf_bone(u_l, 22, rot_deg=(-12.0, 0.0, 40.0))
    _kf_bone(u_l, 25, rot_deg=(0.0, 0.0, 4.0))

    _kf_bone(u_r, 15, rot_deg=(12.0, 0.0, -10.0))
    _kf_bone(u_r, 18, rot_deg=(-18.0, 0.0, -52.0))
    _kf_bone(u_r, 22, rot_deg=(-12.0, 0.0, -40.0))

    _kf_bone(f_l, 15, rot_deg=(10.0, 0.0, 0.0))
    _kf_bone(f_l, 18, rot_deg=(-22.0, 0.0, 0.0))
    _kf_bone(f_l, 25, rot_deg=(0.0, 0.0, 0.0))

    # ComicSpark pops to scale (1.1, 1.1, 1.1) on frames 16-23 then shrinks back
    _kf_obj_scale(spark_obj, 1, (0.001, 0.001, 0.001))
    _kf_obj_scale(spark_obj, 15, (0.001, 0.001, 0.001))
    _kf_obj_scale(spark_obj, 17, (1.18, 1.18, 1.18))
    _kf_obj_scale(spark_obj, 18, (1.1, 1.1, 1.1))
    _kf_obj_scale(spark_obj, 22, (1.1, 1.1, 1.1))
    _kf_obj_scale(spark_obj, 24, (0.001, 0.001, 0.001))

    _kf_obj_rot(spark_obj, 15, (0.0, -18.0, 0.0))
    _kf_obj_rot(spark_obj, 19, (0.0, 12.0, 0.0))
    _kf_obj_rot(spark_obj, 23, (0.0, -6.0, 0.0))

    # --- Frames 25-36: Settle to neutral + smooth friendly wave on UpperArm.R and ForeArm.R ---
    _kf_bone(root, 26, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))
    _kf_bone(root, 31, loc=(0.0, 0.0, 0.0), scale=(1.01, 1.01, 0.99))
    _kf_bone(root, 36, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0))

    _kf_bone(head, 26, rot_deg=(0.0, 0.0, -4.0))
    _kf_bone(head, 32, rot_deg=(2.0, 0.0, -6.0))
    _kf_bone(head, 36, rot_deg=(0.0, 0.0, -3.0))

    # Right arm lifts into a friendly wave
    _kf_bone(u_r, 26, rot_deg=(-20.0, 0.0, -68.0))
    _kf_bone(u_r, 30, rot_deg=(-22.0, 0.0, -76.0))
    _kf_bone(u_r, 34, rot_deg=(-20.0, 0.0, -68.0))
    _kf_bone(u_r, 36, rot_deg=(-22.0, 0.0, -72.0))

    # Forearm waves back and forth
    _kf_bone(f_r, 25, rot_deg=(-25.0, 0.0, 0.0))
    _kf_bone(f_r, 27, rot_deg=(-35.0, 0.0, 26.0))
    _kf_bone(f_r, 30, rot_deg=(-35.0, 0.0, -24.0))
    _kf_bone(f_r, 33, rot_deg=(-35.0, 0.0, 26.0))
    _kf_bone(f_r, 36, rot_deg=(-30.0, 0.0, -10.0))


def face_for_frame(frame):
    if frame in (6, 7):
        return "blink"
    if 13 <= frame <= 24:
        return "shocked"
    if frame >= 25:
        return "grin"
    return "happy"


def main():
    args = parse_args()
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = REPO_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    faces_dir = SCRIPT_DIR / "assets" / "faces"
    face_paths = {
        name: str(faces_dir / f"{name}.png")
        for name in ("happy", "blink", "shocked", "grin")
    }
    for name, p in face_paths.items():
        if not Path(p).is_file():
            raise FileNotFoundError(
                f"Missing face decal '{p}'. Run 'python3 toon_engine/generate_faces.py' first."
            )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    setup_render_engine(scene, args.res)
    setup_world_and_lighting(scene)
    setup_camera(scene)

    arm_obj, m_face, spark_obj = build_teen_hero(face_paths["happy"])
    animate_hero(arm_obj, spark_obj)

    face_node = m_face.node_tree.nodes.get("FaceTextureNode")
    if face_node is None:
        raise RuntimeError("FaceTextureNode not found in Mat_FaceDecal")

    face_images = {
        name: bpy.data.images.load(path, check_existing=True)
        for name, path in face_paths.items()
    }

    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        expr = face_for_frame(frame)
        face_node.image = face_images[expr]
        scene.render.filepath = str(out_dir / f"frame_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)

    print(f"Rendered {scene.frame_end - scene.frame_start + 1} frames to {out_dir}")


if __name__ == "__main__":
    main()
