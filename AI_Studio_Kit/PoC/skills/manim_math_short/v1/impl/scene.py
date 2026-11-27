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
    CurvedArrow,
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


def _wait_until(scene: Scene, target_sec: float, duration_sec: float) -> None:
    """Wait until ``target_sec`` (capped safely before ``duration_sec``)."""
    capped = min(max(0.0, target_sec), max(0.0, duration_sec - 0.15))
    delta = capped - float(scene.renderer.time)
    if delta > 0.05:
        scene.wait(delta)


def _residual_parts(accent: str) -> dict[str, VGroup]:
    """Four layers sharing one residual highway with equal 1:1 weights."""
    boxes = VGroup()
    for index in range(4):
        center = [0.6, 3.45 - index * 0.95, 0.0]
        boxes.add(_layer_box(f"Tầng {index + 1}", center, accent))

    formula_badge = _fit(
        make_text("x[t+1] = x[t] + F(x[t])", font_size=22, color=COLOR_TEXT),
        3.5,
    )
    formula_badge.move_to([0.6, 4.35, 0.0])

    highway = Line(
        [-2.3, 4.1, 0.0],
        [-2.3, -0.1, 0.0],
        color=accent,
        stroke_width=5,
    )
    arrows = VGroup()
    for index in range(4):
        y_pos = 3.45 - index * 0.95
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
        3.4,
    )
    dilution.move_to([1.15, -1.75, 0.0])

    return {
        "boxes": boxes,
        "formula": VGroup(formula_badge),
        "highway": VGroup(highway, arrows, road_label),
        "dilute": VGroup(dilution),
    }


def _depth_parts(accent: str) -> dict[str, VGroup]:
    """Deep layer 60 issuing separate CurvedArrow queries to layer 2 and layer 24."""
    labels = [
        "Tầng 2 · Cú pháp",
        "Tầng 12 · Ngữ nghĩa",
        "Tầng 24 · Suy luận",
        "Tầng 60 · Query Q(t)",
    ]
    boxes = VGroup()
    for index, label in enumerate(labels):
        center = [-0.35, 3.55 - index * 1.02, 0.0]
        box_accent = accent if index == 3 else COLOR_MUTED
        boxes.add(_layer_box(label, center, box_accent))

    qkv_badge = _fit(
        make_text("Q · K · V  Cross-Layer", font_size=22, color=accent),
        3.2,
    )
    qkv_badge.move_to([-0.35, 4.42, 0.0])

    arrow_l2 = CurvedArrow(
        [1.25, 0.49, 0.0],
        [1.25, 3.55, 0.0],
        angle=0.48,
        color=accent,
        stroke_width=3.2,
    )
    arrow_l24 = CurvedArrow(
        [1.25, 0.49, 0.0],
        [1.25, 1.51, 0.0],
        angle=0.39,
        color="#FFD166",
        stroke_width=3.2,
    )

    note = _fit(
        make_text("Truy xuất trực tiếp · Không tăng nhiều tham số", font_size=20, color=accent),
        5.1,
    )
    note.move_to([-0.25, -1.55, 0.0])

    return {
        "boxes": boxes,
        "qkv": VGroup(qkv_badge),
        "layer2": VGroup(arrow_l2),
        "layer24": VGroup(arrow_l24),
        "params": VGroup(note),
    }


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
        raw_cues = params.get("cue_times_sec")
        cues: dict[str, float] = (
            {str(k): float(v) for k, v in raw_cues.items()}
            if isinstance(raw_cues, dict)
            else {}
        )

        if duration_sec < 4.0:
            if mode == "residual_dilution":
                parts = _residual_parts(accent)
                diagram = VGroup(*parts.values())
            elif mode == "depth_cross_attention":
                parts = _depth_parts(accent)
                diagram = VGroup(*parts.values())
            else:
                diagram = _convergence(accent)
            self.play(FadeIn(title, shift=UP * 0.15), run_time=0.35)
            self.play(Create(diagram), run_time=0.55)
            self.play(FadeIn(caption, shift=UP * 0.1), run_time=0.3)
        elif mode == "residual_dilution":
            parts = _residual_parts(accent)
            self.play(FadeIn(title, shift=UP * 0.15), run_time=0.35)
            self.play(Create(parts["boxes"]), run_time=0.65)
            _wait_until(self, cues.get("formula", 2.4), duration_sec)
            self.play(FadeIn(parts["formula"], shift=UP * 0.1), run_time=0.45)
            _wait_until(self, cues.get("highway", 5.8), duration_sec)
            self.play(Create(parts["highway"]), run_time=0.7)
            _wait_until(self, cues.get("dilute", 8.6), duration_sec)
            self.play(
                FadeIn(parts["dilute"], shift=UP * 0.1),
                parts["boxes"][0].animate.set_opacity(0.35),
                parts["boxes"][1].animate.set_opacity(0.5),
                FadeIn(caption, shift=UP * 0.1),
                run_time=0.55,
            )
        elif mode == "depth_cross_attention":
            parts = _depth_parts(accent)
            self.play(FadeIn(title, shift=UP * 0.15), run_time=0.35)
            self.play(Create(parts["boxes"]), run_time=0.65)
            _wait_until(self, cues.get("qkv", 2.0), duration_sec)
            self.play(FadeIn(parts["qkv"], shift=UP * 0.1), run_time=0.45)
            _wait_until(self, cues.get("layer2", 5.6), duration_sec)
            self.play(
                Create(parts["layer2"]),
                parts["boxes"][0].animate.set_color(accent),
                run_time=0.55,
            )
            _wait_until(self, cues.get("layer24", 7.1), duration_sec)
            self.play(
                Create(parts["layer24"]),
                parts["boxes"][2].animate.set_color("#FFD166"),
                run_time=0.55,
            )
            _wait_until(self, cues.get("params", 8.1), duration_sec)
            self.play(
                FadeIn(parts["params"], shift=UP * 0.1),
                FadeIn(caption, shift=UP * 0.1),
                run_time=0.5,
            )
        else:
            diagram = _convergence(accent)
            self.play(FadeIn(title, shift=UP * 0.15), run_time=0.35)
            self.play(Create(diagram), run_time=0.55)
            self.play(FadeIn(caption, shift=UP * 0.1), run_time=0.3)

        elapsed = self.renderer.time
        self.wait(max(0.1, duration_sec - elapsed))
