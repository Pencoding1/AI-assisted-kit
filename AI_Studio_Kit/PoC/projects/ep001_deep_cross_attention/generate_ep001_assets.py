"""Procedural editorial plates, BGM/SFX and spec wiring for ep001 DeepCrossAttention."""

from __future__ import annotations

import argparse
import math
import tempfile
import wave
from pathlib import Path

import numpy as np
import yaml
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

from core.providers.image.real_image_manager import RealImageManager
from core.providers.tts.base import get_media_store_root, get_wav_duration_ms
from core.schemas.models import (
    AnchorBox,
    AudioIndex,
    AudioTrackItem,
    ProjectSpec,
    SfxTrackItem,
)

VIDEO_ID = "ep001_deep_cross_attention"
REPO_ROOT = Path(__file__).resolve().parents[2]
FONT_RELPATH = Path("core/manim/fonts/BeVietnamPro-Bold.ttf")

PLATE_WIDTH = 1080
PLATE_HEIGHT = 1920
SUPERSAMPLE = 2
BACKDROP = (10, 14, 23)
TEXT = (248, 250, 252)
MUTED = (100, 116, 139)
DIM = (51, 65, 85)

SCENE_ACCENTS = {
    "S1": (255, 107, 107),
    "S3": (78, 205, 196),
    "S5": (255, 209, 102),
}
SCENE_LABELS = {
    "S1": "THE HOOK",
    "S3": "THE MECHANISM",
    "S5": "THE RESULT",
}
SCENE_PLATE_LETTERS: dict[str, tuple[str, ...]] = {
    "S1": ("A", "B", "C", "D"),
    "S3": ("A", "B", "C"),
    "S5": ("A", "B", "C"),
}
VISUAL_BEATS: dict[str, list[dict[str, object]]] = {
    "S1": [
        {"asset_id": "s1_a", "at_word": "Bạn"},
        {"asset_id": "s1_b", "at_word": "Và"},
        {"asset_id": "s1_c", "at_word": "Sai"},
        {"asset_id": "s1_d", "at_word": "Tại"},
    ],
    "S3": [
        {"asset_id": "s3_a", "at_word": "DeepCrossAttention"},
        {"asset_id": "s3_b", "at_word": "thay"},
        {"asset_id": "s3_c", "at_word": "mỗi"},
    ],
    "S5": [
        {"asset_id": "s5_a", "at_word": "Kết"},
        {"asset_id": "s5_b", "at_word": "Đôi"},
        {"asset_id": "s5_c", "at_word": "mà"},
    ],
}
MANIM_CUE_WORDS: dict[str, dict[str, str]] = {
    "S2": {
        "formula": "x_{t+1}",
        "highway": "đường",
        "dilute": "pha",
    },
    "S4": {
        "qkv": "Query-Key-Value",
        "layer2": "2",
        "layer24": "24",
        "params": "không",
    },
}

SAMPLE_RATE = 48000
BGM_DURATION_S = 65.0
BGM_TRACK_ID = "bgm_veritasium_pulse"
BGM_RELPATH = "audio/music_nocopyright/bgm_veritasium_pulse.wav"
SFX_RELPATHS = {
    "whoosh": "audio/sfx/whoosh.wav",
    "impact": "audio/sfx/impact.wav",
    "pop": "audio/sfx/pop.wav",
    "data_tick": "audio/sfx/data_tick.wav",
}
SFX_IDS = {
    "whoosh": "sfx_whoosh",
    "impact": "sfx_impact",
    "pop": "sfx_pop",
    "data_tick": "sfx_data_tick",
}


def _scaled(value: float) -> int:
    return max(1, int(round(value * SUPERSAMPLE)))


def _resolve_font_path(repo_root: Path) -> Path | None:
    for candidate in (repo_root / FONT_RELPATH, REPO_ROOT / FONT_RELPATH):
        if candidate.is_file():
            return candidate
    return None


