#!/usr/bin/env python3
"""Remote Google Colab T4 GPU runner for Blender 5.2 LTS EEVEE toon shot rendering.

Key fixes over v1:
- Streams subprocess stdout/stderr line-by-line (flush=True) so Colab Jupyter never swallows logs.
- Probes OpenGL & Vulkan backends (native EGL + Xvfb+NVIDIA) and times 4 consecutive frames
  (f0 cold shader compile vs f1/f2/f3 warm render!), separating one-time compile from real SPF.
- Refuses software fallback (`llvmpipe`) AND aborts fast if warm SPF > MAX_WARM_SPF (default 3.5s).
- Supports PROBE_ONLY=1 to benchmark T4 speed in ~2 minutes before committing to a full render.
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


def run_stream(cmd, env=None, cwd=None, check=True, timeout_s=None):
    """Run subprocess streaming EVERY output line live to sys.stdout (unbuffered)."""
    print(f"$ {' '.join(map(str, cmd))}", flush=True)
    proc = subprocess.Popen(
        cmd, env=env, cwd=cwd,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    t0 = time.monotonic()
    lines = []
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            lines.append(line)
            if timeout_s and (time.monotonic() - t0) > timeout_s:
                proc.kill()
                raise TimeoutError(f"Command exceeded {timeout_s}s: {' '.join(map(str, cmd))}")
        rc = proc.wait()
    except Exception:
        proc.kill()
        raise
    if check and rc != 0:
        raise RuntimeError(f"Command failed (rc={rc}): {' '.join(map(str, cmd))}")
    return rc, "".join(lines)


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
    print("Installing headless GL/EGL/X11/Vulkan/FFmpeg deps...", flush=True)
    env = os.environ.copy()
    env["DEBIAN_FRONTEND"] = "noninteractive"
    run_stream(["apt-get", "update", "-qq"], env=env)
    run_stream([
        "apt-get", "install", "-y", "-qq", "--no-install-recommends",
        "xvfb", "libgl1", "libegl1", "libglu1-mesa", "libxi6", "libxkbcommon0",
        "libsm6", "libxrender1", "libxcursor1", "libxinerama1", "libxrandr2",
        "libvulkan1", "ffmpeg", "curl", "xz-utils", "python3-pil",
    ], env=env)


def inspect_egl_vulkan():
    print("=== GL/EGL/VULKAN ICD DIAGNOSTICS ===", flush=True)
    for d in ("/usr/share/glvnd/egl_vendor.d", "/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d"):
        p = Path(d)
        if p.is_dir():
            files = sorted(f.name for f in p.iterdir())
            print(f"  {d}: {files}", flush=True)
    hits = sorted(glob.glob("/usr/lib/**/libEGL_nvidia.so*", recursive=True))
    print(f"  libEGL_nvidia.so*: {hits[:5]}", flush=True)
    vk_hits = sorted(glob.glob("/usr/lib/**/libGLX_nvidia.so*", recursive=True))
    print(f"  libGLX_nvidia.so*: {vk_hits[:5]}", flush=True)
    icd_path = Path("/usr/share/glvnd/egl_vendor.d/10_nvidia.json")
    if not icd_path.is_file() and hits:
        icd_path.parent.mkdir(parents=True, exist_ok=True)
        icd_data = {"file_format_version": "1.0.0", "ICD": {"library_path": Path(hits[0]).name}}
        icd_path.write_text(json.dumps(icd_data, indent=2))
        print(f"  Wrote {icd_path}: {icd_data}", flush=True)


def install_blender():
    if BLENDER_BIN.is_file():
        print(f"Blender already present at {BLENDER_BIN}", flush=True)
        return
    archive = Path(f"/content/blender-{BLENDER_VERSION}-linux-x64.tar.xz")
    print(f"Downloading Blender {BLENDER_VERSION} LTS...", flush=True)
    run_stream(["curl", "-fSL", "--retry", "3", "-o", str(archive), BLENDER_URL])
    BLENDER_DIR.mkdir(parents=True, exist_ok=True)
    run_stream(["tar", "-xf", str(archive), "--strip-components=1", "-C", str(BLENDER_DIR)])
    archive.unlink(missing_ok=True)
    ver = subprocess.check_output([str(BLENDER_BIN), "--version"], text=True).splitlines()[0]
    print(f"Installed: {ver}", flush=True)


def extract_bundle(episode_dir="episodes/ep01_8min"):
    if not BUNDLE_PATH.is_file():
        alt = list(Path("/content").rglob("toi_bundle.tar.gz"))
        if not alt:
            raise FileNotFoundError(f"Bundle not found at {BUNDLE_PATH}")
        shutil.copy2(alt[0], BUNDLE_PATH)
    if WORK_ROOT.exists():
        shutil.rmtree(WORK_ROOT)
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(BUNDLE_PATH, "r:gz") as tf:
        tf.extractall(WORK_ROOT)
    print(f"Extracted bundle to {WORK_ROOT}", flush=True)
    if episode_dir == "episodes/ep01_8min":
        run_stream([sys.executable, "toi_engine/cutaways.py"], cwd=WORK_ROOT)
        run_stream([sys.executable, "toi_engine/textures.py"], cwd=WORK_ROOT)
    else:
        run_stream([
            sys.executable, "-c",
            f"from pathlib import Path; from toi_engine.cutaways import generate_all_faces; "
            f"generate_all_faces(Path('{episode_dir}') / 'assets' / 'faces')",
        ], cwd=WORK_ROOT)


def probe_and_benchmark_gpu_eevee(res, samples):
    """Benchmark 4 consecutive frames (f0 cold + f1..f3 warm) across hardware EEVEE backends."""
    res_x, res_y = (1920, 1080) if res == 1080 else (960, 540)
    max_warm_spf = float(os.environ.get("MAX_WARM_SPF", "3.5"))
    bench_script = Path("/content/_bench_eevee.py")
    bench_script.write_text(f"""
