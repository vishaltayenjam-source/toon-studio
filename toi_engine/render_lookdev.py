"""Look-Dev v2 shot renderer (6-shot TOI-grade courtyard vertical slice, pure EMPTY pivots)."""

import math
import subprocess
import time
from pathlib import Path

import bpy

from toi_engine.acting import add_living_motion, ease_over_frames, lerp_tuple, resolve_expression
from toi_engine.camera import make_camera, set_camera_shot
from toi_engine.character import (
    apply_hand_pose,
    apply_pose,
    build_character,
    set_expression,
    set_watch_second_angle,
)
from toi_engine.sets import build_set
from toi_engine.shader import configure_eevee_standard


def _pose_seated_kei(base_loc=(0.0, 0.14, 0.0)):
    return {
        "root_loc": base_loc,
        "torso_rot": (2.0, 0.0, 0.0),
        "head_rot": (0.0, 0.0, 0.0),
        "hip_l": (-84.0, 0.0, 8.0),
        "knee_l": (84.0, 0.0, 0.0),
        "hip_r": (-84.0, 0.0, -8.0),
        "knee_r": (84.0, 0.0, 0.0),
        "shoulder_l": (-22.0, 0.0, 14.0),
        "elbow_l": (-56.0, 0.0, 0.0),
        "shoulder_r": (-22.0, 0.0, -14.0),
        "elbow_r": (-56.0, 0.0, 0.0),
        "hand_l_preset": "idle",
        "hand_r_preset": "idle",
    }


def _set_prop_pos(name, loc, rot_deg=(0.0, 0.0, 0.0)):
    obj = bpy.data.objects.get(name)
    if obj is not None:
        obj.location = loc
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)


def _setup_courtyard_actors(faces_dir, logo_path):
    """Build Kei (seated in deep green hoodie + logo + analog watch), Devon (rival), and 3 blurred extras."""
    kei = build_character(
        char_id="kei",
        face_png_path=str(faces_dir / "deadpan_flat.png"),
        style="kei",
        with_watch=True,
        location=(0.0, 0.14, 0.0),
        yaw_deg=0.0,
        scale=1.0,
        logo_png_path=str(logo_path) if logo_path else None,
    )
    devon = build_character(
        char_id="devon",
        face_png_path=str(faces_dir / "smug_smirk.png"),
        style="devon",
        with_watch=True,
        location=(0.92, -0.35, 0.0),
        yaw_deg=32.0,
        scale=1.06,
    )
    # 3 subtle distant courtyard extras for lively TOI background depth (softly blurred by f/2.2 DOF!)
    extras = []
    extra_specs = [
        ("extra_a", (-2.15, 3.85, 0.0), -18.0, ("#5E7F9E", "#3F5870")),
        ("extra_b", (1.85, 4.15, 0.0), 22.0, ("#C97C63", "#8E5240")),
        ("extra_c", (2.65, 3.90, 0.0), -30.0, ("#7C8C68", "#536044")),
    ]
    for eid, eloc, eyaw, epal in extra_specs:
        ex = build_character(
            char_id=eid,
            palette=epal,
            face_png_path=str(faces_dir / "calm.png"),
            style="extra",
            with_watch=False,
            location=eloc,
            yaw_deg=eyaw,
            scale=0.98,
        )
        extras.append((eid, ex, eloc))
    return kei, devon, extras


def _refresh_shot_materials(kei, devon, faces_dir, shot):
    set_expression(kei, str(faces_dir / f"{shot['kei_expr']}.png"))
    set_expression(devon, str(faces_dir / f"{shot['devon_expr']}.png"))


