# Consolidated EGM Review Report — `agent_first_9x16_video_pipeline.md`

*   **Target Document:** [agent_first_9x16_video_pipeline.md](file:///e:/Project/explaination_videos/docs/designs/agent_first_9x16_video_pipeline.md) (`FeatureRange`: L1–269, `DetailedRange`: L270–376)
*   **Mode:** Uninterrupted Full Flow (Stages 5, 6, 7, 8, 9 — 10 independent Goldfish reviewers)
*   **Date:** 2026-11-26
*   **Overall Verdict:** **Not Implementation-Ready (7 🔴 Blockers, 9 🟡 Majors, 5 🟢 Nits)**. The core architecture is coherent, but multiple runtime-breaking omissions (Remotion `file://` media block, missing Remotion entry files, dynamic bundler imports, `edge-tts` v7 MP3/`SentenceBoundary` mismatch, TS↔Python split-brain, circular audio flow) and unphased/underspecified schemas will block implementation.

## Stage Reports

*   Stage 5 (Initial Zoom Out + Inventive Catalyst): [zoom_out_report.md](file:///C:/Users/duyan/.gemini/antigravity/brain/0a40c65e-ab51-43e5-aa28-18e4011b7aa6/zoom_out_report.md)
*   Stage 6 (Comprehension Test): [comprehension_report.md](file:///C:/Users/duyan/.gemini/antigravity/brain/0a40c65e-ab51-43e5-aa28-18e4011b7aa6/comprehension_report.md)
*   Stage 7 (Critic Review — Design, Structural, Style): [critic_report.md](file:///C:/Users/duyan/.gemini/antigravity/brain/0a40c65e-ab51-43e5-aa28-18e4011b7aa6/critic_report.md)
*   Stage 8 (Intermediate Zoom Out Triage): [intermediate_zoom_out_report.md](file:///C:/Users/duyan/.gemini/antigravity/brain/0a40c65e-ab51-43e5-aa28-18e4011b7aa6/intermediate_zoom_out_report.md)
*   Stage 9 (Implementation Readiness — Readiness, Codebase Details, Style): [implementation_readiness_report.md](file:///C:/Users/duyan/.gemini/antigravity/brain/0a40c65e-ab51-43e5-aa28-18e4011b7aa6/implementation_readiness_report.md)

---

## Consolidated Action Items

### 🔴 Blockers (Must Fix Before Implementation)

*   **B1. External Media Serving to Remotion (`file://` Chromium Block)**
    *   *Problem:* Remotion Studio and headless Chromium block `file://` and raw Windows paths (`E:/Videos/AI_Generated/...`) in `<Img>`, `<Audio>`, and `<OffthreadVideo>`.
    *   *Action:* Specify one concrete serving bridge: either a Windows NTFS directory junction (`core/remotion/public/media -> $MEDIA_STORE_ROOT`) consumed via `staticFile()` (simplest) or a minimal local HTTP server with CORS + `Range` request support started by `studio`/`render:*`. Verify it in `doctor.ts`.
*   **B2. TS↔Python Split-Brain & Unspecified Cross-Language Contract**
    *   *Problem:* `core/providers/interfaces.ts` defines TypeScript interfaces while all Phase 0 adapters (`edge_tts_adapter.py`, `real_image_manager.py`, `music_sfx_adapter.py`) and `cache_runner.py` are Python scripts with no defined CLI/IPC protocol or runtime enforcement.
    *   *Action:* Choose one clean boundary: either (a) make **disk artifact contracts (`alignment.json`, `assets_manifest.yaml`) + CLI JSON stdout/exit codes** the canonical interface (removing unused TS OOP interfaces), or (b) keep Python strictly for Manim CE + `edge-tts` CLI and move image manifest/FFmpeg orchestration into TypeScript/Node. Specify `.venv/Scripts/python.exe` resolution on Windows.
*   **B3. Remotion Entry Points, Static Skill Registry & Manim Alpha Rendering**
    *   *Problem:* (a) `core/remotion/src/index.ts` and `remotion.config.ts` are omitted, so `npx remotion compositions` will fail; (b) dynamic runtime `import()` of `skills/<id>/v<N>/` breaks Remotion's static Webpack/Rspack bundler; (c) `<OffthreadVideo>` drops VP9 alpha by default without `transparent` (and VP9 alpha is slow/flaky on Windows Chromium).
    *   *Action:* Add `core/remotion/src/index.ts`, `remotion.config.ts`, and a static/generated `core/remotion/src/skillRegistry.ts` (strictly isolating `skills/_drafts/` from the main bundle). Pass `transparent` on `<OffthreadVideo>` or default full-frame Manim math clips to opaque `.mp4` (PNG sequence only when alpha is required).
*   **B4. `edge-tts` v7 API Mismatches & Remote Endpoint Fragility**
    *   *Problem:* `edge-tts` is an unofficial remote Microsoft WebSocket (not offline/local), outputs MP3 (not WAV), defaults in v7 to `SentenceBoundary` instead of `WordBoundary`, and has no native `pronunciation_glossary` (pre-substituting text desyncs captions from speech).
    *   *Action:* Document explicit `boundary="WordBoundary"` + 100ns→ms conversion + FFmpeg MP3→WAV transcode; add an offline `MockTTSAdapter`/golden fixture for deterministic `pytest` runs; defer `pronunciation_glossary` (or split `spoken_text` vs `display_text`).
*   **B5. Circular Audio Flow (`music_sfx_adapter.py` vs. `timeline.json`)**
    *   *Problem:* The architecture diagram places `MusicSfxAdapter` upstream of `timeline_compiler.ts`, yet `music_sfx_adapter.py` consumes `cues[]` from `timeline.json`.
    *   *Action:* Move audio mixing strictly **post-timeline** (emitting a single pre-mixed `-14 LUFS` `master_audio.wav` played by one `<Audio>` tag in Remotion, OR using Remotion native `<Audio>` + single post-render FFmpeg `loudnorm`).
*   **B6. Missing Phasing, Concrete Schemas & Complete File Allowlist in Detailed Plan**
    *   *Problem:* `Detailed Implementation Plan` is a flat list of 16 items with no incremental build/test phases, only prose summaries of all 6 Zod schemas, and missing files/deps (`eslint.config.mjs`, `vitest.config.ts`, `@vitest/coverage-v8`, `pytest-cov`, `lint` npm script, registry sync script path, `ep001_mvp_sample` fixture setup).
    *   *Action:* Partition into explicit incremental phases (Phase 0: Repo/Doctor/Schemas/Atomic Providers → Phase 1: Compiler + Manim → Phase 2: Remotion + 2 Skills → Phase 3: Render Pipeline + `ep001_mvp_sample` E2E) with exact Zod/JSON field definitions and complete file/dependency allowlist.
*   **B7. Missing Mandatory `## Risks & Mitigations` Section**
    *   *Problem:* `feature-spec-standard.md` mandates explicit failure modes and mitigations; `Non-Functional Requirements` omits concrete recovery paths for `edge-tts` breakage, XeLaTeX/`dvisvgm` failures, Chromium media serving, and `E:/` drive unavailability.
    *   *Action:* Add a concise `## Risks & Mitigations` table covering real MVP failure modes and recovery rules.

### 🟡 Majors (Fix or Cut per Stage 8 YAGNI Triage)

*   **M1. Cut `timing_authority: "beat"` from MVP** — No beat-detection tool, beat-map schema, CUJ, or sample uses `"beat"`. Keep `"audio" | "visual"` for MVP.
*   **M2. Define `visual`-mode Overflow Policy & `<Series>` vs. `<TransitionSeries>` Math** — Use `<Series>` (hard cuts) for MVP to avoid transition-overlap frame drift, and specify a bounded overflow policy (e.g., `fail` with exact ms delta or opt-in `speed_up` ≤12%) plus TTS granularity (per-scene vs whole-video).
*   **M3. Cut Speculative CV (`extract_ref_cues.py` / OpenCV) & Derived-State Sprawl** — Remove OpenCV dependency (currently missing from `pyproject.toml`), `registry/*.yaml` sync scripts, `state.yaml`, and `iterations.jsonl` for 1–3 MVP videos (use FFmpeg keyframe dump + directory artifacts as state; merge `meta.yaml` into `spec.yaml` header so there are genuinely 1–2 user-authored files).
*   **M4. Clarify `ImageAdapter` Sourcing & Cut Premature `ai_fallback` / Multi-Cloud Configs** — Specify concrete Phase 0 real-image intake (local drop-folder + Wikimedia/Unsplash/Pexels with `>= 1080px` gate and manual/explicit `{x, y, scale}` normalized `0..1` anchor coords). Drop unused `SelfHostedConfig`/`CloudProviderConfig` class hierarchies and unimplemented `ai_fallback` until a second provider is built.
*   **M5. Simplify Proxy & 3-Variant Preview Mechanics** — Drop redundant `assets/proxies/` for still images (Remotion `--scale=0.5` already downscales) or clarify exact benefit; restrict 3-variant previews to opt-in/short isolated clips (3–5s) instead of auto-rendering 3 full 60s videos on RTX 3050, and align Verification Plan E2E Step 2 with objective pass criteria (0 console errors at 30 FPS).
*   **M6. Harden Manim CE Vertical Flags, Cache Key & Windows TeX Toolchain** — Explicitly pass `-r 540,960 --fps <fps>` (`DRAFT`) and `-r 1080,1920 --fps <fps>` (`FINAL`), pass Zod params via `MANIM_PARAMS_JSON` env var, include shared `base_config.py` + font hashes in the cache key (or rely on Manim's built-in cache for MVP), and add `dvisvgm` + Vietnamese XeLaTeX smoke-compile to `doctor.ts`.
*   **M7. Fix Structural & Diagram Defects** — Promote `### Future Improvements` to `## Future Improvements`; fix Mermaid diagram (connect orphan `REFS` node, add `audio/` store, add `assets_manifest.yaml` to `SPEC`, remove raw `&lt;`/`&gt;` escapes); remove `"Rejected by author:"` boilerplate prefixes per `feature-spec-standard.md`.
*   **M8. Calibrate Overstated Claims & Standardize Terminology** — Replace *"đồng vị"* (isotope) with `match-cut` (defined once); unify `contact sheet`; calibrate claims on L30, L156, L196 (pinning isolates skill code, not Remotion/OS drift), L249 (token reduction unverified), and L252 (atomic rename prevents corrupt partial files, not Windows `EBUSY`/`EPERM` lock errors on open targets).
*   **M9. Specify Font Packaging & `@remotion/captions` Alignment Shape** — Use `@fontsource/be-vietnam-pro` + `@fontsource/inter` (or list exact `.ttf` files shared with XeLaTeX) and align `alignment.json` directly to `@remotion/captions`'s `Caption` interface (`{ text, startMs, endMs, timestampMs, confidence }`).

### 🟢 Nits (Polish & Cleanup)

*   **N1. Unify Conflicting Filenames & Paths:** Fix `asset_manifest.yaml` (L134) → `assets_manifest.yaml`; `assets/verified/` (L108) → `assets/originals/`; `draft.mp4`/`final.mp4` (L110) → `draft_540x960.mp4`/`final_1080x1920.mp4`; `skills/<slug>/` → `skills/<style_id>/`; replace ~15 hardcoded `E:/Videos/AI_Generated` strings with `$MEDIA_STORE_ROOT` and fix Windows backslash `e:\Project\...` (L133).
*   **N2. Reduce Cross-Section Repetition & Altitude Drops:** Confine CLI flags (`--scale=0.5`, `sha256`, `v<N>`, `10 vòng`) to Technical/Implementation sections instead of repeating 5–10 times across Overview/Goals/CUJs/NFRs.
*   **N3. Replace Arbitrary 85% Coverage Gate & Hardcoded GPU Name:** Replace `85%` coverage target (L368) with explicit contract/edge-case test assertions (including `music_sfx_adapter.py` criteria), and generalize `RTX 3050` in `doctor.ts` (L332) to generic GPU/CUDA detection (warning-only for Phase 0 CPU runs).
*   **N4. Fix Safe-Zone Exact Constants & Minor Formatting:** Replace vague `20–25% đáy` in `SafeZoneHud.tsx` with exact pixel/percentage constants; normalize ordered list spacing (`1. ` vs `1.  `), horizontal rules (`---`), and persona/noun consistency (`người dùng` vs `tác giả`, `tệp` vs `file`).
*   **N5. Define `Antigravity` Context Briefly:** Add a one-line definition of Antigravity (local AI coding agent host) for self-containment.

---

## Traceability Matrix

| Action ID | Priority | Source Stage Findings |
| :--- | :---: | :--- |
| **B1** | 🔴 Blocker | Stage 5 (Catalyst #1), Stage 6 (#2), Stage 7 (Design #1), Stage 8 (#1), Stage 9 (Readiness #5, Codebase #1) |
| **B2** | 🔴 Blocker | Stage 5 (ZoomOut #1, Catalyst #2), Stage 6 (#1), Stage 8 (#2), Stage 9 (Readiness #4, Codebase #6) |
| **B3** | 🔴 Blocker | Stage 5 (Catalyst #5), Stage 6 (#10), Stage 7 (Design #7), Stage 8 (#3, #5), Stage 9 (Readiness #2/#7, Codebase #2/#3/#5) |
| **B4** | 🔴 Blocker | Stage 5 (Catalyst #4), Stage 7 (Design #2), Stage 8 (#5, #11), Stage 9 (Readiness #8, Codebase #4) |
| **B5** | 🔴 Blocker | Stage 5 (ZoomOut #3), Stage 8 (#4), Stage 9 (Codebase #13) |
| **B6** | 🔴 Blocker | Stage 9 (Readiness #1/#2/#3/#8/#9/#10/#11, Codebase #7/#8/#9, Style #1/#4) |
| **B7** | 🔴 Blocker | Stage 7 (Design #4, Structural #1), Stage 8 (#12) |
| **M1** | 🟡 Major | Stage 5 (ZoomOut #5), Stage 6 (#3), Stage 7 (Design #6), Stage 8 (#6), Stage 9 (Readiness #6) |
| **M2** | 🟡 Major | Stage 5 (Catalyst #3), Stage 7 (Design #6), Stage 8 (#5), Stage 9 (Readiness #6) |
| **M3** | 🟡 Major | Stage 5 (ZoomOut #2), Stage 6 (#7, #9), Stage 8 (#8, #9), Stage 9 (Codebase #7/#8, Style #1) |
| **M4** | 🟡 Major | Stage 5 (ZoomOut #1), Stage 6 (#4), Stage 7 (Design #3), Stage 8 (#7), Stage 9 (Readiness #8) |
| **M5** | 🟡 Major | Stage 5 (ZoomOut #4), Stage 6 (#5, #6), Stage 7 (Design #5), Stage 8 (#10), Stage 9 (Readiness #9, Style #2) |
| **M6** | 🟡 Major | Stage 7 (Design #7), Stage 9 (Readiness #8, Codebase #8/#10) |
| **M7** | 🟡 Major | Stage 7 (Structural #2/#3/#5, Design #10, Style #5) |
| **M8** | 🟡 Major | Stage 7 (Design #8/#9, Style #2/#3), Stage 8 (#11) |
| **M9** | 🟡 Major | Stage 9 (Readiness #12, Codebase #8/#12) |
| **N1** | 🟢 Nit | Stage 5 (ZoomOut #7), Stage 6 (#8), Stage 7 (Structural #4/#7, Design #11, Style #1), Stage 9 (Readiness #12, Codebase #11, Style #3) |
| **N2** | 🟢 Nit | Stage 5 (ZoomOut #6), Stage 7 (Style #4), Stage 8 (#12) |
| **N3** | 🟢 Nit | Stage 5 (ZoomOut #6), Stage 8 (#12), Stage 9 (Style #4/#6) |
| **N4** | 🟢 Nit | Stage 7 (Structural #6/#7, Style #6), Stage 9 (Readiness #12, Style #5/#6) |
| **N5** | 🟢 Nit | Stage 6 (#6) |
