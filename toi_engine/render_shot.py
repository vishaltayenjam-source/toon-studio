#!/usr/bin/env python3
"""Render individual 12fps animated toon shots from timeline.json using zero-armature toi_engine."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toi_engine.camera import make_camera, set_camera_shot
from toi_engine.character import apply_pose, build_character, set_expression, set_watch_color
from toi_engine.sets import build_set
from toi_engine.shader import configure_eevee_standard


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Render animated episode shots from timeline.json")
    p.add_argument("--episode", default="episodes/ep01_8min")
    p.add_argument("--out_dir", default="/tmp/ep01_clips")
    p.add_argument("--beats", default="all", help="Comma-separated beat IDs or 'all'")
    p.add_argument("--res", type=int, default=1080, choices=[540, 1080])
    p.add_argument("--fps", type=int, default=12)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--skip_cutaways", action="store_true", help="Skip beats with 2D cutaways (handled by assemble.py)")
    p.add_argument("--skip_existing", action="store_true", help="Skip beats whose output MP4 already exists")
    p.add_argument("--max_sec", type=float, default=0.0, help="Optional cap per beat for quick test renders")
    return p.parse_args(argv)


def _watch_hex_for_beat(b):
    hud = (b.get("hud") or "").upper()
    if "100 G" in hud or "50 G" in hud or "ALERT" in hud or "RED" in hud or "SHORTFALL" in hud or "10 G" in hud and b["act"] in (1, 5):
        return "#EF4444"
    if "0.1 G" in hud or "MOON" in hud or "6.2 KG" in hud:
        return "#34D399"
    if "10 G" in hud or "620 KG" in hud:
        return "#F5B841"
    if b["character"] == "dad":
        return "#F5B841"
    return "#3B82F6"


def _shot_recipe(b):
    """Map each beat's set, shot_type, character, and expression to director-grade staging + motion."""
    st = b["shot_type"]
    set_name = b["set"]
    act = b["act"]
    bid = b["id"]
    cracked = (
        bid in ("b01", "b02", "b14", "b15", "b31", "b32", "b33", "b34", "b35", "b36", "b37", "b38")
        or (set_name == "city_bridge" and act >= 6)
    )
    night = bid in ("b35", "b36")
    fridge_lifted = bid in ("b37", "b38")

    # Base camera & actors per set + shot_type
    if set_name == "bedroom":
        if st in ("close_snap_zoom", "close_button"):
            cam0, cam1 = (0.32, -2.55, 1.15), (0.28, -1.96, 1.10)
            tgt0, tgt1 = (-0.04, 0.0, 1.00), (-0.06, 0.0, 1.06)
            lens, fstop = 42.0, 2.4
            actors = [("leo", (0.0, 0.0, -0.04 if bid == "b01" else 0.0), -8.0, "crush" if bid == "b01" else "inspect")]
        elif st == "close_face":
            cam0, cam1 = (0.30, -2.28, 1.12), (0.26, -1.94, 1.12)
            tgt0, tgt1 = (-0.06, 0.0, 1.06), (-0.06, 0.0, 1.08)
            lens, fstop = 40.0, 2.4
            actors = [("leo", (0.0, 0.0, 0.0), -8.0, "smug_watch")]
        elif st in ("callback_frame", "two_shot_warm"):
            cam0, cam1 = (0.50, -3.65, 1.02), (0.40, -3.22, 0.98)
            tgt0, tgt1 = (0.05, 0.25, 0.78), (0.05, 0.25, 0.78)
            lens, fstop = 36.0, 3.0
            actors = [
                ("dad", (0.68, 0.15, 0.0), 18.0, "warm_care"),
                ("leo", (-0.38, 0.0, 0.0), -16.0, "tired_smile"),
            ]
        elif st == "montage_panel":
            cam0, cam1 = (1.18, -3.25, 1.24), (0.98, -2.95, 1.16)
            tgt0, tgt1 = (0.0, 0.05, 0.56), (0.0, 0.05, 0.58)
            lens, fstop = 36.0, 3.8
            actors = [("leo", (0.0, 0.0, -0.05), -6.0, "crush")]
        else:  # medium_establish / medium_reveal
            cam0, cam1 = (0.62, -3.90, 1.06), (0.46, -3.45, 1.02)
            tgt0, tgt1 = (0.05, 0.35, 0.78), (0.02, 0.25, 0.80)
            lens, fstop = 38.0, 3.8
            actors = [("leo", (-0.08, 0.0, 0.14 if bid == "b19" else 0.0), -10.0, "float" if bid == "b19" else "idle")]

    elif set_name == "kitchen":
        if st == "easter_egg_insert":
            cam0, cam1 = (0.40, -2.85, 1.08), (0.28, -2.35, 1.06)
            tgt0, tgt1 = (0.22, 0.68, 0.90), (0.26, 0.72, 0.92)
            lens, fstop = 42.0, 2.8
            actors = [("dad", (0.35, 0.72, 0.0), -14.0, "dad_hold")]
        elif st in ("twist_reveal", "button_outro"):
            cam0, cam1 = (0.42, -4.15, 1.08), (0.32, -3.65, 1.06)
            tgt0, tgt1 = (0.42, 0.65, 0.88), (0.48, 0.72, 0.92)
            lens, fstop = 34.0, 3.4
            actors = [
                ("dad", (1.02, 1.15, 0.0), 12.0, "dad_fridge"),
                ("leo", (-0.95, 0.0, 0.0), -26.0, "shock_hands"),
            ]
        elif bid == "b15":
            cam0, cam1 = (0.82, -3.35, 1.18), (0.62, -2.95, 1.12)
            tgt0, tgt1 = (0.0, 0.15, 0.62), (0.0, 0.10, 0.60)
            lens, fstop = 36.0, 3.4
            actors = [("leo", (0.10, 0.05, -0.06), -8.0, "crush")]
        else:
            cam0, cam1 = (0.45, -3.85, 1.04), (0.25, -3.45, 1.00)
            tgt0, tgt1 = (-0.15, 0.55, 0.82), (-0.18, 0.50, 0.84)
            lens, fstop = 34.0, 3.6
            actors = [
                ("dad", (0.35, 0.72, 0.0), -14.0, "dad_hold"),
                ("leo", (-0.95, -0.05, 0.24), -24.0, "float"),
            ]

    elif set_name == "school_gym":
        if st in ("close_bored", "close_face"):
            cam0, cam1 = (-0.28, -3.20, 1.04), (-0.22, -2.78, 1.04)
            tgt0, tgt1 = (0.08, 0.15, 0.94), (0.12, 0.25, 0.96)
            lens, fstop = 36.0, 2.5
            actors = [
                ("leo", (-0.30, -0.65, 0.0), -8.0, "bored_stand"),
                ("marco", (0.75, 1.25, 0.0), 16.0, "shock_hands"),
            ]
        elif st in ("medium_flex", "low_hero_intro"):
            cam0, cam1 = (0.35, -3.45, 0.92), (0.22, -2.95, 0.98)
            tgt0, tgt1 = (0.55, 0.20, 0.92), (0.65, 0.10, 0.96)
            lens, fstop = 36.0, 2.8
            actors = [
                ("marco", (0.72, -0.05, 0.0), 16.0, "marco_flex"),
                ("leo", (-0.82, 0.55, 0.0), -18.0, "idle"),
            ]
        elif st in ("whip_payoff", "pivot_cliffhanger"):
            cam0, cam1 = (-0.15, -3.85, 1.02), (-0.32, -3.15, 1.08)
            tgt0, tgt1 = (0.15, 0.15, 0.88), (0.0, 0.05, 0.96)
            lens, fstop = 34.0, 3.0
            actors = [
                ("leo", (-0.18, -0.25, 0.0), -8.0, "wave_win" if st == "whip_payoff" else "shock_hands"),
                ("marco", (0.95, 0.95, 0.0), 18.0, "shock_hands"),
            ]
        else:
            cam0, cam1 = (-0.42, -4.15, 1.08), (-0.25, -3.75, 1.04)
            tgt0, tgt1 = (0.15, 0.45, 0.86), (0.10, 0.35, 0.86)
            lens, fstop = 34.0, 3.8
            actors = [
                ("marco", (0.78, -0.05, 0.0), 22.0, "marco_flex"),
                ("leo", (-0.78, 0.15, 0.0), -18.0, "shock_hands" if b["expression"] == "shocked" else "idle"),
            ]

    else:  # city_bridge
        if st in ("silent_drop", "macro_tension"):
            cam0, cam1 = (-0.85, -2.55, 1.12), (-0.52, -2.02, 1.06)
            tgt0, tgt1 = (-0.18, -0.10, 0.92), (-0.15, -0.12, 0.96)
            lens, fstop = 42.0, 2.4
            actors = [("leo", (-0.20, -0.15, -0.02), -14.0, "brace")]
        elif st == "top_down_collapse":
            cam0, cam1 = (-1.15, -2.85, 2.35), (-1.45, -3.65, 2.75)
            tgt0, tgt1 = (-0.20, -0.10, 0.45), (0.10, 0.15, 0.50)
            lens, fstop = 32.0, 4.0
            actors = [
                ("leo", (-0.22, -0.15, -0.05), -18.0, "crush"),
                ("marco", (-1.05, -0.35, 0.0), -30.0, "tired_smile"),
            ]
        elif st == "tracking_run":
            cam0, cam1 = (-1.85, -3.95, 1.12), (0.65, -3.95, 1.08)
            tgt0, tgt1 = (-0.55, 0.0, 0.85), (0.35, 0.0, 0.85)
            lens, fstop = 36.0, 3.6
            actors = [("leo", (-0.25, 0.0, 0.0), -72.0, "run")]
        else:
            cam0, cam1 = (-2.45, -4.85, 1.36), (-2.05, -4.35, 1.24)
            tgt0, tgt1 = (0.85, 1.15, 0.88), (0.75, 1.05, 0.86)
            lens, fstop = 30.0, 4.5
            actors = [
                ("leo", (-0.25, -0.15, -0.04 if cracked else 0.0), -22.0, "brace"),
                ("marco", (-1.15, -0.45, 0.0), -34.0, "brace_help"),
            ]

    return {
        "set": set_name,
        "cracked": cracked,
        "night": night,
        "fridge_lifted": fridge_lifted,
        "cam0": cam0, "cam1": cam1,
        "tgt0": tgt0, "tgt1": tgt1,
        "lens": lens, "fstop": fstop,
        "actors": actors,
    }


