"""Phase 0 unit tests for RealImageManager and MusicSfxCatalog."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from core.providers.audio.music_sfx_catalog import MusicSfxCatalog
from core.providers.image.real_image_manager import RealImageManager


def _make_sample_image(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> Path:
    img = Image.new("RGB", size, color=color)
    img.save(path, format="JPEG")
    return path


def test_real_image_manager_ingest_and_batch_approve(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    media_root = tmp_path / "media"
    src_dir = tmp_path / "src"
    repo_root.mkdir()
    media_root.mkdir()
    src_dir.mkdir()

    f1 = _make_sample_image(src_dir / "cand1.jpg", (1080, 1920), (200, 40, 40))
    f2 = _make_sample_image(src_dir / "cand2.jpg", (1080, 1920), (40, 200, 40))
    f3 = _make_sample_image(src_dir / "cand3.jpg", (1080, 1920), (40, 40, 200))

    mgr = RealImageManager(repo_root=repo_root, media_root=media_root)
    manifest1, sheet1 = mgr.ingest(
        video_id="ep_test",
        scene_id="S1",
        files=[f1, f2],
        source_url="https://commons.wikimedia.org/example",
        license_type="cc_by",
    )
    assert sheet1.is_file()
    assert len(manifest1.items) == 2
    assert [i.candidate_label for i in manifest1.items] == ["S1:A", "S1:B"]
    assert all(i.status == "pending_review" for i in manifest1.items)

    # Check 540px proxy dimensions
    proxy_a = media_root / "assets" / "proxies" / "ep_test" / "s1_a.jpg"
    assert proxy_a.is_file()
    with Image.open(proxy_a) as im:
        assert im.size == (540, 960)

    mgr.ingest(video_id="ep_test", scene_id="S2", files=[f3], license_type="cc0")
    approved_manifest = mgr.approve(video_id="ep_test", picks_expr="S1:B,S2:A")
    status_by_label = {i.candidate_label: i.status for i in approved_manifest.items}
    assert status_by_label == {"S1:A": "rejected", "S1:B": "approved", "S2:A": "approved"}


def test_music_sfx_catalog_tag_filtering(tmp_path: Path) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True)
    (audio_dir / "index.yaml").write_text(
        """
music_nocopyright:
  - track_id: bgm_tech_pulse
    relpath: audio/music_nocopyright/tech_pulse.mp3
    tags: [tech, fast, ambient]
    license_type: cc_by
    source_url: https://example.com/bgm
    bpm: 120
    beat_markers_ms: [0, 500, 1000, 1500]
  - track_id: bgm_chill
    relpath: audio/music_nocopyright/chill.mp3
    tags: [lofi]
    license_type: cc0
    source_url: https://example.com/chill
sfx:
  - sfx_id: sfx_whoosh
    relpath: audio/sfx/whoosh.wav
    tags: [transition, whoosh]
    license_type: cc0
    source_url: https://example.com/whoosh
    duration_ms: 350
""".strip(),
        encoding="utf-8",
    )

    catalog = MusicSfxCatalog(media_root=tmp_path)
    bgm = catalog.search_bgm(["tech", "fast"])
    assert len(bgm) == 1
    assert bgm[0].track_id == "bgm_tech_pulse"
    assert bgm[0].relpath == "media/audio/music_nocopyright/tech_pulse.mp3"
    assert bgm[0].beat_markers_ms == [0, 500, 1000, 1500]

    sfx = catalog.search_sfx(["whoosh"])
    assert len(sfx) == 1
    assert sfx[0].sfx_id == "sfx_whoosh"
    assert sfx[0].relpath == "media/audio/sfx/whoosh.wav"
