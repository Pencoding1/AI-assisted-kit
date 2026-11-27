"""Extract shot boundaries and a normalized CSRT-tracked ROI from a reference video."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

from core.providers.tts.base import get_media_store_root, to_media_relpath
from core.schemas.models import AnchorBox, RefCues, ShotBoundary, TrackedRoiFrame

_PTS_TIME_RE = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")
_SCENE_SCORE_RE = re.compile(r"lavfi\.scene_score=([0-9]+(?:\.[0-9]+)?)")


def probe_video(video_path: Path) -> tuple[int, int, float]:
    """Return (width, height, fps) using ffprobe and exact Fraction fps parsing."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError("Không tìm thấy ffprobe trên PATH.")
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffprobe thất bại cho {video_path}: {(proc.stderr or '').strip()[-800:]}"
        )
    payload = json.loads(proc.stdout or "{}")
    streams = payload.get("streams") or []
    if not streams:
        raise ValueError(f"Video không có stream hình ảnh: {video_path}")
    stream = streams[0]
    width = int(stream["width"])
    height = int(stream["height"])
    rate_str = str(stream.get("r_frame_rate") or "0/1")
    try:
        fps = float(Fraction(rate_str))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"r_frame_rate không hợp lệ '{rate_str}': {exc}") from exc
    if fps <= 0 or width <= 0 or height <= 0:
        raise ValueError(f"Thông số video không hợp lệ: {width}x{height} @ {rate_str}")
    return width, height, fps


def _flush_shot(
    shots: dict[int, ShotBoundary],
    pts_time: float,
    score: float,
    fps: int | float,
) -> None:
    frame = max(0, int(round(pts_time * fps)))
    clamped = max(0.0, min(1.0, score))
    existing = shots.get(frame)
    if existing is None or clamped > existing.score:
        shots[frame] = ShotBoundary(
            frame=frame,
            timestamp_ms=max(0, int(round(pts_time * 1000))),
            score=clamped,
        )


def detect_shots(video_path: Path, fps: float, threshold: float) -> list[ShotBoundary]:
    """Run FFmpeg scene detection and parse pts_time / lavfi.scene_score pairs."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("Không tìm thấy ffmpeg trên PATH.")

    vf = f"select='gt(scene,{threshold})',showinfo,metadata=mode=print"
    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-nostats",
            "-i",
            str(video_path),
            "-vf",
            vf,
            "-an",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"FFmpeg scene detection thất bại cho {video_path}: "
            f"{(proc.stderr or '').strip()[-1200:]}"
        )

    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    shots: dict[int, ShotBoundary] = {}
    pending_time: float | None = None

    for line in combined.splitlines():
        time_match = _PTS_TIME_RE.search(line)
        if time_match:
            parsed_time = float(time_match.group(1))
            if pending_time is not None and abs(parsed_time - pending_time) > 1e-6:
                _flush_shot(shots, pending_time, threshold, fps)
            pending_time = parsed_time
        score_match = _SCENE_SCORE_RE.search(line)
        if score_match and pending_time is not None:
            _flush_shot(shots, pending_time, float(score_match.group(1)), fps)
            pending_time = None

    if pending_time is not None:
        _flush_shot(shots, pending_time, threshold, fps)

    return [shots[key] for key in sorted(shots)]


def _parse_roi(roi: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x, y, w, h = (float(value) for value in roi)
    if w <= 0 or h <= 0:
        raise ValueError(f"ROI width/height phải > 0, nhận được w={w}, h={h}.")
    return x, y, w, h


def _new_tracker() -> Any:
    import cv2

    legacy = getattr(cv2, "legacy", None)
    if legacy is not None and hasattr(legacy, "TrackerCSRT_create"):
        return legacy.TrackerCSRT_create()
    return cv2.TrackerCSRT_create()


def track_roi(
    video_path: Path,
    roi: tuple[float, float, float, float],
    width: int,
    height: int,
    fps: float,
) -> list[TrackedRoiFrame]:
    """Track the ROI with OpenCV CSRT and emit normalized anchors per frame."""
    import cv2

    x, y, w, h = _parse_roi(roi)

    x0 = max(0, min(width - 1, int(round(x * width))))
    y0 = max(0, min(height - 1, int(round(y * height))))
    w_px = max(1, min(width - x0, int(round(w * width))))
    h_px = max(1, min(height - y0, int(round(h * height))))

    initial_scale = 1.0
    last_valid_anchor = AnchorBox(
        x=max(0.0, min(1.0, x + w / 2.0)),
        y=max(0.0, min(1.0, y + h / 2.0)),
        scale=initial_scale,
    )

    tracker = _new_tracker()
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"OpenCV không mở được video: {video_path}")

    frames: list[TrackedRoiFrame] = []
    frame_index = 0
    try:
        while True:
            read_ok, frame = capture.read()
            if not read_ok:
                break

            if frame_index == 0:
                tracker.init(frame, (x0, y0, w_px, h_px))
                ok = True
                anchor = last_valid_anchor
            else:
                ok, bbox = tracker.update(frame)
                if ok:
                    bx, by, bw, bh = (float(value) for value in bbox)
                    scale = max(0.2, min(3.0, bh / float(h_px)))
                    anchor = AnchorBox(
                        x=max(0.0, min(1.0, (bx + bw / 2.0) / width)),
                        y=max(0.0, min(1.0, (by + bh / 2.0) / height)),
                        scale=scale,
                    )
                    last_valid_anchor = anchor
                else:
                    anchor = last_valid_anchor

            frames.append(
                TrackedRoiFrame(
                    frame=frame_index,
                    timestamp_ms=max(0, int(round(frame_index * 1000.0 / fps))),
                    anchor=anchor,
                    ok=ok,
                )
            )
            frame_index += 1
    finally:
        capture.release()

    return frames


def extract_ref_cues(
    video_path: Path,
    roi: tuple[float, float, float, float],
    scene_threshold: float = 0.35,
    output_path: Path | None = None,
    media_root: Path | None = None,
) -> RefCues:
    """Detect shots + track ROI and optionally persist the RefCues JSON document."""
    resolved_media = media_root or get_media_store_root()
    _parse_roi(roi)

    width, height, fps = probe_video(video_path)
    shots = detect_shots(video_path, fps, scene_threshold)
    tracked = track_roi(video_path, roi, width, height, fps)

    cues = RefCues(
        video_relpath=to_media_relpath(video_path, resolved_media),
        fps=fps,
        width=width,
        height=height,
        shots=shots,
        tracked_roi=tracked,
    )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(cues.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return cues


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract shot boundaries and tracked ROI cues.")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--roi", required=True, help="Normalized x,y,w,h, e.g. 0.4,0.3,0.2,0.2")
    parser.add_argument("--scene-threshold", type=float, default=0.35)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        roi_values = tuple(float(part) for part in args.roi.split(","))
        if len(roi_values) != 4:
            raise ValueError(f"--roi cần đúng 4 giá trị x,y,w,h, nhận được '{args.roi}'.")
        roi_x, roi_y, roi_w, roi_h = roi_values
        cues = extract_ref_cues(
            video_path=args.video,
            roi=(roi_x, roi_y, roi_w, roi_h),
            scene_threshold=args.scene_threshold,
            output_path=args.output,
        )
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(
        f"[OK] {args.video} -> {args.output} | shots={len(cues.shots)} "
        f"tracked_roi={len(cues.tracked_roi)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