def _pose_at(role, t, base_loc):
    """Smooth lively procedural motion at normalized beat time t in [0, 1] — zero static slides!"""
    s1 = math.sin(t * 2.0 * math.pi * 1.5)
    s2 = math.sin(t * 2.0 * math.pi * 3.0)
    bx, by, bz = base_loc

    if role == "crush":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.10 + 0.02 * s1, 1.10 + 0.02 * s1, 0.84 - 0.02 * s1),
            "torso_rot": (16.0 + 3.0 * s1, 0.0, 0.0),
            "head_rot": (-14.0 - 2.0 * s1, 0.0, 3.0 * s1),
            "shoulder_l": (-22.0 + 6.0 * s1, 0.0, 52.0),
            "shoulder_r": (-22.0 + 6.0 * s1, 0.0, -52.0),
            "hip_l": (-28.0, 0.0, 8.0), "knee_l": (52.0, 0.0, 0.0),
            "hip_r": (-28.0, 0.0, -8.0), "knee_r": (52.0, 0.0, 0.0),
        }
    if role == "float":
        return {
            "root_loc": (bx, by, bz + 0.09 * math.sin(t * 2.0 * math.pi * 1.2)),
            "torso_rot": (4.0 * s1, 3.0 * s1, 0.0),
            "head_rot": (-4.0 * s1, 0.0, 5.0 * s1),
            "shoulder_l": (-18.0 + 10.0 * s1, 0.0, 30.0 + 6.0 * s1),
            "shoulder_r": (-18.0 - 10.0 * s1, 0.0, -30.0 - 6.0 * s1),
            "hip_l": (16.0 + 8.0 * s1, 0.0, 0.0),
            "hip_r": (-16.0 - 8.0 * s1, 0.0, 0.0),
        }
    if role == "smug_watch":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.0 + 0.01 * s1, 1.0 + 0.01 * s1, 1.0 - 0.01 * s1),
            "head_rot": (3.0 + 2.5 * s1, 0.0, -6.0 + 3.0 * s1),
            "shoulder_l": (-40.0 + 6.0 * s1, -8.0, 18.0),
            "elbow_l": (-32.0 + 5.0 * s1, 0.0, 0.0),
            "shoulder_r": (-6.0, 0.0, -14.0 + 4.0 * s1),
        }
    if role == "bored_stand":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.0 + 0.012 * s1, 1.0 + 0.012 * s1, 1.0 - 0.012 * s1),
            "head_rot": (3.0 + 2.0 * s1, 0.0, 8.0 * math.cos(t * 3.14)),
            "shoulder_l": (-16.0, 0.0, 26.0 + 4.0 * s1),
            "shoulder_r": (-8.0, 0.0, -14.0 - 3.0 * s1),
        }
    if role == "wave_win":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.0 + 0.015 * s1, 1.0 + 0.015 * s1, 1.0 - 0.015 * s1),
            "shoulder_r": (-24.0, 0.0, -76.0 + 14.0 * s2),
            "elbow_r": (-28.0, 0.0, 22.0 * s2),
            "shoulder_l": (-14.0, 0.0, 18.0),
            "head_rot": (2.0 * s1, 0.0, -5.0),
        }
    if role == "marco_flex":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.0 + 0.015 * s1, 1.0 + 0.015 * s1, 1.0 - 0.015 * s1),
            "shoulder_r": (-35.0 + 8.0 * s2, 0.0, -34.0 + 8.0 * s1),
            "elbow_r": (-28.0, 0.0, 0.0),
            "shoulder_l": (-12.0, 0.0, 22.0),
            "head_rot": (-3.0 * s1, 0.0, 4.0 * s1),
        }
    if role == "shock_hands":
        return {
            "root_loc": (bx, by, bz),
            "root_scale": (1.03 + 0.015 * s2, 1.03 + 0.015 * s2, 0.96 - 0.015 * s2),
            "shoulder_l": (-28.0 + 10.0 * s2, 0.0, 42.0),
            "shoulder_r": (-28.0 - 10.0 * s2, 0.0, -42.0),
            "head_rot": (-4.0, 0.0, 4.0 * s2),
        }
    if role in ("brace", "brace_help"):
        shake = 0.025 * math.sin(t * 2.0 * math.pi * 6.0)
        return {
            "root_loc": (bx + shake, by, bz),
            "root_scale": (1.08, 1.08, 0.90),
            "torso_rot": (-14.0 + 2.0 * s2, 0.0, -6.0),
            "shoulder_l": (-70.0 + 4.0 * s2, 0.0, 24.0),
            "shoulder_r": (-66.0 + 4.0 * s2, 0.0, -16.0),
            "hip_l": (-18.0, 0.0, 0.0),
            "hip_r": (16.0, 0.0, 0.0),
        }
    if role == "run":
        sw = 34.0 * math.sin(t * 2.0 * math.pi * 3.5)
        return {
            "root_loc": (bx + t * 1.4, by, bz + abs(math.sin(t * 2.0 * math.pi * 3.5)) * 0.07),
            "torso_rot": (12.0, 0.0, 0.0),
            "shoulder_l": (sw, 0.0, 12.0),
            "shoulder_r": (-sw, 0.0, -12.0),
            "hip_l": (-sw, 0.0, 0.0),
            "knee_l": (max(0.0, sw * 0.9), 0.0, 0.0),
            "hip_r": (sw, 0.0, 0.0),
            "knee_r": (max(0.0, -sw * 0.9), 0.0, 0.0),
        }
    if role == "dad_fridge":
        return {
            "root_loc": (bx, by, bz),
            "shoulder_l": (-46.0 + 5.0 * s1, -12.0, 26.0),
            "elbow_l": (-34.0, 0.0, 0.0),
            "hip_r": (-28.0 + 4.0 * s1, 0.0, -12.0),
            "knee_r": (20.0, 0.0, 0.0),
            "head_rot": (2.0 * s1, 0.0, 4.0 * s1),
        }
    if role == "dad_hold":
        return {
            "root_loc": (bx, by, bz),
            "shoulder_l": (-22.0 + 5.0 * s1, 0.0, 16.0),
            "elbow_l": (-28.0, 0.0, 0.0),
            "head_rot": (2.0 * s1, 0.0, -4.0),
        }
    if role in ("warm_care", "tired_smile"):
        return {
            "root_loc": (bx, by, bz),
            "torso_rot": (10.0 + 2.0 * s1, 0.0, 0.0),
            "shoulder_r": (-34.0 + 6.0 * s1, 0.0, -12.0),
            "head_rot": (3.0 + 2.0 * s1, 0.0, 0.0),
        }
    # idle / inspect
    return {
        "root_loc": (bx, by, bz),
        "root_scale": (1.0 + 0.014 * s1, 1.0 + 0.014 * s1, 1.0 - 0.014 * s1),
        "shoulder_l": (-14.0 + 5.0 * s1, 0.0, 18.0 + 4.0 * s1),
        "shoulder_r": (-8.0 - 5.0 * s1, 0.0, -14.0 - 4.0 * s1),
        "head_rot": (2.0 * s1, 0.0, 4.0 * math.cos(t * math.pi)),
    }


