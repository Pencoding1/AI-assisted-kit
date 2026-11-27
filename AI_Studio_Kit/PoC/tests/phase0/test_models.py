"""Phase 0 unit tests for canonical Pydantic schemas and missing-field questions."""

from __future__ import annotations

import pytest

from core.schemas.models import (
    AnchorBox,
    AssetItem,
    AssetManifest,
    CaptionItem,
    ProjectMeta,
    ProjectSpec,
    SceneSpec,
    Timeline,
    TimelineScene,
    VoiceProfile,
    validate_with_questions,
)


def test_scene_spec_validates_timing_authorities() -> None:
    audio_scene = SceneSpec(
        scene_id="S1",
        timing_authority="audio",
        engine="remotion",
        style_ref="match_cut_anchor@v1",
        spoken_text="Xin chào Transformer",
    )
    assert audio_scene.padding_ms == 150

    visual_scene = SceneSpec(
        scene_id="S2",
        timing_authority="visual",
        overflow_policy="speed_up",
        engine="manim",
        style_ref="manim_math_short@v1",
        duration_ms=4500,
    )
    assert visual_scene.duration_ms == 4500

    beat_scene = SceneSpec(
        scene_id="S3",
        timing_authority="beat",
        engine="remotion",
        style_ref="match_cut_anchor@v1",
        beat_markers_ms=[0, 1200, 2400],
    )
    assert len(beat_scene.beat_markers_ms) == 3


def test_scene_spec_rejects_invalid_variants() -> None:
    with pytest.raises(ValueError, match="spoken_text"):
        SceneSpec(
            scene_id="S1",
            timing_authority="audio",
            engine="remotion",
            style_ref="match_cut_anchor@v1",
        )

    with pytest.raises(ValueError, match="duration_ms"):
        SceneSpec(
            scene_id="S2",
            timing_authority="visual",
            engine="manim",
            style_ref="manim_math_short@v1",
        )

    with pytest.raises(ValueError, match="beat_markers_ms"):
        SceneSpec(
            scene_id="S3",
            timing_authority="beat",
            engine="remotion",
            style_ref="match_cut_anchor@v1",
            beat_markers_ms=[500],
        )

    with pytest.raises(ValueError, match="style_ref"):
        SceneSpec(
            scene_id="S4",
            timing_authority="visual",
            engine="remotion",
            style_ref="invalid-style-without-version",
            duration_ms=2000,
        )


def test_validate_with_questions_returns_explicit_prompts() -> None:
    raw = {
        "video_id": "ep_test",
        "scenes": [
            {
                "scene_id": "S1",
                "timing_authority": "audio",
                "engine": "remotion",
                "style_ref": "match_cut_anchor@v1",
            }
        ],
    }
    parsed, questions = validate_with_questions(ProjectSpec, raw)
    assert parsed is None
    assert len(questions) >= 1
    assert any("spoken_text" in q for q in questions)

    meta_parsed, meta_questions = validate_with_questions(ProjectMeta, {"video_id": "ep_test"})
    assert meta_parsed is None
    assert any("title" in q for q in meta_questions)
    assert any("status" in q for q in meta_questions)


def test_caption_asset_and_timeline_models() -> None:
    cap = CaptionItem(text=" DeepCrossAttention", startMs=100, endMs=400, timestampMs=250)
    assert cap.timestampMs == 250

    manifest = AssetManifest(
        video_id="ep_test",
        items=[
            AssetItem(
                asset_id="s1_a",
                scene_id="S1",
                candidate_label="S1:A",
                category="real_verified",
                status="approved",
                source_url="https://example.com/a.jpg",
                license_type="cc0",
                width=1920,
                height=1080,
                anchor=AnchorBox(x=0.5, y=0.5, scale=1.0),
                original_relpath="media/assets/originals/ep_test/s1_a.jpg",
                proxy_relpath="media/assets/proxies/ep_test/s1_a.jpg",
            )
        ],
    )
    assert manifest.items[0].status == "approved"

    tl = Timeline(
        video_id="ep_test",
        fps=30,
        tier="DRAFT",
        total_frames=90,
        scenes=[
            TimelineScene(
                scene_id="S1",
                start_frame=0,
                duration_in_frames=90,
                engine="remotion",
                style_ref="match_cut_anchor@v1",
                captions=[cap],
            )
        ],
    )
    assert tl.total_frames == 90


def test_voice_profile_defaults_and_bounds() -> None:
    vp = VoiceProfile(
        blend_voice_id="Thiền Tâm Đức",
        blend_alpha=0.35,
        pitch_semitones=-0.4,
        fx_preset="veritasium_drama",
    )
    assert vp.denoise_output_mix == 0.5
    with pytest.raises(ValueError):
        VoiceProfile(blend_alpha=1.5)
    with pytest.raises(ValueError):
        VoiceProfile(fx_preset="unknown_fx")  # type: ignore[arg-type]
