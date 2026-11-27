"""Windows environment preflight & NTFS junction diagnostics (doctor.py)."""

from __future__ import annotations

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_VIENEU_FILES = [
    "onnx_update/vieneu_prefill.onnx",
    "onnx_update/vieneu_decode_step.onnx",
    "onnx_update/vieneu_acoustic_cached.onnx",
    "onnx_update/vieneu_v3_heads.npz",
    "onnx_update/tokenizer.json",
    "onnx_update/config.json",
]


@dataclass
class CheckResult:
    name: str
    status: str  # "OK" | "WARN" | "FAIL" | "INFO"
    detail: str


def _run_cmd(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def check_node_and_npm() -> CheckResult:
    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm")
    if not node_bin or not npm_bin:
        return CheckResult("node_npm", "FAIL", "Thiếu node hoặc npm trên PATH.")
    rc_n, out_n, _ = _run_cmd([node_bin, "--version"])
    rc_p, out_p, _ = _run_cmd([npm_bin, "--version"])
    if rc_n != 0 or rc_p != 0:
        return CheckResult("node_npm", "FAIL", "Không thể chạy node/npm --version.")
    return CheckResult("node_npm", "OK", f"node {out_n}, npm {out_p}")


def check_python_venv() -> CheckResult:
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix) or ".venv" in sys.executable
    if not in_venv:
        return CheckResult(
            "python_venv",
            "WARN",
            f"Đang chạy ngoài .venv ({sys.executable}). "
            "Khuyến nghị dùng .venv\\Scripts\\python.exe.",
        )
    return CheckResult("python_venv", "OK", f"{sys.executable} ({sys.version.split()[0]})")


def check_manim(phase: int) -> CheckResult:
    manim_bin = shutil.which("manim")
    if not manim_bin:
        # Also check next to sys.executable (.venv/Scripts/manim.exe)
        candidate = Path(sys.executable).parent / "manim.exe"
        if candidate.exists():
            manim_bin = str(candidate)
    if not manim_bin:
        status = "FAIL" if phase >= 1 else "WARN"
        return CheckResult("manim", status, "Không tìm thấy manim CLI (cần cho Phase 1+).")
    rc, out, err = _run_cmd([manim_bin, "--version"])
    if rc != 0:
        status = "FAIL" if phase >= 1 else "WARN"
        return CheckResult("manim", status, f"Lỗi chạy manim --version: {err or out}")
    return CheckResult("manim", "OK", out.splitlines()[0] if out else "manim ok")


def check_xelatex_vietnamese(phase: int) -> CheckResult:
    xelatex = shutil.which("xelatex")
    dvisvgm = shutil.which("dvisvgm")
    if not xelatex or not dvisvgm:
        status = "FAIL" if phase >= 1 else "WARN"
        return CheckResult(
            "xelatex_dvisvgm",
            status,
            "XeLaTeX/dvisvgm chưa có trên PATH (cần cài trước Phase 1 Manim LaTeX).",
        )

    tex_content = (
        "\\documentclass{standalone}\n"
        "\\usepackage{fontspec}\n"
        "\\begin{document}\n"
        "Kiểm định tiếng Việt: ế, ộ, ử, ặ\n"
        "\\end{document}\n"
    )
    with tempfile.TemporaryDirectory(prefix="doctor_tex_") as tmpdir:
        tmp = Path(tmpdir)
        tex_path = tmp / "vi_test.tex"
        tex_path.write_text(tex_content, encoding="utf-8")
        rc_x, out_x, err_x = _run_cmd(
            [xelatex, "-no-pdf", "-interaction=nonstopmode", str(tex_path)],
            cwd=tmp,
        )
        xdv_path = tmp / "vi_test.xdv"
        if rc_x != 0 or not xdv_path.exists():
            status = "FAIL" if phase >= 1 else "WARN"
            return CheckResult(
                "xelatex_dvisvgm",
                status,
                f"XeLaTeX biên dịch tiếng Việt thất bại: {(err_x or out_x)[-300:]}",
            )
        svg_path = tmp / "vi_test.svg"
        rc_d, out_d, err_d = _run_cmd([dvisvgm, str(xdv_path), "-o", str(svg_path)], cwd=tmp)
        if rc_d != 0 or not svg_path.exists():
            status = "FAIL" if phase >= 1 else "WARN"
            return CheckResult(
                "xelatex_dvisvgm",
                status,
                f"dvisvgm chuyển SVG thất bại: {(err_d or out_d)[-300:]}",
            )
    return CheckResult("xelatex_dvisvgm", "OK", "XeLaTeX + dvisvgm biên dịch tiếng Việt OK.")


def check_ffmpeg_single() -> CheckResult:
    rc, out, _ = _run_cmd(["where.exe", "ffmpeg"])
    if rc != 0 or not out:
        return CheckResult("ffmpeg", "FAIL", "Không tìm thấy ffmpeg trên PATH.")
    paths = [line.strip() for line in out.splitlines() if line.strip()]
    if len(paths) > 1:
        return CheckResult(
            "ffmpeg",
            "WARN",
            f"Phát hiện {len(paths)} binary ffmpeg trên PATH: {paths}. Nên giữ duy nhất 1.",
        )
    return CheckResult("ffmpeg", "OK", paths[0])


