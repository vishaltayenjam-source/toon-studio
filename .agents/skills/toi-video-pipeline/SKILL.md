---
name: toi-video-pipeline
description: Reusable runbook for TOI-style 3D episode production in toon-studio — covers CPU audio/timeline generation (Kokoro ONNX), Colab T4 headless Blender 5.2 LTS EEVEE rendering, CPU-only fast assembly (captions, HUD, cutaways, Release publishing), and Tier 1 vs Tier 2 visual upgrades with zero wasted GPU hours.
---

# TOI Video Pipeline (`toon-studio`)

Verified production workflow derived from the checked-in `toi_engine/`, `episodes/ep01_8min/`, and `.github/workflows/` files.

## Repo Boundaries

- **`toi_engine/` (reusable engine, zero episode coupling):**
  - `audio_gen.py` — Kokoro ONNX voiceover, 30 procedural SFX WAVs, 5 music beds, `master_audio.mp3`, `timeline.json`, QC report.
  - `cutaways.py` — 13 bold `512x512` RGBA face decals (3x supersample), 7 `1920x1080` 2D cutaway cards, `make_hud_badge()`, `make_contact_sheet()`.
  - `textures.py` — 17 painted 2D environment PNGs (`wood_bedroom.png`, `rug_bedroom.png`, `win_*.png`, `clock_*.png`, `gym_scoreboard.png`, `floor_*.png`, posters).
  - `shader.py` — Linear-space `#241646` ink outlines, 2-tone cel shaders (`ShaderNodeShaderToRGB` + constant `ColorRamp`), painted env shaders, `configure_eevee_standard()`.
  - `camera.py` — `make_camera()`, `set_camera_shot()` tracked framing helpers.
  - `character.py` — Pure `EMPTY` pivot character builder (`build_character`, `set_expression`, `set_watch_color`, `apply_pose`); zero armatures.
  - `sets.py` — Outline-free painted 3D sets (`bedroom`, `kitchen`, `school_gym`, `city_bridge`) + `setup_world_lighting()`.
  - `proof_pack.py` — 9-shot 540p CPU keyframe renderer used by `.github/workflows/toi_proof_540p.yml`.
  - `render_shot.py` — Animated shot renderer (per-beat MP4, warm-shader grouped mode).
  - `colab_t4_job.py` — Remote Colab T4 orchestrator (NVIDIA check, deps, Blender install, bundle extract, GPU render, clip archive).
  - `assemble.py` — CPU FFmpeg final stitcher (3D clips + cutaway zoompans + HUD pills + pop-captions + `master_audio.mp3` + 9-panel `preview_sheet.png`).
- **`episodes/epXX_*/` (per-episode isolated folders):**
  - `episodes/ep01_8min/`: `script.json` (beat definitions/narration/SFX/HUD/cutaways), `timeline.json` (measured timestamps from `audio_gen.py`), `thumbnail.jpg` (release thumbnail). Generated/ignored dirs: `assets/faces/` (13 PNGs), `assets/textures/` (17 PNGs), `cutaways/` (7 PNGs), `audio/` (`beats/*.wav`, `sfx/*.wav`, `master_raw.wav`, `master_audio.mp3`), `proof/` (contact sheets).
- **`toon_engine/` (legacy 3s test — strictly untouched):**
  - Never modify `toon_engine/teen_hero.py` (verbatim original) or legacy `toon_test_3s.yml`.

## Verified Stage Order & Exact Tool Map

### Stage 1 — CPU Audio & Timeline (`prepare-audio-cpu`)
- Workflow job: `prepare-audio-cpu` in `.github/workflows/toi_render_colab_t4.yml` (skipped when `probe_only=true`).
- Deps: `apt-get install ffmpeg espeak-ng python3-pip` + `pip install kokoro-onnx numpy scipy soundfile pillow`.
- Cached weights (`~/.cache/kokoro`, cache key `kokoro-v1.0-onnx-weights`):
  - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx`
  - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin`