_NIGHT_SWAP_MATS = (
    "Mat_WinWood", "Mat_Curtain", "Mat_WinView",
    "Mat_Shade", "Mat_ClockSc", "Mat_WallBed", "Mat_WallBedSide",
)


def _clear_scene_keep_shaders(scene, drop_mats=()):
    """Remove scene objects/collections/meshes/lights/cameras while keeping compiled GPU shaders warm."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for block in list(pool):
            if block.users == 0:
                pool.remove(block)
    for mname in drop_mats:
        mat = bpy.data.materials.get(mname)
        if mat is not None:
            bpy.data.materials.remove(mat, do_unlink=True)


def render_beat(beat, ep_dir, out_dir, res_x, res_y, fps, samples, max_sec=0.0, first_beat=True, prev_night=None):
    bid = beat["id"]
    dur = beat["audio_dur_sec"] + beat.get("pre_pause_sec", 0.16)
    if max_sec > 0.0:
        dur = min(dur, max_sec)
    n_frames = max(6, int(round(dur * fps)))

    clip_mp4 = out_dir / f"{bid}.mp4"
    frames_dir = out_dir / f"_frames_{bid}"
    frames_dir.mkdir(parents=True, exist_ok=True)

    recipe = _shot_recipe(beat)
    faces_dir = ep_dir / "assets" / "faces"

    if first_beat:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
    else:
        scene = bpy.context.scene
        drop = _NIGHT_SWAP_MATS if (recipe["set"] == "bedroom" and recipe["night"] != prev_night) else ()
        _clear_scene_keep_shaders(scene, drop_mats=drop)

    configure_eevee_standard(scene, res_x=res_x, res_y=res_y, fps=fps, samples=samples)
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    build_set(
        recipe["set"], scene,
        cracked=recipe["cracked"],
        night=recipe["night"],
        fridge_lifted=recipe["fridge_lifted"],
    )
    cam_obj, tgt = make_camera(scene, recipe["cam0"], recipe["tgt0"], lens=recipe["lens"])

    watch_hex = _watch_hex_for_beat(beat)
    rig_entries = []
    for idx, (char_id, loc, yaw, role) in enumerate(recipe["actors"]):
        expr = beat["expression"] if idx == 0 else ("shocked" if char_id == "marco" and beat["act"] == 4 else "warm")
        if char_id == "leo" and idx == 1 and beat["act"] == 1:
            expr = "grin"
        char_scale = 1.08 if char_id == "dad" else (1.06 if char_id == "marco" else 1.0)
        p = build_character(
            char_id=char_id,
            face_png_path=str(faces_dir / f"{expr}.png"),
            style=char_id,
            with_watch=(char_id in ("leo", "dad")),
            watch_color=watch_hex if char_id == "leo" else "#F5B841",
            location=loc,
            yaw_deg=yaw,
            scale=char_scale,
        )
        # Explicitly refresh cached materials across warm beats!
        if char_id in ("leo", "dad"):
            set_watch_color(p, watch_hex if char_id == "leo" else "#F5B841")
        set_expression(p, str(faces_dir / f"{expr}.png"))
        rig_entries.append((p, loc, role, expr, char_scale))

    cam_obj.data.dof.use_dof = True
    cam_obj.data.dof.focus_object = rig_entries[0][0]["head"]
    cam_obj.data.dof.aperture_fstop = recipe["fstop"]

    blink_png = str(faces_dir / "blink.png")
    c0, c1 = recipe["cam0"], recipe["cam1"]
    t0, t1 = recipe["tgt0"], recipe["tgt1"]

    import time
    t_start = time.monotonic()
    warm_times = []
    for fi in range(n_frames):
        t = fi / max(1, n_frames - 1)
        ease = t * t * (3.0 - 2.0 * t)
        # Subtle screen-shake on 100 G / 10 G impact beats!
        shake = 0.0
        if bid in ("b01", "b31") and t < 0.25:
            shake = 0.045 * (1.0 - t / 0.25) * math.sin(fi * 2.4)
        cam_loc = (
            c0[0] + (c1[0] - c0[0]) * ease + shake,
            c0[1] + (c1[1] - c0[1]) * ease,
            c0[2] + (c1[2] - c0[2]) * ease + shake * 0.6,
        )
        tgt_loc = (
            t0[0] + (t1[0] - t0[0]) * ease,
            t0[1] + (t1[1] - t0[1]) * ease,
            t0[2] + (t1[2] - t0[2]) * ease,
        )
        set_camera_shot(cam_obj, tgt, cam_loc, tgt_loc, lens=recipe["lens"])

        for p, loc, role, base_expr, char_scale in rig_entries:
            pose = dict(_pose_at(role, t, loc))
            if "root_scale" in pose:
                sx, sy, sz = pose["root_scale"]
                pose["root_scale"] = (sx * char_scale, sy * char_scale, sz * char_scale)
            apply_pose(p, pose)
            # Natural cartoon blink every ~3 seconds for 2 frames (skip strained/shocked)
            if base_expr not in ("shocked", "strained", "blink", "warm", "wink") and (fi % 36 in (14, 15)):
                set_expression(p, blink_png)
            else:
                set_expression(p, str(faces_dir / f"{base_expr}.png"))

        t_f0 = time.monotonic()
        scene.render.filepath = str(frames_dir / f"f_{fi:04d}.png")
        bpy.ops.render.render(write_still=True)
        dt_f = time.monotonic() - t_f0
        if fi in (1, 2):
            warm_times.append(dt_f)
        if first_beat and fi == 0:
            try:
                import gpu
                rname = gpu.platform.renderer_get()
                print(f"GPU_RENDERER_ACTIVE: {rname}", flush=True)
                if any(k in rname.lower() for k in ("llvmpipe", "softpipe", "swrast")):
                    raise RuntimeError(f"Software renderer detected ({rname}); aborting to save T4 units!")
            except ImportError:
                pass
        if fi in (0, 1, 2) or (fi + 1) % 12 == 0 or (fi + 1) == n_frames:
            elapsed = time.monotonic() - t_start
            spf = elapsed / (fi + 1)
            print(f"  [{bid}] frame {fi + 1}/{n_frames} (this={dt_f:.2f}s, avg={spf:.2f}s/f, total={elapsed:.1f}s)", flush=True)
        if first_beat and fi == 2 and warm_times:
            w_avg = sum(warm_times) / len(warm_times)
            if w_avg > 3.5:
                raise RuntimeError(f"Warm frame time too slow ({w_avg:.2f}s/f > 3.5s/f); aborting!")

    # Immediately stitch beat into crisp 24fps (12fps-on-2s) MP4 and free PNG disk space
    ff = subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(frames_dir / "f_%04d.png"),
            "-c:v", "libx264", "-preset", "fast", "-crf", "17",
            "-r", "24", "-pix_fmt", "yuv420p",
            str(clip_mp4),
        ],
        capture_output=True, text=True,
    )
    if ff.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed for {bid}:\n{ff.stderr[-1500:]}")
    for png in frames_dir.glob("*.png"):
        png.unlink()
    frames_dir.rmdir()
    print(f"Rendered {clip_mp4.name} ({n_frames} src frames @ {fps}fps -> {res_x}x{res_y})", flush=True)
    return clip_mp4, recipe["night"]


def main():
    args = parse_args()
    ep_dir = REPO_ROOT / args.episode
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tl = json.loads((ep_dir / "timeline.json").read_text())

    res_x, res_y = (1920, 1080) if args.res == 1080 else (960, 540)
    want = None if args.beats == "all" else {s.strip() for s in args.beats.split(",") if s.strip()}

    if tl.get("style") == "lookdev_clean":
        from toi_engine.render_lookdev import render_lookdev_episode
        render_lookdev_episode(
            tl, ep_dir, out_dir, res_x, res_y, args.fps, args.samples,
            want=want, skip_existing=args.skip_existing,
        )
        return

    # Group beats by (set, night) so compiled shaders stay maximally warm across all 31 shots!
    set_order = {"bedroom": 0, "kitchen": 1, "school_gym": 2, "city_bridge": 3}
    jobs = []
    for b in tl["beats"]:
        if want is not None and b["id"] not in want:
            continue
        if args.skip_cutaways and b.get("cutaway"):
            print(f"Skipping cutaway beat {b['id']} ({b['cutaway']})", flush=True)
            continue
        rec = _shot_recipe(b)
        jobs.append((set_order.get(rec["set"], 9), int(rec["night"]), b["id"], b))
    jobs.sort(key=lambda x: (x[0], x[1], x[2]))

    rendered = []
    first_beat = True
    prev_night = None
    for _, _, _, b in jobs:
        target_mp4 = out_dir / f"{b['id']}.mp4"
        if args.skip_existing and target_mp4.is_file() and target_mp4.stat().st_size > 10_000:
            print(f"Skipping existing {target_mp4.name} ({target_mp4.stat().st_size // 1024} KB)", flush=True)
            rendered.append(str(target_mp4))
            continue
        clip, prev_night = render_beat(
            b, ep_dir, out_dir, res_x, res_y, args.fps, args.samples, args.max_sec,
            first_beat=first_beat, prev_night=prev_night,
        )
        first_beat = False
        rendered.append(str(clip))

    print(f"ALL DONE: {len(rendered)} clips ready in {out_dir}", flush=True)


if __name__ == "__main__":
    main()
