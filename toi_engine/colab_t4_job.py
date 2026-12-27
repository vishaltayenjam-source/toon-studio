#!/usr/bin/env python3
"""Remote Google Colab T4 GPU runner for Blender 5.2 LTS EEVEE toon shot rendering.

Executed inside a headless Colab T4 runtime via `google-colab-cli`:
  colab --auth=adc exec -s ep01-t4 --timeout 5400 \\
    --env RES=1080 --env FPS=12 --env SAMPLES=4 --env BEATS=all \\
    -f toi_engine/colab_t4_job.py

Design notes:
- Verifies a real NVIDIA GPU via `nvidia-smi` and benchmarks 1 frame BEFORE rendering all beats,
  aborting loudly if Blender falls back to CPU software GL (`llvmpipe`).
- Renders only the 3D beats (`--skip_cutaways --skip_existing`); audio synthesis and final
  FFmpeg cutaway/caption/HUD assembly run on CPU GitHub Actions runners to save T4 GPU hours.
- Leaves `/content/ep01_clips.tar.gz` ready for `colab download`; teardown (`runtime.unassign()`
  + `colab stop`) happens in the caller workflow's `if: always()` step immediately after download.
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

BLENDER_VERSION = "5.2.5"
BLENDER_URL = f"https://download.blender.org/release/Blender5.2/blender-{BLENDER_VERSION}-linux-x64.tar.xz"
WORK_ROOT = Path("/content/toon-studio")
BLENDER_DIR = Path("/content/blender")
BLENDER_BIN = BLENDER_DIR / "blender"
CLIPS_DIR = Path("/content/clips")
BUNDLE_PATH = Path("/content/toi_bundle.tar.gz")
OUT_TAR = Path("/content/ep01_clips.tar.gz")


def run(cmd, env=None, cwd=None, check=True):
    print(f"$ {' '.join(map(str, cmd))}", flush=True)
    res = subprocess.run(cmd, env=env, cwd=cwd, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed (rc={res.returncode}): {' '.join(map(str, cmd))}")
    return res


def ensure_nvidia_gpu():
    res = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True, text=True,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(f"No NVIDIA GPU detected on Colab runtime!\n{res.stderr}")
    gpu_info = res.stdout.strip()
    print(f"GPU DETECTED: {gpu_info}", flush=True)
    return gpu_info


def install_system_deps():
    print("Installing headless GL/EGL/X11/FFmpeg deps...", flush=True)
    env = os.environ.copy()
    env["DEBIAN_FRONTEND"] = "noninteractive"
    run(["apt-get", "update", "-qq"], env=env)
    run([
        "apt-get", "install", "-y", "-qq", "--no-install-recommends",
        "xvfb", "libgl1", "libegl1", "libglu1-mesa", "libxi6", "libxkbcommon0",
        "libsm6", "libxrender1", "libxcursor1", "libxinerama1", "libxrandr2",
        "ffmpeg", "curl", "xz-utils", "python3-pil",
    ], env=env)


def ensure_nvidia_egl_icd():
    icd_path = Path("/usr/share/glvnd/egl_vendor.d/10_nvidia.json")
    if icd_path.is_file():
        print(f"EGL ICD exists: {icd_path} -> {icd_path.read_text().strip()}", flush=True)
        return
    hits = sorted(glob.glob("/usr/lib/**/libEGL_nvidia.so*", recursive=True))
    print(f"Searching libEGL_nvidia.so*: {hits[:5]}", flush=True)
    if hits:
        icd_path.parent.mkdir(parents=True, exist_ok=True)
        icd_data = {
            "file_format_version": "1.0.0",
            "ICD": {"library_path": Path(hits[0]).name},
        }
        icd_path.write_text(json.dumps(icd_data, indent=2))
        print(f"Wrote {icd_path}: {icd_data}", flush=True)
    else:
        print("WARNING: libEGL_nvidia.so* not found; will probe available GL/EGL backends.", flush=True)


def install_blender():
    if BLENDER_BIN.is_file():
        print(f"Blender already present at {BLENDER_BIN}", flush=True)
        return
    archive = Path(f"/content/blender-{BLENDER_VERSION}-linux-x64.tar.xz")
    print(f"Downloading Blender {BLENDER_VERSION} LTS...", flush=True)
    run(["curl", "-fSL", "--retry", "3", "-o", str(archive), BLENDER_URL])
    BLENDER_DIR.mkdir(parents=True, exist_ok=True)
    run(["tar", "-xf", str(archive), "--strip-components=1", "-C", str(BLENDER_DIR)])
    archive.unlink(missing_ok=True)
    ver = subprocess.check_output([str(BLENDER_BIN), "--version"], text=True).splitlines()[0]
    print(f"Installed: {ver}", flush=True)


def extract_bundle():
    if not BUNDLE_PATH.is_file():
        alt = list(Path("/content").rglob("toi_bundle.tar.gz"))
        if not alt:
            raise FileNotFoundError(f"Bundle not found at {BUNDLE_PATH}")
        found = alt[0]
        print(f"Found bundle at {found}", flush=True)
        shutil.copy2(found, BUNDLE_PATH)
    if WORK_ROOT.exists():
        shutil.rmtree(WORK_ROOT)
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(BUNDLE_PATH, "r:gz") as tf:
        tf.extractall(WORK_ROOT)
    print(f"Extracted bundle to {WORK_ROOT}", flush=True)
    # Generate 13 face decals & 17 painted textures locally (~3s on CPU)
    run([sys.executable, "toi_engine/cutaways.py"], cwd=WORK_ROOT)
    run([sys.executable, "toi_engine/textures.py"], cwd=WORK_ROOT)


def probe_and_benchmark_gpu_eevee(res, samples):
    """Test hardware EEVEE launch modes and benchmark 1 real frame at target resolution."""
    res_x, res_y = (1920, 1080) if res == 1080 else (960, 540)
    bench_script = Path("/content/_bench_eevee.py")
    bench_out = Path("/content/_bench_frame.png")
    bench_script.write_text(f"""