def check_media_store_and_models(
    media_root: Path,
    vieneu_dir: Path,
    whisper_dir: Path,
) -> list[CheckResult]:
    results: list[CheckResult] = []

    try:
        media_root.mkdir(parents=True, exist_ok=True)
        probe = media_root / ".doctor_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        results.append(CheckResult("media_store_root", "OK", f"Đọc/ghi OK: {media_root}"))
    except OSError as exc:
        results.append(
            CheckResult("media_store_root", "FAIL", f"Không ghi được {media_root}: {exc}")
        )

    missing_vieneu = [rel for rel in REQUIRED_VIENEU_FILES if not (vieneu_dir / rel).is_file()]
    if missing_vieneu:
        results.append(
            CheckResult(
                "vieneu_model_dir",
                "FAIL",
                f"Thiếu tệp snapshot VieNeu tại {vieneu_dir}: {missing_vieneu}",
            )
        )
    else:
        results.append(CheckResult("vieneu_model_dir", "OK", f"ONNX snapshot đầy đủ: {vieneu_dir}"))

    if not whisper_dir.exists():
        results.append(
            CheckResult(
                "whisper_model_dir",
                "FAIL",
                f"Không tồn tại WHISPER_MODEL_DIR: {whisper_dir}",
            )
        )
    else:
        model_bins = list(whisper_dir.rglob("model.bin"))
        if model_bins:
            results.append(
                CheckResult(
                    "whisper_model_dir",
                    "OK",
                    f"Tìm thấy {len(model_bins)} snapshot faster-whisper trong {whisper_dir}",
                )
            )
        else:
            results.append(
                CheckResult(
                    "whisper_model_dir",
                    "WARN",
                    f"Thư mục {whisper_dir} chưa có model.bin (sẽ tải khi align lần đầu).",
                )
            )
    return results


def ensure_media_junction(repo_root: Path, media_root: Path) -> CheckResult:
    junction_path = repo_root / "core" / "remotion" / "public" / "media"
    junction_path.parent.mkdir(parents=True, exist_ok=True)

    if junction_path.exists():
        try:
            resolved = junction_path.resolve()
            if resolved == media_root.resolve():
                return CheckResult("ntfs_junction", "OK", f"{junction_path} -> {media_root}")
            return CheckResult(
                "ntfs_junction",
                "FAIL",
                f"{junction_path} đang trỏ tới {resolved}, khác với {media_root}.",
            )
        except OSError as exc:
            return CheckResult(
                "ntfs_junction", "FAIL", f"Lỗi kiểm tra junction {junction_path}: {exc}"
            )

    rc, out, err = _run_cmd(["cmd", "/c", "mklink", "/J", str(junction_path), str(media_root)])
    if rc != 0:
        return CheckResult(
            "ntfs_junction",
            "FAIL",
            f"Không tạo được NTFS Junction {junction_path} -> {media_root}: {err or out}",
        )
    return CheckResult("ntfs_junction", "OK", f"Đã tạo junction: {junction_path} -> {media_root}")


def check_hardware_info() -> CheckResult:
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
    ram_info = (
        f"RAM {mem.dwMemoryLoad}% ({mem.ullAvailPhys / 1024**3:.2f} GB free / "
        f"{mem.ullTotalPhys / 1024**3:.2f} GB)"
    )

    rc, out, _ = _run_cmd(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"]
    )
    gpu_info = out.splitlines()[0] if rc == 0 and out else "No NVIDIA GPU / nvidia-smi unavailable"
    return CheckResult("hardware_info", "INFO", f"{ram_info} | GPU: {gpu_info}")


def run_doctor(
    phase: int = 0,
    repo_root: Path = REPO_ROOT,
    media_root: Path | None = None,
) -> tuple[int, list[CheckResult]]:
    load_dotenv(repo_root / ".env")
    resolved_media = media_root or Path(os.getenv("MEDIA_STORE_ROOT", "E:/Videos/AI_Generated"))
    vieneu_dir = Path(
        os.getenv("VIENEU_MODEL_DIR", str(resolved_media / "models" / "vienue-v3-turbo-enhanced"))
    )
    whisper_dir = Path(os.getenv("WHISPER_MODEL_DIR", str(resolved_media / "models" / "whisper")))

    results = [
        check_node_and_npm(),
        check_python_venv(),
        check_manim(phase=phase),
        check_xelatex_vietnamese(phase=phase),
        check_ffmpeg_single(),
        *check_media_store_and_models(resolved_media, vieneu_dir, whisper_dir),
        ensure_media_junction(repo_root, resolved_media),
        check_hardware_info(),
    ]
    exit_code = 1 if any(r.status == "FAIL" for r in results) else 0
    return exit_code, results


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows environment preflight check.")
    parser.add_argument("--phase", type=int, default=0, choices=[0, 1, 2, 3])
    parser.add_argument("--media-root", type=Path, default=None)
    args = parser.parse_args()

    exit_code, results = run_doctor(phase=args.phase, media_root=args.media_root)
    for res in results:
        print(f"[{res.status}] {res.name}: {res.detail}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
