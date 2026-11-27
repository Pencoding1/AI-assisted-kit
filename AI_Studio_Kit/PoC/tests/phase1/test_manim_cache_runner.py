"""Phase 1 Manim cache contract tests (T4a), including one real render."""

from __future__ import annotations

import json
from pathlib import Path

from core.manim import base_config
from core.manim.cache_runner import (
    compute_manim_cache_key,
    get_cached_clip,
    render_manim_scene,
    resolve_skill_scene_path,
)

SCENE_CODE = '''"""Synthetic Text-only Manim scene used by Phase 1 tests (no XeLaTeX)."""

from manim import Scene, Write

from core.manim.base_config import make_text


class MainScene(Scene):
    def construct(self) -> None:
        title = make_text("Xin chào", font_size=48)
        self.play(Write(title), run_time=0.2)
        self.wait(0.05)
'''

STYLE_REF = "demo_text@v1"
PARAMS = {"title": "Xin chào"}


def _make_skill_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    scene_path = repo / "skills" / "demo_text" / "v1" / "impl" / "scene.py"
    scene_path.parent.mkdir(parents=True)
    scene_path.write_text(SCENE_CODE, encoding="utf-8")
    media = tmp_path / "media"
    media.mkdir()
    return repo, media


def test_resolve_skill_scene_path(tmp_path: Path) -> None:
    repo, _ = _make_skill_repo(tmp_path)
    resolved = resolve_skill_scene_path(STYLE_REF, repo)
    assert resolved == repo / "skills" / "demo_text" / "v1" / "impl" / "scene.py"


def test_cache_key_is_deterministic_and_sensitive() -> None:
    base = {
        "scene_code": "scene-code",
        "base_config_code": "config-code",
        "font_hash": "font-hash",
        "params": {"title": "A"},
        "tier": "DRAFT",
        "fps": 30,
        "transparent": False,
    }
    key = compute_manim_cache_key(**base)
    assert key == compute_manim_cache_key(**base)
    assert key != compute_manim_cache_key(**{**base, "fps": 60})
    assert key != compute_manim_cache_key(**{**base, "params": {"title": "B"}})
    assert key != compute_manim_cache_key(**{**base, "font_hash": "other"})
    assert key != compute_manim_cache_key(**{**base, "tier": "FINAL"})


def test_real_render_then_cache_hit(tmp_path: Path, monkeypatch) -> None:
    repo, media = _make_skill_repo(tmp_path)

    meta = render_manim_scene(
        STYLE_REF,
        PARAMS,
        tier="DRAFT",
        fps=30,
        repo_root=repo,
        media_root=media,
    )

    assert meta.cache_key == compute_manim_cache_key(
        scene_code=SCENE_CODE,
        base_config_code=Path(base_config.__file__).read_text(encoding="utf-8"),
        font_hash=base_config.get_font_hash(),
        params=PARAMS,
        tier="DRAFT",
        fps=30,
        transparent=False,
    )
    assert meta.duration_ms > 0
    clip_path = media / meta.clip_relpath.removeprefix("media/")
    assert clip_path.is_file()
    assert clip_path.stat().st_size > 0

    cache_dir = media / "cache" / "manim" / f"{meta.cache_key}_draft"
    meta_path = cache_dir / "meta.json"
    assert meta_path.is_file()
    assert json.loads(meta_path.read_text("utf-8"))["clip_relpath"] == meta.clip_relpath

    cached = get_cached_clip(
        STYLE_REF, PARAMS, tier="DRAFT", fps=30, repo_root=repo, media_root=media
    )
    assert cached is not None
    assert cached.cache_key == meta.cache_key

    def _boom(*_args, **_kwargs):
        raise AssertionError("cache hit must not spawn a Manim subprocess")

    replay = render_manim_scene(
        STYLE_REF,
        PARAMS,
        tier="DRAFT",
        fps=30,
        repo_root=repo,
        media_root=media,
        runner_fn=_boom,
    )
    assert replay.created_at == meta.created_at

    # Misses on params, fps and font hash changes.
    assert (
        get_cached_clip(
            STYLE_REF, {"title": "Khác"}, tier="DRAFT", fps=30, repo_root=repo, media_root=media
        )
        is None
    )
    assert (
        get_cached_clip(STYLE_REF, PARAMS, tier="DRAFT", fps=60, repo_root=repo, media_root=media)
        is None
    )
    monkeypatch.setattr("core.manim.cache_runner.get_font_hash", lambda: "changed")
    assert (
        get_cached_clip(STYLE_REF, PARAMS, tier="DRAFT", fps=30, repo_root=repo, media_root=media)
        is None
    )
