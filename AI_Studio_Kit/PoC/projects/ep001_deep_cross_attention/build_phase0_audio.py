"""Synthesize Phase 0 voiceover (.wav) & @remotion/captions alignment.json for ep001."""

from __future__ import annotations

import ctypes
import gc
import json
import shutil
import wave
from pathlib import Path

import yaml
from dotenv import load_dotenv

from core.providers.tts.base import get_media_store_root
from core.providers.tts.vieneu_tts_adapter import VieneuTTSAdapter
from core.providers.tts.whisper_aligner import WhisperAligner, get_ffprobe_duration_ms
from core.schemas.models import ProjectMeta, ProjectSpec

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]


def _free_ram_gb() -> float:
    class _MemStatus(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    mem = _MemStatus(dwLength=ctypes.sizeof(_MemStatus))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
    return mem.ullAvailPhys / (1024**3)


def _concat_wavs_with_padding(
    scene_wavs: list[tuple[Path, int]],
    out_wav: Path,
) -> int:
    """Concatenate 48 kHz mono PCM16 WAVs with silence padding between scenes."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 48000
    total_ms = 0
    with wave.open(str(out_wav), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sample_rate)
        for idx, (wav_path, pad_ms) in enumerate(scene_wavs):
            with wave.open(str(wav_path), "rb") as in_wf:
                if in_wf.getframerate() != sample_rate or in_wf.getsampwidth() != 2:
                    raise ValueError(f"Unexpected WAV format in {wav_path}")
                frames = in_wf.readframes(in_wf.getnframes())
                out_wf.writeframes(frames)
                total_ms += int(round((in_wf.getnframes() / float(sample_rate)) * 1000))
            if idx < len(scene_wavs) - 1 and pad_ms > 0:
                silence_frames = int(round(sample_rate * pad_ms / 1000.0))
                out_wf.writeframes(b"\x00\x00" * silence_frames)
                total_ms += pad_ms
    return total_ms


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    meta = ProjectMeta.model_validate(
        yaml.safe_load((PROJECT_DIR / "meta.yaml").read_text(encoding="utf-8"))
    )
    spec = ProjectSpec.model_validate(
        yaml.safe_load((PROJECT_DIR / "spec.yaml").read_text(encoding="utf-8"))
    )
    print(f"Validated {meta.video_id}: {meta.title} ({len(spec.scenes)} scenes)")
    print(f"Initial free RAM: {_free_ram_gb():.2f} GB")

    media_root = get_media_store_root()
    out_dir = media_root / "renders" / spec.video_id / "phase0_voiceover"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Pass 1: VieNeu TTS ONLY (unload completely before loading faster-whisper)
    tts_results: list[tuple[str, Path, str, int]] = []
    with VieneuTTSAdapter(media_root=media_root, threads=4) as tts:
        for scene in spec.scenes:
            spoken = scene.spoken_text or ""
            display = scene.display_text or spoken
            voice = scene.voice_id or spec.default_voice_id
            rate = scene.rate or spec.default_rate
            profile = scene.voice_profile or spec.default_voice_profile
            res = tts.synthesize(
                text=spoken,
                voice_id=voice,
                rate=rate,
                ref_audio=scene.ref_audio or spec.default_ref_audio,
                voice_profile=profile,
            )
            named_wav = out_dir / f"{scene.scene_id}_voiceover.wav"
            shutil.copy2(res.wav_path, named_wav)
            tts_results.append((scene.scene_id, res.wav_path, display, scene.padding_ms))
            print(
                f"[TTS] {scene.scene_id}: {res.duration_ms}ms "
                f"(cache_hit={res.cache_hit}) -> {named_wav}"
            )

    gc.collect()
    print(f"Free RAM after unloading VieNeu: {_free_ram_gb():.2f} GB")

    # Concatenate full episode voiceover preview
    full_wav = out_dir / "ep001_full_voiceover.wav"
    total_ms = _concat_wavs_with_padding(
        [(wav_path, pad_ms) for _, wav_path, _, pad_ms in tts_results],
        full_wav,
    )
    print(f"[FULL WAV] {total_ms}ms -> {full_wav}")

    # Pass 2: faster-whisper CPU INT8 alignment ONLY
    manifest_entries: list[dict[str, object]] = []
    with WhisperAligner(cpu_threads=4) as aligner:
        for scene_id, cache_wav, display, _ in tts_results:
            cache_align = cache_wav.parent / "alignment.json"
            captions = aligner.align(
                wav_path=cache_wav,
                display_text=display,
                output_path=cache_align,
                language="vi",
            )
            named_align = out_dir / f"{scene_id}_alignment.json"
            shutil.copy2(cache_align, named_align)
            ff_ms = get_ffprobe_duration_ms(cache_wav)
            manifest_entries.append(
                {
                    "scene_id": scene_id,
                    "wav": f"{scene_id}_voiceover.wav",
                    "alignment": f"{scene_id}_alignment.json",
                    "duration_ms": ff_ms,
                    "word_count": len(captions),
                }
            )
            print(f"[ALIGN] {scene_id}: {len(captions)} words ({ff_ms}ms) -> {named_align}")

    gc.collect()
    manifest_path = out_dir / "ep001_alignment_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "video_id": spec.video_id,
                "title": meta.title,
                "full_voiceover": full_wav.name,
                "total_duration_ms": total_ms,
                "scenes": manifest_entries,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Done! Final free RAM: {_free_ram_gb():.2f} GB | Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
