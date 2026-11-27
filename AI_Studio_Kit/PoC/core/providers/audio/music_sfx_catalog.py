"""No-copyright music and SFX catalog lookup from $MEDIA_STORE_ROOT/audio/index.yaml."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml
from dotenv import load_dotenv

from core.providers.tts.base import get_media_store_root
from core.schemas.models import AudioIndex, AudioTrackItem, SfxTrackItem


class MusicSfxCatalog:
    """Tag-based query interface over $MEDIA_STORE_ROOT/audio/index.yaml."""

    def __init__(self, media_root: Path | None = None) -> None:
        load_dotenv()
        self.media_root = media_root or get_media_store_root()
        self.index_path = self.media_root / "audio" / "index.yaml"

    def load_index(self) -> AudioIndex:
        if not self.index_path.is_file():
            return AudioIndex()
        raw = yaml.safe_load(self.index_path.read_text(encoding="utf-8")) or {}
        return AudioIndex.model_validate(raw)

    def _normalize_media_relpath(self, relpath: str) -> str:
        clean = relpath.replace("\\", "/").lstrip("/")
        if clean.startswith("media/"):
            return clean
        return f"media/{clean}"

    def search_bgm(self, tags: list[str] | None = None) -> list[AudioTrackItem]:
        index = self.load_index()
        wanted = {t.strip().lower() for t in (tags or []) if t.strip()}
        matches: list[AudioTrackItem] = []
        for track in index.music_nocopyright:
            track_tags = {t.lower() for t in track.tags}
            if not wanted or wanted.issubset(track_tags):
                matches.append(
                    track.model_copy(
                        update={"relpath": self._normalize_media_relpath(track.relpath)}
                    )
                )
        return matches

    def search_sfx(self, tags: list[str] | None = None) -> list[SfxTrackItem]:
        index = self.load_index()
        wanted = {t.strip().lower() for t in (tags or []) if t.strip()}
        matches: list[SfxTrackItem] = []
        for item in index.sfx:
            item_tags = {t.lower() for t in item.tags}
            if not wanted or wanted.issubset(item_tags):
                matches.append(
                    item.model_copy(update={"relpath": self._normalize_media_relpath(item.relpath)})
                )
        return matches


def main() -> int:
    parser = argparse.ArgumentParser(description="Query no-copyright BGM and SFX catalog.")
    parser.add_argument("--type", choices=["bgm", "sfx"], required=True)
    parser.add_argument("--tag", action="append", default=[])
    args = parser.parse_args()

    catalog = MusicSfxCatalog()
    if args.type == "bgm":
        for track in catalog.search_bgm(args.tag):
            print(f"{track.track_id} | {track.relpath} | beats={len(track.beat_markers_ms)}")
    else:
        for item in catalog.search_sfx(args.tag):
            print(f"{item.sfx_id} | {item.relpath} | dur={item.duration_ms}ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
