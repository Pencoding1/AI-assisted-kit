"""Deterministic spec -> timeline compiler for the 9:16 Remotion renderer."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from dotenv import load_dotenv

from core.manim.cache_runner import get_cached_clip
from core.providers.audio.music_sfx_catalog import MusicSfxCatalog
from core.providers.tts.base import (
    compute_tts_cache_key,
    get_media_store_root,
    get_wav_duration_ms,
    to_media_relpath,
)
from core.schemas.models import (
    AssetItem,
    AssetManifest,
    CaptionItem,
    ProjectSpec,
    SceneSpec,
    Timeline,
    TimelineAsset,
    TimelineBgm,
    TimelineScene,
    TimelineSfx,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

MAX_AUTO_SPEED_UP = 1.12
PROBE_MODELS: tuple[tuple[str, str], ...] = (
    ("vieneu-v3-turbo-enhanced", "profile"),
    ("mock-tts-v1", "none"),
)

_WORD_EDGE_PUNCT_RE = re.compile(r"^[^\w]+|[^\w]+$", flags=re.UNICODE)
_SAFE_SUFFIX_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class _SceneAudio:
    """Resolved on-disk audio plus the cache-key base used to derive speed variants."""

    wav_path: Path
    base_key: str
    duration_ms: int
    captions: list[CaptionItem]


def _normalize_word(value: str) -> str:
    return _WORD_EDGE_PUNCT_RE.sub("", value.strip().lower())


def _media_prefixed(relpath: str) -> str:
    clean = relpath.replace("\\", "/").lstrip("/")
    return clean if clean.startswith("media/") else f"media/{clean}"


def _resolve_under_media(relpath: str, media_root: Path) -> Path:
    clean = relpath.replace("\\", "/")
    if clean.startswith("media/"):
        return media_root / clean.removeprefix("media/")
    candidate = Path(relpath)
    return candidate if candidate.is_absolute() else media_root / candidate


def _load_spec(repo_root: Path, video_id: str) -> ProjectSpec:
    spec_path = repo_root / "projects" / video_id / "spec.yaml"
    if not spec_path.is_file():
        raise ValueError(f"Không tìm thấy spec.yaml cho project '{video_id}': {spec_path}")
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    return ProjectSpec.model_validate(raw)


def _load_manifest(
    repo_root: Path, video_id: str, tier: Literal["DRAFT", "FINAL"], spec: ProjectSpec
) -> AssetManifest:
    manifest_path = repo_root / "projects" / video_id / "assets_manifest.yaml"
    has_asset_refs = any(scene.asset_ids for scene in spec.scenes)
    if not manifest_path.is_file():
        if tier == "FINAL" or has_asset_refs:
            raise ValueError(
                f"Thiếu assets_manifest.yaml bắt buộc: {manifest_path} "
                f"(tier={tier}, có scene tham chiếu asset={has_asset_refs})."
            )
        return AssetManifest(video_id=video_id, items=[])
    raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    return AssetManifest.model_validate(raw)


def _load_captions(alignment_path: Path) -> list[CaptionItem]:
    if not alignment_path.is_file():
        return []
    raw = json.loads(alignment_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = raw.get("captions", [])
    return [CaptionItem.model_validate(item) for item in raw]


def _effective_rate(spec: ProjectSpec, scene: SceneSpec) -> float:
    if scene.rate != 1.0:
        return scene.rate
    return spec.default_rate


def _resolve_scene_audio(
    spec: ProjectSpec,
    scene: SceneSpec,
    repo_root: Path,
    media_root: Path,
    tts_model_id: str | None,
) -> _SceneAudio:
    """Resolve audio for a scene with spoken_text following the frozen probe order."""
    video_id = spec.video_id
    override_wav = repo_root / "projects" / video_id / "audio" / scene.scene_id / "audio.wav"
    checked: list[Path] = [override_wav]

    wav_path: Path | None = None
    base_key = f"{video_id}_{scene.scene_id}"

    if override_wav.is_file():
        wav_path = override_wav
    else:
        profile = scene.voice_profile or spec.default_voice_profile
        voice_id = scene.voice_id or spec.default_voice_id
        rate = _effective_rate(spec, scene)
        ref_audio = scene.ref_audio or spec.default_ref_audio
        profile_params = profile.model_dump(mode="json")

        if tts_model_id is not None:
            extra_params = None if tts_model_id == "mock-tts-v1" else profile_params
            probes = [(tts_model_id, extra_params)]
        else:
            probes = [
                (model_id, profile_params if source == "profile" else None)
                for model_id, source in PROBE_MODELS
            ]

        for model_id, extra_params in probes:
            cache_key = compute_tts_cache_key(
                text=scene.spoken_text or "",
                voice_id=voice_id,
                rate=rate,
                model_id=model_id,
                ref_audio=ref_audio,
                extra_params=extra_params,
            )
            candidate = media_root / "cache" / "tts" / cache_key / "audio.wav"
            checked.append(candidate)
            if candidate.is_file():
                wav_path = candidate
                base_key = cache_key
                break

    if wav_path is None:
        checked_lines = "\n".join(f"  - {path}" for path in checked)
        raise ValueError(
            f"Không tìm thấy audio.wav cho scene '{scene.scene_id}' "
            f"(tier TTS model: {tts_model_id or 'auto'}). Đã kiểm tra:\n{checked_lines}"
        )

    return _SceneAudio(
        wav_path=wav_path,
        base_key=base_key,
        duration_ms=get_wav_duration_ms(wav_path),
        captions=_load_captions(wav_path.parent / "alignment.json"),
    )


def _scale_captions(
    captions: list[CaptionItem], speed_ratio: float, target_ms: int
) -> list[CaptionItem]:
    """Compress word timings by 1/speed_ratio and clamp into the visual window."""
    inverse = 1.0 / speed_ratio
    scaled: list[CaptionItem] = []
    for caption in captions:
        start_ms = max(0, min(target_ms, int(round(caption.startMs * inverse))))
        end_ms = max(start_ms, min(target_ms, int(round(caption.endMs * inverse))))
        scaled.append(
            CaptionItem(
                text=caption.text,
                startMs=start_ms,
                endMs=end_ms,
                timestampMs=(start_ms + end_ms) // 2,
                confidence=caption.confidence,
            )
        )
    return scaled


def _speed_up_audio(
    audio: _SceneAudio, speed_ratio: float, target_ms: int, media_root: Path
) -> _SceneAudio:
    """Materialize an FFmpeg atempo variant and rescale captions to the target window."""
    speed_dir = media_root / "cache" / "tts" / f"{audio.base_key}_speed_{speed_ratio:.4f}"
    speed_path = speed_dir / "audio.wav"

    if not (speed_path.is_file() and speed_path.stat().st_size > 44):
        ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
        speed_dir.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(audio.wav_path),
                "-filter:a",
                f"atempo={speed_ratio:.4f}",
                "-ar",
                "48000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(speed_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0 or not speed_path.is_file():
            tail = (proc.stderr or proc.stdout or "").strip()[-1200:]
            raise RuntimeError(f"FFmpeg atempo thất bại cho {audio.wav_path}: {tail}")

    return _SceneAudio(
        wav_path=speed_path,
        base_key=audio.base_key,
        duration_ms=get_wav_duration_ms(speed_path),
        captions=_scale_captions(audio.captions, speed_ratio, target_ms),
    )


def _find_word_start_ms(captions: list[CaptionItem], word: str) -> int | None:
    return resolve_word_start_ms(captions, word)


def resolve_word_start_ms(
    captions: list[CaptionItem],
    word: str,
    min_ms: int = 0,
) -> int | None:
    """Return the first ``startMs`` (>= ``min_ms``) matching ``word``."""
    wanted = _normalize_word(word)
    if not wanted:
        return None
    for caption in captions:
        if caption.startMs >= min_ms and _normalize_word(caption.text) == wanted:
            return caption.startMs
    if min_ms > 0:
        for caption in captions:
            if _normalize_word(caption.text) == wanted:
                return caption.startMs
    return None


def resolve_asset_cue_frames(
    scene: SceneSpec,
    captions: list[CaptionItem],
    fps: int,
    duration_in_frames: int,
) -> list[dict[str, Any]] | None:
    """Map ``scene.params['visual_beats']`` word cues to Remotion frame indices."""
    raw_beats = scene.params.get("visual_beats")
    if not isinstance(raw_beats, list) or not raw_beats:
        return None

    cues: list[dict[str, Any]] = []
    last_ms = 0
    total_beats = len(raw_beats)
    for idx, beat in enumerate(raw_beats):
        if isinstance(beat, dict):
            asset_id = str(beat.get("asset_id") or "")
            at_word = str(beat.get("at_word") or "").strip()
            offset_ms = int(beat.get("offset_ms") or 0)
        else:
            asset_id = scene.asset_ids[idx] if idx < len(scene.asset_ids) else ""
            at_word = str(beat).strip()
            offset_ms = 0

        if not asset_id:
            continue

        matched_ms = (
            resolve_word_start_ms(captions, at_word, min_ms=last_ms)
            if at_word
            else None
        )
        if matched_ms is not None:
            start_frame = round((matched_ms + offset_ms) * fps / 1000)
            last_ms = max(last_ms, matched_ms + 1)
        else:
            start_frame = round(idx * duration_in_frames / max(1, total_beats))

        start_frame = max(0, min(max(0, duration_in_frames - 1), start_frame))
        cues.append({"asset_id": asset_id, "start_frame": start_frame})

    if not cues:
        return None
    cues.sort(key=lambda item: int(item["start_frame"]))
    return cues


def resolve_manim_cue_times(
    params: dict[str, Any],
    captions: list[CaptionItem],
) -> dict[str, float] | None:
    """Resolve ``params['manim_cue_words']`` into ``{cue_key: seconds}``."""
    raw_cues = params.get("manim_cue_words")
    if not isinstance(raw_cues, dict) or not raw_cues:
        return None

    cue_times: dict[str, float] = {}
    for key, word in raw_cues.items():
        matched_ms = resolve_word_start_ms(captions, str(word).strip())
        if matched_ms is not None:
            cue_times[str(key)] = round(matched_ms / 1000.0, 3)
    return cue_times or None


def load_alignment_captions(alignment_path: Path) -> list[CaptionItem]:
    """Public wrapper around ``_load_captions`` for pipeline pre-pass."""
    return _load_captions(alignment_path)


def _resolve_assets(
    scene: SceneSpec,
    items_by_id: dict[str, AssetItem],
    tier: Literal["DRAFT", "FINAL"],
    media_root: Path,
) -> list[TimelineAsset]:
    resolved: list[TimelineAsset] = []
    for asset_id in scene.asset_ids:
        item = items_by_id.get(asset_id)
        if item is None:
            raise ValueError(
                f"Asset '{asset_id}' (scene '{scene.scene_id}') không có trong "
                "assets_manifest.yaml."
            )

        if tier == "DRAFT":
            if item.status not in ("pending_review", "approved"):
                raise ValueError(
                    f"Asset '{asset_id}' có status '{item.status}', DRAFT chỉ chấp nhận "
                    "pending_review hoặc approved."
                )
            src = item.proxy_relpath
        else:
            if item.status != "approved":
                raise ValueError(
                    f"FINAL gate: asset '{asset_id}' có status '{item.status}', "
                    "bắt buộc 'approved'."
                )
            if not item.license_type:
                raise ValueError(f"FINAL gate: asset '{asset_id}' thiếu license_type.")
            if not item.source_url:
                raise ValueError(f"FINAL gate: asset '{asset_id}' thiếu source_url.")
            if item.width < 1080:
                raise ValueError(
                    f"FINAL gate: asset '{asset_id}' width {item.width} < 1080 (cần >= 1080px)."
                )
            if not _resolve_under_media(item.original_relpath, media_root).is_file():
                raise ValueError(
                    f"FINAL gate: asset '{asset_id}' thiếu tệp gốc "
                    f"'{item.original_relpath}' trong media store."
                )
            src = item.original_relpath

        resolved.append(
            TimelineAsset(
                asset_id=item.asset_id,
                src=_media_prefixed(src),
                width=item.width,
                height=item.height,
                anchor=item.anchor,
            )
        )
    return resolved


def _resolve_bgm(spec: ProjectSpec, catalog: MusicSfxCatalog) -> TimelineBgm | None:
    if not spec.bgm_track_id:
        return None
    for track in catalog.load_index().music_nocopyright:
        if track.track_id == spec.bgm_track_id:
            return TimelineBgm(src=_media_prefixed(track.relpath))
    raise ValueError(
        f"bgm_track_id '{spec.bgm_track_id}' không có trong audio/index.yaml "
        "(music_nocopyright)."
    )


def _build_sfx(
    scene: SceneSpec,
    captions: list[CaptionItem],
    fps: int,
    duration_in_frames: int,
    catalog: MusicSfxCatalog,
) -> list[TimelineSfx]:
    sfx: list[TimelineSfx] = []
    for cue in scene.sfx_cues:
        matches = catalog.search_sfx([cue.tag])
        if not matches:
            raise ValueError(
                f"SFX cue '{cue.cue_id}' tag '{cue.tag}' không có trong audio/index.yaml."
            )
        chosen = matches[0]
        base_ms = 0
        if cue.at_word:
            matched_ms = _find_word_start_ms(captions, cue.at_word)
            if matched_ms is not None:
                base_ms = matched_ms
        start_frame = round((base_ms + cue.offset_ms) * fps / 1000)
        start_frame = max(0, min(duration_in_frames - 1, start_frame))
        sfx.append(
            TimelineSfx(
                cue_id=cue.cue_id,
                src=_media_prefixed(chosen.relpath),
                start_frame=start_frame,
                volume=cue.volume,
            )
        )
    return sfx


def _compile_scene(
    spec: ProjectSpec,
    scene: SceneSpec,
    tier: Literal["DRAFT", "FINAL"],
    pace: float,
    repo_root: Path,
    media_root: Path,
    items_by_id: dict[str, AssetItem],
    catalog: MusicSfxCatalog,
    resolve_manim: bool,
    tts_model_id: str | None,
) -> TimelineScene:
    fps = spec.fps
    has_speech = bool(scene.spoken_text and scene.spoken_text.strip())
    audio = (
        _resolve_scene_audio(spec, scene, repo_root, media_root, tts_model_id)
        if has_speech
        else None
    )
    captions = list(audio.captions) if audio else []
    cue_frames: dict[str, int] = {}

    if scene.timing_authority == "audio":
        assert audio is not None
        total_ms = audio.duration_ms + round(scene.padding_ms * pace)
        duration_in_frames = max(1, math.ceil(total_ms * fps / 1000))
    else:
        if scene.timing_authority == "visual":
            assert scene.duration_ms is not None
            target_ms = max(1, round(scene.duration_ms * pace))
        else:
            first_marker = scene.beat_markers_ms[0]
            last_marker = scene.beat_markers_ms[-1]
            target_ms = max(1, round((last_marker - first_marker) * pace))
            for index, marker in enumerate(scene.beat_markers_ms):
                cue_frames[f"beat_{index}"] = round(
                    (marker - first_marker) * pace * fps / 1000
                )

        if audio is not None and audio.duration_ms > target_ms:
            ratio = audio.duration_ms / target_ms
            overflow_ms = audio.duration_ms - target_ms
            if scene.overflow_policy == "fail" or ratio > MAX_AUTO_SPEED_UP:
                raise ValueError(
                    f"Scene '{scene.scene_id}' overflow {overflow_ms}ms "
                    f"(ratio {ratio:.4f} > {MAX_AUTO_SPEED_UP}) với "
                    f"overflow_policy='{scene.overflow_policy}'. "
                    f"audio={audio.duration_ms}ms, target={target_ms}ms. "
                    f"overflow_ms={overflow_ms}"
                )
            audio = _speed_up_audio(audio, ratio, target_ms, media_root)
            captions = list(audio.captions)

        duration_in_frames = max(1, math.ceil(target_ms * fps / 1000))

    for anchor_word in scene.anchor_words:
        matched_ms = _find_word_start_ms(captions, anchor_word)
        if matched_ms is not None:
            cue_frames[anchor_word] = round(matched_ms * fps / 1000)

    sfx = _build_sfx(scene, captions, fps, duration_in_frames, catalog)

    assets = _resolve_assets(scene, items_by_id, tier, media_root)

    resolved_params = dict(scene.params)
    if captions:
        asset_cue_frames = resolve_asset_cue_frames(
            scene, captions, fps, duration_in_frames
        )
        if asset_cue_frames is not None:
            resolved_params["asset_cue_frames"] = asset_cue_frames
        cue_times_sec = resolve_manim_cue_times(resolved_params, captions)
        if cue_times_sec is not None:
            resolved_params["cue_times_sec"] = cue_times_sec

    manim_clip_src: str | None = None
    if scene.engine == "manim" and resolve_manim:
        meta = get_cached_clip(
            style_ref=scene.style_ref,
            params=resolved_params,
            tier=tier,
            fps=fps,
            transparent=scene.transparent,
            repo_root=repo_root,
            media_root=media_root,
        )
        if meta is not None:
            manim_clip_src = meta.clip_relpath
        elif tier == "FINAL":
            raise ValueError(
                f"FINAL gate: Manim cache miss cho scene '{scene.scene_id}' "
                f"({scene.style_ref}, fps={fps}, transparent={scene.transparent})."
            )

    return TimelineScene(
        scene_id=scene.scene_id,
        start_frame=0,
        duration_in_frames=duration_in_frames,
        engine=scene.engine,
        style_ref=scene.style_ref,
        transparent=scene.transparent,
        audio_src=to_media_relpath(audio.wav_path, media_root) if audio else None,
        captions=captions,
        cue_frames=cue_frames,
        assets=assets,
        manim_clip_src=manim_clip_src,
        sfx=sfx,
        params=resolved_params,
    )


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp_path.replace(path)


def compile_timeline(
    video_id: str,
    tier: Literal["DRAFT", "FINAL"],
    pace: float = 1.0,
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
    variant_suffix: str | None = None,
    tts_model_id: str | None = None,
    resolve_manim: bool = True,
) -> Timeline:
    """Compile ``projects/<video_id>/spec.yaml`` into a validated :class:`Timeline`."""
    if pace <= 0:
        raise ValueError(f"pace phải > 0, nhận được {pace}.")
    if tier not in ("DRAFT", "FINAL"):
        raise ValueError(f"tier phải là 'DRAFT' hoặc 'FINAL', nhận được '{tier}'.")
    if variant_suffix and not _SAFE_SUFFIX_RE.match(variant_suffix):
        raise ValueError(
            f"variant_suffix '{variant_suffix}' không hợp lệ "
            "(chỉ [A-Za-z0-9_.-], không chứa dấu phân cách đường dẫn)."
        )

    load_dotenv(repo_root / ".env")
    resolved_media = media_root or get_media_store_root()

    spec = _load_spec(repo_root, video_id)
    manifest = _load_manifest(repo_root, video_id, tier, spec)
    items_by_id = {item.asset_id: item for item in manifest.items}
    catalog = MusicSfxCatalog(resolved_media)

    bgm = _resolve_bgm(spec, catalog)

    compiled_scenes: list[TimelineScene] = []
    start_frame = 0
    for scene in spec.scenes:
        compiled = _compile_scene(
            spec=spec,
            scene=scene,
            tier=tier,
            pace=pace,
            repo_root=repo_root,
            media_root=resolved_media,
            items_by_id=items_by_id,
            catalog=catalog,
            resolve_manim=resolve_manim,
            tts_model_id=tts_model_id,
        )
        compiled = compiled.model_copy(update={"start_frame": start_frame})
        compiled_scenes.append(compiled)
        start_frame += compiled.duration_in_frames

    timeline = Timeline(
        video_id=video_id,
        fps=spec.fps,
        tier=tier,
        total_frames=start_frame,
        bgm=bgm,
        scenes=compiled_scenes,
    )

    suffix = f"_{variant_suffix}" if variant_suffix else ""
    project_path = repo_root / "projects" / video_id / "timeline.json"
    media_path = resolved_media / "timelines" / f"{video_id}{suffix}.json"
    payload = timeline.model_dump(mode="json")
    _atomic_write_json(project_path, payload)
    _atomic_write_json(media_path, payload)
    return timeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile spec.yaml into timeline.json.")
    parser.add_argument("--video", required=True, help="video_id, e.g. ep001_deep_cross_attention")
    parser.add_argument("--tier", required=True, help="draft|final (case-insensitive)")
    parser.add_argument("--pace", type=float, default=1.0)
    parser.add_argument("--variant-suffix", default=None)
    parser.add_argument("--tts-model-id", default=None)
    args = parser.parse_args()

    tier = args.tier.strip().upper()
    if tier not in ("DRAFT", "FINAL"):
        parser.error(f"--tier phải là draft|final, nhận được '{args.tier}'")

    try:
        timeline = compile_timeline(
            video_id=args.video,
            tier=tier,
            pace=args.pace,
            variant_suffix=args.variant_suffix,
            tts_model_id=args.tts_model_id,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(
        f"[OK] {timeline.video_id} tier={timeline.tier} "
        f"scenes={len(timeline.scenes)} total_frames={timeline.total_frames}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
