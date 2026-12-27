#!/usr/bin/env python3
"""Render 9 pulled-out 540p keyframe proof shots across all 4 sets and all 3 characters in Blender 5.2 LTS EEVEE."""

import json
import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toi_engine.camera import make_camera, set_camera_shot
from toi_engine.character import apply_pose, build_character, set_expression, set_watch_color
from toi_engine.shader import configure_eevee_standard
from toi_engine.sets import build_set


def _reset_scene(res_x=960, res_y=540, samples=2):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_eevee_standard(scene, res_x=res_x, res_y=res_y, fps=12, samples=samples)
    return scene


def main():
    out_dir = REPO_ROOT / "episodes" / "ep01_8min" / "proof" / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    ep_dir = REPO_ROOT / "episodes" / "ep01_8min"
    script = json.loads((ep_dir / "script.json").read_text())
    faces_dir = ep_dir / "assets" / "faces"

    def fpath(expr):
        return str(faces_dir / f"{expr}.png")

    cast = script["cast"]

    shots = [
        # 1. Full-body hero neutral check (generous headroom, grounded Z=0 sneakers, pocket/drawstrings FRONT)
        ("01_leo_hero_front", "bedroom", False, False, False, (0.35, -4.25, 1.08), (0.0, 0.0, 0.96), 44.0, [
            ("leo", "happy", "#34D399", (0.0, 0.0, 0.0), 0.0, {}),
        ]),
        # 2. Close-up face + watch check (verifies plump skin head, zero Hair_Cap occlusion, crisp #2B1B3D ink)
        ("02_leo_face_closeup", "bedroom", False, False, False, (0.20, -1.72, 1.44), (0.0, 0.0, 1.40), 50.0, [
            ("leo", "smug", "#3B82F6", (0.0, 0.0, 0.0), 0.0, {
                "shoulder_l": (-52.0, -14.0, 18.0),
                "elbow_l": (-38.0, 0.0, 0.0),
                "head_rot": (3.0, 0.0, -6.0),
            }),
        ]),
        # 3. Act 1 hook: Leo buckled down under 10 G on cracked bedroom floor!
        ("03_act1_10g_crush", "bedroom", True, False, False, (0.95, -3.55, 1.25), (0.0, 0.0, 0.72), 40.0, [
            ("leo", "shocked", "#EF4444", (0.0, 0.0, 0.0), 0.0, {
                "root_loc": (0.0, 0.0, -0.06),
                "root_scale": (1.08, 1.08, 0.84),
                "torso_rot": (16.0, 0.0, 0.0),
                "head_rot": (-14.0, 0.0, 0.0),
                "shoulder_l": (-22.0, 0.0, 48.0),
                "shoulder_r": (-22.0, 0.0, -48.0),
                "hip_l": (-28.0, 0.0, 6.0),
                "knee_l": (50.0, 0.0, 0.0),
                "hip_r": (-28.0, 0.0, -6.0),
                "knee_r": (50.0, 0.0, 0.0),
            }),
        ]),
        # 4. Act 1 Easter egg: Kitchen with florist Dad (Arthur) + olive pot + floating 0.1 G Leo
        ("04_act1_kitchen_dad", "kitchen", False, False, False, (0.25, -4.35, 1.25), (0.15, 0.65, 0.98), 38.0, [
            ("dad", "warm", "#F5B841", (-0.15, 0.82, 0.0), -10.0, {
                "shoulder_l": (-18.0, 0.0, 16.0),
                "elbow_l": (-25.0, 0.0, 0.0),
            }),
            ("leo", "happy", "#34D399", (-1.15, 0.0, 0.24), -26.0, {
                "hip_l": (12.0, 0.0, 0.0),
                "hip_r": (-14.0, 0.0, 0.0),
            }),
        ]),
        # 5. Act 2 Rival Marco + School Gym lockers
        ("05_act2_gym_marco", "school_gym", False, False, False, (-0.15, -4.55, 1.18), (0.15, 0.4, 0.96), 38.0, [
            ("marco", "laugh", "#EF4444", (0.85, 0.0, 0.0), 22.0, {
                "shoulder_r": (-35.0, 0.0, -28.0),
                "elbow_r": (-28.0, 0.0, 0.0),
            }),
            ("leo", "shocked", "#34D399", (-0.82, 0.1, 0.0), -18.0, {
                "shoulder_l": (-10.0, 0.0, 32.0),
                "shoulder_r": (-10.0, 0.0, -32.0),
            }),
        ]),
        # 6. Act 4 Public Payoff: Leo bored next to 250 kg anchor sled!
        ("06_act4_sled_bored", "school_gym", False, False, False, (0.30, -4.65, 1.18), (0.10, 0.0, 0.92), 38.0, [
            ("leo", "bored", "#3B82F6", (-0.30, -0.05, 0.0), -8.0, {
                "shoulder_l": (-18.0, 0.0, 34.0),
                "head_rot": (4.0, 0.0, 8.0),
            }),
            ("marco", "shocked", "#EF4444", (-1.45, 0.45, 0.0), -26.0, {
                "shoulder_l": (-38.0, 0.0, 42.0),
                "shoulder_r": (-38.0, 0.0, -42.0),
            }),
        ]),
        # 7. Act 6 Climax: City Bridge + side-profile yellow bus + 100 G crater anchor!
        ("07_act6_bridge_100g", "city_bridge", True, False, False, (-2.35, -4.95, 1.50), (0.75, 1.10, 0.92), 32.0, [
            ("leo", "strained", "#EF4444", (-0.25, -0.15, -0.04), -22.0, {
                "root_scale": (1.06, 1.06, 0.90),
                "torso_rot": (-14.0, 0.0, -8.0),
                "shoulder_l": (-72.0, 0.0, 26.0),
                "shoulder_r": (-68.0, 0.0, -18.0),
                "hip_l": (-18.0, 0.0, 0.0),
                "hip_r": (16.0, 0.0, 0.0),
            }),
            ("marco", "determined", "#3B82F6", (-1.15, -0.65, 0.0), -26.0, {
                "torso_rot": (-16.0, 0.0, 0.0),
                "shoulder_l": (-62.0, 0.0, 12.0),
                "shoulder_r": (-62.0, 0.0, -12.0),
            }),
        ]),
        # 8. Act 7 Midnight Callback: 11:58 PM bedroom mirror frame + warm bedside lamp
        ("08_act7_midnight", "bedroom", True, True, False, (0.55, -4.15, 1.18), (0.0, 0.25, 0.88), 38.0, [
            ("dad", "calm", "#F5B841", (0.72, 0.15, 0.0), 32.0, {
                "torso_rot": (12.0, 0.0, 0.0),
                "shoulder_r": (-42.0, 0.0, -12.0),
            }),
            ("leo", "happy", "#3B82F6", (-0.35, 0.0, 0.0), -14.0, {
                "root_scale": (1.04, 1.04, 0.94),
                "torso_rot": (8.0, 0.0, 0.0),
            }),
        ]),
        # 9. Act 8 Twist: Dad casually lifting tilted fridge + flashing 1998 50 G band!
        ("09_act8_dad_twist", "kitchen", True, False, True, (0.45, -4.45, 1.24), (0.45, 0.60, 0.98), 36.0, [
            ("dad", "wink", "#F5B841", (1.10, 1.15, 0.0), 14.0, {
                "shoulder_l": (-48.0, -10.0, 22.0),
                "elbow_l": (-32.0, 0.0, 0.0),
                "hip_r": (-28.0, 0.0, -12.0),
                "knee_r": (20.0, 0.0, 0.0),
            }),
            ("leo", "shocked", "#34D399", (-0.85, 0.05, 0.0), -26.0, {
                "shoulder_l": (-18.0, 0.0, 38.0),
                "shoulder_r": (-18.0, 0.0, -38.0),
            }),
        ]),
    ]

    rendered = []
    for shot_name, set_name, cracked, night, fridge_lifted, cam_loc, cam_tgt, lens, actors in shots:
        scene = _reset_scene(960, 540, samples=2)
        build_set(set_name, scene, cracked=cracked, night=night, fridge_lifted=fridge_lifted)
        cam_obj, tgt = make_camera(scene, cam_loc, cam_tgt, lens=lens)
        set_camera_shot(cam_obj, tgt, cam_loc, cam_tgt, lens=lens)

        for char_id, expr, watch_hex, loc, yaw, pose in actors:
            p = build_character(
                char_id=char_id,
                palette=cast[char_id]["palette"],
                face_png_path=fpath(expr),
                style=char_id,
                with_watch=(char_id in ("leo", "dad")),
                watch_color=watch_hex,
                location=loc,
                yaw_deg=yaw,
                scale=1.08 if char_id == "dad" else (1.05 if char_id == "marco" else 1.0),
            )
            set_expression(p, fpath(expr))
            set_watch_color(p, watch_hex)
            apply_pose(p, pose)

        out_path = out_dir / f"{shot_name}.png"
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        rendered.append((out_path, shot_name))
        print(f"Rendered proof shot: {out_path.name}")

    print(f"DONE: {len(rendered)} proof frames rendered to {out_dir}")


if __name__ == "__main__":
    main()