def _load_font(font_path: Path | None, size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if font_path is not None:
        return ImageFont.truetype(str(font_path), _scaled(size))
    return ImageFont.load_default()


def _background(width: int, height: int, accent: tuple[int, int, int]) -> Image.Image:
    grid_w, grid_h = 108, 192
    yy, xx = np.mgrid[0:grid_h, 0:grid_w]
    cx, cy = grid_w * 0.5, grid_h * 0.42
    radius = np.sqrt(((xx - cx) / (grid_w * 0.72)) ** 2 + ((yy - cy) / (grid_h * 0.58)) ** 2)
    glow = np.clip(1.0 - radius, 0.0, 1.0) ** 1.7
    base = np.array(BACKDROP, dtype=np.float32)[None, None, :]
    accent_arr = np.array(accent, dtype=np.float32)[None, None, :]
    data = np.clip(base + glow[..., None] * accent_arr * 0.30, 0, 255).astype(np.uint8)
    return Image.fromarray(data, "RGB").resize((width, height), Image.Resampling.BICUBIC)


def _draw_grid(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    gap = _scaled(90)
    for x in range(0, width, gap):
        draw.line([(x, 0), (x, height)], fill=(16, 22, 34), width=_scaled(1))
    for y in range(0, height, gap):
        draw.line([(0, y), (width, y)], fill=(16, 22, 34), width=_scaled(1))


def _draw_chrome(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    accent: tuple[int, int, int],
    font_path: Path | None,
    scene_id: str,
    index: int,
) -> None:
    kicker = _load_font(font_path, 26)
    footer = _load_font(font_path, 24)
    draw.rectangle(
        [_scaled(2), _scaled(2), width - _scaled(2), height - _scaled(2)],
        outline=(30, 38, 55),
        width=_scaled(2),
    )
    draw.text(
        (_scaled(72), _scaled(86)),
        "EP001 · DEEP CROSS ATTENTION",
        font=kicker,
        fill=TEXT,
        anchor="la",
    )
    draw.line(
        [(_scaled(72), _scaled(136)), (_scaled(360), _scaled(136))],
        fill=accent,
        width=_scaled(5),
    )
    draw.text(
        (_scaled(72), height - _scaled(92)),
        f"{index + 1:02d} / 04",
        font=footer,
        fill=MUTED,
        anchor="la",
    )
    draw.text(
        (width - _scaled(72), height - _scaled(92)),
        f"{scene_id} · {SCENE_LABELS[scene_id]}",
        font=footer,
        fill=accent,
        anchor="ra",
    )


def _arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[float, float],
    end: tuple[float, float],
    color: tuple[int, int, int],
    width: int,
) -> None:
    draw.line([start, end], fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head = width * 5
    left = (
        end[0] - head * math.cos(angle - 0.42),
        end[1] - head * math.sin(angle - 0.42),
    )
    right = (
        end[0] - head * math.cos(angle + 0.42),
        end[1] - head * math.sin(angle + 0.42),
    )
    draw.polygon([end, left, right], fill=color)


def _label(
    draw: ImageDraw.ImageDraw,
    center: tuple[int, int],
    content: str,
    size: float,
    color: tuple[int, int, int],
    font_path: Path | None,
    anchor: str = "mm",
) -> None:
    draw.text(center, content, font=_load_font(font_path, size), fill=color, anchor=anchor)


def _draw_s1(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    accent: tuple[int, int, int],
    font_path: Path | None,
    index: int,
) -> None:
    cx, cy = width // 2, int(height * 0.42)
    if index == 0:
        bar_h = _scaled(52)
        bar_w = _scaled(520)
        for row in range(9):
            fade = 1.0 - row / 12.0
            color = tuple(int(channel * fade) for channel in accent)
            y = cy + _scaled(230) - row * (bar_h + _scaled(26))
            draw.rounded_rectangle(
                [cx - bar_w // 2, y, cx + bar_w // 2, y + bar_h],
                radius=_scaled(12),
                fill=(16, 22, 36),
                outline=color,
                width=_scaled(3),
            )
        _label(draw, (cx, cy - _scaled(390)), "60 TẦNG", 112, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(360)), "TÍN HIỆU LOÃNG DẦN", 42, accent, font_path)
    elif index == 1:
        points: list[tuple[float, float]] = []
        for step in range(160):
            x = width * 0.14 + (width * 0.72) * step / 159.0
            decay = math.exp(-3.4 * step / 159.0)
            y = cy + math.sin(step * 0.62) * _scaled(180) * decay
            points.append((x, y))
        draw.line(points, fill=accent, width=_scaled(7), joint="curve")
        draw.line(
            [(width * 0.14, cy), (width * 0.86, cy)],
            fill=DIM,
            width=_scaled(2),
        )
        _label(draw, (cx, cy - _scaled(330)), "PHA LOÃNG", 96, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(320)), "SIGNAL × 1/60", 38, MUTED, font_path)
    elif index == 2:
        draw.line(
            [(width * 0.18, cy), (width * 0.82, cy)],
            fill=accent,
            width=_scaled(14),
        )
        draw.line(
            [(cx - _scaled(130), cy - _scaled(130)), (cx + _scaled(130), cy + _scaled(130))],
            fill=(247, 248, 252),
            width=_scaled(18),
        )
        draw.line(
            [(cx - _scaled(130), cy + _scaled(130)), (cx + _scaled(130), cy - _scaled(130))],
            fill=(247, 248, 252),
            width=_scaled(18),
        )
        _label(draw, (cx, cy - _scaled(290)), "RESIDUAL 1:1", 76, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(300)), "TẮC NGHẼN", 50, accent, font_path)
    else:
        _label(draw, (cx, cy), "?", 420, accent, font_path)
        _label(draw, (cx, cy + _scaled(330)), "TẠI SAO?", 72, TEXT, font_path)


