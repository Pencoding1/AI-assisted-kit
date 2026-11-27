"""Phase 1 timeline compiler contract tests (T1-T3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from core.compiler.timeline_compiler import (
    compile_timeline,
    resolve_asset_cue_frames,
    resolve_manim_cue_times,
)
from core.providers.tts.base import compute_tts_cache_key, get_wav_duration_ms
from core.providers.tts.mock_tts_adapter import MockTTSAdapter, _write_48k_pcm16_wav
from core.schemas.models import CaptionItem, SceneSpec, Timeline

VIDEO_ID = "ep_phase1"
VOICE_ID = "Hải Đăng"


# --------------------------------------------------------------------------- fixtures


def _prepare_store(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    media = tmp_path / "media"
    repo.mkdir()
    media.mkdir()
    (media / "audio").mkdir()
    (media / "audio" / "index.yaml").write_text(
        """
music_nocopyright:
  - track_id: bgm_tech
    relpath: audio/music_nocopyright/tech.mp3
    tags: [tech, fast]
    license_type: cc_by
    source_url: https://example.com/bgm
    bpm: 120
sfx:
  - sfx_id: sfx_whoosh
    relpath: audio/sfx/whoosh.wav
    tags: [whoosh, transition]
    license_type: cc0
    source_url: https://example.com/whoosh
    duration_ms: 350
