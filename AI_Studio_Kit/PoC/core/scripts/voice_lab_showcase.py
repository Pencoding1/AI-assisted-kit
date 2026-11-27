"""Veritasium Dramatic Voice Lab: audition all VieNeu v3 + DSP voice techniques."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from dotenv import load_dotenv

from core.providers.tts.base import get_media_store_root
from core.providers.tts.vieneu_tts_adapter import VieneuTTSAdapter
from core.schemas.models import VoiceProfile

REPO_ROOT = Path(__file__).resolve().parents[2]

DRAMATIC_SCRIPT = (
    "Bạn chồng sáu mươi tầng mạng nơ ron lên nhau.\n\n"
    "Và nghĩ rằng mô hình sẽ thông minh hơn?\n\n"
    "Sai lầm. Tín hiệu từ những tầng đầu tiên đang bị nhấn chìm trong chính đường cao tốc của nó."
)

EMOTION_CUE_SCRIPT = (
    "[hắng giọng] Bạn chồng sáu mươi tầng mạng nơ ron lên nhau, "
    "và nghĩ rằng mô hình sẽ thông minh hơn?\n\n"
    "[thở dài] Sai lầm. Tín hiệu từ những tầng đầu tiên đang bị nhấn chìm hoàn toàn."
)


def _audio_metrics(wav_path: Path) -> dict[str, float]:
    data, _sr = sf.read(str(wav_path), dtype="float32")
    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    rms = float(np.sqrt(np.mean(data**2))) if len(data) else 0.0
    return {"peak": round(peak, 4), "rms": round(rms, 4)}


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    media_root = get_media_store_root()
    out_dir = media_root / "renders" / "voice_lab_veritasium"
    out_dir.mkdir(parents=True, exist_ok=True)

    experiments: list[dict[str, Any]] = [
        {
            "filename": "01_raw_haidang_baseline.wav",
            "label": "Baseline thô (Hải Đăng, temp=0.8, không lọc)",
            "voice_id": "Hải Đăng",
            "rate": 1.0,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.8,
                top_k=25,
                top_p=0.95,
                max_chars=256,
                pause_scale=1.0,
                seed=42,
                denoise_output_mix=0.0,
                fx_preset="none",
            ),
        },
        {
            "filename": "02_haidang_clean_denoised.wav",
            "label": "Khử rè chuẩn (Hải Đăng, temp=0.62, OnnxDenoiser 0.55 + clean EQ)",
            "voice_id": "Hải Đăng",
            "rate": 1.0,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.62,
                top_k=20,
                top_p=0.92,
                max_chars=130,
                pause_scale=1.0,
                seed=42,
                denoise_output_mix=0.55,
                fx_preset="clean",
            ),
        },
        {
            "filename": "03_veritasium_drama_haidang.wav",
            "label": "Veritasium Drama (Hải Đăng, ngắt nhịp 1.18x, -0.4 st, drama EQ)",
            "voice_id": "Hải Đăng",
            "rate": 1.02,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.68,
                top_k=22,
                top_p=0.92,
                max_chars=110,
                pause_scale=1.18,
                seed=42,
                denoise_output_mix=0.55,
                pitch_semitones=-0.4,
                fx_preset="veritasium_drama",
            ),
        },
        {
            "filename": "04_timbre_blend_haidang_x_thientamduc.wav",
            "label": "Trộn ECAPA 192-d (Hải Đăng + 35% Thiền Tâm Đức trầm dày)",
            "voice_id": "Hải Đăng",
            "rate": 1.0,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.65,
                max_chars=110,
                pause_scale=1.15,
                seed=42,
                blend_voice_id="Thiền Tâm Đức",
                blend_alpha=0.35,
                denoise_output_mix=0.55,
                fx_preset="veritasium_drama",
            ),
        },
        {
            "filename": "05_cross_prosody_haidang_on_minhduc.wav",
            "label": "Chuyển ngữ điệu chéo (chất giọng Hải Đăng + nhịp tin tức Minh Đức)",
            "voice_id": "Hải Đăng",
            "rate": 1.02,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.65,
                max_chars=115,
                pause_scale=1.12,
                seed=42,
                prosody_voice_id="Minh Đức",
                denoise_output_mix=0.55,
                fx_preset="veritasium_drama",
            ),
        },
        {
            "filename": "06_pure_xvector_emotion_cues.wav",
            "label": "Pure x-vector (tắt ref_codes bỏ hoàn toàn nền mic) + [hắng giọng]/[thở dài]",
            "voice_id": "Hải Đăng",
            "rate": 1.0,
            "text": EMOTION_CUE_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.70,
                max_chars=115,
                pause_scale=1.15,
                seed=42,
                use_ref_codes=False,
                blend_voice_id="Minh Đức",
                blend_alpha=0.25,
                denoise_output_mix=0.50,
                fx_preset="veritasium_drama",
            ),
        },
        {
            "filename": "07_warm_deep_minhtriet_south.wav",
            "label": "Giọng Nam tin tức (Minh Triết + warm_deep mastering)",
            "voice_id": "Minh Triết",
            "rate": 1.0,
            "text": DRAMATIC_SCRIPT,
            "profile": VoiceProfile(
                temperature=0.64,
                max_chars=115,
                pause_scale=1.15,
                seed=42,
                denoise_output_mix=0.55,
                pitch_semitones=-0.3,
                fx_preset="warm_deep",
            ),
        },
    ]

    manifest: list[dict[str, Any]] = []
    with VieneuTTSAdapter(media_root=media_root, threads=4) as tts:
        for exp in experiments:
            res = tts.synthesize(
                text=exp["text"],
                voice_id=exp["voice_id"],
                rate=exp["rate"],
                voice_profile=exp["profile"],
            )
            dst = out_dir / exp["filename"]
            shutil.copy2(res.wav_path, dst)
            metrics = _audio_metrics(dst)
            entry = {
                "file": exp["filename"],
                "path": str(dst),
                "label": exp["label"],
                "voice_id": exp["voice_id"],
                "rate": exp["rate"],
                "duration_ms": res.duration_ms,
                **metrics,
                "profile": exp["profile"].model_dump(mode="json"),
            }
            manifest.append(entry)
            print(
                f"[LAB] {exp['filename']}: {res.duration_ms}ms | "
                f"rms={metrics['rms']} peak={metrics['peak']}"
            )

    manifest_path = out_dir / "voice_lab_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Manifest saved -> {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
