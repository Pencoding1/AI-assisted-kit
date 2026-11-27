"""Deterministic offline MockTTSAdapter for fast Phase 0 unit tests."""

from __future__ import annotations

import json
import math
import struct
import wave
from pathlib import Path

from core.providers.tts.base import (
    BaseTTSAdapter,
    TTSResult,
    compute_tts_cache_key,
    get_media_store_root,
    get_wav_duration_ms,
    to_media_relpath,
)
from core.schemas.models import CaptionItem


def _write_48k_pcm16_wav(wav_path: Path, duration_ms: int = 1200, freq_hz: float = 220.0) -> None:
    sample_rate = 48000
    n_frames = max(1, int(round(sample_rate * duration_ms / 1000.0)))
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_frames):
            val = int(4000 * math.sin(2.0 * math.pi * freq_hz * (i / sample_rate)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


class MockTTSAdapter(BaseTTSAdapter):
    """Offline fixture-backed TTS adapter matching VieneuTTSAdapter's disk contract."""

    def __init__(self, media_root: Path | None = None, ms_per_word: int = 240) -> None:
        self.media_root = media_root or get_media_store_root()
        self.ms_per_word = ms_per_word

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        rate: float = 1.0,
        ref_audio: str | None = None,
        out_dir: Path | None = None,
        display_text: str | None = None,
    ) -> TTSResult:
        if not text or not text.strip():
            raise ValueError("spoken_text không được rỗng.")

        resolved_voice = voice_id or "mock-voice"
        cache_key = compute_tts_cache_key(
            text=text,
            voice_id=resolved_voice,
            rate=rate,
            model_id="mock-tts-v1",
            ref_audio=ref_audio,
        )
        target_dir = out_dir or (self.media_root / "cache" / "tts" / cache_key)
        target_dir.mkdir(parents=True, exist_ok=True)
        wav_path = target_dir / "audio.wav"
        align_path = target_dir / "alignment.json"

        tokens = [tok for tok in (display_text or text).strip().split() if tok]
        duration_ms = max(400, int(round(len(tokens) * self.ms_per_word / max(0.25, rate))))

        cache_hit = wav_path.is_file() and align_path.is_file()
        if not cache_hit:
            _write_48k_pcm16_wav(wav_path, duration_ms=duration_ms)
            actual_ms = get_wav_duration_ms(wav_path)
            step = actual_ms / max(1, len(tokens))
            captions: list[dict[str, object]] = []
            for idx, tok in enumerate(tokens):
                s_ms = int(round(idx * step))
                e_ms = max(s_ms, int(round((idx + 1) * step)))
                item = CaptionItem(
                    text=tok if idx == 0 else f" {tok}",
                    startMs=s_ms,
                    endMs=e_ms,
                    timestampMs=(s_ms + e_ms) // 2,
                    confidence=0.99,
                )
                captions.append(item.model_dump())
            align_path.write_text(
                json.dumps(captions, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        return TTSResult(
            wav_path=wav_path,
            wav_relpath=to_media_relpath(wav_path, self.media_root),
            alignment_path=align_path,
            alignment_relpath=to_media_relpath(align_path, self.media_root),
            duration_ms=get_wav_duration_ms(wav_path),
            cache_hit=cache_hit,
        )
