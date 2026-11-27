"""manim_math_short@v1 — Pango/Cairo-only vertical math diagrams.

Every diagram object stays inside the 9:16 safe zone:
    x in [-3.7, 3.1], y in [-3.2, 6.2]
The bottom band (y < -3.2) is intentionally empty so Remotion KineticCaptions can
overlay Vietnamese captions without colliding with the vector scene.

No MathTex/Tex/XeLaTeX is used anywhere in this module.
"""

from __future__ import annotations

import json
import math
import os
from typing import Any

from manim import (
    UP,
    Arrow,
    Axes,
    Create,
    FadeIn,
    Line,
    ParametricFunction,
    RoundedRectangle,
    Scene,
    VGroup,
    config,
)

from core.manim.base_config import configure_vertical_scene, make_text

configure_vertical_scene(config)

SAFE_X_MIN = -3.7
SAFE_X_MAX = 3.1
SAFE_Y_MIN = -3.2
SAFE_Y_MAX = 6.2

COLOR_BG = "#080B14"
COLOR_TEXT = "#F8FAFC"
COLOR_MUTED = "#64748B"
COLOR_ACCENT = "#4ECDC4"
COLOR_DANGER = "#FF6B6B"

_MODE_TITLES = {
    "residual_dilution": "Information Dilution",
    "depth_cross_attention": "Depth-Wise Cross-Attention",
    "convergence_3x": "3× Faster Convergence",
}

_MODE_CAPTIONS = {
    "residual_dilution": "x(t+1) = x(t) + f(x(t))  ·  chia đều 1:1",
    "depth_cross_attention": "Q(t) · K(1:t) · V(1:t)  ·  truy vấn theo chiều sâu",
    "convergence_3x": "Cùng ngân sách tính toán · hội tụ nhanh gấp 3 lần",
}


def _params() -> dict[str, Any]:
    """Read MANIM_PARAMS_JSON, tolerating empty or malformed payloads."""
    raw = os.getenv("MANIM_PARAMS_JSON", "{}")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _fit(text: Any, max_width: float) -> Any:
    if text.width > max_width:
        text.scale_to_fit_width(max_width)
    return text


def _title(text: str) -> Any:
    mob = make_text(text, font_size=40, color=COLOR_TEXT, weight="BOLD")
    _fit(mob, 5.8)
    mob.move_to([-0.3, 5.15, 0.0])
    return mob


def _caption(text: str, color: str) -> Any:
    mob = make_text(text, font_size=24, color=color)
    _fit(mob, 5.8)
    mob.move_to([-0.3, -2.35, 0.0])
    return mob


def _layer_box(label: str, center: list[float], accent: str) -> VGroup:
    box = RoundedRectangle(
        width=3.1,
        height=0.78,
        corner_radius=0.14,
        color=COLOR_MUTED,
        stroke_width=2,
        fill_color=accent,
        fill_opacity=0.08,
    )
    text = _fit(make_text(label, font_size=24, color=COLOR_TEXT), 2.7)
    text.move_to(box)
    return VGroup(box, text).move_to(center)


def _residual(accent: str) -> VGroup:
    """Four layers sharing one residual highway with equal 1:1 weights."""
    boxes = VGroup()
    for index in range(4):
        center = [0.6, 3.7 - index * 1.0, 0.0]
        boxes.add(_layer_box(f"Tầng {index + 1}", center, accent))

    highway = Line(
        [-2.3, 4.35, 0.0],
        [-2.3, -0.1, 0.0],
        color=accent,
        stroke_width=5,
    )
    arrows = VGroup()
    for index in range(4):
        y_pos = 3.7 - index * 1.0
        arrow = Arrow(
            [-1.0, y_pos, 0.0],
            [-2.18, y_pos, 0.0],
            buff=0.06,
            color=accent,
            stroke_width=2.2,
            max_tip_length_to_length_ratio=0.18,
        )
        arrow.set_stroke(opacity=1.0 - index * 0.17)
        arrows.add(arrow)

    road_label = _fit(
        make_text("Đường residual dùng chung", font_size=22, color=accent),
        3.2,
    )
    road_label.move_to([-1.25, -0.95, 0.0])

    dilution = _fit(
        make_text("Tín hiệu loãng dần theo độ sâu", font_size=21, color=COLOR_DANGER),
        3.2,
    )
    dilution.move_to([1.5, -1.9, 0.0])

    return VGroup(boxes, highway, arrows, road_label, dilution)