- Command: `python3 toi_engine/audio_gen.py`
  - Voice blend: `am_michael`/`am_puck` narrator; `am_michael`/`am_fenrir` in Act 7.
  - Outputs: `episodes/ep01_8min/audio/master_audio.mp3` and `episodes/ep01_8min/timeline.json` + printed QC report (`ebur128`, RMS, clipping, silence gaps).
- Artifact uploaded: `ep01-audio` (`episodes/ep01_8min/audio/master_audio.mp3`, `episodes/ep01_8min/timeline.json`). Note: `actions/upload-artifact@v4` preserves the `audio/` subdir, so downstream jobs locate files via `find`.

### Stage 2 — Pre-Render Assets & Colab T4 3D Render (`render-t4`)
- Optional CPU-only visual gate first: `.github/workflows/toi_proof_540p.yml` (`LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe xvfb-run -a ./blender/blender -b --factory-startup --python-exit-code 1 -P toi_engine/proof_pack.py` → Release `ep01-proof-540p`).
- Full 3D render workflow: `.github/workflows/toi_render_colab_t4.yml` (`workflow_dispatch` inputs: `resolution` `1080|540` default `"1080"`, `samples` default `"2"`, `fps` default `"12"`, `beats` default `"all"`, `probe_only` default `false`).
- Auth & Secrets:
  - Required GitHub Secret: `COLAB_ADC_JSON` (staged to `/tmp/adc.json` with `umask 077` + `chmod 600`, exported via `GOOGLE_APPLICATION_CREDENTIALS=/tmp/adc.json`).
  - CLI: `google-colab-cli` invoked with `--auth=adc` (`sessions`, `usage`, `new -s ep01-t4 --gpu T4`, `upload`, `exec --timeout <HARD_LIMIT> --env ... -f toi_engine/colab_t4_job.py`, `download`, `stop`).
  - Hard limits: `HARD_LIMIT=600` (`probe_only=true`), `HARD_LIMIT=4200` (full render); `render-t4` job `timeout-minutes: 80`.
- Minimal bundle uploaded to `/content/toi_bundle.tar.gz`: `toi_engine`, `episodes/ep01_8min/script.json`, `episodes/ep01_8min/timeline.json` (no GitHub token leaves the runner).
- Remote execution order inside `toi_engine/colab_t4_job.py`:
  1. `ensure_nvidia_gpu()` via `nvidia-smi`.
  2. `install_system_deps()` (`xvfb`, `libgl1`, `libegl1`, `libglu1-mesa`, `libxi6`, `libxkbcommon0`, `libsm6`, `libxrender1`, `libxcursor1`, `libxinerama1`, `libxrandr2`, `libvulkan1`, `ffmpeg`, `curl`, `xz-utils`, `python3-pil`).
  3. `inspect_egl_vulkan()` (checks ICD paths, creates `10_nvidia.json` only if missing).
  4. `install_blender()` — exact pinned version **`5.2.5`** LTS:
     `https://download.blender.org/release/Blender5.2/blender-5.2.5-linux-x64.tar.xz` → `/content/blender/blender`.
  5. `extract_bundle()` → `/content/toon-studio`, then runs `python3 toi_engine/cutaways.py` (13 face decals + 7 cutaways) and `python3 toi_engine/textures.py` (17 painted textures).
  6. Runs `render_shot.py` (which imports `camera.py`, `character.py`, `sets.py`, `shader.py`) with `LIBGL_ALWAYS_SOFTWARE` and `GALLIUM_DRIVER` removed, and `__GLX_VENDOR_LIBRARY_NAME=nvidia`, `__NV_PRIME_RENDER_OFFLOAD=1`:
     ```bash
     xvfb-run -a /content/blender/blender -b --factory-startup --python-exit-code 1 \
       --gpu-backend opengl \
       -P toi_engine/render_shot.py -- \
       --episode episodes/ep01_8min \
       --out_dir /content/clips \
       --beats <beats> \
       --res <res> \
       --fps <fps> \
       --samples <samples> \
       --skip_cutaways \
       --skip_existing
     ```
  7. Archives `/content/clips/*.mp4` → `/content/ep01_clips.tar.gz`, downloaded and uploaded as artifact `ep01-clips`.
