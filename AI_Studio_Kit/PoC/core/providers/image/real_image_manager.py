"""Real image ingestion, 540px proxy generation, contact sheet & batch approval."""

from __future__ import annotations

import argparse
import math
import shutil
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

from core.providers.tts.base import get_media_store_root, to_media_relpath
from core.schemas.models import AnchorBox, AssetItem, AssetManifest

REPO_ROOT = Path(__file__).resolve().parents[3]
PROXY_WIDTH = 540


def _alpha_label(index: int) -> str:
    """Convert 0 -> A, 1 -> B, ..., 25 -> Z, 26 -> AA."""
    if index < 26:
        return chr(ord("A") + index)
    return f"{chr(ord('A') + (index // 26) - 1)}{chr(ord('A') + (index % 26))}"


def _build_contact_sheet(
    labeled_images: list[tuple[str, Path]],
    out_path: Path,
    cols: int = 2,
    cell_w: int = 540,
    cell_h: int = 540,
) -> Path:
    """Render a numbered contact sheet grid for single-message batch review."""
    if not labeled_images:
        raise ValueError("Không có ảnh nào để tạo contact sheet.")

    rows = math.ceil(len(labeled_images) / cols)
    pad = 16
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * cell_h + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), color=(20, 22, 28))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()

    for idx, (label, img_path) in enumerate(labeled_images):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (cell_w + pad)
        y0 = pad + r * (cell_h + pad)
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
            ox = x0 + (cell_w - rgb.width) // 2
            oy = y0 + (cell_h - rgb.height) // 2
            canvas.paste(rgb, (ox, oy))

        badge_w = max(90, len(label) * 10 + 20)
        draw.rectangle([x0 + 8, y0 + 8, x0 + 8 + badge_w, y0 + 36], fill=(255, 214, 10))
        draw.text((x0 + 16, y0 + 16), label, fill=(15, 15, 15), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=88)
    return out_path


