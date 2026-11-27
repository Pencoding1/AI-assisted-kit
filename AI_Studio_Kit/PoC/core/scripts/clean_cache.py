"""Cache retention CLI for ``$MEDIA_STORE_ROOT/cache``.

Only TTS and Manim cache directories are pruned. Any cache directory referenced
by a compiled timeline (project-level or media-store-level) is always protected,
regardless of age or the size budget.
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from dotenv import load_dotenv

from core.providers.tts.base import get_media_store_root

REPO_ROOT = Path(__file__).resolve().parents[2]

CACHE_KINDS = ("tts", "manim")


def _resolve_media_relpath(relpath: str, media_root: Path) -> str | None:
    """Return a POSIX path relative to ``media_root`` when it lives inside it."""
    clean = relpath.replace("\\", "/").strip()
    if not clean:
        return None

    candidate = Path(clean)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(media_root.resolve()).as_posix()
        except ValueError:
            return None
    if clean.startswith("media/"):
        return clean.removeprefix("media/")
    return clean.lstrip("/")


def _cache_dir_from_path(relpath: str, media_root: Path) -> Path | None:
    relative = _resolve_media_relpath(relpath, media_root)
    if relative is None:
        return None
    parts = [part for part in relative.split("/") if part]
    if len(parts) < 3 or parts[0] != "cache" or parts[1] not in CACHE_KINDS:
        return None
    return media_root / "cache" / parts[1] / parts[2]


def _iter_timeline_files(repo_root: Path, media_root: Path) -> list[Path]:
    files: list[Path] = []
    projects_dir = repo_root / "projects"
    if projects_dir.is_dir():
        files.extend(sorted(projects_dir.glob("*/timeline.json")))
    timelines_dir = media_root / "timelines"
    if timelines_dir.is_dir():
        files.extend(sorted(timelines_dir.glob("*.json")))
    return files


def _collect_protected(repo_root: Path, media_root: Path) -> set[Path]:
    protected: set[Path] = set()
    for timeline_path in _iter_timeline_files(repo_root, media_root):
        try:
            raw = json.loads(timeline_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        for scene in raw.get("scenes", []) or []:
            if not isinstance(scene, dict):
                continue
            for key in ("audio_src", "manim_clip_src"):
                value = scene.get(key)
                if not isinstance(value, str):
                    continue
                cache_dir = _cache_dir_from_path(value, media_root)
                if cache_dir is not None:
                    protected.add(cache_dir.resolve())
    return protected


def _latest_mtime(directory: Path) -> float:
    """Use the directory mtime as the cache-entry age (set on create/delete)."""
    return directory.stat().st_mtime


def _directory_size(directory: Path) -> int:
    total = 0
    for path in directory.rglob("*"):
        try:
            if path.is_file():
                total += path.stat().st_size
        except OSError:
            continue
    return total


def _cache_candidates(media_root: Path) -> list[Path]:
    candidates: list[Path] = []
    cache_root = media_root / "cache"
    for kind in CACHE_KINDS:
        base = cache_root / kind
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and not child.is_symlink():
                candidates.append(child)
    return candidates


def clean_cache(
    media_root: Path | None = None,
    repo_root: Path = REPO_ROOT,
    max_age_days: int = 14,
    max_size_mb: int = 2048,
    dry_run: bool = False,
) -> list[Path]:
    """Delete stale, unreferenced TTS/Manim cache directories.

    Returns the directories that were deleted (or would be deleted in dry-run mode).
    """
    if media_root is None:
        load_dotenv(Path(repo_root) / ".env")
        resolved_media = get_media_store_root()
    else:
        resolved_media = Path(media_root)
    if not resolved_media.is_dir():
        return []

    protected = _collect_protected(Path(repo_root), resolved_media)
    candidates = _cache_candidates(resolved_media)
    if not candidates:
        return []

    now = time.time()
    cutoff = now - max_age_days * 86400.0
    doomed: set[Path] = set()
    mtimes: dict[Path, float] = {}
    sizes: dict[Path, int] = {}

    for candidate in candidates:
        resolved = candidate.resolve()
        mtimes[candidate] = _latest_mtime(candidate)
        sizes[candidate] = _directory_size(candidate)
        if resolved in protected:
            continue
        if max_age_days > 0 and mtimes[candidate] < cutoff:
            doomed.add(candidate)

    if max_size_mb > 0:
        cap_bytes = max_size_mb * 1024 * 1024
        remaining = [
            candidate
            for candidate in candidates
            if candidate not in doomed and candidate.resolve() not in protected
        ]
        total = sum(sizes[candidate] for candidate in remaining)
        for candidate in sorted(remaining, key=lambda path: (mtimes[path], path.as_posix())):
            if total <= cap_bytes:
                break
            doomed.add(candidate)
            total -= sizes[candidate]

    deleted: list[Path] = sorted(doomed, key=lambda path: path.as_posix())
    if not dry_run:
        for directory in deleted:
            shutil.rmtree(directory, ignore_errors=True)
    return deleted


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prune stale TTS/Manim render caches.")
    parser.add_argument("--max-age-days", type=int, default=14)
    parser.add_argument("--max-size-mb", type=int, default=2048)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--media-root", type=Path, default=None)
    args = parser.parse_args(argv)

    deleted = clean_cache(
        media_root=args.media_root,
        repo_root=args.repo_root,
        max_age_days=args.max_age_days,
        max_size_mb=args.max_size_mb,
        dry_run=args.dry_run,
    )
    prefix = "[DRY RUN]" if args.dry_run else "[DELETE]"
    for directory in deleted:
        print(f"{prefix} {directory}")
    print(f"[OK] {len(deleted)} cache director{'y' if len(deleted) == 1 else 'ies'} targeted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
