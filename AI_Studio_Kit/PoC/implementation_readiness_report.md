# Stage 9: Implementation Readiness Test Report — Re-Audit

*   **Target Document:** [agent_first_9x16_video_pipeline.md](file:///e:/Project/explaination_videos/docs/designs/agent_first_9x16_video_pipeline.md) (`DetailedRange`: L282–415)
*   **Date:** 2026-11-26
*   **Overall Verdict:** **FAIL — 5 Blockers, 8 Majors, 10 Nits** (all concrete runtime/contract issues remaining after B1–B7 updates).

---

## Part A: Implementation Readiness Audit (`egm-implementation-readiness`)

**Verdict: FAIL** — The Detailed Implementation Plan leaves multiple architectural, schema, CLI, and phasing decisions to the implementer and contains direct file-path/data-flow contradictions.

### Blockers

1. **[Blocker] `timeline.json` Loading & Remotion Composition Discovery Contradiction**
   * **Affected Scope**: L93, L154, L361, L366–L367, L391–L392, L409 (`MasterVideo.tsx`, `Root.tsx`, `remotion.config.ts`, `render_pipeline.py`)
   * **Finding & Guidance**: `timeline.json` is stored in Git at `projects/<video_id>/timeline.json` (L93, L154), while `remotion.config.ts` sets `publicDir` to `core/remotion/public` (L361) with only `core/remotion/public/media` junctioned to `$MEDIA_STORE_ROOT`. Yet L366 states `MasterVideo.tsx` reads `timeline.json` via `staticFile()`, which cannot access `projects/<video_id>/`. Additionally, the plan never specifies how `Root.tsx` (L367) or `npx remotion render` (L391–L392) selects `<video_id>`, passes `timeline.json`, or computes dynamic `durationInFrames`/`fps` (e.g., `calculateMetadata` + `--props` vs. writing `timeline.json` under `$MEDIA_STORE_ROOT/renders/<video_id>/`). Fix the contradiction and define the exact `inputProps`/`calculateMetadata` contract.

2. **[Blocker] Broken Phasing & Missing Test File Allowlist**
   * **Affected Scope**: L326 (Phase 0 Checkpoint), L352 (Phase 1 Checkpoint), L379 (Phase 2 Checkpoint), L394 (Phase 3 Item 13)
   * **Finding & Guidance**: Phase 0, 1, and 2 checkpoints require running `pytest tests/phase0/`, `pytest tests/phase1/`, and `npm test` (`tests/unit/`), respectively, but all `tests/` creation is deferred to Phase 3 Item 13 (L394) and listed only as directory globs rather than exact repo-relative file paths. Move each test suite into the phase whose checkpoint invokes it, and list exact test filenames to satisfy the write allowlist.

3. **[Blocker] Incomplete / Untyped Schemas & Missing Required Fields**
   * **Affected Scope**: L297–L306 (`core/schemas/models.py`), L315–L316, L323–L324, L343–L344, L350
   * **Finding & Guidance**: Several contracts force the implementer to invent data models:
     * `ProjectSpec`/`SceneSpec` (L301–L302) omit `voice_id`, `rate`, `ref_audio` (required by `TTSAdapter` at L315–L316) and `transparent` (required by `cache_runner.py` at L350).
     * `SceneSpec.sfx_cues: list[dict]` (L301), `Timeline.bgm.volume_keyframes: list`, and `Timeline.scenes[].assets` / `sfx` (L306) are untyped; `cue_frames` (L186) is missing from `Timeline` scene fields.
     * `AssetItem` (L305) lacks a `candidate_label` (needed to resolve `"S1:B, S2:A"` at L323), `AssetManifest` top-level fields are omitted, and `anchor.scale` is restricted to `0.0..1.0` without clarifying whether zoom-in (`> 1.0`) is disallowed or if `anchor` is optional pre-review.
     * Disk contracts for `audio/index.yaml` (L324), `ref_cues.json` (L344), Manim `meta.json` (L350), `skills/<id>/v<N>/meta.yaml` (L343), and `registry/*.yaml` (L343) have no schema definitions.

4. **[Blocker] Unspecified CLI Contracts & Core Algorithms Across Python Modules**
   * **Affected Scope**: L295, L315–L324, L332–L338, L344, L350, L385–L392, L410
   * **Finding & Guidance**: Implementers must guess CLI interfaces and core behaviors for nearly every script:
     * **`--variants` (`0.85x`/`1.0x`/`1.15x`)** (L391): Unspecified what is scaled (TTS audio `atempo`, `padding_ms`, `visual` `duration_ms`, or match-cut intervals?), how `timeline_compiler.py` accepts a pace multiplier, and whether 3 timeline files or sequential overwrites are used.
     * **3-fixture `remotion still`** (L390, L410): No CLI flag, composition ID, fixture data source, frame numbers, or output PNG paths.
     * **`extract_ref_cues.py`** (L295, L344): Dependency is `opencv-python-headless` (which lacks `cv2.legacy.TrackerCSRT` from `opencv-contrib`), yet no tracking algorithm, FFmpeg scene-change threshold, or CLI flags (`--video`, `--roi`, `--output`) are specified.
     * **`whisper_aligner.py`** (L317): No algorithm or fallback rule for aligning mismatched token counts between phonetic `spoken_text` and English-term `display_text`.
     * **`timeline_compiler.py`** (L336): No formula for computing `duration_in_frames` under `timing_authority="beat"` from `beat_markers_ms`, and no rule when `visual` overflow exceeds `1.12x` under `overflow_policy="speed_up"` (must fail with overflow error).
     * **`cache_runner.py`** (L350): No convention for resolving `style_ref: "manim_math_short@v1"` to a Python file path and `Scene` subclass name.
     * **`real_image_manager.py` / `timeline_compiler.py` / `tts/`** (L315, L323, L332): No CLI subcommands or flags defined.

5. **[Blocker] `remotion.config.ts` Path Contradiction, Missing Font Path & Skill Interfaces**
   * **Affected Scope**: L151 vs. L358/L361; L197/L349–L350; L365–L366, L372–L373
   * **Finding & Guidance**:
     * L151 places `remotion.config.ts` under `core/remotion/`, while L358/L361 place it at repo root (`remotion.config.ts`). Pick one canonical path.
     * L349–L350 require bundled Vietnamese `.ttf` fonts for Manim `XeLaTeX` and `font_hash`, but no repo path for those `.ttf` files is listed in any phase.
     * L365–L366 and L372–L373 omit the TypeScript prop interface passed from `MasterVideo.tsx` to `skillRegistry.ts` components, the Zod `schema.ts` fields for `match_cut_anchor@v1`, and the `MANIM_PARAMS_JSON` keys for `MathShortScene.py`.

### Majors

1. **[Major] Incomplete Repo-Relative File Allowlist**
   * **Affected Scope**: L375 (`templates/` & `registry/`), L297–L350 (`core/` Python packages)
   * **Finding & Guidance**: L375 lists basenames (`spec.template.yaml`, `content_index.yaml`, etc.) instead of explicit repo-relative paths (`templates/spec.template.yaml`, `registry/content_index.yaml`). Python package directories (`core/`, `core/schemas/`, `core/providers/`, `core/providers/tts/`, `core/providers/image/`, `core/providers/audio/`, `core/compiler/`, `core/manim/`) omit required `__init__.py` files from the file allowlist.

2. **[Major] High-Level Test Plan Missing Concrete Edge-Case Assertions**
   * **Affected Scope**: L398, L404–L406
   * **Finding & Guidance**: Test coverage is described in prose rather than specific test cases (happy path + edge cases). Missing explicit assertions for: Pydantic missing-field question output, `visual` overflow `> 1.12x` failing under `speed_up`, empty/single-entry `beat_markers_ms`, `FINAL` gate rejecting each failure mode (`pending_review`, missing `license_type`, `width < 1080`), and unit tests for `doctor.py` and `extract_ref_cues.py`.

3. **[Major] Unspecified `package.json` Script Commands & BGM Ducking Parameters**
   * **Affected Scope**: L293 (`package.json`), L366 (`MasterVideo.tsx`)
   * **Finding & Guidance**: L293 names scripts (`studio`, `studio:draft`, `compositions`, `lint`, `test`) without exact command strings (e.g., how `studio:draft` targets `core/remotion/src/draftIndex.ts`). L366 specifies BGM auto-ducking without numeric parameters (normal volume, ducked volume, attack/release frames).

### Nits

1. **[Nit] Orphaned `clean:cache` Reference**
   * **Affected Scope**: L272 vs. L293 / Phase 0–3
   * **Finding & Guidance**: L272 references a `clean:cache` command that is not scheduled in `package.json` or `core/scripts/`. Either add its file/script to the plan or remove the reference from L272.

2. **[Nit] `ruff check .` Omitted from Phase 0/1 Checkpoints**
   * **Affected Scope**: L326, L352 vs. L403
   * **Finding & Guidance**: Verification Plan (L403) requires `ruff check .`, but Phase 0 and Phase 1 checkpoints do not run it. Add `ruff check .` to Phase 0 and Phase 1 checkpoints for consistency.

---

## Part B: Codebase Details Audit (`egm-codebase-details`)

### 🔴 Blockers

1. **Blocker — `staticFile()` cannot read `projects/<video_id>/timeline.json` & `Root.tsx` lacks `calculateMetadata`**
   - **Scope**: `remotion.config.ts` (L361), `core/remotion/src/MasterVideo.tsx` (L366), `core/remotion/src/Root.tsx` (L367), `core/compiler/timeline_compiler.py` (L334); cf. L154.
   - **Discrepancy**: `Config.setPublicDir("core/remotion/public")` only serves files inside `core/remotion/public/` (and `$MEDIA_STORE_ROOT` via the `public/media` junction). `timeline.json` lives in the Git repo at `projects/<video_id>/timeline.json` (L154), outside `publicDir`, so `staticFile()` in `MasterVideo.tsx` (L366) will 404. Additionally, `Root.tsx` (L367) does not specify `calculateMetadata` (or `--props` / `delayRender`) to dynamically set `durationInFrames` and `fps` from `timeline.json` at composition registration time.
   - **Fix**: Either pass `timeline.json` via Remotion `--props` + `calculateMetadata` in `Root.tsx`, or write/mirror `timeline.json` inside `$MEDIA_STORE_ROOT` (`media/timelines/<video_id>.json`) and load it in `calculateMetadata` via `staticFile()`.

2. **Blocker — `opencv-python-headless` does not include OpenCV object trackers**
   - **Scope**: `pyproject.toml` (L295), `core/scripts/extract_ref_cues.py` (L344).
   - **Discrepancy**: L295 declares `opencv-python-headless` and L344 uses it to track an anchor ROI bounding box across frames. In OpenCV 4.5+, `TrackerCSRT` / `TrackerKCF` / `TrackerMIL` live in `cv2.legacy` inside **`opencv-contrib-python-headless`**, not `opencv-python-headless` (calling them raises `AttributeError`).
   - **Fix**: Switch dependency to `opencv-contrib-python-headless` (and specify `cv2.legacy.TrackerCSRT_create()`), or explicitly specify a non-contrib algorithm available in `opencv-python-headless` (e.g., `cv2.matchTemplate` or `cv2.calcOpticalFlowPyrLK`).

### 🟡 Majors

3. **Major — Missing required dependencies & pytest path config in `package.json` and `pyproject.toml`**
   - **Scope**: `package.json` (L293), `pyproject.toml` (L295), Checkpoints (L326, L352, L379).
   - **Discrepancy**:
     - `package.json` omits `react`, `react-dom`, and `@types/react`, which are required by Remotion v4 and `npx tsc --noEmit` for `.tsx` files.
     - `pyproject.toml` omits `python-dotenv` (needed to parse `.env` with `${MEDIA_STORE_ROOT}` interpolation from L292) and `[tool.pytest.ini_options] pythonpath = ["."]` (without which `pytest tests/phase0/` fails with `ModuleNotFoundError: No module named 'core'`).

4. **Major — `HF_HUB_OFFLINE=1` breaks `faster-whisper` first-run download & `Vieneu` local-dir kwarg omitted**
   - **Scope**: `.env.example` (L292), `core/providers/tts/vieneu_tts_adapter.py` (L316), `core/providers/tts/whisper_aligner.py` (L317).
   - **Discrepancy**:
     - L316 calls `Vieneu(mode="v3turbo")` pointing to `$MEDIA_STORE_ROOT/models/vienue-v3-turbo-enhanced`, but omits the actual SDK parameter `backbone_repo=os.environ["VIENEU_MODEL_DIR"]` (and `onnx_dir`).
     - Setting `HF_HUB_OFFLINE=1` globally in `.env` (L292) also forces `faster-whisper` (`WhisperModel("small", ...)`, L317) into offline mode via `huggingface_hub`, causing `LocalEntryNotFoundError` unless a pre-downloaded local Whisper model path (`WHISPER_MODEL_DIR` / `download_root`) is configured and checked by `doctor.py`.

5. **Major — `CaptionItem` & `whisper_aligner.py` mismatch `@remotion/captions` contract**
   - **Scope**: `core/schemas/models.py` (L300), `core/providers/tts/whisper_aligner.py` (L317).
   - **Discrepancy**: `@remotion/captions` defines `Caption.timestampMs` as `number | null` (L300 types it as non-nullable `int`) and requires leading spaces in `Caption.text` (e.g., `" word"`) for `createTikTokStyleCaptions()` word spacing. L317 does not specify how `timestampMs` is computed (e.g., midpoint `(startMs + endMs) // 2` or `None`), whether leading spaces are preserved, or the reconciliation rule when `faster-whisper` ASR (`word_timestamps=True`) outputs slightly different tokens than `spoken_text`/`display_text`.

6. **Major — FFmpeg `loudnorm` post-render omits `-c:v copy`, `-ar 48000`, and pass mode**
   - **Scope**: `core/scripts/render_pipeline.py` (L392), Verification Plan (L411).
   - **Discrepancy**: Invoking FFmpeg `-af loudnorm=I=-14:TP=-1.5:LRA=11` on `.tmp.mp4` without `-c:v copy` triggers a slow, lossy video re-encode, and without `-c:a aac -ar 48000` `loudnorm` upsamples audio to 192 kHz (breaking standard MP4/AAC playback). Also does not specify single-pass vs two-pass `loudnorm` (two-pass is required for accurate linear `-14 LUFS`).

7. **Major — Incomplete Remotion CLI commands in `render_pipeline.py` and Verification Plan**
   - **Scope**: `core/scripts/render_pipeline.py` (L390–392), Verification Plan (L409–410).
   - **Discrepancy**: `npx remotion render --scale=0.5` / `--scale=1` omit required `<composition-id>`, `<output-location>`, and `--props` arguments. Similarly, `3-fixture remotion still` (L390, L410) omits composition ID, `--frame`, and fixture `--props` injection.

### 🔵 Nits

8. **Nit — Windows NTFS junction method unspecified in `doctor.py`**
   - **Scope**: `core/scripts/doctor.py` (L310).
   - **Discrepancy**: Explicitly specify `cmd /c mklink /J` via `subprocess.run` rather than `os.symlink()`, which fails on Windows without Admin/Developer Mode (`WinError 1314`).

9. **Nit — `--variants` (`0.85x` / `1.0x` / `1.15x`) missing from `timeline_compiler.py` spec**
   - **Scope**: `core/compiler/timeline_compiler.py` (L332–338), `core/scripts/render_pipeline.py` (L391).
   - **Discrepancy**: L391 introduces `--variants` (`0.85x`/`1.0x`/`1.15x`), but `timeline_compiler.py` does not define a `pace_multiplier` parameter or state whether it scales only visual cut/padding durations or also audio speed (`atempo`).

10. **Nit — Verify `blaze-voice-ai/vienue-v3-turbo-enhanced` local snapshot layout in `doctor.py`**
    - **Scope**: `core/scripts/doctor.py` (L310), `core/providers/tts/vieneu_tts_adapter.py` (L316).
    - **Discrepancy**: Since `blaze-voice-ai/vienue-v3-turbo-enhanced` is a gated HF repo pre-exported to `$MEDIA_STORE_ROOT/models/vienue-v3-turbo-enhanced`, `doctor.py` should verify that `VIENEU_MODEL_DIR` exists and contains the expected ONNX snapshot files before Phase 0 TTS runs.

---

## Part C: Style Re-Audit (`egm-style`, DetailedRange: Lines 282–415)

### Majors

1. **Severity**: Major
   **Affected Scope**: Line 363 (`Phase 2` → item 9, `fonts.ts`)
   **Style Rationale**: Uncalibrated absolute claim — *"bảo đảm không lỗi font dấu tiếng Việt"* guarantees zero Vietnamese diacritic errors, which font bundling alone cannot prove (glyph clipping/overlap still requires the still check on line 390). **Action: `CALIBRATE`** — state the concrete mechanism instead (e.g., *"nạp bộ font cục bộ hỗ trợ đầy đủ dấu tiếng Việt để tránh fallback font hệ thống"*).

2. **Severity**: Major
   **Affected Scope**: Line 411 (`Verification Plan`, step 4)
   **Style Rationale**: Unmeasurable acceptance threshold — *"quanh `-14 LUFS`"* has no pass/fail tolerance band. Specify an explicit bound (e.g., `-14.0 ± 1.0 LUFS`, `TP <= -1.5 dBTP`).

3. **Severity**: Major
   **Affected Scope**: Line 375 (`Phase 2` → item 11)
   **Style Rationale**: Ambiguous directory-to-file mapping — `` `templates/` & `registry/` (`spec.template.yaml`, `meta.template.yaml`, `skill_meta.template.yaml`, `content_index.yaml`, `skills_index.yaml`) `` lumps 5 files into one parenthetical across two directories. Split explicitly into `` `templates/` (`spec.template.yaml`, `meta.template.yaml`, `skill_meta.template.yaml`) `` and `` `registry/` (`content_index.yaml`, `skills_index.yaml`) ``.

4. **Severity**: Major
   **Affected Scope**: Line 358 (`Phase 2` → item 9) vs. Line 151 (`Technical Plan` §2)
   **Style Rationale**: Path notation conflict — line 358 places `remotion.config.ts` at repo root (consistent with line 361's `"core/remotion/src/index.ts"`), whereas line 151 lists `remotion.config.ts` inside `core/remotion/`. Make the exact path unambiguous and consistent across both sections.

### Nits

5. **Severity**: Nit
   **Affected Scope**: Line 323 (`Phase 0` → item 5, `real_image_manager.py`)
   **Style Rationale**: Inconsistent path prefix within one sentence — uses `$MEDIA_STORE_ROOT/assets/originals/` then drops the prefix for `assets/proxies/`. Write `$MEDIA_STORE_ROOT/assets/proxies/`.

6. **Severity**: Nit
   **Affected Scope**: Lines 293, 379, 403, 409 (`package.json`, `Phase 2 Checkpoint`, `Verification Plan`)
   **Style Rationale**: Inconsistent CLI invocation — line 293 defines npm scripts (`studio`, `compositions`), line 379 runs `npm run compositions`, while lines 403 and 409 switch to `npx remotion compositions` and `npx remotion studio`. Pick one convention throughout.

7. **Severity**: Nit
   **Affected Scope**: Lines 292 & 316 (`Phase 0` → items 1 & 4)
   **Style Rationale**: Confusable spelling without inline cue — `TTS_PROVIDER=vieneu-v3-turbo-enhanced` sits beside `models/vienue-v3-turbo-enhanced` (`vieneu` vs `vienue`). Because the upstream repo slug uses `vienue` (OQ1, line 49), add a brief `(đúng theo slug repo gốc)` note or ensure readers don't "fix" the folder name and break offline loading.

8. **Severity**: Nit
   **Affected Scope**: Lines 305–306 & Line 372 (`Phase 0` → item 2; `Phase 2` → item 10)
   **Style Rationale**: Inconsistent schema/range notation — `0.0..1.0` and `{ x: float, y: float, scale: float }` (line 305) vs. `0..1` and `{x, y, scale}` (line 372); line 306 also omits field types inside `Timeline.scenes` and `volume_keyframes: list` while lines 300–305 type every field. Standardize formatting.

9. **Severity**: Nit
   **Affected Scope**: Lines 299, 397, 398
   **Style Rationale**: Filler adjectives — *"Định nghĩa đầy đủ schema"* (line 299), *"chạy E2E hoàn chỉnh"* (line 397), *"Bộ kiểm thử hợp đồng chi tiết"* (line 398). Drop `đầy đủ`, `hoàn chỉnh`, and `chi tiết`.

10. **Severity**: Nit
    **Affected Scope**: Lines 326, 352, 379 (`Phase 0/1/2 Checkpoints`)
    **Style Rationale**: Formatting hierarchy — each `* **Phase N Checkpoint**:` bullet sits directly under the last `####` file item of its phase, visually attaching to that item rather than the phase; Phase 3 omits a matching checkpoint before `### Verification Plan`. Use a consistent standalone `**Phase N Checkpoint**` paragraph or `####` subheading.

11. **Severity**: Nit
    **Affected Scope**: Line 377 (`Phase 2` → item 11)
    **Style Rationale**: Incomplete scope line — mentions only the template files and omits the initial state of `content_index.yaml` and `skills_index.yaml` (e.g., initialized as empty YAML index files for `sync_registry.py`).

12. **Severity**: Nit
    **Affected Scope**: Line 410 (`Verification Plan`, step 3)
    **Style Rationale**: Unstated inspection method — *"kiểm tra không cắt dấu chồng tiếng Việt và nằm trong Safe-Zone 9:16"* does not state whether verification is visual inspection of the rendered PNGs or an automated check. State the method explicitly.