class RealImageManager:
    """Manages original/proxy image storage, contact sheets, and manifest approval."""

    def __init__(self, repo_root: Path = REPO_ROOT, media_root: Path | None = None) -> None:
        load_dotenv(repo_root / ".env")
        self.repo_root = repo_root
        self.media_root = media_root or get_media_store_root()

    def _manifest_path(self, video_id: str) -> Path:
        return self.repo_root / "projects" / video_id / "assets_manifest.yaml"

    def load_manifest(self, video_id: str) -> AssetManifest:
        path = self._manifest_path(video_id)
        if not path.is_file():
            return AssetManifest(video_id=video_id, items=[])
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return AssetManifest.model_validate(data)

    def save_manifest(self, manifest: AssetManifest) -> Path:
        path = self._manifest_path(manifest.video_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(manifest.model_dump(mode="json"), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return path

    def ingest(
        self,
        video_id: str,
        scene_id: str,
        files: list[Path],
        source_url: str = "local://user-drop",
        license_type: Literal[
            "cc0",
            "cc_by",
            "pexels",
            "unsplash",
            "wikimedia",
            "owned",
            "ai_generated",
        ] = "owned",
        category: Literal["real_verified", "ai_generated", "placeholder"] = "real_verified",
    ) -> tuple[AssetManifest, Path]:
        if not files:
            raise ValueError("Cần ít nhất 1 tệp ảnh đầu vào cho ingest.")

        manifest = self.load_manifest(video_id)
        existing_for_scene = [item for item in manifest.items if item.scene_id == scene_id]
        start_idx = len(existing_for_scene)

        orig_dir = self.media_root / "assets" / "originals" / video_id
        proxy_dir = self.media_root / "assets" / "proxies" / video_id
        orig_dir.mkdir(parents=True, exist_ok=True)
        proxy_dir.mkdir(parents=True, exist_ok=True)

        labeled_proxies: list[tuple[str, Path]] = []

        for offset, src in enumerate(files):
            src_path = Path(src)
            if not src_path.is_file():
                raise FileNotFoundError(f"Không tìm thấy tệp ảnh: {src_path}")

            cand_idx = start_idx + offset
            letter = _alpha_label(cand_idx)
            label = f"{scene_id}:{letter}"
            asset_id = f"{scene_id.lower()}_{letter.lower()}"
            ext = src_path.suffix.lower() or ".jpg"

            orig_dst = orig_dir / f"{asset_id}{ext}"
            shutil.copy2(src_path, orig_dst)

            with Image.open(orig_dst) as im:
                width, height = im.size
                target_w = min(PROXY_WIDTH, width)
                target_h = max(1, int(round(height * (target_w / float(width)))))
                proxy_img = im.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)
                proxy_dst = proxy_dir / f"{asset_id}.jpg"
                proxy_img.save(proxy_dst, format="JPEG", quality=85)

            labeled_proxies.append((label, proxy_dst))

            manifest.items.append(
                AssetItem(
                    asset_id=asset_id,
                    scene_id=scene_id,
                    candidate_label=label,
                    category=category,
                    status="pending_review",
                    source_url=source_url,
                    license_type=license_type,
                    width=width,
                    height=height,
                    anchor=AnchorBox(x=0.5, y=0.5, scale=1.0),
                    original_relpath=to_media_relpath(orig_dst, self.media_root),
                    proxy_relpath=to_media_relpath(proxy_dst, self.media_root),
                )
            )

        sheet_path = proxy_dir / f"contact_sheet_{scene_id}.jpg"
        _build_contact_sheet(labeled_proxies, sheet_path)
        self.save_manifest(manifest)
        return manifest, sheet_path

    def approve(self, video_id: str, picks_expr: str) -> AssetManifest:
        picks = [p.strip() for p in picks_expr.split(",") if p.strip()]
        if not picks:
            raise ValueError("Danh sách picks không được rỗng (ví dụ: 'S1:B,S2:A').")

        manifest = self.load_manifest(video_id)
        picked_set = set(picks)
        picked_scenes: set[str] = set()

        for pick in picks:
            matched = [item for item in manifest.items if item.candidate_label == pick]
            if not matched:
                raise ValueError(f"Không tìm thấy candidate_label '{pick}' trong assets_manifest.")
            for item in matched:
                picked_scenes.add(item.scene_id)

        for item in manifest.items:
            if item.candidate_label in picked_set:
                item.status = "approved"
            elif item.scene_id in picked_scenes and item.status == "pending_review":
                item.status = "rejected"

        self.save_manifest(manifest)
        return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Real image manager CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Ingest candidate images and generate 540px proxies.")
    p_ingest.add_argument("--video", required=True)
    p_ingest.add_argument("--scene", required=True)
    p_ingest.add_argument("--files", nargs="+", type=Path, required=True)
    p_ingest.add_argument("--source-url", default="local://user-drop")
    p_ingest.add_argument(
        "--license-type",
        default="owned",
        choices=["cc0", "cc_by", "pexels", "unsplash", "wikimedia", "owned", "ai_generated"],
    )

    p_approve = sub.add_parser("approve", help="Approve candidate picks in batch.")
    p_approve.add_argument("--video", required=True)
    p_approve.add_argument(
        "--picks",
        required=True,
        help='Comma-separated labels, e.g. "S1:B,S2:A"',
    )

    args = parser.parse_args()
    mgr = RealImageManager()

    if args.command == "ingest":
        manifest, sheet = mgr.ingest(
            video_id=args.video,
            scene_id=args.scene,
            files=args.files,
            source_url=args.source_url,
            license_type=args.license_type,
        )
        print(f"Ingested {len(args.files)} images ({len(manifest.items)} total). Sheet: {sheet}")
    elif args.command == "approve":
        manifest = mgr.approve(video_id=args.video, picks_expr=args.picks)
        approved = [i.candidate_label for i in manifest.items if i.status == "approved"]
        print(f"Approved: {approved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