- **Warm-shader grouped mode (`render_shot.py`):**
  - Groups non-cutaway beats by `set_order = {"bedroom": 0, "kitchen": 1, "school_gym": 2, "city_bridge": 3}` sorted by `(set_order, int(night), bid)`.
  - Calls `bpy.ops.wm.read_factory_settings(use_empty=True)` only on `first_beat=True`; subsequent beats call `_clear_scene_keep_shaders()` keeping `bpy.data.materials` warm (drops only `_NIGHT_SWAP_MATS` when `bedroom` flips `night`). Explicitly refreshes `set_watch_color()` and `set_expression()` each beat.
  - Expected timing on Tesla T4: **`~80–85s` cold first-frame shader compile**, then **`~0.50–0.59s/f` warm frames**.
  - Guards: prints `GPU_RENDERER_ACTIVE` on frame 0 and aborts on `llvmpipe`/`softpipe`/`swrast` or if warm avg of frames 2–3 exceeds `3.5s/f`. Live stdout streamed line-by-line via `run_stream()` (`Popen`, `flush=True`).
  - `render_shot.py` encodes each beat MP4 immediately (`-framerate <fps>` → `-c:v libx264 -preset fast -crf 17 -r 24 -pix_fmt yuv420p`) and deletes frame PNGs.
- **Mandatory teardown (`if: always()` in `toi_render_colab_t4.yml`):**
  - Stops the Colab VM directly with GNU `timeout` — **does NOT call `colab exec` (`runtime.unassign()`) in teardown** because a busy kernel hangs `colab exec` before `colab stop` runs:
    - `timeout -k 5 45 colab --auth=adc stop -s "${SESSION_NAME}" || true`
    - Queries `colab --auth=adc sessions` and releases any orphaned `[?]` server-side endpoints by ID (`timeout -k 5 30 colab --auth=adc stop -s "${EP}" || true`).
    - Scrubs credentials: `shred -u /tmp/adc.json 2>/dev/null || rm -f /tmp/adc.json`.
  - Pre-clean step runs the same `[?]` orphan endpoint cleanup before `colab new`.

### Stage 3 — CPU-Only Fast Assembly (`toi_assemble_only.yml`)
- Workflow: `.github/workflows/toi_assemble_only.yml` (`ubuntu-latest`, `timeout-minutes: 35`, **0 Colab GPU cost**).
- Exact input: `source_run_id` (default `"52194040380"`) — fetches `ep01-audio` and `ep01-clips` artifacts from that prior run via `actions/download-artifact@v4` with `run-id: ${{ inputs.source_run_id }}` and `github-token: ${{ github.token }}`.
- Steps: locates `timeline.json`, `master_audio.mp3`, and `ep01_clips.tar.gz` via `find`, unpacks clips to `/tmp/clips`, runs `python3 toi_engine/cutaways.py`, then runs:
  ```bash
  python3 -m toi_engine.assemble \
    --episode episodes/ep01_8min \
    --clips_dir /tmp/clips \
    --audio episodes/ep01_8min/audio/master_audio.mp3 \
    --out episodes/ep01_8min/out/ep01_final_1080p.mp4 \
    --preview episodes/ep01_8min/out/preview_sheet.png
  ```