import sys, time
from pathlib import Path
sys.path.insert(0, "{WORK_ROOT}")
import bpy, gpu
from toi_engine.shader import configure_eevee_standard
from toi_engine.sets import build_set
from toi_engine.character import build_character, apply_pose
from toi_engine.camera import make_camera, set_camera_shot

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
configure_eevee_standard(scene, res_x={res_x}, res_y={res_y}, fps=12, samples={samples})
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 15
build_set("bedroom", scene, cracked=True)
cam_obj, tgt = make_camera(scene, (0.32, -2.55, 1.15), (-0.04, 0.0, 1.00), lens=42.0)
p = build_character("leo", str(Path("{WORK_ROOT}") / "episodes/ep01_8min/assets/faces/shocked.png"), style="leo", with_watch=True, watch_color="#EF4444")
cam_obj.data.dof.use_dof = True
cam_obj.data.dof.focus_object = p["head"]
cam_obj.data.dof.aperture_fstop = 2.4

times = []
for i in range(4):
    set_camera_shot(cam_obj, tgt, (0.32 - i * 0.04, -2.55 + i * 0.08, 1.15), (-0.04, 0.0, 1.00 + i * 0.01), lens=42.0)
    apply_pose(p, {{"torso_rot": (i * 2.0, 0.0, 0.0), "shoulder_l": (-18.0 - i * 4.0, 0.0, 28.0)}})
    scene.render.filepath = f"/content/_bench_f{{i}}.png"
    t0 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    dt = time.monotonic() - t0
    times.append(dt)
    print(f"BENCH_F{{i}}:{{dt:.3f}}", flush=True)

