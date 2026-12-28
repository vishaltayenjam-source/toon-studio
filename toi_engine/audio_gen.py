#!/usr/bin/env python3
"""Generate emotional Kokoro ONNX voiceover, 30 procedural SFX WAVs, 5 ducked music beds,
master_audio.mp3, millisecond-accurate timeline.json, and a full audio QC report."""

import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 24000  # Kokoro native sample rate; final master resampled to 48000 Hz stereo via FFmpeg

KOKORO_MODEL = Path.home() / ".cache" / "kokoro" / "kokoro-v1.0.onnx"
KOKORO_VOICES = Path.home() / ".cache" / "kokoro" / "voices-v1.0.bin"


def _env_ad(n, attack_s=0.005, release_s=0.05):
    a = max(1, int(attack_s * SR))
    r = max(1, int(release_s * SR))
    env = np.ones(n, dtype=np.float32)
    if a < n:
        env[:a] = np.linspace(0.0, 1.0, a)
    if r < n:
        env[-r:] = np.linspace(1.0, 0.0, r)
    return env


def _butter(data, cutoff, btype="low", order=3):
    nyq = SR * 0.5
    if isinstance(cutoff, (list, tuple)):
        wn = [max(0.001, min(0.99, c / nyq)) for c in cutoff]
    else:
        wn = max(0.001, min(0.99, cutoff / nyq))
    b, a = signal.butter(order, wn, btype=btype)
    return signal.lfilter(b, a, data).astype(np.float32)


