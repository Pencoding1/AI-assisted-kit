"""Sequential end-to-end render orchestrator for the 9:16 video pipeline.

The pipeline deliberately serialises every heavyweight engine (VieNeu, Whisper,
Manim, Remotion) so two memory-hungry processes never overlap on a workstation.
"""

from __future__ import annotations

import argparse
import gc
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv

from core.compiler.timeline_compiler import (
    compile_timeline,
    load_alignment_captions,
    resolve_manim_cue_times,
)
from core.manim.cache_runner import render_manim_scene
from core.providers.tts.base import compute_tts_cache_key, get_media_store_root
from core.providers.tts.vieneu_tts_adapter import DEFAULT_MODEL_ID, VieneuTTSAdapter
from core.providers.tts.whisper_aligner import WhisperAligner
from core.schemas.models import (
    AssetManifest,
    ProjectSpec,
    ProjectState,
    SceneSpec,
)
from core.scripts.doctor import run_doctor

REPO_ROOT = Path(__file__).resolve().parents[2]

LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"
LOUDNORM_MEASURE_FILTER = f"{LOUDNORM_FILTER}:print_format=json"
LOUDNORM_KEYS = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")

_LOUDNORM_JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", flags=re.DOTALL)

FIXTURE_VIETNAMESE_HEADLINE = (
    "Kiểm định dấu tiếng Việt: ế, ộ, ử, ặ — DeepCrossAttention"
)


def _load_spec(repo_root: Path, video_id: str) -> ProjectSpec:
    spec_path = repo_root / "projects" / video_id / "spec.yaml"
    if not spec_path.is_file():
        raise ValueError(f"Không tìm thấy spec.yaml cho project '{video_id}': {spec_path}")
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    return ProjectSpec.model_validate(raw)


def _effective_rate(spec: ProjectSpec, scene: SceneSpec) -> float:
    return scene.rate if scene.rate != 1.0 else spec.default_rate


def _tts_cache_key(spec: ProjectSpec, scene: SceneSpec, model_id: str) -> str:
    profile = scene.voice_profile or spec.default_voice_profile
    extra_params = profile.model_dump(mode="json") if model_id != "mock-tts-v1" else None
    return compute_tts_cache_key(
        text=scene.spoken_text or "",
        voice_id=scene.voice_id or spec.default_voice_id,
        rate=_effective_rate(spec, scene),
        model_id=model_id,
        ref_audio=scene.ref_audio or spec.default_ref_audio,
        extra_params=extra_params,
    )


def _audio_candidates(
    spec: ProjectSpec,
    scene: SceneSpec,
    repo_root: Path,
    media_root: Path,
) -> list[Path]:
    """Mirror ``timeline_compiler._resolve_scene_audio`` probe order."""
    override = (
        repo_root / "projects" / spec.video_id / "audio" / scene.scene_id / "audio.wav"
    )
    return [
        override,
        media_root / "cache" / "tts" / _tts_cache_key(spec, scene, DEFAULT_MODEL_ID)
        / "audio.wav",
        media_root / "cache" / "tts" / _tts_cache_key(spec, scene, "mock-tts-v1")
        / "audio.wav",
    ]


def _resolved_audio_path(
    spec: ProjectSpec,
    scene: SceneSpec,
    repo_root: Path,
    media_root: Path,
) -> Path | None:
    for candidate in _audio_candidates(spec, scene, repo_root, media_root):
        if candidate.is_file() and candidate.stat().st_size > 44:
            return candidate
    return None