def _depth(accent: str) -> VGroup:
    """A deep layer issuing query arrows back into every shallower layer."""
    boxes = VGroup()
    for index in range(4):
        center = [0.3, 3.7 - index * 1.0, 0.0]
        box_accent = accent if index == 3 else COLOR_MUTED
        boxes.add(_layer_box(f"Tầng {index + 1}", center, box_accent))

    arrows = VGroup()
    for index in range(3):
        y_pos = 3.7 - index * 1.0
        arrows.add(
            Arrow(
                [2.0, 0.7, 0.0],
                [2.0, y_pos, 0.0],
                buff=0.08,
                color=accent,
                stroke_width=2.6,
                max_tip_length_to_length_ratio=0.12,
            )
        )

    query_label = _fit(make_text("Q", font_size=24, color=accent), 0.8)
    query_label.move_to([2.55, 0.15, 0.0])

    key_value_label = _fit(
        make_text("K · V", font_size=24, color=COLOR_TEXT),
        1.4,
    )
    key_value_label.move_to([2.5, 2.7, 0.0])

    note = _fit(
        make_text("Tầng sâu truy vấn lại toàn bộ tầng trước", font_size=21, color=accent),
        4.6,
    )
    note.move_to([0.0, -1.9, 0.0])

    return VGroup(boxes, arrows, query_label, key_value_label, note)


def _convergence(accent: str) -> VGroup:
    """Two loss curves: baseline versus a 3x faster-converging variant."""
    axes = Axes(
        x_range=[0, 4, 1],
        y_range=[0, 4, 1],
        x_length=5.2,
        y_length=4.4,
        tips=False,
        axis_config={"color": COLOR_MUTED, "stroke_width": 2},
    )
    axes.move_to([-0.1, 0.55, 0.0])

    baseline = ParametricFunction(
        lambda t: axes.c2p(t, 3.4 * math.exp(-0.25 * t) + 0.35),
        t_range=[0, 4],
        color=COLOR_MUTED,
        stroke_width=3,
    )
    ours = ParametricFunction(
        lambda t: axes.c2p(t, 3.4 * math.exp(-0.8 * t) + 0.2),
        t_range=[0, 4],
        color=accent,
        stroke_width=5,
    )

    baseline_label = _fit(make_text("Chuẩn", font_size=21, color=COLOR_MUTED), 1.3)
    baseline_label.move_to([-2.4, 3.55, 0.0])

    ours_label = _fit(
        make_text("Deep Cross Attention", font_size=21, color=accent),
        3.0,
    )
    ours_label.move_to([0.9, 3.55, 0.0])

    loss_label = _fit(make_text("loss", font_size=20, color=COLOR_MUTED), 1.0)
    loss_label.move_to([-3.15, 2.55, 0.0])

    step_label = _fit(make_text("step", font_size=20, color=COLOR_MUTED), 1.0)
    step_label.move_to([2.15, -1.95, 0.0])

    marker = Line(
        axes.c2p(1.0, 0.0),
        axes.c2p(1.0, 3.4 * math.exp(-0.8) + 0.2),
        color=accent,
        stroke_width=2,
        stroke_opacity=0.45,
    )

    return VGroup(
        axes,
        marker,
        baseline,
        ours,
        baseline_label,
        ours_label,
        loss_label,
        step_label,
    )


class MainScene(Scene):
    """Entry scene invoked by cache_runner as `manim render ... MainScene`."""

    def construct(self) -> None:
        self.camera.background_color = COLOR_BG

        params = _params()
        mode = str(params.get("diagram_mode") or "convergence_3x")
        if mode not in _MODE_TITLES:
            mode = "convergence_3x"

        accent = str(params.get("highlight_color") or COLOR_ACCENT)
        title_text = str(params.get("title") or _MODE_TITLES[mode])

        try:
            duration_sec = float(params.get("duration_sec", 8.0))
        except (TypeError, ValueError):
            duration_sec = 8.0
        duration_sec = max(0.5, duration_sec)

        title = _title(title_text)
        caption = _caption(_MODE_CAPTIONS[mode], accent)

        if mode == "residual_dilution":
            diagram = _residual(accent)
        elif mode == "depth_cross_attention":
            diagram = _depth(accent)
        else:
            diagram = _convergence(accent)

        self.play(FadeIn(title, shift=UP * 0.15), run_time=0.35)
        self.play(Create(diagram), run_time=0.55)
        self.play(FadeIn(caption, shift=UP * 0.1), run_time=0.3)

        elapsed = self.renderer.time
        self.wait(max(0.1, duration_sec - elapsed))