def _synth_sfx(name):
    """Synthesize crisp cartoon/cinematic foley SFX cleanly in pure numpy/scipy."""
    rng = np.random.default_rng(abs(hash(name)) % (2**32))

    def t_arr(dur):
        return np.linspace(0.0, dur, int(dur * SR), endpoint=False, dtype=np.float32)

    if name == "watch_beep_triple":
        out = np.zeros(int(0.48 * SR), dtype=np.float32)
        for i, freq in enumerate((1320, 1568, 2093)):
            t = t_arr(0.09)
            tone = np.sin(2 * np.pi * freq * t) * _env_ad(len(t), 0.003, 0.05) * 0.45
            s = int(i * 0.12 * SR)
            out[s:s + len(tone)] += tone
        return out

    if name == "clasp_lock_clank":
        t = t_arr(0.28)
        metal = (
            np.sin(2 * np.pi * 620 * t) * 0.45
            + np.sin(2 * np.pi * 1490 * t) * 0.35
            + np.sin(2 * np.pi * 2380 * t) * 0.25
        ) * np.exp(-t * 24.0)
        click = _butter(rng.standard_normal(len(t)).astype(np.float32), [1400, 5200], "band") * np.exp(-t * 48.0) * 0.8
        return (metal + click) * 0.72

    if name == "bed_spring_snap":
        t = t_arr(0.62)
        freq = 190 + 280 * np.exp(-t * 14.0) + 45 * np.sin(2 * np.pi * 22 * t)
        boing = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 5.2) * 0.65
        wood = _butter(rng.standard_normal(len(t)).astype(np.float32), [200, 1400], "band") * np.exp(-t * 22.0) * 0.6
        return (boing + wood) * 0.72

    if name == "sub_bass_drop":
        t = t_arr(1.25)
        f = np.linspace(115, 34, len(t))
        sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2) * _env_ad(len(t), 0.008, 0.2)
        punch = _butter(rng.standard_normal(len(t)).astype(np.float32), 260, "low") * np.exp(-t * 14.0) * 0.55
        return np.tanh((sub * 1.1 + punch) * 1.3) * 0.82

    if name == "concrete_crack":
        t = t_arr(0.85)
        noise = rng.standard_normal(len(t)).astype(np.float32)
        cracks = np.zeros_like(t)
        for off in (0.0, 0.04, 0.11, 0.22):
            idx = int(off * SR)
            if idx < len(t):
                dt = t[:len(t) - idx]
                cracks[idx:] += _butter(noise[:len(t) - idx], [450, 4200], "band") * np.exp(-dt * 26.0) * 0.7
        thud = np.sin(2 * np.pi * 68 * t) * np.exp(-t * 11.0) * 0.75
        return (cracks * 0.75 + thud) * 0.75

    if name == "float_whoosh_airy":
        t = t_arr(0.75)
        noise = rng.standard_normal(len(t)).astype(np.float32)
        swish = _butter(noise, [320, 2600], "band") * np.sin(np.pi * t / 0.75) ** 1.4 * 0.55
        shimmer = np.sin(2 * np.pi * (520 + 680 * t) * t) * np.sin(np.pi * t / 0.75) * 0.12
        return (swish + shimmer) * 0.65

    if name == "spoon_clink_slow":
        t = t_arr(0.45)
        bell = (np.sin(2 * np.pi * 2450 * t) * 0.5 + np.sin(2 * np.pi * 4120 * t) * 0.3) * np.exp(-t * 12.0)
        return bell * 0.45

    if name == "sneeze_pop":
        t = t_arr(0.42)
        n = _butter(rng.standard_normal(len(t)).astype(np.float32), [550, 3800], "band")
        env = np.exp(-((t - 0.12) ** 2) / 0.005)
        return n * env * 0.8

    if name == "locker_clang":
        t = t_arr(0.7)
        ring = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) * a for f, d, a in [
            (280, 9.0, 0.45), (510, 7.5, 0.35), (890, 12.0, 0.25), (1440, 15.0, 0.15)
        ])
        hit = _butter(rng.standard_normal(len(t)).astype(np.float32), [300, 3000], "band") * np.exp(-t * 32.0) * 0.55
        return (ring + hit) * 0.7

    if name == "soccer_boing":
        t = t_arr(0.50)
        f = 160 + 260 * np.exp(-t * 9.0) * np.sin(2 * np.pi * 12 * t)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.0) * 0.65

    if name in ("crowd_laugh", "crowd_gasp", "crowd_cheer_swell"):
        dur = 1.6 if name == "crowd_cheer_swell" else 1.0
        t = t_arr(dur)
        n = rng.standard_normal(len(t)).astype(np.float32)
        if name == "crowd_gasp":
            band = _butter(n, [650, 2600], "band") * np.exp(-((t - 0.18) ** 2) / 0.025)
            return band * 0.62
        elif name == "crowd_laugh":
            mod = (0.55 + 0.45 * np.sin(2 * np.pi * 6.5 * t)) * np.sin(np.pi * t / dur)
            band = _butter(n, [380, 1900], "band") * mod
            return band * 0.55
        else:
            band = _butter(n, [320, 2800], "band") * (np.sin(np.pi * t / dur) ** 1.2)
            return band * 0.58

    if name == "paper_slap":
        t = t_arr(0.18)
        return _butter(rng.standard_normal(len(t)).astype(np.float32), [900, 5600], "band") * np.exp(-t * 46.0) * 0.78

    if name == "chalk_calendar_flip":
        t = t_arr(0.24)
        n = _butter(rng.standard_normal(len(t)).astype(np.float32), [1100, 6200], "band") * np.sin(np.pi * t / 0.24) ** 2
        return n * 0.58

    if name == "hud_pop":
        t = t_arr(0.14)
        f = np.linspace(540, 1180, len(t))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env_ad(len(t), 0.004, 0.06) * 0.36

    if name == "footstep_heavy_thud":
        t = t_arr(0.32)
        th = np.sin(2 * np.pi * np.linspace(95, 42, len(t)) * t) * np.exp(-t * 14.0) * 0.8
        gr = _butter(rng.standard_normal(len(t)).astype(np.float32), 520, "low") * np.exp(-t * 24.0) * 0.45
        return (th + gr) * 0.72

    if name == "chair_crunch":
        t = t_arr(0.58)
        noise = rng.standard_normal(len(t)).astype(np.float32)
        out = _butter(noise, [320, 3600], "band") * np.exp(-t * 12.0) * 0.65
        for k in (0.04, 0.14, 0.23):
            idx = int(k * SR)
            out[idx:] += np.sin(2 * np.pi * (140 + 60 * k) * t[:len(t) - idx]) * np.exp(-t[:len(t) - idx] * 25.0) * 0.35
        return out * 0.7

    if name == "cable_snap_whip":
        t = t_arr(0.55)
        f = np.linspace(2600, 320, len(t))
        whip = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14.0) * 0.55
        crack = _butter(rng.standard_normal(len(t)).astype(np.float32), [1400, 7200], "band") * np.exp(-t * 36.0) * 0.8
        return (whip + crack) * 0.78

    if name == "metal_groan":
        t = t_arr(1.35)
        f = 135 + 16 * np.sin(2 * np.pi * 2.1 * t)
        saw = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR).astype(np.float32)
        return _butter(saw, [180, 950], "band") * np.sin(np.pi * t / 1.35) * 0.42

    if name == "tire_skid_wet":
        t = t_arr(0.82)
        n = _butter(rng.standard_normal(len(t)).astype(np.float32), [1200, 4200], "band")
        tone = np.sin(2 * np.pi * (1620 + 90 * np.sin(2 * np.pi * 9 * t)) * t) * 0.15
        return (n * 0.45 + tone) * np.sin(np.pi * t / 0.82) * 0.6

    if name == "heartbeat_riser":
        out = np.zeros(int(1.8 * SR), dtype=np.float32)
        beats = (0.0, 0.16, 0.68, 0.84, 1.24, 1.38)
        for i, b in enumerate(beats):
            t = t_arr(0.20)
            amp = 0.55 + 0.08 * i
            th = np.sin(2 * np.pi * np.linspace(78, 38, len(t)) * t) * np.exp(-t * 16.0) * amp
            s = int(b * SR)
            end = min(len(out), s + len(th))
            out[s:end] += th[:end - s]
        return out * 0.78

    if name == "glass_shatter_tiny":
        t = t_arr(0.58)
        out = _butter(rng.standard_normal(len(t)).astype(np.float32), [3400, 9600], "band") * np.exp(-t * 18.0) * 0.6
        for f in (3850, 5120, 6480, 7900):
            dly = int(rng.uniform(0.0, 0.14) * SR)
            dt = t[:len(t) - dly]
            out[dly:] += np.sin(2 * np.pi * f * dt) * np.exp(-dt * 22.0) * 0.22
        return out * 0.75

    if name == "shockwave_boom":
        t = t_arr(1.6)
        f = np.linspace(140, 28, len(t))
        boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.1)
        debris = _butter(rng.standard_normal(len(t)).astype(np.float32), [140, 2200], "band") * np.exp(-t * 3.8) * 0.65
        return np.tanh((boom * 1.15 + debris) * 1.2) * 0.85

    if name == "bus_creak_settle":
        t = t_arr(1.0)
        f = 92 + 12 * np.sin(2 * np.pi * 4.5 * t)
        squeak = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t) * 0.4
        thud = _butter(rng.standard_normal(len(t)).astype(np.float32), 280, "low") * np.exp(-t * 8.0) * 0.55
        return squeak + thud

    if name == "clock_tick":
        t = t_arr(0.11)
        tick = _butter(rng.standard_normal(len(t)).astype(np.float32), [2200, 7500], "band") * np.exp(-t * 95.0)
        wood = np.sin(2 * np.pi * 1240 * t) * np.exp(-t * 70.0) * 0.35
        return (tick * 0.75 + wood) * 0.55

    if name == "midnight_chime":
        out = np.zeros(int(2.4 * SR), dtype=np.float32)
        for i, freq in enumerate((523.25, 415.30, 329.63, 261.63)):
            t = t_arr(1.4)
            bell = (
                np.sin(2 * np.pi * freq * t) * 0.55
                + np.sin(2 * np.pi * freq * 2.0 * t) * 0.25
                + np.sin(2 * np.pi * freq * 3.01 * t) * 0.12
            ) * np.exp(-t * 2.2) * _env_ad(len(t), 0.005, 0.2)
            s = int(i * 0.36 * SR)
            end = min(len(out), s + len(bell))
            out[s:end] += bell[:end - s]
        return out * 0.52

    if name == "sigh_relief":
        t = t_arr(0.85)
        n = _butter(rng.standard_normal(len(t)).astype(np.float32), [320, 1400], "band")
        return n * np.sin(np.pi * t / 0.85) ** 1.3 * 0.35

    if name == "tile_crack_tiny":
        t = t_arr(0.28)
        return _butter(rng.standard_normal(len(t)).astype(np.float32), [1400, 6200], "band") * np.exp(-t * 42.0) * 0.72

    if name == "sting_glitch_outro":
        t = t_arr(0.95)
        f = np.where((t * 14).astype(int) % 2 == 0, 880, 110) * np.linspace(1.0, 0.45, len(t))
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.8) * 0.5
        return np.tanh(tone * 1.4) * 0.7

    # Fallback clean pop
    t = t_arr(0.18)
    return np.sin(2 * np.pi * 660 * t) * np.exp(-t * 18.0) * 0.4