""".strip(),
        encoding="utf-8",
    )
    for relpath in ("audio/music_nocopyright/tech.mp3", "audio/sfx/whoosh.wav"):
        target = media / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"0" * 64)
    return repo, media


def _wire_audio(media: Path) -> None:
    """MockTTSAdapter caches into media_root/cache/tts/<key>/ (real WAV + alignment)."""
    adapter = MockTTSAdapter(media_root=media)
    adapter.synthesize(
        text="Xin chào thế giới", display_text="Xin chào thế giới", voice_id=VOICE_ID
    )
    adapter.synthesize(
        text="visual test clip", display_text="visual test clip", voice_id=VOICE_ID
    )
    adapter.synthesize(text="beat scene", display_text="beat scene", voice_id=VOICE_ID)


def _write_spec(repo: Path, scenes: list[dict], bgm_track_id: str | None = None) -> Path:
    spec = {
        "schema_version": "1.0",
        "video_id": VIDEO_ID,
        "fps": 30,
        "default_voice_id": VOICE_ID,
        "default_rate": 1.0,
        "bgm_track_id": bgm_track_id,
        "scenes": scenes,
    }
    path = repo / "projects" / VIDEO_ID / "spec.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def _asset_item(
    asset_id: str = "s2_a",
    *,
    status: str = "approved",
    width: int = 1920,
    height: int = 1080,
    proxy_relpath: str | None = None,
    original_relpath: str | None = None,
) -> dict:
    return {
        "asset_id": asset_id,
        "scene_id": "S2",
        "candidate_label": f"S2:{asset_id.upper()}",
        "category": "real_verified",
        "status": status,
        "source_url": "https://example.com/asset",
        "license_type": "cc0",
        "width": width,
        "height": height,
        "anchor": {"x": 0.5, "y": 0.5, "scale": 1.0},
        "original_relpath": original_relpath
        or f"media/assets/originals/{VIDEO_ID}/{asset_id}.jpg",
        "proxy_relpath": proxy_relpath or f"media/assets/proxies/{VIDEO_ID}/{asset_id}.jpg",
    }


def _write_manifest(repo: Path, items: list[dict]) -> Path:
    path = repo / "projects" / VIDEO_ID / "assets_manifest.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            {"video_id": VIDEO_ID, "items": items},
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return path


def _touch_media(media: Path, relpath: str) -> Path:
    target = media / relpath.removeprefix("media/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 64)
    return target


def _manual_tts(
    media: Path, text: str, duration_ms: int, words: list[str]
) -> str:
    """Write a real 48 kHz WAV + alignment at the exact mock-tts cache location."""
    key = compute_tts_cache_key(
        text=text,
        voice_id=VOICE_ID,
        rate=1.0,
        model_id="mock-tts-v1",
        extra_params=None,
    )
    target = media / "cache" / "tts" / key
    target.mkdir(parents=True, exist_ok=True)
    wav_path = target / "audio.wav"
    _write_48k_pcm16_wav(wav_path, duration_ms=duration_ms)

    step = duration_ms / len(words)
    captions = []
    for index, word in enumerate(words):
        start = int(round(index * step))
        end = max(start, int(round((index + 1) * step)))
        captions.append(
            CaptionItem(
                text=word if index == 0 else f" {word}",
                startMs=start,
                endMs=end,
                timestampMs=(start + end) // 2,
                confidence=0.99,
            ).model_dump()
        )
    (target / "alignment.json").write_text(json.dumps(captions), encoding="utf-8")
    assert get_wav_duration_ms(wav_path) == duration_ms
    return key


def _timeline_spec(
    pace: float = 1.0, beat_markers: list[int] | None = None
) -> list[dict]:
    markers = beat_markers or [0, 1000, 2000]
    return [
        {
            "scene_id": "S1",
            "timing_authority": "audio",
            "engine": "remotion",
            "style_ref": "match_cut_anchor@v1",
            "spoken_text": "Xin chào thế giới",
            "display_text": "Xin chào thế giới",
            "padding_ms": 200,
            "anchor_words": ["thế"],
            "sfx_cues": [
                {
                    "cue_id": "c1",
                    "tag": "whoosh",
                    "at_word": "giới",
                    "offset_ms": 100,
                    "volume": 0.8,
                }
            ],
        },
        {
            "scene_id": "S2",
            "timing_authority": "visual",
            "engine": "remotion",
            "style_ref": "match_cut_anchor@v1",
            "spoken_text": "visual test clip",
            "display_text": "visual test clip",
            "duration_ms": 2000,
            "asset_ids": ["s2_a"],
            "anchor_words": ["visual"],
        },
        {
            "scene_id": "S3",
            "timing_authority": "beat",
            "engine": "remotion",
            "style_ref": "match_cut_anchor@v1",
            "spoken_text": "beat scene",
            "display_text": "beat scene",
            "beat_markers_ms": markers,
            "anchor_words": ["scene"],
        },
    ]


def _assert_no_outputs(repo: Path, media: Path) -> None:
    assert not (repo / "projects" / VIDEO_ID / "timeline.json").exists()
    assert not list((media / "timelines").glob("*.json"))


# --------------------------------------------------------------------------- T1


def test_t1_draft_and_final_timeline(tmp_path: Path) -> None:
    repo, media = _prepare_store(tmp_path)
    _wire_audio(media)
    _write_spec(repo, _timeline_spec(), bgm_track_id="bgm_tech")
    item = _asset_item(status="approved", width=1920)
    _write_manifest(repo, [item])
    _touch_media(media, item["proxy_relpath"])
    _touch_media(media, item["original_relpath"])

    draft = compile_timeline(
        video_id=VIDEO_ID,
        tier="DRAFT",
        pace=1.0,
        repo_root=repo,
        media_root=media,
        variant_suffix="v1",
    )

    # Sequential zero-overlap framing: 1160ms audio + 60 + 60 frames.
    assert [scene.start_frame for scene in draft.scenes] == [0, 35, 95]
    assert [scene.duration_in_frames for scene in draft.scenes] == [35, 60, 60]
    assert draft.total_frames == 155
    assert draft.bgm is not None
    assert draft.bgm.src == "media/audio/music_nocopyright/tech.mp3"

    s1, s2, s3 = draft.scenes
    assert s1.cue_frames["thế"] == 14
    assert s1.cue_frames == {"thế": 14}
    assert s1.sfx[0].start_frame == 25
    assert s1.sfx[0].src == "media/audio/sfx/whoosh.wav"
    assert s2.cue_frames["visual"] == 0
    assert s3.cue_frames["beat_0"] == 0
    assert s3.cue_frames["beat_1"] == 30
    assert s3.cue_frames["beat_2"] == 60

    # DRAFT uses proxy_relpath and writes both canonical outputs.
    assert s2.assets[0].src == item["proxy_relpath"]
    project_path = repo / "projects" / VIDEO_ID / "timeline.json"
    media_path = media / "timelines" / f"{VIDEO_ID}_v1.json"
    assert project_path.is_file()
    assert media_path.is_file()
    assert Timeline.model_validate(json.loads(project_path.read_text("utf-8"))) == draft

    final = compile_timeline(
        video_id=VIDEO_ID,
        tier="FINAL",
        pace=1.0,
        repo_root=repo,
        media_root=media,
    )
    assert [scene.start_frame for scene in final.scenes] == [0, 35, 95]
    assert final.total_frames == 155
    assert final.tier == "FINAL"
    # FINAL swaps to the original asset path.
    assert final.scenes[1].assets[0].src == item["original_relpath"]
    assert (media / "timelines" / f"{VIDEO_ID}.json").is_file()


# --------------------------------------------------------------------------- T2


def test_t2_pace_scaling(tmp_path: Path) -> None:
    repo, media = _prepare_store(tmp_path)
    _wire_audio(media)
    # Non-zero beat start: span is still 2000ms (500 -> 2500).
    _write_spec(repo, _timeline_spec(beat_markers=[500, 1500, 2500]))
    item = _asset_item()
    _write_manifest(repo, [item])
    _touch_media(media, item["proxy_relpath"])
    _touch_media(media, item["original_relpath"])

    slow = compile_timeline(
        VIDEO_ID, tier="DRAFT", pace=0.85, repo_root=repo, media_root=media
    )
    assert [s.duration_in_frames for s in slow.scenes] == [34, 51, 51]
    assert [s.start_frame for s in slow.scenes] == [0, 34, 85]
    assert slow.total_frames == 136
    assert slow.scenes[2].cue_frames["beat_0"] == 0
    assert slow.scenes[2].cue_frames["beat_1"] == 26
    assert slow.scenes[2].cue_frames["beat_2"] == 51

    fast = compile_timeline(
        VIDEO_ID, tier="DRAFT", pace=1.15, repo_root=repo, media_root=media
    )
    assert [s.duration_in_frames for s in fast.scenes] == [36, 69, 69]
    assert [s.start_frame for s in fast.scenes] == [0, 36, 105]
    assert fast.total_frames == 174
    assert fast.scenes[2].cue_frames["beat_1"] == 34
    assert fast.scenes[2].cue_frames["beat_2"] == 69


def test_t2_visual_speed_up_runs_real_ffmpeg(tmp_path: Path) -> None:
    repo, media = _prepare_store(tmp_path)
    text = "alpha beta gamma delta"
    text_key = _manual_tts(media, text, duration_ms=1080, words=["alpha", "beta", "gamma", "delta"])
    _write_spec(
        repo,
        [
            {
                "scene_id": "S1",
                "timing_authority": "visual",
                "overflow_policy": "speed_up",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "spoken_text": text,
                "display_text": text,
                "duration_ms": 1000,
                "anchor_words": ["beta"],
            }
        ],
    )

    timeline = compile_timeline(
        VIDEO_ID,
        tier="DRAFT",
        pace=1.0,
        repo_root=repo,
        media_root=media,
        tts_model_id="mock-tts-v1",
    )
    scene = timeline.scenes[0]
    assert scene.duration_in_frames == 30

    sped_dir = media / "cache" / "tts" / f"{text_key}_speed_1.0800"
    sped_wav = sped_dir / "audio.wav"
    assert sped_wav.is_file()
    sped_ms = get_wav_duration_ms(sped_wav)
    assert sped_ms < 1080
    assert abs(sped_ms - 1000) <= 20
    assert scene.audio_src is not None and "_speed_1.0800" in scene.audio_src

    # Captions compressed by 1/1.08 and clamped to the 1000ms visual window.
    assert [(c.startMs, c.endMs) for c in scene.captions] == [
        (0, 250),
        (250, 500),
        (500, 750),
        (750, 1000),
    ]
    assert all(c.timestampMs == (c.startMs + c.endMs) // 2 for c in scene.captions)
    # cue frame follows the scaled caption time: 250ms -> frame 8.
    assert scene.cue_frames["beta"] == 8


# --------------------------------------------------------------------------- T3


def _overflow_project(tmp_path: Path, **scene_overrides) -> tuple[Path, Path, str]:
    repo, media = _prepare_store(tmp_path)
    text = "alpha beta gamma delta"
    text_key = _manual_tts(
        media, text, duration_ms=scene_overrides.pop("audio_ms"), words=["a", "b", "c", "d"]
    )
    scene = {
        "scene_id": "S1",
        "timing_authority": "visual",
        "overflow_policy": "speed_up",
        "engine": "remotion",
        "style_ref": "match_cut_anchor@v1",
        "spoken_text": text,
        "display_text": text,
        "duration_ms": 1000,
    }
    scene.update(scene_overrides)
    _write_spec(repo, [scene])
    return repo, media, text_key


def test_t3_visual_overflow_above_112_raises(tmp_path: Path) -> None:
    repo, media, _ = _overflow_project(tmp_path, audio_ms=1250)
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(
            VIDEO_ID,
            tier="DRAFT",
            repo_root=repo,
            media_root=media,
            tts_model_id="mock-tts-v1",
        )
    assert "overflow_ms=250" in str(excinfo.value)
    assert "1.25" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_beat_overflow_above_112_raises(tmp_path: Path) -> None:
    repo, media, _ = _overflow_project(
        tmp_path,
        audio_ms=1200,
        timing_authority="beat",
        beat_markers_ms=[0, 1000],
        duration_ms=None,
    )
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(
            VIDEO_ID,
            tier="DRAFT",
            repo_root=repo,
            media_root=media,
            tts_model_id="mock-tts-v1",
        )
    assert "overflow_ms=200" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_fail_policy_raises_even_within_112(tmp_path: Path) -> None:
    repo, media, _ = _overflow_project(tmp_path, audio_ms=1080, overflow_policy="fail")
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(
            VIDEO_ID,
            tier="DRAFT",
            repo_root=repo,
            media_root=media,
            tts_model_id="mock-tts-v1",
        )
    assert "overflow_ms=80" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_zero_pace_rejected(tmp_path: Path) -> None:
    repo, media = _prepare_store(tmp_path)
    _write_spec(repo, _timeline_spec())
    with pytest.raises(ValueError):
        compile_timeline(VIDEO_ID, tier="DRAFT", pace=0.0, repo_root=repo, media_root=media)


def _final_gate_project(
    tmp_path: Path,
    *,
    item: dict | None,
    write_manifest: bool = True,
) -> tuple[Path, Path]:
    repo, media = _prepare_store(tmp_path)
    _write_spec(
        repo,
        [
            {
                "scene_id": "S1",
                "timing_authority": "visual",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "duration_ms": 1000,
                "asset_ids": ["s2_a"],
            }
        ],
    )
    if write_manifest:
        _write_manifest(repo, [item] if item else [])
        if item is not None:
            _touch_media(media, item["original_relpath"])
            _touch_media(media, item["proxy_relpath"])
    return repo, media


def test_t3_final_gate_pending_review(tmp_path: Path) -> None:
    repo, media = _final_gate_project(
        tmp_path, item=_asset_item(status="pending_review", width=1920)
    )
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(VIDEO_ID, tier="FINAL", repo_root=repo, media_root=media)
    assert "approved" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_final_gate_width_below_1080(tmp_path: Path) -> None:
    repo, media = _final_gate_project(tmp_path, item=_asset_item(status="approved", width=800))
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(VIDEO_ID, tier="FINAL", repo_root=repo, media_root=media)
    assert "1080" in str(excinfo.value)
    assert "800" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_final_gate_missing_asset(tmp_path: Path) -> None:
    repo, media = _final_gate_project(tmp_path, item=_asset_item(asset_id="other_asset"))
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(VIDEO_ID, tier="FINAL", repo_root=repo, media_root=media)
    assert "s2_a" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_t3_final_gate_missing_manifest(tmp_path: Path) -> None:
    repo, media = _final_gate_project(tmp_path, item=None, write_manifest=False)
    with pytest.raises(ValueError) as excinfo:
        compile_timeline(VIDEO_ID, tier="FINAL", repo_root=repo, media_root=media)
    assert "assets_manifest.yaml" in str(excinfo.value)
    _assert_no_outputs(repo, media)


def test_word_synced_visual_beats_and_manim_cues() -> None:
    captions = [
        CaptionItem(text="Bạn", startMs=0, endMs=300),
        CaptionItem(text="Và", startMs=2940, endMs=3200),
        CaptionItem(text="Sai", startMs=5800, endMs=6100),
        CaptionItem(text="Tại", startMs=9720, endMs=10000),
        CaptionItem(text="Query-Key-Value", startMs=2200, endMs=2800),
        CaptionItem(text="24", startMs=7320, endMs=7600),
    ]
    scene = SceneSpec(
        scene_id="S1",
        timing_authority="audio",
        engine="remotion",
        style_ref="match_cut_anchor@v1",
        spoken_text="Bạn Và Sai Tại",
        asset_ids=["s1_a", "s1_b", "s1_c", "s1_d"],
        params={
            "visual_beats": [
                {"asset_id": "s1_a", "at_word": "Bạn"},
                {"asset_id": "s1_b", "at_word": "Và"},
                {"asset_id": "s1_c", "at_word": "Sai"},
                {"asset_id": "s1_d", "at_word": "Tại"},
            ],
            "manim_cue_words": {
                "qkv": "Query-Key-Value",
                "layer24": "24",
            },
        },
    )
    cue_frames = resolve_asset_cue_frames(scene, captions, fps=24, duration_in_frames=264)
    assert cue_frames == [
        {"asset_id": "s1_a", "start_frame": 0},
        {"asset_id": "s1_b", "start_frame": 71},
        {"asset_id": "s1_c", "start_frame": 139},
        {"asset_id": "s1_d", "start_frame": 233},
    ]
    cue_times = resolve_manim_cue_times(scene.params, captions)
    assert cue_times == {"qkv": 2.2, "layer24": 7.32}
