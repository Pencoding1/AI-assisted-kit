"""Phase 2 skill, template, registry and Manim smoke tests (T4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import BaseModel

from core.manim.cache_runner import render_manim_scene
from core.schemas.models import ProjectMeta, ProjectSpec, RegistryIndex, SkillMeta

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read_yaml(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(payload, dict), f"{path} must contain a YAML mapping"
    return payload


def test_t4_pinned_skill_metas_validate() -> None:
    meta_paths = sorted((REPO_ROOT / "skills").glob("*/v*/meta.yaml"))
    assert meta_paths, "expected at least one skills/<style_id>/v<N>/meta.yaml"

    parsed_ids: list[str] = []
    for meta_path in meta_paths:
        meta = SkillMeta.model_validate(_read_yaml(meta_path))
        parsed_ids.append(f"{meta.style_id}@v{meta.version}")

    assert "match_cut_anchor@v1" in parsed_ids
    assert "manim_math_short@v1" in parsed_ids


@pytest.mark.parametrize(
    ("relative_path", "model"),
    [
        ("templates/spec.template.yaml", ProjectSpec),
        ("templates/meta.template.yaml", ProjectMeta),
        ("templates/skill_meta.template.yaml", SkillMeta),
    ],
)
def test_t4_templates_validate(
    relative_path: str,
    model: type[BaseModel],
) -> None:
    path = REPO_ROOT / relative_path
    assert path.is_file(), f"missing template: {path}"
    model.model_validate(_read_yaml(path))


def test_t4_registry_indexes_validate() -> None:
    registry_paths = sorted((REPO_ROOT / "registry").glob("*.yaml"))
    assert registry_paths, "expected registry/content_index.yaml + skills_index.yaml"

    loaded = {
        path.name: RegistryIndex.model_validate(_read_yaml(path))
        for path in registry_paths
    }
    assert "content_index.yaml" in loaded
    assert "skills_index.yaml" in loaded

    skill_ids = {entry.id for entry in loaded["skills_index.yaml"].entries}
    assert {"match_cut_anchor@v1", "manim_math_short@v1"} <= skill_ids


def test_t4_manim_short_renders_real_mp4(tmp_path: Path) -> None:
    media_root = tmp_path / "media"

    meta = render_manim_scene(
        style_ref="manim_math_short@v1",
        params={"diagram_mode": "residual_dilution", "duration_sec": 2.0},
        tier="DRAFT",
        fps=30,
        repo_root=REPO_ROOT,
        media_root=media_root,
    )

    clip_path = media_root / meta.clip_relpath.removeprefix("media/")
    assert clip_path.is_file()
    assert clip_path.suffix == ".mp4"
    assert clip_path.stat().st_size > 0
    assert meta.style_ref == "manim_math_short@v1"
    assert meta.tier == "DRAFT"