def _make_music_bed(mood, dur_s):
    """Subtle, warm procedural background music bed matched to each act's emotion."""
    n = int(dur_s * SR)
    out = np.zeros(n, dtype=np.float32)

    def add_note(start_s, freq, note_dur, amp, kind="pluck"):
        s = int(start_s * SR)
        if s >= n:
            return
        L = min(int(note_dur * SR), n - s)
        t = np.arange(L, dtype=np.float32) / SR
        if kind == "pluck":
            sig = (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)) * np.exp(-t * 5.2)
        elif kind == "pad":
            sig = (np.sin(2 * np.pi * freq * t) + 0.2 * np.sin(2 * np.pi * freq * 1.5 * t)) * _env_ad(L, 0.25, 0.35)
        else:  # piano
            sig = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t) + 0.1 * np.sin(2 * np.pi * freq * 3 * t)) * np.exp(-t * 2.2)
        out[s:s + L] += sig * amp

    if mood == "bed_curious":
        scale = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
        pat = [0, 2, 4, 3, 2, 5, 3, 1]
        step = 0.38
        i = 0
        while i * step < dur_s:
            add_note(i * step, scale[pat[i % len(pat)]], 0.45, 0.11, "pluck")
            if i % 4 == 0:
                add_note(i * step, 130.81 if (i // 4) % 2 == 0 else 146.83, 1.5, 0.08, "pad")
            i += 1
    elif mood == "bed_montage":
        notes = [196.0, 246.94, 293.66, 329.63, 392.0, 329.63, 293.66, 246.94]
        step = 0.24
        i = 0
        while i * step < dur_s:
            add_note(i * step, notes[i % len(notes)], 0.28, 0.10, "pluck")
            if i % 2 == 0:
                # Subtle soft kick pulse
                s = int(i * step * SR)
                L = min(int(0.14 * SR), n - s)
                t = np.arange(L, dtype=np.float32) / SR
                out[s:s + L] += np.sin(2 * np.pi * np.linspace(110, 48, L) * t) * np.exp(-t * 22.0) * 0.12
            i += 1
    elif mood == "bed_tension":
        # Low cello drone + ticking pulse
        t = np.arange(n, dtype=np.float32) / SR
        drone = (np.sin(2 * np.pi * 65.41 * t) + 0.4 * np.sin(2 * np.pi * 98.0 * t)) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.25 * t))
        out += _butter(drone.astype(np.float32), 280, "low") * 0.13
        sec = 0.0
        while sec < dur_s:
            s = int(sec * SR)
            L = min(int(0.05 * SR), n - s)
            tt = np.arange(L, dtype=np.float32) / SR
            out[s:s + L] += np.sin(2 * np.pi * 1680 * tt) * np.exp(-tt * 90.0) * 0.055
            sec += 0.5
    elif mood == "bed_climax":
        chords = [(130.81, 196.0, 261.63), (110.0, 164.81, 220.0), (87.31, 130.81, 174.61), (98.0, 146.83, 196.0)]
        step = 2.4
        i = 0
        while i * step < dur_s:
            for f in chords[i % len(chords)]:
                add_note(i * step, f, step * 1.05, 0.085, "pad")
                add_note(i * step, f * 2.0, 1.8, 0.075, "piano")
            i += 1
    else:  # bed_warm
        chords = [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]
        step = 2.2
        i = 0
        while i * step < dur_s:
            c = chords[i % len(chords)]
            for k, f in enumerate(c):
                add_note(i * step + k * 0.18, f, 2.0, 0.08, "piano")
            i += 1

    # Smooth fade in/out to avoid seam clicks
    return out * _env_ad(n, 0.35, 0.45)


