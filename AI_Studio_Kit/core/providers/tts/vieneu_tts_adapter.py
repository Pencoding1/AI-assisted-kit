"""Offline VieNeu-TTS v3 Turbo Enhanced adapter (48 kHz ONNX CPU)."""

from __future__ import annotations

import argparse
import gc
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import soundfile as sf
from dotenv import load_dotenv

from core.providers.tts.base import (
    BaseTTSAdapter,
    TTSResult,
    compute_tts_cache_key,
    get_media_store_root,
    get_wav_duration_ms,
    to_media_relpath,
)

DEFAULT_MODEL_ID = "vieneu-v3-turbo-enhanced"
DEFAULT_VOICE_ID = "Thiện Minh"


def _apply_atempo_48k(src_wav: Path, dst_wav: Path, rate: float) -> None:
    """Adjust speaking rate via FFmpeg atempo while preserving 48 kHz PCM 16-bit."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("Không tìm thấy ffmpeg để điều chỉnh tốc độ giọng đọc.")

    # FFmpeg atempo supports 0.5..2.0 directly; chain filters if outside range.
    filters: list[str] = []
    remaining = rate
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    filter_expr = ",".join(filters)

    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-i",
            str(src_wav),
            "-filter:a",
            filter_expr,
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg atempo thất bại: {proc.stderr[-300:]}")


class VieneuTTSAdapter(BaseTTSAdapter):
    """Offline VieNeu-TTS v3 Turbo Enhanced adapter with SHA-256 disk caching."""

    def __init__(
        self,
        model_dir: Path | None = None,
        media_root: Path | None = None,
        offline: bool | None = None,
        threads: int = 4,
    ) -> None:
        load_dotenv()
        self.media_root = media_root or get_media_store_root()
        self.model_dir = model_dir or Path(
            os.getenv(
                "VIENEU_MODEL_DIR",
                str(self.media_root / "models" / "vienue-v3-turbo-enhanced"),
            )
        )
        if offline is None:
            offline = os.getenv("VIENEU_OFFLINE", "1") == "1"
        self.offline = offline
        self.threads = threads
        self._tts: Any = None
        self._prev_hf_offline: str | None = None

    def __enter__(self) -> VieneuTTSAdapter:
        self._load_engine()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def _enter_offline_env(self) -> None:
        if self.offline:
            self._prev_hf_offline = os.environ.get("HF_HUB_OFFLINE")
            os.environ["HF_HUB_OFFLINE"] = "1"

    def _exit_offline_env(self) -> None:
        if self.offline:
            if self._prev_hf_offline is None:
                os.environ.pop("HF_HUB_OFFLINE", None)
            else:
                os.environ["HF_HUB_OFFLINE"] = self._prev_hf_offline
            self._prev_hf_offline = None

    def _load_engine(self) -> None:
        if self._tts is not None:
            return
        from vieneu import Vieneu

        self._enter_offline_env()
        try:
            onnx_dir = self.model_dir / "onnx_update"
            self._tts = Vieneu(
                mode="v3turbo",
                backend="onnx",
                device="cpu",
                backbone_repo=str(self.model_dir),
                onnx_dir=str(onnx_dir),
                threads=self.threads,
            )
        except Exception:
            self._exit_offline_env()
            raise

    def close(self) -> None:
        """Explicitly release ONNX sessions and restore HF_HUB_OFFLINE."""
        try:
            if self._tts is not None:
                self._tts.close()
                self._tts = None
        finally:
            self._exit_offline_env()
            gc.collect()

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        rate: float = 1.0,
        ref_audio: str | None = None,
        out_dir: Path | None = None,
    ) -> TTSResult:
        if not text or not text.strip():
            raise ValueError("spoken_text không được rỗng.")
        resolved_voice = voice_id or DEFAULT_VOICE_ID
        cache_key = compute_tts_cache_key(
            text=text,
            voice_id=resolved_voice,
            rate=rate,
            model_id=DEFAULT_MODEL_ID,
            ref_audio=ref_audio,
        )
        target_dir = out_dir or (self.media_root / "cache" / "tts" / cache_key)
        target_dir.mkdir(parents=True, exist_ok=True)
        wav_path = target_dir / "audio.wav"
        align_path = target_dir / "alignment.json"

        if wav_path.is_file() and wav_path.stat().st_size > 44:
            return TTSResult(
                wav_path=wav_path,
                wav_relpath=to_media_relpath(wav_path, self.media_root),
                alignment_path=align_path if align_path.is_file() else None,
                alignment_relpath=(
                    to_media_relpath(align_path, self.media_root) if align_path.is_file() else None
                ),
                duration_ms=get_wav_duration_ms(wav_path),
                cache_hit=True,
            )

        owns_engine = self._tts is None
        if owns_engine:
            self._load_engine()

        try:
            infer_kwargs: dict[str, Any] = {"text": text.strip()}
            if ref_audio:
                infer_kwargs["ref_audio"] = str(ref_audio)
            else:
                infer_kwargs["voice"] = self._tts.get_preset_voice(resolved_voice)

            waveform = self._tts.infer(**infer_kwargs)
            if abs(rate - 1.0) <= 1e-3:
                sf.write(str(wav_path), waveform, 48000, subtype="PCM_16")
            else:
                with tempfile.TemporaryDirectory(prefix="vieneu_rate_") as tmpdir:
                    raw_wav = Path(tmpdir) / "raw.wav"
                    sf.write(str(raw_wav), waveform, 48000, subtype="PCM_16")
                    _apply_atempo_48k(raw_wav, wav_path, rate)
        finally:
            if owns_engine:
                self.close()

        return TTSResult(
            wav_path=wav_path,
            wav_relpath=to_media_relpath(wav_path, self.media_root),
            alignment_path=align_path if align_path.is_file() else None,
            alignment_relpath=(
                to_media_relpath(align_path, self.media_root) if align_path.is_file() else None
            ),
            duration_ms=get_wav_duration_ms(wav_path),
            cache_hit=False,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="VieNeu-TTS v3 Turbo Enhanced offline CLI.")
    parser.add_argument("--text", required=True)
    parser.add_argument("--voice-id", default=DEFAULT_VOICE_ID)
    parser.add_argument("--rate", type=float, default=1.0)
    parser.add_argument("--ref-audio", default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--align", action="store_true")
    parser.add_argument("--display-text", default=None)
    args = parser.parse_args()

    adapter = VieneuTTSAdapter()
    res = adapter.synthesize(
        text=args.text,
        voice_id=args.voice_id,
        rate=args.rate,
        ref_audio=args.ref_audio,
        out_dir=args.out_dir,
    )
    print(f"WAV: {res.wav_path} ({res.duration_ms}ms, cache_hit={res.cache_hit})")

    if args.align:
        from core.providers.tts.whisper_aligner import WhisperAligner

        aligner = WhisperAligner()
        out_json = res.wav_path.parent / "alignment.json"
        captions = aligner.align(
            wav_path=res.wav_path,
            display_text=args.display_text or args.text,
            output_path=out_json,
        )
        print(f"ALIGNMENT: {out_json} ({len(captions)} words)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