import sys, time
from pathlib import Path
sys.path.insert(0, "{WORK_ROOT}")
import bpy, gpu
from toi_engine.shader import configure_eevee_standard
from toi_engine.sets import build_set
from toi_engine.character import build_character
from toi_engine.camera import make_camera

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
configure_eevee_standard(scene, res_x={res_x}, res_y={res_y}, fps=12, samples={samples})
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 15
build_set("bedroom", scene, cracked=True)
cam_obj, _ = make_camera(scene, (0.32, -2.55, 1.15), (-0.04, 0.0, 1.00), lens=42.0)
p = build_character("leo", str(Path("{WORK_ROOT}") / "episodes/ep01_8min/assets/faces/shocked.png"), style="leo", with_watch=True, watch_color="#EF4444")
cam_obj.data.dof.use_dof = True
cam_obj.data.dof.focus_object = p["head"]
cam_obj.data.dof.aperture_fstop = 2.4
scene.render.filepath = "{bench_out}"
t0 = time.monotonic()
bpy.ops.render.render(write_still=True)
elapsed = time.monotonic() - t0
print("BENCH_RENDERER:", gpu.platform.renderer_get(), flush=True)
print("BENCH_VENDOR:", gpu.platform.vendor_get(), flush=True)
print(f"BENCH_ELAPSED:{{elapsed:.3f}}", flush=True)
""")

    base_env = os.environ.copy()
    base_env.pop("LIBGL_ALWAYS_SOFTWARE", None)
    base_env.pop("GALLIUM_DRIVER", None)

    icd = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
    candidates = [
        ("native-egl-default", [], dict(base_env)),
        ("native-egl-nvidia", [], {**base_env, "__EGL_VENDOR_LIBRARY_FILENAMES": icd, "EGL_PLATFORM": "surfaceless"}),
        ("xvfb-nvidia-glx", ["xvfb-run", "-a"], {**base_env, "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__NV_PRIME_RENDER_OFFLOAD": "1"}),
        ("xvfb-default", ["xvfb-run", "-a"], dict(base_env)),
    ]

    allow_cpu = os.environ.get("ALLOW_CPU_FALLBACK", "0") == "1"
    for name, prefix, env in candidates:
        print(f"\n--- Probing EEVEE backend: {name} ---", flush=True)
        bench_out.unlink(missing_ok=True)
        cmd = [*prefix, str(BLENDER_BIN), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(bench_script)]
        res_p = subprocess.run(cmd, env=env, capture_output=True, text=True)
        tail = (res_p.stdout + "\n" + res_p.stderr)[-1800:]
        print(tail, flush=True)
        if res_p.returncode != 0 or not bench_out.is_file():
            continue
        renderer = "UNKNOWN"
        elapsed = -1.0
        for ln in res_p.stdout.splitlines():
            if ln.startswith("BENCH_RENDERER:"):
                renderer = ln.split(":", 1)[1].strip()
            if ln.startswith("BENCH_ELAPSED:"):
                elapsed = float(ln.split(":", 1)[1].strip())
        is_sw = any(k in renderer.lower() for k in ("llvmpipe", "softpipe", "swrast"))
        if is_sw and not allow_cpu:
            print(f"REJECTED {name}: software renderer ({renderer}) detected!", flush=True)
            continue
        eta_min = (4797 * max(0.05, elapsed)) / 60.0
        print(f"LOCKED BACKEND: {name} | renderer={renderer} | 1-frame={elapsed:.2f}s | est 4797f={eta_min:.1f} min", flush=True)
        bench_out.unlink(missing_ok=True)
        bench_script.unlink(missing_ok=True)
        return prefix, env, renderer, elapsed

    raise RuntimeError("No hardware GPU EEVEE backend succeeded on Colab T4 (refusing silent CPU fallback).")


def main():
    t_all = time.monotonic()
    res = int(os.environ.get("RES", "1080"))
    fps = int(os.environ.get("FPS", "12"))
    samples = int(os.environ.get("SAMPLES", "4"))
    beats = os.environ.get("BEATS", "all")

    print(f"=== TOI COLAB T4 RENDER JOB (res={res}, fps={fps}, samples={samples}, beats={beats}) ===", flush=True)
    ensure_nvidia_gpu()
    install_system_deps()
    ensure_nvidia_egl_icd()
    install_blender()
    extract_bundle()

    prefix, gl_env, renderer, bench_spf = probe_and_benchmark_gpu_eevee(res, samples)

    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        *prefix, str(BLENDER_BIN), "-b", "--factory-startup", "--python-exit-code", "1",
        "-P", "toi_engine/render_shot.py", "--",
        "--episode", "episodes/ep01_8min",
        "--out_dir", str(CLIPS_DIR),
        "--beats", beats,
        "--res", str(res),
        "--fps", str(fps),
        "--samples", str(samples),
        "--skip_cutaways",
        "--skip_existing",
    ]
    print(f"\nStarting full 3D shot render ({renderer}, bench={bench_spf:.2f}s/f)...", flush=True)
    run(cmd, env=gl_env, cwd=WORK_ROOT)

    clips = sorted(CLIPS_DIR.glob("*.mp4"))
    if not clips:
        raise RuntimeError("Zero MP4 clips were rendered!")

    # Verify expected count when rendering all beats
    tl = json.loads((WORK_ROOT / "episodes/ep01_8min/timeline.json").read_text())
    if beats == "all":
        expected = [b["id"] for b in tl["beats"] if not b.get("cutaway")]
        got = {p.stem for p in clips}
        missing = [bid for bid in expected if bid not in got]
        if missing:
            raise RuntimeError(f"Missing expected 3D beat clips: {missing}")

    total_bytes = 0
    with tarfile.open(OUT_TAR, "w:gz") as tf:
        for c in clips:
            tf.add(c, arcname=c.name)
            total_bytes += c.stat().st_size
            print(f"  packed {c.name}: {c.stat().st_size / (1024*1024):.2f} MB", flush=True)

    elapsed_min = (time.monotonic() - t_all) / 60.0
    print(
        f"\nDONE! Packed {len(clips)} clips ({total_bytes / (1024*1024):.1f} MB raw -> "
        f"{OUT_TAR.stat().st_size / (1024*1024):.1f} MB tar.gz) in {elapsed_min:.1f} min.",
        flush=True,
    )


if __name__ == "__main__":
    main()