def _render_lookdev_shot(shot, idx, ep_dir, out_dir, res_x, res_y, fps, samples, first_shot=True):
    sid = shot["id"]
    n_frames = int(shot["n_frames"])
    rms_env = shot.get("rms_env") or [0.0] * n_frames
    speaker = shot.get("speaker")

    faces_dir = ep_dir / "assets" / "faces"
    logo_path = ep_dir / "assets" / "kei_logo_decal.png"
    clip_mp4 = out_dir / f"{sid}.mp4"
    frames_dir = out_dir / f"_frames_{sid}"
    frames_dir.mkdir(parents=True, exist_ok=True)

    if first_shot:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
    else:
        scene = bpy.context.scene
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for col in list(bpy.data.collections):
            bpy.data.collections.remove(col)
        for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
            for block in list(pool):
                if block.users == 0:
                    pool.remove(block)

    configure_eevee_standard(scene, res_x=res_x, res_y=res_y, fps=fps, samples=samples)
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15

    build_set("school_courtyard", scene)
    kei, devon, extras = _setup_courtyard_actors(faces_dir, logo_path)
    _refresh_shot_materials(kei, devon, faces_dir, shot)

    # Set up camera + EEVEE Depth of Field (f/2.2)
    cam_obj, tgt = make_camera(scene, (0.0, -3.5, 1.3), (0.0, 0.0, 0.9), lens=38.0)
    cam_obj.data.dof.use_dof = True
    cam_obj.data.dof.aperture_fstop = 2.2

    t_start = time.monotonic()
    warm_times = []
    st = shot["shot_type"]

    for fi in range(n_frames):
        u = fi / max(1, n_frames - 1)
        rms_val = rms_env[fi] if fi < len(rms_env) else 0.0

        # Base animated poses per exact Look-Dev v2 shot grammar
        kei_pose = _pose_seated_kei((0.0, 0.14, -0.02))
        devon_pose = {
            "root_loc": (0.92, -0.35, 0.0),
            "torso_rot": (0.0, 0.0, 0.0),
            "head_rot": (0.0, 0.0, 0.0),
            "shoulder_l": (-14.0, 0.0, 14.0),
            "elbow_l": (-20.0, 0.0, 0.0),
            "shoulder_r": (-14.0, 0.0, -14.0),
            "elbow_r": (-20.0, 0.0, 0.0),
            "hand_l_preset": "idle",
            "hand_r_preset": "idle",
        }
        kei_expr = shot["kei_expr"]
        devon_expr = shot["devon_expr"]

        if st == "wide_establishing":
            # Shot 1: Wide Establishing slow push-in; Kei calm at table (logo visible), Devon walks up
            cam_loc = lerp_tuple((0.35, -3.65, 1.38), (0.20, -3.05, 1.28), u)
            tgt_loc = lerp_tuple((0.22, -0.10, 0.96), (0.14, -0.06, 0.98), u)
            lens = 36.0
            cam_obj.data.dof.focus_object = kei["head"]
            dx = lerp_tuple((1.38,), (0.86,), ease_over_frames(fi, 2, 26))[0]
            walk_sw = 24.0 * math.sin(fi * 0.65) * (1.0 - ease_over_frames(fi, 26, 8))
            devon_pose.update({
                "root_loc": (dx, -0.32, 0.0),
                "hip_l": (walk_sw, 0.0, 0.0),
                "hip_r": (-walk_sw, 0.0, 0.0),
                "shoulder_r": (-44.0, 0.0, -12.0),
                "elbow_r": (-48.0, 0.0, 0.0),
                "hand_r_preset": "open_palm",
            })
            _set_prop_pos("RivalCup_Pivot", (dx - 0.24, -0.58, 0.86))
            _set_prop_pos("Napkin_Pivot", (-0.30, -0.56, 0.764))

        elif st == "medium_two_shot":
            # Shot 2: Devon leans in smugly, tilts/shoves cup toward Kei's notebook, articulated hand
            cam_loc = lerp_tuple((0.46, -2.52, 1.24), (0.38, -2.32, 1.22), u)
            tgt_loc = (0.30, -0.16, 1.02)
            lens = 40.0
            cam_obj.data.dof.focus_object = devon["head"]
            shove = ease_over_frames(fi, 4, 10)
            devon_pose.update({
                "root_loc": (0.78, -0.34, 0.0),
                "torso_rot": (10.0 * shove, -8.0 * shove, 10.0),
                "head_rot": (4.0, 0.0, 12.0),
                "shoulder_r": (-52.0 - 16.0 * shove, 0.0, -24.0),
                "elbow_r": (-26.0, 0.0, 0.0),
                "hand_r_preset": "point" if shove > 0.45 else "open_palm",
                "shoulder_l": (-18.0, 0.0, 22.0),
                "hand_l_preset": "idle",
            })
            cup_x = lerp_tuple((0.56,), (0.28,), shove)[0]
            _set_prop_pos("RivalCup_Pivot", (cup_x, -0.56, 0.755), (0.0, 0.0, -14.0 * shove))
            _set_prop_pos("Napkin_Pivot", (-0.30, -0.56, 0.764))

        elif st == "ots_kei":
            # Shot 3: Over-the-Shoulder past Devon's blurred foreground shoulder onto Kei's centered face
            cam_loc = lerp_tuple((1.10, -1.32, 1.26), (1.02, -1.16, 1.24), u)
            tgt_loc = (0.0, 0.14, 1.15)
            lens = 48.0
            cam_obj.data.dof.focus_object = kei["head"]
            cam_obj.data.dof.aperture_fstop = 1.8
            devon_pose.update({
                "root_loc": (0.74, -0.62, 0.0),
                "root_yaw": 152.0,
                "torso_rot": (6.0, 0.0, 0.0),
            })
            # Single deliberate slow deadpan blink mid-shot
            if 18 <= fi <= 23:
                kei_expr = "deadpan_blink"
            _set_prop_pos("RivalCup_Pivot", (0.28, -0.56, 0.755))

        elif st == "cu_kei_napkin":
            # Shot 4: Tight CU on Kei's head, green collar & chest logo; raises hand with napkin -> sets on table
            cam_loc = lerp_tuple((0.12, -1.58, 1.14), (0.06, -1.42, 1.10), u)
            tgt_loc = (0.0, 0.06, 1.00)
            lens = 50.0
            cam_obj.data.dof.focus_object = kei["head"]
            # Raise hand holding napkin (f0-f8), then set smoothly onto table (f10-f22)
            lift = ease_over_frames(fi, 0, 8)
            lower = ease_over_frames(fi, 10, 11)
            arm_h = lift * (1.0 - lower)
            kei_pose.update({
                "shoulder_r": (-34.0 - 28.0 * arm_h, 0.0, -12.0),
                "elbow_r": (-58.0 + 18.0 * lower, 0.0, 0.0),
                "hand_r_preset": "hold_napkin",
                "head_rot": (4.0 * lower, 0.0, -4.0),
            })
            nap_z = lerp_tuple((0.764,), (0.94,), arm_h)[0]
            nap_x = lerp_tuple((-0.26,), (-0.18,), lower)[0]
            _set_prop_pos("Napkin_Pivot", (nap_x, -0.50, nap_z))
            _set_prop_pos("RivalCup_Pivot", (0.28, -0.56, 0.755))
            # Push Devon out of frame
            devon_pose["root_loc"] = (1.65, -0.45, 0.0)

        elif st == "macro_watch_hud":
            # Shot 5: Extreme macro close-up of sleek black-and-silver analog wristwatch on Kei's wrist
            kei_pose.update({
                "shoulder_l": (-56.0, 0.0, 26.0),
                "elbow_l": (-62.0, 0.0, 12.0),
                "hand_l_preset": "check_watch",
            })
            apply_pose(kei, kei_pose)
            bpy.context.view_layer.update()
            wf = kei["watch_face_pivot"]
            w_world = wf.matrix_world.translation
            # Smooth micro push-in right onto the analog dial
            cam_dist = lerp_tuple((0.26,), (0.21,), u)[0]
            cam_loc = (w_world.x - 0.02, w_world.y - cam_dist, w_world.z + 0.03)
            tgt_loc = (w_world.x, w_world.y, w_world.z)
            lens = 68.0
            cam_obj.data.dof.focus_object = wf
            cam_obj.data.dof.aperture_fstop = 2.0
            # Gold second hand ticks smoothly (one crisp tick per second!)
            sec_deg = (fi / float(fps)) * 6.0 * 4.0  # readable sweep in 4.3s macro insert
            set_watch_second_angle(kei, 30.0 + sec_deg)
            devon_pose["root_loc"] = (1.90, -0.25, 0.0)

        else:  # cu_devon_reaction
            # Shot 6: Tight CU on Devon; shifts smoothly from smug_smirk to skeptical_brow
            cam_loc = lerp_tuple((0.62, -1.56, 1.38), (0.68, -1.42, 1.40), u)
            tgt_loc = (0.78, -0.35, 1.34)
            lens = 52.0
            cam_obj.data.dof.focus_object = devon["head"]
            shift = ease_over_frames(fi, 8, 8)
            devon_expr = "smug_smirk" if fi < 11 else "skeptical_brow"
            devon_pose.update({
                "root_loc": (0.78, -0.35, 0.0),
                "root_yaw": 20.0,
                "torso_rot": (-4.0 * shift, 0.0, 0.0),
                "head_rot": (-3.0 * shift, -6.0 * shift, 8.0 * shift),
                "shoulder_l": (-18.0, 0.0, 16.0),
                "hand_l_preset": "open_palm",
            })

        set_camera_shot(cam_obj, tgt, cam_loc, tgt_loc, lens=lens)

        # Layer continuous organic breathing + head drift + auto-blinks + RMS lip-sync
        kei_pose = add_living_motion(kei_pose, fi, fps=fps, phase=0.0)
        devon_pose = add_living_motion(devon_pose, fi, fps=fps, phase=1.4)
        apply_pose(kei, kei_pose)
        apply_pose(devon, devon_pose)

        for ei, (_, ex, eloc) in enumerate(extras):
            ep = add_living_motion({"root_loc": eloc}, fi, fps=fps, phase=0.9 + ei * 1.1)
            apply_pose(ex, ep)

        k_final_expr = resolve_expression(
            fi, fps, kei_expr, "kei", speaker, rms_val=rms_val, blink_offset_f=14
        )
        d_final_expr = resolve_expression(
            fi, fps, devon_expr, "devon", speaker, rms_val=rms_val, blink_offset_f=24
        )
        set_expression(kei, str(faces_dir / f"{k_final_expr}.png"))
        set_expression(devon, str(faces_dir / f"{d_final_expr}.png"))

        t_f0 = time.monotonic()
        scene.render.filepath = str(frames_dir / f"f_{fi:04d}.png")
        bpy.ops.render.render(write_still=True)
        dt_f = time.monotonic() - t_f0
        if fi in (1, 2):
            warm_times.append(dt_f)
        if first_shot and fi == 0:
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
            print(f"  [{sid}] frame {fi + 1}/{n_frames} (this={dt_f:.2f}s, avg={spf:.2f}s/f, total={elapsed:.1f}s)", flush=True)
        if first_shot and fi == 2 and warm_times:
            w_avg = sum(warm_times) / len(warm_times)
            if w_avg > 3.5:
                raise RuntimeError(f"Warm frame time too slow ({w_avg:.2f}s/f > 3.5s/f); aborting!")

    ff = subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(frames_dir / "f_%04d.png"),
            "-c:v", "libx264", "-preset", "fast", "-crf", "16",
            "-r", "24", "-pix_fmt", "yuv420p",
            str(clip_mp4),
        ],
        capture_output=True, text=True,
    )
    if ff.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed for {sid}:\n{ff.stderr[-1500:]}")
    for png in frames_dir.glob("*.png"):
        png.unlink()
    frames_dir.rmdir()
    print(f"Rendered {clip_mp4.name} ({n_frames} src frames @ {fps}fps -> {res_x}x{res_y})", flush=True)
    return clip_mp4


def render_lookdev_episode(tl, ep_dir, out_dir, res_x, res_y, fps, samples, want=None, skip_existing=False):
    rendered = []
    first_shot = True
    for idx, sh in enumerate(tl["shots"]):
        sid = sh["id"]
        if want is not None and sid not in want:
            continue
        target_mp4 = out_dir / f"{sid}.mp4"
        if skip_existing and target_mp4.is_file() and target_mp4.stat().st_size > 10_000:
            print(f"Skipping existing {target_mp4.name}", flush=True)
            rendered.append(str(target_mp4))
            continue
        clip = _render_lookdev_shot(sh, idx, ep_dir, out_dir, res_x, res_y, fps, samples, first_shot=first_shot)
        first_shot = False
        rendered.append(str(clip))
    print(f"ALL DONE: {len(rendered)} lookdev clips ready in {out_dir}", flush=True)
    return rendered