- `assemble.py` generates Ken Burns zoompan MP4s for cutaway beats, pads/trims 3D beats to exact `timeline.json` durations (`tpad` + `trim`), overlays `make_hud_badge()` + bottom-center pop-captions, muxes `master_audio.mp3` (`aac 192k 48000 Hz`, `-r 24 -pix_fmt yuv420p -movflags +faststart`), and builds a 9-panel `preview_sheet.png` (`b01, b06, b09, b14, b21, b23, b31, b36, b37`).
- QC & preview step runs `ffprobe` and writes 24s `ep01_hook_preview.mp4` (`854x480`, `crf 26`, `aac 96k`).
- Uploads artifact `ep01-final-1080p` and publishes `ep01_final_1080p.mp4`, `preview_sheet.png`, `ep01_hook_preview.mp4`, `master_audio.mp3`, `thumbnail.jpg`, `timeline.json` to GitHub Release `ep01-final-1080p` using `${{ github.token }}` (never upload releases from local proxy VMs).

### Stage 4 — Release QC & REA Verification
- Primary artifacts on Release `ep01-final-1080p`: `preview_sheet.png`, `ep01_hook_preview.mp4`, `ep01_final_1080p.mp4`, `master_audio.mp3`, `thumbnail.jpg`, `timeline.json`.
- Fetch previews into the artifact dir when `release-assets.githubusercontent.com` is reachable:
  ```bash
  gh release download ep01-final-1080p \
    -p "preview_sheet.png" -p "ep01_hook_preview.mp4" \
    -D "<artifact_dir>" --clobber
  ```
- Inspect `ffprobe` output & `assemble-and-publish` summary from GitHub Actions logs:
  ```bash
  gh api "repos/vishaltayenjam-source/toon-studio/actions/jobs/<JOB_ID>/logs" \
    --allow-escape-sequences | grep -E "ASSEMBLED|codec_name=|width=|height=|r_frame_rate=|sample_rate=|channels=|duration=|size=|bit_rate="
  ```
- Note: in sandboxed remote VMs, `release-assets.githubusercontent.com` and Azure blob log hosts (`productionresultssa*.blob.core.windows.net`) can be intermittently blocked; report the block transparently rather than fabricating QC results. Use `gh release view ep01-final-1080p --json assets` (`api.github.com`) to confirm published asset names/sizes.

## Workflow Decision Matrix

| Change Tier | Examples | Workflow to Run | GPU Cost |
| --- | --- | --- | :---: |
| **Tier 1 (Assembly / 2D)** | Captions, HUD placement/badges, cutaway cards or animation, micro-cuts/zooms on existing 1080p clips, SFX/music remix, Release metadata | `toi_assemble_only.yml` (with cached `source_run_id`) | **0 Colab GPU** |
| **Tier 2 (3D / Animation)** | `character.py` rigs/poses, `sets.py` props/crowds/lighting, `shader.py`, `render_shot.py` camera/framing/expressions, new beats or shots | `toi_proof_540p.yml` (CPU check, optional) → `toi_render_colab_t4.yml` | **Colab T4** |

## Guardrails

1. **Never** modify verified Colab GPU launch flags (`xvfb-run -a`, `--gpu-backend opengl`, `__GLX_VENDOR_LIBRARY_NAME=nvidia`, `__NV_PRIME_RENDER_OFFLOAD=1`), warm-shader guards, or direct `colab stop` + `[?]` endpoint cleanup + ADC scrub teardown unless explicitly requested.
2. **Never** trigger `toi_render_colab_t4.yml` (Colab T4) for CPU-only Tier 1 tweaks — reuse cached clips via `toi_assemble_only.yml`.
3. **Never** leave `colab exec` inside `if: always()` teardown (prevents busy-kernel hangs before `colab stop`).
4. **Never** run recurring polling loops while GitHub Actions executes — return the run URL so the user can monitor progress in Chrome.
5. **Never** stage/commit secrets, ADC JSON, downloaded previews, rendered MP4s, or generated local `assets/`/`audio/`/`proof/` folders.
6. **Never** touch `toon_engine/teen_hero.py`.
