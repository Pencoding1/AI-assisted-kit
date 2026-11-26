"""Phase 0 unit tests for MockTTSAdapter and whisper_aligner reconciliation."""

from __future__ import annotations

import json
import wave
from pathlib import Path

from core.providers.tts.base import compute_tts_cache_key
from core.providers.tts.mock_tts_adapter import MockTTSAdapter
from core.providers.tts.vieneu_tts_adapter import build_ffmpeg_mastering_filter
from core.providers.tts.whisper_aligner import (
    AsrWord,
    get_ffprobe_duration_ms,
    reconcile_words_with_display_text,
)
from core.schemas.models import CaptionItem


def test_mock_tts_adapter_contract(tmp_path: Path) -> None:
    adapter = MockTTSAdapter(media_root=tmp_path)
    res1 = adapter.synthesize(
        text="Cơ chế DeepCrossAttention tăng tốc hội tụ gấp ba lần",
        display_text="Cơ chế DeepCrossAttention tăng tốc hội tụ gấp 3x",
        voice_id="Thiện Minh",
    )
    assert res1.wav_path.is_file()
    assert res1.alignment_path is not None and res1.alignment_path.is_file()
    assert res1.cache_hit is False
    assert res1.wav_relpath.startswith("media/cache/tts/")

    with wave.open(str(res1.wav_path), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getsampwidth() == 2
        assert wf.getnchannels() == 1

    ffprobe_ms = get_ffprobe_duration_ms(res1.wav_path)
    assert abs(ffprobe_ms - res1.duration_ms) < 150

    raw_captions = json.loads(res1.alignment_path.read_text(encoding="utf-8"))
    captions = [CaptionItem.model_validate(item) for item in raw_captions]
    assert captions[0].text == "Cơ"
    assert all(c.text.startswith(" ") for c in captions[1:])
    assert all(c.timestampMs == (c.startMs + c.endMs) // 2 for c in captions)

    # Second call with same inputs hits cache
    res2 = adapter.synthesize(
        text="Cơ chế DeepCrossAttention tăng tốc hội tụ gấp ba lần",
        display_text="Cơ chế DeepCrossAttention tăng tốc hội tụ gấp 3x",
        voice_id="Thiện Minh",
    )
    assert res2.cache_hit is True
    assert res2.wav_path == res1.wav_path


def test_reconcile_words_with_english_terms_and_interpolation() -> None:
    asr_words = [
        AsrWord(text="Tại", start_ms=0, end_ms=220, confidence=0.95),
        AsrWord(text="sao", start_ms=230, end_ms=420, confidence=0.96),
        AsrWord(text="deep", start_ms=450, end_ms=700, confidence=0.80),
        AsrWord(text="cross", start_ms=710, end_ms=980, confidence=0.78),
        AsrWord(text="attention", start_ms=990, end_ms=1350, confidence=0.82),
        AsrWord(text="nhanh", start_ms=1380, end_ms=1650, confidence=0.94),
        AsrWord(text="hơn", start_ms=1660, end_ms=1900, confidence=0.97),
    ]
    display_text = "Tại sao DeepCrossAttention lại nhanh hơn?"
    captions = reconcile_words_with_display_text(
        asr_words=asr_words,
        display_text=display_text,
        audio_duration_ms=2000,
    )

    assert [c.text for c in captions] == [
        "Tại",
        " sao",
        " DeepCrossAttention",
        " lại",
        " nhanh",
        " hơn?",
    ]
    assert captions[0].startMs == 0
    assert captions[2].startMs == 450
    assert captions[2].endMs == 900
    assert captions[2].timestampMs == (450 + 900) // 2
    assert captions[3].startMs == 900
    assert captions[3].endMs == 1350
    assert captions[3].timestampMs == (900 + 1350) // 2

    # 3->1 collapse without extra word keeps full 450..1350 span
    collapsed = reconcile_words_with_display_text(
        asr_words=asr_words,
        display_text="Tại sao DeepCrossAttention nhanh hơn?",
        audio_duration_ms=2000,
    )
    assert collapsed[2].startMs == 450
    assert collapsed[2].endMs == 1350
    assert collapsed[2].timestampMs == (450 + 1350) // 2

    # Monotonic non-decreasing timestamps
    for prev, curr in zip(captions, captions[1:]):
        assert prev.endMs <= curr.startMs
        assert curr.startMs <= curr.endMs <= 2000
        assert curr.timestampMs == (curr.startMs + curr.endMs) // 2


def test_voice_profile_cache_key_and_mastering_filter() -> None:
    k1 = compute_tts_cache_key(
        "Xin chào", "Hải Đăng", 1.0, "vieneu-v3-turbo-enhanced", extra_params={"fx_preset": "none"}
    )
    k2 = compute_tts_cache_key(
        "Xin chào",
        "Hải Đăng",
        1.0,
        "vieneu-v3-turbo-enhanced",
        extra_params={"fx_preset": "veritasium_drama"},
    )
    assert k1 != k2

    filt = build_ffmpeg_mastering_filter(
        rate=1.0, pitch_semitones=-0.5, fx_preset="veritasium_drama"
    )
    assert "asetrate=48000*" in filt
    assert "atempo=" in filt
    assert "afftdn=nf=-26" in filt
    assert build_ffmpeg_mastering_filter(rate=1.0, pitch_semitones=0.0, fx_preset="none") == ""
