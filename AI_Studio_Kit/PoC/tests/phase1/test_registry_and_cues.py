"""Phase 1 registry sync + reference cue extraction tests (T4b, T4c)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from PIL import Image, ImageDraw

from core.schemas.models import RefCues, RegistryIndex
from core.scripts.extract_ref_cues import extract_ref_cues, probe_video
from core.scripts.sync_registry import sync_registry


def _write(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def test_t4b_sync_registry_sorted_and_skips_drafts(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write(
        repo / "projects" / "beta" / "meta.yaml",
        {
            "video_id": "beta_video",
            "title": "Beta",
            "status": "final",
            "content_tags": ["z"],
            "style_tags": [],
            "tools": [],
            "references": [],
        },
    )
    _write(
        repo / "projects" / "alpha" / "meta.yaml",
        {
            "video_id": "alpha_video",
            "title": "Alpha",
            "status": "draft",
            "content_tags": ["ai", "shared"],
            "style_tags": ["shared", "9x16"],
            "tools": [],
            "references": [],
        },
    )
    _write(
        repo / "skills" / "style_a" / "v2" / "meta.yaml",
        {
            "style_id": "style_a",
            "version": 2,
            "engine": "remotion",
            "status": "pinned",
            "title": "Style A",
            "tags": ["b", "a", "a"],
        },
    )
    _write(
        repo / "skills" / "style_b" / "v1" / "meta.yaml",
        {
            "style_id": "style_b",
            "version": 1,
            "engine": "manim",
            "status": "draft",
            "title": "Style B",
            "tags": ["math"],
        },
    )
    _write(
        repo / "skills" / "_drafts" / "style_c" / "meta.yaml",
        {
            "style_id": "style_c",
            "version": 1,
            "engine": "manim",
            "status": "draft",
            "title": "Draft Style",
            "tags": ["wip"],
        },
    )

    content_index, skills_index = sync_registry(repo)

    assert [entry.id for entry in content_index.entries] == ["alpha_video", "beta_video"]
    assert content_index.entries[0].tags == ["9x16", "ai", "shared"]
    assert content_index.entries[0].path == "projects/alpha/meta.yaml"

    assert [entry.id for entry in skills_index.entries] == ["style_a@v2", "style_b@v1"]
    assert skills_index.entries[0].tags == ["a", "b"]
    assert all("_drafts" not in entry.path for entry in skills_index.entries)
    assert all("\\" not in entry.path for entry in content_index.entries)

    for name, expected in (
        ("content_index.yaml", ["alpha_video", "beta_video"]),
        ("skills_index.yaml", ["style_a@v2", "style_b@v1"]),
    ):
        registry_path = repo / "registry" / name
        assert registry_path.is_file()
        loaded = RegistryIndex.model_validate(
            yaml.safe_load(registry_path.read_text(encoding="utf-8"))
        )
        assert [entry.id for entry in loaded.entries] == expected
        assert loaded.updated_at


def _make_synthetic_video(tmp_path: Path) -> Path:
    """10-frame 320x240 clip: white square on black, hard cut to black on white."""
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    for index in range(10):
        frame = Image.new("RGB", (320, 240), color=(0, 0, 0) if index < 5 else (255, 255, 255))
        draw = ImageDraw.Draw(frame)
        color = (255, 255, 255) if index < 5 else (0, 0, 0)
        offset = index if index < 5 else index - 5
        x0 = 50 + offset * 2 if index < 5 else 60 + offset * 2
        draw.rectangle([x0, 80, x0 + 59, 139], fill=color)
        frame.save(frames_dir / f"frame_{index:02d}.png")

    video_path = tmp_path / "reference.mp4"
    proc = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-framerate",
            "30",
            "-i",
            str(frames_dir / "frame_%02d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert video_path.is_file() and video_path.stat().st_size > 0
    return video_path


def test_t4c_extract_ref_cues_real_mp4(tmp_path: Path) -> None:
    video_path = _make_synthetic_video(tmp_path)
    width, height, fps = probe_video(video_path)
    assert (width, height) == (320, 240)
    assert abs(fps - 30.0) < 1e-6

    output_path = tmp_path / "out" / "ref_cues.json"
    roi = (50 / 320, 80 / 240, 60 / 320, 60 / 240)
    cues = extract_ref_cues(
        video_path=video_path,
        roi=roi,
        scene_threshold=0.35,
        output_path=output_path,
        media_root=tmp_path / "media",
    )

    assert isinstance(cues, RefCues)
    assert cues.width == 320 and cues.height == 240
    assert len(cues.tracked_roi) == 10
    assert [frame.frame for frame in cues.tracked_roi] == list(range(10))
    for frame in cues.tracked_roi:
        assert 0.0 <= frame.anchor.x <= 1.0
        assert 0.0 <= frame.anchor.y <= 1.0
        assert 0.2 <= frame.anchor.scale <= 3.0
        assert frame.timestamp_ms == round(frame.frame * 1000 / 30)
    # The hard cut at frame 5 must be detected as a shot boundary.
    assert cues.shots
    assert any(abs(shot.timestamp_ms - 167) <= 34 for shot in cues.shots)

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["width"] == 320
    assert len(payload["tracked_roi"]) == 10


def test_roi_validation_rejects_zero_size(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        extract_ref_cues(
            video_path=tmp_path / "missing.mp4",
            roi=(0.1, 0.1, 0.0, 0.2),
            output_path=tmp_path / "out.json",
        )
