"""Word-level forced alignment using faster-whisper INT8 CPU + SequenceMatcher."""

from __future__ import annotations

import argparse
import difflib
import gc
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from core.providers.tts.base import get_media_store_root, get_wav_duration_ms
from core.schemas.models import CaptionItem

_STRIP_PUNCT_RE = re.compile(r"^[^\w]+|[^\w]+$", flags=re.UNICODE)


@dataclass(frozen=True)
class AsrWord:
    """Raw word timestamp extracted from faster-whisper."""

    text: str
    start_ms: int
    end_ms: int
    confidence: float | None = None


def _norm_token(token: str) -> str:
    cleaned = _STRIP_PUNCT_RE.sub("", token.strip().lower())
    return cleaned or token.strip().lower()


def get_ffprobe_duration_ms(wav_path: Path) -> int:
    """Measure exact audio duration using ffprobe (falls back to wave if ffprobe absent)."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return get_wav_duration_ms(wav_path)
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(wav_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return get_wav_duration_ms(wav_path)
    return int(round(float(proc.stdout.strip()) * 1000))


def reconcile_words_with_display_text(
    asr_words: list[AsrWord],
    display_text: str,
    audio_duration_ms: int,
) -> list[CaptionItem]:
    """Reconcile ASR word timestamps against canonical display_text tokens.

    Produces @remotion/captions CaptionItem entries where:
    - index 0 has no leading space; index >= 1 has a single leading space (" word").
    - timestampMs == (startMs + endMs) // 2.
    - Unmatched display tokens are linearly interpolated between neighboring anchors.
    """
    display_tokens = [tok for tok in display_text.strip().split() if tok]
    if not display_tokens:
        return []

    total_ms = max(1, int(audio_duration_ms))

    if not asr_words:
        step = total_ms / len(display_tokens)
        items: list[CaptionItem] = []
        for idx, tok in enumerate(display_tokens):
            s_ms = int(round(idx * step))
            e_ms = max(s_ms, int(round((idx + 1) * step)))
            items.append(
                CaptionItem(
                    text=tok if idx == 0 else f" {tok}",
                    startMs=s_ms,
                    endMs=e_ms,
                    timestampMs=(s_ms + e_ms) // 2,
                    confidence=None,
                )
            )
        return items

    asr_norm = [_norm_token(w.text) for w in asr_words]
    disp_norm = [_norm_token(t) for t in display_tokens]

    matcher = difflib.SequenceMatcher(a=asr_norm, b=disp_norm, autojunk=False)
    mapped: list[tuple[int, int, float | None] | None] = [None] * len(display_tokens)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(j2 - j1):
                w = asr_words[i1 + offset]
                s_ms = max(0, min(w.start_ms, total_ms))
                e_ms = max(s_ms, min(w.end_ms, total_ms))
                mapped[j1 + offset] = (s_ms, e_ms, w.confidence)
        elif tag == "replace":
            span_start = max(0, asr_words[i1].start_ms)
            span_end = max(span_start, min(asr_words[i2 - 1].end_ms, total_ms))
            count = j2 - j1
            step = (span_end - span_start) / max(1, count)
            for offset in range(count):
                s_ms = int(round(span_start + offset * step))
                e_ms = max(s_ms, int(round(span_start + (offset + 1) * step)))
                mapped[j1 + offset] = (s_ms, e_ms, None)

    # Interpolate any remaining unmatched ("insert") tokens using nearest known anchors.
    idx = 0
    while idx < len(mapped):
        if mapped[idx] is not None:
            idx += 1
            continue
        run_start = idx
        while idx < len(mapped) and mapped[idx] is None:
            idx += 1
        run_end = idx

        left_ms = mapped[run_start - 1][1] if run_start > 0 and mapped[run_start - 1] else 0
        right_ms = (
            mapped[run_end][0]
            if run_end < len(mapped) and mapped[run_end] is not None
            else total_ms
        )
        if right_ms < left_ms:
            right_ms = left_ms
        count = run_end - run_start
        step = (right_ms - left_ms) / max(1, count)
        for offset in range(count):
            s_ms = int(round(left_ms + offset * step))
            e_ms = max(s_ms, int(round(left_ms + (offset + 1) * step)))
            mapped[run_start + offset] = (s_ms, e_ms, None)

    result: list[CaptionItem] = []
    prev_end = 0
    for pos, tok in enumerate(display_tokens):
        s_ms, e_ms, conf = mapped[pos] or (prev_end, prev_end, None)
        s_ms = max(prev_end, min(s_ms, total_ms))
        e_ms = max(s_ms, min(e_ms, total_ms))
        prev_end = e_ms
        result.append(
            CaptionItem(
                text=tok if pos == 0 else f" {tok}",
                startMs=s_ms,
                endMs=e_ms,
                timestampMs=(s_ms + e_ms) // 2,
                confidence=round(conf, 4) if conf is not None else None,
            )
        )
    return result


class WhisperAligner:
    """CPU INT8 faster-whisper word-level aligner."""

    def __init__(
        self,
        model_name: str | None = None,
        model_dir: Path | None = None,
        cpu_threads: int = 4,
    ) -> None:
        load_dotenv()
        media_root = get_media_store_root()
        self.model_name = model_name or os.getenv("WHISPER_ALIGN_MODEL", "small")
        self.model_dir = model_dir or Path(
            os.getenv("WHISPER_MODEL_DIR", str(media_root / "models" / "whisper"))
        )
        self.cpu_threads = cpu_threads
        self._model: Any = None

    def _resolve_model_arg(self) -> tuple[str, bool]:
        """Return (model_size_or_path, local_files_only)."""
        candidate_sub = self.model_dir / f"faster-whisper-{self.model_name}"
        if (candidate_sub / "model.bin").is_file():
            return str(candidate_sub), True
        if (self.model_dir / "model.bin").is_file():
            return str(self.model_dir), True
        return self.model_name, False

    def __enter__(self) -> WhisperAligner:
        self._load_model()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def _load_model(self) -> None:
        if self._model is not None:
            return
        from faster_whisper import WhisperModel

        model_arg, local_only = self._resolve_model_arg()
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self._model = WhisperModel(
            model_arg,
            device="cpu",
            compute_type="int8",
            cpu_threads=self.cpu_threads,
            download_root=str(self.model_dir),
            local_files_only=local_only,
        )

    def close(self) -> None:
        if self._model is not None:
            del self._model
            self._model = None
            gc.collect()

    def align(
        self,
        wav_path: Path,
        display_text: str,
        output_path: Path | None = None,
        language: str = "vi",
    ) -> list[CaptionItem]:
        wav_dur_ms = get_wav_duration_ms(wav_path)
        ffprobe_dur_ms = get_ffprobe_duration_ms(wav_path)
        if abs(ffprobe_dur_ms - wav_dur_ms) >= 150:
            raise ValueError(
                f"Độ lệch thời lượng audio vượt ngưỡng 150ms: "
                f"wave={wav_dur_ms}ms vs ffprobe={ffprobe_dur_ms}ms"
            )

        owns_model = self._model is None
        if owns_model:
            self._load_model()

        try:
            segments, _info = self._model.transcribe(
                str(wav_path),
                language=language,
                word_timestamps=True,
                vad_filter=False,
            )
            asr_words: list[AsrWord] = []
            for seg in segments:
                for w in getattr(seg, "words", None) or []:
                    word_txt = (w.word or "").strip()
                    if not word_txt:
                        continue
                    asr_words.append(
                        AsrWord(
                            text=word_txt,
                            start_ms=int(round(w.start * 1000)),
                            end_ms=int(round(w.end * 1000)),
                            confidence=getattr(w, "probability", None),
                        )
                    )
        finally:
            if owns_model:
                self.close()

        captions = reconcile_words_with_display_text(
            asr_words=asr_words,
            display_text=display_text,
            audio_duration_ms=ffprobe_dur_ms,
        )

        if output_path is not None:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            payload = [c.model_dump() for c in captions]
            output_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        return captions


def main() -> int:
    parser = argparse.ArgumentParser(description="faster-whisper word-level forced aligner CLI.")
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--display-text", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--language", default="vi")
    args = parser.parse_args()

    aligner = WhisperAligner()
    captions = aligner.align(
        wav_path=args.audio,
        display_text=args.display_text,
        output_path=args.output,
        language=args.language,
    )
    print(f"Aligned {len(captions)} words -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