def _emotion_speed(beat):
    """Map act/shot emotion to expressive Kokoro voice speed & micro-pause."""
    st = beat["shot_type"]
    act = beat["act"]
    if st == "silent_drop":
        return 0.94, 1.25  # 1.25s silence before shattering latch!
    if act == 1 and beat["id"] in ("b01", "b02"):
        return 1.10, 0.18
    if act == 6 and beat["id"] == "b34":
        return 0.95, 0.35  # tired grin on crater
    if act == 7:
        return 0.94, 0.42  # soft heartfelt midnight dad beat
    if act == 8 and beat["id"] == "b38":
        return 1.02, 0.28  # playful wink + hook question
    if act == 5:
        return 1.11, 0.20  # urgent crisis pace
    if st in ("whip_payoff", "impact_hero"):
        return 1.09, 0.22
    if st == "close_bored":
        return 0.96, 0.30
    return 1.05, 0.24


def generate_episode_audio(script_path, out_dir):
    from kokoro_onnx import Kokoro

    script = json.loads(Path(script_path).read_text())
    out_dir = Path(out_dir)
    sfx_dir = out_dir / "sfx"
    beats_dir = out_dir / "beats"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    beats_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate all 30 procedural SFX WAVs
    sfx_cache = {}
    for name in script["audio_palette"]["sfx"]:
        wav = _synth_sfx(name)
        sf.write(sfx_dir / f"{name}.wav", wav, SR)
        sfx_cache[name] = wav
    print(f"Synthesized {len(sfx_cache)} SFX WAVs -> {sfx_dir}")

    # 2. Load Kokoro ONNX and blend signature warm-expressive narrator voice
    kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
    v_narrator = 0.62 * kokoro.get_voice_style("am_michael") + 0.38 * kokoro.get_voice_style("am_puck")
    v_warm = 0.72 * kokoro.get_voice_style("am_michael") + 0.28 * kokoro.get_voice_style("am_fenrir")

    # 3. Synthesize each beat cleanly with emotion-matched pacing
    vo_chunks = []
    timeline_beats = []
    cursor_s = 0.0
    gap_between_beats = 0.16

    for beat in script["beats"]:
        speed, pre_pause = _emotion_speed(beat)
        # Apply pre-pause (includes the iconic 1.25s silence drop on b30!)
        if pre_pause > 0.0 and len(vo_chunks) > 0:
            vo_chunks.append(np.zeros(int(pre_pause * SR), dtype=np.float32))
            cursor_s += pre_pause

        voice_style = v_warm if beat["act"] == 7 else v_narrator
        samples, sr_k = kokoro.create(beat["narration"], voice=voice_style, speed=speed, lang="en-us")
        if sr_k != SR:
            samples = signal.resample_poly(samples, SR, sr_k).astype(np.float32)
        else:
            samples = samples.astype(np.float32)

        # Clean micro-fade + DC removal + act-weighted emotional peak target (not flat!)
        samples -= float(np.mean(samples))
        pk = float(np.max(np.abs(samples)) + 1e-9)
        act_gain = {1: 0.78, 2: 0.74, 3: 0.76, 4: 0.80, 5: 0.84, 6: 0.90, 7: 0.58, 8: 0.74}.get(beat["act"], 0.75)
        if beat["id"] == "b30":
            act_gain = 0.62  # hushed before glass shatter!
        samples = (samples / pk) * act_gain * _env_ad(len(samples), 0.008, 0.025)

        start_s = cursor_s
        dur_s = len(samples) / SR
        end_s = start_s + dur_s

        sf.write(beats_dir / f"{beat['id']}.wav", samples, SR)
        vo_chunks.append(samples)
        cursor_s = end_s

        # Trailing breath
        vo_chunks.append(np.zeros(int(gap_between_beats * SR), dtype=np.float32))
        cursor_s += gap_between_beats

        timeline_beats.append({
            **beat,
            "audio_start_sec": round(start_s, 3),
            "audio_end_sec": round(end_s, 3),
            "audio_dur_sec": round(dur_s, 3),
            "voice_speed": speed,
            "pre_pause_sec": pre_pause,
        })

    # Add 1.2s outro ring-out tail
    tail = np.zeros(int(1.2 * SR), dtype=np.float32)
    vo_chunks.append(tail)
    total_s = cursor_s + 1.2
    vo_track = np.concatenate(vo_chunks)
    total_n = len(vo_track)
    print(f"Synthesized {len(timeline_beats)} Kokoro VO beats -> total {total_s:.2f}s ({total_s/60:.2f} min)")

    # 4. Build continuous music track per beat mood (respects music=None silence drops!)
    music_track = np.zeros(total_n, dtype=np.float32)
    idx = 0
    while idx < len(timeline_beats):
        mood = timeline_beats[idx]["music"]
        if mood is None:
            idx += 1
            continue
        start_idx = int(timeline_beats[idx]["audio_start_sec"] * SR)
        j = idx
        while j + 1 < len(timeline_beats) and timeline_beats[j + 1]["music"] == mood:
            j += 1
        end_idx = min(total_n, int((timeline_beats[j]["audio_end_sec"] + 0.35) * SR))
        bed = _make_music_bed(mood, (end_idx - start_idx) / SR)
        music_track[start_idx:start_idx + len(bed)] += bed[:end_idx - start_idx]
        idx = j + 1

    # Sidechain-like smooth ducking envelope: dip music by ~-10 dB when voice speaks!
    abs_vo = np.abs(vo_track)
    win = int(0.18 * SR)
    kernel = np.ones(win, dtype=np.float32) / win
    vo_env = np.convolve(abs_vo, kernel, mode="same")
    duck = np.where(vo_env > 0.02, 0.30, 0.88).astype(np.float32)
    duck = np.convolve(duck, np.ones(int(0.22 * SR), dtype=np.float32) / int(0.22 * SR), mode="same")
    music_track *= duck

    # 5. Layer all 30 SFX cues accurately onto beat timings (punchy & crisp!)
    sfx_track = np.zeros(total_n, dtype=np.float32)
    for b in timeline_beats:
        s_list = b.get("sfx", [])
        if not s_list:
            continue
        b_start = b["audio_start_sec"]
        b_dur = b["audio_dur_sec"]
        for k, sfx_name in enumerate(s_list):
            wav = sfx_cache.get(sfx_name)
            if wav is None:
                continue
            if b["id"] == "b30" and sfx_name == "glass_shatter_tiny":
                pos_s = max(0.0, b["audio_end_sec"] - 0.15)
            elif b["id"] == "b30" and sfx_name == "heartbeat_riser":
                pos_s = max(0.0, b_start - 1.1)
            else:
                pos_s = b_start + min(k * 0.42, max(0.0, b_dur * 0.55))
            p = int(pos_s * SR)
            end = min(total_n, p + len(wav))
            gain = 0.42 if "bed" not in sfx_name else 0.30
            if sfx_name in ("sub_bass_drop", "shockwave_boom", "glass_shatter_tiny", "clasp_lock_clank", "midnight_chime"):
                gain = 0.56
            if p < total_n:
                sfx_track[p:end] += wav[:end - p] * gain

    # 6. Pre-master sum + write raw WAV -> gentle EQ + dynamics-preserving loudnorm (-14.5 LUFS / -1.5 dBTP)
    raw_mix = vo_track * 1.0 + music_track * 0.78 + sfx_track * 1.0
    raw_peak = float(np.max(np.abs(raw_mix)) + 1e-9)
    if raw_peak > 0.96:
        raw_mix = raw_mix / raw_peak * 0.92
    raw_wav = out_dir / "master_raw.wav"
    master_mp3 = out_dir / "master_audio.mp3"
    sf.write(raw_wav, raw_mix, SR)

    af_chain = (
        "highpass=f=75,"
        "equalizer=f=220:width_type=o:width=1.2:g=1.4,"
        "equalizer=f=3200:width_type=o:width=1.5:g=2.0,"
        "acompressor=threshold=-16dB:ratio=1.7:attack=20:release=220:makeup=1.0,"
        "loudnorm=I=-14.5:TP=-1.5:LRA=11"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_wav),
            "-af", af_chain,
            "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k",
            str(master_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Save exact timeline.json (used directly by Gate 3/4 Blender shots & assemble.py!)
    timeline = {
        "episode_id": script["episode_id"],
        "title": script["title"],
        "total_duration_sec": round(total_s, 3),
        "fps_render": script["fps_render"],
        "fps_output": script["fps_output"],
        "voice_engine": "kokoro-onnx (am_michael/am_puck blend; am_michael/am_fenrir Act 7)",
        "sfx_count": len(sfx_cache),
        "beats": timeline_beats,
    }
    tl_path = Path(script_path).parent / "timeline.json"
    tl_path.write_text(json.dumps(timeline, indent=2))
    print(f"Mastered {master_mp3} and wrote {tl_path}")
    return master_mp3, tl_path


def analyze_audio(mp3_path, timeline_path):
    """Comprehensive QC: LUFS, True Peak, LRA, clipping, silence gaps, per-act RMS balance."""
    res = subprocess.run(
        ["ffmpeg", "-i", str(mp3_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    summary = [ln.strip() for ln in res.stderr.splitlines() if any(k in ln for k in ("I:", "LRA:", "Peak:"))]

    # Decode to mono float32 WAV for clipping, dead-air, and per-act RMS inspection
    tmp_wav = Path(mp3_path).parent / "_qc_decode.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ac", "1", "-ar", "24000", str(tmp_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    x, sr = sf.read(tmp_wav, dtype="float32")
    tmp_wav.unlink(missing_ok=True)

    clips = int(np.sum(np.abs(x) >= 0.995))
    rms_db = 20.0 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    peak_db = 20.0 * np.log10(np.max(np.abs(x)) + 1e-12)

    # Check longest near-silent gap (threshold -48 dBFS)
    frame = int(0.05 * sr)
    n_frames = len(x) // frame
    fr_rms = np.sqrt(np.mean(x[:n_frames * frame].reshape(n_frames, frame) ** 2, axis=1))
    quiet = fr_rms < (10 ** (-48 / 20))
    longest_s = 0.0
    longest_at = 0.0
    run = 0
    for idx, q in enumerate(quiet):
        if q:
            run += 1
            if run * 0.05 > longest_s:
                longest_s = run * 0.05
                longest_at = (idx - run + 1) * 0.05
        else:
            run = 0

    tl = json.loads(Path(timeline_path).read_text())
    act_stats = []
    for act_num in range(1, 9):
        bs = [b for b in tl["beats"] if b["act"] == act_num]
        if not bs:
            continue
        s0 = int(bs[0]["audio_start_sec"] * sr)
        s1 = min(len(x), int(bs[-1]["audio_end_sec"] * sr))
        seg = x[s0:s1]
        db = 20.0 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        act_stats.append((act_num, round(bs[0]["audio_start_sec"], 1), round(bs[-1]["audio_end_sec"], 1), round(float(db), 1)))

    report = {
        "duration_sec": round(len(x) / sr, 2),
        "rms_dbfs": round(float(rms_db), 2),
        "peak_dbfs": round(float(peak_db), 2),
        "clipped_samples": clips,
        "longest_silence_sec": round(longest_s, 2),
        "longest_silence_at_sec": round(longest_at, 2),
        "ebur128": summary[-6:],
        "per_act_rms_db": act_stats,
    }
    print("\n=== AUDIO QC REPORT ===")
    print(json.dumps(report, indent=2))
    return report


def generate_lookdev_audio(script_path, out_dir):
    """Per-shot 3-voice Kokoro ONNX audio + exact frame counts + RMS lip-sync envelopes."""
    import math
    from kokoro_onnx import Kokoro
    from toi_engine.acting import compute_rms_envelope

    script = json.loads(Path(script_path).read_text())
    fps = int(script.get("fps_render", 12))
    out_dir = Path(out_dir)
    sfx_dir = out_dir / "sfx"
    shots_dir = out_dir / "shots"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    shots_dir.mkdir(parents=True, exist_ok=True)

    # Synthesize only referenced SFX cleanly
    sfx_names = sorted({s for sh in script["shots"] for s in sh.get("sfx", [])})
    sfx_cache = {}
    for name in sfx_names:
        wav = _synth_sfx(name)
        sf.write(sfx_dir / f"{name}.wav", wav, SR)
        sfx_cache[name] = wav

    # Load Kokoro & build 3 distinct character voices
    kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
    voices = {}
    for role, cfg in script["voices"].items():
        voices[role] = (
            cfg["wa"] * kokoro.get_voice_style(cfg["a"])
            + cfg["wb"] * kokoro.get_voice_style(cfg["b"])
        )

    vo_chunks = []
    timeline_shots = []
    cursor_s = 0.0
    total_frames = 0

    for sh in script["shots"]:
        sid = sh["id"]
        role = sh["speaker"]
        vcfg = script["voices"][role]
        samples, sr_k = kokoro.create(sh["narration"], voice=voices[role], speed=vcfg["speed"], lang="en-us")
        if sr_k != SR:
            samples = signal.resample_poly(samples, SR, sr_k).astype(np.float32)
        else:
            samples = samples.astype(np.float32)

        samples -= float(np.mean(samples))
        pk = float(np.max(np.abs(samples)) + 1e-9)
        samples = (samples / pk) * float(vcfg.get("gain", 0.80)) * _env_ad(len(samples), 0.008, 0.025)

        raw_dur_s = len(samples) / SR
        pad_f = int(sh.get("pad_frames", 0))
        n_frames = max(6, math.ceil(raw_dur_s * fps) + pad_f)
        exact_dur_s = n_frames / fps
        exact_n = int(round(exact_dur_s * SR))

        # Pad speech clip to EXACT frame-locked duration so audio/video desync is impossible!
        if len(samples) < exact_n:
            padded = np.concatenate([samples, np.zeros(exact_n - len(samples), dtype=np.float32)])
        else:
            padded = samples[:exact_n]

        shot_wav = shots_dir / f"{sid}.wav"
        sf.write(shot_wav, padded, SR, subtype="PCM_16")
        rms_env = compute_rms_envelope(shot_wav, fps=fps, n_frames=n_frames)

        start_s = cursor_s
        end_s = start_s + exact_dur_s
        vo_chunks.append(padded)
        cursor_s = end_s
        total_frames += n_frames

        timeline_shots.append({
            **sh,
            "audio_start_sec": round(start_s, 4),
            "audio_end_sec": round(end_s, 4),
            "audio_dur_sec": round(raw_dur_s, 4),
            "shot_dur_sec": round(exact_dur_s, 4),
            "n_frames": n_frames,
            "rms_env": rms_env,
        })
        print(f"  [{sid}] speaker={role:8s} raw={raw_dur_s:.2f}s -> {n_frames}f ({exact_dur_s:.2f}s)")

    vo_track = np.concatenate(vo_chunks)
    total_n = len(vo_track)
    total_s = total_n / SR

    # Subtle ambient outdoor tension bed (quiet under dialogue!)
    t_all = np.linspace(0.0, total_s, total_n, endpoint=False, dtype=np.float32)
    bed = _make_music_bed("bed_curious", total_s)[:total_n] * 0.22
    # Gentle sunlit breeze air texture
    rng = np.random.default_rng(77)
    breeze = _butter(rng.standard_normal(total_n).astype(np.float32), [180, 950], "band") * 0.014
    bed = bed + breeze * (0.7 + 0.3 * np.sin(2.0 * np.pi * 0.16 * t_all))

    # Duck bed smoothly during voice
    win = int(0.16 * SR)
    env = np.convolve(np.abs(vo_track), np.ones(win, dtype=np.float32) / win, mode="same")
    duck = np.clip(1.0 - env * 2.8, 0.38, 1.0)
    mix = vo_track + bed * duck

    # Place subtle synced SFX cues per shot
    for ts in timeline_shots:
        s0 = int(round(ts["audio_start_sec"] * SR))
        for k, sname in enumerate(ts.get("sfx", [])):
            wav = sfx_cache.get(sname)
            if wav is None:
                continue
            off = s0 + int((0.15 + k * 0.45) * SR)
            if sname == "clock_tick":
                # Subtle 4-tick watch heartbeat during macro insert
                for tk in range(4):
                    tk_i = s0 + int((0.2 + tk * 0.95) * SR)
                    if tk_i + len(wav) <= total_n:
                        mix[tk_i:tk_i + len(wav)] += wav * 0.48
            elif sname == "sub_bass_drop":
                pos = min(total_n - len(wav), s0 + int(1.6 * SR))
                if pos >= 0:
                    mix[pos:pos + len(wav)] += wav * 0.40
            elif off >= 0 and off + len(wav) <= total_n:
                mix[off:off + len(wav)] += wav * 0.34

    pk = float(np.max(np.abs(mix)) + 1e-9)
    if pk > 0.96:
        mix = mix * (0.96 / pk)

    raw_wav = out_dir / "master_raw.wav"
    master_mp3 = out_dir / "master_audio.mp3"
    sf.write(raw_wav, mix, SR)
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_wav),
            "-af", "loudnorm=I=-15.5:TP=-1.5:LRA=6.0",
            "-ar", "48000", "-ac", "2", "-b:a", "192k",
            str(master_mp3),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    timeline = {
        "episode_id": script["episode_id"],
        "title": script["title"],
        "style": script.get("style", "lookdev_clean"),
        "fps_render": fps,
        "fps_output": int(script.get("fps_output", 24)),
        "total_frames": total_frames,
        "total_duration_sec": round(total_s, 4),
        "voice_engine": "kokoro-onnx (narrator: am_michael/am_adam, kei: am_onyx/am_fenrir, devon: am_puck/am_eric)",
        "logo_decal": script.get("logo_decal"),
        "shots": timeline_shots,
    }
    tl_path = Path(script_path).parent / "timeline.json"
    tl_path.write_text(json.dumps(timeline, indent=2))
    print(f"Mastered {master_mp3} ({total_s:.2f}s, {total_frames} frames) -> {tl_path}")
    return master_mp3, tl_path


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--episode", default="episodes/ep01_8min")
    args = p.parse_args()
    root = Path(args.episode)
    if not root.is_absolute():
        root = Path(__file__).resolve().parent.parent / args.episode
    sc_data = json.loads((root / "script.json").read_text())
    if sc_data.get("style") == "lookdev_clean":
        mp3, tl = generate_lookdev_audio(root / "script.json", root / "audio")
    else:
        mp3, tl = generate_episode_audio(root / "script.json", root / "audio")
        analyze_audio(mp3, tl)
