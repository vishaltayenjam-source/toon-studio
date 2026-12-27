#!/usr/bin/env python3
"""Render 9 director-staged 540p proof shots with DOF, bold round-head TOI characters, and rich sets."""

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


def _reset_scene(res_x=960, res_y=540, samples=4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_eevee_standard(scene, res_x=res_x, res_y=res_y, fps=12, samples=samples)
    return scene


def _apply_dof(cam_obj, focus_obj, fstop=2.8):
    cam_obj.data.dof.use_dof = True
    cam_obj.data.dof.focus_object = focus_obj
    cam_obj.data.dof.aperture_fstop = fstop


def main():
    out_dir = REPO_ROOT / "episodes" / "ep01_8min" / "proof" / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    ep_dir = REPO_ROOT / "episodes" / "ep01_8min"
    faces_dir = ep_dir / "assets" / "faces"

    def fpath(expr):
        return str(faces_dir / f"{expr}.png")

    shots = [
        # 1. Establishing warm sunlit bedroom (3/4 angle, generous margins, cozy props + rug + posters + armchair)
        ("01_leo_hero_front", "bedroom", False, False, False, (0.55, -3.75, 1.05), (0.05, 0.35, 0.78), 38.0, 4.0, [
            ("leo", "happy", "#34D399", (-0.10, 0.0, 0.0), -10.0, {
                "shoulder_l": (-16.0, 0.0, 18.0),
                "shoulder_r": (-8.0, 0.0, -14.0),
            }),
        ]),
        # 2. SIGNATURE TOI FOREGROUND HERO CLOSE-UP (matches ref m1hapq — bold smug solid eyes, curved drawstrings, blurred cozy room!)
        ("02_leo_face_closeup", "bedroom", False, False, False, (0.28, -1.65, 1.08), (-0.06, 0.0, 1.00), 42.0, 2.2, [
            ("leo", "smug", "#3B82F6", (0.0, 0.0, 0.0), -8.0, {
                "shoulder_l": (-38.0, -8.0, 18.0),
                "elbow_l": (-32.0, 0.0, 0.0),
                "head_rot": (3.0, 0.0, -6.0),
            }),
        ]),
        # 3. Act 1 hook: Leo buckled onto cracked rug under 10 G with panicked wide white eyes!
        ("03_act1_10g_crush", "bedroom", True, False, False, (1.15, -3.15, 1.22), (0.0, 0.05, 0.56), 36.0, 3.8, [
            ("leo", "shocked", "#EF4444", (0.0, 0.0, -0.05), -6.0, {
                "root_scale": (1.10, 1.10, 0.84),
                "torso_rot": (16.0, 0.0, 0.0),
                "head_rot": (-14.0, 0.0, 0.0),
                "shoulder_l": (-22.0, 0.0, 52.0),
                "shoulder_r": (-22.0, 0.0, -52.0),
                "hip_l": (-28.0, 0.0, 8.0),
                "knee_l": (52.0, 0.0, 0.0),
                "hip_r": (-28.0, 0.0, -8.0),
                "knee_r": (52.0, 0.0, 0.0),
            }),
        ]),
        # 4. Act 1 Kitchen Easter egg: Dad (glasses + mustache + amber vest) calm by olive pot, Leo floating 0.1 G!
        ("04_act1_kitchen_dad", "kitchen", False, False, False, (0.35, -3.65, 1.02), (-0.15, 0.55, 0.82), 34.0, 3.6, [
            ("dad", "warm", "#F5B841", (0.35, 0.72, 0.0), -14.0, {
                "shoulder_l": (-24.0, 0.0, 18.0),
                "elbow_l": (-30.0, 0.0, 0.0),
            }),
            ("leo", "grin", "#34D399", (-0.95, -0.05, 0.24), -24.0, {
                "hip_l": (16.0, 0.0, 0.0),
                "hip_r": (-18.0, 0.0, 0.0),
                "shoulder_l": (-18.0, 0.0, 32.0),
                "shoulder_r": (-18.0, 0.0, -32.0),
            }),
        ]),
        # 5. Act 2 School Gym Rival Marco laughing + scoreboard + lockers + sled!
        ("05_act2_gym_marco", "school_gym", False, False, False, (-0.35, -3.95, 1.06), (0.15, 0.45, 0.86), 34.0, 3.8, [
            ("marco", "laugh", "#EF4444", (0.78, -0.05, 0.0), 22.0, {
                "shoulder_r": (-35.0, 0.0, -32.0),
                "elbow_r": (-28.0, 0.0, 0.0),
            }),
            ("leo", "shocked", "#34D399", (-0.78, 0.15, 0.0), -18.0, {
                "shoulder_l": (-10.0, 0.0, 36.0),
                "shoulder_r": (-10.0, 0.0, -36.0),
            }),
        ]),
        # 6. Act 4 Payoff (TOI foreground rule!): bored smug Leo right beside camera, shocked Marco blurred behind!
        ("06_act4_sled_bored", "school_gym", False, False, False, (-0.25, -2.55, 0.96), (0.12, 0.25, 0.88), 38.0, 2.5, [
            ("leo", "bored", "#3B82F6", (-0.30, -0.65, 0.0), -8.0, {
                "shoulder_l": (-16.0, 0.0, 26.0),
                "head_rot": (3.0, 0.0, 8.0),
            }),
            ("marco", "shocked", "#EF4444", (0.75, 1.25, 0.0), 16.0, {
                "shoulder_l": (-42.0, 0.0, 48.0),
                "shoulder_r": (-42.0, 0.0, -48.0),
            }),
        ]),
        # 7. Act 6 Bridge Climax: Dutch-angle stormy sky, yellow bus tilted over edge, Leo & Marco inside crater!
        ("07_act6_bridge_100g", "city_bridge", True, False, False, (-2.35, -4.65, 1.32), (0.85, 1.15, 0.88), 30.0, 4.5, [
            ("leo", "strained", "#EF4444", (-0.25, -0.15, -0.04), -22.0, {
                "root_scale": (1.08, 1.08, 0.90),
                "torso_rot": (-14.0, 0.0, -8.0),
                "shoulder_l": (-72.0, 0.0, 26.0),
                "shoulder_r": (-68.0, 0.0, -18.0),
                "hip_l": (-18.0, 0.0, 0.0),
                "hip_r": (16.0, 0.0, 0.0),
            }),
            ("marco", "determined", "#3B82F6", (-1.15, -0.45, 0.0), -34.0, {
                "torso_rot": (-16.0, 0.0, 0.0),
                "shoulder_l": (-62.0, 0.0, 12.0),
                "shoulder_r": (-62.0, 0.0, -12.0),
            }),
        ]),
        # 8. Act 7 Midnight Callback: 11:58 PM clock, crescent moon window, warm lamp glow, Dad & Leo close!
        ("08_act7_midnight", "bedroom", True, True, False, (0.45, -3.35, 0.98), (0.05, 0.25, 0.74), 36.0, 3.0, [
            ("dad", "calm", "#F5B841", (0.68, 0.15, 0.0), 34.0, {
                "torso_rot": (14.0, 0.0, 0.0),
                "shoulder_r": (-44.0, 0.0, -12.0),
            }),
            ("leo", "warm", "#3B82F6", (-0.38, 0.0, 0.0), -18.0, {
                "root_scale": (1.04, 1.04, 0.92),
                "torso_rot": (8.0, 0.0, 0.0),
            }),
        ]),
        # 9. Act 8 Twist: Dad winking calmly while casually lifting magnet-covered retro fridge!
        ("09_act8_dad_twist", "kitchen", True, False, True, (0.35, -3.95, 1.06), (0.45, 0.65, 0.90), 34.0, 3.6, [
            ("dad", "wink", "#F5B841", (1.02, 1.15, 0.0), 12.0, {
                "shoulder_l": (-46.0, -12.0, 26.0),
                "elbow_l": (-34.0, 0.0, 0.0),
                "hip_r": (-28.0, 0.0, -12.0),
                "knee_r": (20.0, 0.0, 0.0),
            }),
            ("leo", "shocked", "#34D399", (-0.95, 0.0, 0.0), -26.0, {
                "shoulder_l": (-18.0, 0.0, 42.0),
                "shoulder_r": (-18.0, 0.0, -42.0),
            }),
        ]),
    ]

    for shot_name, set_name, cracked, night, fridge_lifted, cam_loc, cam_tgt, lens, fstop, actors in shots:
        scene = _reset_scene(960, 540, samples=4)
        build_set(set_name, scene, cracked=cracked, night=night, fridge_lifted=fridge_lifted)
        cam_obj, tgt = make_camera(scene, cam_loc, cam_tgt, lens=lens)
        set_camera_shot(cam_obj, tgt, cam_loc, cam_tgt, lens=lens)

        focus_target = None
        for idx, (char_id, expr, watch_hex, loc, yaw, pose) in enumerate(actors):
            p = build_character(
                char_id=char_id,
                face_png_path=fpath(expr),
                style=char_id,
                with_watch=(char_id in ("leo", "dad")),
                watch_color=watch_hex,
                location=loc,
                yaw_deg=yaw,
                scale=1.08 if char_id == "dad" else (1.06 if char_id == "marco" else 1.0),
            )
            set_expression(p, fpath(expr))
            set_watch_color(p, watch_hex)
            apply_pose(p, pose)
            if idx == 0:
                focus_target = p["head"]

        if focus_target is not None:
            _apply_dof(cam_obj, focus_target, fstop=fstop)

        out_path = out_dir / f"{shot_name}.png"
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        print(f"Rendered v4 proof shot: {out_path.name}")


if __name__ == "__main__":
    main()
