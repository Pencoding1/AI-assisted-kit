"""Phase 3 end-to-end tests (T1-T4)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from PIL import Image

from core.compiler import timeline_compiler
from core.providers.audio.music_sfx_catalog import MusicSfxCatalog
from core.providers.tts.base import compute_tts_cache_key, get_wav_duration_ms
from core.providers.tts.mock_tts_adapter import _write_48k_pcm16_wav
from core.schemas.models import (
    AssetManifest,
    AudioIndex,
    CaptionItem,
    ManimMeta,
    ProjectSpec,
    ProjectState,
    Timeline,
)
from core.scripts import render_pipeline
from core.scripts.clean_cache import clean_cache
from core.scripts.render_pipeline import run_pipeline
from projects.ep001_deep_cross_attention.generate_ep001_assets import (
    generate_ep001_assets,
)

VIDEO_ID = "ep_e2e"
EP001_ID = "ep001_deep_cross_attention"
VOICE_ID = "Hải Đăng"
BGM_RELPATH = "audio/music_nocopyright/bgm_veritasium_pulse.wav"
SFX_NAMES = ("whoosh", "impact", "pop", "data_tick")


# --------------------------------------------------------------------------- helpers


def _write_yaml(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def _media_path(media_root: Path, relpath: str) -> Path:
    return media_root / relpath.removeprefix("media/")


def _ffmpeg_bin() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _ffprobe_bin() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def _ep001_spec_payload() -> dict:
    return {
        "schema_version": "1.0",
        "video_id": EP001_ID,
        "fps": 30,
        "default_voice_id": VOICE_ID,
        "default_rate": 1.0,
        "default_voice_profile": {
            "temperature": 0.66,
            "top_k": 20,
            "top_p": 0.92,
            "repetition_penalty": 1.2,
            "max_chars": 115,
            "pause_scale": 1.12,
            "seed": 42,
            "use_ref_codes": True,
            "denoise_output_mix": 0.55,
            "pitch_semitones": -0.35,
            "fx_preset": "veritasium_drama",
        },
        "bgm_track_id": None,
        "scenes": [
            {
                "scene_id": "S1",
                "timing_authority": "audio",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "voice_profile": {
                    "temperature": 0.68,
                    "max_chars": 105,
                    "pause_scale": 1.2,
                    "seed": 42,
                    "denoise_output_mix": 0.55,
                    "pitch_semitones": -0.4,
                    "fx_preset": "veritasium_drama",
                },
                "spoken_text": "Bạn chồng sáu mươi tầng Transformer lên nhau. Tại sao lại như vậy?",
                "display_text": "Bạn chồng 60 tầng Transformer lên nhau. Tại sao lại như vậy?",
                "padding_ms": 150,
                "anchor_words": ["Transformer", "60"],
                "params": {"hook": "information_dilution"},
            },
            {
                "scene_id": "S2",
                "timing_authority": "audio",
                "engine": "manim",
                "style_ref": "manim_math_short@v1",
                "voice_profile": {
                    "temperature": 0.60,
                    "max_chars": 120,
                    "pause_scale": 1.05,
                    "seed": 42,
                    "denoise_output_mix": 0.55,
                    "pitch_semitones": -0.25,
                    "fx_preset": "veritasium_drama",
                },
                "spoken_text": "Trong kết nối phần dư truyền thống, mỗi tầng cộng thẳng x.",
                "display_text": "Trong Residual truyền thống, mỗi tầng cộng thẳng x.",
                "padding_ms": 150,
                "params": {
                    "title": "Information Dilution",
                    "formula_latex": "x_{t+1} = x_t + f(x_t)",
                    "highlight_color": "#FF6B6B",
                    "duration_sec": 12.0,
                },
            },
            {
                "scene_id": "S3",
                "timing_authority": "visual",
                "duration_ms": 10500,
                "overflow_policy": "speed_up",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "rate": 1.04,
                "spoken_text": "Nghiên cứu Deep Cross Attention đã thay đổi luật chơi.",
                "display_text": "DeepCrossAttention thay đổi luật chơi: mỗi tầng tự truy vấn.",
                "padding_ms": 120,
                "anchor_words": ["DeepCrossAttention", "truy"],
                "params": {"cutIntervalFrames": 24, "zoomScale": 1.15},
            },
            {
                "scene_id": "S4",
                "timing_authority": "audio",
                "engine": "manim",
                "style_ref": "manim_math_short@v1",
                "voice_profile": {
                    "temperature": 0.60,
                    "max_chars": 120,
                    "pause_scale": 1.05,
                    "seed": 42,
                    "denoise_output_mix": 0.55,
                    "pitch_semitones": -0.25,
                    "fx_preset": "veritasium_drama",
                },
                "spoken_text": "Cơ chế chú ý chéo theo chiều sâu dùng truy vấn phụ thuộc đầu vào.",
                "display_text": (
                    "Depth-Wise Cross-Attention dùng Query-Key-Value phụ thuộc đầu vào."
                ),
                "padding_ms": 150,
                "params": {
                    "title": "Depth-Wise Cross-Attention",
                    "formula_latex": "\\text{Attn}(Q_t, K_{1:t}, V_{1:t})",
                    "highlight_color": "#4ECDC4",
                    "duration_sec": 13.0,
                },
            },
            {
                "scene_id": "S5",
                "timing_authority": "beat",
                "beat_markers_ms": [0, 1500, 3000, 4500, 6500, 8500],
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "rate": 1.04,
                "voice_profile": {
                    "temperature": 0.66,
                    "max_chars": 105,
                    "pause_scale": 1.15,
                    "seed": 42,
                    "denoise_output_mix": 0.55,
                    "pitch_semitones": -0.35,
                    "fx_preset": "veritasium_drama",
                },
                "spoken_text": "Kết quả là tốc độ hội tụ nhanh gấp ba lần trên cùng ngân sách.",
                "display_text": (
                    "Kết quả: hội tụ nhanh gấp 3x trên cùng compute! AI nối lại đường truyền."
                ),
                "padding_ms": 150,
                "anchor_words": ["3x", "AI"],
                "params": {"speedup": "3x"},
            },
        ],
    }


def _e2e_spec_payload() -> dict:
    return {
        "schema_version": "1.0",
        "video_id": VIDEO_ID,
        "fps": 30,
        "default_voice_id": VOICE_ID,
        "default_rate": 1.0,
        "default_voice_profile": {"temperature": 0.65, "seed": 42},
        "bgm_track_id": None,
        "scenes": [
            {
                "scene_id": "S1",
                "timing_authority": "audio",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
                "spoken_text": "Xin chào thế giới",
                "display_text": "Xin chào thế giới",
                "padding_ms": 100,
                "params": {"cutIntervalFrames": 24, "zoomScale": 1.15},
            },
            {
                "scene_id": "S2",
                "timing_authority": "audio",
                "engine": "manim",
                "style_ref": "manim_math_short@v1",
                "spoken_text": "Manim scene",
                "display_text": "Manim scene",
                "padding_ms": 100,
                "params": {"diagram_mode": "residual_dilution", "duration_sec": 6.0},
            },
        ],
    }


def _make_tone_mp4(path: Path, silent: bool = False) -> None:
    command = [
        _ffmpeg_bin(),
        "-y",
        "-hide_banner",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=540x960:d=2:r=30",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=48000:cl=mono" if silent else "sine=frequency=440:sample_rate=48000:duration=2",
        "-shortest",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        str(path),
    ]
    proc = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-1200:]


def _probe_audio_stream(mp4_path: Path) -> dict:
    proc = subprocess.run(
        [
            _ffprobe_bin(),
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["streams"][0]


# --------------------------------------------------------------------------- T1


def test_t1_asset_generation_idempotent_and_cache_cleanup(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    media = tmp_path / "media"
    repo.mkdir()
    media.mkdir()
    original_raw = _ep001_spec_payload()
    _write_yaml(repo / "projects" / EP001_ID / "spec.yaml", original_raw)
    before = ProjectSpec.model_validate(original_raw)

    generate_ep001_assets(repo_root=repo, media_root=media)
    first_manifest = AssetManifest.model_validate(
        yaml.safe_load(
            (repo / "projects" / EP001_ID / "assets_manifest.yaml").read_text(encoding="utf-8")
        )
    )
    generate_ep001_assets(repo_root=repo, media_root=media)
    manifest = AssetManifest.model_validate(
        yaml.safe_load(
            (repo / "projects" / EP001_ID / "assets_manifest.yaml").read_text(encoding="utf-8")
        )
    )

    expected_ids = {
        "s1_a",
        "s1_b",
        "s1_c",
        "s1_d",
        "s3_a",
        "s3_b",
        "s3_c",
        "s5_a",
        "s5_b",
        "s5_c",
    }
    assert len(first_manifest.items) == 10
    assert len(manifest.items) == 10
    assert {item.asset_id for item in manifest.items} == expected_ids
    assert [item.asset_id for item in first_manifest.items] == [
        item.asset_id for item in manifest.items
    ]
    assert all(item.status == "approved" for item in manifest.items)
    assert all(item.width == 1080 and item.height == 1920 for item in manifest.items)
    assert all(item.anchor is not None and item.anchor.y == 0.42 for item in manifest.items)

    for item in manifest.items:
        original_path = _media_path(media, item.original_relpath)
        proxy_path = _media_path(media, item.proxy_relpath)
        assert original_path.is_file()
        assert proxy_path.is_file()
        with Image.open(original_path) as image:
            assert image.size == (1080, 1920)
        with Image.open(proxy_path) as image:
            assert image.size == (540, 960)

    after = ProjectSpec.model_validate(
        yaml.safe_load(
            (repo / "projects" / EP001_ID / "spec.yaml").read_text(encoding="utf-8")
        )
    )
    assert after.bgm_track_id == "bgm_veritasium_pulse"
    assert after.default_voice_profile == before.default_voice_profile
    for before_scene, after_scene in zip(before.scenes, after.scenes, strict=True):
        assert after_scene.scene_id == before_scene.scene_id
        assert after_scene.spoken_text == before_scene.spoken_text
        assert after_scene.display_text == before_scene.display_text
        assert after_scene.rate == before_scene.rate
        assert after_scene.voice_profile == before_scene.voice_profile

    by_id = {scene.scene_id: scene for scene in after.scenes}
    assert by_id["S1"].asset_ids == ["s1_a", "s1_b", "s1_c", "s1_d"]
    assert by_id["S3"].asset_ids == ["s3_a", "s3_b", "s3_c"]
    assert by_id["S5"].asset_ids == ["s5_a", "s5_b", "s5_c"]
    assert by_id["S5"].beat_markers_ms == [0, 1800, 3600, 5400, 7200, 9000, 10800]
    assert by_id["S5"].overflow_policy == "speed_up"
    assert by_id["S2"].params["diagram_mode"] == "residual_dilution"
    assert by_id["S2"].params["title"] == "Information Dilution"
    assert by_id["S4"].params["diagram_mode"] == "depth_cross_attention"
    assert {cue.tag for cue in by_id["S1"].sfx_cues} == {"whoosh", "impact"}
    assert {cue.tag for cue in by_id["S3"].sfx_cues} == {"whoosh", "data_tick"}
    assert {cue.tag for cue in by_id["S5"].sfx_cues} == {"impact", "pop", "data_tick"}

    catalog = MusicSfxCatalog(media_root=media)
    audio_index = AudioIndex.model_validate(catalog.load_index().model_dump(mode="json"))
    assert [track.track_id for track in audio_index.music_nocopyright].count(
        "bgm_veritasium_pulse"
    ) == 1
    assert len(audio_index.sfx) == 4
    assert get_wav_duration_ms(media / BGM_RELPATH) == 65000
    for name in SFX_NAMES:
        sfx_path = media / "audio" / "sfx" / f"{name}.wav"
        assert sfx_path.is_file()
        assert get_wav_duration_ms(sfx_path) > 0
        matches = catalog.search_sfx([name])
        assert len(matches) == 1
        assert matches[0].tags == [name]

    # clean_cache: active dirs referenced by both timeline locations survive.
    active_tts = media / "cache" / "tts" / "active_key"
    _write_48k_pcm16_wav(active_tts / "audio.wav", duration_ms=500)
    active_manim = media / "cache" / "manim" / "active_manim_draft"
    active_manim.mkdir(parents=True)
    (active_manim / "clip.mp4").write_bytes(b"0" * 128)
    stale = media / "cache" / "tts" / "stale_key"
    _write_48k_pcm16_wav(stale / "audio.wav", duration_ms=500)

    old = time.time() - 60 * 86400
    for path in (stale, stale / "audio.wav"):
        os.utime(path, (old, old))

    project_timeline = repo / "projects" / EP001_ID / "timeline.json"
    project_timeline.write_text(
        json.dumps(
            {
                "video_id": EP001_ID,
                "scenes": [{"audio_src": "media/cache/tts/active_key/audio.wav"}],
            }
        ),
        encoding="utf-8",
    )
    media_timeline = media / "timelines" / f"{EP001_ID}.json"
    media_timeline.parent.mkdir(parents=True, exist_ok=True)
    media_timeline.write_text(
        json.dumps(
            {
                "video_id": EP001_ID,
                "scenes": [
                    {"manim_clip_src": "media/cache/manim/active_manim_draft/clip.mp4"}
                ],
            }
        ),
        encoding="utf-8",
    )

    deleted = clean_cache(media_root=media, repo_root=repo, max_age_days=14, max_size_mb=2048)
    assert stale in deleted
    assert not stale.exists()
    assert active_tts.is_dir()
    assert active_manim.is_dir()


# --------------------------------------------------------------------------- T2


def test_t2_loudnorm_two_pass_and_silent_fallback(tmp_path: Path) -> None:
    voiced = tmp_path / "voiced.mp4"
    _make_tone_mp4(voiced)
    normalized = tmp_path / "voiced_norm.mp4"

    render_pipeline._apply_loudnorm_2pass(voiced, normalized)
    assert normalized.is_file()
    assert normalized.stat().st_size > 0

    stream = _probe_audio_stream(normalized)
    assert stream["codec_name"] == "aac"
    assert int(stream["sample_rate"]) == 48000

    stats = render_pipeline.measure_loudnorm_stats(normalized)
    assert set(stats) == {"input_i", "input_tp", "input_lra"}
    assert abs(stats["input_i"] - (-14.0)) <= 1.5

    silent = tmp_path / "silent.mp4"
    _make_tone_mp4(silent, silent=True)
    silent_norm = tmp_path / "silent_norm.mp4"
    render_pipeline._apply_loudnorm_2pass(silent, silent_norm)
    assert silent_norm.is_file()
    assert silent_norm.stat().st_size > 0
    silent_stats = render_pipeline.measure_loudnorm_stats(silent_norm)
    assert set(silent_stats) == {"input_i", "input_tp", "input_lra"}


# --------------------------------------------------------------------------- T3


def test_t3_missing_spec_raises(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    media = tmp_path / "media"
    repo.mkdir()
    media.mkdir()

    with pytest.raises(ValueError) as excinfo:
        run_pipeline(
            "missing_video",
            "draft",
            skip_doctor=True,
            skip_tts=True,
            repo_root=repo,
            media_root=media,
        )
    assert "spec.yaml" in str(excinfo.value)


def test_t3_final_gate_pending_review_raises(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    media = tmp_path / "media"
    repo.mkdir()
    media.mkdir()
    _write_yaml(
        repo / "projects" / VIDEO_ID / "spec.yaml",
        {
            "schema_version": "1.0",
            "video_id": VIDEO_ID,
            "fps": 30,
            "scenes": [
                {
                    "scene_id": "S1",
                    "timing_authority": "visual",
                    "engine": "remotion",
                    "style_ref": "match_cut_anchor@v1",
                    "duration_ms": 1000,
                    "asset_ids": ["s1_a"],
                }
            ],
        },
    )
    _write_yaml(
        repo / "projects" / VIDEO_ID / "assets_manifest.yaml",
        {
            "video_id": VIDEO_ID,
            "items": [
                {
                    "asset_id": "s1_a",
                    "scene_id": "S1",
                    "candidate_label": "S1:A",
                    "category": "ai_generated",
                    "status": "pending_review",
                    "source_url": "local://procedural-editorial",
                    "license_type": "cc0",
                    "width": 1080,
                    "height": 1920,
                    "anchor": {"x": 0.5, "y": 0.42, "scale": 1.0},
                    "original_relpath": f"media/assets/originals/{VIDEO_ID}/s1_a.png",
                    "proxy_relpath": f"media/assets/proxies/{VIDEO_ID}/s1_a.jpg",
                }
            ],
        },
    )
    _media_path(media, f"assets/originals/{VIDEO_ID}/s1_a.png").parent.mkdir(
        parents=True
    )
    _media_path(media, f"assets/originals/{VIDEO_ID}/s1_a.png").write_bytes(b"0" * 64)

    with pytest.raises(ValueError) as excinfo:
        run_pipeline(
            VIDEO_ID,
            "final",
            skip_doctor=True,
            skip_tts=True,
            repo_root=repo,
            media_root=media,
        )
    assert "approved" in str(excinfo.value)

    exit_code = render_pipeline.main(
        [
            "--mode",
            "draft",
            "--skip-doctor",
            "--skip-tts",
            "--repo-root",
            str(repo),
            "--media-root",
            str(media),
            "missing_video",
        ]
    )
    assert exit_code == 1


# --------------------------------------------------------------------------- T4


def test_t4_orchestration_sequence_and_variant_props(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    media = tmp_path / "media"
    repo.mkdir()
    media.mkdir()
    _write_yaml(repo / "projects" / VIDEO_ID / "spec.yaml", _e2e_spec_payload())

    events: list[str] = []

    class FakeTTS:
        def __init__(self, media_root: Path | None = None, threads: int = 4) -> None:
            assert threads == 4
            self.media_root = Path(media_root)
            self._closed = False
            events.append("tts.init")

        def __enter__(self) -> FakeTTS:
            return self

        def __exit__(self, exc_type, exc_val, exc_tb) -> None:
            self.close()

        def synthesize(
            self,
            text: str,
            voice_id: str | None = None,
            rate: float = 1.0,
            ref_audio: str | None = None,
            voice_profile=None,
            **kwargs,
        ) -> SimpleNamespace:
            events.append(f"tts.synthesize:{text}")
            extra_params = (
                voice_profile.model_dump(mode="json") if voice_profile is not None else None
            )
            key = compute_tts_cache_key(
                text=text,
                voice_id=voice_id or VOICE_ID,
                rate=rate,
                model_id=render_pipeline.DEFAULT_MODEL_ID,
                ref_audio=ref_audio,
                extra_params=extra_params,
            )
            wav_path = self.media_root / "cache" / "tts" / key / "audio.wav"
            _write_48k_pcm16_wav(wav_path, duration_ms=1000)
            return SimpleNamespace(wav_path=wav_path, duration_ms=1000)

        def close(self) -> None:
            if not self._closed:
                self._closed = True
                events.append("tts.close")

    class FakeWhisper:
        def __init__(self, cpu_threads: int = 4) -> None:
            assert cpu_threads == 4
            self._closed = False
            events.append("whisper.init")

        def __enter__(self) -> FakeWhisper:
            return self

        def __exit__(self, exc_type, exc_val, exc_tb) -> None:
            self.close()

        def align(
            self,
            wav_path: Path,
            display_text: str,
            output_path: Path | None = None,
            language: str = "vi",
        ) -> list[CaptionItem]:
            assert language == "vi"
            events.append("whisper.align")
            duration_ms = get_wav_duration_ms(wav_path)
            tokens = display_text.split()
            step = duration_ms / max(1, len(tokens))
            captions: list[dict] = []
            for index, token in enumerate(tokens):
                start = int(round(index * step))
                end = max(start, int(round((index + 1) * step)))
                captions.append(
                    CaptionItem(
                        text=token if index == 0 else f" {token}",
                        startMs=start,
                        endMs=end,
                        timestampMs=(start + end) // 2,
                        confidence=0.99,
                    ).model_dump()
                )
            assert output_path is not None
            output_path.write_text(
                json.dumps(captions, ensure_ascii=False),
                encoding="utf-8",
            )
            return []

        def close(self) -> None:
            if not self._closed:
                self._closed = True
                events.append("whisper.close")

    def fake_render_manim_scene(**kwargs) -> ManimMeta:
        events.append("manim")
        return ManimMeta(
            cache_key="a" * 24,
            style_ref=kwargs["style_ref"],
            tier=kwargs["tier"],
            fps=kwargs["fps"],
            transparent=kwargs["transparent"],
            clip_relpath="media/cache/manim/fake/clip.mp4",
            duration_ms=1000,
            created_at="2026-01-01T00:00:00+00:00",
        )

    npx_calls: list[dict] = []

    def fake_run_npx(args: list[str], repo_root: Path) -> None:
        events.append("remotion")
        npx_calls.append({"args": list(args), "cwd": str(repo_root)})
        if len(args) >= 4 and args[1] in {"render", "still"}:
            out_file = Path(args[3])
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_bytes(b"stub")

    real_compile = timeline_compiler.compile_timeline

    def recording_compile(*args, **kwargs) -> Timeline:
        events.append("compiler")
        return real_compile(*args, **kwargs)

    monkeypatch.setattr(render_pipeline, "VieneuTTSAdapter", FakeTTS)
    monkeypatch.setattr(render_pipeline, "WhisperAligner", FakeWhisper)
    monkeypatch.setattr(render_pipeline, "render_manim_scene", fake_render_manim_scene)
    monkeypatch.setattr(render_pipeline, "compile_timeline", recording_compile)
    monkeypatch.setattr(render_pipeline, "_run_npx", fake_run_npx)

    primary = run_pipeline(
        VIDEO_ID,
        "draft",
        variants=True,
        still_check=True,
        skip_doctor=True,
        repo_root=repo,
        media_root=media,
    )

    assert primary == media / "renders" / VIDEO_ID / "draft_v2_normal.mp4"
    assert events.index("tts.close") < events.index("whisper.init")
    assert events.index("whisper.close") < events.index("manim")
    assert events.index("manim") < events.index("compiler")
    assert events.index("compiler") < events.index("remotion")
    assert events.count("compiler") == 4

    stills_dir = media / "renders" / VIDEO_ID / "stills"
    main_props = stills_dir / f"props_{VIDEO_ID}.json"
    assert main_props.is_file()
    assert json.loads(main_props.read_text(encoding="utf-8")) == {
        "timelinePath": f"media/timelines/{VIDEO_ID}.json",
        "showSafeZone": False,
    }
    for suffix in ("v1_fast", "v2_normal", "v3_slow"):
        props_path = stills_dir / f"props_{VIDEO_ID}_{suffix}.json"
        assert props_path.is_file()
        payload = json.loads(props_path.read_text(encoding="utf-8"))
        assert payload["timelinePath"] == f"media/timelines/{VIDEO_ID}_{suffix}.json"
        assert payload["showSafeZone"] is False

    vietnamese_fixture = json.loads(
        (stills_dir / "fixture_vietnamese_diacritics.json").read_text(encoding="utf-8")
    )
    assert vietnamese_fixture["headline"] == (
        "Kiểm định dấu tiếng Việt: ế, ộ, ử, ặ — DeepCrossAttention"
    )
    for fixture_name in ("fixture_short", "fixture_aspect_mismatch"):
        assert (stills_dir / f"{fixture_name}.json").is_file()

    assert all(call["cwd"] == str(repo) for call in npx_calls)
    render_calls = [call["args"] for call in npx_calls if call["args"][1] == "render"]
    assert {Path(args[3]).name for args in render_calls} == {
        "draft_v1_fast.mp4",
        "draft_v2_normal.mp4",
        "draft_v3_slow.mp4",
    }
    renders_dir = media / "renders" / VIDEO_ID
    assert all((renders_dir / name).is_file() for name in (
        "draft_v1_fast.mp4",
        "draft_v2_normal.mp4",
        "draft_v3_slow.mp4",
    ))
    assert all("--scale=0.5" in args for args in render_calls)
    assert all(any(arg.startswith("--props=") for arg in args) for args in render_calls)

    still_calls = [call["args"] for call in npx_calls if call["args"][1] == "still"]
    assert sum(1 for args in still_calls if args[2] == "SkillFixturePreview") == 3
    assert all("--frame=15" in args for args in still_calls)

    state_raw = yaml.safe_load(
        (repo / "projects" / VIDEO_ID / "state.yaml").read_text(encoding="utf-8")
    )
    state = ProjectState.model_validate(state_raw)
    assert state.current_stage == "draft_preview"
    assert {Path(path).name for path in state.last_draft_paths} == {
        "draft_v1_fast.mp4",
        "draft_v2_normal.mp4",
        "draft_v3_slow.mp4",
    }

    for suffix in ("", "_v1_fast", "_v2_normal", "_v3_slow"):
        timeline_path = media / "timelines" / f"{VIDEO_ID}{suffix}.json"
        assert timeline_path.is_file()
        Timeline.model_validate(json.loads(timeline_path.read_text(encoding="utf-8")))