def _draw_s3(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    accent: tuple[int, int, int],
    font_path: Path | None,
    index: int,
) -> None:
    cx, cy = width // 2, int(height * 0.42)
    if index == 0:
        box_w, box_h = _scaled(560), _scaled(92)
        ys = [cy + _scaled(300) - row * _scaled(150) for row in range(4)]
        for row, y in enumerate(ys):
            draw.rounded_rectangle(
                [cx - box_w // 2, y, cx + box_w // 2, y + box_h],
                radius=_scaled(16),
                fill=(15, 26, 38),
                outline=accent if row == 3 else DIM,
                width=_scaled(4),
            )
        for y in ys[:3]:
            _arrow(
                draw,
                (cx + box_w // 2 - _scaled(20), ys[-1] + box_h // 2),
                (cx + box_w // 2 + _scaled(90), y + box_h // 2),
                accent,
                _scaled(6),
            )
        _label(draw, (cx, cy - _scaled(350)), "DEEP CROSS", 84, TEXT, font_path)
        _label(draw, (cx, cy - _scaled(260)), "ATTENTION", 84, accent, font_path)
        _label(
            draw,
            (cx, cy + _scaled(370)),
            "GOOGLE RESEARCH · DEPTH-WISE",
            32,
            MUTED,
            font_path,
        )
    elif index == 1:
        draw.line(
            [(width * 0.16, cy - _scaled(70)), (width * 0.84, cy - _scaled(70))],
            fill=DIM,
            width=_scaled(14),
        )
        draw.line(
            [(cx - _scaled(110), cy - _scaled(180)), (cx + _scaled(110), cy + _scaled(40))],
            fill=(255, 107, 107),
            width=_scaled(16),
        )
        draw.line(
            [(cx - _scaled(110), cy + _scaled(40)), (cx + _scaled(110), cy - _scaled(180))],
            fill=(255, 107, 107),
            width=_scaled(16),
        )
        _label(draw, (cx, cy - _scaled(300)), "THAY VÌ 1 ĐƯỜNG TRỤC", 54, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(190)), "TRUY VẤN TẦNG SÂU", 46, accent, font_path)
    else:
        for row in range(4):
            y = cy + _scaled(260) - row * _scaled(150)
            draw.rounded_rectangle(
                [cx - _scaled(300), y, cx + _scaled(300), y + _scaled(86)],
                radius=_scaled(14),
                fill=(15, 26, 38),
                outline=accent if row == 0 else DIM,
                width=_scaled(3),
            )
        _arrow(
            draw,
            (cx + _scaled(330), cy + _scaled(310)),
            (cx + _scaled(330), cy - _scaled(170)),
            accent,
            _scaled(8),
        )
        _label(draw, (cx, cy - _scaled(320)), "MỖI TẦNG SÂU", 72, TEXT, font_path)
        _label(
            draw,
            (cx, cy + _scaled(390)),
            "CHỦ ĐỘNG QUÉT MỌI TẦNG TRƯỚC",
            30,
            accent,
            font_path,
        )


def _draw_s5(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    accent: tuple[int, int, int],
    font_path: Path | None,
    index: int,
) -> None:
    cx, cy = width // 2, int(height * 0.42)
    if index == 0:
        left, right = width * 0.18, width * 0.82
        top, bottom = cy - _scaled(220), cy + _scaled(260)
        draw.line([(left, bottom), (right, bottom)], fill=DIM, width=_scaled(4))
        draw.line([(left, top), (left, bottom)], fill=DIM, width=_scaled(4))
        baseline: list[tuple[float, float]] = []
        ours: list[tuple[float, float]] = []
        for step in range(80):
            x = left + (right - left) * step / 79.0
            baseline.append((x, bottom - (bottom - top) * 0.30 * math.exp(-0.9 * step / 79.0)))
            ours.append((x, bottom - (bottom - top) * 0.82 * math.exp(-3.2 * step / 79.0)))
        draw.line(baseline, fill=MUTED, width=_scaled(6))
        draw.line(ours, fill=accent, width=_scaled(9))
        _label(draw, (cx, cy - _scaled(350)), "3x NHANH HƠN", 84, accent, font_path)
        _label(draw, (cx, cy + _scaled(340)), "HỘI TỤ CÙNG COMPUTE", 42, TEXT, font_path)
    elif index == 1:
        bar_x = cx - _scaled(360)
        draw.rounded_rectangle(
            [bar_x, cy - _scaled(120), bar_x + _scaled(720), cy - _scaled(20)],
            radius=_scaled(14),
            fill=(28, 34, 48),
            outline=MUTED,
            width=_scaled(3),
        )
        draw.rounded_rectangle(
            [bar_x, cy + _scaled(70), bar_x + _scaled(240), cy + _scaled(170)],
            radius=_scaled(14),
            fill=(18, 44, 44),
            outline=accent,
            width=_scaled(3),
        )
        _label(draw, (cx, cy - _scaled(250)), "KHÔNG PHẢI LỚN HƠN", 56, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(260)), "BASELINE", 30, MUTED, font_path)
        _label(draw, (cx + _scaled(250), cy + _scaled(120)), "DCA", 34, accent, font_path)
    else:
        points: list[tuple[float, float]] = []
        for step in range(120):
            x = width * 0.16 + (width * 0.68) * step / 119.0
            y = cy + math.sin(step * 0.28) * _scaled(120) * math.exp(-step / 190.0)
            points.append((x, y))
        draw.line(points, fill=accent, width=_scaled(8), joint="curve")
        _label(draw, (cx, cy - _scaled(330)), "KẾT NỐI LẠI", 86, TEXT, font_path)
        _label(draw, (cx, cy + _scaled(320)), "ĐƯỜNG TRUYỀN THÔNG TIN", 46, accent, font_path)


_SCENE_DRAWERS = {"S1": _draw_s1, "S3": _draw_s3, "S5": _draw_s5}


def _render_plate(scene_id: str, index: int, font_path: Path | None) -> Image.Image:
    width = PLATE_WIDTH * SUPERSAMPLE
    height = PLATE_HEIGHT * SUPERSAMPLE
    accent = SCENE_ACCENTS[scene_id]
    image = _background(width, height, accent)
    draw = ImageDraw.Draw(image)
    _draw_grid(draw, width, height)
    _draw_chrome(draw, width, height, accent, font_path, scene_id, index)
    _SCENE_DRAWERS[scene_id](draw, width, height, accent, font_path, index)
    return image.resize((PLATE_WIDTH, PLATE_HEIGHT), Image.Resampling.LANCZOS)


def _generate_plates(repo_root: Path, media_root: Path) -> None:
    font_path = _resolve_font_path(repo_root)
    manifest_path = repo_root / "projects" / VIDEO_ID / "assets_manifest.yaml"
    if manifest_path.exists():
        manifest_path.unlink()

    manager = RealImageManager(repo_root=repo_root, media_root=media_root)
    with tempfile.TemporaryDirectory(prefix="ep001_plates_") as tmp_dir:
        source_dir = Path(tmp_dir)
        for scene_id in ("S1", "S3", "S5"):
            files: list[Path] = []
            for index, letter in enumerate(SCENE_PLATE_LETTERS[scene_id]):
                image = _render_plate(scene_id, index, font_path)
                target = source_dir / f"{scene_id.lower()}_{letter.lower()}.png"
                image.save(target, format="PNG")
                files.append(target)
            manager.ingest(
                video_id=VIDEO_ID,
                scene_id=scene_id,
                files=files,
                source_url="local://procedural-editorial",
                license_type="cc0",
                category="ai_generated",
            )

    picks = ",".join(
        f"{scene_id}:{letter}"
        for scene_id in ("S1", "S3", "S5")
        for letter in SCENE_PLATE_LETTERS[scene_id]
    )
    manager.approve(VIDEO_ID, picks)

    manifest = manager.load_manifest(VIDEO_ID)
    for item in manifest.items:
        if item.scene_id in SCENE_ACCENTS:
            item.anchor = AnchorBox(x=0.5, y=0.42, scale=1.0)
    manager.save_manifest(manifest)


def _normalize(samples: np.ndarray, peak: float = 0.85) -> np.ndarray:
    current = float(np.max(np.abs(samples))) if samples.size else 0.0
    if current <= 1e-9:
        return samples
    return samples * (peak / current)


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())
    return get_wav_duration_ms(path)


