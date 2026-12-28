"""Living acting, breathing cycles, eased head turns, auto-blinks, and RMS audio lip-sync."""

import math
import struct
import wave


def compute_rms_envelope(wav_path, fps=12, n_frames=None):
    """Return normalized per-frame RMS energy in [0.0, 1.0] using stdlib wave (works inside Blender)."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        samp_w = wf.getsampwidth()
        total_samples = wf.getnframes()
        raw = wf.readframes(total_samples)

    if samp_w == 2:
        fmt = f"<{len(raw) // 2}h"
        samples = [s / 32768.0 for s in struct.unpack(fmt, raw)]
    elif samp_w == 4:
        fmt = f"<{len(raw) // 4}i"
        samples = [s / 2147483648.0 for s in struct.unpack(fmt, raw)]
    else:
        return [0.0] * (n_frames or 1)

    if n_ch > 1:
        samples = samples[::n_ch]

    if n_frames is None:
        n_frames = max(1, math.ceil((len(samples) / max(1, sr)) * fps))

    win = max(1, int(round(sr / fps)))
    env = []
    for fi in range(n_frames):
        s0 = fi * win
        s1 = min(len(samples), s0 + win)
        if s0 >= len(samples) or s1 <= s0:
            env.append(0.0)
            continue
        seg = samples[s0:s1]
        rms = math.sqrt(sum(v * v for v in seg) / len(seg))
        env.append(rms)

    peak = max(env) if env else 0.0
    if peak > 1e-6:
        env = [round(min(1.0, v / peak), 4) for v in env]
    else:
        env = [0.0] * len(env)
    return env


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_over_frames(fi, start_f, dur_f=8):
    """Smooth 6-10 frame ease ramp in [0, 1]."""
    if fi <= start_f:
        return 0.0
    if fi >= start_f + dur_f:
        return 1.0
    return smoothstep((fi - start_f) / max(1, dur_f))


def lerp_tuple(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(len(a)))


def living_pose_delta(fi, fps=12, phase=0.0):
    """Subtle continuous breathing & organic micro-motion so NO character is ever frozen."""
    t = fi / max(1.0, float(fps))
    breath = math.sin(2.0 * math.pi * 0.34 * t + phase)
    sway = math.sin(2.0 * math.pi * 0.21 * t + phase * 1.7)
    nod = math.sin(2.0 * math.pi * 0.42 * t + phase * 0.8)
    return {
        "torso_breath_x": 1.3 * breath,
        "torso_sway_z": 1.2 * sway,
        "head_nod_x": 1.8 * nod,
        "head_turn_z": 2.1 * sway,
        "shoulder_bob_x": 1.6 * breath,
    }


def add_living_motion(pose, fi, fps=12, phase=0.0):
    """Layer subtle living breathing + head micro-drift on top of a keyframed shot pose."""
    out = dict(pose)
    d = living_pose_delta(fi, fps=fps, phase=phase)

    tx, ty, tz = out.get("torso_rot", (0.0, 0.0, 0.0))
    out["torso_rot"] = (tx + d["torso_breath_x"], ty, tz + d["torso_sway_z"])

    hx, hy, hz = out.get("head_rot", (0.0, 0.0, 0.0))
    out["head_rot"] = (hx + d["head_nod_x"], hy, hz + d["head_turn_z"])

    for side in ("shoulder_l", "shoulder_r"):
        sx, sy, sz = out.get(side, (0.0, 0.0, 0.0))
        out[side] = (sx + d["shoulder_bob_x"], sy, sz)

    return out


def resolve_expression(
    fi,
    fps,
    base_expr,
    char_id,
    speaker,
    rms_val=0.0,
    blink_period_s=3.2,
    blink_offset_f=12,
    rms_threshold=0.14,
):
    """Return shot-locked face expression with auto-blink every ~3.2s and RMS-driven lip-sync."""
    # RMS lip-sync takes priority ONLY when this character is speaking
    if speaker == char_id:
        is_open = rms_val >= rms_threshold
        if char_id == "devon":
            return "devon_talk_open" if is_open else "devon_talk_closed"
        return "talk_open" if is_open else "talk_closed"

    # Automatic slow natural blink every ~3.2s (~38 frames at 12fps)
    period_f = max(24, int(round(blink_period_s * fps)))
    cyc = (fi + blink_offset_f) % period_f
    if cyc in (0, 1) and base_expr not in ("blink", "deadpan_blink", "shocked"):
        if base_expr in ("deadpan_flat", "calm", "bored"):
            return "deadpan_blink"
        return "blink"

    return base_expr
