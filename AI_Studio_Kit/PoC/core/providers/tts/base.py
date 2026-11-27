"""Base TTS adapter contract and deterministic cache helpers."""

from __future__ import annotations

import hashlib
import json
import os
import wave
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TTSResult:
    """Standardized output contract returned by all TTS adapters."""

    wav_path: Path
    wav_relpath: str
    alignment_path: Path | None
    alignment_relpath: str | None
    duration_ms: int
    cache_hit: bool


def get_media_store_root() -> Path:
    """Resolve $MEDIA_STORE_ROOT with fallback to E:/Videos/AI_Generated."""
    return Path(os.getenv("MEDIA_STORE_ROOT", "E:/Videos/AI_Generated"))


def compute_tts_cache_key(
    text: str,
    voice_id: str,
    rate: float,
    model_id: str,
    ref_audio: str | None = None,
    extra_params: dict[str, Any] | None = None,
) -> str:
    """Compute a deterministic SHA-256 cache key for synthesized TTS audio."""
    ref_digest = ""
    if ref_audio:
        ref_path = Path(ref_audio)
        if ref_path.is_file():
            ref_digest = hashlib.sha256(ref_path.read_bytes()).hexdigest()[:16]
        else:
            ref_digest = str(ref_audio)

    extra_str = json.dumps(extra_params, sort_keys=True, ensure_ascii=False) if extra_params else ""
    payload = f"{model_id}|{voice_id}|{rate:.4f}|{ref_digest}|{extra_str}|{text.strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def get_wav_duration_ms(wav_path: Path) -> int:
    """Return exact WAV duration in milliseconds using stdlib wave."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        sr = wf.getframerate()
    if sr <= 0:
        raise ValueError(f"Invalid sample rate {sr} in {wav_path}")
    return int(round((frames / float(sr)) * 1000))


def to_media_relpath(target_path: Path, media_root: Path | None = None) -> str:
    """Convert a path inside $MEDIA_STORE_ROOT to a Remotion staticFile POSIX relpath."""
    root = (media_root or get_media_store_root()).resolve()
    resolved = target_path.resolve()
    try:
        rel = resolved.relative_to(root).as_posix()
        return f"media/{rel}"
    except ValueError:
        return target_path.as_posix()


class BaseTTSAdapter(ABC):
    """Abstract base class for local or cloud TTS providers."""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        rate: float = 1.0,
        ref_audio: str | None = None,
        out_dir: Path | None = None,
    ) -> TTSResult:
        """Synthesize spoken_text to 48 kHz 16-bit PCM WAV."""
