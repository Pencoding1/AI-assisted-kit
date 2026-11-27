"""Offline VieNeu-TTS v3 Turbo Enhanced adapter with timbre blending & DSP mastering."""

from __future__ import annotations

import argparse
import gc
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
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
from core.schemas.models import VoiceProfile

DEFAULT_MODEL_ID = "vieneu-v3-turbo-enhanced"
DEFAULT_VOICE_ID = "Hải Đăng"

FX_PRESET_FILTERS: dict[str, str] = {
    "none": "",
    "clean": "highpass=f=75,afftdn=nf=-26,lowpass=f=15500,alimiter=limit=0.93",
    "veritasium_drama": (
        "highpass=f=75,"
        "afftdn=nf=-26,"
        "equalizer=f=145:t=q:w=1.1:g=2.4,"
        "equalizer=f=3100:t=q:w=1.2:g=1.6,"
        "equalizer=f=8800:t=q:w=1.5:g=-2.2,"
        "acompressor=threshold=-19dB:ratio=2.6:attack=8:release=110:makeup=2.2,"
        "alimiter=limit=0.93"
    ),
    "warm_deep": (
        "highpass=f=70,"
        "afftdn=nf=-26,"
        "equalizer=f=130:t=q:w=1.0:g=3.0,"
        "equalizer=f=2900:t=q:w=1.2:g=1.2,"
        "equalizer=f=8500:t=q:w=1.5:g=-2.8,"
        "acompressor=threshold=-18dB:ratio=2.4:attack=10:release=130:makeup=2.0,"
        "alimiter=limit=0.93"
    ),
}


def build_ffmpeg_mastering_filter(
    rate: float = 1.0,
    pitch_semitones: float = 0.0,
    fx_preset: str = "clean",
) -> str:
    """Build an FFmpeg -filter:a chain for pitch, rate, and broadcast mastering."""
    if fx_preset not in FX_PRESET_FILTERS:
        raise ValueError(f"fx_preset không hợp lệ: {fx_preset}")

    filters: list[str] = []
    atempo_factor = float(rate)

    if abs(pitch_semitones) > 1e-3:
        pitch_factor = 2.0 ** (pitch_semitones / 12.0)
        filters.append(f"asetrate=48000*{pitch_factor:.6f}")
        filters.append("aresample=48000")
        atempo_factor /= pitch_factor

    if abs(atempo_factor - 1.0) > 1e-3:
        remaining = atempo_factor
        while remaining > 2.0:
            filters.append("atempo=2.0")
            remaining /= 2.0
        while remaining < 0.5:
            filters.append("atempo=0.5")
            remaining /= 0.5
        filters.append(f"atempo={remaining:.4f}")

    preset_chain = FX_PRESET_FILTERS[fx_preset]
    if preset_chain:
        filters.append(preset_chain)

    return ",".join(filters)


