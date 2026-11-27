"""Regenerate flat registry indexes for projects and style skills."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import yaml

from core.schemas.models import (
    ProjectMeta,
    RegistryEntry,
    RegistryIndex,
    SkillMeta,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _scan_projects(repo_root: Path) -> list[RegistryEntry]:
    entries: list[RegistryEntry] = []
    projects_dir = repo_root / "projects"
    if not projects_dir.is_dir():
        return entries
    for meta_path in sorted(projects_dir.glob("*/meta.yaml")):
        meta = ProjectMeta.model_validate(_read_yaml(meta_path))
        entries.append(
            RegistryEntry(
                id=meta.video_id,
                title=meta.title,
                status=meta.status,
                tags=sorted(set(meta.content_tags + meta.style_tags)),
                path=meta_path.relative_to(repo_root).as_posix(),
            )
        )
    return entries


def _scan_skills(repo_root: Path) -> list[RegistryEntry]:
    entries: list[RegistryEntry] = []
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        return entries
    for meta_path in sorted(skills_dir.glob("*/*/meta.yaml")):
        relative = meta_path.relative_to(repo_root)
        if "_drafts" in relative.parts:
            continue
        meta = SkillMeta.model_validate(_read_yaml(meta_path))
        entries.append(
            RegistryEntry(
                id=f"{meta.style_id}@v{meta.version}",
                title=meta.title,
                status=meta.status,
                tags=sorted(set(meta.tags)),
                path=relative.as_posix(),
            )
        )
    return entries


def _write_index(index: RegistryIndex, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            index.model_dump(mode="json"),
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def sync_registry(repo_root: Path = REPO_ROOT) -> tuple[RegistryIndex, RegistryIndex]:
    """Scan project/skill metadata and write sorted registry indexes."""
    updated_at = datetime.now(timezone.utc).isoformat()

    content_entries = sorted(_scan_projects(repo_root), key=lambda entry: entry.id)
    skill_entries = sorted(_scan_skills(repo_root), key=lambda entry: entry.id)

    content_index = RegistryIndex(updated_at=updated_at, entries=content_entries)
    skills_index = RegistryIndex(updated_at=updated_at, entries=skill_entries)

    registry_dir = repo_root / "registry"
    _write_index(content_index, registry_dir / "content_index.yaml")
    _write_index(skills_index, registry_dir / "skills_index.yaml")
    return content_index, skills_index


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync project and skill registry indexes.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    args = parser.parse_args()

    content_index, skills_index = sync_registry(args.repo_root)
    print(
        f"[OK] content_index={len(content_index.entries)} "
        f"skills_index={len(skills_index.entries)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
