#!/usr/bin/env python3
"""Assemble final 1080p TOI-style episode MP4: 3D shots + animated 2D cutaways + HUD badges + captions + master_audio.mp3 + preview sheet."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toi_engine.cutaways import load_font, make_contact_sheet, make_hud_badge


def _run_ffmpeg(cmd, label):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({label}):\n{res.stderr[-1500:]}")
    return res


def _wrap_caption(text, max_chars=44):
    words = text.split()
    lines, cur = [], []
    for w in words:
        if sum(len(x) + 1 for x in cur) + len(w) > max_chars and cur:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines[:3]


def _make_caption_png(text, out_path, size=(1920, 1080)):
    """Bold bottom-center comic pop-caption with crisp dark #241646 outline stroke."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = _wrap_caption(text, max_chars=48)
    font = load_font(44, True)
    y = size[1] - 74 - len(lines) * 56
    for ln in lines:
        d.text(
            (size[0] // 2, y),
            ln,
            font=font,
            fill=(255, 250, 232, 255),
            stroke_width=8,
            stroke_fill=(36, 22, 70, 255),
            anchor="mm",
        )
        y += 56
    img.save(out_path, "PNG")
    return out_path


def _badge_color(hud_text):
    u = hud_text.upper()
    if any(k in u for k in ("100 G", "ALERT", "SHORTFALL", "50 G", "18 SEC")):
        return "#EF4444"
    if any(k in u for k in ("0.1 G", "MOON", "6.2 KG", "SAFE")):
        return "#22C55E"
    if any(k in u for k in ("10 G", "620 KG", "STAKES", "WEEK", "MONTH")):
        return "#F5B841"
    return "#3B82F6"


def _render_cutaway_mp4(cut_png, dur_s, out_mp4, size=(1920, 1080)):
    """Render smooth Ken Burns zoom-in 24fps MP4 from a crisp 1920x1080 2D cutaway PNG."""
    n_frames = max(24, int(round(dur_s * 24)))
    vf = (
        f"scale=2112:1188,"
        f"zoompan=z='min(1.06,1.0+0.0004*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={n_frames}:s={size[0]}x{size[1]}:fps=24,"
        f"format=yuv420p"
    )
    _run_ffmpeg(
        [
            "ffmpeg", "-y", "-i", str(cut_png),
            "-t", f"{dur_s:.3f}", "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-r", "24", "-pix_fmt", "yuv420p", str(out_mp4),
        ],
        f"cutaway {Path(cut_png).name}",
    )
    return out_mp4


def _composite_beat_overlays(src_mp4, beat, tmp_dir, out_mp4):
    """Overlay crisp live corner HUD pill + bold pop-caption onto a single beat clip."""
    hud_text = beat.get("hud")
    cap_png = tmp_dir / f"cap_{beat['id']}.png"
    _make_caption_png(beat["narration"], cap_png)

    inputs = ["-i", str(src_mp4), "-i", str(cap_png)]
    if hud_text:
        hud_png = tmp_dir / f"hud_{beat['id']}.png"
        make_hud_badge(hud_text, _badge_color(hud_text), size=(680, 92)).save(hud_png, "PNG")
        inputs += ["-i", str(hud_png)]
        filt = "[0:v][2:v]overlay=36:32:format=auto[v1];[v1][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    else:
        filt = "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]"

    _run_ffmpeg(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", filt,
            "-map", "[v]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-r", "24", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        f"overlay {beat['id']}",
    )
    return out_mp4


def assemble_episode(ep_dir, clips_dir, out_mp4, audio_mp3=None, preview_out=None):
    ep_dir = Path(ep_dir)
    clips_dir = Path(clips_dir)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tl = json.loads((ep_dir / "timeline.json").read_text())
    if audio_mp3 is None:
        audio_mp3 = ep_dir / "audio" / "master_audio.mp3"
    audio_mp3 = Path(audio_mp3)
    if not audio_mp3.is_file():
        raise FileNotFoundError(f"Missing master audio: {audio_mp3}")

    tmp_dir = out_mp4.parent / "_assemble_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    final_segs = []
    for i, b in enumerate(tl["beats"]):
        bid = b["id"]
        # Match exact duration up to next beat's start so video NEVER drifts out of sync!
        if i + 1 < len(tl["beats"]):
            target_dur = tl["beats"][i + 1]["audio_start_sec"] - b["audio_start_sec"]
        else:
            target_dur = tl["total_duration_sec"] - b["audio_start_sec"]
        target_dur = max(0.5, target_dur)

        if b.get("cutaway"):
            cut_png = ep_dir / "cutaways" / f"{b['cutaway']}.png"
            if not cut_png.is_file():
                raise FileNotFoundError(f"Missing cutaway PNG: {cut_png}")
            raw_mp4 = tmp_dir / f"raw_{bid}.mp4"
            _render_cutaway_mp4(cut_png, target_dur, raw_mp4)
        else:
            raw_mp4 = clips_dir / f"{bid}.mp4"
            if not raw_mp4.is_file():
                raise FileNotFoundError(f"Missing rendered 3D beat clip: {raw_mp4}")
            # Pad/trim to exact beat timeline duration for millisecond lip/SFX sync
            synced_mp4 = tmp_dir / f"sync_{bid}.mp4"
            _run_ffmpeg(
                [
                    "ffmpeg", "-y", "-i", str(raw_mp4),
                    "-vf", f"scale=1920:1080,tpad=stop_mode=clone:stop_duration=4.0,trim=duration={target_dur:.3f},setpts=PTS-STARTPTS",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                    "-r", "24", "-pix_fmt", "yuv420p", str(synced_mp4),
                ],
                f"sync {bid}",
            )
            raw_mp4 = synced_mp4

        ov_mp4 = tmp_dir / f"ov_{bid}.mp4"
        _composite_beat_overlays(raw_mp4, b, tmp_dir, ov_mp4)
        final_segs.append(ov_mp4)
        print(f"Prepared segment {bid} ({target_dur:.2f}s)", flush=True)

    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in final_segs))

    # Concatenate video + mux mastered Kokoro/SFX/music audio cleanly
    _run_ffmpeg(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(audio_mp3),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-r", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        "final concat + mux",
    )
    print(f"ASSEMBLED FINAL VIDEO -> {out_mp4} ({out_mp4.stat().st_size / (1024*1024):.1f} MB)", flush=True)

    if preview_out is not None:
        preview_out = Path(preview_out)
        # Extract 9 story-representative frames across all 8 acts directly from the final MP4
        pick_ids = ["b01", "b06", "b09", "b14", "b21", "b23", "b31", "b36", "b37"]
        beats_by_id = {b["id"]: b for b in tl["beats"]}
        frame_paths, labels = [], []
        for idx, bid in enumerate(pick_ids):
            b = beats_by_id.get(bid)
            if not b:
                continue
            ts = b["audio_start_sec"] + min(2.0, max(0.5, b["audio_dur_sec"] * 0.45))
            ts_clamped = min(ts, max(0.5, tl["total_duration_sec"] - 1.5))
            fp = tmp_dir / f"pv_{idx}.png"
            _run_ffmpeg(
                ["ffmpeg", "-y", "-ss", f"{ts_clamped:.2f}", "-i", str(out_mp4), "-frames:v", "1", str(fp)],
                f"preview {bid}",
            )
            frame_paths.append(fp)
            labels.append(f"{bid}  {int(ts_clamped // 60)}:{int(ts_clamped % 60):02d}  ({b['set']})")
        make_contact_sheet(frame_paths, labels, preview_out, cols=3, thumb_size=(640, 360))
        print(f"Saved final preview contact sheet -> {preview_out}", flush=True)

    return out_mp4


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episode", default="episodes/ep01_8min")
    p.add_argument("--clips_dir", required=True)
    p.add_argument("--out", default="episodes/ep01_8min/out/ep01_final_1080p.mp4")
    p.add_argument("--audio", default=None)
    p.add_argument("--preview", default="episodes/ep01_8min/out/preview_sheet.png")
    args = p.parse_args()
    assemble_episode(args.episode, args.clips_dir, args.out, args.audio, args.preview)
