"""Canonical Pydantic v2 schemas for the Agent-First 9:16 Video Pipeline."""

from __future__ import annotations

import re
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

STYLE_REF_PATTERN = re.compile(r"^[a-z0-9_]+@v\d+$")

TModel = TypeVar("TModel", bound=BaseModel)


class CaptionItem(BaseModel):
    """Word-level caption item compatible with @remotion/captions Caption type."""

    model_config = ConfigDict(extra="forbid")

    text: str
    startMs: int = Field(ge=0)
    endMs: int = Field(ge=0)
    timestampMs: int | None = Field(default=None, ge=0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_range(self) -> CaptionItem:
        if self.endMs < self.startMs:
            raise ValueError(f"endMs ({self.endMs}) must be >= startMs ({self.startMs})")
        return self


class SfxCue(BaseModel):
    """Sound-effect trigger attached to a scene or anchor word."""

    model_config = ConfigDict(extra="forbid")

    cue_id: str = Field(min_length=1)
    tag: str = Field(min_length=1)
    at_word: str | None = None
    offset_ms: int = 0
    volume: float = Field(default=0.8, ge=0.0, le=2.0)


class VoiceProfile(BaseModel):
    """Fine-grained VieNeu synthesis, timbre blending, pause & mastering controls."""

    model_config = ConfigDict(extra="forbid")

    temperature: float = Field(default=0.65, gt=0.05, le=1.5)
    top_k: int = Field(default=20, ge=1, le=100)
    top_p: float = Field(default=0.92, gt=0.1, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=1.0, le=2.0)
    max_chars: int = Field(default=140, ge=40, le=256)
    pause_scale: float = Field(default=1.0, ge=0.3, le=2.5)
    seed: int | None = None
    use_ref_codes: bool = True
    blend_voice_id: str | None = None
    blend_alpha: float = Field(default=0.0, ge=0.0, le=1.0)
    prosody_voice_id: str | None = None
    denoise_output_mix: float = Field(default=0.5, ge=0.0, le=1.0)
    pitch_semitones: float = Field(default=0.0, ge=-4.0, le=4.0)
    fx_preset: Literal["none", "clean", "veritasium_drama", "warm_deep"] = "clean"


class SceneSpec(BaseModel):
    """Single scene specification inside spec.yaml."""

    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(min_length=1)
    timing_authority: Literal["audio", "visual", "beat"]
    overflow_policy: Literal["fail", "speed_up"] = "fail"
    engine: Literal["remotion", "manim"]
    style_ref: str
    voice_id: str | None = None
    rate: float = Field(default=1.0, gt=0.2, le=2.5)
    ref_audio: str | None = None
    voice_profile: VoiceProfile | None = None
    transparent: bool = False
    spoken_text: str | None = None
    display_text: str | None = None
    padding_ms: int = Field(default=150, ge=0)
    duration_ms: int | None = None
    beat_markers_ms: list[int] = Field(default_factory=list)
    anchor_words: list[str] = Field(default_factory=list)
    asset_ids: list[str] = Field(default_factory=list)
    sfx_cues: list[SfxCue] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_scene(self) -> SceneSpec:
        if not STYLE_REF_PATTERN.match(self.style_ref):
            raise ValueError(
                f"style_ref '{self.style_ref}' phải có dạng '<style_id>@v<N>' "
                "(ví dụ: 'match_cut_anchor@v1')."
            )
        if self.timing_authority == "audio" and not (self.spoken_text and self.spoken_text.strip()):
            raise ValueError("spoken_text là bắt buộc khi timing_authority='audio'.")
        if self.timing_authority == "visual" and (
            self.duration_ms is None or self.duration_ms <= 0
        ):
            raise ValueError("duration_ms (> 0) là bắt buộc khi timing_authority='visual'.")
        if self.timing_authority == "beat":
            if len(self.beat_markers_ms) < 2:
                raise ValueError(
                    "beat_markers_ms cần ít nhất 2 mốc thời gian khi timing_authority='beat'."
                )
            if self.beat_markers_ms != sorted(self.beat_markers_ms):
                raise ValueError("beat_markers_ms phải được sắp xếp tăng dần.")
        return self


class ProjectSpec(BaseModel):
    """Project storyboard & timing specification (spec.yaml)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    video_id: str = Field(min_length=1)
    fps: Literal[30, 60] = 30
    default_voice_id: str = "Hải Đăng"
    default_rate: float = Field(default=1.0, gt=0.2, le=2.5)
    default_ref_audio: str | None = None
    default_voice_profile: VoiceProfile = Field(default_factory=VoiceProfile)
    bgm_track_id: str | None = None
    scenes: list[SceneSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_unique_scenes(self) -> ProjectSpec:
        ids = [s.scene_id for s in self.scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("Danh sách scene_id trong scenes không được trùng nhau.")
        return self


class ProjectMeta(BaseModel):
    """Project metadata & registry summary (meta.yaml)."""

    model_config = ConfigDict(extra="forbid")

    video_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: Literal["idea", "draft", "final"]
    content_tags: list[str] = Field(default_factory=list)
    style_tags: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    references: list[str] = Field(default_factory=list)


class ProjectState(BaseModel):
    """Machine-generated session state for resuming work across chats (state.yaml)."""

    model_config = ConfigDict(extra="forbid")

    video_id: str = Field(min_length=1)
    current_stage: Literal[
        "ideation",
        "spec_locked",
        "assets_review",
        "draft_preview",
        "final_rendered",
    ]
    approved_scenes: list[str] = Field(default_factory=list)
    last_draft_paths: list[str] = Field(default_factory=list)
    updated_at: str = Field(min_length=1)


class AnchorBox(BaseModel):
    """Normalized subject anchor coordinates (0..1) and scale for match-cut."""

    model_config = ConfigDict(extra="forbid")

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    scale: float = Field(default=1.0, ge=0.2, le=3.0)


class AssetItem(BaseModel):
    """Single image/visual asset entry inside assets_manifest.yaml."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    candidate_label: str | None = None
    category: Literal["real_verified", "ai_generated", "placeholder"]
    status: Literal["pending_review", "approved", "rejected", "ai_fallback"]
    source_url: str = Field(min_length=1)
    license_type: Literal[
        "cc0",
        "cc_by",
        "pexels",
        "unsplash",
        "wikimedia",
        "owned",
        "ai_generated",
    ]
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    anchor: AnchorBox | None = None
    original_relpath: str = Field(min_length=1)
    proxy_relpath: str = Field(min_length=1)


class AssetManifest(BaseModel):
    """Per-project asset manifest (assets_manifest.yaml)."""

    model_config = ConfigDict(extra="forbid")

    video_id: str = Field(min_length=1)
    items: list[AssetItem] = Field(default_factory=list)


class TimelineBgm(BaseModel):
    """Background music configuration compiled into timeline.json."""

    model_config = ConfigDict(extra="forbid")

    src: str = Field(min_length=1)
    normal_volume: float = Field(default=0.25, ge=0.0, le=1.0)
    ducked_volume: float = Field(default=0.08, ge=0.0, le=1.0)
    attack_frames: int = Field(default=6, ge=0)
    release_frames: int = Field(default=12, ge=0)


class TimelineAsset(BaseModel):
    """Resolved visual asset entry for Remotion rendering."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(min_length=1)
    src: str = Field(min_length=1)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    anchor: AnchorBox | None = None


class TimelineSfx(BaseModel):
    """Resolved frame-accurate SFX event in timeline.json."""

    model_config = ConfigDict(extra="forbid")

    cue_id: str = Field(min_length=1)
    src: str = Field(min_length=1)
    start_frame: int = Field(ge=0)
    volume: float = Field(default=0.8, ge=0.0, le=2.0)


class TimelineScene(BaseModel):
    """Compiled scene entry read by Remotion MasterVideo.tsx."""

    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(min_length=1)
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)
    engine: Literal["remotion", "manim"]
    style_ref: str
    transparent: bool = False
    audio_src: str | None = None
    captions: list[CaptionItem] = Field(default_factory=list)
    cue_frames: dict[str, int] = Field(default_factory=dict)
    assets: list[TimelineAsset] = Field(default_factory=list)
    manim_clip_src: str | None = None
    sfx: list[TimelineSfx] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)


class Timeline(BaseModel):
    """Compiled master timeline JSON consumed by Remotion."""

    model_config = ConfigDict(extra="forbid")

    video_id: str = Field(min_length=1)
    fps: Literal[30, 60]
    tier: Literal["DRAFT", "FINAL"]
    total_frames: int = Field(gt=0)
    bgm: TimelineBgm | None = None
    scenes: list[TimelineScene] = Field(min_length=1)


class AudioTrackItem(BaseModel):
    """No-copyright BGM catalog entry in $MEDIA_STORE_ROOT/audio/index.yaml."""

    model_config = ConfigDict(extra="forbid")

    track_id: str = Field(min_length=1)
    relpath: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    license_type: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    bpm: float | None = Field(default=None, gt=0)
    beat_markers_ms: list[int] = Field(default_factory=list)


class SfxTrackItem(BaseModel):
    """SFX catalog entry in $MEDIA_STORE_ROOT/audio/index.yaml."""

    model_config = ConfigDict(extra="forbid")

    sfx_id: str = Field(min_length=1)
    relpath: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    license_type: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    duration_ms: int | None = Field(default=None, ge=0)


class AudioIndex(BaseModel):
    """Schema for $MEDIA_STORE_ROOT/audio/index.yaml."""

    model_config = ConfigDict(extra="forbid")

    music_nocopyright: list[AudioTrackItem] = Field(default_factory=list)
    sfx: list[SfxTrackItem] = Field(default_factory=list)


class ShotBoundary(BaseModel):
    """Detected shot cut timestamp from extract_ref_cues.py."""

    model_config = ConfigDict(extra="forbid")

    frame: int = Field(ge=0)
    timestamp_ms: int = Field(ge=0)
    score: float = Field(ge=0.0, le=1.0)


class TrackedRoiFrame(BaseModel):
    """Normalized CSRT-tracked ROI sample."""

    model_config = ConfigDict(extra="forbid")

    frame: int = Field(ge=0)
    timestamp_ms: int = Field(ge=0)
    anchor: AnchorBox
    ok: bool = True


class RefCues(BaseModel):
    """Reference video cues output (ref_cues.json)."""

    model_config = ConfigDict(extra="forbid")

    video_relpath: str = Field(min_length=1)
    fps: float = Field(gt=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    shots: list[ShotBoundary] = Field(default_factory=list)
    tracked_roi: list[TrackedRoiFrame] = Field(default_factory=list)


class ManimMeta(BaseModel):
    """Cache metadata written alongside Manim rendered clips (meta.json)."""

    model_config = ConfigDict(extra="forbid")

    cache_key: str = Field(min_length=1)
    style_ref: str
    tier: Literal["DRAFT", "FINAL"]
    fps: Literal[30, 60]
    transparent: bool = False
    clip_relpath: str = Field(min_length=1)
    duration_ms: int = Field(gt=0)
    created_at: str = Field(min_length=1)


class SkillMeta(BaseModel):
    """Pinned or draft style skill metadata (skills/<style_id>/v<N>/meta.yaml)."""

    model_config = ConfigDict(extra="forbid")

    style_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    engine: Literal["remotion", "manim"]
    status: Literal["draft", "pinned", "deprecated"]
    title: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    params_schema_path: str | None = None


class RegistryEntry(BaseModel):
    """Single row inside registry/content_index.yaml or registry/skills_index.yaml."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    path: str = Field(min_length=1)


class RegistryIndex(BaseModel):
    """Flat registry index generated by sync_registry.py."""

    model_config = ConfigDict(extra="forbid")

    updated_at: str = Field(min_length=1)
    entries: list[RegistryEntry] = Field(default_factory=list)


def validate_with_questions(
    model_cls: type[TModel],
    raw_data: dict[str, Any],
) -> tuple[TModel | None, list[str]]:
    """Validate raw input against a Pydantic model and return explicit questions on gaps.

    Instead of silently guessing missing fields, callers receive a list of concrete
    Vietnamese questions to ask the user.
    """
    try:
        return model_cls.model_validate(raw_data), []
    except ValidationError as exc:
        questions: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ())) or "<root>"
            err_type = err.get("type", "")
            msg = err.get("msg", "Dữ liệu không hợp lệ")
            if err_type == "missing":
                questions.append(f"Thiếu trường bắt buộc `{loc}` — bạn muốn đặt giá trị là gì?")
            else:
                questions.append(f"Trường `{loc}` chưa hợp lệ ({msg}) — vui lòng xác nhận lại.")
        return None, questions
