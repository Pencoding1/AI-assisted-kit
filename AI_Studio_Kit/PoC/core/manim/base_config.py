"""Shared Manim configuration for vertical 9:16 scenes without XeLaTeX.

Text rendering relies on Pango/Cairo through ``manim.Text`` so Vietnamese glyphs work
even when ``xelatex``/``dvisvgm`` are unavailable.  Bundled Be Vietnam Pro TTFs are
registered into Pango's font map on demand.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

FRAME_WIDTH = 9.0
FRAME_HEIGHT = 16.0

FONT_DIR = Path(__file__).parent / "fonts"

FONT_FAMILY = "Be Vietnam Pro"

_FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")


def _font_files() -> list[Path]:
    """Return bundled font files in deterministic order."""
    if not FONT_DIR.is_dir():
        return []
    return sorted(
        (path for path in FONT_DIR.iterdir() if path.suffix.lower() in _FONT_EXTENSIONS),
        key=lambda path: path.name,
    )


def get_font_hash() -> str:
    """Return a deterministic sentinel/digest for the bundled font payload."""
    files = _font_files()
    if not files:
        return "no-fonts"
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:24]


def has_xelatex() -> bool:
    """Return True only when both XeLaTeX and dvisvgm are available."""
    return bool(shutil.which("xelatex") and shutil.which("dvisvgm"))


_FONTS_REGISTERED = False


def _register_fonts() -> None:
    """Register bundled fonts with Pango when manimpango is importable."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    files = _font_files()
    if not files:
        return
    try:
        import manimpango
    except ImportError:  # pragma: no cover - manim ships manimpango as a dependency
        return
    for path in files:
        try:
            manimpango.register_font(str(path))
        except Exception:  # noqa: BLE001 - a bad font must not break the render
            continue
    _FONTS_REGISTERED = True


def configure_vertical_scene(config_obj: Any) -> Any:
    """Apply the 9:16 frame geometry and register bundled fonts on a config object."""
    config_obj.frame_width = FRAME_WIDTH
    config_obj.frame_height = FRAME_HEIGHT
    _register_fonts()
    return config_obj


def make_text(content: str, **kwargs: Any) -> Any:
    """Build a Pango/Cairo text mobject rendered with the bundled Be Vietnam Pro font.

    ``markup=True`` switches to :class:`manim.MarkupText` for inline Pango markup.
    LaTeX is never required, so Vietnamese diacritics render on plain Windows setups.
    """
    from manim import MarkupText, Text

    use_markup = bool(kwargs.pop("markup", False))
    kwargs.setdefault("font", FONT_FAMILY)
    _register_fonts()
    mob_class = MarkupText if use_markup else Text
    return mob_class(content, **kwargs)
