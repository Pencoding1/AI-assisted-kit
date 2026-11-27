"""Manim skill scene resolution, deterministic cache keys and cached rendering."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal

from core.manim.base_config import get_font_hash
from core.providers.tts.base import get_media_store_root, to_media_relpath
from core.schemas.models import STYLE_REF_PATTERN, ManimMeta

REPO_ROOT = Path(__file__).resolve().parents[2]

DRAFT_RESOLUTION = "540,960"
FINAL_RESOLUTION = "1080,1920"

RunnerFn = Callable[..., Any]


def resolve_skill_scene_path(style_ref: str, repo_root: Path = REPO_ROOT) -> Path:
    """Map ``<style_id>@v<N>`` to ``skills/<style_id>/v<N>/impl/scene.py``."""
    if not STYLE_REF_PATTERN.match(style_ref):
        raise ValueError(
            f"style_ref '{style_ref}' không hợp lệ, cần dạng '<style_id>@v<N>'."
        )
    style_id, version = style_ref.split("@v", 1)
    return repo_root / "skills" / style_id / f"v{version}" / "impl" / "scene.py"


def _base_config_code() -> str:
    """Return the base_config source so config changes invalidate cached clips."""
    from core.manim import base_config

    return Path(base_config.__file__).read_text(encoding="utf-8")


def compute_manim_cache_key(
    scene_code: str,
    base_config_code: str,
    font_hash: str,
    params: dict[str, Any],
    tier: Literal["DRAFT", "FINAL"],
    fps: int,
    transparent: bool = False,
) -> str:
    """Compute a deterministic cache key for a rendered Manim clip."""
    payload = json.dumps(
        {
            "scene_code": scene_code,
            "base_config_code": base_config_code,
            "font_hash": font_hash,
            "params": params,
            "tier": tier,
            "fps": fps,
            "transparent": transparent,
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _cache_dir(cache_key: str, tier: Literal["DRAFT", "FINAL"], media_root: Path) -> Path:
    return media_root / "cache" / "manim" / f"{cache_key}_{tier.lower()}"


def _resolve_media_path(relpath: str, media_root: Path) -> Path:
    """Resolve a ``media/...`` relative path, an absolute path, or a plain path."""
    clean = relpath.replace("\\", "/")
    if clean.startswith("media/"):
        return media_root / clean.removeprefix("media/")
    candidate = Path(relpath)
    if candidate.is_absolute():
        return candidate
    return media_root / candidate


def get_cached_clip(
    style_ref: str,
    params: dict[str, Any],
    tier: Literal["DRAFT", "FINAL"],
    fps: int,
    transparent: bool = False,
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
) -> ManimMeta | None:
    """Return cached :class:`ManimMeta` when both metadata and clip file exist."""
    media_root = media_root or get_media_store_root()
    scene_path = resolve_skill_scene_path(style_ref, repo_root)
    if not scene_path.is_file():
        return None

    scene_code = scene_path.read_text(encoding="utf-8")
    cache_key = compute_manim_cache_key(
        scene_code=scene_code,
        base_config_code=_base_config_code(),
        font_hash=get_font_hash(),
        params=params,
        tier=tier,
        fps=fps,
        transparent=transparent,
    )
    cache_dir = _cache_dir(cache_key, tier, media_root)
    meta_path = cache_dir / "meta.json"
    if not meta_path.is_file():
        return None

    try:
        meta = ManimMeta.model_validate_json(meta_path.read_text(encoding="utf-8"))
    except ValueError:
        return None

    if meta.cache_key != cache_key or meta.tier != tier:
        return None
    if not _resolve_media_path(meta.clip_relpath, media_root).is_file():
        return None
    return meta


def _resolve_manim_cli() -> list[str]:
    """Locate the Manim CLI in PATH, next to the interpreter, or as ``-m manim``."""
    manim_bin = shutil.which("manim")
    if manim_bin:
        return [manim_bin]
    candidate = Path(sys.executable).parent / "manim.exe"
    if candidate.is_file():
        return [str(candidate)]
    return [sys.executable, "-m", "manim"]


def _probe_duration_ms(clip_path: Path) -> int:
    """Probe clip duration with ffprobe, falling back to OpenCV frame counting."""
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        proc = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(clip_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        raw = proc.stdout.strip()
        if proc.returncode == 0 and raw:
            try:
                return max(1, int(round(float(raw) * 1000)))
            except ValueError:
                pass

    import cv2

    capture = cv2.VideoCapture(str(clip_path))
    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = float(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
    finally:
        capture.release()
    if fps <= 0 or frame_count <= 0:
        raise RuntimeError(f"Không đo được thời lượng clip Manim: {clip_path}")
    return max(1, int(round(frame_count / fps * 1000)))


def _locate_rendered_clip(tmp_media: Path, extension: str) -> Path:
    videos_dir = tmp_media / "videos"
    candidates = [
        path
        for path in videos_dir.rglob(f"clip.{extension}")
        if "partial_movie_files" not in path.parts
    ]
    if not candidates:
        raise RuntimeError(f"Không tìm thấy clip.{extension} trong {videos_dir}")
    return sorted(candidates, key=lambda path: path.as_posix())[0]


def render_manim_scene(
    style_ref: str,
    params: dict[str, Any],
    tier: Literal["DRAFT", "FINAL"],
    fps: int,
    transparent: bool = False,
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
    runner_fn: RunnerFn | None = None,
) -> ManimMeta:
    """Render (or reuse) a Manim skill scene and persist its cache metadata."""
    media_root = media_root or get_media_store_root()
    cached = get_cached_clip(
        style_ref=style_ref,
        params=params,
        tier=tier,
        fps=fps,
        transparent=transparent,
        repo_root=repo_root,
        media_root=media_root,
    )
    if cached is not None:
        return cached

    scene_path = resolve_skill_scene_path(style_ref, repo_root)
    if not scene_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy Manim scene: {scene_path}")

    scene_code = scene_path.read_text(encoding="utf-8")
    cache_key = compute_manim_cache_key(
        scene_code=scene_code,
        base_config_code=_base_config_code(),
        font_hash=get_font_hash(),
        params=params,
        tier=tier,
        fps=fps,
        transparent=transparent,
    )
    cache_dir = _cache_dir(cache_key, tier, media_root)
    cache_dir.mkdir(parents=True, exist_ok=True)

    resolution = FINAL_RESOLUTION if tier == "FINAL" else DRAFT_RESOLUTION
    extension = "webm" if transparent else "mp4"

    with tempfile.TemporaryDirectory(prefix="manim_cache_") as tmp_dir:
        tmp_media = Path(tmp_dir) / "media"
        cmd = [
            *_resolve_manim_cli(),
            "render",
            "-r",
            resolution,
            "--fps",
            str(fps),
        ]
        if transparent:
            cmd.extend(["--format=webm", "-t"])
        cmd.extend(
            [
                "--output_file",
                "clip",
                "--media_dir",
                str(tmp_media),
                str(scene_path),
                "MainScene",
            ]
        )

        env = os.environ.copy()
        env["MANIM_PARAMS_JSON"] = json.dumps(params, ensure_ascii=False, default=str)
        # Skill scenes import ``core.*``; expose the package root and the repo root.
        source_root = str(Path(__file__).resolve().parents[2])
        existing_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join(
            part for part in (source_root, str(repo_root), existing_path) if part
        )

        runner = runner_fn or subprocess.run
        proc = runner(cmd, env=env, capture_output=True, text=True)
        returncode = getattr(proc, "returncode", 0)
        if returncode != 0:
            stderr = getattr(proc, "stderr", "") or getattr(proc, "stdout", "")
            raise RuntimeError(
                f"Manim render thất bại (exit {returncode}) cho '{style_ref}': "
                f"{str(stderr).strip()[-1500:]}"
            )

        rendered_clip = _locate_rendered_clip(tmp_media, extension)
        cache_clip = cache_dir / f"clip.{extension}"
        shutil.copy2(rendered_clip, cache_clip)

    duration_ms = _probe_duration_ms(cache_clip)
    meta = ManimMeta(
        cache_key=cache_key,
        style_ref=style_ref,
        tier=tier,
        fps=fps,
        transparent=transparent,
        clip_relpath=to_media_relpath(cache_clip, media_root),
        duration_ms=duration_ms,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    (cache_dir / "meta.json").write_text(
        json.dumps(meta.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return meta