def _apply_ffmpeg_mastering(
    src_wav: Path,
    dst_wav: Path,
    rate: float,
    pitch_semitones: float,
    fx_preset: str,
) -> None:
    """Run FFmpeg mastering chain while keeping 48 kHz mono 16-bit PCM."""
    filter_expr = build_ffmpeg_mastering_filter(
        rate=rate,
        pitch_semitones=pitch_semitones,
        fx_preset=fx_preset,
    )
    if not filter_expr:
        shutil.copy2(src_wav, dst_wav)
        return

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("Không tìm thấy ffmpeg để xử lý giọng đọc.")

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
        raise RuntimeError(f"FFmpeg mastering thất bại: {proc.stderr[-300:]}")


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

    def _build_voice_payload(
        self,
        resolved_voice: str,
        profile: VoiceProfile,
    ) -> dict[str, Any]:
        """Resolve preset voice with optional ECAPA timbre blend & cross-preset prosody."""
        primary = self._tts.get_preset_voice(resolved_voice)
        emb = np.array(primary["speaker_emb"], dtype=np.float32, copy=True)
        codes = primary.get("codes")

        if profile.blend_voice_id and profile.blend_alpha > 0.0:
            secondary = self._tts.get_preset_voice(profile.blend_voice_id)
            emb2 = np.asarray(secondary["speaker_emb"], dtype=np.float32)
            alpha = float(profile.blend_alpha)
            norm1 = float(np.linalg.norm(emb))
            norm2 = float(np.linalg.norm(emb2))
            blended = (1.0 - alpha) * emb + alpha * emb2
            blended_norm = float(np.linalg.norm(blended))
            target_norm = (1.0 - alpha) * norm1 + alpha * norm2
            if blended_norm > 1e-8 and target_norm > 1e-8:
                emb = blended * (target_norm / blended_norm)
            else:
                emb = blended

        if profile.prosody_voice_id:
            prosody_src = self._tts.get_preset_voice(profile.prosody_voice_id)
            codes = prosody_src.get("codes")

        return {
            "speaker_emb": emb.astype(np.float32),
            "codes": codes if profile.use_ref_codes else None,
        }

    def _denoise_output_waveform(self, waveform: np.ndarray, mix: float) -> np.ndarray:
        """Run VieNeu's neural OnnxDenoiser on synthesized audio and blend at `mix`."""
        if mix <= 0.0 or len(waveform) == 0:
            return waveform
        denoiser = getattr(getattr(self._tts, "engine", None), "denoiser", None)
        if denoiser is None:
            return waveform

        import soxr

        chunk_max_samples = 48000 * 18  # keep STFT memory small on <=18s chunks
        wav_f32 = np.asarray(waveform, dtype=np.float32).reshape(-1)
        out_parts: list[np.ndarray] = []
        for start in range(0, len(wav_f32), chunk_max_samples):
            part = wav_f32[start : start + chunk_max_samples]
            clean_44k = denoiser.denoise(part, 48000)
            clean_48k = soxr.resample(clean_44k, 44100, 48000, quality="VHQ")
            if len(clean_48k) > len(part):
                clean_48k = clean_48k[: len(part)]
            elif len(clean_48k) < len(part):
                clean_48k = np.pad(clean_48k, (0, len(part) - len(clean_48k)))
            out_parts.append(clean_48k.astype(np.float32))

        denoised_full = np.concatenate(out_parts) if len(out_parts) > 1 else out_parts[0]
        blended = mix * denoised_full + (1.0 - mix) * wav_f32
        return np.clip(blended, -1.0, 1.0).astype(np.float32)

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        rate: float = 1.0,
        ref_audio: str | None = None,
        out_dir: Path | None = None,
        voice_profile: VoiceProfile | None = None,
    ) -> TTSResult:
        if not text or not text.strip():
            raise ValueError("spoken_text không được rỗng.")

        profile = voice_profile or VoiceProfile()
        resolved_voice = voice_id or DEFAULT_VOICE_ID
        cache_key = compute_tts_cache_key(
            text=text,
            voice_id=resolved_voice,
            rate=rate,
            model_id=DEFAULT_MODEL_ID,
            ref_audio=ref_audio,
            extra_params=profile.model_dump(mode="json"),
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
            import vieneu_utils.core_utils as cu

            if profile.seed is not None:
                np.random.seed(int(profile.seed))

            infer_kwargs: dict[str, Any] = {
                "text": text.strip(),
                "temperature": profile.temperature,
                "top_k": profile.top_k,
                "top_p": profile.top_p,
                "repetition_penalty": profile.repetition_penalty,
                "max_chars": profile.max_chars,
                "use_ref_codes": profile.use_ref_codes,
            }
            if ref_audio:
                infer_kwargs["ref_audio"] = str(ref_audio)
            else:
                infer_kwargs["voice"] = self._build_voice_payload(resolved_voice, profile)

            orig_gaps = dict(cu.V3_GAP_SILENCE)
            try:
                if abs(profile.pause_scale - 1.0) > 1e-3:
                    for gap_key, base_sec in orig_gaps.items():
                        cu.V3_GAP_SILENCE[gap_key] = round(base_sec * profile.pause_scale, 3)
                waveform = self._tts.infer(**infer_kwargs)
            finally:
                cu.V3_GAP_SILENCE.update(orig_gaps)

            waveform = self._denoise_output_waveform(waveform, profile.denoise_output_mix)

            needs_ffmpeg = bool(
                build_ffmpeg_mastering_filter(
                    rate=rate,
                    pitch_semitones=profile.pitch_semitones,
                    fx_preset=profile.fx_preset,
                )
            )
            if not needs_ffmpeg:
                sf.write(str(wav_path), waveform, 48000, subtype="PCM_16")
            else:
                with tempfile.TemporaryDirectory(prefix="vieneu_fx_") as tmpdir:
                    raw_wav = Path(tmpdir) / "raw.wav"
                    sf.write(str(raw_wav), waveform, 48000, subtype="PCM_16")
                    _apply_ffmpeg_mastering(
                        src_wav=raw_wav,
                        dst_wav=wav_path,
                        rate=rate,
                        pitch_semitones=profile.pitch_semitones,
                        fx_preset=profile.fx_preset,
                    )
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
    parser.add_argument("--temperature", type=float, default=0.65)
    parser.add_argument("--pitch-semitones", type=float, default=0.0)
    parser.add_argument("--denoise-mix", type=float, default=0.5)
    parser.add_argument(
        "--fx-preset",
        default="clean",
        choices=["none", "clean", "veritasium_drama", "warm_deep"],
    )
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--align", action="store_true")
    parser.add_argument("--display-text", default=None)
    args = parser.parse_args()

    profile = VoiceProfile(
        temperature=args.temperature,
        pitch_semitones=args.pitch_semitones,
        denoise_output_mix=args.denoise_mix,
        fx_preset=args.fx_preset,
    )
    adapter = VieneuTTSAdapter()
    res = adapter.synthesize(
        text=args.text,
        voice_id=args.voice_id,
        rate=args.rate,
        ref_audio=args.ref_audio,
        out_dir=args.out_dir,
        voice_profile=profile,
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