def _synth_bgm(duration_s: float = BGM_DURATION_S) -> np.ndarray:
    total = int(round(duration_s * SAMPLE_RATE))
    timeline = np.arange(total) / SAMPLE_RATE
    rng = np.random.default_rng(20260227)
    out = np.zeros(total, dtype=np.float64)

    bpm = 120.0
    beat = 60.0 / bpm
    notes = [110.0, 110.0, 130.81, 146.83, 164.81, 146.83, 130.81, 110.0]
    for index in range(int(math.ceil(duration_s / beat))):
        start = int(index * beat * SAMPLE_RATE)
        if start >= total:
            break
        end = min(total, start + int(beat * SAMPLE_RATE))
        local = timeline[start:end] - timeline[start]
        env = np.exp(-local * 2.4)
        freq = notes[index % len(notes)]
        tone = (
            0.30 * np.sin(2 * math.pi * freq * local)
            + 0.12 * np.sin(2 * math.pi * freq * 2 * local)
            + 0.06 * np.sin(2 * math.pi * freq * 3 * local)
        )
        out[start:end] += tone * env
        kick_env = np.exp(-local * 18.0)
        kick = 0.22 * np.sin(2 * math.pi * (55.0 + 40.0 * np.exp(-local * 20)) * local)
        out[start:end] += kick * kick_env

    sixteenth = beat / 4.0
    arp = [440.0, 523.25, 659.25, 783.99, 659.25, 523.25]
    for index in range(int(math.ceil(duration_s / sixteenth))):
        start = int(index * sixteenth * SAMPLE_RATE)
        if start >= total:
            break
        end = min(total, start + int(sixteenth * SAMPLE_RATE))
        local = timeline[start:end] - timeline[start]
        env = np.exp(-local * 14.0)
        freq = arp[index % len(arp)]
        out[start:end] += 0.045 * np.sin(2 * math.pi * freq * local) * env

    for index in range(int(math.ceil(duration_s / (beat / 2.0)))):
        start = int(index * (beat / 2.0) * SAMPLE_RATE)
        if start >= total:
            break
        end = min(total, start + int(0.045 * SAMPLE_RATE))
        if end <= start:
            continue
        noise = rng.standard_normal(end - start)
        env = np.exp(-np.linspace(0.0, 1.0, end - start) * 7.0)
        out[start:end] += 0.035 * noise * env

    fade = int(0.8 * SAMPLE_RATE)
    if total > 2 * fade:
        out[:fade] *= np.linspace(0.0, 1.0, fade)
        out[-fade:] *= np.linspace(1.0, 0.0, fade)
    return _normalize(out, 0.72)