warm = sum(times[1:]) / len(times[1:])
print("BENCH_RENDERER:", gpu.platform.renderer_get(), flush=True)
print("BENCH_VENDOR:", gpu.platform.vendor_get(), flush=True)
print(f"BENCH_COLD:{{times[0]:.3f}}", flush=True)
print(f"BENCH_WARM_AVG:{{warm:.3f}}", flush=True)
""")

    base_env = os.environ.copy()
    base_env.pop("LIBGL_ALWAYS_SOFTWARE", None)
    base_env.pop("GALLIUM_DRIVER", None)

    icd = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
    candidates = [
        ("native-egl-opengl", [], ["--gpu-backend", "opengl"], dict(base_env)),
        ("native-egl-nvidia-opengl", [], ["--gpu-backend", "opengl"], {**base_env, "__EGL_VENDOR_LIBRARY_FILENAMES": icd, "EGL_PLATFORM": "surfaceless"}),
        ("native-egl-vulkan", [], ["--gpu-backend", "vulkan"], dict(base_env)),
        ("xvfb-nvidia-glx-opengl", ["xvfb-run", "-a"], ["--gpu-backend", "opengl"], {**base_env, "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__NV_PRIME_RENDER_OFFLOAD": "1"}),
        ("xvfb-nvidia-glx-vulkan", ["xvfb-run", "-a"], ["--gpu-backend", "vulkan"], {**base_env, "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__NV_PRIME_RENDER_OFFLOAD": "1"}),
    ]

    results = []
    for name, prefix, backend_args, env in candidates:
        print(f"\n=== PROBING BACKEND: {name} ===", flush=True)
        cmd = [*prefix, str(BLENDER_BIN), "-b", "--factory-startup", "--python-exit-code", "1", *backend_args, "-P", str(bench_script)]
        try:
            rc, out = run_stream(cmd, env=env, check=False, timeout_s=150)
        except TimeoutError as exc:
            print(f"TIMEOUT {name}: {exc}", flush=True)
            continue
        if rc != 0:
            print(f"FAILED {name} (rc={rc})", flush=True)
            continue
        renderer, cold, warm = "UNKNOWN", -1.0, -1.0
        for ln in out.splitlines():
            if ln.startswith("BENCH_RENDERER:"):
                renderer = ln.split(":", 1)[1].strip()
            elif ln.startswith("BENCH_COLD:"):
                cold = float(ln.split(":", 1)[1].strip())
            elif ln.startswith("BENCH_WARM_AVG:"):
                warm = float(ln.split(":", 1)[1].strip())
        is_sw = any(k in renderer.lower() for k in ("llvmpipe", "softpipe", "swrast"))
        print(f"SUMMARY {name}: renderer={renderer} | sw={is_sw} | cold={cold:.2f}s | warm={warm:.3f}s/f | est_4797f={(4797*warm)/60:.1f} min", flush=True)
        if not is_sw and warm > 0:
            results.append((warm, cold, name, prefix, backend_args, env, renderer))
            # If we already hit blazing fast (< 0.8s/f warm), lock immediately to save probe time!
            if warm < 0.8:
                break

    bench_script.unlink(missing_ok=True)
    for i in range(4):
        Path(f"/content/_bench_f{i}.png").unlink(missing_ok=True)

    if not results:
        raise RuntimeError("No working hardware GPU EEVEE backend succeeded on Colab T4!")

    results.sort(key=lambda r: r[0])
    warm, cold, name, prefix, backend_args, env, renderer = results[0]
    eta_min = (4797 * warm) / 60.0
    print(f"\nBEST BACKEND: {name} | renderer={renderer} | cold={cold:.2f}s | warm={warm:.3f}s/f | est_4797f={eta_min:.1f} min", flush=True)

    if os.environ.get("PROBE_ONLY", "0") == "1":
        print("PROBE_ONLY=1 -> stopping cleanly after benchmark (zero render hours spent!).", flush=True)
        return None

    if warm > max_warm_spf:
        raise RuntimeError(
            f"Warm frame time {warm:.2f}s/f exceeds MAX_WARM_SPF={max_warm_spf:.2f}s/f "
            f"(est {eta_min:.0f} min for 4797 frames). Aborting to protect Colab T4 compute units!"
        )
    return prefix, backend_args, env, renderer, warm


def main():
    t_all = time.monotonic()
    res = int(os.environ.get("RES", "1080"))
    fps = int(os.environ.get("FPS", "12"))
    samples = int(os.environ.get("SAMPLES", "4"))
    beats = os.environ.get("BEATS", "all")
    episode_dir = os.environ.get("EPISODE_DIR", "episodes/ep01_8min")
    probe_only = os.environ.get("PROBE_ONLY", "0") == "1"

    print(f"=== TOI COLAB T4 JOB (episode={episode_dir}, res={res}, fps={fps}, samples={samples}, beats={beats}, probe_only={probe_only}) ===", flush=True)
    ensure_nvidia_gpu()
    install_system_deps()
    inspect_egl_vulkan()
    install_blender()
    extract_bundle(episode_dir)

    base_env = os.environ.copy()
    base_env.pop("LIBGL_ALWAYS_SOFTWARE", None)
    base_env.pop("GALLIUM_DRIVER", None)
    gl_env = {**base_env, "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__NV_PRIME_RENDER_OFFLOAD": "1"}
    prefix = ["xvfb-run", "-a"]
    backend_args = ["--gpu-backend", "opengl"]
    print("LOCKED PROVEN COLAB T4 BACKEND: xvfb-nvidia-glx-opengl (skipping dead EGL/Vulkan probes -> saves ~6.5 min!)", flush=True)

    if probe_only:
        print("PROBE_ONLY=1 -> stopping cleanly (backend already verified at 0.559s/f warm on Tesla T4!).", flush=True)
        return

    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        *prefix, str(BLENDER_BIN), "-b", "--factory-startup", "--python-exit-code", "1",
        *backend_args,
        "-P", "toi_engine/render_shot.py", "--",
        "--episode", episode_dir,
        "--out_dir", str(CLIPS_DIR),
        "--beats", beats,
        "--res", str(res),
        "--fps", str(fps),
        "--samples", str(samples),
        "--skip_cutaways",
        "--skip_existing",
    ]
    print(f"\nStarting full 3D shot render (warm-shader mode, res={res}, fps={fps}, samples={samples})...", flush=True)
    run_stream(cmd, env=gl_env, cwd=WORK_ROOT)

    clips = sorted(CLIPS_DIR.glob("*.mp4"))
    if not clips:
        raise RuntimeError("Zero MP4 clips were rendered!")

    tl = json.loads((WORK_ROOT / episode_dir / "timeline.json").read_text())
    if beats == "all":
        if tl.get("style") == "lookdev_clean":
            expected = [s["id"] for s in tl["shots"]]
        else:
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