def _write_props(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _resolve_npx() -> str:
    npx = shutil.which("npx.cmd") or shutil.which("npx")
    if not npx:
        raise RuntimeError("Không tìm thấy npx trên PATH để chạy Remotion.")
    return npx


def _run_npx(args: list[str], repo_root: Path) -> None:
    """Run ``npx <args>`` from the repo root (package.json lives there)."""
    proc = subprocess.run(
        [_resolve_npx(), *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-1500:]
        raise RuntimeError(f"Remotion thất bại (exit {proc.returncode}): {tail}")


def _ffmpeg_bin() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Không tìm thấy ffmpeg trên PATH.")
    return ffmpeg


def _run_ffmpeg(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [_ffmpeg_bin(), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _parse_loudnorm_json(stderr: str) -> dict[str, float] | None:
    match = _LOUDNORM_JSON_RE.search(stderr or "")
    if match is None:
        return None
    try:
        raw = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

    parsed: dict[str, float] = {}
    for key in LOUDNORM_KEYS:
        try:
            parsed[key] = float(raw[key])
        except (KeyError, TypeError, ValueError):
            return None
    return parsed


def _measure_loudnorm(mp4_path: Path) -> dict[str, float]:
    proc = _run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-i",
            str(mp4_path),
            "-af",
            LOUDNORM_MEASURE_FILTER,
            "-f",
            "null",
            os.devnull,
        ]
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"FFmpeg loudnorm pass 1 thất bại cho {mp4_path}: "
            f"{(proc.stderr or proc.stdout or '').strip()[-1200:]}"
        )
    stats = _parse_loudnorm_json(proc.stderr or "")
    if stats is None:
        raise RuntimeError(f"Không parse được loudnorm JSON cho {mp4_path}.")
    return stats


def measure_loudnorm_stats(mp4_path: Path) -> dict[str, float]:
    """Measure integrated loudness/true peak/LRA via one FFmpeg loudnorm pass."""
    stats = _measure_loudnorm(Path(mp4_path))
    return {
        "input_i": stats["input_i"],
        "input_tp": stats["input_tp"],
        "input_lra": stats["input_lra"],
    }


def _loudnorm_output_args(output_path: Path) -> list[str]:
    return [
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        str(output_path),
    ]


def _apply_loudnorm_2pass(raw_path: Path, output_path: Path) -> Path:
    """Normalise to -14 LUFS with a measured 2-pass linear pass and silent fallback."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    stats = _measure_loudnorm(raw_path)
    all_finite = all(math.isfinite(value) for value in stats.values())

    if all_finite:
        linear_filter = (
            f"{LOUDNORM_FILTER}:"
            f"measured_I={stats['input_i']}:"
            f"measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:"
            f"measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:"
            "linear=true"
        )
        proc = _run_ffmpeg(
            [
                "-y",
                "-hide_banner",
                "-i",
                str(raw_path),
                "-af",
                linear_filter,
                *_loudnorm_output_args(output_path),
            ]
        )
        if proc.returncode == 0 and output_path.is_file():
            return output_path
        output_path.unlink(missing_ok=True)

    # Silent audio reports -inf measurements, so fall back to a single-pass normalise.
    proc = _run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-i",
            str(raw_path),
            "-af",
            LOUDNORM_FILTER,
            *_loudnorm_output_args(output_path),
        ]
    )
    if proc.returncode == 0 and output_path.is_file():
        return output_path

    # Pure silence makes loudnorm emit NaN/Inf samples; a plain AAC re-encode is
    # the only valid output and keeps the video stream untouched.
    output_path.unlink(missing_ok=True)
    proc = _run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-i",
            str(raw_path),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            str(output_path),
        ]
    )
    if proc.returncode != 0 or not output_path.is_file():
        tail = (proc.stderr or proc.stdout or "").strip()[-1200:]
        raise RuntimeError(f"FFmpeg loudnorm fallback thất bại cho {raw_path}: {tail}")
    return output_path


def _approved_scenes(repo_root: Path, video_id: str) -> list[str]:
    manifest_path = repo_root / "projects" / video_id / "assets_manifest.yaml"
    if not manifest_path.is_file():
        return []
    try:
        raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        manifest = AssetManifest.model_validate(raw)
    except (ValueError, yaml.YAMLError):
        return []
    return sorted({item.scene_id for item in manifest.items if item.status == "approved"})


def _write_state(
    repo_root: Path,
    video_id: str,
    stage: Literal["draft_preview", "final_rendered"],
    draft_paths: list[Path] | None = None,
) -> Path:
    state = ProjectState(
        video_id=video_id,
        current_stage=stage,
        approved_scenes=_approved_scenes(repo_root, video_id),
        last_draft_paths=[str(path) for path in (draft_paths or [])],
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    state_path = repo_root / "projects" / video_id / "state.yaml"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        yaml.safe_dump(state.model_dump(mode="json"), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return state_path


def _synthesize_missing_tts(
    spec: ProjectSpec,
    repo_root: Path,
    media_root: Path,
) -> None:
    spoken_scenes = [scene for scene in spec.scenes if scene.spoken_text]
    missing = [
        scene
        for scene in spoken_scenes
        if _resolved_audio_path(spec, scene, repo_root, media_root) is None
    ]
    if missing:
        with VieneuTTSAdapter(media_root=media_root, threads=4) as tts:
            for scene in missing:
                tts.synthesize(
                    text=scene.spoken_text or "",
                    voice_id=scene.voice_id or spec.default_voice_id,
                    rate=_effective_rate(spec, scene),
                    ref_audio=scene.ref_audio or spec.default_ref_audio,
                    voice_profile=scene.voice_profile or spec.default_voice_profile,
                )
        tts.close()
        gc.collect()


def _align_missing_tts(
    spec: ProjectSpec,
    repo_root: Path,
    media_root: Path,
) -> None:
    pending: list[tuple[SceneSpec, Path]] = []
    for scene in spec.scenes:
        if not scene.spoken_text:
            continue
        wav_path = _resolved_audio_path(spec, scene, repo_root, media_root)
        if wav_path is None:
            continue
        if not (wav_path.parent / "alignment.json").is_file():
            pending.append((scene, wav_path))

    if pending:
        with WhisperAligner(cpu_threads=4) as aligner:
            for scene, wav_path in pending:
                aligner.align(
                    wav_path=wav_path,
                    display_text=scene.display_text or scene.spoken_text or "",
                    output_path=wav_path.parent / "alignment.json",
                    language="vi",
                )
        aligner.close()
        gc.collect()


def _prepare_stills(
    repo_root: Path,
    video_id: str,
    media_root: Path,
    mode: Literal["draft", "final"],
    variants: bool,
    still_check: bool,
) -> dict[str, Path]:
    """Write every Remotion props JSON file and optionally render still checks."""
    stills_dir = media_root / "renders" / video_id / "stills"
    stills_dir.mkdir(parents=True, exist_ok=True)

    timelines: list[tuple[str, str]] = [(video_id, f"media/timelines/{video_id}.json")]
    if mode == "draft" and variants:
        timelines = [
            (video_id, f"media/timelines/{video_id}.json"),
            (f"{video_id}_v1_fast", f"media/timelines/{video_id}_v1_fast.json"),
            (f"{video_id}_v2_normal", f"media/timelines/{video_id}_v2_normal.json"),
            (f"{video_id}_v3_slow", f"media/timelines/{video_id}_v3_slow.json"),
        ]

    props_files: dict[str, Path] = {}
    for name, timeline_relpath in timelines:
        props_files[name] = _write_props(
            stills_dir / f"props_{name}.json",
            {"timelinePath": timeline_relpath, "showSafeZone": False},
        )

    fixtures = {
        "fixture_short": {
            "headline": "Deep Cross Attention — 60 Layers, One Query",
            "subtitle": "SAFE-ZONE 9:16",
        },
        "fixture_vietnamese_diacritics": {
            "headline": FIXTURE_VIETNAMESE_HEADLINE,
            "subtitle": "SAFE-ZONE 9:16",
        },
        "fixture_aspect_mismatch": {
            "headline": "16:9 source — 9:16 cover crop",
            "subtitle": "ANCHOR 0.5 · 0.42",
        },
    }
    fixture_files: dict[str, Path] = {}
    for name, payload in fixtures.items():
        fixture_files[name] = _write_props(stills_dir / f"{name}.json", payload)
        props_files[name] = fixture_files[name]

    if still_check:
        for name, fixture_file in fixture_files.items():
            _run_npx(
                [
                    "remotion",
                    "still",
                    "SkillFixturePreview",
                    str(stills_dir / f"{name}.png"),
                    "--frame=15",
                    f"--props={fixture_file}",
                ],
                repo_root,
            )

    return props_files


def _atomic_move_mp4(src: Path, dst: Path) -> Path:
    """Move a rendered MP4 into place, timestamping when Windows locks the target."""
    if not src.is_file():
        # A test double / direct writer may already have produced the destination.
        return dst
    try:
        src.replace(dst)
        return dst
    except (PermissionError, OSError):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        fallback = dst.with_name(f"{dst.stem}_{stamp}{dst.suffix}")
        try:
            src.replace(fallback)
        except (PermissionError, OSError):
            shutil.copy2(src, fallback)
            try:
                src.unlink(missing_ok=True)
            except OSError:
                pass
        return fallback


def _render_draft(
    repo_root: Path,
    video_id: str,
    media_root: Path,
    variants: bool,
    props_files: dict[str, Path],
) -> Path:
    out_dir = media_root / "renders" / video_id
    out_dir.mkdir(parents=True, exist_ok=True)

    if not variants:
        output = out_dir / "draft.mp4"
        _run_npx(
            [
                "remotion",
                "render",
                "MasterVideo",
                str(output),
                "--scale=0.5",
                f"--props={props_files[video_id]}",
            ],
            repo_root,
        )
        _write_state(repo_root, video_id, "draft_preview", [output])
        return output

    variant_specs = [
        ("v1_fast", "draft_v1_fast.mp4"),
        ("v2_normal", "draft_v2_normal.mp4"),
        ("v3_slow", "draft_v3_slow.mp4"),
    ]
    outputs: list[Path] = []
    for suffix, filename in variant_specs:
        output = out_dir / filename
        _run_npx(
            [
                "remotion",
                "render",
                "MasterVideo",
                str(output),
                "--scale=0.5",
                f"--props={props_files[f'{video_id}_{suffix}']}",
            ],
            repo_root,
        )
        outputs.append(output)

    primary = out_dir / "draft_v2_normal.mp4"
    _write_state(repo_root, video_id, "draft_preview", outputs)
    return primary


def _render_final(
    repo_root: Path,
    video_id: str,
    media_root: Path,
    props_file: Path,
) -> Path:
    out_dir = media_root / "renders" / video_id
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_path = out_dir / "final_raw.tmp.mp4"
    norm_path = out_dir / "final_norm.tmp.mp4"
    final_path = out_dir / "final_1080x1920.mp4"

    _run_npx(
        [
            "remotion",
            "render",
            "MasterVideo",
            str(raw_path),
            "--scale=1",
            f"--props={props_file}",
        ],
        repo_root,
    )

    _apply_loudnorm_2pass(raw_path, norm_path)
    final_path = _atomic_move_mp4(norm_path, final_path)

    try:
        raw_path.unlink(missing_ok=True)
    except OSError:
        pass
    _write_state(repo_root, video_id, "final_rendered")
    return final_path


def run_pipeline(
    video_id: str,
    mode: Literal["draft", "final"],
    variants: bool = False,
    still_check: bool = False,
    skip_tts: bool = False,
    skip_doctor: bool = False,
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
) -> Path:
    """Run the full sequential pipeline and return the primary rendered MP4."""
    if mode not in ("draft", "final"):
        raise ValueError(f"mode phải là 'draft' hoặc 'final', nhận được '{mode}'.")

    repo_root = Path(repo_root)
    load_dotenv(repo_root / ".env")
    resolved_media = Path(media_root) if media_root is not None else get_media_store_root()

    if not skip_doctor:
        rc, _results = run_doctor(
            phase=0,
            repo_root=repo_root,
            media_root=resolved_media,
        )
        if rc != 0:
            raise RuntimeError(f"doctor.py thất bại (exit {rc}); dừng pipeline.")

    spec = _load_spec(repo_root, video_id)
    tier: Literal["DRAFT", "FINAL"] = "DRAFT" if mode == "draft" else "FINAL"

    # Step 2 — TTS synthesis, then forced unload, then Whisper alignment.
    if not skip_tts:
        _synthesize_missing_tts(spec, repo_root, resolved_media)
        _align_missing_tts(spec, repo_root, resolved_media)

    # Step 3 — Manim clips, strictly sequentially.
    for scene in spec.scenes:
        if scene.engine != "manim":
            continue
        manim_params = dict(scene.params)
        if "manim_cue_words" in manim_params and scene.spoken_text:
            wav_path = _resolved_audio_path(spec, scene, repo_root, resolved_media)
            if wav_path is not None:
                align_path = wav_path.parent / "alignment.json"
                if align_path.is_file():
                    captions = load_alignment_captions(align_path)
                    cue_times_sec = resolve_manim_cue_times(manim_params, captions)
                    if cue_times_sec is not None:
                        manim_params["cue_times_sec"] = cue_times_sec
        render_manim_scene(
            style_ref=scene.style_ref,
            params=manim_params,
            tier=tier,
            fps=spec.fps,
            transparent=scene.transparent,
            repo_root=repo_root,
            media_root=resolved_media,
        )

    # Step 4 — Timeline compilation.
    compile_timeline(
        video_id,
        tier=tier,
        pace=1.0,
        repo_root=repo_root,
        media_root=resolved_media,
        resolve_manim=True,
    )
    if mode == "draft" and variants:
        for pace, suffix in ((0.85, "v1_fast"), (1.0, "v2_normal"), (1.15, "v3_slow")):
            compile_timeline(
                video_id,
                tier=tier,
                pace=pace,
                repo_root=repo_root,
                media_root=resolved_media,
                variant_suffix=suffix,
                resolve_manim=True,
            )

    # Step 5 — Props JSON files (never inline JSON) and optional stills.
    props_files = _prepare_stills(
        repo_root=repo_root,
        video_id=video_id,
        media_root=resolved_media,
        mode=mode,
        variants=variants,
        still_check=still_check,
    )

    # Steps 6/7 — Remotion render and loudness mastering.
    if mode == "draft":
        return _render_draft(
            repo_root=repo_root,
            video_id=video_id,
            media_root=resolved_media,
            variants=variants,
            props_files=props_files,
        )

    return _render_final(
        repo_root=repo_root,
        video_id=video_id,
        media_root=resolved_media,
        props_file=props_files[video_id],
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sequential 9:16 render orchestrator.")
    parser.add_argument("video_id", help="video_id, e.g. ep001_deep_cross_attention")
    parser.add_argument("--mode", required=True, choices=["draft", "final"])
    parser.add_argument("--variants", action="store_true")
    parser.add_argument("--still-check", action="store_true")
    parser.add_argument("--skip-tts", action="store_true")
    parser.add_argument("--skip-doctor", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--media-root", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        output = run_pipeline(
            video_id=args.video_id,
            mode=args.mode,
            variants=args.variants,
            still_check=args.still_check,
            skip_tts=args.skip_tts,
            skip_doctor=args.skip_doctor,
            repo_root=args.repo_root,
            media_root=args.media_root,
        )
    except (ValueError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