def _synth_whoosh() -> np.ndarray:
    length = int(0.45 * SAMPLE_RATE)
    rng = np.random.default_rng(11)
    noise = np.convolve(rng.standard_normal(length), np.ones(48) / 48.0, mode="same")
    sweep = np.linspace(260.0, 2400.0, length)
    phase = np.cumsum(2 * math.pi * sweep / SAMPLE_RATE)
    env = np.sin(np.linspace(0.0, math.pi, length)) ** 2
    return _normalize((0.85 * noise + 0.30 * np.sin(phase)) * env, 0.85)


def _synth_impact() -> np.ndarray:
    length = int(0.6 * SAMPLE_RATE)
    local = np.arange(length) / SAMPLE_RATE
    rng = np.random.default_rng(23)
    sweep = np.linspace(130.0, 42.0, length)
    phase = np.cumsum(2 * math.pi * sweep / SAMPLE_RATE)
    body = 0.8 * np.sin(phase) * np.exp(-local * 7.0)
    click = 0.25 * rng.standard_normal(length) * np.exp(-local * 40.0)
    return _normalize(body + click, 0.9)


def _synth_pop() -> np.ndarray:
    length = int(0.12 * SAMPLE_RATE)
    local = np.arange(length) / SAMPLE_RATE
    env = np.exp(-local * 38.0)
    tone = 0.7 * np.sin(2 * math.pi * 720.0 * local) + 0.3 * np.sin(
        2 * math.pi * 1240.0 * local
    )
    return _normalize(tone * env, 0.8)


