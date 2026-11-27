# Goldfish Annotated Review Report

*   **Status:** resolved
*   **Target:** `docs/designs/agent_first_9x16_video_pipeline.md` (`Lines 282-415` + `Line 151` path alignment)

## Prioritized Findings & AI Suggestions

### [Issue 1] [`egm-implementation-readiness`, `egm-codebase-details`] - Severity: Blocker
*   **Affected Scope:** [Lines 358-367](docs/designs/agent_first_9x16_video_pipeline.md#L358-L367) (`Phase 2` — `remotion.config.ts`, `MasterVideo.tsx`, `Root.tsx`)
*   **Discrepancy Description:** `timeline.json` resides at `projects/<video_id>/timeline.json` (outside `core/remotion/public`), so `staticFile()` in `MasterVideo.tsx` will 404; `Root.tsx` lacks `calculateMetadata` / `--props` to dynamically resolve `durationInFrames` and `fps`.
*   **Rationale:** Remotion `publicDir` only serves files inside `core/remotion/public` (including `public/media` junction).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Mirroring compiled timelines to `$MEDIA_STORE_ROOT/timelines/<video_id>.json` (while retaining `projects/<video_id>/timeline.json` in Git) lets `Root.tsx` load them via `staticFile("media/timelines/<video_id>.json")` inside `calculateMetadata` driven by `inputProps.videoId`.
*   ***Proposed Edit:***
    *   Location: `timeline_compiler.py`, `Root.tsx`, `MasterVideo.tsx`, `render_pipeline.py`
    *   Change: `timeline_compiler.py` writes `projects/<video_id>/timeline.json` and mirrors it to `$MEDIA_STORE_ROOT/timelines/<video_id>.json` (or `timelines/<video_id>_<variant>.json`). `Root.tsx` defines `calculateMetadata` taking `inputProps: { timelinePath: string }` (defaulting to `"media/timelines/ep001_mvp_sample.json"`), fetches via `staticFile(props.timelinePath)`, and returns `{ durationInFrames: tl.total_frames, fps: tl.fps, props: { timeline: tl } }`.

### [Issue 2] [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 295, 344](docs/designs/agent_first_9x16_video_pipeline.md#L295) (`pyproject.toml`, `extract_ref_cues.py`)
*   **Discrepancy Description:** `opencv-python-headless` does not include `cv2.legacy.TrackerCSRT` / `TrackerKCF`; calling them raises `AttributeError`. CLI flags and FFmpeg scene threshold are unspecified.
*   **Rationale:** OpenCV 4.5+ moved trackers to `opencv-contrib-python-headless`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Switching to `opencv-contrib-python-headless` and locking the exact algorithm + CLI flags removes runtime crash and ambiguity.
*   ***Proposed Edit:***
    *   Location: `pyproject.toml` (L295) and `extract_ref_cues.py` (L344)
    *   Change: Replace `opencv-python-headless` with `opencv-contrib-python-headless`. Specify `extract_ref_cues.py --video <path> --roi x,y,w,h --scene-threshold 0.35 --output <ref_cues.json>` using FFmpeg `select='gt(scene,0.35)'` for shot cuts and `cv2.legacy.TrackerCSRT_create()` for anchor ROI tracking.

### [Issue 3] [`egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 326, 352, 379, 394-398](docs/designs/agent_first_9x16_video_pipeline.md#L326-L398) (`Phase 0–3 Checkpoints` & `tests/`)
*   **Discrepancy Description:** Phase 0, 1, and 2 checkpoints execute `tests/phase0/`, `tests/phase1/`, and `tests/unit/`, yet all tests are deferred to Phase 3 Item 13 as directory globs without concrete file paths.
*   **Rationale:** Checkpoints cannot pass if their test files are not created until Phase 3.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Placing each test file inside the phase that runs it guarantees every phase checkpoint is self-contained and verifiable.
*   ***Proposed Edit:***
    *   Location: Phase 0, Phase 1, Phase 2, Phase 3
    *   Change: Move explicit test files into their respective phases: Phase 0 (`tests/phase0/test_models.py`, `tests/phase0/test_tts_and_aligner.py`, `tests/phase0/test_image_and_audio.py`, `tests/phase0/test_doctor.py`), Phase 1 (`tests/phase1/test_timeline_compiler.py`, `tests/phase1/test_manim_cache_runner.py`, `tests/phase1/test_registry_and_cues.py`), Phase 2 (`tests/unit/skill_registry.test.ts`, `tests/unit/match_cut_anchor.test.ts`), and Phase 3 (`tests/e2e/test_render_pipeline.py`).

### [Issue 4] [`egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 297-306](docs/designs/agent_first_9x16_video_pipeline.md#L297-L306) (`core/schemas/models.py`)
*   **Discrepancy Description:** Missing required fields (`voice_id`, `rate`, `ref_audio`, `transparent`, `candidate_label`, `cue_frames`), untyped dicts/lists (`sfx_cues`, `volume_keyframes`, `assets`, `sfx`), overly restrictive `anchor.scale` (`0.0..1.0`), and missing disk schemas (`audio/index.yaml`, `ref_cues.json`, Manim `meta.json`, `skills/*/v*/meta.yaml`).
*   **Rationale:** Implementers would have to invent schemas across Python and Remotion.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Completing exact typed Pydantic models eliminates guesswork across all modules.
*   ***Proposed Edit:***
    *   Location: `core/schemas/models.py` (L297–306)
    *   Change: Add `default_voice_id`, `default_rate`, `default_ref_audio` to `ProjectSpec`; add optional `voice_id`, `rate`, `ref_audio`, `transparent: bool = False`, and typed `sfx_cues: list[SfxCue]` to `SceneSpec`; add `candidate_label: str | None` and `anchor: AnchorBox | None` (`x/y: 0.0..1.0`, `scale: 0.2..3.0`) to `AssetItem` + `AssetManifest(video_id, items)`; fully type `Timeline` (`bgm: { src, normal_volume=0.25, ducked_volume=0.08, attack_frames=6, release_frames=12 }`, `scenes[]` with `cue_frames: dict[str, int]`, `assets: list[TimelineAsset]`, `sfx: list[TimelineSfx]`); add `AudioIndex`, `RefCues`, `ManimMeta`, `SkillMeta`, `RegistryIndex`.

### [Issue 5] [`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`] - Severity: Blocker
*   **Affected Scope:** [Lines 151, 332-392](docs/designs/agent_first_9x16_video_pipeline.md#L332-L392) (CLI contracts, `remotion.config.ts`, Manim font path, Skill Props, `--variants`)
*   **Discrepancy Description:** `remotion.config.ts` path conflicts between L151 (`core/remotion/`) and L358 (repo root); Manim `.ttf` font path is unlisted; CLI flags for `timeline_compiler.py`, `--variants`, `remotion render`/`still`, and `cache_runner.py` (`style_ref` → Python class) are omitted; Remotion skill props interface and `MANIM_PARAMS_JSON` keys are undefined.
*   **Rationale:** Leaves concrete interfaces and CLI flags to implementer invention.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Locking exact paths, CLI contracts, and props interfaces resolves all ambiguity.
*   ***Proposed Edit:***
    *   Location: L151, Phase 1 (#6, #8), Phase 2 (#9, #10), Phase 3 (#12)
    *   Change: Lock `remotion.config.ts` at repo root (update L151); vendor `core/manim/fonts/BeVietnamPro-Regular.ttf` for XeLaTeX + `font_hash`; define CLI `timeline_compiler.py --video <id> --tier draft|final --pace 0.85|1.0|1.15` (scaling `padding_ms`, `visual` `duration_ms`, and `match_cut_anchor` interval; `beat` duration computed from `beat_markers_ms[-1] - beat_markers_ms[0]`; `visual` overflow `> 1.12x` fails with exit code 1); define `cache_runner.py` convention `skills/<style_id>/v<N>/impl/scene.py::MainScene` with `MANIM_PARAMS_JSON` keys (`title`, `formula_latex`, `highlight_color`, `duration_sec`); define `SkillComponentProps` (`scene`, `fps`, `tier`) and `MatchCutAnchor` Zod schema (`images`, `cutIntervalFrames`, `zoomScale`, `ease`); define exact `npx remotion render MasterVideo <out> --scale=... --props=...` and `npx remotion still SkillFixturePreview <out.png> --frame=15 --props=...`.

### [Issue 6] [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** [Lines 293-295](docs/designs/agent_first_9x16_video_pipeline.md#L293-L295) (`package.json`, `pyproject.toml`)
*   **Discrepancy Description:** `package.json` omits `react`, `react-dom`, `@types/react` and exact npm script commands; `pyproject.toml` omits `python-dotenv` and `[tool.pytest.ini_options] pythonpath = ["."]`.
*   **Rationale:** TypeScript build and pytest imports (`from core...`) will fail without these entries.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Adding exact dependencies, npm scripts, and pytest pythonpath makes Phase 0 and Phase 2 builds deterministic.
*   ***Proposed Edit:***
    *   Location: Phase 0 #1 (`package.json`, `pyproject.toml`)
    *   Change: Add `react`, `react-dom` (dependencies), `@types/react` (devDependencies), and exact scripts (`studio`: `remotion studio`, `studio:draft`: `remotion studio core/remotion/src/draftIndex.ts`, `compositions`: `remotion compositions`, `lint`: `eslint .`, `test`: `vitest run`); add `python-dotenv` and `[tool.pytest.ini_options] pythonpath = ["."]` to `pyproject.toml`.

### [Issue 7] [`egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 292, 310, 316-317](docs/designs/agent_first_9x16_video_pipeline.md#L292-L317) (`.env.example`, `doctor.py`, `vieneu_tts_adapter.py`, `whisper_aligner.py`)
*   **Discrepancy Description:** Setting `HF_HUB_OFFLINE=1` globally in `.env` breaks `faster-whisper` first-run download unless `WHISPER_MODEL_DIR` is configured; `vieneu_tts_adapter.py` omits exact kwargs `backbone_repo` and `onnx_dir`.
*   **Rationale:** `faster-whisper` uses `huggingface_hub` under the hood and fails with `LocalEntryNotFoundError` when `HF_HUB_OFFLINE=1` is global without a local model dir.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Scoping offline env var to `vieneu_tts_adapter.py` (with explicit `backbone_repo` + `onnx_dir`) and adding `WHISPER_MODEL_DIR` check in `doctor.py` prevents first-run failures.
*   ***Proposed Edit:***
    *   Location: `.env.example` (L292), `doctor.py` (L310), `vieneu_tts_adapter.py` (L316), `whisper_aligner.py` (L317)
    *   Change: Pass `backbone_repo=VIENEU_MODEL_DIR` and `onnx_dir=f"{VIENEU_MODEL_DIR}/onnx_update"` in `vieneu_tts_adapter.py` with `HF_HUB_OFFLINE=1` scoped to VieNeu; configure `WHISPER_MODEL_DIR` (or `download_root=$MEDIA_STORE_ROOT/models/whisper`) for `faster-whisper` and verify both model folders in `doctor.py`.

### [Issue 8] [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** [Lines 300, 317](docs/designs/agent_first_9x16_video_pipeline.md#L300-L317) (`CaptionItem`, `whisper_aligner.py`)
*   **Discrepancy Description:** `@remotion/captions` expects `timestampMs: number | null` and leading spaces on non-first tokens (`" word"`); `whisper_aligner.py` does not specify reconciliation when ASR token counts differ from `display_text`.
*   **Rationale:** Missing leading spaces concatenate captions without spaces in `createTikTokStyleCaptions()`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Aligning `CaptionItem` directly to `@remotion/captions` and defining `difflib.SequenceMatcher` + linear interpolation fallback keeps captions deterministic.
*   ***Proposed Edit:***
    *   Location: `core/schemas/models.py` (L300) and `whisper_aligner.py` (L317)
    *   Change: Type `CaptionItem.timestampMs: int | None` (set to `(startMs + endMs) // 2`), prefix non-first words with `" "`, and align ASR tokens to `display_text` via `difflib.SequenceMatcher` with linear time interpolation across unmatched spans.

### [Issue 9] [`egm-codebase-details`, `egm-style`] - Severity: Major
*   **Affected Scope:** [Lines 392, 411](docs/designs/agent_first_9x16_video_pipeline.md#L392-L411) (`render_pipeline.py`, `Verification Plan`)
*   **Discrepancy Description:** FFmpeg `loudnorm` post-render omits `-c:v copy -c:a aac -b:a 192k -ar 48000` and two-pass mode; Verification Plan uses unmeasurable `"quanh -14 LUFS"`.
*   **Rationale:** Omitting `-c:v copy` causes slow lossy video re-encode and `loudnorm` upsamples audio to 192 kHz unless `-ar 48000` is specified.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Specifying two-pass `loudnorm` with stream-copied video and explicit numeric pass/fail bounds fixes both runtime quality and verification clarity.
*   ***Proposed Edit:***
    *   Location: `render_pipeline.py` (L392) and `Verification Plan` (L411)
    *   Change: Run two-pass FFmpeg `loudnorm` (`I=-14:TP=-1.5:LRA=11`) with `-c:v copy -c:a aac -b:a 192k -ar 48000`, and verify `-14.0 ± 1.0 LUFS`, `TP <= -1.5 dBTP`.

### [Issue 10] [`egm-implementation-readiness`, `egm-style`] - Severity: Major
*   **Affected Scope:** [Lines 363, 375-377](docs/designs/agent_first_9x16_video_pipeline.md#L363-L377) (`fonts.ts`, `templates/`, `registry/`, Python packages)
*   **Discrepancy Description:** `fonts.ts` makes an uncalibrated guarantee (*"bảo đảm không lỗi font dấu tiếng Việt"*); Item 11 lumps 5 files across `templates/` & `registry/` without qualified paths or initial registry contents; Python packages omit `__init__.py` files.
*   **Rationale:** Clear file allowlists and calibrated claims prevent scope ambiguity.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Straightforward textual precision fix.
*   ***Proposed Edit:***
    *   Location: Phase 0–2 target file lists (`fonts.ts` L363, Item 11 L375–377)
    *   Change: Calibrate `fonts.ts` wording to *"nạp bộ font cục bộ hỗ trợ đầy đủ dấu tiếng Việt để tránh fallback font hệ thống"*; qualify exact paths `templates/spec.template.yaml`, `templates/meta.template.yaml`, `templates/skill_meta.template.yaml` and empty initial files `registry/content_index.yaml`, `registry/skills_index.yaml`; note `__init__.py` for Python packages under `core/`.

### [Issue 11] [`egm-implementation-readiness`, `egm-codebase-details`, `egm-style`] - Severity: Nit
*   **Affected Scope:** [Lines 272, 292, 310, 323, 326, 352, 379, 403-410](docs/designs/agent_first_9x16_video_pipeline.md#L272-L410) (Various Nits)
*   **Discrepancy Description:** Unspecified `cmd /c mklink /J` in `doctor.py`; orphaned `clean:cache` reference (L272); `ruff check .` omitted from Phase 0/1 checkpoints; inconsistent `npm run` vs `npx remotion` CLI calls and `$MEDIA_STORE_ROOT/assets/proxies/` prefix; missing `(đúng theo slug repo gốc)` note for `vienue-v3-turbo-enhanced`; unstated inspection method for 3-fixture still check; minor filler adjectives.
*   **Rationale:** Polish and consistency across all 4 phases.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Low-effort batch edits that eliminate every remaining inconsistency.
*   ***Proposed Edit:***
    *   Location: L272, L292, L310, L323, L326, L352, L379, L403–410
    *   Change: Specify `cmd /c mklink /J` in `doctor.py`; add `core/scripts/clean_cache.py` (or remove `clean:cache` ref); add `ruff check .` to Phase 0 & Phase 1 checkpoints; standardize on `npm run compositions` / `npm run studio` and `$MEDIA_STORE_ROOT/assets/proxies/`; add `(đúng theo slug repo gốc)` beside `vienue-v3-turbo-enhanced`; state visual PNG inspection via Agent/human for 3-fixture still check; trim filler words (`đầy đủ`, `hoàn chỉnh`, `chi tiết`).