def _synth_data_tick() -> np.ndarray:
    length = int(0.05 * SAMPLE_RATE)
    local = np.arange(length) / SAMPLE_RATE
    env = np.exp(-local * 90.0)
    tone = 0.55 * np.sin(2 * math.pi * 2400.0 * local) + 0.35 * np.sin(
        2 * math.pi * 3600.0 * local
    )
    return _normalize(tone * env, 0.75)


def _generate_audio(media_root: Path) -> None:
    durations: dict[str, int] = {}
    bgm_path = media_root / BGM_RELPATH
    durations["bgm"] = _write_wav(bgm_path, _synth_bgm())

    synths = {
        "whoosh": _synth_whoosh,
        "impact": _synth_impact,
        "pop": _synth_pop,
        "data_tick": _synth_data_tick,
    }
    for name, synth in synths.items():
        durations[name] = _write_wav(media_root / SFX_RELPATHS[name], synth())

    index_path = media_root / "audio" / "index.yaml"
    if index_path.is_file():
        raw = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
        index = AudioIndex.model_validate(raw)
    else:
        index = AudioIndex()

    index.music_nocopyright = [
        track for track in index.music_nocopyright if track.track_id != BGM_TRACK_ID
    ]
    index.music_nocopyright.append(
        AudioTrackItem(
            track_id=BGM_TRACK_ID,
            relpath=BGM_RELPATH,
            tags=["veritasium", "pulse", "documentary", "tech"],
            license_type="cc0",
            source_url="local://procedural-synth",
            bpm=120.0,
            beat_markers_ms=[
                int(round(index_ms * 500))
                for index_ms in range(int(BGM_DURATION_S * 2) + 1)
            ],
        )
    )

    sfx_ids = set(SFX_IDS.values())
    index.sfx = [item for item in index.sfx if item.sfx_id not in sfx_ids]
    for name in ("whoosh", "impact", "pop", "data_tick"):
        index.sfx.append(
            SfxTrackItem(
                sfx_id=SFX_IDS[name],
                relpath=SFX_RELPATHS[name],
                tags=[name],
                license_type="cc0",
                source_url="local://procedural-synth",
                duration_ms=durations[name],
            )
        )

    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(
        yaml.safe_dump(index.model_dump(mode="json"), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def _sfx_cues() -> dict[str, list[dict[str, object]]]:
    return {
        "S1": [
            {
                "cue_id": "s1_whoosh",
                "tag": "whoosh",
                "at_word": "Transformer",
                "offset_ms": 0,
                "volume": 0.65,
            },
            {
                "cue_id": "s1_impact",
                "tag": "impact",
                "at_word": "60",
                "offset_ms": 0,
                "volume": 0.7,
            },
        ],
        "S3": [
            {
                "cue_id": "s3_whoosh",
                "tag": "whoosh",
                "at_word": "DeepCrossAttention",
                "offset_ms": 0,
                "volume": 0.7,
            },
            {
                "cue_id": "s3_tick",
                "tag": "data_tick",
                "at_word": "truy",
                "offset_ms": 120,
                "volume": 0.5,
            },
        ],
        "S5": [
            {
                "cue_id": "s5_impact",
                "tag": "impact",
                "at_word": "3x",
                "offset_ms": 0,
                "volume": 0.75,
            },
            {
                "cue_id": "s5_pop",
                "tag": "pop",
                "at_word": "3x",
                "offset_ms": 360,
                "volume": 0.6,
            },
            {
                "cue_id": "s5_tick",
                "tag": "data_tick",
                "at_word": "AI",
                "offset_ms": 0,
                "volume": 0.5,
            },
        ],
    }


def _mutate_spec(repo_root: Path) -> None:
    spec_path = repo_root / "projects" / VIDEO_ID / "spec.yaml"
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    raw["bgm_track_id"] = BGM_TRACK_ID

    cues = _sfx_cues()
    for scene in raw.get("scenes", []) or []:
        scene_id = scene.get("scene_id")
        if scene_id in ("S1", "S3", "S5"):
            scene["asset_ids"] = [
                f"{scene_id.lower()}_{letter.lower()}"
                for letter in SCENE_PLATE_LETTERS[scene_id]
            ]
            scene["sfx_cues"] = cues[scene_id]
            params = dict(scene.get("params") or {})
            params["visual_beats"] = VISUAL_BEATS[scene_id]
            if scene_id == "S1":
                params["cutIntervalFrames"] = 48
                params["zoomScale"] = 1.12
            elif scene_id == "S3":
                params["cutIntervalFrames"] = 48
                params["zoomScale"] = 1.14
            elif scene_id == "S5":
                params["cutIntervalFrames"] = 60
                params["zoomScale"] = 1.12
            scene["params"] = params
        elif scene_id == "S2":
            params = dict(scene.get("params") or {})
            params["diagram_mode"] = "residual_dilution"
            params["manim_cue_words"] = MANIM_CUE_WORDS["S2"]
            scene["params"] = params
        elif scene_id == "S4":
            params = dict(scene.get("params") or {})
            params["diagram_mode"] = "depth_cross_attention"
            params["manim_cue_words"] = MANIM_CUE_WORDS["S4"]
            scene["params"] = params

        if scene_id == "S3":
            scene["duration_ms"] = 11200

        if scene_id == "S5":
            scene["beat_markers_ms"] = [0, 1800, 3600, 5400, 7200, 9000, 10800]
            scene["overflow_policy"] = "speed_up"

    ProjectSpec.model_validate(raw)
    spec_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def generate_ep001_assets(
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
) -> None:
    """Generate the 12 editorial plates, BGM/SFX and wire them into spec.yaml."""
    repo_root = Path(repo_root)
    load_dotenv(repo_root / ".env")
    resolved_media = Path(media_root) if media_root is not None else get_media_store_root()

    spec_path = repo_root / "projects" / VIDEO_ID / "spec.yaml"
    if not spec_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy spec.yaml: {spec_path}")

    _generate_plates(repo_root, resolved_media)
    _generate_audio(resolved_media)
    _mutate_spec(repo_root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate ep001 editorial/audio assets.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--media-root", type=Path, default=None)
    args = parser.parse_args(argv)

    generate_ep001_assets(repo_root=args.repo_root, media_root=args.media_root)
    print("[OK] ep001 editorial plates, BGM/SFX and spec.yaml updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
